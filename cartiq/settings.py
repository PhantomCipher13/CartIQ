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

from pathlib import Path

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent

# ── Security ──────────────────────────────────────────────────────────────────
# NEVER expose the real key in version control.
# Generate a fresh key with: python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
SECRET_KEY = 'cartiq-dev-key-NOT-for-production-change-before-deploy'

DEBUG = True

ALLOWED_HOSTS = ['localhost', '127.0.0.1']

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

# ── Database ──────────────────────────────────────────────────────────────────
# SQLite is a file-based relational database — perfect for local development.
# Limitation: single concurrent writer; not for production traffic.
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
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

# ── Session ───────────────────────────────────────────────────────────────────
SESSION_COOKIE_HTTPONLY = True   # JS cannot read the session cookie
CSRF_COOKIE_HTTPONLY = False     # JS needs to read the CSRF cookie for Fetch API
