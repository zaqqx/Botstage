# BotStage : contexte du projet et plan d'amélioration

> Analyse faite le 11/12/2026 sur le commit `b4e254d` (branche par défaut de https://github.com/zaqqx/Botstage).
> Code (version dashboard) : `/mnt/project-files/botstage/` ; ancienne version dans `ancienne-version/`

---

## 1. À quoi sert le projet

BotStage est un script Python en ligne de commande qui envoie **le même email de candidature de stage, avec le CV en pièce jointe, à une liste d'entreprises**. Il se connecte au SMTP de Gmail (mot de passe d'application) et espace les envois pour éviter d'être bloqué.

## 2. Stack

- Python 3, **bibliothèque standard uniquement** (`smtplib`, `email.mime`, `time`, `random`, `os`).
- SMTP Gmail `smtp.gmail.com:587` + STARTTLS (Outlook possible en modifiant le code à la main).
- Aucune dépendance, aucun test, aucune CI, pas de licence.

## 3. Structure

```
Botstage/
├── send_emails.py                # tout le code (≈190 lignes)
├── config.exemple                # modèle de fichier d'identifiants ("email : ..." / "mot_de_passe : ...")
├── email.example.txt             # modèle de liste de destinataires (1 email par ligne)
├── template_message.example.txt  # modèle de message (ligne 1 = sujet, ligne 2 vide, reste = corps)
├── README.md
└── .gitignore                    # ignore config, email.txt, template_message.txt, *.pdf
```

Fichiers attendus à l'exécution (non versionnés) : `config`, `email.txt`, `template_message.txt`, `CV.pdf`.

## 4. Fonctionnement (`send_emails.py`)

1. `read_config()` lit `config` (format `clé : valeur`). S'il manque, demande email + mot de passe au clavier.
2. Demande le chemin du CV (défaut `CV.pdf`).
3. `read_template_message()` : ligne 1 = sujet, lignes 3+ = corps.
4. `read_emails_from_file()` : une adresse par ligne, garde celles qui contiennent `@`.
5. Demande confirmation (`oui/o/yes/y`).
6. Pour chaque adresse, `send_email_with_cv()` **ouvre une nouvelle connexion SMTP, se logue, envoie, ferme**.
7. Pause aléatoire de 5 à 10 s entre deux envois, et de 30 à 45 s tous les 10 envois.
8. Affiche `X/N email(s) envoyé(s)`.

Historique : 2 commits (18/02/2026), le second a modifié les temporisations.

---

## 5. Améliorations, par priorité

### 🔴 P0 : bugs et risques à corriger d'abord

| # | Problème | Où | Correction proposée |
|---|---|---|---|
| 1 | **Envoi d'un email vide** si `template_message.txt` est absent : le script continue avec le sujet « Demande de stage » et un corps vide. | `read_template_message`, `main` | Arrêter le script si le template manque ou si le corps est vide. |
| 2 | **Envoi sans CV** si le chemin est faux : simple avertissement répété à chaque email, puis envoi quand même. | `send_email_with_cv` | Vérifier le CV **une seule fois avant** la confirmation et refuser de continuer s'il manque. |
| 3 | **Aucune mémoire des envois** : relancer le script (après un crash ou en ajoutant des adresses) renvoie la candidature à toutes les entreprises déjà contactées. Très mauvaise image. | `main` | Journal `envoyes.csv` (email, date, statut, erreur) et sauter les adresses déjà traitées. |
| 4 | **Parsing du template fragile** : si la ligne 2 n'est pas vide, la 1ʳᵉ ligne du corps est perdue ; si le fichier fait ≤ 2 lignes, le sujet est recopié dans le corps. | `read_template_message` | Format explicite (`Sujet: ...` en en-tête, puis corps) ou séparateur `---`. |
| 5 | **Mot de passe affiché à l'écran** lors de la saisie manuelle. | `main` (l.131) | `getpass.getpass()`. |
| 6 | **Une connexion + login SMTP par email** : lent, et des logins répétés ressemblent à un comportement suspect pour Gmail. | `send_email_with_cv` | Ouvrir une connexion au début (`with smtplib.SMTP(...) as s`), réutiliser, reconnecter seulement en cas de coupure. |
| 7 | **Erreur d'authentification traitée comme un échec d'envoi** : avec un mauvais mot de passe, le script essaie toutes les adresses et attend entre chaque. | `except Exception` | Tester le login avant la boucle ; distinguer `SMTPAuthenticationError` (stop), `SMTPRecipientsRefused` (adresse invalide, on continue), `SMTPServerDisconnected` (reconnexion). |
| 8 | **README en désaccord avec le code** : il annonce 5 s entre emails et 1 à 2 min tous les 5 ; le code fait 5 à 10 s et 30 à 45 s tous les 10. Il renvoie aussi à « la ligne 42 » pour Outlook (c'est la 41). | README | Mettre le README à jour, et rendre ces valeurs configurables. |

### 🟠 P1 : qualité des emails (délivrabilité, rendu)

9. **Pièce jointe mal typée** : `application/octet-stream` et `filename= CV.pdf` (espace, pas d'encodage des accents). Utiliser `email.message.EmailMessage` + `add_attachment(data, maintype="application", subtype="pdf", filename=...)`, qui gère tout proprement.
10. **En-têtes manquants** : ajouter `Date`, `Message-ID` (`email.utils.make_msgid`), `Reply-To`, et un nom d'expéditeur (`"Prénom Nom <email>"`). Utiliser `server.send_message(msg)` au lieu de `sendmail(..., as_string())`.
11. **Email identique pour tout le monde** : c'est le plus gros frein au taux de réponse, et Gmail repère les messages en masse identiques. Passer d'un `.txt` d'adresses à un **CSV** (`email, entreprise, contact, poste, ville`) et utiliser des variables dans le template (`{entreprise}`, `{contact}`, avec une formule par défaut si vide).
12. **Version HTML** en plus du texte brut (`multipart/alternative`) pour une signature propre, avec liens LinkedIn et GitHub.
13. **Dédoublonnage et validation** des adresses (minuscules, `email.utils.parseaddr`, regex simple, doublons retirés et signalés).
14. **Limites Gmail** : un compte Gmail personnel est plafonné à environ 500 destinataires par jour. Ajouter un plafond quotidien configurable (ex. 50 à 100/jour, ce qui reste raisonnable pour des candidatures) et reprendre le lendemain grâce au journal du point 3.

### 🟡 P2 : architecture et ergonomie

15. **Configuration** : remplacer le format maison `config` par un `.env` (`python-dotenv`) ou un `config.toml` (`tomllib`, stdlib en 3.11+) : SMTP host/port, expéditeur, chemins, délais, plafond journalier. Encore mieux pour le mot de passe : le trousseau du système (`keyring`). Le fichier exemple s'appelle `config.exemple` alors que les autres utilisent `.example` : harmoniser.
16. **Fournisseur SMTP configurable** (Gmail, Outlook, OVH, etc.) au lieu d'éditer le code. À noter : Microsoft retire progressivement l'authentification SMTP par mot de passe sur Outlook.com, l'astuce Outlook du README est donc à revérifier.
17. **CLI avec `argparse`** : `--dry-run` (affiche ce qui serait envoyé, sans rien envoyer), `--test` (s'envoie l'email à soi-même pour vérifier le rendu), `--limit N`, `--cv`, `--contacts`, `--template`, `--yes`.
18. **Découper le code** en modules : `config.py`, `contacts.py`, `template.py`, `mailer.py`, `journal.py`, `cli.py`. Retirer les `import random` dans la boucle, ajouter des type hints, remplacer les `print` par `logging` (console + fichier `botstage.log`).
19. **Prévisualisation** avant confirmation : afficher le premier email complet (sujet, corps personnalisé, nom de la PJ, taille).
20. **Envoi aux heures ouvrées** : option pour n'envoyer que du lundi au vendredi, 8h à 18h (les candidatures reçues la nuit sont moins lues), éventuellement via un planificateur (cron ou Planificateur de tâches Windows).

### 🟢 P3 : fonctionnalités pour aller plus loin

21. **Suivi des candidatures** : passer le journal en SQLite (`entreprise, email, date_envoi, statut, date_relance, réponse`) avec une commande `botstage status` qui affiche un récap.
22. **Relances automatiques** : après X jours sans réponse, envoyer un email de relance (template dédié) en réponse au premier (`In-Reply-To` / `References`) pour rester dans le même fil.
23. **Détection des réponses** via IMAP (lecture de la boîte de réception) : marquer « répondu », arrêter les relances, repérer les bounces (adresse inexistante) et les retirer de la liste.
24. **Plusieurs templates / CV** selon le type d'entreprise ou de poste (colonne `template` dans le CSV).
25. **Gmail API avec OAuth2** au lieu du mot de passe d'application : plus sûr, et les emails envoyés apparaissent proprement dans « Envoyés ».
26. **Interface** : petite interface web locale (Flask/FastAPI) ou TUI (`textual`) pour gérer contacts, templates et suivi. Optionnel, la CLI suffit largement.
27. **Lien de désinscription / mention** en bas de mail (« si vous ne souhaitez plus être contacté, répondez STOP ») : bonne pratique RGPD pour de la prospection, et respect de la mention à l'arrêt.

### 🔵 Tests, outillage, livraison

28. **Tests `pytest`** : parsing du template, lecture de la config, lecture/dédoublonnage des contacts, construction du message (sujet, PJ, encodage UTF‑8), logique de reprise. SMTP simulé avec `unittest.mock` ou un serveur local `aiosmtpd`.
29. **Qualité** : `ruff` (lint + format), `mypy`, `pre-commit`.
30. **CI GitHub Actions** : lint + tests sur Python 3.10 à 3.13 à chaque push.
31. **Packaging** : `pyproject.toml` avec un point d'entrée `botstage`, installable via `pipx install .` ; `requirements.txt` si des dépendances sont ajoutées.
32. **Repo** : ajouter une `LICENSE` (MIT), un `CHANGELOG`, des messages de commit plus descriptifs, une section « Dépannage » dans le README (erreur 535 = mauvais mot de passe d'application, etc.), un exemple de CSV.
33. **Sécurité du repo** : le `.gitignore` est correct ; ajouter `.env`, `*.log`, `envoyes.csv`, `*.db` quand ces fichiers apparaîtront, pour ne jamais publier ses contacts ni ses identifiants.

---

## 6. Ordre de travail conseillé

1. **Fiabiliser** (P0 #1 à #8) : un seul PR, petit, qui évite les doublons et les emails vides. C'est le plus urgent.
2. **Mieux écrire les emails** (P1 #9 à #14) : CSV + personnalisation + `EmailMessage` + plafond journalier.
3. **Restructurer** (P2) avec la CLI `--dry-run/--test`, la config `.env`/TOML et les tests (#28 à #30) en même temps.
4. **Suivi et relances** (P3 #21 à #23) : c'est ce qui transforme le script en vrai outil de recherche de stage.

---

## 7. Audit : rendre BotStage plus efficace et plus simple à utiliser

> Ajouté le 11/12/2026. Cette section complète les sections 5 et 6 en se concentrant sur l'expérience utilisateur (installation, configuration, lancement, retours, erreurs) et sur l'efficacité.

### 7.1 Le parcours actuel, étape par étape

Aujourd'hui, pour envoyer sa première candidature, il faut :

1. Cloner le repo et vérifier qu'on a Python 3.
2. Créer `config` à la main (le modèle s'appelle `config.exemple`, alors que le README dit de « créer » le fichier) avec un format maison `email : ...` sans retour si une faute de frappe est faite.
3. Aller sur la page sécurité Google, activer la double authentification, générer un mot de passe d'application. Aucun moyen de **tester** que ça marche avant de lancer un vrai envoi.
4. Copier `email.example.txt` vers `email.txt` et y coller des adresses.
5. Copier `template_message.example.txt` vers `template_message.txt` en respectant une règle implicite (ligne 1 = sujet, ligne 2 vide).
6. Déposer le CV et **retaper son chemin à chaque lancement** (ou le nommer exactement `CV.pdf`).
7. Pour Outlook : **modifier le code Python**.
8. Lancer, confirmer, puis attendre devant le terminal sans savoir combien de temps ça va prendre.

**Bilan : 8 étapes, 3 fichiers à créer à la main, 1 modification de code possible, 0 vérification avant l'envoi réel.** Chaque erreur se découvre au moment d'envoyer, donc devant les entreprises.

### 7.2 Points de friction (UX)

| # | Friction | Effet pour l'utilisateur |
|---|---|---|
| U1 | Aucune installation guidée, fichiers à copier/renommer à la main | Découragement au premier lancement, fautes de nom de fichier |
| U2 | Aucun moyen de vérifier la config sans envoyer | Le premier essai se fait sur de vraies entreprises |
| U3 | Pas d'aperçu du mail final avant l'envoi | On découvre une coquille ou un sujet vide trop tard |
| U4 | Chemin du CV demandé à chaque lancement | Répétitif, source d'erreurs |
| U5 | Questions interactives obligatoires (`input`) | Impossible d'automatiser ou de planifier un envoi |
| U6 | Messages d'erreur bruts de `smtplib` en anglais (ex. `(535, b'5.7.8 Username and Password not accepted')`) | On ne sait pas quoi faire pour corriger |
| U7 | Pas de durée estimée ni de progression claire | Pour 100 mails : environ 20 minutes d'attente à l'aveugle |
| U8 | `Ctrl+C` = tout est perdu, et relancer renvoie à tout le monde | Peur d'interrompre, risque de doublons |
| U9 | Résumé final réduit à `X/N envoyés`, sans dire lesquels ont échoué ni pourquoi | Impossible de corriger et relancer seulement les échecs |
| U10 | Fichiers éparpillés à la racine du code (config, contacts, message, CV) | On mélange le programme et ses données ; mise à jour du repo délicate |
| U11 | Changer de fournisseur email = modifier le code | Bloquant pour un utilisateur non développeur |

### 7.3 Points d'efficacité

| # | Constat | Gain possible |
|---|---|---|
| E1 | Connexion + login SMTP **à chaque mail** (≈ 1 à 2 s et un login répété que Gmail juge suspect) | Une seule connexion réutilisée : plus rapide et moins de blocages |
| E2 | Un mauvais mot de passe fait tourner toute la liste avec les pauses | Test de connexion en 2 s avant de commencer |
| E3 | Le CV est relu depuis le disque pour chaque mail | Lire le PDF une fois, le réutiliser |
| E4 | Les adresses invalides, doublons et déjà contactées sont quand même tentées | Filtrage avant l'envoi : moins de pauses inutiles, moins de bounces |
| E5 | Le terminal reste bloqué pendant toute la session | Mode « en arrière-plan / planifié » qui envoie X mails par jour tout seul |
| E6 | Aucune donnée sur ce qui a marché | Historique = base pour les relances, qui rapportent souvent plus que le premier envoi |

### 7.4 L'expérience cible

Objectif : **3 commandes pour la première candidature, 1 seule ensuite**, et aucune erreur découverte devant une entreprise.

```text
$ botstage init
👋 Bienvenue ! On configure BotStage en 1 minute.
  Ton adresse email : jean.dupont@gmail.com
  → Gmail détecté (smtp.gmail.com:587)
  Mot de passe d'application (lien : https://myaccount.google.com/apppasswords) : ••••••••••••••••
  → Connexion testée ✅
  CV trouvé dans le dossier : CV_Jean_Dupont.pdf (182 Ko) ✅
  Ton nom pour la signature : Jean Dupont
✔ Dossier ~/BotStage prêt : contacts.csv, message.txt, CV_Jean_Dupont.pdf
  Prochaine étape : remplis contacts.csv puis lance « botstage test »

$ botstage test
📨 Mail d'essai envoyé à jean.dupont@gmail.com (avec les variables du 1er contact). Va vérifier le rendu.

$ botstage send
📋 42 contacts : 35 nouveaux · 5 déjà contactés (ignorés) · 1 doublon · 1 adresse invalide (ligne 18)
⏱  Durée estimée : ~6 min · limite du jour : 35/50
👀 Aperçu (Capgemini) :
   Sujet : Candidature stage développement – Capgemini
   Bonjour Madame Martin, ...
Envoyer ces 35 mails ? [o/N] o
[████████████░░░░░░░░] 21/35  ✅ 20  ❌ 1  · prochain dans 7 s · Ctrl+C pour mettre en pause
...
✔ Terminé : 34 envoyés, 1 échec (adresse refusée : contact@exemple.fr). Détails dans historique.csv

$ botstage status
Envoyés : 74 · Réponses : 6 · À relancer cette semaine : 18
```

Principes derrière cette expérience :

- **Un dossier de travail unique** (`~/BotStage` ou le dossier courant) séparé du code, avec seulement 3 fichiers à toucher : `contacts.csv`, `message.txt`, le CV. Les identifiants vont dans le trousseau du système (`keyring`) ou un `.env`, jamais dans le dossier partagé.
- **Assistant `init`** : détecte le fournisseur depuis le domaine de l'email (gmail.com, outlook.fr, etc.), donne le lien direct pour le mot de passe d'application, **teste la connexion tout de suite**, repère le PDF présent, crée les fichiers exemples.
- **`check`** (appelé automatiquement par `send`) : config, connexion, CV, message (sujet non vide, variables connues), contacts (format, doublons, déjà contactés). Tout est signalé **avant** le premier envoi, avec le numéro de ligne.
- **`test`** : envoie le mail personnalisé à soi-même. C'est l'étape qui remplace « tester sur de vraies entreprises ».
- **`send`** : récapitulatif + aperçu + durée estimée + confirmation, barre de progression, `Ctrl+C` qui met en pause proprement, reprise automatique au lancement suivant, résumé final avec les échecs et leur cause. `--yes` pour l'utiliser dans une tâche planifiée.
- **`status`** puis plus tard `relance` : suivi des candidatures.
- **Erreurs traduites et actionnables**, par exemple :

| Erreur SMTP | Message affiché |
|---|---|
| 535 / `SMTPAuthenticationError` | « Mot de passe refusé. Utilise un mot de passe d'application, pas ton mot de passe Gmail : https://myaccount.google.com/apppasswords » |
| 550 / `SMTPRecipientsRefused` | « Adresse refusée par le serveur : X. Elle est marquée invalide et ne sera plus tentée. » |
| 421 / 4.7.0 / limite atteinte | « Gmail limite les envois pour aujourd'hui. Arrêt propre, reprise possible demain. » |
| `SMTPServerDisconnected`, timeout | Reconnexion automatique (3 essais), puis pause propre |

### 7.5 Formats de fichiers simplifiés

**`contacts.csv`** (ouvrable dans Excel / LibreOffice / Google Sheets) :

```csv
email,entreprise,contact,poste
rh@capgemini.com,Capgemini,Madame Martin,développement
jobs@startup.io,Startup.io,,data
```

Les colonnes vides sont permises. Le format `email.txt` actuel (une adresse par ligne) reste accepté pour ne rien casser.

**`message.txt`** avec un en-tête explicite au lieu de « ligne 1 = sujet » :

```text
Sujet: Candidature stage {poste} – {entreprise}
---
Bonjour {contact|Madame, Monsieur},

Je vous contacte au sujet d'un stage en {poste|développement} au sein de {entreprise}...
```

`{variable|valeur par défaut}` évite les « Bonjour , » quand une case est vide. `check` signale toute variable inconnue.

### 7.6 Choix techniques recommandés

- **Garder Python et rester léger** : 2 dépendances seulement, `rich` (couleurs, tableaux, barre de progression) et `keyring` (mot de passe sécurisé), plus `argparse` et `tomllib`/`csv` de la bibliothèque standard. Pas de framework web.
- **Installation en une commande** : `pipx install git+https://github.com/zaqqx/Botstage` donne la commande `botstage` partout. En option, un `.exe` Windows via PyInstaller pour quelqu'un qui n'a pas Python.
- **Envoi planifié** : `botstage send --yes --limit 30` dans le Planificateur de tâches Windows ou `cron`, pour envoyer 30 mails chaque matin de semaine sans y penser.

### 7.7 Plan étape par étape

Chaque étape est une PR indépendante et utilisable seule.

| Étape | Contenu | Résout | Taille |
|---|---|---|---|
| 1. Fiabiliser | Arrêt si message vide ou CV absent, test de connexion avant la boucle, une seule connexion SMTP, `getpass`, `historique.csv` + saut des déjà contactés, `Ctrl+C` propre, résumé des échecs, README corrigé | P0 #1-8, U2 (partiel), U8, U9, E1-E3 | Petite |
| 2. Formats simples | `contacts.csv` + variables avec valeur par défaut, `message.txt` avec `Sujet:`, `EmailMessage` (vrai PDF, en-têtes), dédoublonnage et validation, compatibilité `email.txt` | P1 #9-13, U3 (partiel), E4 | Moyenne |
| 3. Commandes et assistant | Découpage en modules, CLI `init / check / test / send / status`, config TOML + `keyring`, détection du fournisseur, dossier de travail, `rich` (progression, durée estimée, aperçu), erreurs traduites | U1, U3-U7, U10, U11, P2 #15-19 | Moyenne à grosse |
| 4. Tests et outillage | pytest + faux SMTP, ruff, CI GitHub Actions, `pyproject.toml` + installation `pipx` | #28-31 | Petite à moyenne |
| 5. Envoi planifié | Limite journalière, heures ouvrées, `--yes`, doc pour le Planificateur Windows / cron | #14, #20, E5 | Petite |
| 6. Suivi et relances | `status`, relances dans le même fil, détection des réponses et bounces par IMAP | #21-23, E6 | Grosse |

**Recommandation :** faire les étapes 1 et 2 d'abord. Elles suppriment les risques (mails vides, doublons) et donnent déjà l'essentiel du gain en simplicité (un CSV et un message lisibles), sans changer la façon de lancer le script. L'étape 3 apporte ensuite l'expérience « 3 commandes ».

---

## 8. Version 2 : dashboard (11/12/2026)

Réalisé sur la branche locale `dashboard` (commit `57febb5`), pas encore poussée sur GitHub. Code à jour directement dans `/mnt/project-files/botstage/` (v1 rangée dans `ancienne-version/`), archive `botstage-dashboard.zip`, patch `dashboard.patch`.

- `send_emails.py` remplacé par une appli Flask locale (`python -m botstage`, ou `lancer.bat` / `lancer.sh`), sur http://127.0.0.1:5000.
- Pages : Tableau de bord (compteurs, vérifications « Avant d'envoyer », envoi avec progression/pause, activité), Contacts (ajout, import CSV/Excel/liste, statuts, notes, export), Message (variables + aperçu en direct, mail de test), Réglages (compte avec détection du fournisseur et test de connexion, CV PDF, rythme, limite par jour).
- Données dans `donnees/botstage.db` (SQLite, ignoré par Git), mot de passe dans le trousseau si `keyring` est installé.
- Couvre les étapes 1, 2, 3 (en version dashboard), 4 et une partie de 5 du plan de la section 7.7. Reste à faire : envoi planifié aux heures ouvrées, relances, détection des réponses IMAP, version HTML des mails.
- 31 tests pytest (faux SMTP), ruff, CI GitHub Actions.
