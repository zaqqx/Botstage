"""Mot de passe SMTP : trousseau du système si disponible, sinon base locale."""

from __future__ import annotations

import os
import re

SERVICE = "botstage"

try:  # pragma: no cover - dépend de la machine
    if os.environ.get("BOTSTAGE_SANS_TROUSSEAU"):
        raise ImportError
    import keyring
    from keyring.errors import KeyringError
except ImportError:  # pragma: no cover
    keyring = None
    KeyringError = Exception


def lire(stockage, email: str) -> str:
    if keyring and email:
        try:
            valeur = keyring.get_password(SERVICE, email)
            if valeur:
                return valeur
        except KeyringError:
            pass
    return stockage.reglage("mot_de_passe")


def enregistrer(stockage, email: str, mot_de_passe: str) -> str:
    """Renvoie l'endroit où il a été rangé ('trousseau' ou 'local')."""
    mot_de_passe = mot_de_passe.strip()
    if re.fullmatch(r"[a-z]{4}( [a-z]{4}){3}", mot_de_passe):
        mot_de_passe = mot_de_passe.replace(" ", "")  # Google l'affiche par blocs de 4
    if keyring and email:
        try:
            keyring.set_password(SERVICE, email, mot_de_passe)
            stockage.definir("mot_de_passe", "")
            return "trousseau"
        except KeyringError:
            pass
    stockage.definir("mot_de_passe", mot_de_passe)
    return "local"
