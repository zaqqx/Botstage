"""Message à variables : {entreprise}, {contact|Madame, Monsieur}, etc."""

from __future__ import annotations

import re
from typing import Mapping

VARIABLES_CONNUES = ("email", "entreprise", "contact", "poste", "ville")

_VAR = re.compile(r"\{\s*(\w+)\s*(?:\|([^{}]*))?\}")


def rendre(texte: str, valeurs: Mapping[str, str]) -> str:
    """Remplace chaque {variable} ou {variable|par défaut} par sa valeur."""

    def remplacer(m: re.Match) -> str:
        nom, defaut = m.group(1).lower(), m.group(2)
        valeur = (valeurs.get(nom) or "").strip()
        if valeur:
            return valeur
        return defaut if defaut is not None else ""

    return _VAR.sub(remplacer, texte or "")


def variables_inconnues(texte: str) -> list[str]:
    vues = []
    for m in _VAR.finditer(texte or ""):
        nom = m.group(1).lower()
        if nom not in VARIABLES_CONNUES and nom not in vues:
            vues.append(nom)
    return vues


def variables_sans_defaut(texte: str) -> list[str]:
    """Variables sans valeur par défaut (risque de « Bonjour , »)."""
    vues = []
    for m in _VAR.finditer(texte or ""):
        nom = m.group(1).lower()
        if m.group(2) is None and nom != "email" and nom not in vues:
            vues.append(nom)
    return vues


def lire_ancien_modele(contenu: str) -> tuple[str, str]:
    """Lit l'ancien template_message.txt (ligne 1 = sujet) ou le format 'Sujet: ... / ---'."""
    lignes = (contenu or "").replace("\r\n", "\n").strip("\n").split("\n")
    if not lignes or not lignes[0].strip():
        return "", "\n".join(lignes).strip()
    premiere = lignes[0].strip()
    if premiere.lower().startswith("sujet:") or premiere.lower().startswith("sujet :"):
        sujet = premiere.split(":", 1)[1].strip()
        reste = lignes[1:]
        if reste and reste[0].strip() == "---":
            reste = reste[1:]
    else:
        sujet = premiere
        reste = lignes[1:]
    while reste and not reste[0].strip():
        reste = reste[1:]
    return sujet, "\n".join(reste).strip()
