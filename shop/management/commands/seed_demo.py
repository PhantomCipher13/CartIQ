"""
seed_demo management command.

Usage:
    .venv\\Scripts\\python.exe manage.py seed_demo

Idempotent: uses SKU as the unique key; running twice gives the same result.
Never deletes user data, carts, orders or existing products.
Existing records are updated if attributes differ (UPDATE or skip).

Data is FICTIONAL and SYNTHETIC for academic demonstration only.
Prices are approximate 2026 INR illustrative values; not real market data.
Ratings are synthetic; they do not reflect real customer reviews.

Catalogue summary:
  Categories : 5
  Products   : 15 (2 primary laptops + 13 accessories)
  Compat records : 25 (12 allowed, 13 denied/unknown-excluded)
  Rules      : 16

Design rationale for each product:
  L1 (NovaBook Pro 15.6, USB-C) — primary laptop, mid-range
  L2 (SwiftBook Air 13.3, USB-C/Thunderbolt) — primary laptop, premium
  M1 (BasicClick, USB-A) — budget mouse; incompatible with L2 (no USB-A port)
  M2 (ErgoSlide, wireless) — premium wireless mouse; works with both laptops
  M3 (ProTrack, USB-C) — USB-C mouse; works with both laptops
  B1 (SlimCarry 15.6 Bag) — only fits L1; too large for L2 (13.3")
  B2 (ProTech Backpack 15.6) — only fits L1; out of stock (demos rejection gate)
  B3 (CompactCase 13.3 Sleeve) — only fits L2; too small for L1
  H1 (ConnectAll USB-C Hub) — works with both laptops
  H2 (ProConnect Thunderbolt Hub) — works with both; premium L2 pair
  S1 (SpeedDrive USB-C SSD) — works with both laptops
  S2 (PocketDrive USB-A HDD) — only works with L1 (L2 has no USB-A)
  S3 (MicroSD Pro) — works with both laptops
  CB1 (LightPath Lightning Cable) — explicitly incompatible with both (wrong connector)
  NB1 (FastCharge USB-C Charger) — works with both laptops
"""

from decimal import Decimal
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils.text import slugify

from shop.models import Category, Product, Compatibility, RecommendationRule


# ─── Seed data definitions ───────────────────────────────────────────────────

CATEGORIES = [
    {'name': 'Laptops',          'slug': 'laptops',         'description': 'Primary computing devices'},
    {'name': 'Mice',             'slug': 'mice',            'description': 'Wired and wireless pointing devices'},
    {'name': 'Bags & Cases',     'slug': 'bags-cases',      'description': 'Protective carry solutions'},
    {'name': 'Hubs & Adapters',  'slug': 'hubs-adapters',   'description': 'Port expansion and connectivity'},
    {'name': 'Storage',          'slug': 'storage',         'description': 'External drives and memory cards'},
    {'name': 'Accessories',      'slug': 'accessories',     'description': 'Cables, chargers and peripherals'},
]

# Products list — SKU is the idempotency key; never delete existing products.
# price is in INR (Decimal string). role: 'primary' or 'accessory'.
PRODUCTS = [
    # ── Primary laptops ──────────────────────────────────────────────────────
    {
        'sku': 'L1',
        'name': 'NovaBook Pro 15.6 USB-C',
        'brand': 'NovaBook',
        'category': 'laptops',
        'price': '50000.00',
        'stock': 4,
        'rating': '4.7',
        'role': 'primary',
        'description': (
            'A powerful 15.6-inch laptop with USB-C, HDMI and USB-A ports. '
            'Ideal for students and professionals. Synthetic demo product.'
        ),
        'attributes': {
            'display_inch': '15.6',
            'ports': ['USB-C', 'USB-A', 'HDMI'],
            'connectivity': 'wired-and-wireless',
            'weight_kg': '1.9',
        },
    },
    {
        'sku': 'L2',
        'name': 'SwiftBook Air 13.3 Thunderbolt',
        'brand': 'SwiftBook',
        'category': 'laptops',
        'price': '75000.00',
        'stock': 3,
        'rating': '4.8',
        'role': 'primary',
        'description': (
            'Premium 13.3-inch ultrabook with Thunderbolt 4 and USB-C only. '
            'No USB-A port — accessories must be USB-C or wireless. Synthetic demo product.'
        ),
        'attributes': {
            'display_inch': '13.3',
            'ports': ['USB-C', 'Thunderbolt 4'],
            'connectivity': 'usb-c-only',
            'weight_kg': '1.2',
        },
    },

    # ── Mice ─────────────────────────────────────────────────────────────────
    {
        'sku': 'M1',
        'name': 'BasicClick USB-A Mouse',
        'brand': 'BasicClick',
        'category': 'mice',
        'price': '800.00',
        'stock': 10,
        'rating': '4.0',
        'role': 'accessory',
        'description': 'Budget wired USB-A mouse. Incompatible with L2 (no USB-A port). Demo product.',
        'attributes': {'connection': 'USB-A wired', 'dpi': '1200'},
    },
    {
        'sku': 'M2',
        'name': 'ErgoSlide Wireless Mouse',
        'brand': 'ErgoSlide',
        'category': 'mice',
        'price': '3000.00',
        'stock': 5,
        'rating': '4.5',
        'role': 'accessory',
        'description': 'Ergonomic wireless mouse with 2.4GHz nano receiver. Works with both laptops. Demo product.',
        'attributes': {'connection': 'wireless 2.4GHz', 'dpi': '3200', 'battery': 'AA'},
    },
    {
        'sku': 'M3',
        'name': 'ProTrack USB-C Mouse',
        'brand': 'ProTrack',
        'category': 'mice',
        'price': '2200.00',
        'stock': 7,
        'rating': '4.3',
        'role': 'accessory',
        'description': 'USB-C wired mouse. Plug-and-play with both laptops via USB-C. Demo product.',
        'attributes': {'connection': 'USB-C wired', 'dpi': '2400'},
    },

    # ── Bags ─────────────────────────────────────────────────────────────────
    {
        'sku': 'B1',
        'name': 'SlimCarry 15.6 Bag',
        'brand': 'SlimCarry',
        'category': 'bags-cases',
        'price': '1200.00',
        'stock': 8,
        'rating': '3.8',
        'role': 'accessory',
        'description': 'Slim 15.6-inch laptop bag. Too large for 13.3-inch. Demo product.',
        'attributes': {'fits_inch': '15.6', 'type': 'shoulder bag'},
    },
    {
        'sku': 'B2',
        'name': 'ProTech Backpack 15.6',
        'brand': 'ProTech',
        'category': 'bags-cases',
        'price': '4000.00',
        'stock': 0,            # intentionally out of stock — demos the stock gate
        'rating': '4.6',
        'role': 'accessory',
        'description': 'Premium 15.6-inch backpack. Currently out of stock. Demo product.',
        'attributes': {'fits_inch': '15.6', 'type': 'backpack', 'compartments': 3},
    },
    {
        'sku': 'B3',
        'name': 'CompactCase 13.3 Sleeve',
        'brand': 'CompactCase',
        'category': 'bags-cases',
        'price': '1800.00',
        'stock': 6,
        'rating': '4.2',
        'role': 'accessory',
        'description': '13.3-inch neoprene sleeve. Too small for 15.6-inch. Demo product.',
        'attributes': {'fits_inch': '13.3', 'type': 'sleeve', 'material': 'neoprene'},
    },

    # ── Hubs ─────────────────────────────────────────────────────────────────
    {
        'sku': 'H1',
        'name': 'ConnectAll USB-C Hub 7-in-1',
        'brand': 'ConnectAll',
        'category': 'hubs-adapters',
        'price': '1500.00',
        'stock': 3,
        'rating': '4.6',
        'role': 'accessory',
        'description': '7-port USB-C hub: 3×USB-A, HDMI, SD, TF, 100W PD. Demo product.',
        'attributes': {'interface': 'USB-C', 'ports': 7, 'power_delivery_w': 100},
    },
    {
        'sku': 'H2',
        'name': 'ProConnect Thunderbolt Hub',
        'brand': 'ProConnect',
        'category': 'hubs-adapters',
        'price': '5500.00',
        'stock': 2,
        'rating': '4.8',
        'role': 'accessory',
        'description': 'Thunderbolt 4 hub with 40Gbps bandwidth. Best match for L2. Demo product.',
        'attributes': {'interface': 'Thunderbolt 4', 'ports': 4, 'bandwidth_gbps': 40},
    },

    # ── Storage ──────────────────────────────────────────────────────────────
    {
        'sku': 'S1',
        'name': 'SpeedDrive USB-C SSD 512GB',
        'brand': 'SpeedDrive',
        'category': 'storage',
        'price': '4500.00',
        'stock': 5,
        'rating': '4.5',
        'role': 'accessory',
        'description': '512GB portable USB-C SSD, 1050MB/s read. Demo product.',
        'attributes': {'capacity_gb': 512, 'interface': 'USB-C', 'read_mbps': 1050},
    },
    {
        'sku': 'S2',
        'name': 'PocketDrive USB-A HDD 1TB',
        'brand': 'PocketDrive',
        'category': 'storage',
        'price': '3200.00',
        'stock': 4,
        'rating': '4.1',
        'role': 'accessory',
        'description': '1TB USB-A portable hard drive. Incompatible with L2 (no USB-A). Demo product.',
        'attributes': {'capacity_gb': 1000, 'interface': 'USB-A', 'rpm': 5400},
    },
    {
        'sku': 'S3',
        'name': 'MicroSD Pro 128GB',
        'brand': 'SpeedDrive',
        'category': 'storage',
        'price': '1100.00',
        'stock': 15,
        'rating': '4.0',
        'role': 'accessory',
        'description': '128GB UHS-I MicroSD card. Works with both laptops via SD adapter. Demo product.',
        'attributes': {'capacity_gb': 128, 'interface': 'MicroSD', 'uhs_class': 1},
    },

    # ── Accessories ──────────────────────────────────────────────────────────
    {
        'sku': 'CB1',
        'name': 'LightPath Lightning Cable 2m',
        'brand': 'LightPath',
        'category': 'accessories',
        'price': '500.00',
        'stock': 20,
        'rating': '3.5',
        'role': 'accessory',
        'description': 'Apple Lightning cable. Incompatible with both laptops (wrong connector). Demo product.',
        'attributes': {'connector': 'Lightning', 'length_m': 2},
    },
    {
        'sku': 'NB1',
        'name': 'FastCharge USB-C Charger 65W',
        'brand': 'FastCharge',
        'category': 'accessories',
        'price': '1800.00',
        'stock': 12,
        'rating': '4.4',
        'role': 'accessory',
        'description': '65W USB-C PD charger. Compatible with both laptops for charging. Demo product.',
        'attributes': {'interface': 'USB-C', 'power_w': 65, 'gan': True},
    },
]

# Compatibility records: (primary_sku, accessory_sku, allowed, reason)
# Default deny: unlisted pairs are treated as incompatible/unknown.
COMPATIBILITY = [
    # L1 (15.6-inch, USB-C + USB-A + HDMI)
    ('L1', 'M1', True,  'USB-A mouse connects directly to L1 USB-A port'),
    ('L1', 'M2', True,  'Wireless receiver plugs into USB-A port on L1'),
    ('L1', 'M3', True,  'USB-C mouse connects directly to L1 USB-C port'),
    ('L1', 'B1', True,  '15.6-inch bag correctly sized for L1'),
    ('L1', 'B2', True,  '15.6-inch backpack fits L1 (out of stock)'),
    ('L1', 'B3', False, '13.3-inch sleeve too small for 15.6-inch L1'),
    ('L1', 'H1', True,  'USB-C hub expands L1 connectivity'),
    ('L1', 'H2', True,  'Thunderbolt hub works via USB-C on L1'),
    ('L1', 'S1', True,  'USB-C SSD connects directly to L1'),
    ('L1', 'S2', True,  'USB-A HDD connects directly to L1 USB-A port'),
    ('L1', 'S3', True,  'MicroSD works via SD adapter on L1'),
    ('L1', 'CB1', False,'Lightning cable: wrong connector for L1'),
    ('L1', 'NB1', True, '65W USB-C charger compatible with L1'),

    # L2 (13.3-inch, USB-C / Thunderbolt 4 only — no USB-A port)
    ('L2', 'M1', False, 'L2 has no USB-A port; USB-A mouse incompatible'),
    ('L2', 'M2', True,  'Wireless receiver supports USB-C adapter; compatible'),
    ('L2', 'M3', True,  'USB-C mouse connects directly to L2'),
    ('L2', 'B1', False, '15.6-inch bag too large and loose for 13.3-inch L2'),
    ('L2', 'B2', False, '15.6-inch backpack too large for 13.3-inch L2'),
    ('L2', 'B3', True,  '13.3-inch sleeve fits L2 perfectly'),
    ('L2', 'H1', True,  'USB-C hub expands L2 connectivity'),
    ('L2', 'H2', True,  'Thunderbolt 4 hub maximises L2 bandwidth'),
    ('L2', 'S1', True,  'USB-C SSD connects directly to L2'),
    ('L2', 'S2', False, 'L2 has no USB-A port; USB-A HDD incompatible'),
    ('L2', 'S3', True,  'MicroSD with USB-C adapter works with L2'),
    ('L2', 'CB1', False,'Lightning cable: wrong connector for L2'),
    ('L2', 'NB1', True, '65W USB-C charger compatible with L2'),
]

# Recommendation rules: (primary_sku, accessory_sku, priority, reason)
# Only compatible pairs should have rules; priority 0–100.
RULES = [
    # Rules for L1
    ('L1', 'M2',  90, 'Wireless ergonomic mouse — top pick for NovaBook Pro'),
    ('L1', 'M3',  82, 'USB-C mouse with direct plug-and-play for NovaBook Pro'),
    ('L1', 'H1',  85, 'Expand USB-C connectivity — 7 ports from one hub'),
    ('L1', 'B1',  80, 'Perfectly sized 15.6-inch bag for NovaBook Pro'),
    ('L1', 'S1',  75, 'Fast USB-C SSD for external storage and backups'),
    ('L1', 'M1',  70, 'Budget USB-A mouse — reliable everyday choice'),
    ('L1', 'H2',  65, 'Premium Thunderbolt hub for maximum connectivity'),
    ('L1', 'S2',  60, 'High-capacity USB-A hard drive for large files'),
    ('L1', 'NB1', 72, 'Official 65W USB-C charger for NovaBook Pro'),
    ('L1', 'S3',  55, 'Compact MicroSD card for extra storage'),

    # Rules for L2
    ('L2', 'M3',  90, 'USB-C mouse — seamless connection with SwiftBook Air'),
    ('L2', 'M2',  85, 'Premium wireless mouse for SwiftBook Air'),
    ('L2', 'H2',  88, 'Thunderbolt 4 hub maximises SwiftBook Air single port'),
    ('L2', 'B3',  83, 'Slim 13.3-inch sleeve — perfect fit for SwiftBook Air'),
    ('L2', 'H1',  75, 'USB-C hub expands SwiftBook Air connectivity'),
    ('L2', 'S1',  70, 'Fast USB-C SSD complements SwiftBook Air'),
    ('L2', 'NB1', 78, '65W USB-C charger keeps SwiftBook Air powered'),
    ('L2', 'S3',  58, 'MicroSD + adapter: quick storage expansion for SwiftBook'),
]


class Command(BaseCommand):
    help = (
        'Seed the database with fictional demo data. '
        'Idempotent — safe to run multiple times. '
        'Never deletes user data, carts, orders or existing products.'
    )

    def handle(self, *args, **options):
        if getattr(settings, 'CARTIQ_ENV', 'academic') == 'exhibition' or Product.objects.filter(sku='NV-LP01').exists():
            raise CommandError(
                'Refusing to seed the 15-product academic fixture into an 80-product exhibition '
                'database (would create a mixed 95-product catalogue). Target db.sqlite3 with CARTIQ_ENV=academic.'
            )
        self.stdout.write('Seeding CartIQ demo data…')
        cats  = self._seed_categories()
        prods = self._seed_products(cats)
        self._seed_compatibility(prods)
        self._seed_rules(prods)
        self.stdout.write(self.style.SUCCESS(
            f'\nDone. {len(cats)} categories, {len(prods)} products, '
            f'{len(COMPATIBILITY)} compatibility records, {len(RULES)} rules.'
        ))

    # ── Private helpers ───────────────────────────────────────────────────────

    def _seed_categories(self) -> dict:
        """Create or update categories. Returns {slug: Category}."""
        cats = {}
        for data in CATEGORIES:
            obj, created = Category.objects.update_or_create(
                slug=data['slug'],
                defaults={'name': data['name'], 'description': data['description']},
            )
            cats[data['slug']] = obj
            verb = 'Created' if created else 'Updated'
            self.stdout.write(f'  {verb} category: {obj.name}')
        return cats

    def _seed_products(self, cats: dict) -> dict:
        """
        Create or update products using SKU as the idempotency key.
        Never deletes existing products (would corrupt CartItem/OrderItem FKs).
        Returns {sku: Product}.
        """
        prods = {}
        for data in PRODUCTS:
            cat_slug = data['category']
            if cat_slug not in cats:
                self.stdout.write(self.style.WARNING(
                    f'  Skip product {data["sku"]}: category {cat_slug!r} not found'
                ))
                continue

            # Build a URL slug from the product name, ensuring uniqueness via SKU suffix
            base_slug = slugify(data['name'])
            slug = f'{base_slug}-{data["sku"].lower()}'

            obj, created = Product.objects.update_or_create(
                sku=data['sku'],
                defaults={
                    'name':        data['name'],
                    'brand':       data['brand'],
                    'slug':        slug,
                    'category':    cats[cat_slug],
                    'price':       Decimal(data['price']),
                    'stock':       data['stock'],
                    'rating':      Decimal(data['rating']),
                    'role':        data['role'],
                    'description': data.get('description', ''),
                    'attributes':  data.get('attributes', {}),
                    'active':      True,
                },
            )
            prods[data['sku']] = obj
            verb = 'Created' if created else 'Updated'
            self.stdout.write(f'  {verb} product: {obj.sku} — {obj.name}')
        return prods

    def _seed_compatibility(self, prods: dict):
        """Create or update compatibility records."""
        created_count = updated_count = 0
        for primary_sku, accessory_sku, allowed, reason in COMPATIBILITY:
            if primary_sku not in prods or accessory_sku not in prods:
                self.stdout.write(self.style.WARNING(
                    f'  Skip compatibility {primary_sku}↔{accessory_sku}: product not found'
                ))
                continue
            _, created = Compatibility.objects.update_or_create(
                primary=prods[primary_sku],
                accessory=prods[accessory_sku],
                defaults={'allowed': allowed, 'reason': reason},
            )
            if created:
                created_count += 1
            else:
                updated_count += 1
        self.stdout.write(
            f'  Compatibility: {created_count} created, {updated_count} updated'
        )

    def _seed_rules(self, prods: dict):
        """Create or update recommendation rules."""
        created_count = updated_count = 0
        for source_sku, target_sku, priority, reason in RULES:
            if source_sku not in prods or target_sku not in prods:
                self.stdout.write(self.style.WARNING(
                    f'  Skip rule {source_sku}→{target_sku}: product not found'
                ))
                continue
            _, created = RecommendationRule.objects.update_or_create(
                source=prods[source_sku],
                target=prods[target_sku],
                defaults={'priority': priority, 'reason': reason},
            )
            if created:
                created_count += 1
            else:
                updated_count += 1
        self.stdout.write(
            f'  Rules: {created_count} created, {updated_count} updated'
        )
