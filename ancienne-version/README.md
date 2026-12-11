# 📧 BotStage - Envoi automatique d'emails

Script Python pour envoyer automatiquement des emails de candidature avec CV à plusieurs entreprises.

## 🚀 Installation

1. **Cloner le repository**
   ```bash
   git clone https://github.com/zaqqx/Botstage.git
   cd Botstage
   ```

2. **Python 3.x requis** - Le script utilise uniquement les modules standards

## 📝 Configuration

### 1. Configurer vos identifiants
Créez un fichier `config` avec vos informations :
```
email :votre.email@gmail.com
mot_de_passe :votre_mot_de_passe_application
```

### 2. Liste des emails
Copiez `email.example.txt` vers `email.txt` et ajoutez les emails (un par ligne) :
```
entreprise1@example.com
entreprise2@example.com
```

### 3. Message template
Copiez `template_message.example.txt` vers `template_message.txt` et personnalisez votre message.  
La première ligne sera le sujet de l'email.

### 4. Ajouter votre CV
Placez votre CV (format PDF) dans le dossier ou spécifiez le chemin lors de l'exécution.

### 5. Gmail - Mot de passe d'application
⚠️ **Gmail nécessite un mot de passe d'application** (pas votre mot de passe habituel)

1. Allez sur https://myaccount.google.com/security
2. Activez la validation en 2 étapes
3. Recherchez "Mots de passe des applications"
4. Générez un nouveau mot de passe pour "Script Python"
5. Utilisez ce mot de passe dans le fichier `config`

## ▶️ Utilisation

```bash
python send_emails.py
```

Le script :
- Demande confirmation avant envoi
- Fait une pause de 5 secondes entre chaque email
- Fait une pause de 1-2 minutes tous les 5 emails

## 📁 Structure

```
Botstage/
├── send_emails.py              # Script principal
├── config                      # Vos identifiants (ignoré par Git)
├── email.txt                   # Liste emails (ignoré par Git)
├── email.example.txt           # Exemple de liste
├── template_message.txt        # Votre message (ignoré par Git)
├── template_message.example.txt # Exemple de message
├── .gitignore                  # Fichiers à ignorer
└── README.md                   # Documentation
```

## ⚠️ Sécurité

Les fichiers sensibles sont ignorés par Git :
- `config` - Identifiants
- `email.txt` - Emails destinataires
- `template_message.txt` - Votre message personnel
- `*.pdf` - CV

## 🔧 Outlook/Hotmail

Pour utiliser Outlook, modifiez la ligne 42 du script :
```python
server = smtplib.SMTP('smtp-mail.outlook.com', 587)
```
