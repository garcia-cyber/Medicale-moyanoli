#!/usr/bin/env bash
set -o errexit

# 1. Installer les dépendances
pip install -r requirements.txt

# 2. Collecter les fichiers statiques (CSS, JS, Images)
python manage.py collectstatic --no-input

# 3. Appliquer les migrations sur Neon
python manage.py migrate

# 4. Création idempotente du superadmin via variables d'environnement Render
python manage.py shell <<'EOF'
import os
from django.contrib.auth import get_user_model

User = get_user_model()
username = os.environ.get("DJANGO_SUPERUSER_USERNAME")
email = os.environ.get("DJANGO_SUPERUSER_EMAIL")
password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")

if username and email and password:
    if not User.objects.filter(username=username).exists():
        User.objects.create_superuser(username=username, email=email, password=password)
        print(f'Superuser "{username}" créé avec succès.')
    else:
        print(f'Le superuser "{username}" existe déjà.')
else:
    print("Variables DJANGO_SUPERUSER_* absentes : création ignorée.")
EOFs