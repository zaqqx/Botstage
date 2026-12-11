import io
import re

import pytest

from botstage import ancien_format
from botstage.web import creer_app

from .conftest import PDF, FauxSmtp


@pytest.fixture
def client(tmp_path):
    app = creer_app(tmp_path / "donnees", fabrique_smtp=FauxSmtp, dormir=lambda s: None)
    app.testing = True
    with app.test_client() as c:
        c.stockage = app.extensions["botstage"]["stockage"]
        c.campagne = app.extensions["botstage"]["campagne"]
        yield c


def jeton(client, page="/"):
    html = client.get(page).get_data(as_text=True)
    return re.search(r'name="csrf" content="([0-9a-f]+)"', html).group(1)


def test_pages_s_affichent(client):
    for page in ("/", "/contacts", "/message", "/reglages"):
        assert client.get(page).status_code == 200


def test_post_sans_jeton_refuse(client):
    assert client.post("/contacts/ajouter", data={"email": "a@x.fr"}).status_code == 400


def test_parcours_complet(client):
    t = jeton(client)
    # Réglages : fournisseur détecté automatiquement, CV, test de connexion
    r = client.post(
        "/reglages",
        data={
            "csrf": t, "email": "moi@gmail.com", "nom": "Jean", "mot_de_passe": "bon",
            "limite_jour": "50", "action": "tester",
            "cv": (io.BytesIO(PDF), "CV_Jean.pdf"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert "Connexion réussie" in r.get_data(as_text=True)
    assert client.stockage.reglage("smtp_host") == "smtp.gmail.com"
    assert client.stockage.chemin_cv.name == "CV_Jean.pdf"

    # Message
    client.post("/message", data={"csrf": t, "sujet": "Stage {entreprise}", "corps": "Bonjour {contact|Madame}"})
    apercu = client.post(
        "/api/apercu", json={"sujet": "S {entreprise}", "corps": "{oups}"}, headers={"X-CSRF": t}
    ).get_json()
    assert apercu["inconnues"] == ["oups"]

    # Contacts
    client.post(
        "/contacts/importer",
        data={"csrf": t, "fichier": (io.BytesIO(b"email,entreprise\na@x.fr,ACME\nb@x.fr,Beta\nfaux\n"), "c.csv")},
        content_type="multipart/form-data",
    )
    assert client.stockage.compteurs()["total"] == 2

    # Envoi
    client.post("/envoi/demarrer", data={"csrf": t, "nombre": "1"})
    client.campagne.attendre(5)
    assert [m["To"] for m in FauxSmtp.tous_les_envois()] == ["a@x.fr"]
    etat = client.get("/api/etat").get_json()
    assert etat["reussis"] == 1 and not etat["en_cours"]
    assert "a@x.fr" in client.get("/").get_data(as_text=True)


def test_cv_non_pdf_refuse(client):
    t = jeton(client)
    r = client.post(
        "/reglages",
        data={"csrf": t, "email": "moi@gmail.com", "cv": (io.BytesIO(b"pas un pdf"), "cv.docx")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert "PDF" in r.get_data(as_text=True)
    assert client.stockage.chemin_cv is None


def test_hote_externe_refuse(tmp_path):
    app = creer_app(tmp_path / "d")
    with app.test_client() as c:
        assert c.get("/", headers={"Host": "evil.example:5000"}).status_code == 403
        assert c.get("/", headers={"Host": "127.0.0.1:5000"}).status_code == 200


def test_import_ancienne_version(tmp_path, client):
    (tmp_path / "config").write_text("email : moi@gmail.com\nmot_de_passe : bon\n", encoding="utf-8")
    (tmp_path / "email.txt").write_text("a@x.fr\nb@x.fr\n", encoding="utf-8")
    (tmp_path / "template_message.txt").write_text("Mon sujet\nLigne 1\nLigne 2", encoding="utf-8")
    (tmp_path / "CV.pdf").write_bytes(PDF)
    faits = ancien_format.importer(client.stockage, tmp_path)
    assert len(faits) == 4
    s = client.stockage
    assert s.reglage("smtp_host") == "smtp.gmail.com"
    assert (s.reglage("sujet"), s.reglage("corps")) == ("Mon sujet", "Ligne 1\nLigne 2")
    assert s.compteurs()["total"] == 2
    # Ne réimporte pas une deuxième fois
    assert ancien_format.importer(s, tmp_path) == []
