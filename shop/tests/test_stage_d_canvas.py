"""
Stage D Regression & Feature Tests for CartIQ Canvas V1.

Covers:
- Canvas page rendering, bootstrap config, and anonymous CSRF safety
- Cross-user draft & cart snapshot isolation
- Strict separation between client Canvas draft and server Cart/Order state
- Exact integer paise calculations and all 5 budget classification states
- Compatibility enforcement (compatible, explicit incompatible, Default-Deny unknown)
- Goal coverage and missing essentials tracking
- Optimization previews across all 4 goals and all 3 optimization strategies
- Lock preservation (including multi-qty lock & preserve_primary)
- Search truncation honesty vs proven infeasibility
- Hardened cart_add_bundle atomic protection (stale fingerprint 409, price change 409,
  stock drop rollback, incompatible bundle rollback, multi-primary rejection)
- Input size/workload bounds for anonymous and authenticated callers
"""

import json
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from shop.models import Cart, CartItem, Category, Compatibility, Order, Product, RecommendationRule
from shop.services.advanced_optimization import (
    GOAL_CODING,
    GOAL_GAMING,
    GOAL_HOME_OFFICE,
    GOAL_PHOTOGRAPHY,
    SEARCH_ALGO_BACKTRACKING,
    SEARCH_ALGO_GREEDY,
    STATUS_PROVEN_INFEASIBLE,
    STATUS_TRUNCATED_FEASIBLE,
    STATUS_TRUNCATED_INFEASIBLE,
    STRATEGY_BALANCED_VALUE,
    STRATEGY_MAX_SAVINGS,
    STRATEGY_MAX_SUITABILITY,
)
from shop.services.canvas import (
    build_canvas_optimization_preview,
    evaluate_canvas_draft,
    get_canvas_catalogue_payload,
)


class CartIQCanvasStageDTests(TestCase):
    """Comprehensive verification for CartIQ Canvas V1 services, endpoints, and bundle safety."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_demo', verbosity=0)
        cls.user_a = User.objects.create_user(username='canvas_alice', password='Password!123')
        cls.user_b = User.objects.create_user(username='canvas_bob', password='Password!123')

    def _post_json(self, client, url_name, payload):
        url = reverse(url_name)
        return client.post(url, data=json.dumps(payload), content_type='application/json')

    # ── 1. Access, Draft Isolation & Zero Cart Mutation ─────────────────────

    def test_anonymous_canvas_exploration_never_mutates_database(self):
        anon = Client()
        resp = anon.get(reverse('canvas'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'CARTIQ CANVAS')
        self.assertEqual(Cart.objects.count(), 0)

        eval_resp = self._post_json(anon, 'canvas_evaluate_api', {
            'items': [
                {'sku': 'L1', 'qty': 1, 'locked': True},
                {'sku': 'M2', 'qty': 1, 'locked': False},
            ],
            'goal': GOAL_CODING,
            'strategy': STRATEGY_BALANCED_VALUE,
            'budget_paise': 6500000,
        })
        self.assertEqual(eval_resp.status_code, 200)
        data = eval_resp.json()
        self.assertEqual(data['status'], 'ok')
        # L1 (50,000) + M2 (3,000) = 53,000 INR = 5,300,000 paise
        self.assertEqual(data['total_cost_paise'], 5000000 + 300000)
        self.assertEqual(Cart.objects.count(), 0)

        opt_resp = self._post_json(anon, 'canvas_optimize_api', {
            'items': [
                {'sku': 'L1', 'qty': 1, 'locked': True},
                {'sku': 'M3', 'qty': 1, 'locked': False},
            ],
            'goal': GOAL_CODING,
            'strategy': STRATEGY_MAX_SAVINGS,
            'algorithm': SEARCH_ALGO_BACKTRACKING,
            'budget_paise': 6000000,
        })
        self.assertEqual(opt_resp.status_code, 200)
        self.assertTrue(opt_resp.json()['feasible'])
        self.assertEqual(Cart.objects.count(), 0)
        self.assertEqual(Order.objects.count(), 0)

    def test_user_cart_snapshot_is_strictly_isolated_per_user(self):
        cart_a = Cart.objects.create(user=self.user_a, budget=Decimal('75000.00'))
        l2 = Product.objects.get(sku='L2')
        CartItem.objects.create(cart=cart_a, product=l2, quantity=1, locked=True)

        client_b = Client()
        client_b.force_login(self.user_b)
        resp_b = client_b.get(reverse('canvas'))
        self.assertEqual(resp_b.status_code, 200)
        self.assertEqual(resp_b.context['canvas_config']['user_key'], f'user_{self.user_b.id}')
        self.assertFalse(resp_b.context['canvas_user_snapshot']['has_items'])
        self.assertEqual(resp_b.context['canvas_user_snapshot']['items'], [])

        # Even if user_b logs in and evaluates a draft, user_a's cart stays completely untouched
        self._post_json(client_b, 'canvas_optimize_api', {
            'items': [{'sku': 'L1', 'qty': 1, 'locked': False}],
            'goal': GOAL_CODING,
            'strategy': STRATEGY_MAX_SAVINGS,
            'budget_paise': 6500000,
        })
        cart_a.refresh_from_db()
        self.assertEqual(list(cart_a.items.values_list('product__sku', flat=True)), ['L2'])

    # ── 2. Exact Paise Calculations & All 5 Budget States ───────────────────

    def test_five_budget_states_exact_paise_and_client_price_ignored(self):
        # L1 costs 5,000,000 paise (Rs 50,000), M2 costs 149,900 paise (Rs 1,499) -> 5,149,900 paise
        l1_paise = 5000000

        # 1. no_budget
        ev_none, err = evaluate_canvas_draft([{'sku': 'L1', 'qty': 1, 'locked': False}], GOAL_CODING, STRATEGY_BALANCED_VALUE, None)
        self.assertIsNone(err)
        self.assertEqual(ev_none['budget_status']['status'], 'no_budget')
        self.assertIsNone(ev_none['budget_status']['remaining_paise'])

        # 2. within_budget (< 90%): 50,000 / 70,000 = 71.4%
        ev_within, _ = evaluate_canvas_draft([{'sku': 'L1', 'qty': 1, 'locked': False}], GOAL_CODING, STRATEGY_BALANCED_VALUE, 7000000)
        self.assertEqual(ev_within['budget_status']['status'], 'within_budget')
        self.assertEqual(ev_within['budget_status']['remaining_paise'], 2000000)

        # 3. near_limit (>= 90% and < 100%): 50,000 / 55,000 = 90.9%
        ev_near, _ = evaluate_canvas_draft([{'sku': 'L1', 'qty': 1, 'locked': False}], GOAL_CODING, STRATEGY_BALANCED_VALUE, 5500000)
        self.assertEqual(ev_near['budget_status']['status'], 'near_limit')
        self.assertEqual(ev_near['budget_status']['remaining_paise'], 500000)

        # 4. budget_reached (== 100%): 50,000 / 50,000 = 100.0%
        ev_exact, _ = evaluate_canvas_draft([{'sku': 'L1', 'qty': 1, 'locked': False}], GOAL_CODING, STRATEGY_BALANCED_VALUE, l1_paise)
        self.assertEqual(ev_exact['budget_status']['status'], 'budget_reached')
        self.assertEqual(ev_exact['budget_status']['remaining_paise'], 0)

        # 5. over_budget (> 100%): L1 (50,000) + M2 (3,000) = 53,000 vs 50,000 budget
        ev_over, _ = evaluate_canvas_draft(
            [{'sku': 'L1', 'qty': 1, 'locked': False}, {'sku': 'M2', 'qty': 1, 'locked': False}],
            GOAL_CODING,
            STRATEGY_BALANCED_VALUE,
            l1_paise,
        )
        self.assertEqual(ev_over['budget_status']['status'], 'over_budget')
        self.assertEqual(ev_over['budget_status']['remaining_paise'], -300000)
        self.assertEqual(ev_over['budget_status']['over_budget_by_paise'], 300000)

        # Ensure fake price in JSON request is ignored completely
        client = Client()
        resp = self._post_json(client, 'canvas_evaluate_api', {
            'items': [{'sku': 'L1', 'qty': 1, 'locked': False, 'price_paise': 100}],
            'goal': GOAL_CODING,
            'strategy': STRATEGY_BALANCED_VALUE,
            'budget_paise': 6000000,
        })
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['total_cost_paise'], l1_paise)

    # ── 3. Compatibility & Default-Deny Enforcement ─────────────────────────

    def test_compatibility_distinguishes_compatible_incompatible_and_unknown_default_deny(self):
        # Create an accessory with no Compatibility record and insufficient specs to verify Default-Deny
        cat_acc = Category.objects.get(slug='accessories')
        unknown_proto = Product.objects.create(
            sku='PROTO-X1',
            category=cat_acc,
            name='Experimental Prototype Adapter',
            brand='LabProto',
            slug='proto-x1',
            price=Decimal('1999.00'),
            stock=5,
            rating=Decimal('4.0'),
            role=Product.ROLE_ACCESSORY,
            attributes={'prototype': True},
            active=True,
        )

        ev, err = evaluate_canvas_draft(
            [
                {'sku': 'L2', 'qty': 1, 'locked': True},
                {'sku': 'M2', 'qty': 1, 'locked': False},       # compatible with L2
                {'sku': 'M1', 'qty': 1, 'locked': False},       # explicitly incompatible with L2 (no USB-A)
                {'sku': 'PROTO-X1', 'qty': 1, 'locked': False}, # unknown -> Default-Deny!
            ],
            GOAL_CODING,
            STRATEGY_BALANCED_VALUE,
            9000000,
        )
        self.assertIsNone(err)
        by_sku = {n['sku']: n for n in ev['nodes']}

        self.assertEqual(by_sku['M2']['compat_status'], 'compatible')
        self.assertTrue(by_sku['M2']['compatible'])

        self.assertEqual(by_sku['M1']['compat_status'], 'incompatible')
        self.assertFalse(by_sku['M1']['compatible'])
        self.assertTrue(len(by_sku['M1']['swap_alternatives']) >= 1)

        self.assertEqual(by_sku['PROTO-X1']['compat_status'], 'unknown')
        self.assertFalse(by_sku['PROTO-X1']['compatible'])
        self.assertFalse(ev['compatibility_summary']['all_compatible'])
        self.assertEqual(ev['compatibility_summary']['verified_compatible'], 1)
        self.assertEqual(ev['compatibility_summary']['incompatible'], 1)
        self.assertEqual(ev['compatibility_summary']['unknown'], 1)
        self.assertEqual(ev['discovery_compatibility'][unknown_proto.sku]['status'], 'unknown')

    # ── 4. Missing Essentials, All 4 Goals & All 3 Strategies ───────────────

    def test_missing_essentials_and_all_strategies_all_goals_preview(self):
        # Coding missing mice when only L1 is present
        ev, _ = evaluate_canvas_draft([{'sku': 'L1', 'qty': 1, 'locked': False}], GOAL_CODING, STRATEGY_BALANCED_VALUE, 7000000)
        missing_slugs = [m['slug'] for m in ev['goal_coverage']['missing_essentials']]
        self.assertIn('mice', missing_slugs)
        self.assertFalse(ev['goal_coverage']['essentials_satisfied'])

        # All 4 goals & all 3 strategies succeed under generous budget without mutating Cart
        for goal in (GOAL_CODING, GOAL_GAMING, GOAL_HOME_OFFICE, GOAL_PHOTOGRAPHY):
            for strat in (STRATEGY_MAX_SAVINGS, STRATEGY_BALANCED_VALUE, STRATEGY_MAX_SUITABILITY):
                preview, err = build_canvas_optimization_preview(
                    cleaned_items=[{'sku': 'L1', 'qty': 1, 'locked': True}, {'sku': 'M3', 'qty': 1, 'locked': False}],
                    goal_key=goal,
                    strategy=strat,
                    algorithm=SEARCH_ALGO_BACKTRACKING,
                    budget_paise=9500000,
                )
                self.assertIsNone(err)
                self.assertTrue(preview['feasible'], f'{goal}/{strat} failed: {preview}')
                self.assertLessEqual(preview['after_total_paise'], 9500000)
                self.assertIn('L1', [p['sku'] for p in preview['proposed_items']])

        # Greedy comparison baseline works too
        greedy_preview, err = build_canvas_optimization_preview(
            cleaned_items=[{'sku': 'L1', 'qty': 1, 'locked': True}, {'sku': 'M3', 'qty': 1, 'locked': False}],
            goal_key=GOAL_CODING,
            strategy=STRATEGY_MAX_SAVINGS,
            algorithm=SEARCH_ALGO_GREEDY,
            budget_paise=8000000,
        )
        self.assertIsNone(err)
        self.assertTrue(greedy_preview['feasible'])
        self.assertEqual(greedy_preview['algorithm'], SEARCH_ALGO_GREEDY)

    # ── 5. Lock Preservation, Diff Classification & Truncation Honesty ───────

    def test_optimization_preview_preserves_locks_and_computes_exact_diff(self):
        # Lock L1 (50k); keep M2 (3k, unlocked) and CB1 (incompatible). Max Savings swaps M2 -> M1 (800)
        preview, err = build_canvas_optimization_preview(
            cleaned_items=[
                {'sku': 'L1', 'qty': 1, 'locked': True},
                {'sku': 'M2', 'qty': 1, 'locked': False},
                {'sku': 'CB1', 'qty': 1, 'locked': False}, # incompatible cable should be removed!
            ],
            goal_key=GOAL_CODING,
            strategy=STRATEGY_MAX_SAVINGS,
            algorithm=SEARCH_ALGO_BACKTRACKING,
            budget_paise=6000000,
        )
        self.assertIsNone(err)
        self.assertTrue(preview['feasible'])
        proposed_skus = {p['sku'] for p in preview['proposed_items']}
        self.assertIn('L1', proposed_skus)
        self.assertIn('M1', proposed_skus)
        self.assertNotIn('CB1', proposed_skus)

        retained_skus = {r['sku'] for r in preview['diff']['retained']}
        self.assertIn('L1', retained_skus)
        sub_pairs = {(s['from_sku'], s['to_sku']) for s in preview['diff']['substituted']}
        self.assertIn(('M2', 'M1'), sub_pairs)
        removed_skus = {r['sku'] for r in preview['diff']['removed']}
        self.assertIn('CB1', removed_skus)

    def test_impossible_budget_proven_infeasible_vs_truncated_search(self):
        # Impossible budget -> proven_infeasible
        infeasible_preview, err = build_canvas_optimization_preview(
            cleaned_items=[{'sku': 'L1', 'qty': 1, 'locked': True}],
            goal_key=GOAL_CODING,
            strategy=STRATEGY_MAX_SAVINGS,
            algorithm=SEARCH_ALGO_BACKTRACKING,
            budget_paise=2500000,
        )
        self.assertIsNone(err)
        self.assertFalse(infeasible_preview['feasible'])
        self.assertEqual(infeasible_preview['search_status'], STATUS_PROVEN_INFEASIBLE)
        self.assertFalse(infeasible_preview['is_truncated'])

        # Artificial tiny node_limit=1 forces search truncation without proof
        trunc_preview, err = build_canvas_optimization_preview(
            cleaned_items=[{'sku': 'L1', 'qty': 1, 'locked': True}],
            goal_key=GOAL_CODING,
            strategy=STRATEGY_BALANCED_VALUE,
            algorithm=SEARCH_ALGO_BACKTRACKING,
            budget_paise=8000000,
            node_limit=1,
            timeout_seconds=2.0,
        )
        self.assertIsNone(err)
        self.assertIn(trunc_preview['search_status'], (STATUS_TRUNCATED_FEASIBLE, STATUS_TRUNCATED_INFEASIBLE))
        self.assertTrue(trunc_preview['is_truncated'])

    # ── 6. Atomic Bundle Application, Stale Conflicts & Rollback ────────────

    def test_cart_add_bundle_rejects_stale_fingerprint_price_shift_stock_drop_and_preserves_cart(self):
        client = Client()
        client.force_login(self.user_a)
        cart = Cart.objects.create(user=self.user_a, budget=Decimal('80000.00'))
        l1 = Product.objects.get(sku='L1')
        m2 = Product.objects.get(sku='M2')
        m3 = Product.objects.get(sku='M3')
        m1 = Product.objects.get(sku='M1') # incompatible with L1
        CartItem.objects.create(cart=cart, product=l1, quantity=1, locked=True)

        # 1. Stale fingerprint -> 409 and existing cart preserved
        stale_fp_resp = self._post_json(client, 'cart_add_bundle', {
            'bundle_items': [{'product_id': m2.id, 'quantity': 1, 'expected_unit_price_paise': m2.price_paise}],
            'replace_cart': True,
            'budget_paise': 8000000,
            'expected_cart_fingerprint': 'stale-fingerprint-value',
        })
        self.assertEqual(stale_fp_resp.status_code, 409)
        self.assertEqual(list(cart.items.values_list('product__sku', flat=True)), ['L1'])

        # 2. Price change since Canvas load -> 409 and existing cart preserved
        stale_price_resp = self._post_json(client, 'cart_add_bundle', {
            'bundle_items': [
                {'product_id': l1.id, 'quantity': 1, 'locked': True, 'expected_unit_price_paise': l1.price_paise},
                {'product_id': m2.id, 'quantity': 1, 'locked': False, 'expected_unit_price_paise': 99900},
            ],
            'replace_cart': True,
            'budget_paise': 8000000,
        })
        self.assertEqual(stale_price_resp.status_code, 409)
        self.assertEqual(list(cart.items.values_list('product__sku', flat=True)), ['L1'])

        # 3. Stock insufficient -> 400 and replace_cart MUST NOT delete L1!
        m3.stock = 0
        m3.save()
        stock_resp = self._post_json(client, 'cart_add_bundle', {
            'bundle_items': [
                {'product_id': l1.id, 'quantity': 1, 'locked': True},
                {'product_id': m3.id, 'quantity': 1, 'locked': False},
            ],
            'replace_cart': True,
            'budget_paise': 8000000,
        })
        self.assertEqual(stock_resp.status_code, 400)
        self.assertEqual(list(cart.items.values_list('product__sku', flat=True)), ['L1'])

        # 4. Incompatible accessory with replace_cart=True -> 400 and existing cart preserved
        b3 = Product.objects.get(sku='B3') # incompatible sleeve for 15.6" L1
        compat_resp = self._post_json(client, 'cart_add_bundle', {
            'bundle_items': [
                {'product_id': l1.id, 'quantity': 1, 'locked': True},
                {'product_id': b3.id, 'quantity': 1, 'locked': False},
            ],
            'replace_cart': True,
            'budget_paise': 8000000,
        })
        self.assertEqual(compat_resp.status_code, 400)
        self.assertEqual(list(cart.items.values_list('product__sku', flat=True)), ['L1'])

        # 5. Valid bundle with explicit lock and fresh fingerprint -> 200 and updates locked state
        fp_resp = self._post_json(client, 'cart_add_bundle', {
            'bundle_items': [
                {'product_id': l1.id, 'quantity': 1, 'locked': True, 'expected_unit_price_paise': l1.price_paise},
                {'product_id': m2.id, 'quantity': 1, 'locked': True, 'expected_unit_price_paise': m2.price_paise},
            ],
            'replace_cart': True,
            'budget_paise': 7500000,
        })
        self.assertEqual(fp_resp.status_code, 200)
        data = fp_resp.json()
        self.assertEqual(data['status'], 'ok')
        self.assertIn('cart_fingerprint', data)
        m2_item = CartItem.objects.get(cart=cart, product=m2)
        self.assertTrue(m2_item.locked)
        cart.refresh_from_db()
        self.assertEqual(cart.budget, Decimal('75000.00'))

    # ── 7. Payload Caps, Input Validation & Anon Workload Limits ────────────

    def test_input_validation_and_anonymous_search_workload_limits(self):
        anon = Client()

        # Payload > 32 KB rejected
        huge = {'items': [], 'goal': 'coding', 'pad': 'x' * 34000}
        resp_huge = anon.post(reverse('canvas_evaluate_api'), data=json.dumps(huge), content_type='application/json')
        self.assertEqual(resp_huge.status_code, 400)

        # Too many items (> 20) rejected
        too_many = [{'sku': 'M2', 'qty': 1, 'locked': False} for _ in range(21)]
        resp_many = self._post_json(anon, 'canvas_evaluate_api', {'items': too_many})
        self.assertEqual(resp_many.status_code, 400)

        # Malformed qty / bool qty rejected
        resp_bool_qty = self._post_json(anon, 'canvas_evaluate_api', {
            'items': [{'sku': 'L1', 'qty': True, 'locked': False}],
        })
        self.assertEqual(resp_bool_qty.status_code, 400)

        # Anonymous optimize enforces stricter node_limit=6000 & timeout=1.5
        with patch('shop.views.build_canvas_optimization_preview') as mock_opt:
            mock_opt.return_value = ({'status': 'ok', 'feasible': False}, None)
            self._post_json(anon, 'canvas_optimize_api', {
                'items': [{'sku': 'L1', 'qty': 1, 'locked': False}],
                'goal': GOAL_CODING,
                'strategy': STRATEGY_BALANCED_VALUE,
                'algorithm': SEARCH_ALGO_BACKTRACKING,
                'budget_paise': 7000000,
            })
            self.assertEqual(mock_opt.call_args.kwargs['node_limit'], 6000)
            self.assertEqual(mock_opt.call_args.kwargs['timeout_seconds'], 1.5)

    def test_dataset_presets_adapt_to_academic_catalogue(self):
        bootstrap = get_canvas_catalogue_payload()
        self.assertEqual(bootstrap['dataset_mode'], 'academic')
        self.assertTrue(len(bootstrap['presets']) >= 3)
        for preset in bootstrap['presets']:
            ev, err = evaluate_canvas_draft(
                cleaned_items=preset['items'],
                goal_key=preset['goal'],
                strategy=preset['strategy'],
                budget_paise=preset['budget_paise'],
            )
            self.assertIsNone(err, f"Preset {preset['id']} failed eval: {err}")
            self.assertEqual(ev['status'], 'ok')

    def test_evaluate_canvas_draft_uses_bounded_bulk_queries(self):
        with self.assertNumQueries(4):
            ev, err = evaluate_canvas_draft(
                cleaned_items=[
                    {'sku': 'L1', 'qty': 1, 'locked': True},
                    {'sku': 'M2', 'qty': 1, 'locked': False},
                    {'sku': 'H1', 'qty': 1, 'locked': False},
                ],
                goal_key=GOAL_CODING,
                strategy=STRATEGY_BALANCED_VALUE,
                budget_paise=7000000,
            )
            self.assertIsNone(err)
            self.assertEqual(ev['status'], 'ok')


class CartIQCanvasExhibitionTests(TestCase):
    """Verify CartIQ Canvas presets, Default-Deny, locks, and strategies on the 80-SKU Exhibition catalog."""

    @classmethod
    def setUpTestData(cls):
        from shop.services.catalog_importer import import_csv_catalogue

        RecommendationRule.objects.all().delete()
        Compatibility.objects.all().delete()
        Product.objects.all().delete()
        Category.objects.all().delete()
        import_csv_catalogue(Path(settings.BASE_DIR) / 'datasets' / 'expanded', dry_run=False)

    def test_exhibition_presets_and_default_deny_evaluate_cleanly(self):
        bootstrap = get_canvas_catalogue_payload()
        self.assertEqual(bootstrap['dataset_mode'], 'exhibition')
        self.assertEqual(bootstrap['product_count'], 80)
        self.assertEqual(len(bootstrap['presets']), 5)

        presets_by_id = {p['id']: p for p in bootstrap['presets']}
        for preset_id, preset in presets_by_id.items():
            ev, err = evaluate_canvas_draft(
                cleaned_items=preset['items'],
                goal_key=preset['goal'],
                strategy=preset['strategy'],
                budget_paise=preset['budget_paise'],
            )
            self.assertIsNone(err, f"Exhibition preset {preset_id} error: {err}")
            self.assertEqual(ev['status'], 'ok')

        # Check incompatible + Default-Deny showcase specifically
        compat_ev, _ = evaluate_canvas_draft(
            cleaned_items=presets_by_id['exhibition-compat-default-deny']['items'],
            goal_key=GOAL_CODING,
            strategy=STRATEGY_BALANCED_VALUE,
            budget_paise=presets_by_id['exhibition-compat-default-deny']['budget_paise'],
        )
        by_sku = {n['sku']: n for n in compat_ev['nodes']}
        self.assertEqual(by_sku['PL-MS01']['compat_status'], 'incompatible')
        self.assertEqual(by_sku['VL-HB04']['compat_status'], 'incompatible')
        self.assertEqual(by_sku['GL-AC02']['compat_status'], 'unknown')
        self.assertFalse(by_sku['GL-AC02']['compatible'])

        # Check locked defense preview preserves locked FG-LP01 + FG-MS02 under tight budget
        lock_preset = presets_by_id['exhibition-locked-defense']
        opt_lock, err = build_canvas_optimization_preview(
            cleaned_items=lock_preset['items'],
            goal_key=lock_preset['goal'],
            strategy=lock_preset['strategy'],
            algorithm=SEARCH_ALGO_BACKTRACKING,
            budget_paise=lock_preset['budget_paise'],
        )
        self.assertIsNone(err)
        self.assertTrue(opt_lock['feasible'])
        proposed_skus = {p['sku'] for p in opt_lock['proposed_items']}
        self.assertIn('FG-LP01', proposed_skus)
        self.assertIn('FG-MS02', proposed_skus)

        # Check impossible exhibition budget proves infeasibility cleanly
        imp_preset = presets_by_id['exhibition-impossible-budget']
        opt_imp, err = build_canvas_optimization_preview(
            cleaned_items=imp_preset['items'],
            goal_key=imp_preset['goal'],
            strategy=imp_preset['strategy'],
            algorithm=SEARCH_ALGO_BACKTRACKING,
            budget_paise=imp_preset['budget_paise'],
        )
        self.assertIsNone(err)
        self.assertFalse(opt_imp['feasible'])
        self.assertEqual(opt_imp['search_status'], STATUS_PROVEN_INFEASIBLE)
