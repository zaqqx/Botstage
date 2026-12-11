import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
import os
import time

# Configuration de l'email
def send_email_with_cv(to_email, subject, message_body, cv_path, from_email, password):
    """
    Envoie un email avec le CV en pièce jointe
    """
    try:
        # Créer le message
        msg = MIMEMultipart()
        msg['From'] = from_email
        msg['To'] = to_email
        msg['Subject'] = subject
        
        # Ajouter le corps du message
        msg.attach(MIMEText(message_body, 'plain', 'utf-8'))
        
        # Ajouter le CV en pièce jointe si le fichier existe
        if os.path.exists(cv_path):
            with open(cv_path, 'rb') as attachment:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(attachment.read())
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename= {os.path.basename(cv_path)}'
                )
                msg.attach(part)
        else:
            print(f"⚠️  Attention: Le CV n'a pas été trouvé à {cv_path}")
        
        # Connexion au serveur SMTP
        # Pour Gmail, utilisez: smtp.gmail.com, port 587
        # Pour Outlook/Hotmail: smtp-mail.outlook.com, port 587
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()  # Sécuriser la connexion
        server.login(from_email, password)
        
        # Envoyer l'email
        text = msg.as_string()
        server.sendmail(from_email, to_email, text)
        server.quit()
        
        print(f"✅ Email envoyé avec succès à {to_email}")
        return True
        
    except Exception as e:
        print(f"❌ Erreur lors de l'envoi à {to_email}: {str(e)}")
        return False


def read_emails_from_file(file_path):
    """
    Lit les emails depuis un fichier txt
    """
    emails = []
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                email = line.strip()
                if email and '@' in email:  # Vérification basique
                    emails.append(email)
        return emails
    except FileNotFoundError:
        print(f"❌ Fichier {file_path} non trouvé")
        return []


def read_template_message(file_path):
    """
    Lit le message template depuis un fichier
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
            # Extraire le sujet (première ligne)
            lines = content.strip().split('\n')
            subject = lines[0] if lines else "Demande de stage"
            # Le reste est le message
            message = '\n'.join(lines[2:]) if len(lines) > 2 else content
            return subject, message
    except FileNotFoundError:
        print(f"❌ Fichier {file_path} non trouvé")
        return "Demande de stage", ""


def read_config(file_path="config"):
    """
    Lit les informations de connexion depuis le fichier config
    """
    try:
        config = {}
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if ':' in line:
                    key, value = line.split(':', 1)
                    config[key.strip()] = value.strip()
        return config.get('email'), config.get('mot_de_passe')
    except FileNotFoundError:
        return None, None


def main():
    """
    Fonction principale
    """
    print("=" * 60)
    print("📧 Script d'envoi d'emails automatique")
    print("=" * 60)
    
    # Configuration
    EMAIL_FILE = "email.txt"
    TEMPLATE_FILE = "template_message.txt"
    CV_PATH = "CV.pdf"
    
    # Lire les informations de connexion depuis config
    from_email, password = read_config()
    
    if from_email and password:
        print(f"\n🔐 Connexion avec: {from_email}")
    else:
        print("\n🔐 Fichier config non trouvé. Saisie manuelle:")
        from_email = input("Votre adresse email: ")
        password = input("Votre mot de passe d'application: ")
    
    print("\n" + "=" * 60)
    print("📄 Informations sur le CV:")
    print("=" * 60)
    cv_path = input(f"Chemin vers votre CV (par défaut: {CV_PATH}): ").strip()
    if not cv_path:
        cv_path = CV_PATH
    
    # Lire le template
    subject, message = read_template_message(TEMPLATE_FILE)
    print(f"\n📝 Sujet: {subject}")
    
    # Lire les emails
    emails = read_emails_from_file(EMAIL_FILE)
    
    if not emails:
        print("\n⚠️  Aucun email trouvé dans le fichier. Veuillez ajouter des emails dans 'email.txt'")
        print("   Format: un email par ligne")
        return
    
    print(f"\n📋 {len(emails)} email(s) trouvé(s)")
    print("=" * 60)
    
    # Confirmation
    response = input(f"\n⚠️  Voulez-vous envoyer {len(emails)} email(s)? (oui/non): ")
    if response.lower() not in ['oui', 'o', 'yes', 'y']:
        print("❌ Envoi annulé")
        return
    
    # Envoyer les emails
    print("\n" + "=" * 60)
    print("📤 Envoi en cours...")
    print("=" * 60 + "\n")
    
    success_count = 0
    for i, email in enumerate(emails):
        if send_email_with_cv(email, subject, message, cv_path, from_email, password):
            success_count += 1
        
        # Cool down entre chaque email (sauf pour le dernier)
        if i < len(emails) - 1:
            # Pause longue tous les 10 emails
            if (i + 1) % 10 == 0:
                import random
                wait_time = random.randint(30, 45)  # Entre 30 et 45 secondes
                print(f"⏳ Pause longue de {wait_time} secondes (après 10 emails)...")
                time.sleep(wait_time)
            else:
                import random
                wait_time = random.randint(5, 10)  # Entre 5 et 10 secondes
                print(f"⏳ Pause de {wait_time} secondes...")
                time.sleep(wait_time)
    
    # Résumé
    print("\n" + "=" * 60)
    print(f"✅ {success_count}/{len(emails)} email(s) envoyé(s) avec succès")
    print("=" * 60)


if __name__ == "__main__":
    main()
