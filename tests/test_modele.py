from botstage import modele


def test_rendre_remplace_et_defaut():
    texte = "Bonjour {contact|Madame, Monsieur}, stage chez {entreprise}"
    assert modele.rendre(texte, {"contact": "Mme Martin", "entreprise": "ACME"}) == (
        "Bonjour Mme Martin, stage chez ACME"
    )
    assert modele.rendre(texte, {"contact": " ", "entreprise": "ACME"}) == (
        "Bonjour Madame, Monsieur, stage chez ACME"
    )


def test_rendre_variable_vide_sans_defaut():
    assert modele.rendre("A{poste}B", {}) == "AB"


def test_variables_inconnues_et_sans_defaut():
    texte = "{entreprise} {societe} {contact|X} {poste}"
    assert modele.variables_inconnues(texte) == ["societe"]
    assert modele.variables_sans_defaut(texte) == ["entreprise", "societe", "poste"]


def test_lire_ancien_modele_ligne_vide():
    assert modele.lire_ancien_modele("Sujet A\n\nCorps 1\nCorps 2\n") == ("Sujet A", "Corps 1\nCorps 2")


def test_lire_ancien_modele_sans_ligne_vide_ne_perd_rien():
    # Bug de l'ancienne version : la 1re ligne du corps était perdue
    assert modele.lire_ancien_modele("Sujet A\nCorps 1\nCorps 2") == ("Sujet A", "Corps 1\nCorps 2")


def test_lire_format_sujet_explicite():
    assert modele.lire_ancien_modele("Sujet: Hello\n---\nCorps") == ("Hello", "Corps")
