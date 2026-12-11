import smtplib

from botstage.campagne import Campagne, duree_estimee, envoyer_test
from botstage.envoi_smtp import construire_message, traduire_erreur
from botstage.storage import A_ENVOYER, ENVOYE, INVALIDE
from botstage.verifications import pret, verifier

from .conftest import PDF, FauxSmtp


def campagne(stockage):
    return Campagne(stockage, fabrique_smtp=FauxSmtp, dormir=lambda s: None)


def test_message_construit_proprement():
    msg = construire_message("moi@gmail.com", "Jean Dupont", "rh@acme.fr", "Sujet é", "Corps", ("CV_Élodie.pdf", PDF))
    assert msg["From"] == "Jean Dupont <moi@gmail.com>"
    assert msg["Date"] and msg["Message-ID"]
    pj = next(msg.iter_attachments())
    assert pj.get_content_type() == "application/pdf"
    assert pj.get_filename() == "CV_Élodie.pdf"


def test_verifications_bloquent_si_rien_configure(stockage):
    points = verifier(stockage)
    assert not pret(points)
    assert {p.titre for p in points if not p.ok and p.bloquant} >= {
        "Compte email configuré", "CV ajouté", "Message prêt", "Contacts à envoyer"
    }


def test_refuse_de_lancer_sans_cv(stockage_pret):
    stockage_pret.ajouter_contact(email="a@x.fr")
    (stockage_pret.dossier / "cv" / "CV_Jean.pdf").unlink()
    erreur = campagne(stockage_pret).demarrer(attendre=True)
    assert "CV ajouté" in erreur
    assert FauxSmtp.tous_les_envois() == []


def test_campagne_envoie_personnalise_une_seule_connexion(stockage_pret):
    stockage_pret.ajouter_contact(email="a@x.fr", entreprise="ACME", contact="Mme Martin")
    stockage_pret.ajouter_contact(email="b@x.fr", entreprise="Beta")
    c = campagne(stockage_pret)
    assert c.demarrer(attendre=True) is None
    envois = FauxSmtp.tous_les_envois()
    assert [m["To"] for m in envois] == ["a@x.fr", "b@x.fr"]
    assert envois[0]["Subject"] == "Stage – ACME"
    assert "Bonjour Mme Martin," in envois[0].get_body().get_content()
    assert "Bonjour Madame, Monsieur," in envois[1].get_body().get_content()
    assert len(FauxSmtp.instances) == 1  # une seule connexion
    assert stockage_pret.compteurs()[ENVOYE] == 2
    assert c.etat.message.startswith("Terminé : 2 envoyé(s)")


def test_relance_ne_renvoie_pas_aux_deja_contactes(stockage_pret):
    stockage_pret.ajouter_contact(email="a@x.fr")
    campagne(stockage_pret).demarrer(attendre=True)
    stockage_pret.ajouter_contact(email="b@x.fr")
    campagne(stockage_pret).demarrer(attendre=True)
    assert [m["To"] for m in FauxSmtp.tous_les_envois()] == ["a@x.fr", "b@x.fr"]


def test_limite_journaliere(stockage_pret):
    stockage_pret.definir("limite_jour", "2")
    stockage_pret.importer_texte("a@x.fr\nb@x.fr\nc@x.fr")
    campagne(stockage_pret).demarrer(attendre=True)
    assert len(FauxSmtp.tous_les_envois()) == 2
    assert stockage_pret.compteurs()[A_ENVOYER] == 1
    erreur = campagne(stockage_pret).demarrer(attendre=True)
    assert "Limite du jour" in erreur


def test_mauvais_mot_de_passe_arrete_tout_de_suite(stockage_pret):
    FauxSmtp.mot_de_passe_valide = "autre"
    stockage_pret.importer_texte("a@x.fr\nb@x.fr")
    c = campagne(stockage_pret)
    c.demarrer(attendre=True)
    assert "mot de passe d'application" in c.etat.message
    assert stockage_pret.compteurs()[A_ENVOYER] == 2  # rien n'a été consommé


def test_adresse_refusee_marquee_invalide_et_on_continue(stockage_pret):
    FauxSmtp.refuses = {"a@x.fr"}
    stockage_pret.importer_texte("a@x.fr\nb@x.fr")
    campagne(stockage_pret).demarrer(attendre=True)
    c = stockage_pret.compteurs()
    assert (c[INVALIDE], c[ENVOYE]) == (1, 1)


def test_reconnexion_apres_coupure(stockage_pret):
    FauxSmtp.coupe_apres = 1
    stockage_pret.importer_texte("a@x.fr\nb@x.fr")
    campagne(stockage_pret).demarrer(attendre=True)
    assert stockage_pret.compteurs()[ENVOYE] == 2
    assert len(FauxSmtp.instances) == 2


def test_pause_interrompt_proprement(stockage_pret):
    stockage_pret.importer_texte("a@x.fr\nb@x.fr\nc@x.fr")
    c = Campagne(stockage_pret, fabrique_smtp=FauxSmtp, dormir=lambda s: c.arreter())
    c.demarrer(attendre=True)
    assert len(FauxSmtp.tous_les_envois()) == 1
    assert "pause" in c.etat.message
    assert stockage_pret.compteurs()[A_ENVOYER] == 2


def test_mail_de_test_envoye_a_soi(stockage_pret):
    stockage_pret.ajouter_contact(email="a@x.fr", entreprise="ACME")
    assert envoyer_test(stockage_pret, FauxSmtp) == "moi@gmail.com"
    msg = FauxSmtp.tous_les_envois()[0]
    assert msg["To"] == "moi@gmail.com"
    assert msg["Subject"] == "[TEST] Stage – ACME"
    assert stockage_pret.compteurs()[A_ENVOYER] == 1


def test_traduction_erreurs():
    e = traduire_erreur(smtplib.SMTPAuthenticationError(535, b"bad"))
    assert e.fatale and "mot de passe d'application" in e.message
    e = traduire_erreur(smtplib.SMTPDataError(550, b"Daily user sending limit exceeded"))
    assert e.fatale and "Limite" in e.message


def test_duree_estimee(stockage):
    assert duree_estimee(stockage, 0) == 0
    assert 60 < duree_estimee(stockage, 11) < 200
