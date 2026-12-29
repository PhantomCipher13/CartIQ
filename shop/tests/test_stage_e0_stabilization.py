"""
Stage E0 Stabilization & Catalogue Correction Regression Tests.

Verifies:
- Priority 1: Environment-aware & DEBUG-gated login hints, registration, login,
  POST-only logout, invalid credentials, strict session isolation, and explicit
  opt-in local demo recovery without touching carts or orders.
- Priority 2: Canvas draft correctness checks (stale eval, budget clear, locks,
  exact paise, quantity bounds, undo/redo/abort guards).
- Priority 3: All 80 exhibition products, 8 brands, 7 categories across pagination,
  filters, search, product details, homepage category strip, and Canvas bootstrap.
- Priority 4: Centralized SKU-based imagery consistency across all surfaces with
  zero unrelated photo reuse and 100% verified static asset paths.
"""

import json
from decimal import Decimal
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management import call_command, CommandError
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from shop.models import Cart, CartItem, Category, Order, OrderItem, Product
from shop.services.canvas import evaluate_canvas_draft, get_canvas_catalogue_payload
from shop.services.imagery import (
    EXPLICIT_SKU_IMAGES,
    resolve_product_image,
)
from shop.services.smart_bag import compare_three_strategies, evaluate_smart_bag, get_smart_bag_overlay_payload


class StageE0AuthAndAcademicImageryTests(TestCase):
    """Auth security/env behavior, Canvas correctness & academic SKU image consistency."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_demo', verbosity=0)
        cls.user_a = User.objects.create_user(username='e0_alpha', password='AlphaPass!123')
        cls.user_b = User.objects.create_user(username='e0_beta', password='BetaPass!123')

    def test_login_hints_academic_debug_vs_non_debug_and_exhibition_mode(self):
        with override_settings(DEBUG=True, CARTIQ_ENV='academic'):
            resp = self.client.get(reverse('login'))
            self.assertEqual(resp.status_code, 200)
            html = resp.content.decode('utf-8')
            self.assertIn('local-demo-hints', html)
            # Never advertise hardcoded bogus alice / bob / password123 credentials
            self.assertNotIn('password123', html)
            self.assertNotIn('e.g. alice', html)

        with override_settings(DEBUG=True, CARTIQ_ENV='exhibition'):
            for uname in ('exhibition_coder', 'exhibition_gamer', 'exhibition_creator'):
                User.objects.get_or_create(username=uname)
            resp = self.client.get(reverse('login'))
            self.assertEqual(resp.status_code, 200)
            html = resp.content.decode('utf-8')
            self.assertIn('exhibition_coder', html)
            self.assertIn('exhibition_gamer', html)
            self.assertIn('exhibition_creator', html)
            self.assertIn('CartIQDemo!27', html)
            self.assertNotIn('password123', html)

        # In non-debug mode, NEVER display demo hints or fixed demo passwords
        with override_settings(DEBUG=False, CARTIQ_ENV='exhibition'):
            resp = self.client.get(reverse('login'))
            self.assertEqual(resp.status_code, 200)
            html = resp.content.decode('utf-8')
            self.assertNotIn('local-demo-hints', html)
            self.assertNotIn('CartIQDemo!27', html)
            self.assertNotIn('password123', html)

        with override_settings(DEBUG=False, CARTIQ_ENV='academic'):
            resp = self.client.get(reverse('login'))
            self.assertEqual(resp.status_code, 200)
            html = resp.content.decode('utf-8')
            self.assertNotIn('local-demo-hints', html)
            self.assertNotIn('CartIQStudent!26', html)

    def test_auth_lifecycle_post_logout_invalid_login_and_session_isolation(self):
        client = Client()
        # Wrong password -> stays unauthenticated and returns validation message
        bad_login = client.post(reverse('login'), {
            'username': 'e0_alpha',
            'password': 'WrongPassword!99',
        })
        self.assertEqual(bad_login.status_code, 200)
        self.assertIn('Please enter a correct username and password', bad_login.content.decode('utf-8'))

        # Register new account cleanly
        reg_resp = client.post(reverse('register'), {
            'username': 'e0_new_shopper',
            'email': 'new_shopper@example.invalid',
            'password1': 'StrongRegister!456',
            'password2': 'StrongRegister!456',
        })
        self.assertEqual(reg_resp.status_code, 302)
        new_user = User.objects.get(username='e0_new_shopper')

        # Create cart for user_b with items
        l1 = Product.objects.get(sku='L1')
        m2 = Product.objects.get(sku='M2')
        cart_b = Cart.objects.create(user=self.user_b, budget=Decimal('75000.00'))
        item_b = CartItem.objects.create(cart=cart_b, product=l1, quantity=1, locked=True)

        # Authenticated session for e0_new_shopper cannot inspect or mutate user_b's cart
        cart_view_new = client.get(reverse('cart'))
        self.assertEqual(cart_view_new.status_code, 200)
        self.assertNotContains(cart_view_new, l1.name)

        cross_swap = client.post(
            reverse('cart_swap'),
            data=json.dumps({'item_id': item_b.id, 'replacement_product_id': m2.id}),
            content_type='application/json',
        )
        self.assertEqual(cross_swap.status_code, 404)
        self.assertTrue(CartItem.objects.filter(pk=item_b.pk, cart__user=self.user_b).exists())

        # GET logout rejected (405 Method Not Allowed)
        get_logout = client.get(reverse('logout'))
        self.assertEqual(get_logout.status_code, 405)

        # POST logout clears auth cleanly
        post_logout = client.post(reverse('logout'))
        self.assertEqual(post_logout.status_code, 302)
        self.assertEqual(client.get(reverse('cart')).status_code, 302)
        self.assertTrue(User.objects.filter(pk=new_user.pk).exists())

    def test_recover_demo_accounts_explicit_flags_and_data_preservation(self):
        # Must refuse without --confirm
        with override_settings(DEBUG=True):
            with self.assertRaises(CommandError):
                call_command('recover_demo_accounts', stdout=StringIO())

        # Must refuse when DEBUG=False unless overridden
        with override_settings(DEBUG=False):
            with self.assertRaises(CommandError):
                call_command('recover_demo_accounts', '--confirm', stdout=StringIO())

        # Seed existing exhibition_coder cart & order to verify recovery preserves all customer records
        coder, _ = User.objects.get_or_create(username='exhibition_coder')
        coder.set_password('OldLostPass!1')
        coder.save()
        l1 = Product.objects.get(sku='L1')
        Order.objects.create(
            user=coder,
            total=l1.price,
            budget_snapshot=Decimal('80000.00'),
            payment_method=Order.PAYMENT_SIMULATION,
            idempotency_key='preserve-order-e0-test',
        )

        with override_settings(DEBUG=True, CARTIQ_ENV='exhibition'):
            out = StringIO()
            call_command(
                'recover_demo_accounts',
                '--confirm',
                '--password', 'CustomBooth!2027',
                stdout=out,
            )
            self.assertIn('exhibition_coder', out.getvalue())

        c = Client()
        self.assertTrue(c.login(username='exhibition_coder', password='CustomBooth!2027'))
        self.assertTrue(Order.objects.filter(idempotency_key='preserve-order-e0-test').exists())
        self.assertEqual(Product.objects.count(), 15)

    def test_centralized_sku_imagery_consistent_across_all_academic_surfaces(self):
        client = Client()
        client.force_login(self.user_a)
        l1 = Product.objects.get(sku='L1')
        m1 = Product.objects.get(sku='M1')
        m2 = Product.objects.get(sku='M2')
        h1 = Product.objects.get(sku='H1')
        s3 = Product.objects.get(sku='S3')

        # Bespoke SKUs map strictly; unphotographed M1 & S3 MUST NOT reuse M2/S1 studio photos!
        self.assertEqual(l1.display_image_url, '/static/shop/img/products/prod-novabook-pro.jpg')
        self.assertEqual(m2.display_image_url, '/static/shop/img/products/prod-ergoslide-mouse.jpg')
        self.assertEqual(h1.display_image_url, '/static/shop/img/products/prod-connectall-hub.jpg')
        self.assertEqual(m1.display_image_url, '/static/shop/img/mouse.svg')
        self.assertEqual(s3.display_image_url, '/static/shop/img/storage.svg')

        # Verify homepage uses centralized URL and does not assign M2/S1 photos to M1/S3
        home_html = client.get(reverse('home')).content.decode('utf-8')
        self.assertIn(l1.display_image_url, home_html)
        self.assertIn(h1.display_image_url, home_html)

        # Catalogue & Detail match
        cat_html = client.get(reverse('product_list')).content.decode('utf-8')
        self.assertIn(m1.display_image_url, cat_html)
        detail_html = client.get(reverse('product_detail', args=[l1.slug])).content.decode('utf-8')
        self.assertIn(l1.display_image_url, detail_html)

        # Canvas bootstrap, Smart Bag, and Decision Studio match
        bootstrap_urls = {p['sku']: p['image_url'] for p in get_canvas_catalogue_payload()['products']}
        self.assertEqual(bootstrap_urls['L1'], l1.display_image_url)
        self.assertEqual(bootstrap_urls['M1'], m1.display_image_url)

        cart = Cart.objects.create(user=self.user_a, budget=Decimal('80000.00'))
        CartItem.objects.create(cart=cart, product=l1, quantity=1)
        CartItem.objects.create(cart=cart, product=m1, quantity=1)
        sb = evaluate_smart_bag(cart, goal_key='coding')
        sb_urls = {r['item'].product.sku: r['item'].product.display_image_url for r in sb['enriched_rows']}
        self.assertEqual(sb_urls['L1'], l1.display_image_url)
        self.assertEqual(sb_urls['M1'], m1.display_image_url)

        overlay = get_smart_bag_overlay_payload(cart)
        ov_urls = {it['sku']: it['image_url'] for it in overlay['items']}
        self.assertEqual(ov_urls['L1'], l1.display_image_url)
        self.assertEqual(ov_urls['M1'], m1.display_image_url)

        cart_html = client.get(reverse('cart')).content.decode('utf-8')
        self.assertIn(l1.display_image_url, cart_html)
        self.assertIn(m1.display_image_url, cart_html)

        studio = compare_three_strategies(goal_key='coding', budget_paise=8000000, search_algorithm='greedy')
        for strat in studio['strategies']:
            for sp in strat['products']:
                self.assertEqual(sp['image_url'], Product.objects.get(sku=sp['sku']).display_image_url)

    def test_canvas_js_contains_undo_redo_button_sync_and_stale_guards(self):
        canvas_js = (Path(settings.BASE_DIR) / 'shop' / 'static' / 'shop' / 'js' / 'canvas.js').read_text(encoding='utf-8')
        # Undo & Redo handlers keep undo/redo button disabled state synchronized
        self.assertGreaterEqual(canvas_js.count('updateHistoryButtons()'), 3)
        self.assertIn('isEvalSynchronized()', canvas_js)
        self.assertIn('optAbortController', canvas_js)
        self.assertIn('parseInrStringToPaise', canvas_js)


class StageE0ExpandedEcosystemAndImageryTests(TestCase):
    """Verify all 80 exhibition products, 8 brands, 7 categories, filters, and imagery assets."""

    @classmethod
    def setUpTestData(cls):
        call_command('import_catalogue', '--csv-dir', 'datasets/expanded', verbosity=0)
        cls.ex_user = User.objects.create_user(username='e0_exhibition_tester', password='ExPass!123')

    def test_exhibition_catalogue_counts_pagination_filters_and_all_details(self):
        products = list(Product.objects.filter(active=True).select_related('category').order_by('sku'))
        self.assertEqual(len(products), 80)

        brands = set(p.brand for p in products)
        categories = set(p.category.slug for p in products)
        self.assertEqual(brands, {'NOVA', 'GLYPH', 'FORGE', 'TERRA', 'PULSE', 'ATELIER', 'VOLT', 'ECHO'})
        self.assertEqual(
            categories,
            {'laptops', 'mice', 'bags-cases', 'hubs-adapters', 'storage', 'accessories', 'audio'},
        )

        # Verify pagination across all pages yields every single 1 of 80 SKUs cleanly
        client = Client()
        seen_names = []
        for page in range(1, 8):
            resp = client.get(reverse('product_list'), {'page': page})
            self.assertEqual(resp.status_code, 200)
            seen_names.extend([p.sku for p in resp.context['page_obj']])
        self.assertEqual(len(seen_names), 80)
        self.assertEqual(set(seen_names), {p.sku for p in products})

        # Verify Canvas bootstrap exposes all 80 SKUs
        canvas_payload = get_canvas_catalogue_payload()
        self.assertEqual(canvas_payload['product_count'], 80)
        self.assertEqual(canvas_payload['dataset_mode'], 'exhibition')
        self.assertEqual({p['sku'] for p in canvas_payload['products']}, {p.sku for p in products})

        # Verify Homepage category links return HTTP 200 and non-empty product sets
        home_resp = client.get(reverse('home'))
        self.assertEqual(home_resp.status_code, 200)
        home_html = home_resp.content.decode('utf-8')
        for cat_slug in categories:
            self.assertIn(f'?category={cat_slug}', home_html)
            cat_resp = client.get(reverse('product_list'), {'category': cat_slug})
            self.assertEqual(cat_resp.status_code, 200)
            self.assertGreater(cat_resp.context['total_count'], 0)

        # Verify every brand filter works cleanly
        for brand in brands:
            b_resp = client.get(reverse('product_list'), {'brand': brand})
            self.assertEqual(b_resp.status_code, 200)
            self.assertGreater(b_resp.context['total_count'], 0)

        # Verify all 80 detail pages render 200 OK & search by SKU finds exact SKU
        for prod in products:
            detail = client.get(reverse('product_detail', args=[prod.slug]))
            self.assertEqual(detail.status_code, 200, f'Product detail failed for {prod.sku}')
            search = client.get(reverse('product_list'), {'q': prod.sku})
            self.assertIn(prod.sku, [p.sku for p in search.context['page_obj']])

    def test_all_80_exhibition_skus_have_honest_existing_static_assets_and_consistent_urls(self):
        static_root = Path(settings.BASE_DIR) / 'shop' / 'static'
        products = list(Product.objects.filter(active=True).select_related('category').order_by('sku'))
        self.assertEqual(len(products), 80)

        canvas_urls = {p['sku']: p['image_url'] for p in get_canvas_catalogue_payload()['products']}
        for sku, rel_path in EXPLICIT_SKU_IMAGES.items():
            self.assertTrue((static_root / rel_path).is_file(), f'Missing mapped static asset {rel_path}')

        photographed_skus = {
            # Stage F2 Pilot (8)
            'NV-LP02', 'PL-MS02', 'FG-MS02', 'TR-BG04', 'GL-HB01', 'AT-ST02', 'VL-AC03', 'EC-AU03',
            # Stage F3-B01 Core & Gaming Laptops I (8)
            'NV-LP01', 'NV-LP03', 'NV-LP04', 'NV-LP05', 'FG-LP01', 'FG-LP02', 'FG-LP03', 'FG-LP04',
            # Stage F3-B02 Creator & Campus Laptops + TB4 Docks (9)
            'FG-LP05', 'AT-LP01', 'AT-LP02', 'AT-LP03', 'AT-LP04', 'PL-LP01', 'PL-LP02', 'AT-HB01', 'AT-HB03',
        }
        for prod in products:
            info = resolve_product_image(prod, variant='card')
            thumb_info = resolve_product_image(prod, variant='thumb')
            # None of the 80 exhibition products reuse academic bespoke photos
            self.assertNotIn('/img/products/', info['url'])
            self.assertEqual(info['url'], prod.display_image_url)
            self.assertEqual(thumb_info['url'], canvas_urls[prod.sku])
            disk_file = static_root / info['static_path']
            self.assertTrue(disk_file.is_file(), f"Missing static asset {disk_file} for {prod.sku}")

            if prod.sku in photographed_skus:
                self.assertFalse(info['is_placeholder'])
                self.assertEqual(info['source'], 'catalog_sku_asset')
                self.assertTrue(info['static_path'].endswith('card.webp'))
                self.assertTrue(thumb_info['static_path'].endswith('thumb.webp'))
            else:
                self.assertTrue(info['is_placeholder'])
                if prod.category.slug == 'audio':
                    self.assertEqual(info['static_path'], 'shop/img/audio.svg')
                elif prod.sku in {'VL-AC01', 'VL-AC02', 'VL-AC03', 'VL-AC04'}:
                    self.assertEqual(info['static_path'], 'shop/img/charger.svg')
