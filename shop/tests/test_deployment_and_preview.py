"""
Phase 1 Safe Public Preview & Phase 2 Cloudflare Containers / PostgreSQL Readiness Tests.

Covers:
- Strict settings_preview invariants (DEBUG=False, non-dev SECRET_KEY >= 32 chars, protected DB guard)
- Proxy header & CSRF / ALLOWED_HOSTS configuration
- Default-deny PublicPreviewReadOnlyMiddleware (admin 404, auth/register/checkout/orders/cart mutations 403)
- Public stateless allowlist (/, /products/, /products/<slug>/, /canvas/, /setup/builder/, /cart/ demo, /recommendations/, /health/)
- Signed-cookie sessions + SQLite PRAGMA query_only engine-level write lock
- prepare_preview_snapshot user/cart/order scrubbing & source SHA-256 non-mutation
- Phase 2 DATABASE_URL PostgreSQL configuration, CARTIQ_REQUIRE_POSTGRES guard, prepare_exhibition_db engine guard
- WhiteNoise collectstatic & DEBUG=False static asset serving
"""

import hashlib
import importlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.core.management import call_command, CommandError
from django.db import OperationalError
from django.db.backends.signals import connection_created
from django.test import Client, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from shop.apps import enforce_sqlite_readonly_on_preview
from shop.models import Cart, CartItem, Category, Order, Product, User


class PreviewSettingsSubprocessTests(SimpleTestCase):
    """Verify startup invariants via clean isolated Python subprocesses without polluting current test runtime."""

    def _run_settings_import(self, env_overrides: dict, settings_mod: str = 'cartiq.settings_preview'):
        env = os.environ.copy()
        for k in list(env.keys()):
            if k.startswith(('DJANGO_', 'CARTIQ_', 'DATABASE_URL')):
                env.pop(k, None)
        env.update(env_overrides)
        env['DJANGO_SETTINGS_MODULE'] = settings_mod
        code = (
            'import django; from django.conf import settings; '
            'django.setup(); '
            'print(f"OK|{settings.DEBUG}|{settings.CARTIQ_PUBLIC_PREVIEW}|{settings.CARTIQ_ADMIN_ENABLED}|'
            '{settings.DATABASES[\'default\'][\'ENGINE\']}|{settings.SESSION_ENGINE}|'
            '{settings.SECURE_PROXY_SSL_HEADER}|{settings.SECURE_HSTS_SECONDS}")'
        )
        return subprocess.run(
            [sys.executable, '-c', code],
            cwd=str(settings.BASE_DIR),
            env=env,
            capture_output=True,
            text=True,
        )

    def test_preview_rejects_missing_or_weak_secret_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            snap = str(Path(tmp) / 'snap.sqlite3')
            res_missing = self._run_settings_import({'CARTIQ_DB_PATH': snap})
            self.assertNotEqual(res_missing.returncode, 0)
            self.assertIn('ImproperlyConfigured', res_missing.stderr)

            res_short = self._run_settings_import({
                'CARTIQ_DB_PATH': snap,
                'DJANGO_SECRET_KEY': 'short-insecure-key',
            })
            self.assertNotEqual(res_short.returncode, 0)
            self.assertIn('32 characters', res_short.stderr)

    def test_preview_rejects_protected_source_databases(self):
        strong_key = 'A1!b2@c3#d4$e5%f6^g7&h8*i9(j0)k1_l2+m3=n4-o5'
        for protected_name in ('db.sqlite3', 'db_exhibition.sqlite3'):
            res = self._run_settings_import({
                'DJANGO_SECRET_KEY': strong_key,
                'CARTIQ_DB_PATH': str(Path(settings.BASE_DIR) / protected_name),
            })
            self.assertNotEqual(res.returncode, 0)
            self.assertIn('never the preserved db.sqlite3 or db_exhibition.sqlite3 files', res.stderr)

    def test_valid_preview_settings_invariants(self):
        strong_key = 'P9!xK2@vL7#mQ4$wZ8^rT5&nB3*yH6(dF1)cG0+jM8=sW'
        with tempfile.TemporaryDirectory() as tmp:
            snap = Path(tmp) / 'preview_ok.sqlite3'
            snap.touch()
            res = self._run_settings_import({
                'DJANGO_SECRET_KEY': strong_key,
                'CARTIQ_DB_PATH': str(snap),
                'DJANGO_ALLOWED_HOSTS': 'preview.example.com,.trycloudflare.com',
                'DJANGO_CSRF_TRUSTED_ORIGINS': 'https://preview.example.com,https://*.trycloudflare.com',
            })
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn('OK|False|True|False|django.db.backends.sqlite3|django.contrib.sessions.backends.signed_cookies', res.stdout)
            self.assertIn("('HTTP_X_FORWARDED_PROTO', 'https')|31536000", res.stdout)

    def test_phase2_postgres_requirement_and_database_url_parsing(self):
        strong_key = 'Q2!zP8@mK5#vL9$wN3^bR7&tY4*uH1(jC6)gD0+fS2=kX'
        res_missing = self._run_settings_import(
            {
                'DJANGO_SECRET_KEY': strong_key,
                'DJANGO_DEBUG': 'False',
                'CARTIQ_REQUIRE_POSTGRES': 'True',
            },
            settings_mod='cartiq.settings',
        )
        self.assertNotEqual(res_missing.returncode, 0)
        self.assertIn('DATABASE_URL must be configured', res_missing.stderr)

        res_pg = self._run_settings_import(
            {
                'DJANGO_SECRET_KEY': strong_key,
                'DJANGO_DEBUG': 'False',
                'CARTIQ_REQUIRE_POSTGRES': 'True',
                'DATABASE_URL': 'postgresql://cartiq_user:secret@pg.example.invalid:5432/cartiq_prod',
            },
            settings_mod='cartiq.settings',
        )
        self.assertEqual(res_pg.returncode, 0, res_pg.stderr)
        self.assertIn('django.db.backends.postgresql', res_pg.stdout)


class PublicPreviewMiddlewareAndPermissionsTests(TestCase):
    """Verify strict default-deny isolation, hidden admin/auth, and read-only public intelligence routes."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_demo', verbosity=0)
        cls.user = User.objects.create_user(username='preview_victim', password='VictimPassword123!')
        cart = Cart.objects.create(user=cls.user, budget=60000)
        cls.laptop = Product.objects.get(sku='L1')
        cls.mouse = Product.objects.get(sku='M2')
        CartItem.objects.create(cart=cart, product=cls.laptop, quantity=1, locked=True)
        CartItem.objects.create(cart=cart, product=cls.mouse, quantity=1, locked=False)

    @override_settings(
        CARTIQ_PUBLIC_PREVIEW=True,
        CARTIQ_ADMIN_ENABLED=False,
        DEBUG=False,
        ALLOWED_HOSTS=['testserver', 'localhost', '127.0.0.1', '.trycloudflare.com'],
        CSRF_TRUSTED_ORIGINS=['https://testserver', 'https://*.trycloudflare.com'],
        SECURE_SSL_REDIRECT=True,
        SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https'),
    )
    def test_public_preview_blocks_admin_auth_mutations_and_orders(self):
        client = Client(HTTP_X_FORWARDED_PROTO='https')

        # 1. Admin hidden cleanly with 404
        self.assertEqual(client.get('/admin/').status_code, 404)
        self.assertEqual(client.get('/admin/login/').status_code, 404)

        # 2. Auth, registration, checkout, orders & account analytics blocked with 403
        for blocked_get in ('/login/', '/register/', '/checkout/', '/orders/', '/orders/1/', '/analytics/'):
            resp = client.get(blocked_get)
            self.assertEqual(resp.status_code, 403, f'{blocked_get} should be 403 in public preview')
            self.assertNotIn(b'CartIQDemo!27', resp.content)
            self.assertNotIn(b'CartIQStudent!26', resp.content)
            self.assertNotIn(b'preview_victim', resp.content)

        # 3. All DB mutation POST endpoints return 403 JSON with preview_read_only flag
        mutating_posts = [
            ('/cart/add/', {'product_id': self.mouse.id, 'quantity': 1}),
            ('/cart/update/', {'item_id': 1, 'quantity': 2}),
            ('/cart/remove/', {'item_id': 1}),
            ('/cart/swap/', {'item_id': 1, 'replacement_product_id': self.mouse.id}),
            ('/cart/budget/', {'budget_paise': 5000000}),
            ('/cart/lock/', {'item_id': 1}),
            ('/cart/optimize/preview/', {'strategy': 'min_changes'}),
            ('/cart/optimize/accept/', {'proposal_id': 'fake'}),
            ('/cart/bundle/add/', {'bundle_items': [{'product_id': self.mouse.id, 'quantity': 1}]}),
            ('/checkout/confirm/', {'idempotency_token': '11111111-1111-4111-8111-111111111111'}),
            ('/logout/', {}),
            ('/register/', {'username': 'attacker'}),
            ('/unknown-mutation/', {}),
        ]
        for path, payload in mutating_posts:
            resp = client.post(path, data=json.dumps(payload), content_type='application/json')
            self.assertEqual(resp.status_code, 403, f'{path} POST must be 403')
            if 'json' in resp.get('Content-Type', ''):
                body = resp.json()
                self.assertTrue(body.get('preview_read_only'))

        # Verify zero mutations occurred to existing user accounts/carts/orders
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(CartItem.objects.filter(cart__user=self.user).count(), 2)

    @override_settings(
        CARTIQ_PUBLIC_PREVIEW=True,
        CARTIQ_ADMIN_ENABLED=False,
        DEBUG=False,
        ALLOWED_HOSTS=['testserver', 'localhost', '.trycloudflare.com'],
        CSRF_TRUSTED_ORIGINS=['https://testserver', 'https://*.trycloudflare.com'],
        SECURE_SSL_REDIRECT=True,
        SECURE_PROXY_SSL_HEADER=('HTTP_X_FORWARDED_PROTO', 'https'),
    )
    def test_public_preview_allows_catalogue_canvas_studio_recommendations_health_and_demo_bag(self):
        client = Client(HTTP_X_FORWARDED_PROTO='https', enforce_csrf_checks=True)

        # Health endpoint passes even over plain internal HTTP probe (SECURE_REDIRECT_EXEMPT) and omits secrets
        plain_client = Client()
        health_resp = plain_client.get('/health/')
        self.assertEqual(health_resp.status_code, 200)
        self.assertEqual(health_resp.json(), {'status': 'ok'})

        # Storefront pages return 200 and clearly disclose synthetic preview + never expose login/admin
        for url in ('/', '/products/', reverse('product_detail', args=[self.laptop.slug]), '/canvas/', '/setup/builder/', '/cart/'):
            resp = client.get(url)
            self.assertEqual(resp.status_code, 200, f'Expected 200 on {url}')
            html = resp.content.decode('utf-8')
            self.assertIn('Public Preview', html)
            self.assertIn('synthetic', html.lower())
            self.assertNotIn('Sign In to Purchase', html)
            self.assertNotIn('preview_victim', html)

        # Smart Bag preview & overlay never leak victim cart and mark demo mode clearly
        bag_html = client.get('/cart/').content.decode('utf-8')
        self.assertIn('Synthetic Read-Only Smart Bag Demonstration', bag_html)
        self.assertIn('Checkout Disabled in Preview', bag_html)

        overlay = client.get('/cart/overlay/').json()
        self.assertTrue(overlay['preview_mode'])
        self.assertFalse(overlay['is_authenticated'])

        recs = client.get('/recommendations/').json()
        self.assertTrue(recs['preview_mode'])
        self.assertTrue(recs['synthetic_data'])

        # Enforce real CSRF token on anonymous Canvas & Studio POSTs across proxy HTTPS origin
        csrf_client = Client(
            HTTP_X_FORWARDED_PROTO='https',
            HTTP_HOST='demo-tunnel.trycloudflare.com',
            HTTP_ORIGIN='https://demo-tunnel.trycloudflare.com',
            HTTP_REFERER='https://demo-tunnel.trycloudflare.com/canvas/',
            enforce_csrf_checks=True,
        )
        canvas_page = csrf_client.get('/canvas/')
        self.assertEqual(canvas_page.status_code, 200)
        csrf_token = canvas_page.cookies['csrftoken'].value

        eval_resp = csrf_client.post(
            '/canvas/evaluate/',
            data=json.dumps({
                'items': [{'sku': 'L1', 'qty': 1, 'locked': True}],
                'goal': 'coding',
                'strategy': 'balanced_value',
                'budget_paise': 7000000,
            }),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(eval_resp.status_code, 200)
        self.assertEqual(eval_resp.json()['status'], 'ok')

        opt_resp = csrf_client.post(
            '/canvas/optimize/',
            data=json.dumps({
                'items': [{'sku': 'L1', 'qty': 1, 'locked': True}],
                'goal': 'coding',
                'strategy': 'balanced_value',
                'budget_paise': 7000000,
            }),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(opt_resp.status_code, 200)

        compare_resp = csrf_client.post(
            '/setup/builder/compare/',
            data=json.dumps({'goal': 'coding', 'budget_paise': 7000000}),
            content_type='application/json',
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(compare_resp.status_code, 200)

    def test_preview_snapshot_scrubs_users_and_preserves_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            src_db = Path(tmp) / 'source_exh.sqlite3'
            dst_db = Path(tmp) / 'preview_snap.sqlite3'

            # Build realistic SQLite source with products + user + cart rows
            call_command('seed_demo', verbosity=0)
            from django.db import connections
            # Export current test SQLite into temp file via sqlite3 or build small source cleanly
            conn = sqlite3.connect(str(src_db))
            conn.executescript("""
                CREATE TABLE auth_user (id INTEGER PRIMARY KEY, username TEXT);
                CREATE TABLE auth_user_groups (id INTEGER PRIMARY KEY, user_id INTEGER);
                CREATE TABLE auth_user_user_permissions (id INTEGER PRIMARY KEY, user_id INTEGER);
                CREATE TABLE django_session (session_key TEXT PRIMARY KEY, session_data TEXT);
                CREATE TABLE django_admin_log (id INTEGER PRIMARY KEY);
                CREATE TABLE shop_cart (id INTEGER PRIMARY KEY, user_id INTEGER);
                CREATE TABLE shop_cartitem (id INTEGER PRIMARY KEY, cart_id INTEGER);
                CREATE TABLE shop_order (id INTEGER PRIMARY KEY, user_id INTEGER);
                CREATE TABLE shop_orderitem (id INTEGER PRIMARY KEY, order_id INTEGER);
                CREATE TABLE shop_product (id INTEGER PRIMARY KEY, sku TEXT, active INTEGER);
                INSERT INTO auth_user VALUES (1, 'exhibition_coder');
                INSERT INTO shop_cart VALUES (1, 1);
                INSERT INTO shop_cartitem VALUES (1, 1);
                INSERT INTO shop_order VALUES (1, 1);
                INSERT INTO shop_orderitem VALUES (1, 1);
                INSERT INTO django_session VALUES ('sess1', 'secret');
                INSERT INTO shop_product VALUES (1, 'NV-LP02', 1);
            """)
            conn.commit()
            conn.close()

            src_sha_before = hashlib.sha256(src_db.read_bytes()).hexdigest()
            call_command('prepare_preview_snapshot', '--source', str(src_db), '--output', str(dst_db), verbosity=0)
            src_sha_after = hashlib.sha256(src_db.read_bytes()).hexdigest()

            # Source database untouched byte-for-byte
            self.assertEqual(src_sha_before, src_sha_after)

            # Destination snapshot scrubbed of user/cart/order/session rows, product preserved
            dconn = sqlite3.connect(str(dst_db))
            self.assertEqual(dconn.execute('SELECT COUNT(*) FROM auth_user').fetchone()[0], 0)
            self.assertEqual(dconn.execute('SELECT COUNT(*) FROM shop_cart').fetchone()[0], 0)
            self.assertEqual(dconn.execute('SELECT COUNT(*) FROM shop_order').fetchone()[0], 0)
            self.assertEqual(dconn.execute('SELECT COUNT(*) FROM django_session').fetchone()[0], 0)
            self.assertEqual(dconn.execute('SELECT COUNT(*) FROM shop_product WHERE active=1').fetchone()[0], 1)
            dconn.close()

    def test_sqlite_query_only_signal_blocks_writes_when_preview_enabled(self):
        class _DummyConn:
            vendor = 'sqlite'
            settings_dict = {'NAME': str(Path(tempfile.gettempdir()) / 'isolated_preview.sqlite3')}

            def __init__(self, real_conn):
                self._real = real_conn

            def cursor(self):
                return self._real.cursor()

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'ro_check.sqlite3'
            c = sqlite3.connect(str(p))
            try:
                c.execute('CREATE TABLE t (x INT);')
                c.commit()
                with override_settings(CARTIQ_PUBLIC_PREVIEW=True, CARTIQ_PREVIEW_READONLY_SQLITE=True):
                    enforce_sqlite_readonly_on_preview(sender=None, connection=_DummyConn(c))
                with self.assertRaises(sqlite3.OperationalError):
                    c.execute('INSERT INTO t VALUES (1);')
            finally:
                c.close()

    def test_prepare_exhibition_db_refuses_postgresql_engine(self):
        pg_databases = {
            'default': {
                'ENGINE': 'django.db.backends.postgresql',
                'NAME': 'cartiq_prod',
            }
        }
        with override_settings(DATABASES=pg_databases):
            with self.assertRaises(CommandError) as ctx:
                call_command('prepare_exhibition_db', '--reset')
            self.assertIn('prepare_exhibition_db only builds local SQLite', str(ctx.exception))


class WhiteNoiseAndStaticServingTests(TestCase):
    """Verify WhiteNoiseMiddleware serves static assets and favicon cleanly under DEBUG=False."""

    def test_preview_static_storage_and_whitenoise_configured(self):
        self.assertIn('whitenoise.middleware.WhiteNoiseMiddleware', settings.MIDDLEWARE)
        self.assertIn('PublicPreviewReadOnlyMiddleware', '\n'.join(settings.MIDDLEWARE))
        self.assertTrue(str(settings.STATIC_ROOT).endswith('staticfiles'))

    def test_favicon_route_returns_200_even_in_read_only_preview(self):
        with override_settings(CARTIQ_PUBLIC_PREVIEW=True):
            res = self.client.get('/favicon.ico')
            self.assertEqual(res.status_code, 200)
            self.assertIn('icon', res['Content-Type'])
            self.assertGreater(len(res.content), 100)

        with override_settings(CARTIQ_PUBLIC_PREVIEW=False):
            home_res = self.client.get('/')
            self.assertEqual(home_res.status_code, 200)
            self.assertContains(home_res, 'favicon.svg')
            self.assertContains(home_res, 'cartiq-nav-dock')
