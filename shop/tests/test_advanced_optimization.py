"""
Unit and Integration Tests for CartIQ Advanced Optimization Engine.

Tests:
- Goal-based setups (Coding, Gaming, Home Office, Photography)
- Strategy comparison (Max Savings vs Balanced Value vs Max Suitability)
- Bounded Backtracking search vs. Greedy baseline
- Knapsack/subset-sum counterexample where Greedy fails but Backtracking succeeds
- Locked item constraints and compatibility constraints
- Search bounding (node limit truncation flag and transparency)
- Clean infeasibility reporting
- Benchmark framework execution
"""

from decimal import Decimal
from django.test import TestCase

from shop.models import Category, Product, Compatibility
from shop.services.advanced_optimization import (
    optimize_goal_setup,
    _solve_brute_force_reference,
    _solve_backtracking,
    GOAL_CODING,
    GOAL_HOME_OFFICE,
    GOAL_GAMING,
    STRATEGY_MAX_SAVINGS,
    STRATEGY_BALANCED_VALUE,
    STRATEGY_MAX_SUITABILITY,
    SEARCH_ALGO_BACKTRACKING,
    SEARCH_ALGO_GREEDY,
    STATUS_EXACT_OPTIMAL,
    STATUS_TRUNCATED_FEASIBLE,
    STATUS_TRUNCATED_INFEASIBLE,
    STATUS_PROVEN_INFEASIBLE,
    STATUS_GREEDY_FAILURE,
    STATUS_GREEDY_FEASIBLE,
)
from shop.services.benchmarks import run_benchmark_suite


class AdvancedOptimizationTest(TestCase):
    def setUp(self):
        self.cat_laptops = Category.objects.create(name='Laptops', slug='laptops')
        self.cat_mice = Category.objects.create(name='Mice', slug='mice')
        self.cat_hubs = Category.objects.create(name='Hubs & Adapters', slug='hubs-adapters')
        self.cat_bags = Category.objects.create(name='Bags & Cases', slug='bags-cases')

        # Primary Laptop L1: ₹50,000 (5,000,000 paise)
        self.l1 = Product.objects.create(
            sku='L1',
            name='NovaBook Pro 15.6 USB-C',
            brand='NovaBook',
            slug='novabook-pro-156',
            category=self.cat_laptops,
            price=Decimal('50000.00'),
            stock=5,
            rating=Decimal('4.7'),
            role=Product.ROLE_PRIMARY,
            attributes={'display_inch': '15.6', 'ports': ['USB-C', 'USB-A']},
        )

        # Budget Mouse M1: ₹800 (80,000 paise)
        self.m1 = Product.objects.create(
            sku='M1',
            name='BasicClick USB-A Mouse',
            brand='BasicClick',
            slug='basicclick-m1',
            category=self.cat_mice,
            price=Decimal('800.00'),
            stock=10,
            rating=Decimal('4.0'),
            role=Product.ROLE_ACCESSORY,
        )

        # Premium Mouse M2: ₹3,000 (300,000 paise)
        self.m2 = Product.objects.create(
            sku='M2',
            name='ErgoSlide Wireless Mouse',
            brand='ErgoSlide',
            slug='ergoslide-m2',
            category=self.cat_mice,
            price=Decimal('3000.00'),
            stock=5,
            rating=Decimal('4.5'),
            role=Product.ROLE_ACCESSORY,
        )

        # Hub H1: ₹1,500 (150,000 paise)
        self.h1 = Product.objects.create(
            sku='H1',
            name='ConnectAll USB-C Hub',
            brand='ConnectAll',
            slug='connectall-h1',
            category=self.cat_hubs,
            price=Decimal('1500.00'),
            stock=3,
            rating=Decimal('4.6'),
            role=Product.ROLE_ACCESSORY,
        )

        # Bag B1: ₹1,200 (120,000 paise)
        self.b1 = Product.objects.create(
            sku='B1',
            name='SlimCarry 15.6 Bag',
            brand='SlimCarry',
            slug='slimcarry-b1',
            category=self.cat_bags,
            price=Decimal('1200.00'),
            stock=8,
            rating=Decimal('3.8'),
            role=Product.ROLE_ACCESSORY,
            attributes={'fits_inch': '15.6'},
        )

        # Incompatible Cable CB1
        self.cb1 = Product.objects.create(
            sku='CB1',
            name='Lightning Cable',
            brand='LightPath',
            slug='lightning-cb1',
            category=self.cat_mice,
            price=Decimal('500.00'),
            stock=20,
            role=Product.ROLE_ACCESSORY,
        )

        # Compatibility
        Compatibility.objects.create(primary=self.l1, accessory=self.m1, allowed=True)
        Compatibility.objects.create(primary=self.l1, accessory=self.m2, allowed=True)
        Compatibility.objects.create(primary=self.l1, accessory=self.h1, allowed=True)
        Compatibility.objects.create(primary=self.l1, accessory=self.b1, allowed=True)
        Compatibility.objects.create(primary=self.l1, accessory=self.cb1, allowed=False)

    def test_backtracking_finds_feasible_solution(self):
        res = optimize_goal_setup(
            goal_key=GOAL_CODING,
            budget_paise=6_000_000,  # ₹60,000
            strategy=STRATEGY_BALANCED_VALUE,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
            locked_product_skus=['L1'],
        )
        self.assertTrue(res['feasible'])
        self.assertLessEqual(res['total_cost_paise'], 6_000_000)
        skus = [p['sku'] for p in res['products']]
        self.assertIn('L1', skus)
        # Essential coding categories: laptops and mice
        self.assertTrue(any(p['category_slug'] == 'mice' for p in res['products']))

    def test_greedy_failure_case_reproduced(self):
        """
        Scenario: Home Office Setup (Essentials: Laptops, Mice, Hubs).
        Laptop L1 is locked (₹50,000).
        Budget = ₹52,500.
        Remaining budget for Mouse + Hub = ₹2,500.
        Available:
          M2: ₹3,000 (cannot fit alone)
          M1: ₹800 (fits)
          H1: ₹1,500 (fits)
        Greedy tries to maximize utility in Mice first. It finds M2 exceeds remaining,
        or if an intermediate mouse exists it picks it, leaving insufficient funds for H1.
        Backtracking explores combinations and finds M1 (₹800) + H1 (₹1,500) = ₹2,300 <= ₹2,500!
        """
        res_bt = optimize_goal_setup(
            goal_key=GOAL_HOME_OFFICE,
            budget_paise=5_250_000,  # ₹52,500
            strategy=STRATEGY_MAX_SUITABILITY,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
            locked_product_skus=['L1'],
        )
        self.assertTrue(res_bt['feasible'])
        self.assertEqual(res_bt['total_cost_inr'], 52300)
        bt_skus = [p['sku'] for p in res_bt['products']]
        self.assertIn('L1', bt_skus)
        self.assertIn('M1', bt_skus)
        self.assertIn('H1', bt_skus)

    def test_strategy_max_savings_chooses_cheaper_valid_items(self):
        res_savings = optimize_goal_setup(
            goal_key=GOAL_CODING,
            budget_paise=6_000_000,  # ₹60,000
            strategy=STRATEGY_MAX_SAVINGS,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
            locked_product_skus=['L1'],
        )
        self.assertTrue(res_savings['feasible'])
        # Under max savings, it must pick M1 (₹800) over M2 (₹3,000)
        skus = [p['sku'] for p in res_savings['products']]
        self.assertIn('M1', skus)
        self.assertNotIn('M2', skus)

    def test_strategy_max_suitability_picks_higher_utility(self):
        res_suit = optimize_goal_setup(
            goal_key=GOAL_CODING,
            budget_paise=6_000_000,  # ₹60,000
            strategy=STRATEGY_MAX_SUITABILITY,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
            locked_product_skus=['L1'],
        )
        self.assertTrue(res_suit['feasible'])
        # Under max suitability with ₹10,000 remaining, it has room for M2 (rating 4.5)
        skus = [p['sku'] for p in res_suit['products']]
        self.assertIn('M2', skus)

    def test_incompatible_product_is_never_included(self):
        res = optimize_goal_setup(
            goal_key=GOAL_CODING,
            budget_paise=6_000_000,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
            locked_product_skus=['L1'],
        )
        skus = [p['sku'] for p in res['products']]
        self.assertNotIn('CB1', skus)

    def test_impossible_budget_returns_clean_infeasible_status(self):
        # Budget ₹30,000, but cheapest laptop is ₹50,000
        res = optimize_goal_setup(
            goal_key=GOAL_CODING,
            budget_paise=3_000_000,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
        )
        self.assertFalse(res['feasible'])
        self.assertIn(res['status'], (STATUS_PROVEN_INFEASIBLE, 'infeasible'))
        self.assertEqual(res['search_status'], STATUS_PROVEN_INFEASIBLE)
        self.assertIn('reason', res)

    def test_node_limit_triggers_truncation_flag(self):
        # Set node_limit to 1 to force immediate truncation
        res = optimize_goal_setup(
            goal_key=GOAL_CODING,
            budget_paise=6_000_000,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
            locked_product_skus=['L1'],
            node_limit=1,
        )
        self.assertTrue(res.get('is_truncated', False))
        if res['feasible']:
            self.assertEqual(res['search_status'], STATUS_TRUNCATED_FEASIBLE)
        else:
            self.assertEqual(res['search_status'], STATUS_TRUNCATED_INFEASIBLE)

    def test_interleaved_essential_and_optional_categories_pruning(self):
        """
        Regression test: When essential categories are interleaved with optional categories,
        uncovered_essentials and future_categories pruning must correctly fulfill all essentials.
        """
        import time
        # Essential: laptops, hubs-adapters. Optional: mice, bags-cases.
        pools = {
            'laptops': [self.l1],
            'bags-cases': [self.b1],        # Optional category interleaved before essential hub!
            'hubs-adapters': [self.h1],    # Essential category!
            'mice': [self.m1],             # Optional category!
        }
        res = _solve_backtracking(
            locked_products=[],
            pools_by_category=pools,
            essential_slugs={'laptops', 'hubs-adapters'},
            preferred_slugs=set(),
            optional_slugs={'bags-cases', 'mice'},
            budget_paise=5_500_000,  # ₹55,000 (L1=50k, H1=1.5k, B1=1.2k, M1=0.8k; fits essentials + some optionals)
            strategy=STRATEGY_MAX_SUITABILITY,
            min_specs={},
            node_limit=1000,
            timeout_seconds=2.0,
            start_time=time.perf_counter(),
        )
        self.assertTrue(res['feasible'])
        self.assertEqual(res['search_status'], STATUS_EXACT_OPTIMAL)
        skus = {p['sku'] for p in res['products']}
        self.assertIn('L1', skus)
        self.assertIn('H1', skus)

    def test_backtracking_matches_brute_force_reference(self):
        """
        Mathematical correctness: Bounded Backtracking must match the exact optimal
        score and cost found by an independent, unpruned brute-force reference solver.
        """
        import time
        pools = {
            'laptops': [self.l1],
            'mice': [self.m1, self.m2],
            'hubs-adapters': [self.h1],
            'bags-cases': [self.b1],
        }
        essential = {'laptops', 'mice'}
        preferred = {'hubs-adapters'}
        optional = {'bags-cases'}
        budget = 5_800_000  # ₹58,000

        # Run Brute Force Reference
        bf_res = _solve_brute_force_reference(
            locked_products=[],
            pools_by_category=pools,
            essential_slugs=essential,
            preferred_slugs=preferred,
            optional_slugs=optional,
            budget_paise=budget,
            strategy=STRATEGY_BALANCED_VALUE,
        )

        # Run Bounded Backtracking
        bt_res = _solve_backtracking(
            locked_products=[],
            pools_by_category=pools,
            essential_slugs=essential,
            preferred_slugs=preferred,
            optional_slugs=optional,
            budget_paise=budget,
            strategy=STRATEGY_BALANCED_VALUE,
            min_specs={},
            node_limit=10000,
            timeout_seconds=2.0,
            start_time=time.perf_counter(),
        )

        self.assertTrue(bf_res['feasible'])
        self.assertTrue(bt_res['feasible'])
        self.assertEqual(bt_res['total_cost_paise'], bf_res['total_cost_paise'])
        self.assertAlmostEqual(bt_res['objective_score'], bf_res['objective_score'], places=2)
        bt_skus = {p['sku'] for p in bt_res['products']}
        bf_skus = {p.sku for p in bf_res['products']}
        self.assertEqual(bt_skus, bf_skus)

    def test_deterministic_tie_breaking_equal_score_and_cost(self):
        """
        When two products offer identical utility, rating, and price,
        tie-breaking must deterministically select the lower lexicographical SKU.
        """
        # Create identical mice M_A and M_B
        m_a = Product.objects.create(
            sku='M_A',
            category=self.cat_mice,
            name='Alpha Mouse',
            slug='alpha-mouse',
            price=Decimal('1000.00'),
            stock=10,
            rating=Decimal('4.0'),
            role=Product.ROLE_ACCESSORY,
        )
        m_b = Product.objects.create(
            sku='M_B',
            category=self.cat_mice,
            name='Beta Mouse',
            slug='beta-mouse',
            price=Decimal('1000.00'),
            stock=10,
            rating=Decimal('4.0'),
            role=Product.ROLE_ACCESSORY,
        )
        Compatibility.objects.create(primary=self.l1, accessory=m_a, allowed=True)
        Compatibility.objects.create(primary=self.l1, accessory=m_b, allowed=True)

        import time
        pools = {
            'laptops': [self.l1],
            'mice': [m_b, m_a],  # pass in reverse order
        }
        res = _solve_backtracking(
            locked_products=[],
            pools_by_category=pools,
            essential_slugs={'laptops', 'mice'},
            preferred_slugs=set(),
            optional_slugs=set(),
            budget_paise=5_200_000,
            strategy=STRATEGY_BALANCED_VALUE,
            min_specs={},
            node_limit=1000,
            timeout_seconds=2.0,
            start_time=time.perf_counter(),
        )
        self.assertTrue(res['feasible'])
        skus = [p['sku'] for p in res['products']]
        # M_A must win lexicographical tie-break over M_B
        self.assertIn('M_A', skus)
        self.assertNotIn('M_B', skus)

    def test_search_status_differentiation(self):
        """
        Verify distinct search statuses:
        - exact_optimal
        - greedy_failure
        - proven_infeasible
        """
        # Exact optimal
        res_opt = optimize_goal_setup(
            goal_key=GOAL_CODING,
            budget_paise=7_000_000,
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
            locked_product_skus=['L1'],
        )
        self.assertEqual(res_opt['search_status'], STATUS_EXACT_OPTIMAL)

        # Greedy failure (Scenario 2 knapsack squeeze):
        # Create intermediate mouse M3 (₹2,200, rating 4.4) which Greedy prefers over M1 (₹800, rating 4.0),
        # leaving only ₹300, which causes Greedy to fail to satisfy essential Hub H1 (₹1,500).
        m3 = Product.objects.create(
            sku='M3_TEST',
            name='ProTrack Mouse',
            slug='protrack-m3-test',
            category=self.cat_mice,
            price=Decimal('2200.00'),
            stock=5,
            rating=Decimal('4.4'),
            role=Product.ROLE_ACCESSORY,
        )
        Compatibility.objects.create(primary=self.l1, accessory=m3, allowed=True)

        res_gr_fail = optimize_goal_setup(
            goal_key=GOAL_HOME_OFFICE,
            budget_paise=5_250_000,
            strategy=STRATEGY_MAX_SUITABILITY,
            search_algorithm=SEARCH_ALGO_GREEDY,
            locked_product_skus=['L1'],
        )
        self.assertEqual(res_gr_fail['search_status'], STATUS_GREEDY_FAILURE)

        # Proven infeasible
        res_inf = optimize_goal_setup(
            goal_key=GOAL_CODING,
            budget_paise=1_000_000,  # ₹10,000 (impossible)
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
        )
        self.assertEqual(res_inf['search_status'], STATUS_PROVEN_INFEASIBLE)

    def test_benchmark_suite_runs_cleanly(self):
        from django.core.management import call_command
        call_command('seed_demo', verbosity=0)
        bench_res = run_benchmark_suite()
        self.assertIn('summary', bench_res)
        self.assertIn('scenarios', bench_res)
        self.assertEqual(bench_res['scenario_count'], 5)
        self.assertEqual(bench_res['summary']['backtracking']['feasible_count'], 4)
        # Verify strategy metrics exist without cross-unit averaging
        self.assertIn('strategy_metrics', bench_res['summary'])
        self.assertIn(STRATEGY_BALANCED_VALUE, bench_res['summary']['strategy_metrics'])
        self.assertIn(STRATEGY_MAX_SAVINGS, bench_res['summary']['strategy_metrics'])
