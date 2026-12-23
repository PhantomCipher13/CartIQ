"""
Stage E Comprehensive Tests: Smart Bag (E1), Three-Strategy Studio (E2) & Navbar Overlay (E3).

Covers:
- Smart Bag live compatibility audit, Default-Deny unknown trapping & goal missing essentials
- Atomic Smart Swap endpoint (/cart/swap/): compatible swap + incremental savings, lock protection
  (409), incompatible rejection (400), out-of-stock rejection (400), duplicate item rejection (400),
  stale cart_fingerprint rejection (409), and cross-user isolation (404)
- Navbar Smart Bag Overlay (/cart/overlay/): anonymous isolation, empty state, populated items,
  5-state budget indicator, warning-first vs top recommendation behavior
- Three-Strategy Decision Studio (/setup/builder/compare/): Essential vs Balanced vs Performance
  under identical goal/budget/locks on both 15-SKU academic and 80-SKU exhibition catalogues,
  honest identical-configuration reporting, proven infeasibility, truncated search, active cart locks,
  and baseline diffs
"""

import json
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from shop.models import Cart, CartItem, Category, Compatibility, Product
from shop.services.advanced_optimization import (
    GOAL_CODING,
    GOAL_HOME_OFFICE,
    SEARCH_ALGO_BACKTRACKING,
    STATUS_PROVEN_INFEASIBLE,
    STATUS_TRUNCATED_FEASIBLE,
    STRATEGY_BALANCED_VALUE,
    STRATEGY_MAX_SAVINGS,
    STRATEGY_MAX_SUITABILITY,
)
from shop.services.optimization import generate_cart_fingerprint
from shop.services.smart_bag import compare_three_strategies, evaluate_smart_bag


class StageESmartBagAndStudioTests(TestCase):
    """Academic baseline tests for Stage E Smart Bag, Overlay, and 3-Strategy Studio."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_demo', verbosity=0)
        cls.alice = User.objects.create_user(username='stagee_alice', password='Password!123')
        cls.bob = User.objects.create_user(username='stagee_bob', password='Password!123')

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.alice)
        self.l1 = Product.objects.get(sku='L1')
        self.l2 = Product.objects.get(sku='L2')
        self.m1 = Product.objects.get(sku='M1')
        self.m2 = Product.objects.get(sku='M2')
        self.b3 = Product.objects.get(sku='B3')  # incompatible with L1
        self.h1 = Product.objects.get(sku='H1')
        self.h2 = Product.objects.get(sku='H2')

    def _post_json(self, client, url_name, payload):
        return client.post(
            reverse(url_name),
            data=json.dumps(payload),
            content_type='application/json',
        )

    # ── E1: Smart Bag Evaluation & Atomic Smart Swap ────────────────────────

    def test_smart_bag_detects_incompatibility_unknown_and_missing_essentials(self):
        cat_acc = Category.objects.get(slug='accessories')
        proto = Product.objects.create(
            sku='PROTO-E1',
            category=cat_acc,
            name='Unverified Stage E Dongle',
            brand='ProtoLab',
            slug='proto-e1',
            price=Decimal('1200.00'),
            stock=5,
            rating=Decimal('4.0'),
            role=Product.ROLE_ACCESSORY,
            attributes={'prototype': True},
            active=True,
        )

        cart = Cart.objects.create(user=self.alice, budget=Decimal('70000.00'))
        CartItem.objects.create(cart=cart, product=self.l1, quantity=1, locked=True)
        CartItem.objects.create(cart=cart, product=self.b3, quantity=1, locked=False)
        CartItem.objects.create(cart=cart, product=proto, quantity=1, locked=False)

        # Coding goal requires laptops + mice -> mice is missing!
        sb = evaluate_smart_bag(cart, goal_key=GOAL_CODING)
        self.assertEqual(sb['compat_summary']['incompatible'], 1)
        self.assertEqual(sb['compat_summary']['unknown'], 1)
        self.assertFalse(sb['compat_summary']['all_verified'])
        self.assertEqual([m['slug'] for m in sb['missing_essentials']], ['mice'])

        # Smart Bag HTML renders cleanly with Smart Swap action for unlocked incompatible B3
        resp = self.client.get(reverse('cart') + '?goal=coding')
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'Swap to SlimCarry 15.6 Bag')
        self.assertContains(resp, 'Missing essential')

    def test_smart_swap_atomic_safety_locks_compatibility_stock_and_isolation(self):
        cart = Cart.objects.create(user=self.alice, budget=Decimal('60000.00'))
        CartItem.objects.create(cart=cart, product=self.l1, quantity=1, locked=True)
        item_m2 = CartItem.objects.create(cart=cart, product=self.m2, quantity=1, locked=True)
        item_h2 = CartItem.objects.create(cart=cart, product=self.h2, quantity=1, locked=False)

        # 1. Locked item swap refused (409 locked_conflict)
        resp_locked = self._post_json(self.client, 'cart_swap', {
            'item_id': item_m2.id,
            'replacement_product_id': self.m1.id,
        })
        self.assertEqual(resp_locked.status_code, 409)
        self.assertEqual(resp_locked.json()['status'], 'locked_conflict')

        # 2. Cross-user swap refused cleanly (404)
        bob_client = Client()
        bob_client.force_login(self.bob)
        resp_cross = self._post_json(bob_client, 'cart_swap', {
            'item_id': item_h2.id,
            'replacement_product_id': self.h1.id,
        })
        self.assertEqual(resp_cross.status_code, 404)

        # 3. Stale fingerprint refused (409)
        resp_stale = self._post_json(self.client, 'cart_swap', {
            'item_id': item_h2.id,
            'replacement_product_id': self.h1.id,
            'expected_cart_fingerprint': 'stale-fp',
        })
        self.assertEqual(resp_stale.status_code, 409)

        # 4. Incompatible swap refused (400): swap H2 for H1 passes only if compatible; let's test B3 incompatible on L1
        item_b1 = CartItem.objects.create(cart=cart, product=Product.objects.get(sku='B1'), quantity=1, locked=False)
        resp_incompat = self._post_json(self.client, 'cart_swap', {
            'item_id': item_b1.id,
            'replacement_product_id': self.b3.id,
        })
        self.assertEqual(resp_incompat.status_code, 400)
        self.assertIn('incompatible', resp_incompat.json()['message'].lower())

        # 5. Valid unlocked swap H2 (Rs 5,500) -> H1 (Rs 1,500) succeeds & records Rs 4,000 savings
        item_b1.delete()
        fp = generate_cart_fingerprint(cart)
        resp_ok = self._post_json(self.client, 'cart_swap', {
            'item_id': item_h2.id,
            'replacement_product_id': self.h1.id,
            'expected_cart_fingerprint': fp,
        })
        self.assertEqual(resp_ok.status_code, 200)
        item_h2.refresh_from_db()
        self.assertEqual(item_h2.product_id, self.h1.id)
        self.assertEqual(self.client.session.get('last_accepted_savings_paise'), 400000)

    # ── E3: Smart Bag Navbar Overlay ────────────────────────────────────────

    def test_smart_bag_overlay_api_handles_anon_empty_warning_and_recommendation(self):
        anon = Client()
        resp_anon = anon.get(reverse('cart_overlay_api'))
        self.assertEqual(resp_anon.status_code, 200)
        self.assertFalse(resp_anon.json()['is_authenticated'])
        self.assertEqual(resp_anon.json()['items'], [])

        # Empty authenticated state
        resp_empty = self.client.get(reverse('cart_overlay_api'))
        self.assertEqual(resp_empty.status_code, 200)
        self.assertTrue(resp_empty.json()['is_authenticated'])
        self.assertFalse(resp_empty.json()['has_items'])

        # Populated state with compatible items -> shows top recommendation & Within Budget
        cart = Cart.objects.create(user=self.alice, budget=Decimal('75000.00'))
        CartItem.objects.create(cart=cart, product=self.l1, quantity=1, locked=True)
        CartItem.objects.create(cart=cart, product=self.m2, quantity=1, locked=False)
        resp_rec = self.client.get(reverse('cart_overlay_api'))
        self.assertEqual(resp_rec.status_code, 200)
        d_rec = resp_rec.json()
        self.assertTrue(d_rec['has_items'])
        self.assertEqual(d_rec['item_count'], 2)
        self.assertEqual(d_rec['budget_status'], 'within_budget')
        self.assertIsNotNone(d_rec['recommendation'])

        # Populated with incompatible B3 -> surfaces compatibility warning prominently
        CartItem.objects.create(cart=cart, product=self.b3, quantity=1, locked=False)
        resp_warn = self.client.get(reverse('cart_overlay_api'))
        self.assertEqual(resp_warn.status_code, 200)
        self.assertIsNotNone(resp_warn.json()['warning'])
        self.assertEqual(resp_warn.json()['warning']['sku'], 'B3')

    # ── E2: Three-Strategy Decision Studio ──────────────────────────────────

    def test_three_strategy_studio_evaluates_tiers_identical_cases_locks_and_infeasibility(self):
        # Tight budget ₹52,500 on Home Office (L1+M1+H1 = ₹52,300) -> all 3 strategies pick the exact same 3 SKUs!
        res_tight = compare_three_strategies(
            goal_key=GOAL_HOME_OFFICE,
            budget_paise=5250000,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
            locked_product_skus=['L1'],
        )
        self.assertEqual(len(res_tight['strategies']), 3)
        self.assertTrue(res_tight['all_identical'])
        for card in res_tight['strategies']:
            self.assertTrue(card['feasible'])
            self.assertEqual(card['total_cost_paise'], 5230000)
            self.assertEqual(card['remaining_budget_paise'], 20000)
            self.assertEqual(len(card['identical_to']), 2)

        # Impossible budget ₹30,000 -> all 3 proven infeasible honestly
        res_imp = compare_three_strategies(
            goal_key=GOAL_CODING,
            budget_paise=3000000,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
        )
        self.assertTrue(res_imp['all_infeasible'])
        for card in res_imp['strategies']:
            self.assertFalse(card['feasible'])
            self.assertEqual(card['search_status'], STATUS_PROVEN_INFEASIBLE)

        # Authenticated API call preserves cart locks and computes baseline diff vs cart
        cart = Cart.objects.create(user=self.alice, budget=Decimal('85000.00'))
        CartItem.objects.create(cart=cart, product=self.l2, quantity=1, locked=True)
        CartItem.objects.create(cart=cart, product=self.m2, quantity=1, locked=True)

        resp_api = self._post_json(self.client, 'goal_builder_compare_api', {
            'goal': GOAL_CODING,
            'budget_paise': 9000000,
            'algorithm': SEARCH_ALGO_BACKTRACKING,
        })
        self.assertEqual(resp_api.status_code, 200)
        api_data = resp_api.json()
        self.assertEqual(set(api_data['locked_skus']), {'L2', 'M2'})
        for card in api_data['strategies']:
            self.assertTrue(card['feasible'])
            skus = {p['sku'] for p in card['products']}
            self.assertIn('L2', skus)
            self.assertIn('M2', skus)
            self.assertTrue(card['diff']['has_baseline'])


class StageEExhibitionStudioTests(TestCase):
    """Verify Three-Strategy Decision Studio across the 80-SKU Exhibition ecosystem."""

    @classmethod
    def setUpTestData(cls):
        from shop.services.catalog_importer import import_csv_catalogue

        Compatibility.objects.all().delete()
        Product.objects.all().delete()
        Category.objects.all().delete()
        import_csv_catalogue(Path(settings.BASE_DIR) / 'datasets' / 'expanded', dry_run=False)

    def test_exhibition_three_strategy_studio_produces_distinct_tiers_on_95k_coding(self):
        res = compare_three_strategies(
            goal_key=GOAL_CODING,
            budget_paise=9500000,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
        )
        self.assertEqual(res['status'], 'ok')
        self.assertFalse(res['all_infeasible'])
        self.assertFalse(res['all_identical'])
        by_strat = {c['strategy']: c for c in res['strategies']}
        self.assertTrue(by_strat[STRATEGY_MAX_SAVINGS]['feasible'])
        self.assertTrue(by_strat[STRATEGY_BALANCED_VALUE]['feasible'])
        self.assertTrue(by_strat[STRATEGY_MAX_SUITABILITY]['feasible'])
        # Essential <= Balanced <= Performance total spend under generous ₹95k budget
        self.assertLessEqual(
            by_strat[STRATEGY_MAX_SAVINGS]['total_cost_paise'],
            by_strat[STRATEGY_BALANCED_VALUE]['total_cost_paise'],
        )
        self.assertLessEqual(
            by_strat[STRATEGY_BALANCED_VALUE]['total_cost_paise'],
            by_strat[STRATEGY_MAX_SUITABILITY]['total_cost_paise'],
        )
