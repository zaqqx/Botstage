"""Vérifications avant envoi : tout est signalé avant le premier mail."""

from __future__ import annotations

from dataclasses import dataclass

from . import modele, motdepasse
from .storage import A_ENVOYER, Stockage


@dataclass
class Point:
    ok: bool
    titre: str
    detail: str = ""
    lien: str = ""
    bloquant: bool = True


def verifier(stockage: Stockage) -> list[Point]:
    r = stockage.reglages()
    points: list[Point] = []

    compte_ok = bool(r["email"] and r["smtp_host"] and motdepasse.lire(stockage, r["email"]))
    points.append(
        Point(
            compte_ok,
            "Compte email configuré",
            r["email"] if compte_ok else "Renseigne ton adresse et ton mot de passe d'application.",
            "/reglages",
        )
    )

    cv = stockage.chemin_cv
    points.append(
        Point(
            cv is not None,
            "CV ajouté",
            f"{cv.name} ({cv.stat().st_size // 1024} Ko)" if cv else "Ajoute ton CV en PDF.",
            "/reglages#cv",
        )
    )

    message_ok = bool(r["sujet"].strip() and r["corps"].strip())
    inconnues = modele.variables_inconnues(r["sujet"] + "\n" + r["corps"])
    if not message_ok:
        detail = "Le sujet ou le texte du message est vide."
    elif inconnues:
        detail = "Variables inconnues : " + ", ".join("{" + v + "}" for v in inconnues)
    else:
        detail = r["sujet"]
    points.append(Point(message_ok and not inconnues, "Message prêt", detail, "/message"))

    a_envoyer = stockage.compteurs()[A_ENVOYER]
    points.append(
        Point(
            a_envoyer > 0,
            "Contacts à envoyer",
            f"{a_envoyer} contact(s) en attente" if a_envoyer else "Aucun contact en attente.",
            "/contacts",
        )
    )

    restant = stockage.entier("limite_jour") - stockage.envoyes_aujourdhui()
    points.append(
        Point(
            restant > 0,
            "Limite du jour",
            f"{max(restant, 0)} envoi(s) encore possible(s) aujourd'hui",
            "/reglages#rythme",
        )
    )

    sans_defaut = modele.variables_sans_defaut(r["sujet"] + "\n" + r["corps"])
    if sans_defaut:
        points.append(
            Point(
                False,
                "Conseil",
                "Ajoute une valeur par défaut aux variables "
                + ", ".join("{" + v + "}" for v in sans_defaut)
                + " (ex. {contact|Madame, Monsieur}) pour les contacts où la case est vide.",
                "/message",
                bloquant=False,
            )
        )
    return points


def pret(points: list[Point]) -> bool:
    return all(p.ok for p in points if p.bloquant)
