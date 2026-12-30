"""
Create an isolated, scrubbed preview SQLite snapshot from db_exhibition.sqlite3
for Phase 1 Waitress + Cloudflare Quick Tunnel previews.

Safety guarantees:
- Opens source SQLite strictly via read-only URI (`?mode=ro`) so db_exhibition.sqlite3
  and db.sqlite3 remain byte-for-byte untouched.
- Uses sqlite3.Connection.backup() into an explicit disposable output path (refusing
  to target db.sqlite3 or db_exhibition.sqlite3).
- Scrubs user, cart, order, session, and admin log rows inside the disposable snapshot
  ONLY, leaving zero demo credentials or demo-user carts in the preview snapshot.
"""

import sqlite3
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Create a user-scrubbed, isolated SQLite snapshot for read-only public preview.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--source',
            type=str,
            default=str(Path(settings.BASE_DIR) / 'db_exhibition.sqlite3'),
            help='Source SQLite file (read-only). Defaults to db_exhibition.sqlite3.',
        )
        parser.add_argument(
            '--output',
            type=str,
            default=str(Path(tempfile.gettempdir()) / 'cartiq_preview.sqlite3'),
            help='Disposable snapshot destination path (never db.sqlite3 or db_exhibition.sqlite3).',
        )

    def handle(self, *args, **options):
        source = Path(options['source']).resolve()
        output = Path(options['output']).resolve()

        protected = {
            (Path(settings.BASE_DIR) / 'db.sqlite3').resolve(),
            (Path(settings.BASE_DIR) / 'db_exhibition.sqlite3').resolve(),
        }
        if not source.is_file():
            raise CommandError(f'Source SQLite file does not exist: {source}')
        if output in protected or output == source:
            raise CommandError(
                'Refusing to write preview snapshot over db.sqlite3, db_exhibition.sqlite3, or source.'
            )

        output.parent.mkdir(parents=True, exist_ok=True)
        for suffix in ('', '-wal', '-shm', '-journal'):
            p = Path(f'{output}{suffix}')
            if p.exists():
                p.unlink()

        src_uri = f'{source.as_uri()}?mode=ro'
        src_conn = sqlite3.connect(src_uri, uri=True)
        dst_conn = sqlite3.connect(str(output))
        try:
            src_conn.backup(dst_conn)
            cur = dst_conn.cursor()
            # Purge all user accounts, demo passwords, carts, orders, sessions, and admin logs
            for tbl in (
                'shop_orderitem',
                'shop_order',
                'shop_cartitem',
                'shop_cart',
                'django_admin_log',
                'django_session',
                'auth_user_groups',
                'auth_user_user_permissions',
                'auth_user',
            ):
                cur.execute(f'DELETE FROM "{tbl}";')
            prod_count = cur.execute('SELECT COUNT(*) FROM shop_product WHERE active=1').fetchone()[0]
            user_count = cur.execute('SELECT COUNT(*) FROM auth_user').fetchone()[0]
            dst_conn.commit()
        finally:
            dst_conn.close()
            src_conn.close()

        self.stdout.write(
            self.style.SUCCESS(
                f'Isolated preview snapshot ready at {output} ({prod_count} active products, {user_count} user rows).'
            )
        )
