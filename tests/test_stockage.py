from botstage.storage import A_ENVOYER, ECHEC, ENVOYE


def test_ajout_dedoublonnage_validation(stockage):
    assert stockage.ajouter_contact(email="RH@Acme.fr ", entreprise="ACME") == "ajoute"
    assert stockage.ajouter_contact(email="rh@acme.fr") == "doublon"
    assert stockage.ajouter_contact(email="pas-une-adresse") == "invalide"
    assert stockage.compteurs()["total"] == 1
    assert stockage.contacts()[0]["email"] == "rh@acme.fr"


def test_import_liste_simple(stockage):
    res = stockage.importer_texte("a@x.fr\nb@y.com\n\na@x.fr\nnimporte quoi\n")
    assert (res.ajoutes, res.doublons, res.invalides) == (2, 1, ["nimporte quoi"])


def test_import_csv_point_virgule_excel(stockage):
    texte = "﻿Email;Entreprise;Contact;Poste\nrh@acme.fr;ACME;Mme Martin;dev\njobs@b.io;B;;data\n"
    res = stockage.importer_texte(texte)
    assert res.ajoutes == 2
    c = stockage.contacts()[0]
    assert (c["entreprise"], c["contact"], c["poste"]) == ("ACME", "Mme Martin", "dev")


def test_statuts_et_compteurs_du_jour(stockage):
    stockage.importer_texte("a@x.fr\nb@x.fr")
    a, b = stockage.contacts()
    stockage.marquer_envoye(a["id"], a["email"])
    stockage.marquer_echec(b["id"], b["email"], "oups")
    c = stockage.compteurs()
    assert (c[ENVOYE], c[ECHEC], c[A_ENVOYER]) == (1, 1, 0)
    assert stockage.envoyes_aujourdhui() == 1
    assert stockage.remettre_echecs() == 1
    assert stockage.compteurs()[A_ENVOYER] == 1


def test_export_csv(stockage):
    stockage.ajouter_contact(email="a@x.fr", entreprise="X")
    lignes = stockage.exporter_csv().splitlines()
    assert lignes[0].startswith("email,entreprise")
    assert lignes[1].startswith("a@x.fr,X")


def test_cv_remplace(stockage):
    stockage.enregistrer_cv("ancien.pdf", b"%PDF-a")
    stockage.enregistrer_cv("../../nouveau.pdf", b"%PDF-b")
    assert stockage.chemin_cv.name == "nouveau.pdf"
    assert len(list((stockage.dossier / "cv").iterdir())) == 1
