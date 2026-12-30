"""
CartIQ shop app configuration.
Registered in settings.INSTALLED_APPS as 'shop'.

Also installs an engine-level SQLite read-only safety lock (`PRAGMA query_only = ON`)
whenever CARTIQ_PUBLIC_PREVIEW is active against a non-test SQLite snapshot file.
"""

from django.apps import AppConfig
from django.conf import settings
from django.db.backends.signals import connection_created


def enforce_sqlite_readonly_on_preview(sender, connection, **kwargs):
    """Enforce SQLite PRAGMA query_only = ON during strict public preview sessions."""
    if not getattr(settings, 'CARTIQ_PUBLIC_PREVIEW', False):
        return
    if not getattr(settings, 'CARTIQ_PREVIEW_READONLY_SQLITE', True):
        return
    if connection.vendor != 'sqlite':
        return

    db_name = str(connection.settings_dict.get('NAME', '') or '')
    force_in_tests = getattr(settings, 'CARTIQ_ENFORCE_TEST_SQLITE_RO', False)
    if not force_in_tests and (db_name == ':memory:' or 'test_' in db_name.lower() or db_name.startswith('file:memorydb')):
        return

    cursor = connection.cursor()
    try:
        cursor.execute('PRAGMA query_only = ON;')
    finally:
        cursor.close()


class ShopConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'shop'
    verbose_name = 'CartIQ Shop'

    def ready(self):
        connection_created.connect(
            enforce_sqlite_readonly_on_preview,
            dispatch_uid='cartiq_preview_sqlite_query_only',
        )
