import os
import smtplib

import pytest

os.environ["BOTSTAGE_SANS_TROUSSEAU"] = "1"

from botstage.storage import Stockage  # noqa: E402

PDF = b"%PDF-1.4\n%fake\n"


class FauxSmtp:
    """Faux serveur SMTP qui enregistre les mails."""

    instances: list["FauxSmtp"] = []
    mot_de_passe_valide = "bon"
    refuses: set[str] = set()
    coupe_apres: int | None = None  # simule une déconnexion après N envois

    def __init__(self, host, port):
        self.host, self.port = host, port
        self.envoyes = []
        self.connecte = False
        self.ferme = False
        FauxSmtp.instances.append(self)

    def login(self, user, password):
        if password != FauxSmtp.mot_de_passe_valide:
            raise smtplib.SMTPAuthenticationError(535, b"5.7.8 Username and Password not accepted")
        self.connecte = True

    def send_message(self, msg):
        if FauxSmtp.coupe_apres is not None and len(self.envoyes) >= FauxSmtp.coupe_apres:
            FauxSmtp.coupe_apres = None
            raise smtplib.SMTPServerDisconnected("coupé")
        if msg["To"] in FauxSmtp.refuses:
            raise smtplib.SMTPRecipientsRefused({msg["To"]: (550, b"no such user")})
        self.envoyes.append(msg)

    def quit(self):
        self.ferme = True

    @classmethod
    def tous_les_envois(cls):
        return [m for s in cls.instances for m in s.envoyes]


@pytest.fixture(autouse=True)
def reinit_faux_smtp():
    FauxSmtp.instances = []
    FauxSmtp.mot_de_passe_valide = "bon"
    FauxSmtp.refuses = set()
    FauxSmtp.coupe_apres = None
    yield


@pytest.fixture
def stockage(tmp_path):
    s = Stockage(tmp_path / "donnees")
    yield s
    s.fermer()


@pytest.fixture
def stockage_pret(stockage):
    stockage.definir("email", "moi@gmail.com")
    stockage.definir("nom", "Jean Dupont")
    stockage.definir("smtp_host", "smtp.gmail.com")
    stockage.definir("smtp_port", "587")
    stockage.definir("mot_de_passe", "bon")
    stockage.definir("sujet", "Stage – {entreprise}")
    stockage.definir("corps", "Bonjour {contact|Madame, Monsieur},\nJe postule chez {entreprise}.")
    stockage.enregistrer_cv("CV_Jean.pdf", PDF)
    return stockage
