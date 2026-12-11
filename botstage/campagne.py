"""Envoi en arrière-plan avec progression, pause, limite journalière et reprise."""

from __future__ import annotations

import random
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime

from . import modele, motdepasse
from .envoi_smtp import (
    ErreurEnvoi,
    ParametresSmtp,
    SessionSmtp,
    construire_message,
    lire_cv,
    traduire_erreur,
)
from .storage import Stockage
from .verifications import pret, verifier


def parametres_smtp(stockage: Stockage) -> ParametresSmtp:
    r = stockage.reglages()
    return ParametresSmtp(
        host=r["smtp_host"],
        port=int(r["smtp_port"] or 587),
        email=r["email"],
        mot_de_passe=motdepasse.lire(stockage, r["email"]),
        nom=r["nom"],
    )


def preparer_message(stockage: Stockage, contact, destinataire: str | None = None, cv=None):
    r = stockage.reglages()
    valeurs = {k: contact[k] for k in ("email", "entreprise", "contact", "poste", "ville")} if contact else {}
    sujet = modele.rendre(r["sujet"], valeurs)
    corps = modele.rendre(r["corps"], valeurs)
    return construire_message(
        r["email"],
        r["nom"],
        destinataire or valeurs.get("email", ""),
        sujet,
        corps,
        cv if cv is not None else lire_cv(stockage.chemin_cv),
    )


def duree_estimee(stockage: Stockage, nombre: int) -> int:
    """Durée estimée en secondes pour `nombre` envois."""
    if nombre <= 1:
        return 2 * nombre
    moy = (stockage.entier("delai_min") + stockage.entier("delai_max")) / 2
    toutes = max(stockage.entier("pause_longue_toutes"), 1)
    moy_longue = (stockage.entier("pause_longue_min") + stockage.entier("pause_longue_max")) / 2
    longues = (nombre - 1) // toutes
    return int((nombre - 1 - longues) * moy + longues * moy_longue + nombre * 2)


@dataclass
class Etat:
    en_cours: bool = False
    arret_demande: bool = False
    total: int = 0
    faits: int = 0
    reussis: int = 0
    echecs: int = 0
    actuel: str = ""
    prochain_dans: int = 0
    message: str = ""
    debut: str = ""
    fin: str = ""
    evenements: list[dict] = field(default_factory=list)

    def vers_dict(self) -> dict:
        return {
            "en_cours": self.en_cours,
            "arret_demande": self.arret_demande,
            "total": self.total,
            "faits": self.faits,
            "reussis": self.reussis,
            "echecs": self.echecs,
            "actuel": self.actuel,
            "prochain_dans": self.prochain_dans,
            "message": self.message,
            "debut": self.debut,
            "fin": self.fin,
            "evenements": self.evenements[-15:],
        }


class Campagne:
    def __init__(self, stockage: Stockage, fabrique_smtp=None, dormir=time.sleep):
        self.stockage = stockage
        self.etat = Etat()
        self._fabrique = fabrique_smtp
        self._dormir = dormir
        self._fil: threading.Thread | None = None
        self._verrou = threading.Lock()

    # ---------------------------------------------------------------- API
    def demarrer(self, nombre: int | None = None, attendre: bool = False) -> str | None:
        """Démarre l'envoi. Renvoie un message d'erreur, ou None si c'est parti."""
        with self._verrou:
            if self.etat.en_cours:
                return "Un envoi est déjà en cours."
            points = verifier(self.stockage)
            if not pret(points):
                manquants = [p.titre for p in points if p.bloquant and not p.ok]
                return "Impossible de lancer l'envoi : " + ", ".join(manquants) + "."
            restant = self.stockage.entier("limite_jour") - self.stockage.envoyes_aujourdhui()
            limite = restant if not nombre or nombre <= 0 else min(nombre, restant)
            contacts = self.stockage.prochains(limite)
            self.etat = Etat(
                en_cours=True,
                total=len(contacts),
                debut=datetime.now().strftime("%H:%M:%S"),
                message="Connexion au serveur…",
            )
            self._fil = threading.Thread(target=self._executer, args=(contacts,), daemon=True)
            self._fil.start()
        if attendre:
            self._fil.join()
        return None

    def arreter(self) -> None:
        if self.etat.en_cours:
            self.etat.arret_demande = True
            self.etat.message = "Arrêt demandé : la campagne s'arrête après le mail en cours."

    def attendre(self, timeout: float | None = None) -> None:
        if self._fil is not None:
            self._fil.join(timeout)

    # ------------------------------------------------------------ interne
    def _noter(self, email: str, ok: bool, detail: str = "") -> None:
        self.etat.evenements.append(
            {"heure": datetime.now().strftime("%H:%M:%S"), "email": email, "ok": ok, "detail": detail}
        )

    def _pause(self, secondes: int) -> bool:
        """Attend en restant interruptible. Renvoie False si un arrêt est demandé."""
        for restant in range(secondes, 0, -1):
            if self.etat.arret_demande:
                return False
            self.etat.prochain_dans = restant
            self._dormir(1)
        self.etat.prochain_dans = 0
        return not self.etat.arret_demande

    def _executer(self, contacts) -> None:
        s = self.stockage
        cv = lire_cv(s.chemin_cv)
        session = SessionSmtp(parametres_smtp(s), self._fabrique)
        try:
            session.ouvrir()
        except ErreurEnvoi as err:
            self.etat.message = err.message
            self.etat.en_cours = False
            self.etat.fin = datetime.now().strftime("%H:%M:%S")
            return
        fatale = ""
        try:
            for i, contact in enumerate(contacts):
                if self.etat.arret_demande:
                    break
                self.etat.actuel = contact["email"]
                self.etat.message = f"Envoi à {contact['email']}…"
                try:
                    session.envoyer(preparer_message(s, contact, cv=cv))
                except Exception as exc:  # noqa: BLE001
                    err = traduire_erreur(exc)
                    s.marquer_echec(contact["id"], contact["email"], err.message, err.adresse_invalide)
                    self.etat.echecs += 1
                    self._noter(contact["email"], False, err.message)
                    if err.fatale:
                        self.etat.faits += 1
                        fatale = err.message
                        break
                else:
                    s.marquer_envoye(contact["id"], contact["email"])
                    self.etat.reussis += 1
                    self._noter(contact["email"], True)
                self.etat.faits += 1

                if i < len(contacts) - 1:
                    toutes = max(s.entier("pause_longue_toutes"), 1)
                    if (i + 1) % toutes == 0:
                        bas, haut = s.entier("pause_longue_min"), s.entier("pause_longue_max")
                    else:
                        bas, haut = s.entier("delai_min"), s.entier("delai_max")
                    attente = random.randint(bas, max(haut, bas))
                    self.etat.message = f"Pause de {attente} s…"
                    if not self._pause(attente):
                        break
            bilan = f"{self.etat.reussis} envoyé(s), {self.etat.echecs} échec(s)"
            if fatale:
                self.etat.message = f"Envoi arrêté : {fatale} ({bilan})."
            elif self.etat.arret_demande:
                self.etat.message = (
                    f"Envoi mis en pause ({bilan}). Les contacts restants partiront au prochain lancement."
                )
            else:
                self.etat.message = f"Terminé : {bilan}."
        finally:
            session.fermer()
            self.etat.en_cours = False
            self.etat.actuel = ""
            self.etat.prochain_dans = 0
            self.etat.fin = datetime.now().strftime("%H:%M:%S")


def envoyer_test(stockage: Stockage, fabrique_smtp=None) -> str:
    """S'envoie le mail (personnalisé avec le premier contact) pour vérifier le rendu."""
    r = stockage.reglages()
    if not r["email"]:
        raise ErreurEnvoi("Configure d'abord ton adresse email dans Réglages.")
    if not (r["sujet"].strip() and r["corps"].strip()):
        raise ErreurEnvoi("Écris d'abord le sujet et le texte du message.")
    contact = stockage.premier_contact()
    msg = preparer_message(stockage, contact, destinataire=r["email"])
    sujet = msg["Subject"]
    del msg["Subject"]
    msg["Subject"] = f"[TEST] {sujet}"
    with SessionSmtp(parametres_smtp(stockage), fabrique_smtp) as session:
        session.envoyer(msg)
    return r["email"]
