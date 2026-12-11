"""Stockage local (SQLite) : réglages, contacts et historique des envois."""

from __future__ import annotations

import csv
import io
import re
import secrets
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, date
from pathlib import Path

# Statuts possibles d'un contact
A_ENVOYER = "a_envoyer"
ENVOYE = "envoye"
ECHEC = "echec"
INVALIDE = "invalide"
REPONDU = "repondu"
IGNORE = "ignore"

STATUTS = {
    A_ENVOYER: "À envoyer",
    ENVOYE: "Envoyé",
    ECHEC: "Échec",
    INVALIDE: "Adresse invalide",
    REPONDU: "A répondu",
    IGNORE: "Ignoré",
}

CHAMPS_CONTACT = ("email", "entreprise", "contact", "poste", "ville")

EMAIL_RE = re.compile(r"^[^@\s<>,;]+@[^@\s<>,;]+\.[A-Za-z]{2,}$")

REGLAGES_PAR_DEFAUT = {
    "email": "",
    "nom": "",
    "smtp_host": "",
    "smtp_port": "587",
    "delai_min": "5",
    "delai_max": "10",
    "pause_longue_toutes": "10",
    "pause_longue_min": "30",
    "pause_longue_max": "45",
    "limite_jour": "50",
    "sujet": "",
    "corps": "",
    "cv_nom": "",
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS reglages (
    cle TEXT PRIMARY KEY,
    valeur TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS contacts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    entreprise TEXT NOT NULL DEFAULT '',
    contact TEXT NOT NULL DEFAULT '',
    poste TEXT NOT NULL DEFAULT '',
    ville TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    statut TEXT NOT NULL DEFAULT 'a_envoyer',
    envoye_le TEXT,
    erreur TEXT NOT NULL DEFAULT '',
    ajoute_le TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS journal (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    quand TEXT NOT NULL,
    email TEXT NOT NULL,
    resultat TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT ''
);
"""


def normaliser_email(valeur: str) -> str:
    return (valeur or "").strip().strip("<>").strip().lower()


def email_valide(valeur: str) -> bool:
    return bool(EMAIL_RE.match(valeur or ""))


def maintenant() -> str:
    return datetime.now().isoformat(timespec="seconds")


@dataclass
class ResultatImport:
    ajoutes: int = 0
    doublons: int = 0
    invalides: list[str] | None = None

    def __post_init__(self) -> None:
        if self.invalides is None:
            self.invalides = []


class Stockage:
    """Accès à la base SQLite du dossier de données."""

    def __init__(self, dossier: Path):
        self.dossier = Path(dossier)
        self.dossier.mkdir(parents=True, exist_ok=True)
        self.chemin_db = self.dossier / "botstage.db"
        self._verrou = threading.Lock()
        self._conn = sqlite3.connect(self.chemin_db, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._verrou:
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    # ------------------------------------------------------------------ util
    def _exec(self, sql: str, params: tuple = ()) -> sqlite3.Cursor:
        with self._verrou:
            cur = self._conn.execute(sql, params)
            self._conn.commit()
            return cur

    def _query(self, sql: str, params: tuple = ()) -> list[sqlite3.Row]:
        with self._verrou:
            return self._conn.execute(sql, params).fetchall()

    def fermer(self) -> None:
        with self._verrou:
            self._conn.close()

    # ------------------------------------------------------------- réglages
    def reglage(self, cle: str) -> str:
        rows = self._query("SELECT valeur FROM reglages WHERE cle = ?", (cle,))
        if rows:
            return rows[0]["valeur"]
        return REGLAGES_PAR_DEFAUT.get(cle, "")

    def reglages(self) -> dict[str, str]:
        valeurs = dict(REGLAGES_PAR_DEFAUT)
        for row in self._query("SELECT cle, valeur FROM reglages"):
            valeurs[row["cle"]] = row["valeur"]
        return valeurs

    def definir(self, cle: str, valeur: str) -> None:
        self._exec(
            "INSERT INTO reglages (cle, valeur) VALUES (?, ?) "
            "ON CONFLICT(cle) DO UPDATE SET valeur = excluded.valeur",
            (cle, str(valeur)),
        )

    def secret_session(self) -> str:
        secret = self._query("SELECT valeur FROM reglages WHERE cle = 'secret'")
        if secret:
            return secret[0]["valeur"]
        valeur = secrets.token_hex(32)
        self.definir("secret", valeur)
        return valeur

    def entier(self, cle: str) -> int:
        try:
            return int(self.reglage(cle))
        except ValueError:
            return int(REGLAGES_PAR_DEFAUT.get(cle, "0") or 0)

    # ------------------------------------------------------------- contacts
    def ajouter_contact(self, **champs: str) -> str:
        """Ajoute un contact. Renvoie 'ajoute', 'doublon' ou 'invalide'."""
        email = normaliser_email(champs.get("email", ""))
        if not email_valide(email):
            return "invalide"
        valeurs = [email] + [(champs.get(c) or "").strip() for c in CHAMPS_CONTACT[1:]]
        try:
            self._exec(
                "INSERT INTO contacts (email, entreprise, contact, poste, ville, ajoute_le) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (*valeurs, maintenant()),
            )
        except sqlite3.IntegrityError:
            return "doublon"
        return "ajoute"

    def importer_texte(self, texte: str) -> ResultatImport:
        """Importe un CSV (avec en-tête 'email') ou une liste d'adresses, une par ligne."""
        resultat = ResultatImport()
        texte = (texte or "").lstrip("﻿").strip()
        if not texte:
            return resultat
        premiere = texte.splitlines()[0].lower()
        if "email" in premiere and ("," in premiere or ";" in premiere or "\t" in premiere):
            delim = max((",", ";", "\t"), key=premiere.count)
            lecteur = csv.DictReader(io.StringIO(texte), delimiter=delim)
            lignes = [
                {(k or "").strip().lower(): (v or "") for k, v in ligne.items()}
                for ligne in lecteur
            ]
        else:
            lignes = []
            for brut in re.split(r"[\n,;]+", texte):
                if brut.strip():
                    lignes.append({"email": brut})
        for ligne in lignes:
            if not (ligne.get("email") or "").strip():
                continue
            etat = self.ajouter_contact(**ligne)
            if etat == "ajoute":
                resultat.ajoutes += 1
            elif etat == "doublon":
                resultat.doublons += 1
            else:
                resultat.invalides.append(ligne.get("email", "").strip())
        return resultat

    def contacts(self, statut: str | None = None, recherche: str = "") -> list[sqlite3.Row]:
        sql = "SELECT * FROM contacts WHERE 1=1"
        params: list = []
        if statut:
            sql += " AND statut = ?"
            params.append(statut)
        if recherche:
            sql += " AND (email LIKE ? OR entreprise LIKE ? OR contact LIKE ? OR poste LIKE ? OR ville LIKE ?)"
            params += [f"%{recherche}%"] * 5
        sql += " ORDER BY id"
        return self._query(sql, tuple(params))

    def contact(self, contact_id: int) -> sqlite3.Row | None:
        rows = self._query("SELECT * FROM contacts WHERE id = ?", (contact_id,))
        return rows[0] if rows else None

    def modifier_contact(self, contact_id: int, **champs: str) -> str:
        actuel = self.contact(contact_id)
        if actuel is None:
            return "introuvable"
        email = normaliser_email(champs.get("email", actuel["email"]))
        if not email_valide(email):
            return "invalide"
        statut = champs.get("statut") or actuel["statut"]
        if statut not in STATUTS:
            statut = actuel["statut"]
        try:
            self._exec(
                "UPDATE contacts SET email=?, entreprise=?, contact=?, poste=?, ville=?, notes=?, statut=? "
                "WHERE id=?",
                (
                    email,
                    (champs.get("entreprise", actuel["entreprise"]) or "").strip(),
                    (champs.get("contact", actuel["contact"]) or "").strip(),
                    (champs.get("poste", actuel["poste"]) or "").strip(),
                    (champs.get("ville", actuel["ville"]) or "").strip(),
                    (champs.get("notes", actuel["notes"]) or "").strip(),
                    statut,
                    contact_id,
                ),
            )
        except sqlite3.IntegrityError:
            return "doublon"
        return "ok"

    def changer_statut(self, contact_id: int, statut: str) -> None:
        if statut in STATUTS:
            self._exec("UPDATE contacts SET statut = ? WHERE id = ?", (statut, contact_id))

    def supprimer_contact(self, contact_id: int) -> None:
        self._exec("DELETE FROM contacts WHERE id = ?", (contact_id,))

    def remettre_echecs(self) -> int:
        cur = self._exec(
            "UPDATE contacts SET statut = ?, erreur = '' WHERE statut = ?", (A_ENVOYER, ECHEC)
        )
        return cur.rowcount

    def prochains(self, limite: int) -> list[sqlite3.Row]:
        return self._query(
            "SELECT * FROM contacts WHERE statut = ? ORDER BY id LIMIT ?", (A_ENVOYER, limite)
        )

    def premier_contact(self) -> sqlite3.Row | None:
        rows = self._query(
            "SELECT * FROM contacts ORDER BY CASE statut WHEN ? THEN 0 ELSE 1 END, id LIMIT 1",
            (A_ENVOYER,),
        )
        return rows[0] if rows else None

    def marquer_envoye(self, contact_id: int, email: str) -> None:
        quand = maintenant()
        self._exec(
            "UPDATE contacts SET statut = ?, envoye_le = ?, erreur = '' WHERE id = ?",
            (ENVOYE, quand, contact_id),
        )
        self._exec(
            "INSERT INTO journal (quand, email, resultat) VALUES (?, ?, 'envoye')", (quand, email)
        )

    def marquer_echec(self, contact_id: int, email: str, erreur: str, invalide: bool = False) -> None:
        self._exec(
            "UPDATE contacts SET statut = ?, erreur = ? WHERE id = ?",
            (INVALIDE if invalide else ECHEC, erreur, contact_id),
        )
        self._exec(
            "INSERT INTO journal (quand, email, resultat, detail) VALUES (?, ?, 'echec', ?)",
            (maintenant(), email, erreur),
        )

    def compteurs(self) -> dict[str, int]:
        valeurs = {s: 0 for s in STATUTS}
        for row in self._query("SELECT statut, COUNT(*) AS n FROM contacts GROUP BY statut"):
            valeurs[row["statut"]] = row["n"]
        valeurs["total"] = sum(valeurs[s] for s in STATUTS)
        return valeurs

    def envoyes_aujourdhui(self) -> int:
        debut = date.today().isoformat()
        rows = self._query(
            "SELECT COUNT(*) AS n FROM journal WHERE resultat = 'envoye' AND quand >= ?", (debut,)
        )
        return rows[0]["n"]

    def journal(self, limite: int = 20) -> list[sqlite3.Row]:
        return self._query("SELECT * FROM journal ORDER BY id DESC LIMIT ?", (limite,))

    def exporter_csv(self) -> str:
        sortie = io.StringIO()
        champs = list(CHAMPS_CONTACT) + ["statut", "envoye_le", "erreur", "notes"]
        ecrivain = csv.writer(sortie)
        ecrivain.writerow(champs)
        for row in self.contacts():
            ecrivain.writerow([row[c] or "" for c in champs])
        return sortie.getvalue()

    # ------------------------------------------------------------------ CV
    @property
    def chemin_cv(self) -> Path | None:
        nom = self.reglage("cv_nom")
        if not nom:
            return None
        chemin = self.dossier / "cv" / nom
        return chemin if chemin.exists() else None

    def enregistrer_cv(self, nom: str, contenu: bytes) -> None:
        dossier = self.dossier / "cv"
        dossier.mkdir(exist_ok=True)
        nom = Path(nom).name or "CV.pdf"
        for ancien in dossier.glob("*"):
            ancien.unlink()
        (dossier / nom).write_bytes(contenu)
        self.definir("cv_nom", nom)
