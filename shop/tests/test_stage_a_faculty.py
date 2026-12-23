"""
Stage A Regression Suite: Faculty Completion Requirements.

Covers:
- FR-05: Brand filtering, min/max price filtering & validation, combined filters, pagination
- FR-07: Exact integer-paise budget statuses (no_budget, <90%, ==90%, 90-100%, ==100%, >100%)
- FR-16: Product ImageField validation (JPEG/PNG/WebP, 2 MB max, contents, dimensions, bombs, safe filenames) + static fallback
- FR-13: Local Plotly.js analytics payload & accessible HTML fallbacks
"""

import json
import tempfile
from decimal import Decimal
from io import BytesIO
from PIL import Image

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from shop.models import Cart, CartItem, Category, Order, Product
from shop.services.analytics import compute_cart_analytics


def _make_image_bytes(fmt: str, size=(64, 64), color=(30, 90, 200)) -> bytes:
    buf = BytesIO()
    img = Image.new('RGB', size, color=color)
    img.save(buf, format=fmt)
    return buf.getvalue()


class StageAFacultyTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_demo')

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='stage_a_user', password='StrongPassword#123')
        self.client.login(username='stage_a_user', password='StrongPassword#123')

    # ── FR-05: Catalogue Filtering, Validation & Pagination ──────────────────
    def test_catalogue_brand_and_price_range_and_combined_filters(self):
        # Brand filter (case-insensitive)
        res_brand = self.client.get(reverse('product_list'), {'brand': 'ergoslide'})
        self.assertEqual(res_brand.status_code, 200)
        self.assertEqual(res_brand.context['total_count'], 1)
        self.assertContains(res_brand, 'ErgoSlide Wireless Mouse')

        # Min/Max price filter (inclusive Decimal boundary)
        res_price = self.client.get(reverse('product_list'), {'min_price': '1200', 'max_price': '1500'})
        self.assertEqual(res_price.status_code, 200)
        skus = {p.sku for p in res_price.context['products']}
        self.assertEqual(skus, {'B1', 'H1'})

        # Combined filters (category + min_price + role + sort + q)
        res_combo = self.client.get(reverse('product_list'), {
            'category': 'laptops',
            'role': 'primary',
            'min_price': '40000',
            'max_price': '60000',
            'sort': 'price_desc',
            'q': 'Nova',
        })
        self.assertEqual(res_combo.status_code, 200)
        self.assertEqual(res_combo.context['total_count'], 1)
        self.assertContains(res_combo, 'NovaBook Pro 15.6 USB-C')

    def test_catalogue_rejects_invalid_and_inverted_price_inputs(self):
        invalid_cases = [
            {'min_price': '-100'},
            {'max_price': '-1'},
            {'min_price': 'NaN'},
            {'max_price': 'Infinity'},
            {'min_price': 'abc'},
            {'max_price': '100.999'},
            {'min_price': '5000', 'max_price': '1000'},
        ]
        for params in invalid_cases:
            res = self.client.get(reverse('product_list'), params)
            self.assertEqual(res.status_code, 200, f'Failed on {params}')
            self.assertTrue(res.context['price_error'], f'Expected price_error for {params}')
            self.assertEqual(res.context['total_count'], 0)
            self.assertContains(res, 'Invalid Price Range')

    def test_catalogue_pagination_preserves_active_filters(self):
        # 15 seeded items -> page 1 has 12, page 2 has 3
        res_p1 = self.client.get(reverse('product_list'))
        self.assertEqual(len(res_p1.context['products']), 12)
        self.assertTrue(res_p1.context['page_obj'].has_next())

        res_p2 = self.client.get(reverse('product_list'), {'page': 2, 'role': 'accessory', 'sort': 'price_asc'})
        self.assertEqual(res_p2.status_code, 200)
        self.assertContains(res_p2, 'role=accessory')
        self.assertContains(res_p2, 'sort=price_asc')

    # ── FR-07: Exact Budget Thresholds ────────────────────────────────────────
    def test_budget_status_thresholds_all_six_states(self):
        cat = Category.objects.get(slug='mice')
        unit_prod = Product.objects.create(
            sku='UNIT100', name='Unit Test Item', brand='Test', slug='unit-100',
            category=cat, price=Decimal('100.00'), stock=20, role=Product.ROLE_ACCESSORY,
        )
        cart = Cart.objects.create(user=self.user, budget=None)
        CartItem.objects.create(cart=cart, product=unit_prod, quantity=1)

        # 1. No budget
        a0 = compute_cart_analytics(cart)
        self.assertEqual(a0['budget_status'], 'no_budget')
        self.assertEqual(a0['budget_status_label'], 'No Budget Configured')

        # Budget = ₹1,000.00 -> 90% = ₹900.00
        cart.budget = Decimal('1000.00')
        cart.save()

        # 2. Below 90% (₹800 = 80%)
        item = cart.items.first()
        item.quantity = 8
        item.save()
        a_under = compute_cart_analytics(cart)
        self.assertEqual(a_under['budget_status'], 'within_budget')
        self.assertEqual(a_under['budget_status_label'], 'Within Budget')

        # 3. Exactly 90% (₹900 = 90.00%)
        item.quantity = 9
        item.save()
        a_exact90 = compute_cart_analytics(cart)
        self.assertEqual(a_exact90['budget_status'], 'near_limit')
        self.assertEqual(a_exact90['budget_status_label'], 'Near Budget Limit')

        # 4. Between 90% and 100% (₹950.00 via 0.50 accessory or ₹1,000 budget)
        half_prod = Product.objects.create(
            sku='UNIT50', name='Half Unit Item', brand='Test', slug='unit-50',
            category=cat, price=Decimal('50.00'), stock=5, role=Product.ROLE_ACCESSORY,
        )
        half_item = CartItem.objects.create(cart=cart, product=half_prod, quantity=1)
        a_mid = compute_cart_analytics(cart)
        self.assertEqual(a_mid['budget_status'], 'near_limit')

        # 5. Exactly 100% (₹1,000.00 == ₹1,000.00)
        half_item.delete()
        item.quantity = 10
        item.save()
        a_100 = compute_cart_analytics(cart)
        self.assertEqual(a_100['budget_status'], 'budget_reached')
        self.assertEqual(a_100['budget_status_label'], 'Budget Reached')
        self.assertFalse(a_100['is_over_budget'])

        # 6. Over 100% (₹1,100.00 > ₹1,000.00)
        item.quantity = 11
        item.save()
        a_over = compute_cart_analytics(cart)
        self.assertEqual(a_over['budget_status'], 'over_budget')
        self.assertEqual(a_over['budget_status_label'], 'Over Budget')
        self.assertTrue(a_over['is_over_budget'])

        cart_html = self.client.get(reverse('cart')).content.decode('utf-8')
        self.assertIn('Over Budget', cart_html)

    # ── FR-16: Product ImageField Validation & Static Fallbacks ───────────────
    def test_product_uploaded_image_validation_and_safe_filename(self):
        cat = Category.objects.get(slug='accessories')
        with tempfile.TemporaryDirectory() as media_dir:
            with override_settings(MEDIA_ROOT=media_dir):
                for fmt, ext in [('JPEG', 'jpg'), ('PNG', 'png'), ('WEBP', 'webp')]:
                    raw = _make_image_bytes(fmt, size=(80, 80))
                    upload = SimpleUploadedFile(f'../../unsafe_name.{ext}', raw, content_type=f'image/{ext}')
                    prod = Product(
                        sku=f'UP_{fmt}', name=f'Upload {fmt}', brand='NOVA',
                        slug=f'upload-{fmt.lower()}', category=cat,
                        price=Decimal('1000.00'), stock=2,
                        uploaded_image=upload,
                    )
                    prod.full_clean()
                    prod.save()
                    # Safe generated path under products/, never preserving '..' or client filename
                    self.assertTrue(prod.uploaded_image.name.startswith('products/up_'))
                    self.assertNotIn('unsafe_name', prod.uploaded_image.name)
                    self.assertIn('/media/products/', prod.display_image_url)

                # Reject spoofed SVG/text masquerading as .jpg
                spoof = SimpleUploadedFile('fake.jpg', b'<svg><script>alert(1)</script></svg>', content_type='image/jpeg')
                bad_prod = Product(
                    sku='BAD1', name='Bad Spoof', brand='NOVA', slug='bad-spoof',
                    category=cat, price=Decimal('1000.00'), stock=1, uploaded_image=spoof,
                )
                with self.assertRaises(ValidationError):
                    bad_prod.full_clean()

                # Reject oversized > 2 MB upload
                oversized = SimpleUploadedFile('huge.png', b'\x89PNG\r\n\x1a\n' + b'0' * (2 * 1024 * 1024 + 10))
                big_prod = Product(
                    sku='BAD2', name='Oversized', brand='NOVA', slug='bad-size',
                    category=cat, price=Decimal('1000.00'), stock=1, uploaded_image=oversized,
                )
                with self.assertRaises(ValidationError):
                    big_prod.full_clean()

                # Reject tiny dimensions (< 16px)
                tiny_raw = _make_image_bytes('PNG', size=(4, 4))
                tiny = SimpleUploadedFile('tiny.png', tiny_raw, content_type='image/png')
                tiny_prod = Product(
                    sku='BAD3', name='Tiny', brand='NOVA', slug='bad-tiny',
                    category=cat, price=Decimal('1000.00'), stock=1, uploaded_image=tiny,
                )
                with self.assertRaises(ValidationError):
                    tiny_prod.full_clean()

                # Reject decompression bomb (> 16 MP, e.g., 5000 x 5000 white image compressing small)
                bomb_raw = _make_image_bytes('PNG', size=(5000, 5000), color=(255, 255, 255))
                bomb = SimpleUploadedFile('bomb.png', bomb_raw, content_type='image/png')
                bomb_prod = Product(
                    sku='BAD4', name='Bomb', brand='NOVA', slug='bad-bomb',
                    category=cat, price=Decimal('1000.00'), stock=1, uploaded_image=bomb,
                )
                with self.assertRaises(ValidationError):
                    bomb_prod.full_clean()

        # Centralized SKU-based resolution preserves verified photo for L1 and SVG fallback for unphotographed items
        l1 = Product.objects.get(sku='L1')
        self.assertFalse(l1.uploaded_image)
        self.assertIn('/static/shop/img/products/prod-novabook-pro.jpg', l1.display_image_url)

        unphotographed_laptop = Product.objects.create(
            sku='L_SVG_TEST',
            name='SVG Fallback Test Laptop',
            brand='NOVA',
            slug='svg-fallback-test-laptop',
            category=l1.category,
            price=Decimal('45000.00'),
            stock=2,
            role=Product.ROLE_PRIMARY,
        )
        self.assertIn('/static/shop/img/laptop.svg', unphotographed_laptop.display_image_url)

    # ── FR-13: Local Plotly.js Analytics & Honest Data Serialization ──────────
    def test_analytics_uses_local_plotly_bundle_and_real_chart_data(self):
        l1 = Product.objects.get(sku='L1')  # 50,000
        m1 = Product.objects.get(sku='M1')  # 800
        cart = Cart.objects.create(user=self.user, budget=Decimal('56000.00'))
        CartItem.objects.create(cart=cart, product=l1, quantity=1)
        CartItem.objects.create(cart=cart, product=m1, quantity=1)

        res = self.client.get(reverse('analytics_dashboard'))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode('utf-8')
        # Uses locally vendored Plotly.js bundle (never external CDN)
        self.assertIn('/static/shop/js/vendor/plotly-basic-2.35.2.min.js', html)
        self.assertNotIn('cdn.plot.ly', html)
        self.assertIn('analytics-charts-data', html)
        payload = res.context['charts_payload']
        self.assertEqual(payload['budget_donut']['budget_status'], 'near_limit')
        self.assertGreater(len(payload['recommendation_scores']), 0)
        self.assertEqual(payload['optimization_comparison']['realized_savings_inr'], 0.0)
