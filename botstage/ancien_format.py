"""Import automatique des fichiers de l'ancienne version (config, email.txt, template_message.txt, CV.pdf)."""

from __future__ import annotations

from pathlib import Path

from . import fournisseurs, modele, motdepasse
from .storage import Stockage


def importer(stockage: Stockage, dossier: Path) -> list[str]:
    """Importe ce qui existe dans `dossier`, sans écraser ce qui est déjà configuré."""
    dossier = Path(dossier)
    faits: list[str] = []

    config = dossier / "config"
    if config.is_file() and not stockage.reglage("email"):
        valeurs = {}
        for ligne in config.read_text(encoding="utf-8", errors="replace").splitlines():
            if ":" in ligne:
                cle, val = ligne.split(":", 1)
                valeurs[cle.strip()] = val.strip()
        email = valeurs.get("email", "")
        if email:
            stockage.definir("email", email)
            fournisseur = fournisseurs.detecter(email)
            if fournisseur:
                stockage.definir("smtp_host", fournisseur.host)
                stockage.definir("smtp_port", str(fournisseur.port))
            if valeurs.get("mot_de_passe"):
                motdepasse.enregistrer(stockage, email, valeurs["mot_de_passe"])
            faits.append("identifiants (config)")

    modele_txt = dossier / "template_message.txt"
    if modele_txt.is_file() and not stockage.reglage("corps"):
        sujet, corps = modele.lire_ancien_modele(modele_txt.read_text(encoding="utf-8", errors="replace"))
        stockage.definir("sujet", sujet)
        stockage.definir("corps", corps)
        faits.append("message (template_message.txt)")

    emails = dossier / "email.txt"
    if emails.is_file() and stockage.compteurs()["total"] == 0:
        res = stockage.importer_texte(emails.read_text(encoding="utf-8", errors="replace"))
        if res.ajoutes:
            faits.append(f"{res.ajoutes} contact(s) (email.txt)")

    cv = dossier / "CV.pdf"
    if cv.is_file() and stockage.chemin_cv is None:
        stockage.enregistrer_cv(cv.name, cv.read_bytes())
        faits.append("CV (CV.pdf)")

    return faits
