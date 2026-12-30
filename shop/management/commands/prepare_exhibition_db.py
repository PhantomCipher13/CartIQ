"""
Prepare an isolated, reproducible Innovation Village exhibition SQLite database
containing strictly the 80-product, 8-brand, 7-category expanded ecosystem.

Usage:
    .venv/Scripts/python.exe manage.py prepare_exhibition_db --reset
    $env:CARTIQ_ENV="exhibition"; .venv/Scripts/python.exe manage.py runserver
"""

import os
import uuid
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, transaction

from shop.models import Cart, CartItem, Category, Compatibility, Order, OrderItem, Product, RecommendationRule
from shop.services.catalog_importer import import_csv_catalogue


EXHIBITION_ORDER_KEY = uuid.UUID('20270129-c417-4e00-9000-000000000001')


class Command(BaseCommand):
    help = 'Build an isolated 80-product Innovation Village exhibition database without altering db.sqlite3.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--db-path',
            type=str,
            default=str(Path(settings.BASE_DIR) / 'db_exhibition.sqlite3'),
            help='Target SQLite path for the exhibition database (never db.sqlite3).',
        )
        parser.add_argument(
            '--csv-dir',
            type=str,
            default=str(Path(settings.BASE_DIR) / 'datasets' / 'expanded'),
            help='Expanded CSV dataset directory.',
        )
        parser.add_argument(
            '--reset',
            action='store_true',
            help='Delete and recreate the target exhibition SQLite database cleanly before import.',
        )
        parser.add_argument(
            '--no-demo-users',
            action='store_true',
            help='Skip creating synthetic local booth demonstration shopper accounts and showcase carts.',
        )

    def _switch_default_db(self, db_path: Path):
        connections.close_all()
        settings.DATABASES['default']['NAME'] = str(db_path)
        connections['default'].settings_dict['NAME'] = str(db_path)

    def _create_exhibition_accounts(self):
        """
        Seed strictly synthetic, non-production showcase accounts for live booth walkthroughs:
        1. exhibition_coder   — Over-budget draft cart + locked mouse ready for Optimize My Cart
        2. exhibition_gamer   — Compatible FORGE gaming rig ready for budget & checkout walk-through
        3. exhibition_creator — Completed order receipt + active draft cart for /analytics/ charts
        """
        demo_pass = os.environ.get('CARTIQ_EXHIBITION_DEMO_PASSWORD', 'CartIQDemo!27')

        prods = {
            p.sku: p
            for p in Product.objects.filter(
                sku__in=[
                    'NV-LP02', 'GL-MS02', 'VL-HB04',
                    'FG-LP01', 'FG-MS01', 'FG-AU01', 'TR-BG03',
                    'AT-LP01', 'AT-HB02', 'AT-ST01',
                    'NV-LP01', 'EC-AU01',
                ]
            ).select_related('category')
        }

        specs = [
            (
                'exhibition_coder',
                'coder@cartiq.demo.invalid',
                Decimal('85000.00'),
                [
                    ('NV-LP02', 1, False),
                    ('GL-MS02', 1, True),   # Customer-locked precision mouse
                    ('VL-HB04', 1, False),  # ₹11,499 TB4 dock (total ₹92,989 > ₹85,000 -> swaps to save ₹10,500!)
                ],
            ),
            (
                'exhibition_gamer',
                'gamer@cartiq.demo.invalid',
                Decimal('95000.00'),
                [
                    ('FG-LP01', 1, False),
                    ('FG-MS01', 1, False),
                    ('FG-AU01', 1, False),
                    ('TR-BG03', 1, False),
                ],
            ),
            (
                'exhibition_creator',
                'creator@cartiq.demo.invalid',
                Decimal('85000.00'),
                [
                    ('NV-LP01', 1, False),
                    ('EC-AU01', 1, False),
                ],
            ),
        ]

        created_users = []
        with transaction.atomic():
            for username, email, budget, items in specs:
                user, _ = User.objects.update_or_create(
                    username=username,
                    defaults={
                        'email': email,
                        'first_name': username.split('_')[1].title(),
                        'last_name': 'Demo',
                        'is_active': True,
                    },
                )
                user.set_password(demo_pass)
                user.save()

                cart, _ = Cart.objects.update_or_create(
                    user=user,
                    defaults={'budget': budget},
                )
                cart.items.all().delete()
                for sku, qty, locked in items:
                    CartItem.objects.create(
                        cart=cart,
                        product=prods[sku],
                        quantity=qty,
                        locked=locked,
                    )
                created_users.append(username)

            # Seed one synthetic historical Order for exhibition_creator so /analytics/ and /orders/ are live
            creator = User.objects.get(username='exhibition_creator')
            if not Order.objects.filter(user=creator, idempotency_key=EXHIBITION_ORDER_KEY).exists():
                order_items = [prods['AT-LP01'], prods['AT-HB02'], prods['AT-ST01']]
                order_total = sum((p.price for p in order_items), Decimal('0.00'))
                order = Order.objects.create(
                    user=creator,
                    total=order_total,
                    budget_snapshot=Decimal('105000.00'),
                    savings_realized=Decimal('3500.00'),
                    payment_method='cod',
                    idempotency_key=EXHIBITION_ORDER_KEY,
                    status=Order.STATUS_CONFIRMED,
                )
                for item in order_items:
                    OrderItem.objects.create(
                        order=order,
                        product=item,
                        product_name=item.name,
                        product_sku=item.sku,
                        category_name=item.category.name,
                        unit_price=item.price,
                        quantity=1,
                    )

        return created_users

    def handle(self, *args, **options):
        default_engine = settings.DATABASES.get('default', {}).get('ENGINE', '')
        if default_engine != 'django.db.backends.sqlite3':
            raise CommandError(
                f'prepare_exhibition_db only builds local SQLite files (active engine: {default_engine}). '
                'For PostgreSQL production/Cloudflare Containers, run `manage.py migrate` followed by '
                '`manage.py import_catalogue --csv-dir datasets/expanded`.'
            )

        academic_db = (Path(settings.BASE_DIR) / 'db.sqlite3').resolve()
        target_db = Path(options['db_path']).resolve()
        csv_dir = Path(options['csv_dir']).resolve()

        if target_db == academic_db:
            raise CommandError(
                'Refusing to overwrite the preserved 15-product academic database db.sqlite3. '
                'Pass a separate --db-path (default: db_exhibition.sqlite3).'
            )

        if options.get('reset'):
            connections.close_all()
            for suffix in ('', '-wal', '-shm', '-journal'):
                p = Path(f'{target_db}{suffix}')
                if p.exists():
                    p.unlink()

        self._switch_default_db(target_db)
        try:
            self.stdout.write(f'Applying migrations to isolated exhibition DB: {target_db.name} ...')
            call_command('migrate', verbosity=0)

            if Product.objects.filter(sku__in=['L1', 'L2']).exists():
                raise CommandError(
                    f'{target_db.name} already contains legacy 15-product fixture rows (L1/L2). '
                    'Re-run with --reset to build a clean 80-product exhibition database.'
                )

            result = import_csv_catalogue(csv_dir=csv_dir, dry_run=False)
            if not result['success']:
                raise CommandError(f'Exhibition CSV import failed: {result["errors"]}')

            # Verify strict isolation & exact target catalog counts
            cat_n = Category.objects.count()
            prod_n = Product.objects.count()
            compat_n = Compatibility.objects.count()
            rule_n = RecommendationRule.objects.count()
            if prod_n != 80 or Product.objects.filter(sku__in=['L1', 'L2']).exists():
                raise CommandError(
                    f'Unexpected product state after exhibition import (products={prod_n}).'
                )

            users_created = []
            if not options.get('no_demo_users'):
                users_created = self._create_exhibition_accounts()

            self.stdout.write(
                self.style.SUCCESS(
                    f'Exhibition DB ready at {target_db.name}: '
                    f'{cat_n} categories, {prod_n} products, {compat_n} compat pairs, {rule_n} rules.'
                )
            )
            if users_created:
                self.stdout.write(
                    f'Synthetic showcase users: {", ".join(users_created)} '
                    '(set CARTIQ_EXHIBITION_DEMO_PASSWORD or use documented booth demo password).'
                )
        finally:
            connections.close_all()
