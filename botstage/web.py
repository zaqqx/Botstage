"""Dashboard web local de BotStage."""

from __future__ import annotations

import hmac
import os
from pathlib import Path

from flask import (
    Flask,
    Response,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from . import fournisseurs, modele, motdepasse
from .campagne import Campagne, duree_estimee, envoyer_test, parametres_smtp
from .envoi_smtp import ErreurEnvoi, tester_connexion, traduire_erreur
from .storage import A_ENVOYER, STATUTS, Stockage
from .verifications import pret, verifier

HOTES_AUTORISES = {"127.0.0.1", "localhost", "[::1]"}
TAILLE_MAX_CV = 10 * 1024 * 1024


def formater_duree(secondes: int) -> str:
    if secondes < 60:
        return f"{secondes} s"
    minutes = round(secondes / 60)
    if minutes < 60:
        return f"{minutes} min"
    return f"{minutes // 60} h {minutes % 60:02d}"


def creer_app(dossier_donnees: Path | str, fabrique_smtp=None, dormir=None) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = TAILLE_MAX_CV + 1024 * 1024
    stockage = Stockage(Path(dossier_donnees))
    app.secret_key = stockage.secret_session()
    kwargs = {"dormir": dormir} if dormir else {}
    campagne = Campagne(stockage, fabrique_smtp, **kwargs)
    app.extensions["botstage"] = {"stockage": stockage, "campagne": campagne}

    # ----------------------------------------------------------- sécurité
    def jeton_csrf() -> str:
        if "csrf" not in session:
            session["csrf"] = os.urandom(16).hex()
        return session["csrf"]

    @app.before_request
    def proteger():
        # Le dashboard n'est accessible que depuis cet ordinateur (protège du DNS rebinding).
        hote = (request.host or "").rsplit(":", 1)[0]
        if hote not in HOTES_AUTORISES and not app.testing:
            abort(403)
        if request.method == "POST":
            envoye = request.form.get("csrf") or request.headers.get("X-CSRF", "")
            attendu = session.get("csrf", "")
            if not attendu or not hmac.compare_digest(envoye, attendu):
                abort(400, "Jeton de sécurité invalide : recharge la page.")

    @app.context_processor
    def contexte():
        return {
            "csrf": jeton_csrf(),
            "STATUTS": STATUTS,
            "en_cours": campagne.etat.en_cours,
        }

    # ------------------------------------------------------------- pages
    @app.get("/")
    def accueil():
        points = verifier(stockage)
        compteurs = stockage.compteurs()
        restant = max(stockage.entier("limite_jour") - stockage.envoyes_aujourdhui(), 0)
        prochain_lot = min(compteurs[A_ENVOYER], restant)
        return render_template(
            "accueil.html",
            points=points,
            pret=pret(points),
            compteurs=compteurs,
            envoyes_jour=stockage.envoyes_aujourdhui(),
            limite_jour=stockage.entier("limite_jour"),
            prochain_lot=prochain_lot,
            duree=formater_duree(duree_estimee(stockage, prochain_lot)),
            journal=stockage.journal(10),
            etat=campagne.etat.vers_dict(),
        )

    @app.get("/contacts")
    def contacts():
        statut = request.args.get("statut") or None
        recherche = request.args.get("q", "").strip()
        return render_template(
            "contacts.html",
            contacts=stockage.contacts(statut if statut in STATUTS else None, recherche),
            compteurs=stockage.compteurs(),
            statut=statut,
            recherche=recherche,
        )

    @app.post("/contacts/ajouter")
    def contacts_ajouter():
        etat = stockage.ajouter_contact(**request.form.to_dict())
        messages = {
            "ajoute": ("Contact ajouté.", "ok"),
            "doublon": ("Cette adresse est déjà dans ta liste.", "attention"),
            "invalide": ("Adresse email invalide.", "erreur"),
        }
        flash(*messages[etat])
        return redirect(url_for("contacts"))

    @app.post("/contacts/importer")
    def contacts_importer():
        texte = request.form.get("texte", "")
        fichier = request.files.get("fichier")
        if fichier and fichier.filename:
            brut = fichier.read()
            for encodage in ("utf-8-sig", "cp1252", "latin-1"):
                try:
                    texte = brut.decode(encodage)
                    break
                except UnicodeDecodeError:
                    continue
        res = stockage.importer_texte(texte)
        msg = f"{res.ajoutes} contact(s) ajouté(s)"
        if res.doublons:
            msg += f", {res.doublons} déjà présent(s) ignoré(s)"
        if res.invalides:
            msg += f", {len(res.invalides)} adresse(s) invalide(s) : " + ", ".join(res.invalides[:5])
            if len(res.invalides) > 5:
                msg += "…"
        flash(msg + ".", "ok" if res.ajoutes else "attention")
        return redirect(url_for("contacts"))

    @app.get("/contacts/<int:contact_id>")
    def contact_fiche(contact_id: int):
        contact = stockage.contact(contact_id)
        if contact is None:
            abort(404)
        return render_template("contact.html", c=contact)

    @app.post("/contacts/<int:contact_id>")
    def contact_modifier(contact_id: int):
        etat = stockage.modifier_contact(contact_id, **request.form.to_dict())
        if etat == "ok":
            flash("Contact enregistré.", "ok")
            return redirect(url_for("contacts"))
        flash(
            {"invalide": "Adresse email invalide.", "doublon": "Cette adresse existe déjà."}.get(
                etat, "Contact introuvable."
            ),
            "erreur",
        )
        return redirect(url_for("contact_fiche", contact_id=contact_id))

    @app.post("/contacts/<int:contact_id>/statut")
    def contact_statut(contact_id: int):
        stockage.changer_statut(contact_id, request.form.get("statut", ""))
        return redirect(request.referrer or url_for("contacts"))

    @app.post("/contacts/<int:contact_id>/supprimer")
    def contact_supprimer(contact_id: int):
        stockage.supprimer_contact(contact_id)
        flash("Contact supprimé.", "ok")
        return redirect(url_for("contacts"))

    @app.post("/contacts/relancer-echecs")
    def contacts_relancer_echecs():
        n = stockage.remettre_echecs()
        flash(f"{n} contact(s) en échec remis « à envoyer ».", "ok")
        return redirect(url_for("contacts"))

    @app.get("/contacts/export.csv")
    def contacts_export():
        return Response(
            "﻿" + stockage.exporter_csv(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=botstage_contacts.csv"},
        )

    @app.route("/message", methods=["GET", "POST"])
    def message():
        if request.method == "POST":
            stockage.definir("sujet", request.form.get("sujet", "").strip())
            stockage.definir("corps", request.form.get("corps", "").replace("\r\n", "\n").strip())
            inconnues = modele.variables_inconnues(
                request.form.get("sujet", "") + request.form.get("corps", "")
            )
            if inconnues:
                flash(
                    "Message enregistré, mais ces variables sont inconnues : "
                    + ", ".join("{" + v + "}" for v in inconnues),
                    "attention",
                )
            else:
                flash("Message enregistré.", "ok")
            return redirect(url_for("message"))
        r = stockage.reglages()
        return render_template(
            "message.html",
            sujet=r["sujet"],
            corps=r["corps"],
            variables=modele.VARIABLES_CONNUES,
            exemple=stockage.premier_contact(),
        )

    @app.post("/api/apercu")
    def api_apercu():
        donnees = request.get_json(silent=True) or {}
        contact = stockage.premier_contact()
        valeurs = dict(contact) if contact else {}
        return jsonify(
            {
                "sujet": modele.rendre(donnees.get("sujet", ""), valeurs),
                "corps": modele.rendre(donnees.get("corps", ""), valeurs),
                "pour": (contact["entreprise"] or contact["email"]) if contact else "",
                "inconnues": modele.variables_inconnues(
                    donnees.get("sujet", "") + donnees.get("corps", "")
                ),
            }
        )

    @app.route("/reglages", methods=["GET", "POST"])
    def reglages():
        if request.method == "POST":
            f = request.form
            email = f.get("email", "").strip()
            stockage.definir("email", email)
            stockage.definir("nom", f.get("nom", "").strip())
            fournisseur = fournisseurs.detecter(email)
            host = f.get("smtp_host", "").strip() or (fournisseur.host if fournisseur else "")
            port = f.get("smtp_port", "").strip() or (str(fournisseur.port) if fournisseur else "587")
            stockage.definir("smtp_host", host)
            stockage.definir("smtp_port", port if port.isdigit() else "587")
            if f.get("mot_de_passe", "").strip():
                motdepasse.enregistrer(stockage, email, f["mot_de_passe"])
            for cle in (
                "delai_min",
                "delai_max",
                "pause_longue_toutes",
                "pause_longue_min",
                "pause_longue_max",
                "limite_jour",
            ):
                valeur = f.get(cle, "").strip()
                if valeur.isdigit():
                    stockage.definir(cle, valeur)
            cv = request.files.get("cv")
            if cv and cv.filename:
                contenu = cv.read()
                if not contenu.startswith(b"%PDF"):
                    flash("Le CV doit être un fichier PDF.", "erreur")
                    return redirect(url_for("reglages"))
                stockage.enregistrer_cv(cv.filename, contenu)
            if f.get("action") == "tester":
                try:
                    tester_connexion(parametres_smtp(stockage), fabrique_smtp)
                    flash("Réglages enregistrés. Connexion réussie ✅", "ok")
                except ErreurEnvoi as err:
                    flash("Réglages enregistrés, mais la connexion a échoué : " + err.message, "erreur")
            else:
                flash("Réglages enregistrés.", "ok")
            return redirect(url_for("reglages"))
        r = stockage.reglages()
        fournisseur = fournisseurs.detecter(r["email"])
        return render_template(
            "reglages.html",
            r=r,
            fournisseur=fournisseur,
            mdp_present=bool(motdepasse.lire(stockage, r["email"])),
            cv=stockage.chemin_cv,
            dossier=stockage.dossier,
        )

    @app.get("/api/fournisseur")
    def api_fournisseur():
        f = fournisseurs.detecter(request.args.get("email", ""))
        if not f:
            return jsonify({})
        return jsonify({"nom": f.nom, "host": f.host, "port": f.port, "aide": f.aide})

    # -------------------------------------------------------------- envoi
    @app.post("/envoi/demarrer")
    def envoi_demarrer():
        nombre = request.form.get("nombre", "").strip()
        erreur = campagne.demarrer(int(nombre) if nombre.isdigit() else None)
        if erreur:
            flash(erreur, "erreur")
        return redirect(url_for("accueil"))

    @app.post("/envoi/arreter")
    def envoi_arreter():
        campagne.arreter()
        return redirect(url_for("accueil"))

    @app.post("/envoi/test")
    def envoi_test():
        try:
            adresse = envoyer_test(stockage, fabrique_smtp)
            flash(f"Mail de test envoyé à {adresse}. Va vérifier ta boîte de réception.", "ok")
        except ErreurEnvoi as err:
            flash("Le test a échoué : " + err.message, "erreur")
        except Exception as exc:  # noqa: BLE001
            flash("Le test a échoué : " + traduire_erreur(exc).message, "erreur")
        return redirect(request.referrer or url_for("accueil"))

    @app.get("/api/etat")
    def api_etat():
        return jsonify(campagne.etat.vers_dict())

    @app.get("/apercu/<int:contact_id>")
    def apercu_contact(contact_id: int):
        contact = stockage.contact(contact_id)
        if contact is None:
            abort(404)
        r = stockage.reglages()
        return render_template(
            "apercu.html",
            c=contact,
            sujet=modele.rendre(r["sujet"], dict(contact)),
            corps=modele.rendre(r["corps"], dict(contact)),
        )

    return app
