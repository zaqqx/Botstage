"""Détection du serveur SMTP à partir de l'adresse email."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Fournisseur:
    nom: str
    host: str
    port: int
    aide: str  # où obtenir un mot de passe d'application


GMAIL = Fournisseur(
    "Gmail",
    "smtp.gmail.com",
    587,
    "https://myaccount.google.com/apppasswords",
)
OUTLOOK = Fournisseur(
    "Outlook / Hotmail",
    "smtp-mail.outlook.com",
    587,
    "https://account.microsoft.com/security",
)
YAHOO = Fournisseur(
    "Yahoo",
    "smtp.mail.yahoo.com",
    587,
    "https://login.yahoo.com/account/security",
)
ICLOUD = Fournisseur(
    "iCloud",
    "smtp.mail.me.com",
    587,
    "https://account.apple.com",
)

_DOMAINES = {
    "gmail.com": GMAIL,
    "googlemail.com": GMAIL,
    "outlook.com": OUTLOOK,
    "outlook.fr": OUTLOOK,
    "hotmail.com": OUTLOOK,
    "hotmail.fr": OUTLOOK,
    "live.com": OUTLOOK,
    "live.fr": OUTLOOK,
    "msn.com": OUTLOOK,
    "yahoo.com": YAHOO,
    "yahoo.fr": YAHOO,
    "icloud.com": ICLOUD,
    "me.com": ICLOUD,
}


def detecter(email: str) -> Fournisseur | None:
    domaine = (email or "").rsplit("@", 1)[-1].strip().lower()
    return _DOMAINES.get(domaine)
