"""
CartIQ Django settings — supports local academic/exhibition SQLite dev,
Phase 1 safe public read-only preview, and Phase 2 PostgreSQL via DATABASE_URL.
"""

import os
from pathlib import Path
import dj_database_url
from django.core.exceptions import ImproperlyConfigured

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in ('true', '1', 'yes', 'on')


def _parse_csv_env(name: str) -> list:
    raw = os.environ.get(name, '')
    return [item.strip() for item in raw.split(',') if item.strip()]


# ── Deployment / Preview Profile Flags ────────────────────────────────────────
CARTIQ_PUBLIC_PREVIEW = _env_bool('CARTIQ_PUBLIC_PREVIEW', False)
CARTIQ_ADMIN_ENABLED = _env_bool('CARTIQ_ADMIN_ENABLED', not CARTIQ_PUBLIC_PREVIEW)
CARTIQ_REQUIRE_POSTGRES = _env_bool('CARTIQ_REQUIRE_POSTGRES', False)
CARTIQ_PREVIEW_READONLY_SQLITE = _env_bool('CARTIQ_PREVIEW_READONLY_SQLITE', True)
CARTIQ_ALLOW_TRYCLOUDFLARE = _env_bool('CARTIQ_ALLOW_TRYCLOUDFLARE', CARTIQ_PUBLIC_PREVIEW)
CARTIQ_COLLECTSTATIC_BUILD = _env_bool('CARTIQ_COLLECTSTATIC_BUILD', False)

# ── Security ──────────────────────────────────────────────────────────────────
_DEV_SECRET_KEY = 'cartiq-dev-key-NOT-for-production-change-before-deploy'
_BUILD_DUMMY_KEY = 'cartiq-collectstatic-build-only-key-not-valid-at-runtime'
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', _DEV_SECRET_KEY)

DEBUG = _env_bool('DJANGO_DEBUG', False if CARTIQ_PUBLIC_PREVIEW else True)

if CARTIQ_PUBLIC_PREVIEW and DEBUG:
    raise ImproperlyConfigured('DEBUG must be False when CARTIQ_PUBLIC_PREVIEW is enabled.')

if not DEBUG:
    if SECRET_KEY in (_DEV_SECRET_KEY, _BUILD_DUMMY_KEY) and not CARTIQ_COLLECTSTATIC_BUILD:
        raise ImproperlyConfigured(
            'DJANGO_SECRET_KEY environment variable must be set to a secure non-default key when DEBUG is False.'
        )

_allowed_hosts_env = _parse_csv_env('DJANGO_ALLOWED_HOSTS')
if _allowed_hosts_env:
    ALLOWED_HOSTS = _allowed_hosts_env
elif CARTIQ_PUBLIC_PREVIEW:
    ALLOWED_HOSTS = ['localhost', '127.0.0.1']
    if CARTIQ_ALLOW_TRYCLOUDFLARE:
        ALLOWED_HOSTS.append('.trycloudflare.com')
else:
    ALLOWED_HOSTS = ['localhost', '127.0.0.1']

_csrf_origins_env = _parse_csv_env('DJANGO_CSRF_TRUSTED_ORIGINS')
if _csrf_origins_env:
    CSRF_TRUSTED_ORIGINS = _csrf_origins_env
elif CARTIQ_PUBLIC_PREVIEW and CARTIQ_ALLOW_TRYCLOUDFLARE:
    CSRF_TRUSTED_ORIGINS = ['https://*.trycloudflare.com']
else:
    CSRF_TRUSTED_ORIGINS = []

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
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',      # CSRF protection — required for POST
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'shop.middleware.PublicPreviewReadOnlyMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'cartiq.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'shop.context_processors.cart_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'cartiq.wsgi.application'

# ── Database & Environment Isolation ──────────────────────────────────────────
CARTIQ_ENV = os.environ.get('CARTIQ_ENV', 'academic').strip().lower()
if CARTIQ_ENV not in ('academic', 'exhibition'):
    CARTIQ_ENV = 'academic'

_database_url = os.environ.get('DATABASE_URL', '').strip()
if _database_url:
    if CARTIQ_PUBLIC_PREVIEW and not _env_bool('CARTIQ_ALLOW_REMOTE_DB_PREVIEW', False):
        raise ImproperlyConfigured(
            'CARTIQ_PUBLIC_PREVIEW refuses external writable DATABASE_URL connections; '
            'use an isolated read-only SQLite preview snapshot via CARTIQ_DB_PATH.'
        )
    DATABASES = {
        'default': dj_database_url.parse(
            _database_url,
            conn_max_age=int(os.environ.get('DJANGO_CONN_MAX_AGE', '600')),
            conn_health_checks=True,
            ssl_require=_env_bool('DJANGO_DB_SSL_REQUIRE', True),
        )
    }
elif CARTIQ_REQUIRE_POSTGRES and not CARTIQ_COLLECTSTATIC_BUILD:
    raise ImproperlyConfigured(
        'DATABASE_URL must be configured when CARTIQ_REQUIRE_POSTGRES is True (SQLite is disabled in container production).'
    )
else:
    _custom_db_path = os.environ.get('CARTIQ_DB_PATH', '').strip()
    if _custom_db_path:
        _active_db_path = Path(_custom_db_path)
    elif CARTIQ_ENV == 'exhibition':
        _active_db_path = BASE_DIR / 'db_exhibition.sqlite3'
    else:
        _active_db_path = BASE_DIR / 'db.sqlite3'

    if CARTIQ_PUBLIC_PREVIEW and not CARTIQ_COLLECTSTATIC_BUILD:
        _resolved = _active_db_path.resolve()
        _protected = {
            (BASE_DIR / 'db.sqlite3').resolve(),
            (BASE_DIR / 'db_exhibition.sqlite3').resolve(),
        }
        if _resolved in _protected:
            raise ImproperlyConfigured(
                'Public preview mode must target an isolated disposable SQLite snapshot via CARTIQ_DB_PATH, '
                'never the preserved db.sqlite3 or db_exhibition.sqlite3 files.'
            )

    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': _active_db_path,
        }
    }

# ── Session Engine (Signed cookies in read-only preview -> zero DB session writes) ──
if CARTIQ_PUBLIC_PREVIEW:
    SESSION_ENGINE = 'django.contrib.sessions.backends.signed_cookies'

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

# ── Static files & WhiteNoise ─────────────────────────────────────────────────
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'
STORAGES = {
    'default': {
        'BACKEND': 'django.core.files.storage.FileSystemStorage',
    },
    'staticfiles': {
        'BACKEND': 'whitenoise.storage.CompressedStaticFilesStorage',
    },
}

# ── Media files ───────────────────────────────────────────────────────────────
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

# ── Primary key type ─────────────────────────────────────────────────────────
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# ── Session & Production HTTPS Proxy Security ─────────────────────────────────
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = _env_bool('DJANGO_USE_X_FORWARDED_HOST', not DEBUG)
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = False  # Required so frontend Fetch reads csrftoken cleanly
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE = 'Lax'
SESSION_COOKIE_SECURE = _env_bool('DJANGO_SESSION_COOKIE_SECURE', not DEBUG)
CSRF_COOKIE_SECURE = _env_bool('DJANGO_CSRF_COOKIE_SECURE', not DEBUG)
SECURE_SSL_REDIRECT = _env_bool('DJANGO_SECURE_SSL_REDIRECT', not DEBUG)
SECURE_REDIRECT_EXEMPT = [r'^health/?$']
SECURE_HSTS_SECONDS = int(os.environ.get('DJANGO_SECURE_HSTS_SECONDS', '0' if DEBUG else '31536000'))
SECURE_HSTS_INCLUDE_SUBDOMAINS = not DEBUG
SECURE_HSTS_PRELOAD = _env_bool('DJANGO_SECURE_HSTS_PRELOAD', False)
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
