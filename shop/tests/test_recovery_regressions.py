"""
Targeted regression tests for CartIQ Development Resumption & Defect Remediation.

Covers every confirmed critical/high functional, optimization, serialization,
compatibility, cart safety, checkout, security, INR formatting, and UI copy
defect remediated before advancing to Passes 03-08.
"""

import json
import uuid
from decimal import Decimal
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from shop.formatting import format_inr_decimal, format_inr_paise
from shop.models import Cart, CartItem, Category, Compatibility, Order, Product
from shop.services.advanced_optimization import (
    GOAL_CODING,
    GOAL_GAMING,
    STRATEGY_BALANCED_VALUE,
    optimize_goal_setup,
)
from shop.services.benchmarks import run_expanded_benchmark_suite
from shop.services.compatibility import check_compatibility
from shop.services.optimization import accept_optimization_proposal, preview_optimization
from shop.services.recommendation import get_recommendations


class RecoveryRegressionTests(TestCase):
    """Regression suite covering confirmed defects from the Principal Review."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_demo')

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='recovery_alice', password='StrongPassword#123')
        self.other_user = User.objects.create_user(username='recovery_bob', password='StrongPassword#123')
        self.client.login(username='recovery_alice', password='StrongPassword#123')

    # ── 1. Indian INR formatting ────────────────────────────────────────────
    def test_indian_inr_formatting_and_paise_preservation(self):
        self.assertEqual(format_inr_paise(8000000), '80,000')
        self.assertEqual(format_inr_paise(123456700), '12,34,567')
        self.assertEqual(format_inr_paise(4999999), '49,999.99')
        self.assertEqual(format_inr_paise(105), '1.05')
        self.assertEqual(format_inr_paise(-150050), '-1,500.50')
        self.assertEqual(format_inr_decimal(Decimal('150000.00')), '1,50,000')
        self.assertEqual(format_inr_decimal(Decimal('49999.99')), '49,999.99')

    # ── 2. Setup Builder route, goal selection & budget_paise contract ──────
    def test_setup_builder_goal_query_preselected_and_budget_paise_honored(self):
        res = self.client.get(reverse('goal_builder') + '?goal=gaming')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.context['selected_goal'], 'gaming')
        self.assertContains(res, '<option value="gaming" selected')

        # Tight gaming budget ₹52,500 -> 5,250,000 paise (must NOT silently default to ₹65,000)
        api_url = reverse('goal_builder_optimize_api')
        self.assertEqual(api_url, '/setup/builder/optimize/')
        api_res = self.client.post(
            api_url,
            data=json.dumps({
                'goal': 'gaming',
                'budget_paise': 5250000,
                'strategy': 'balanced_value',
                'algorithm': 'backtracking',
            }),
            content_type='application/json',
        )
        self.assertEqual(api_res.status_code, 200)
        payload = api_res.json()
        self.assertEqual(payload['budget_paise'], 5250000)
        self.assertTrue(payload['feasible'])
        self.assertLessEqual(payload['total_cost_paise'], 5250000)
        self.assertIn('remaining_budget_paise', payload)
        self.assertIn('remaining_budget_inr', payload)
        self.assertNotIn('Cash Savings', payload.get('explanation_summary', ''))
        self.assertNotIn('budget cushion', payload.get('explanation_summary', ''))

    def test_setup_builder_locked_exceeding_budget_serializes_cleanly(self):
        api_res = self.client.post(
            reverse('goal_builder_optimize_api'),
            data=json.dumps({
                'goal': 'coding',
                'budget_paise': 1000000,  # ₹10,000 < L1 ₹52,000
                'strategy': 'balanced_value',
                'algorithm': 'backtracking',
                'locked_product_skus': ['L1'],
            }),
            content_type='application/json',
        )
        self.assertEqual(api_res.status_code, 200)
        payload = api_res.json()
        self.assertFalse(payload['feasible'])
        self.assertEqual(payload['search_status'], 'proven_infeasible')
        self.assertIsInstance(payload['products'], list)
        self.assertEqual(payload['products'][0]['sku'], 'L1')

    def test_setup_builder_strict_input_validation(self):
        api_url = reverse('goal_builder_optimize_api')
        bad_goal = self.client.post(
            api_url,
            data=json.dumps({'goal': 'unknown_goal', 'budget_paise': 6500000}),
            content_type='application/json',
        )
        self.assertEqual(bad_goal.status_code, 400)

        bool_budget = self.client.post(
            api_url,
            data=json.dumps({'goal': 'coding', 'budget_paise': True}),
            content_type='application/json',
        )
        self.assertEqual(bool_budget.status_code, 400)

        bad_locked = self.client.post(
            api_url,
            data=json.dumps({'goal': 'coding', 'budget_paise': 6500000, 'locked_product_skus': 'L1'}),
            content_type='application/json',
        )
        self.assertEqual(bad_locked.status_code, 400)

    # ── 3. Advanced optimization locked compatibility & greedy symmetry ─────
    def test_locked_incompatible_and_oos_rejected_before_search(self):
        # L1 and CB1 are explicitly incompatible in seed_demo
        incompat = optimize_goal_setup(
            goal_key=GOAL_CODING,
            budget_paise=12000000,
            strategy=STRATEGY_BALANCED_VALUE,
            search_algorithm='backtracking',
            locked_product_skus=['L1', 'CB1'],
        )
        self.assertFalse(incompat['feasible'])
        self.assertEqual(incompat['search_status'], 'proven_infeasible')

        # B2 is out of stock (stock=0) in seed_demo
        oos = optimize_goal_setup(
            goal_key=GOAL_CODING,
            budget_paise=12000000,
            strategy=STRATEGY_BALANCED_VALUE,
            search_algorithm='backtracking',
            locked_product_skus=['L1', 'B2'],
        )
        self.assertFalse(oos['feasible'])
        self.assertEqual(oos['search_status'], 'proven_infeasible')

    def test_greedy_respects_compatibility_against_locked_accessory(self):
        # Make M1 compatible ONLY with L1 and explicitly forbidden with L2
        m1 = Product.objects.get(sku='M1')
        l2 = Product.objects.get(sku='L2')
        Compatibility.objects.update_or_create(
            primary=l2, accessory=m1,
            defaults={'allowed': False, 'reason': 'Test restriction against L2'},
        )

        res = optimize_goal_setup(
            goal_key=GOAL_CODING,
            budget_paise=9000000,
            strategy=STRATEGY_BALANCED_VALUE,
            search_algorithm='greedy',
            locked_product_skus=['M1'],
        )
        self.assertTrue(res['feasible'])
        selected_skus = {item['sku'] for item in res['products']}
        self.assertIn('L1', selected_skus)
        self.assertNotIn('L2', selected_skus)

    # ── 4. Cart safety: replace failure rollback, quantities & multi-primary ─
    def test_cart_add_bundle_replace_failure_preserves_existing_cart(self):
        l1 = Product.objects.get(sku='L1')
        b2 = Product.objects.get(sku='B2')  # stock = 0
        cart = Cart.objects.create(user=self.user, budget=Decimal('75000.00'))
        CartItem.objects.create(cart=cart, product=l1, quantity=1, locked=True)

        res = self.client.post(
            reverse('cart_add_bundle'),
            data=json.dumps({
                'replace_cart': True,
                'budget_paise': 9000000,
                'bundle_items': [
                    {'product_id': l1.pk, 'quantity': 1},
                    {'product_id': b2.pk, 'quantity': 1},
                ],
            }),
            content_type='application/json',
        )
        self.assertEqual(res.status_code, 400)
        cart.refresh_from_db()
        # Existing cart and budget MUST remain completely untouched
        self.assertEqual(cart.items.count(), 1)
        self.assertEqual(cart.items.first().product.sku, 'L1')
        self.assertTrue(cart.items.first().locked)
        self.assertEqual(cart.budget, Decimal('75000.00'))

    def test_cart_bundle_aggregates_duplicate_ids_and_rejects_invalid_qty(self):
        m1 = Product.objects.get(sku='M1')
        m1.stock = 2
        m1.save()

        # Duplicate product_id rows totaling 3 > stock 2 must be rejected
        dup_res = self.client.post(
            reverse('cart_add_bundle'),
            data=json.dumps({
                'bundle_items': [
                    {'product_id': m1.pk, 'quantity': 2},
                    {'product_id': m1.pk, 'quantity': 1},
                ],
            }),
            content_type='application/json',
        )
        self.assertEqual(dup_res.status_code, 400)

        # Negative and boolean quantities rejected cleanly across cart APIs
        for qty in (0, -1, True):
            res_add = self.client.post(
                reverse('cart_add'),
                data=json.dumps({'product_id': m1.pk, 'quantity': qty}),
                content_type='application/json',
            )
            self.assertEqual(res_add.status_code, 400)

    def test_multiple_primaries_detected_explicitly(self):
        l1 = Product.objects.get(sku='L1')
        l2 = Product.objects.get(sku='L2')
        cart = Cart.objects.create(user=self.user, budget=Decimal('100000.00'))
        CartItem.objects.create(cart=cart, product=l1, quantity=1)
        CartItem.objects.create(cart=cart, product=l2, quantity=1)

        rec = get_recommendations(cart)
        self.assertEqual(rec['status'], 'multiple_primaries')
        self.assertEqual(len(rec['recommendations']), 0)

        opt = preview_optimization(cart)
        self.assertEqual(opt['status'], 'multiple_primaries')

    def test_accept_proposal_rejects_live_compatibility_flip_and_bad_json(self):
        l1 = Product.objects.get(sku='L1')  # ₹50,000
        h1 = Product.objects.get(sku='H1')  # ₹1,500
        h2 = Product.objects.get(sku='H2')  # ₹5,500
        cart = Cart.objects.create(user=self.user, budget=Decimal('53000.00'))
        CartItem.objects.create(cart=cart, product=l1, quantity=1, locked=True)
        CartItem.objects.create(cart=cart, product=h2, quantity=1)  # total ₹55,500 > ₹53,000

        # Preview produces a swap from H2 -> H1
        prev_res = self.client.post(
            reverse('cart_optimize_preview'),
            data=json.dumps({'strategy': 'min_changes'}),
            content_type='application/json',
        )
        self.assertEqual(prev_res.status_code, 200)
        proposal = prev_res.json()
        self.assertTrue(proposal['feasible'])
        self.assertEqual(proposal['changes_count'], 1)

        # Flip compatibility rule to disallow H1 before acceptance
        Compatibility.objects.update_or_create(
            primary=l1, accessory=h1,
            defaults={'allowed': False, 'reason': 'Disabled before acceptance'},
        )
        acc_res = self.client.post(
            reverse('cart_optimize_accept'),
            data=json.dumps({'proposal_id': proposal['proposal_id']}),
            content_type='application/json',
        )
        self.assertEqual(acc_res.status_code, 409)

        # Direct call with duplicate target SKUs is also rejected
        bad_prop = dict(proposal)
        bad_prop['changes'] = proposal['changes'] + proposal['changes']
        ok, _, _ = accept_optimization_proposal(cart, bad_prop)
        self.assertFalse(ok)

        # Malformed JSON must return HTTP 400
        malformed = self.client.post(
            reverse('cart_optimize_preview'),
            data='{not valid json',
            content_type='application/json',
        )
        self.assertEqual(malformed.status_code, 400)

    # ── 5. Compatibility spec non-numeric defensive handling ────────────────
    def test_compatibility_handles_non_numeric_display_inch(self):
        l1 = Product.objects.get(sku='L1')
        b1 = Product.objects.get(sku='B1')
        l1.attributes = {**(l1.attributes or {}), 'display_inch': '15.6 inch'}
        l1.save()
        allowed, _reason, _source = check_compatibility(l1, b1)
        self.assertTrue(allowed)

    # ── 6. Checkout failure preserves session savings + user-scoped idempotency ─
    def test_failed_checkout_preserves_session_realized_savings(self):
        l1 = Product.objects.get(sku='L1')
        cart = Cart.objects.create(user=self.user, budget=Decimal('60000.00'))
        CartItem.objects.create(cart=cart, product=l1, quantity=1)

        res_get = self.client.get(reverse('checkout'))
        self.assertEqual(res_get.status_code, 200)
        token = res_get.context['idempotency_token']

        # Put realized savings in session as if accepted right before checkout
        session = self.client.session
        session['last_accepted_savings_paise'] = 120000  # ₹1,200
        session.save()

        # Simulate concurrent depletion right before POST confirm -> triggers rollback
        original_stock = l1.stock
        l1.stock = 0
        l1.save()

        fail_res = self.client.post(
            reverse('checkout_confirm'),
            {'idempotency_token': token, 'payment_method': Order.PAYMENT_COD},
        )
        self.assertEqual(fail_res.status_code, 302)
        self.assertEqual(Order.objects.filter(user=self.user).count(), 0)
        # Savings MUST still be present in session after rollback
        self.assertEqual(self.client.session.get('last_accepted_savings_paise'), 120000)

        # Restock and complete checkout -> savings realized must be persisted on Order
        l1.stock = original_stock
        l1.save()
        res_get_2 = self.client.get(reverse('checkout'))
        token_2 = res_get_2.context['idempotency_token']
        ok_res = self.client.post(
            reverse('checkout_confirm'),
            {'idempotency_token': token_2, 'payment_method': Order.PAYMENT_COD},
        )
        self.assertEqual(ok_res.status_code, 302)
        order = Order.objects.get(user=self.user)
        self.assertEqual(order.savings_realized_paise, 120000)
        self.assertIsNone(self.client.session.get('last_accepted_savings_paise'))

    def test_idempotency_key_user_scoped_and_csrf_enforced(self):
        l1 = Product.objects.get(sku='L1')
        m1 = Product.objects.get(sku='M1')
        shared_uuid = str(uuid.uuid4())

        Cart.objects.create(user=self.user, budget=Decimal('70000.00'))
        CartItem.objects.create(cart=self.user.cart, product=l1, quantity=1)
        s1 = self.client.session
        s1['checkout_token'] = shared_uuid
        s1.save()
        res1 = self.client.post(reverse('checkout_confirm'), {'idempotency_token': shared_uuid})
        self.assertEqual(res1.status_code, 302)

        client2 = Client()
        client2.login(username='recovery_bob', password='StrongPassword#123')
        Cart.objects.create(user=self.other_user, budget=Decimal('10000.00'))
        CartItem.objects.create(cart=self.other_user.cart, product=m1, quantity=1)
        s2 = client2.session
        s2['checkout_token'] = shared_uuid
        s2.save()
        res2 = client2.post(reverse('checkout_confirm'), {'idempotency_token': shared_uuid})
        self.assertEqual(res2.status_code, 302)

        self.assertEqual(Order.objects.filter(idempotency_key=shared_uuid).count(), 2)

        # Logout via GET must fail with 405; POST with CSRF succeeds
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)

        csrf_client = Client(enforce_csrf_checks=True)
        res_unauth = csrf_client.post(
            reverse('cart_add'),
            data=json.dumps({'product_id': m1.pk, 'quantity': 1}),
            content_type='application/json',
        )
        self.assertEqual(res_unauth.status_code, 403)

    # ── 7. Catalogue filtering & honest template copy ───────────────────────
    def test_catalogue_filter_links_and_honest_customer_copy(self):
        cat_res = self.client.get(reverse('product_list') + '?category=laptops&role=PRIMARY')
        self.assertEqual(cat_res.status_code, 200)
        self.assertEqual(cat_res.context['selected_category_slug'], 'laptops')
        html_cat = cat_res.content.decode('utf-8')
        self.assertNotIn('&role=&', html_cat)

        home_html = self.client.get(reverse('home')).content.decode('utf-8')
        self.assertNotIn('82 Automated Verifications', home_html)
        self.assertNotIn('100% Rule-Compliant', home_html)
        self.assertNotIn('MIL-STD', home_html)
        self.assertIn('method="post" action="/logout/"', home_html)

        analytics_html = self.client.get(reverse('analytics_dashboard')).content.decode('utf-8')
        self.assertNotIn('$S \\in [0, 100]$', analytics_html)

    # ── 8. Expanded seeded benchmark verification ───────────────────────────
    def test_expanded_benchmark_suite_zero_bt_vs_bf_mismatches(self):
        report = run_expanded_benchmark_suite(num_scenarios=20, seed_base=1000)
        self.assertEqual(report['scenario_count'], 20)
        self.assertEqual(report['optimality_verification']['mismatches'], 0)
        self.assertIn('strategy_metrics', report)
        for strat in ('balanced_value', 'max_savings', 'max_suitability'):
            self.assertIn(strat, report['strategy_metrics'])
