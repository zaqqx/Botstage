# 📧 BotStage

Envoie tes candidatures de stage (message personnalisé + CV) à une liste d'entreprises, et **gère tout depuis un tableau de bord** dans ton navigateur : contacts, message, réglages, envoi et suivi.

![Tableau de bord](docs/tableau-de-bord.png)

## 🚀 Lancer BotStage

Il faut **Python 3.10 ou plus** ([télécharger](https://www.python.org/downloads/)).

```bash
git clone https://github.com/zaqqx/Botstage.git
cd Botstage
```

- **Windows** : double-clique sur `lancer.bat`
- **macOS / Linux** : `./lancer.sh`

Le premier lancement installe ce qu'il faut (Flask) dans un dossier `.venv`, puis ouvre le dashboard sur http://127.0.0.1:5000.

<details>
<summary>Lancement manuel</summary>

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt   # Windows : .venv\Scripts\pip ...
.venv/bin/python -m botstage                # options : --port 5001 --dossier chemin --sans-navigateur
```
</details>

## 🧭 Première utilisation (5 minutes)

Le tableau de bord affiche une liste « Avant d'envoyer » avec un bouton **Corriger** pour chaque point manquant :

1. **Réglages** : ton adresse email (Gmail, Outlook, Yahoo et iCloud sont reconnus automatiquement), ton nom, ton **mot de passe d'application** (lien direct affiché) et ton CV en PDF. Clique sur **Enregistrer et tester la connexion**.
2. **Message** : écris ton sujet et ton texte, avec un aperçu en direct. Les variables `{entreprise}`, `{contact}`, `{poste}`, `{ville}` sont remplacées pour chaque entreprise. Ajoute une valeur par défaut avec `|` : `Bonjour {contact|Madame, Monsieur},`
3. **Contacts** : ajoute-les un par un, importe un CSV (voir [`exemples/contacts.csv`](exemples/contacts.csv)) ou colle une liste depuis Excel. Doublons et adresses invalides sont écartés.
4. **📨 M'envoyer un test** pour vérifier le rendu dans ta boîte.
5. **🚀 Lancer l'envoi** : barre de progression, pause à tout moment, résumé des échecs.

### Mot de passe d'application Gmail

Ce n'est **pas** ton mot de passe habituel. Active la validation en 2 étapes sur ton compte Google, puis crée un mot de passe sur https://myaccount.google.com/apppasswords.

## ✨ Ce que fait BotStage

- **Jamais deux fois la même entreprise** : chaque contact a un statut (À envoyer, Envoyé, Échec, Adresse invalide, A répondu, Ignoré). Relancer un envoi ne reprend que les contacts « À envoyer ».
- **Rien ne part si quelque chose manque** : compte, CV, message, contacts et limite du jour sont vérifiés avant le premier mail.
- **Envoi fiable** : une seule connexion SMTP réutilisée, reconnexion automatique, arrêt immédiat si le mot de passe est refusé ou si la limite du fournisseur est atteinte, erreurs expliquées en français.
- **Rythme réglable** : pause aléatoire entre deux mails, pause longue régulière, maximum par jour (50 par défaut).
- **Mails propres** : nom d'expéditeur, CV joint en vrai PDF, en-têtes Date / Message-ID / Reply-To.
- **Suivi** : statut modifiable en un clic (ex. « A répondu »), notes par contact, export CSV.
- **Migration automatique** : si tu avais `config`, `email.txt`, `template_message.txt` et `CV.pdf` de l'ancienne version, ils sont importés au premier lancement.

## 🔒 Tes données

Tout reste **sur ton ordinateur**, dans le dossier `donnees/` (ignoré par Git) : base SQLite des contacts, réglages, historique et CV.

- Le dashboard n'écoute que sur `127.0.0.1` et refuse les requêtes venant d'un autre site (jeton anti-CSRF, contrôle de l'hôte).
- Le mot de passe d'application est rangé dans le **trousseau du système** si `keyring` est installé (`pip install keyring`), sinon dans `donnees/botstage.db`.

## 🧪 Développement

```bash
pip install -e ".[dev]"
pytest          # tests (faux serveur SMTP, aucun mail réel)
ruff check .
```

Structure :

```
botstage/
├── __main__.py        # lancement : python -m botstage
├── web.py             # dashboard (Flask)
├── campagne.py        # envoi en arrière-plan : progression, pauses, limite du jour, mail de test
├── envoi_smtp.py      # construction des mails, connexion SMTP, traduction des erreurs
├── storage.py         # SQLite : réglages, contacts, journal, CV
├── modele.py          # variables {entreprise}, {contact|défaut}
├── verifications.py   # contrôles avant envoi
├── fournisseurs.py    # détection Gmail / Outlook / Yahoo / iCloud
├── motdepasse.py      # trousseau système ou stockage local
├── ancien_format.py   # import des fichiers de la v1
├── templates/  static/
tests/                 # pytest
exemples/              # contacts.csv, message.txt
```
