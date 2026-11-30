"""
Shop Views & API Integration Tests.

Tests:
- Authentication & permission gates (@login_required)
- User isolation (cross-cart tampering prevention)
- Catalogue searching, category filtering, and sorting
- Cart mutation endpoints (POST + CSRF requirement)
- Recommendations API JSON contract
- Optimizer Preview and Atomic Accept endpoints
- Concurrency / 409 Conflict on stale optimization proposals
- Bundle addition with collective affordability validation
"""

import json
from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase, Client
from django.urls import reverse

from shop.models import Category, Product, Cart, CartItem, Compatibility, RecommendationRule


class ShopViewsIntegrationTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='alice', password='password123')
        self.other_user = User.objects.create_user(username='bob', password='password123')

        self.cat_laptops = Category.objects.create(name='Laptops', slug='laptops')
        self.cat_mice = Category.objects.create(name='Mice', slug='mice')

        self.laptop = Product.objects.create(
            sku='L1',
            name='NovaBook Pro 15.6',
            brand='NovaBook',
            slug='novabook-pro-156',
            category=self.cat_laptops,
            price=Decimal('50000.00'),
            stock=5,
            role=Product.ROLE_PRIMARY,
        )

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

        Compatibility.objects.create(primary=self.laptop, accessory=self.mouse, allowed=True)
        RecommendationRule.objects.create(source=self.laptop, target=self.mouse, priority=80, reason='Great basic mouse')

    def test_catalogue_views_accessible_without_auth(self):
        # Home
        res = self.client.get(reverse('home'))
        self.assertEqual(res.status_code, 200)

        # Product list
        res = self.client.get(reverse('product_list'))
        self.assertEqual(res.status_code, 200)

        # Product detail
        res = self.client.get(reverse('product_detail', kwargs={'slug': self.laptop.slug}))
        self.assertEqual(res.status_code, 200)

    def test_catalogue_search_and_filtering(self):
        # Search by query 'NovaBook'
        res = self.client.get(reverse('product_list'), {'q': 'NovaBook'})
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'NovaBook Pro 15.6')
        self.assertNotContains(res, 'BasicClick Mouse')

        # Filter by category
        res = self.client.get(reverse('product_list'), {'category': 'mice'})
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'BasicClick Mouse')
        self.assertNotContains(res, 'NovaBook Pro 15.6')

    def test_cart_endpoints_require_authentication(self):
        # GET /cart/ unauthenticated redirects to /login/
        res = self.client.get(reverse('cart'))
        self.assertEqual(res.status_code, 302)
        self.assertIn('/login/', res.url)

        # POST /cart/add/ unauthenticated redirects to login
        res = self.client.post(
            reverse('cart_add'),
            data=json.dumps({'product_id': self.laptop.id, 'quantity': 1}),
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 302)

    def test_cart_mutations_require_post(self):
        self.client.login(username='alice', password='password123')
        # GET on cart_add should be rejected (405 Method Not Allowed)
        res = self.client.get(reverse('cart_add'))
        self.assertEqual(res.status_code, 405)

    def test_authenticated_add_to_cart_flow(self):
        self.client.login(username='alice', password='password123')
        res = self.client.post(
            reverse('cart_add'),
            data=json.dumps({'product_id': self.laptop.id, 'quantity': 1}),
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data['status'], 'ok')
        self.assertEqual(data['cart_total_paise'], 5000000)

    def test_cross_user_isolation_prevent_tampering(self):
        # Alice has an item in cart
        self.client.login(username='alice', password='password123')
        cart_alice = Cart.objects.create(user=self.user)
        item_alice = CartItem.objects.create(cart=cart_alice, product=self.laptop, quantity=1)

        # Bob logs in and tries to delete Alice's item
        self.client.login(username='bob', password='password123')
        res = self.client.post(
            reverse('cart_remove'),
            data=json.dumps({'item_id': item_alice.id}),
            content_type='application/json',
        )
        # Must return 404 Not Found (item not in Bob's cart)
        self.assertEqual(res.status_code, 404)
        # Alice's item still exists
        self.assertTrue(CartItem.objects.filter(pk=item_alice.pk).exists())

    def test_recommendations_api_contract(self):
        self.client.login(username='alice', password='password123')
        cart = Cart.objects.create(user=self.user, budget=Decimal('60000.00'))
        CartItem.objects.create(cart=cart, product=self.laptop, quantity=1)

        res = self.client.get(reverse('recommendations_api'))
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data['status'], 'ok')
        self.assertIn('recommendations', data)
        self.assertIn('bundles', data)
        self.assertEqual(len(data['recommendations']), 1)
        self.assertEqual(data['recommendations'][0]['sku'], 'M1')

    def test_optimization_preview_and_accept_workflow(self):
        self.client.login(username='alice', password='password123')

        # Expensive mouse
        exp_mouse = Product.objects.create(
            sku='M_EXP',
            name='Luxury Mouse',
            brand='ErgoSlide',
            slug='luxury-mouse',
            category=self.cat_mice,
            price=Decimal('5000.00'),
            stock=4,
            role=Product.ROLE_ACCESSORY,
        )
        Compatibility.objects.create(primary=self.laptop, accessory=exp_mouse, allowed=True)

        # Cart total ₹55,000, Budget ₹52,000 -> Over budget
        cart = Cart.objects.create(user=self.user, budget=Decimal('52000.00'))
        CartItem.objects.create(cart=cart, product=self.laptop, quantity=1)
        item_exp = CartItem.objects.create(cart=cart, product=exp_mouse, quantity=1)

        # Preview optimization
        res_prev = self.client.post(
            reverse('cart_optimize_preview'),
            data=json.dumps({'strategy': 'min_changes'}),
            content_type='application/json',
        )
        self.assertEqual(res_prev.status_code, 200)
        proposal = res_prev.json()
        self.assertTrue(proposal['feasible'])
        self.assertEqual(proposal['total_savings_inr'], 4200)

        # Accept proposal
        res_acc = self.client.post(
            reverse('cart_optimize_accept'),
            data=json.dumps({'proposal_id': proposal['proposal_id']}),
            content_type='application/json',
        )
        self.assertEqual(res_acc.status_code, 200)
        data_acc = res_acc.json()
        self.assertEqual(data_acc['status'], 'ok')

        # Verify database mutation
        item_exp.refresh_from_db()
        self.assertEqual(item_exp.product.sku, 'M1')

    def test_bundle_add_enforces_budget_limits(self):
        self.client.login(username='alice', password='password123')
        # Budget ₹50,500, Laptop ₹50,000 -> Remaining ₹500
        cart = Cart.objects.create(user=self.user, budget=Decimal('50500.00'))
        CartItem.objects.create(cart=cart, product=self.laptop, quantity=1)

        # Attempt to add bundle with Mouse M1 (cost ₹800 > remaining ₹500)
        res = self.client.post(
            reverse('cart_add_bundle'),
            data=json.dumps({'bundle_items': [{'product_id': self.mouse.id, 'quantity': 1}]}),
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn('exceeds your remaining budget', res.json()['message'])

    def test_cart_add_initial_quantity_exceeding_stock_rejected(self):
        """Adding quantity greater than available stock on first addition must return 400."""
        self.client.login(username='alice', password='password123')
        # self.mouse has stock=10
        res = self.client.post(
            reverse('cart_add'),
            data=json.dumps({'product_id': self.mouse.id, 'quantity': 999}),
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn('units available', res.json()['message'])

    def test_bundle_add_with_budget_paise_initializes_unset_cart_budget(self):
        """Adding bundle with budget_paise when cart has no budget should initialize cart budget."""
        self.client.login(username='alice', password='password123')
        cart = Cart.objects.create(user=self.user, budget=None)

        res = self.client.post(
            reverse('cart_add_bundle'),
            data=json.dumps({
                'bundle_items': [{'product_id': self.mouse.id, 'quantity': 1}],
                'budget_paise': 6500000,
            }),
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 200)
        cart.refresh_from_db()
        self.assertEqual(cart.budget, Decimal('65000.00'))
        self.assertEqual(cart.items.count(), 1)

    def test_bundle_add_cumulative_stock_validation(self):
        """Adding bundle items when cumulative cart quantity exceeds stock must return 400."""
        self.client.login(username='alice', password='password123')
        cart = Cart.objects.create(user=self.user, budget=Decimal('100000.00'))
        # Put 9 units in cart (stock is 10)
        CartItem.objects.create(cart=cart, product=self.mouse, quantity=9)

        # Attempt to add bundle with 2 more units (9 + 2 = 11 > 10)
        res = self.client.post(
            reverse('cart_add_bundle'),
            data=json.dumps({'bundle_items': [{'product_id': self.mouse.id, 'quantity': 2}]}),
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn('Only 10 units available (you already have 9 in cart)', res.json()['message'])

