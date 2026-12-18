"""
Stage C Regression Suite:
- Request-scoped compatibility caching & original check_compatibility() parity
- No stale global cache across live Compatibility/Product DB mutations
- Stale compatibility/stock rejection in accept_optimization_proposal()
- SQL query-count regression across all 4 goals x 3 strategies on 80 products
- Brute-force parity across all 4 goals x 3 strategies + exact budget boundaries
- Truncation status honesty (truncated_feasible vs truncated_infeasible)
- Non-weakening brute-force methodology audit on 15-SKU & expanded pools
- Isolated exhibition DB builder & 95-product mixing prevention guards
"""

import os
import random
import sqlite3
import subprocess
import sys
import tempfile
import time
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.contrib.auth.models import User
from django.db import connections
from django.test import TestCase

from shop.models import Cart, CartItem, Category, Compatibility, Order, Product, RecommendationRule
from shop.services.advanced_optimization import (
    GOAL_CODING,
    GOAL_GAMING,
    GOAL_HOME_OFFICE,
    GOAL_PHOTOGRAPHY,
    SEARCH_ALGO_BACKTRACKING,
    SEARCH_ALGO_GREEDY,
    STATUS_EXACT_OPTIMAL,
    STATUS_PROVEN_INFEASIBLE,
    STATUS_TRUNCATED_FEASIBLE,
    STATUS_TRUNCATED_INFEASIBLE,
    STRATEGY_BALANCED_VALUE,
    STRATEGY_MAX_SAVINGS,
    STRATEGY_MAX_SUITABILITY,
    _solve_backtracking,
    _solve_brute_force_reference,
    optimize_goal_setup,
)
from shop.services.benchmarks import run_expanded_benchmark_suite
from shop.services.catalog_importer import import_csv_catalogue
from shop.services.compatibility import (
    RequestCompatibilityChecker,
    check_compatibility,
)
from shop.services.optimization import accept_optimization_proposal, preview_optimization

EXPANDED_CSV_DIR = Path(__file__).resolve().parents[2] / 'datasets' / 'expanded'


class StageCPerformanceAndParityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        res = import_csv_catalogue(EXPANDED_CSV_DIR, dry_run=False)
        assert res['success'], res['errors']

    def test_cached_checker_matches_live_check_compatibility_for_all_1024_pairs(self):
        all_products = list(Product.objects.select_related('category').order_by('sku'))
        primaries = [p for p in all_products if p.role == Product.ROLE_PRIMARY]
        accessories = [p for p in all_products if p.role == Product.ROLE_ACCESSORY]

        self.assertEqual(len(primaries), 16)
        self.assertEqual(len(accessories), 64)

        checker = RequestCompatibilityChecker(all_products)
        for prim in primaries:
            for acc in accessories:
                with self.subTest(primary=prim.sku, accessory=acc.sku):
                    live_res = check_compatibility(prim, acc)
                    cached_res = checker.check(prim, acc)
                    self.assertEqual(cached_res, live_res)
                    # Second memoized hit must also match identically
                    self.assertEqual(checker.check(prim, acc), live_res)

        # Edge cases: self, accessory-as-primary, primary-as-accessory
        self.assertEqual(checker.check(primaries[0], primaries[0]), check_compatibility(primaries[0], primaries[0]))
        self.assertEqual(checker.check(accessories[0], primaries[0]), check_compatibility(accessories[0], primaries[0]))

    def test_no_global_cache_staleness_on_live_db_changes(self):
        nv_lp01 = Product.objects.get(sku='NV-LP01')
        pl_ms02 = Product.objects.get(sku='PL-MS02')

        # Baseline is explicitly compatible (NV-LP01 + PL-MS02 USB-C wired + PL-HB02 = ₹60,798 <= ₹61,500)
        first_res = optimize_goal_setup(
            goal_key=GOAL_HOME_OFFICE,
            budget_paise=6_150_000,
            strategy=STRATEGY_MAX_SAVINGS,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
            locked_product_skus=['NV-LP01', 'PL-MS02'],
        )
        self.assertTrue(first_res['feasible'])

        # Mutate DB live: mark NV-LP01 <-> PL-MS02 incompatible
        Compatibility.objects.filter(primary=nv_lp01, accessory=pl_ms02).update(
            allowed=False, reason='Simulated recall lock test'
        )
        try:
            second_res = optimize_goal_setup(
                goal_key=GOAL_HOME_OFFICE,
                budget_paise=6_150_000,
                strategy=STRATEGY_MAX_SAVINGS,
                search_algorithm=SEARCH_ALGO_BACKTRACKING,
                locked_product_skus=['NV-LP01', 'PL-MS02'],
            )
            self.assertFalse(second_res['feasible'])
            self.assertEqual(second_res['search_status'], STATUS_PROVEN_INFEASIBLE)
            self.assertIn('Simulated recall lock test', second_res['reason'])
        finally:
            Compatibility.objects.filter(primary=nv_lp01, accessory=pl_ms02).update(
                allowed=True, reason='NV-LP01 + PL-MS02 USB-C wired compatible'
            )

    def test_sql_query_count_bounded_across_all_goals_and_strategies(self):
        goals = [GOAL_CODING, GOAL_GAMING, GOAL_HOME_OFFICE, GOAL_PHOTOGRAPHY]
        strategies = [STRATEGY_MAX_SAVINGS, STRATEGY_BALANCED_VALUE, STRATEGY_MAX_SUITABILITY]

        for goal in goals:
            for strat in strategies:
                with self.subTest(goal=goal, strategy=strat):
                    # At most 2 queries (Product load + Compatibility bulk load; 3 max if extra missing locked check)
                    with self.assertNumQueries(2):
                        res = optimize_goal_setup(
                            goal_key=goal,
                            budget_paise=9_500_000,
                            strategy=strat,
                            search_algorithm=SEARCH_ALGO_BACKTRACKING,
                        )
                    self.assertTrue(res['feasible'])

                    with self.assertNumQueries(2):
                        gr = optimize_goal_setup(
                            goal_key=goal,
                            budget_paise=9_500_000,
                            strategy=strat,
                            search_algorithm=SEARCH_ALGO_GREEDY,
                        )
                    self.assertTrue(gr['feasible'])

    def test_all_goals_and_strategies_match_brute_force_on_5_item_subpools(self):
        all_active = list(Product.objects.filter(active=True, stock__gte=1).select_related('category'))
        by_cat = {}
        for p in all_active:
            by_cat.setdefault(p.category.slug, []).append(p)
        checker = RequestCompatibilityChecker(all_active)

        goal_list = [GOAL_CODING, GOAL_GAMING, GOAL_HOME_OFFICE, GOAL_PHOTOGRAPHY]
        strategy_list = [STRATEGY_MAX_SAVINGS, STRATEGY_BALANCED_VALUE, STRATEGY_MAX_SUITABILITY]

        from shop.services.advanced_optimization import GOAL_PROFILES
        for idx, goal in enumerate(goal_list):
            profile = GOAL_PROFILES[goal]
            essential = set(profile['essential_categories'])
            preferred = set(profile['preferred_categories'])
            optional = set(profile['optional_categories'])
            for s_idx, strat in enumerate(strategy_list):
                rng = random.Random(7700 + idx * 10 + s_idx)
                # Use 5-item sub-pools (beyond 4-cap!) on laptops + 3 categories
                cats = list(profile['essential_categories']) + profile['preferred_categories'][:1] + profile['optional_categories'][:1]
                pools = {
                    c: rng.sample(sorted(by_cat[c], key=lambda x: x.sku), min(5, len(by_cat[c])))
                    for c in cats if c in by_cat
                }
                min_ess = sum(min(x.price_paise for x in pools[c]) for c in essential if c in pools)
                budget = int(min_ess * 1.25)

                bt = _solve_backtracking(
                    [], pools, essential & set(pools), preferred & set(pools), optional & set(pools),
                    budget, strat, {}, 50000, 5.0, time.perf_counter(), compat_checker=checker,
                )
                bf = _solve_brute_force_reference(
                    [], pools, essential & set(pools), preferred & set(pools), optional & set(pools),
                    budget, strat, {}, compat_checker=checker,
                )
                self.assertFalse(bt['is_truncated'], f'Unexpected truncation on {goal}/{strat}')
                self.assertEqual(bt['feasible'], bf['feasible'])
                if bt['feasible']:
                    self.assertEqual(
                        frozenset(p['sku'] for p in bt['products']),
                        frozenset(p.sku for p in bf['products']),
                    )
                    self.assertEqual(bt['total_cost_paise'], bf['total_cost_paise'])

    def test_exact_budget_boundaries_and_truncation_reporting_honesty(self):
        # Coding minimum: PL-LP01 (36,500) + PL-MS01 (599) = ₹37,099 = 3,709,900 paise
        exact_res = optimize_goal_setup(
            goal_key=GOAL_CODING,
            budget_paise=3_709_900,
            strategy=STRATEGY_MAX_SAVINGS,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
        )
        self.assertTrue(exact_res['feasible'])
        self.assertEqual(exact_res['search_status'], STATUS_EXACT_OPTIMAL)
        self.assertEqual(exact_res['total_cost_paise'], 3_709_900)
        self.assertEqual(exact_res['remaining_budget_paise'], 0)

        short_res = optimize_goal_setup(
            goal_key=GOAL_CODING,
            budget_paise=3_709_899,
            strategy=STRATEGY_MAX_SAVINGS,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
        )
        self.assertFalse(short_res['feasible'])
        self.assertEqual(short_res['search_status'], STATUS_PROVEN_INFEASIBLE)

        # Truncated infeasible when stopped at 2 nodes before reaching a leaf
        trunc_inf = optimize_goal_setup(
            goal_key=GOAL_CODING,
            budget_paise=9_500_000,
            strategy=STRATEGY_BALANCED_VALUE,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
            node_limit=2,
        )
        self.assertTrue(trunc_inf['is_truncated'])
        self.assertFalse(trunc_inf['feasible'])
        self.assertEqual(trunc_inf['search_status'], STATUS_TRUNCATED_INFEASIBLE)

        # Truncated feasible when limit hit after finding first leaf (>= 8 nodes, < full search)
        trunc_feas = optimize_goal_setup(
            goal_key=GOAL_CODING,
            budget_paise=9_500_000,
            strategy=STRATEGY_BALANCED_VALUE,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
            node_limit=25,
        )
        self.assertTrue(trunc_feas['is_truncated'])
        self.assertTrue(trunc_feas['feasible'])
        self.assertEqual(trunc_feas['search_status'], STATUS_TRUNCATED_FEASIBLE)

    def test_stale_compatibility_and_stock_rejected_on_proposal_acceptance(self):
        user = User.objects.create_user(username='stage_c_opt_user', password='StrongPassword#99')
        nv_lp02 = Product.objects.get(sku='NV-LP02')
        vl_hb04 = Product.objects.get(sku='VL-HB04')
        pl_hb01 = Product.objects.get(sku='PL-HB01')

        cart = Cart.objects.create(user=user, budget=Decimal('85000.00'))
        CartItem.objects.create(cart=cart, product=nv_lp02, quantity=1)
        CartItem.objects.create(cart=cart, product=vl_hb04, quantity=1)  # 78,500 + 11,499 = 89,999 > 85,000

        proposal = preview_optimization(cart, 'min_changes')
        self.assertTrue(proposal['feasible'])
        self.assertEqual(proposal['changes'][0]['proposed_sku'], 'PL-HB01')

        # 1. Flip proposed substitute compatibility to False before accepting
        Compatibility.objects.filter(primary=nv_lp02, accessory=pl_hb01).update(
            allowed=False, reason='Recalled hub pairing'
        )
        ok_c, msg_c, _ = accept_optimization_proposal(cart, proposal)
        self.assertFalse(ok_c)
        self.assertIn('no longer compatible', msg_c)
        self.assertEqual(set(cart.items.values_list('product__sku', flat=True)), {'NV-LP02', 'VL-HB04'})

        # Restore compat, then zero stock before accepting
        Compatibility.objects.filter(primary=nv_lp02, accessory=pl_hb01).update(allowed=True, reason='Restored')
        orig_stock = pl_hb01.stock
        pl_hb01.stock = 0
        pl_hb01.save(update_fields=['stock'])
        try:
            ok_s, msg_s, _ = accept_optimization_proposal(cart, proposal)
            self.assertFalse(ok_s)
            self.assertIn('Insufficient stock', msg_s)
            self.assertEqual(set(cart.items.values_list('product__sku', flat=True)), {'NV-LP02', 'VL-HB04'})
        finally:
            pl_hb01.stock = orig_stock
            pl_hb01.save(update_fields=['stock'])

    def test_homepage_renders_curated_showcase_on_expanded_dataset(self):
        resp = self.client.get('/')
        self.assertEqual(resp.status_code, 200)
        self.assertGreater(len(resp.context['curated_products']), 0)
        self.assertContains(resp, 'btn-add-to-cart')


class StageCAcademicMethodologyAndExhibitionIsolationTests(TestCase):
    def test_academic_15_product_brute_force_benchmark_never_caps_pools(self):
        call_command('seed_demo', verbosity=0)
        rep = run_expanded_benchmark_suite(num_scenarios=25, seed_base=1000, max_subpool_per_cat=4)
        self.assertEqual(rep['methodology']['capped_category_draws'], 0)
        self.assertEqual(rep['optimality_verification']['mismatches'], 0)

        uncapped = run_expanded_benchmark_suite(num_scenarios=25, seed_base=1000, max_subpool_per_cat=None)
        self.assertEqual(rep['feasibility'], uncapped['feasibility'])
        self.assertEqual(rep['optimality_verification'], uncapped['optimality_verification'])

    def test_exhibition_db_isolation_and_mixed_catalogue_guards(self):
        # 1. Attempting to import expanded CSV directly over academic SKUs is blocked
        call_command('seed_demo', verbosity=0)
        with self.assertRaises(CommandError):
            call_command('import_catalogue', csv_dir=str(EXPANDED_CSV_DIR))

        # 2. prepare_exhibition_db refuses to touch db.sqlite3
        academic_db = Path(settings.BASE_DIR) / 'db.sqlite3'
        with self.assertRaises(CommandError):
            call_command('prepare_exhibition_db', db_path=str(academic_db))

        # 3. Build an isolated exhibition SQLite DB in a subprocess (preserves test runner's in-memory DB)
        manage_py = Path(settings.BASE_DIR) / 'manage.py'
        with tempfile.TemporaryDirectory(prefix='cartiq_stagec_exhib_') as tmpdir:
            exhib_db = Path(tmpdir) / 'test_exhibition.sqlite3'
            proc = subprocess.run(
                [sys.executable, str(manage_py), 'prepare_exhibition_db', '--db-path', str(exhib_db), '--reset'],
                cwd=str(settings.BASE_DIR),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr + proc.stdout)
            self.assertTrue(exhib_db.is_file())

            con = sqlite3.connect(str(exhib_db))
            try:
                cur = con.cursor()
                self.assertEqual(cur.execute('SELECT COUNT(*) FROM shop_category').fetchone()[0], 7)
                self.assertEqual(cur.execute('SELECT COUNT(*) FROM shop_product').fetchone()[0], 80)
                self.assertEqual(cur.execute('SELECT COUNT(*) FROM shop_compatibility').fetchone()[0], 992)
                self.assertEqual(cur.execute('SELECT COUNT(*) FROM shop_recommendationrule').fetchone()[0], 128)
                self.assertEqual(
                    cur.execute("SELECT COUNT(*) FROM shop_product WHERE sku IN ('L1', 'L2')").fetchone()[0],
                    0,
                )
                self.assertEqual(
                    cur.execute("SELECT COUNT(*) FROM auth_user WHERE username LIKE 'exhibition_%'").fetchone()[0],
                    3,
                )
                self.assertEqual(cur.execute('SELECT COUNT(*) FROM shop_order').fetchone()[0], 1)
            finally:
                con.close()

            # Verify CARTIQ_DB_PATH isolation and seed_demo refusal against the 80-product DB
            env_exhib = os.environ.copy()
            env_exhib['CARTIQ_DB_PATH'] = str(exhib_db)
            mix_proc = subprocess.run(
                [sys.executable, str(manage_py), 'seed_demo'],
                cwd=str(settings.BASE_DIR),
                env=env_exhib,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertNotEqual(mix_proc.returncode, 0)
            self.assertIn('mixed 95-product catalogue', mix_proc.stderr + mix_proc.stdout)

            # Repeat call without --reset remains idempotent at 80 products & 1 order
            re_proc = subprocess.run(
                [sys.executable, str(manage_py), 'prepare_exhibition_db', '--db-path', str(exhib_db)],
                cwd=str(settings.BASE_DIR),
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(re_proc.returncode, 0, msg=re_proc.stderr + re_proc.stdout)
            con = sqlite3.connect(str(exhib_db))
            try:
                cur = con.cursor()
                self.assertEqual(cur.execute('SELECT COUNT(*) FROM shop_product').fetchone()[0], 80)
                self.assertEqual(cur.execute('SELECT COUNT(*) FROM shop_order').fetchone()[0], 1)
            finally:
                con.close()
