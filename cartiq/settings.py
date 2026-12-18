"""
CartIQ Django settings — development configuration.

IMPORTANT: This file contains a placeholder SECRET_KEY.
           Do NOT deploy to production without replacing it
           and setting DEBUG = False.

Architecture note:
    Django uses the MTV pattern (Model–Template–View).
    - Model   → shop/models.py     (data schema)
    - Template → shop/templates/   (HTML rendering)
    - View    → shop/views.py      (request handling, business logic)
"""

import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# ── Security ──────────────────────────────────────────────────────────────────
# Default development key. In production, set DJANGO_SECRET_KEY via environment variable.
_DEV_SECRET_KEY = 'cartiq-dev-key-NOT-for-production-change-before-deploy'
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', _DEV_SECRET_KEY)

DEBUG = os.environ.get('DJANGO_DEBUG', 'True').lower() in ('true', '1', 'yes')

_allowed_hosts_env = os.environ.get('DJANGO_ALLOWED_HOSTS')
if _allowed_hosts_env:
    ALLOWED_HOSTS = [h.strip() for h in _allowed_hosts_env.split(',') if h.strip()]
else:
    ALLOWED_HOSTS = ['localhost', '127.0.0.1']

# Production safety check: prevent accidental production deployment with dev key
if not DEBUG and SECRET_KEY == _DEV_SECRET_KEY:
    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY environment variable must be set to a secure key when DEBUG is False."
    )

# ── Application definition ────────────────────────────────────────────────────
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # CartIQ app
    'shop',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',      # CSRF protection — required for POST
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'cartiq.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],  # project-level templates; app templates discovered via APP_DIRS
        'APP_DIRS': True,  # finds shop/templates/ automatically
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                # CartIQ custom: adds cart_item_count to every template context
                'shop.context_processors.cart_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'cartiq.wsgi.application'

# ── Database & Environment Isolation ──────────────────────────────────────────
# Supported profiles:
#   - academic   (default): db.sqlite3 (preserved 15-product Seed Demo fixture)
#   - exhibition          : db_exhibition.sqlite3 (isolated 80-product Innovation Village DB)
# Optional override: CARTIQ_DB_PATH for explicit isolated SQLite verification files.
CARTIQ_ENV = os.environ.get('CARTIQ_ENV', 'academic').strip().lower()
if CARTIQ_ENV not in ('academic', 'exhibition'):
    CARTIQ_ENV = 'academic'

_custom_db_path = os.environ.get('CARTIQ_DB_PATH', '').strip()
if _custom_db_path:
    _active_db_path = Path(_custom_db_path)
elif CARTIQ_ENV == 'exhibition':
    _active_db_path = BASE_DIR / 'db_exhibition.sqlite3'
else:
    _active_db_path = BASE_DIR / 'db.sqlite3'

# SQLite is a file-based relational database — ideal for local academic & exhibition demos.
# Limitation: single concurrent writer; switch to PostgreSQL under multi-user concurrency.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': _active_db_path,
    }
}

# ── Password validation ───────────────────────────────────────────────────────
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# ── Authentication redirects ──────────────────────────────────────────────────
LOGIN_URL = '/login/'
LOGIN_REDIRECT_URL = '/'
LOGOUT_REDIRECT_URL = '/'

# ── Internationalization ──────────────────────────────────────────────────────
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Kolkata'
USE_I18N = True
USE_TZ = True

# ── Static files ──────────────────────────────────────────────────────────────
# Static files (CSS, JS, images bundled with the app)
STATIC_URL = '/static/'
# STATICFILES_DIRS = []  # extra dirs; leave empty; app-level dirs are auto-found

# ── Media files ───────────────────────────────────────────────────────────────
# User-uploaded files (product images in future phases)
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# ── Primary key type ─────────────────────────────────────────────────────────
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ── Session & Production HTTPS Security ──────────────────────────────────────
# Local HTTP dev defaults safely when DEBUG=True; production settings activate when DEBUG=False.
SESSION_COOKIE_HTTPONLY = True   # JS cannot read the session cookie
CSRF_COOKIE_HTTPONLY = False     # JS needs to read the CSRF cookie for Fetch API
SESSION_COOKIE_SECURE = os.environ.get('DJANGO_SESSION_COOKIE_SECURE', 'False' if DEBUG else 'True').lower() in ('true', '1', 'yes')
CSRF_COOKIE_SECURE = os.environ.get('DJANGO_CSRF_COOKIE_SECURE', 'False' if DEBUG else 'True').lower() in ('true', '1', 'yes')
SECURE_SSL_REDIRECT = os.environ.get('DJANGO_SECURE_SSL_REDIRECT', 'False' if DEBUG else 'True').lower() in ('true', '1', 'yes')
SECURE_HSTS_SECONDS = int(os.environ.get('DJANGO_SECURE_HSTS_SECONDS', '0' if DEBUG else '31536000'))
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_HSTS_PRELOAD = os.environ.get('DJANGO_SECURE_HSTS_PRELOAD', 'False').lower() in ('true', '1', 'yes')
