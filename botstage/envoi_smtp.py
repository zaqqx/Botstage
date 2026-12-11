"""Construction des emails, connexion SMTP et traduction des erreurs."""

from __future__ import annotations

import smtplib
import socket
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr, formatdate, make_msgid
from pathlib import Path


@dataclass
class ParametresSmtp:
    host: str
    port: int
    email: str
    mot_de_passe: str
    nom: str = ""
    timeout: float = 30.0


def construire_message(
    expediteur: str,
    nom_expediteur: str,
    destinataire: str,
    sujet: str,
    corps: str,
    cv: tuple[str, bytes] | None = None,
) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = formataddr((nom_expediteur, expediteur)) if nom_expediteur else expediteur
    msg["To"] = destinataire
    msg["Subject"] = sujet
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain=expediteur.rsplit("@", 1)[-1] or None)
    msg["Reply-To"] = expediteur
    msg.set_content(corps)
    if cv is not None:
        nom, contenu = cv
        msg.add_attachment(contenu, maintype="application", subtype="pdf", filename=nom)
    return msg


def lire_cv(chemin: Path | None) -> tuple[str, bytes] | None:
    if chemin is None or not chemin.exists():
        return None
    return chemin.name, chemin.read_bytes()


class ErreurEnvoi(Exception):
    """Erreur traduite en français. `fatale` = inutile de continuer la campagne."""

    def __init__(self, message: str, fatale: bool = False, adresse_invalide: bool = False):
        super().__init__(message)
        self.message = message
        self.fatale = fatale
        self.adresse_invalide = adresse_invalide


def traduire_erreur(exc: BaseException) -> ErreurEnvoi:
    if isinstance(exc, ErreurEnvoi):
        return exc
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return ErreurEnvoi(
            "Identifiants refusés. Utilise un mot de passe d'application (pas ton mot de passe "
            "habituel) et vérifie l'adresse dans Réglages.",
            fatale=True,
        )
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return ErreurEnvoi(
            "Adresse refusée par le serveur. Le contact est marqué « adresse invalide ».",
            adresse_invalide=True,
        )
    if isinstance(exc, smtplib.SMTPSenderRefused):
        return ErreurEnvoi(
            "Le serveur refuse ton adresse d'expéditeur. Vérifie l'adresse dans Réglages.",
            fatale=True,
        )
    if isinstance(exc, smtplib.SMTPDataError):
        brut = exc.smtp_error or b""
        texte = brut.decode(errors="replace") if isinstance(brut, bytes) else str(brut)
        if exc.smtp_code in (421, 450, 451, 452, 454, 550) and any(
            mot in texte.lower() for mot in ("limit", "quota", "rate", "too many")
        ):
            return ErreurEnvoi(
                "Limite d'envoi atteinte chez ton fournisseur. Arrêt propre : reprends demain.",
                fatale=True,
            )
        return ErreurEnvoi(f"Message refusé par le serveur ({exc.smtp_code}) : {texte[:200]}")
    if isinstance(exc, smtplib.SMTPServerDisconnected):
        return ErreurEnvoi("Connexion coupée par le serveur.")
    if isinstance(exc, (socket.gaierror, ConnectionRefusedError)):
        return ErreurEnvoi(
            "Serveur SMTP introuvable. Vérifie le serveur et le port dans Réglages, et ta connexion internet.",
            fatale=True,
        )
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return ErreurEnvoi("Le serveur ne répond pas (délai dépassé).")
    if isinstance(exc, ssl.SSLError):
        return ErreurEnvoi(
            "Erreur de connexion sécurisée. Essaie le port 587 (ou 465 si ton fournisseur l'exige).",
            fatale=True,
        )
    if isinstance(exc, smtplib.SMTPException):
        return ErreurEnvoi(f"Erreur SMTP : {exc}")
    return ErreurEnvoi(f"Erreur inattendue : {exc}")


class SessionSmtp:
    """Une seule connexion réutilisée pour tous les envois, avec reconnexion automatique."""

    def __init__(self, params: ParametresSmtp, fabrique=None):
        self.params = params
        self._fabrique = fabrique  # pour les tests
        self._serveur: smtplib.SMTP | None = None

    def ouvrir(self) -> None:
        p = self.params
        try:
            if self._fabrique is not None:
                serveur = self._fabrique(p.host, p.port)
            elif p.port == 465:
                serveur = smtplib.SMTP_SSL(
                    p.host, p.port, timeout=p.timeout, context=ssl.create_default_context()
                )
            else:
                serveur = smtplib.SMTP(p.host, p.port, timeout=p.timeout)
                serveur.starttls(context=ssl.create_default_context())
            serveur.login(p.email, p.mot_de_passe)
        except Exception as exc:  # noqa: BLE001
            raise traduire_erreur(exc) from exc
        self._serveur = serveur

    def envoyer(self, msg: EmailMessage) -> None:
        if self._serveur is None:
            self.ouvrir()
        try:
            self._serveur.send_message(msg)
            return
        except (smtplib.SMTPServerDisconnected, ConnectionResetError, BrokenPipeError):
            pass  # on retente une fois après reconnexion
        except Exception as exc:  # noqa: BLE001
            raise traduire_erreur(exc) from exc
        self.fermer()
        self.ouvrir()
        try:
            self._serveur.send_message(msg)
        except Exception as exc:  # noqa: BLE001
            raise traduire_erreur(exc) from exc

    def fermer(self) -> None:
        if self._serveur is not None:
            try:
                self._serveur.quit()
            except Exception:  # noqa: BLE001
                pass
            self._serveur = None

    def __enter__(self) -> "SessionSmtp":
        self.ouvrir()
        return self

    def __exit__(self, *exc) -> None:
        self.fermer()


def tester_connexion(params: ParametresSmtp, fabrique=None) -> None:
    """Lève ErreurEnvoi si la connexion ou l'identification échoue."""
    with SessionSmtp(params, fabrique):
        pass
