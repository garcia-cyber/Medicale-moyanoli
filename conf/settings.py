import os
from pathlib import Path
import dj_database_url
from dotenv import load_dotenv


# --- CHEMINS ---
BASE_DIR = Path(__file__).resolve().parent.parent


# --- LECTURE DU FICHIER .env ---
# Lit le fichier .env chez toi (sur Render il n'existe pas, et ce n'est pas grave)
load_dotenv(BASE_DIR / '.env')


# --- DÉTECTION DE L'ENVIRONNEMENT ---
# Render ajoute tout seul la variable RENDER : donc si elle existe, on est en production
EN_PRODUCTION = 'RENDER' in os.environ


# --- SÉCURITÉ DE BASE ---
# DEBUG est toujours False en production (impossible de l'activer par erreur)
DEBUG = not EN_PRODUCTION

if EN_PRODUCTION:
  # En production : la clé est OBLIGATOIRE (le site refuse de démarrer sans elle)
  SECRET_KEY = os.environ['SECRET_KEY']
else:
  # En local : clé de test seulement
  SECRET_KEY = 'django-insecure-dev-temporary-key'


# --- HÔTES AUTORISÉS ---
if EN_PRODUCTION:
  ALLOWED_HOSTS = ['medical-moyanoli.onrender.com']
  # Render donne aussi son nom d'hôte dans cette variable
  RENDER_HOST = os.environ.get('RENDER_EXTERNAL_HOSTNAME')
  if RENDER_HOST:
    ALLOWED_HOSTS.append(RENDER_HOST)
  # Nécessaire pour que les formulaires (CSRF) marchent en HTTPS
  CSRF_TRUSTED_ORIGINS = ['https://medical-moyanoli.onrender.com']
else:
  # Local : on accepte tout (localhost, 127.0.0.1, 192.168.1.77...)
  ALLOWED_HOSTS = ['*']


# --- APPLICATIONS ---
INSTALLED_APPS = [
  'django.contrib.admin',
  'django.contrib.auth',
  'django.contrib.contenttypes',
  'django.contrib.sessions',
  'django.contrib.messages',
  'django.contrib.staticfiles',
  'apps',
  'crispy_forms',
  'crispy_bootstrap4',
]


CRISPY_ALLOWED_TEMPLATE_PACKS = "bootstrap4"
CRISPY_TEMPLATE_PACK = "bootstrap4"


# --- MIDDLEWARE ---
MIDDLEWARE = [
  'django.middleware.security.SecurityMiddleware',
  'whitenoise.middleware.WhiteNoiseMiddleware',  # Gère les fichiers statiques en prod
  'django.contrib.sessions.middleware.SessionMiddleware',
  'django.middleware.common.CommonMiddleware',
  'django.middleware.csrf.CsrfViewMiddleware',
  'django.contrib.auth.middleware.AuthenticationMiddleware',
  'django.contrib.messages.middleware.MessageMiddleware',
  'django.middleware.clickjacking.XFrameOptionsMiddleware',
]


ROOT_URLCONF = 'conf.urls'


# --- TEMPLATES ---
TEMPLATES = [
  {
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [BASE_DIR / 'templates'],
    'APP_DIRS': True,
    'OPTIONS': {
      'context_processors': [
        'django.template.context_processors.debug',
        'django.template.context_processors.request',
        'django.contrib.auth.context_processors.auth',
        'django.contrib.messages.context_processors.messages',
      ],
    },
  },
]


WSGI_APPLICATION = 'conf.wsgi.application'


# --- BASE DE DONNÉES ---
# Si DATABASE_URL existe (sur Render) : PostgreSQL sur Neon
# Sinon (chez toi) : SQLite
DATABASE_URL = os.environ.get('DATABASE_URL')

if DATABASE_URL:
  DATABASES = {
    'default': dj_database_url.parse(
      DATABASE_URL,
      conn_max_age=600,         # Garde la connexion ouverte 10 minutes
      conn_health_checks=True,  # Vérifie que la connexion marche encore
    )
  }
else:
  DATABASES = {
    'default': {
      'ENGINE': 'django.db.backends.sqlite3',
      'NAME': BASE_DIR / 'db.sqlite3',
    }
  }


# --- VALIDATION DES MOTS DE PASSE ---
# Toujours activée (local et production)
AUTH_PASSWORD_VALIDATORS = [
  {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
  {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
  {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
  {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]


# --- INTERNATIONALISATION ---
LANGUAGE_CODE = 'fr-fr'
TIME_ZONE = 'Africa/Kinshasa'  # Heure de Kinshasa
USE_I18N = True
USE_TZ = False


DATE_INPUT_FORMATS = [
  '%d/%m/%Y',  # Format jour/mois/année (ex: 15/05/2026)
  '%Y-%m-%d',  # Format standard de la base de données
]


# --- FICHIERS STATIQUES (CSS, JS) ---
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'


# Whitenoise gère les fichiers statiques en production
STORAGES = {
  'default': {
    'BACKEND': 'django.core.files.storage.FileSystemStorage',
  },
  'staticfiles': {
    'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
  },
}


# --- FICHIERS MÉDIAS (Photos, Uploads) ---
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'


# --- AUTHENTIFICATION ---
LOGIN_REDIRECT_URL = '/dashboard/'
LOGIN_URL = '/'
LOGOUT_REDIRECT_URL = '/'


# --- SÉCURITÉ DES COOKIES (toujours actif) ---
SESSION_COOKIE_HTTPONLY = True   # JavaScript ne peut pas lire le cookie de session
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 60 * 60 * 8  # Session de 8 heures maximum
SESSION_EXPIRE_AT_BROWSER_CLOSE = True


# --- SÉCURITÉ EN PRODUCTION ---
if EN_PRODUCTION:
  # Render passe par un proxy : cette ligne évite une boucle de redirection infinie
  SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

  # Tout passe en HTTPS
  SECURE_SSL_REDIRECT = True
  CSRF_COOKIE_SECURE = True
  SESSION_COOKIE_SECURE = True

  # Dit au navigateur de toujours utiliser HTTPS (1 an)
  SECURE_HSTS_SECONDS = 31536000
  SECURE_HSTS_INCLUDE_SUBDOMAINS = True
  SECURE_HSTS_PRELOAD = True

  # Protections supplémentaires
  SECURE_CONTENT_TYPE_NOSNIFF = True
  SECURE_REFERRER_POLICY = 'same-origin'
  X_FRAME_OPTIONS = 'DENY'
else:
  # Sécurité relâchée pour le développement local
  SECURE_SSL_REDIRECT = False
  CSRF_COOKIE_SECURE = False
  SESSION_COOKIE_SECURE = False


DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'