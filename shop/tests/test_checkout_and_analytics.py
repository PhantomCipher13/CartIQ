"""
Unit and Integration Tests for Phase 06: Atomic Checkout & Spend Analytics.

Tests:
- Successful checkout flow with conditional F expressions
- Empty cart checkout rejection
- Over-budget cart checkout rejection
- Insufficient stock detection and all-or-nothing rollback
- Duplicate checkout request protection (Idempotency Key)
- Unauthorized access and user order isolation
- Immutable order line price snapshots against catalogue edits
- Inventory consistency verification
- Cart clearing on successful placement
- Attributable realized savings vs potential draft savings
- Analytics dashboard metrics and category breakdown
"""

import json
from decimal import Decimal
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import transaction
from django.test import TestCase
from django.urls import reverse

from shop.models import Cart, CartItem, Category, Order, OrderItem, Product
from shop.services.analytics import (
    compute_cart_category_spend,
    compute_user_order_analytics,
    compute_full_dashboard_analytics,
)


class CheckoutAndAnalyticsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='buyer', password='password123')
        self.other_user = User.objects.create_user(username='intruder', password='password123')

        self.cat_laptops = Category.objects.create(name='Laptops', slug='laptops')
        self.cat_mice = Category.objects.create(name='Mice', slug='mice')
        self.cat_hubs = Category.objects.create(name='Hubs & Adapters', slug='hubs-adapters')

        # Primary Laptop: ₹50,000, stock = 5
        self.laptop = Product.objects.create(
            sku='L1',
            name='NovaBook Pro 15.6',
            brand='NovaBook',
            slug='novabook-pro',
            category=self.cat_laptops,
            price=Decimal('50000.00'),
            stock=5,
            role=Product.ROLE_PRIMARY,
        )

        # Mouse: ₹800, stock = 10
        self.mouse = Product.objects.create(
            sku='M1',
            name='BasicClick Mouse',
            brand='BasicClick',
            slug='basicclick-m1',
            category=self.cat_mice,
            price=Decimal('800.00'),
            stock=10,
            role=Product.ROLE_ACCESSORY,
        )

        # Hub: ₹1,500, stock = 2
        self.hub = Product.objects.create(
            sku='H1',
            name='ConnectAll USB-C Hub',
            brand='ConnectAll',
            slug='connectall-h1',
            category=self.cat_hubs,
            price=Decimal('1500.00'),
            stock=2,
            role=Product.ROLE_ACCESSORY,
        )

    def test_unauthorized_access_redirects_to_login(self):
        """Unauthenticated requests to checkout endpoints must redirect to login."""
        res_get = self.client.get(reverse('checkout'))
        self.assertEqual(res_get.status_code, 302)
        self.assertIn('/login/', res_get.url)

        res_post = self.client.post(reverse('checkout_confirm'))
        self.assertEqual(res_post.status_code, 302)
        self.assertIn('/login/', res_post.url)

        res_analytics = self.client.get(reverse('analytics_dashboard'))
        self.assertEqual(res_analytics.status_code, 302)

    def test_empty_cart_checkout_rejected(self):
        """Checking out with an empty cart must be rejected without creating an order."""
        self.client.login(username='buyer', password='password123')
        Cart.objects.create(user=self.user)

        res = self.client.get(reverse('checkout'))
        self.assertEqual(res.status_code, 302)
        self.assertIn('/cart/', res.url)

        # Direct POST attempt with token
        session = self.client.session
        session['checkout_token'] = 'test-token'
        session.save()

        res_post = self.client.post(reverse('checkout_confirm'), {'idempotency_token': 'test-token'})
        self.assertEqual(res_post.status_code, 302)
        self.assertEqual(Order.objects.count(), 0)

    def test_over_budget_cart_checkout_rejected(self):
        """Over-budget cart is allowed as draft, but strictly rejected at checkout."""
        self.client.login(username='buyer', password='password123')
        # Budget ₹50,500, but items total ₹50,800
        cart = Cart.objects.create(user=self.user, budget=Decimal('50500.00'))
        CartItem.objects.create(cart=cart, product=self.laptop, quantity=1)
        CartItem.objects.create(cart=cart, product=self.mouse, quantity=1)

        # GET review page indicates over-budget
        res_get = self.client.get(reverse('checkout'))
        self.assertEqual(res_get.status_code, 200)
        self.assertTrue(res_get.context['is_over_budget'])

        # POST attempt is blocked
        token = res_get.context['idempotency_token']
        res_post = self.client.post(reverse('checkout_confirm'), {'idempotency_token': token})
        self.assertEqual(res_post.status_code, 302)
        self.assertEqual(Order.objects.count(), 0)
        # Verify stock untouched
        self.laptop.refresh_from_db()
        self.assertEqual(self.laptop.stock, 5)

    def test_successful_atomic_checkout_flow(self):
        """
        Valid cart within budget checkout:
        - Atomically decrements stock using F expressions
        - Snapshots immutable Order and OrderItems
        - Clears the user's cart
        - Redirects to checkout_success
        """
        self.client.login(username='buyer', password='password123')
        # Budget ₹55,000, Total ₹51,600 (L1: 50k, M1: 800 x 2)
        cart = Cart.objects.create(user=self.user, budget=Decimal('55000.00'))
        CartItem.objects.create(cart=cart, product=self.laptop, quantity=1)
        CartItem.objects.create(cart=cart, product=self.mouse, quantity=2)

        # Fetch checkout page to get valid session token
        res_get = self.client.get(reverse('checkout'))
        self.assertEqual(res_get.status_code, 200)
        token = res_get.context['idempotency_token']

        # Confirm checkout
        res_post = self.client.post(reverse('checkout_confirm'), {
            'idempotency_token': token,
            'payment_method': Order.PAYMENT_COD,
        })
        self.assertEqual(res_post.status_code, 302)

        # Verify Order creation
        self.assertEqual(Order.objects.count(), 1)
        order = Order.objects.first()
        self.assertEqual(order.user, self.user)
        self.assertEqual(order.total, Decimal('51600.00'))
        self.assertEqual(order.budget_snapshot, Decimal('55000.00'))
        self.assertEqual(order.status, Order.STATUS_CONFIRMED)
        self.assertEqual(order.payment_method, Order.PAYMENT_COD)
        self.assertEqual(order.idempotency_key, token)

        # Verify immutable OrderItem snapshots
        items = list(order.items.all().order_by('product_sku'))
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].product_sku, 'L1')
        self.assertEqual(items[0].product_name, 'NovaBook Pro 15.6')
        self.assertEqual(items[0].category_name, 'Laptops')
        self.assertEqual(items[0].unit_price, Decimal('50000.00'))
        self.assertEqual(items[0].quantity, 1)

        self.assertEqual(items[1].product_sku, 'M1')
        self.assertEqual(items[1].unit_price, Decimal('800.00'))
        self.assertEqual(items[1].quantity, 2)

        # Verify inventory atomic decrement
        self.laptop.refresh_from_db()
        self.mouse.refresh_from_db()
        self.assertEqual(self.laptop.stock, 4)  # 5 - 1 = 4
        self.assertEqual(self.mouse.stock, 8)   # 10 - 2 = 8

        # Verify cart was cleared
        cart.refresh_from_db()
        self.assertEqual(cart.items.count(), 0)

        # Verify checkout_success view renders cleanly
        res_success = self.client.get(reverse('checkout_success', kwargs={'order_id': order.id}))
        self.assertEqual(res_success.status_code, 200)
        self.assertContains(res_success, f"Order #{order.id}")

    def test_insufficient_stock_triggers_complete_atomic_rollback(self):
        """
        If any product has insufficient stock during checkout execution,
        the entire transaction must roll back with zero inventory deducted.
        """
        self.client.login(username='buyer', password='password123')
        cart = Cart.objects.create(user=self.user, budget=Decimal('60000.00'))
        CartItem.objects.create(cart=cart, product=self.laptop, quantity=1)
        # Request 5 hubs, but self.hub only has stock=2!
        CartItem.objects.create(cart=cart, product=self.hub, quantity=5)

        res_get = self.client.get(reverse('checkout'))
        token = res_get.context['idempotency_token']

        # Attempt to confirm checkout
        res_post = self.client.post(reverse('checkout_confirm'), {'idempotency_token': token})
        self.assertEqual(res_post.status_code, 302)

        # Verification of complete rollback:
        self.assertEqual(Order.objects.count(), 0)
        self.laptop.refresh_from_db()
        self.hub.refresh_from_db()
        self.assertEqual(self.laptop.stock, 5)  # Rolled back! NOT decremented to 4.
        self.assertEqual(self.hub.stock, 2)     # Unchanged.
        cart.refresh_from_db()
        self.assertEqual(cart.items.count(), 2) # Cart items preserved!

    def test_duplicate_order_submission_idempotency_protection(self):
        """Submitting the same idempotency token twice must NOT duplicate orders or stock deduction."""
        self.client.login(username='buyer', password='password123')
        cart = Cart.objects.create(user=self.user, budget=Decimal('60000.00'))
        CartItem.objects.create(cart=cart, product=self.laptop, quantity=1)

        res_get = self.client.get(reverse('checkout'))
        token = res_get.context['idempotency_token']

        # First submission
        res1 = self.client.post(reverse('checkout_confirm'), {'idempotency_token': token})
        self.assertEqual(res1.status_code, 302)
        self.assertEqual(Order.objects.count(), 1)
        first_order = Order.objects.first()
        self.laptop.refresh_from_db()
        self.assertEqual(self.laptop.stock, 4)

        # Resubmit identical token (e.g. accidental double-click)
        res2 = self.client.post(reverse('checkout_confirm'), {'idempotency_token': token})
        self.assertEqual(res2.status_code, 302)
        self.assertEqual(Order.objects.count(), 1)  # Still only 1 order!
        self.laptop.refresh_from_db()
        self.assertEqual(self.laptop.stock, 4)     # Stock not decremented again!
        self.assertIn(f"/checkout/success/{first_order.id}/", res2.url)

    def test_order_price_snapshots_immutable_against_catalogue_edits(self):
        """
        Catalogue price edits after an order must NOT alter historical order items.
        """
        self.client.login(username='buyer', password='password123')
        cart = Cart.objects.create(user=self.user, budget=Decimal('10000.00'))
        CartItem.objects.create(cart=cart, product=self.mouse, quantity=1)

        res_get = self.client.get(reverse('checkout'))
        token = res_get.context['idempotency_token']
        self.client.post(reverse('checkout_confirm'), {'idempotency_token': token})

        order = Order.objects.first()
        order_item = order.items.first()
        self.assertEqual(order_item.unit_price, Decimal('800.00'))

        # Later, administrator raises catalogue price of M1 to ₹1,500
        self.mouse.price = Decimal('1500.00')
        self.mouse.save()

        # Order item snapshot must remain ₹800.00
        order_item.refresh_from_db()
        self.assertEqual(order_item.unit_price, Decimal('800.00'))
        self.assertEqual(order_item.subtotal, Decimal('800.00'))

    def test_user_order_isolation(self):
        """A user cannot view another user's order receipt."""
        order = Order.objects.create(
            user=self.user,
            total=Decimal('50000.00'),
            status=Order.STATUS_CONFIRMED,
        )

        # Log in as other_user
        self.client.login(username='intruder', password='password123')
        res = self.client.get(reverse('order_detail', kwargs={'order_id': order.id}))
        self.assertEqual(res.status_code, 404)

        res_success = self.client.get(reverse('checkout_success', kwargs={'order_id': order.id}))
        self.assertEqual(res_success.status_code, 404)

    def test_analytics_dashboard_service_and_view(self):
        """
        Verify analytics calculations:
        - Category spend breakdown
        - Lifetime order metrics
        - Realized savings tracking
        """
        # Create 1 confirmed past order with attributable realized savings
        Order.objects.create(
            user=self.user,
            total=Decimal('51600.00'),
            budget_snapshot=Decimal('55000.00'),
            savings_realized=Decimal('2200.00'),
            status=Order.STATUS_CONFIRMED,
        )

        # Active cart with Laptop and Mouse
        cart = Cart.objects.create(user=self.user, budget=Decimal('60000.00'))
        CartItem.objects.create(cart=cart, product=self.laptop, quantity=1)
        CartItem.objects.create(cart=cart, product=self.mouse, quantity=1)

        # Test pure service calculations
        cat_spend = compute_cart_category_spend(cart)
        self.assertEqual(len(cat_spend), 2)
        self.assertEqual(cat_spend[0]['slug'], 'laptops')
        self.assertEqual(cat_spend[0]['total_inr'], 50000)

        order_analytics = compute_user_order_analytics(self.user)
        self.assertEqual(order_analytics['total_orders'], 1)
        self.assertEqual(order_analytics['lifetime_total_inr'], 51600)
        self.assertEqual(order_analytics['lifetime_savings_inr'], 2200)

        # Test Analytics Dashboard HTTP view
        self.client.login(username='buyer', password='password123')
        res = self.client.get(reverse('analytics_dashboard'))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Shopping & Budget Analytics")
        self.assertContains(res, "Active Cart Category Allocation")
        self.assertContains(res, "Historical Purchase Intelligence")

    def test_malformed_or_missing_idempotency_token_rejected(self):
        """Checkout must strictly reject missing or non-UUIDv4 idempotency tokens."""
        self.client.login(username='buyer', password='password123')
        cart = Cart.objects.create(user=self.user, budget=Decimal('60000.00'))
        CartItem.objects.create(cart=cart, product=self.laptop, quantity=1)

        # 1. Missing token
        res_missing = self.client.post(reverse('checkout_confirm'), {'idempotency_token': ''})
        self.assertEqual(res_missing.status_code, 302)
        self.assertIn('/checkout/', res_missing.url)
        self.assertEqual(Order.objects.count(), 0)

        # 2. Malformed token (not a UUID)
        res_malformed = self.client.post(reverse('checkout_confirm'), {'idempotency_token': 'malformed-bad-token-123'})
        self.assertEqual(res_malformed.status_code, 302)
        self.assertIn('/checkout/', res_malformed.url)
        self.assertEqual(Order.objects.count(), 0)

    def test_inactive_product_in_cart_rolls_back_checkout(self):
        """If a product in the cart was deactivated before checkout, the order must roll back."""
        self.client.login(username='buyer', password='password123')
        cart = Cart.objects.create(user=self.user, budget=Decimal('60000.00'))
        CartItem.objects.create(cart=cart, product=self.laptop, quantity=1)

        # Deactivate laptop in catalogue
        self.laptop.active = False
        self.laptop.save()

        res_get = self.client.get(reverse('checkout'))
        token = res_get.context['idempotency_token']

        res_post = self.client.post(reverse('checkout_confirm'), {'idempotency_token': token})
        self.assertEqual(res_post.status_code, 302)
        self.assertEqual(Order.objects.count(), 0)
        self.laptop.refresh_from_db()
        self.assertEqual(self.laptop.stock, 5)  # Stock not decremented

    def test_concurrent_collision_integrity_error_handled_gracefully(self):
        """
        When two concurrent requests submit the same idempotency token and race into insert,
        the second request catching IntegrityError must gracefully redirect to checkout_success.
        """
        self.client.login(username='buyer', password='password123')
        cart = Cart.objects.create(user=self.user, budget=Decimal('60000.00'))
        CartItem.objects.create(cart=cart, product=self.laptop, quantity=1)

        res_get = self.client.get(reverse('checkout'))
        token = res_get.context['idempotency_token']

        # Pre-create an order simulating the first concurrent thread winning the race
        pre_existing_order = Order.objects.create(
            user=self.user,
            total=Decimal('50000.00'),
            idempotency_key=token,
            status=Order.STATUS_CONFIRMED,
        )

        # Second request attempts to submit the same token
        res_post = self.client.post(reverse('checkout_confirm'), {'idempotency_token': token})
        self.assertEqual(res_post.status_code, 302)
        self.assertIn(f"/checkout/success/{pre_existing_order.id}/", res_post.url)
        self.assertEqual(Order.objects.filter(idempotency_key=token).count(), 1)
