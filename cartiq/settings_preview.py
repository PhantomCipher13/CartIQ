"""
Strict Phase 1 Public Read-Only Preview settings for CartIQ.

Usage:
    set DJANGO_SETTINGS_MODULE=cartiq.settings_preview
    set DJANGO_SECRET_KEY=<high-entropy-secret>
    set CARTIQ_DB_PATH=<isolated-preview-snapshot.sqlite3>

Guarantees:
- DEBUG = False
- CARTIQ_PUBLIC_PREVIEW = True
- CARTIQ_ADMIN_ENABLED = False (/admin/ removed)
- Signed-cookie sessions (zero DB session writes)
- Enforces an isolated snapshot path (never db.sqlite3 or db_exhibition.sqlite3)
- Enforces HTTPS proxy headers, secure cookies, and HSTS
"""

import os
from pathlib import Path
from django.core.exceptions import ImproperlyConfigured

# Lock mandatory preview environment invariants before loading base settings module
os.environ['CARTIQ_PUBLIC_PREVIEW'] = 'True'
os.environ['DJANGO_DEBUG'] = 'False'
os.environ['CARTIQ_ADMIN_ENABLED'] = 'False'

from .settings import *  # noqa: F401,F403,E402

# Explicit runtime assertions ensuring preview cannot accidentally degrade to dev mode
CARTIQ_PUBLIC_PREVIEW = True
CARTIQ_ADMIN_ENABLED = False
DEBUG = False
SESSION_ENGINE = 'django.contrib.sessions.backends.signed_cookies'
CARTIQ_PREVIEW_READONLY_SQLITE = True
USE_X_FORWARDED_HOST = True
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = int(os.environ.get('DJANGO_SECURE_HSTS_SECONDS', '31536000'))
SECURE_HSTS_INCLUDE_SUBDOMAINS = True

if len(SECRET_KEY) < 32 and not os.environ.get('CARTIQ_COLLECTSTATIC_BUILD'):  # noqa: F405
    raise ImproperlyConfigured('DJANGO_SECRET_KEY must be at least 32 characters in preview/production mode.')

_db_cfg = DATABASES.get('default', {})  # noqa: F405
if _db_cfg.get('ENGINE') != 'django.db.backends.sqlite3':
    raise ImproperlyConfigured('Public preview settings require an isolated SQLite snapshot.')

_preview_db = Path(str(_db_cfg.get('NAME', ''))).resolve()
if not os.environ.get('CARTIQ_COLLECTSTATIC_BUILD') and _preview_db in {
    (BASE_DIR / 'db.sqlite3').resolve(),  # noqa: F405
    (BASE_DIR / 'db_exhibition.sqlite3').resolve(),  # noqa: F405
}:
    raise ImproperlyConfigured('Preview DB must NOT point to db.sqlite3 or db_exhibition.sqlite3.')
