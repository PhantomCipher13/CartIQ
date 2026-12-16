"""
Stage B Regression Suite: Expanded 80-Product Ecosystem, Pandas CSV Ingestion,
Protocol Compatibility Intelligence, and Expanded Benchmarks.
"""

import csv
import json
import random
import shutil
import tempfile
import time
from decimal import Decimal
from pathlib import Path

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from shop.models import Cart, CartItem, Compatibility, Order, OrderItem, Product, RecommendationRule
from shop.services.advanced_optimization import (
    GOAL_CODING,
    GOAL_GAMING,
    GOAL_HOME_OFFICE,
    GOAL_PHOTOGRAPHY,
    STATUS_EXACT_OPTIMAL,
    STATUS_PROVEN_INFEASIBLE,
    STATUS_TRUNCATED_FEASIBLE,
    STRATEGY_BALANCED_VALUE,
    STRATEGY_MAX_SAVINGS,
    STRATEGY_MAX_SUITABILITY,
    _solve_backtracking,
    _solve_brute_force_reference,
    optimize_goal_setup,
)
from shop.services.benchmarks import run_expanded_catalog_benchmark_suite
from shop.services.catalog_importer import import_csv_catalogue
from shop.services.compatibility import STATUS_UNKNOWN, check_compatibility
from shop.services.recommendation import get_recommendations

EXPANDED_CSV_DIR = Path(__file__).resolve().parents[2] / 'datasets' / 'expanded'


class StageBCatalogImporterAndEcosystemTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        res = import_csv_catalogue(EXPANDED_CSV_DIR, dry_run=False)
        assert res['success'], res['errors']

    def setUp(self):
        self.user = User.objects.create_user(username='exp_shopper', password='StrongPassword#123')

    def test_csv_importer_dry_run_idempotency_and_order_preservation(self):
        self.assertEqual(Product.objects.count(), 80)
        self.assertEqual(Product.objects.values('brand').distinct().count(), 8)
        self.assertEqual(RecommendationRule.objects.count(), 128)

        # Create historical order snapshot before running re-import
        p = Product.objects.get(sku='NV-LP01')
        order = Order.objects.create(
            user=self.user, total=p.price, budget_snapshot=Decimal('70000.00'), status=Order.STATUS_CONFIRMED
        )
        OrderItem.objects.create(
            order=order, product=p, product_name=p.name, product_sku=p.sku,
            category_name=p.category.name, unit_price=p.price, quantity=1,
        )

        # Dry-run succeeds cleanly without altering counts
        dry = import_csv_catalogue(EXPANDED_CSV_DIR, dry_run=True)
        self.assertTrue(dry['success'])
        self.assertTrue(dry['dry_run'])
        self.assertEqual(dry['counts']['products'], 80)

        # Repeatable re-import creates 0 duplicates and preserves order snapshot
        reimp = import_csv_catalogue(EXPANDED_CSV_DIR, dry_run=False)
        self.assertTrue(reimp['success'])
        self.assertEqual(reimp['counts']['created']['products'], 0)
        self.assertEqual(Product.objects.count(), 80)
        order.refresh_from_db()
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(order.items.first().unit_price, Decimal('58900.00'))

    def test_csv_importer_rejects_corrupt_data_without_partial_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            for csv_file in EXPANDED_CSV_DIR.glob('*.csv'):
                shutil.copy2(csv_file, tmp_dir / csv_file.name)

            # Corrupt products.csv by injecting negative price & non-existent brand
            prod_path = tmp_dir / 'products.csv'
            with open(prod_path, 'a', newline='', encoding='utf-8') as f:
                csv.writer(f).writerow([
                    'BAD-SKU', 'Corrupt Item', 'UNKNOWN_BRAND', 'laptops', '-50.00', '3',
                    '4.5', 'primary', 'Bad row', '{"display_inch": 14.0}', 'true',
                ])

            res = import_csv_catalogue(tmp_dir, dry_run=False)
            self.assertFalse(res['success'])
            self.assertGreater(len(res['errors']), 0)
            self.assertFalse(Product.objects.filter(sku='BAD-SKU').exists())
            with self.assertRaises(CommandError):
                call_command('import_catalogue', csv_dir=str(tmp_dir))

    def test_protocol_wattage_dimension_and_audio_compatibility(self):
        # 1. USB-C data-only laptop (NV-LP05) rejects USB-C DP Alt Mode hub (VL-HB01) & TB4 dock (VL-HB04)
        nv_lite = Product.objects.get(sku='NV-LP05')
        dp_hub = Product.objects.get(sku='VL-HB01')
        tb4_dock = Product.objects.get(sku='VL-HB04')
        self.assertFalse(check_compatibility(nv_lite, dp_hub)[0])
        self.assertFalse(check_compatibility(nv_lite, tb4_dock)[0])

        # 2. 140W laptop (FG-LP02) rejects 45W/65W/100W chargers and accepts 140W charger
        fg_oled = Product.objects.get(sku='FG-LP02')
        self.assertFalse(check_compatibility(fg_oled, Product.objects.get(sku='VL-AC01'))[0])
        self.assertFalse(check_compatibility(fg_oled, Product.objects.get(sku='VL-AC03'))[0])
        self.assertTrue(check_compatibility(fg_oled, Product.objects.get(sku='VL-AC04'))[0])

        # 3. Barrel-only laptop (FG-LP01) rejects USB-C PD chargers
        fg_barrel = Product.objects.get(sku='FG-LP01')
        self.assertFalse(check_compatibility(fg_barrel, Product.objects.get(sku='VL-AC02'))[0])

        # 4. Jackless & USB-C-only laptop (NV-LP04) rejects 3.5mm audio (EC-AU02) & USB-A mouse (PL-MS01)
        nv_apex = Product.objects.get(sku='NV-LP04')
        self.assertFalse(check_compatibility(nv_apex, Product.objects.get(sku='EC-AU02'))[0])
        self.assertFalse(check_compatibility(nv_apex, Product.objects.get(sku='PL-MS01'))[0])

        # 5. Bluetooth-disabled laptop (AT-LP04) rejects BT headset (EC-AU03) and allows wired USB-C mouse (AT-MS02)
        at_airgap = Product.objects.get(sku='AT-LP04')
        self.assertFalse(check_compatibility(at_airgap, Product.objects.get(sku='EC-AU03'))[0])
        self.assertTrue(check_compatibility(at_airgap, Product.objects.get(sku='AT-MS02'))[0])

        # 6. Default-Deny strictly excludes unknown products lacking Compat records & complete specs
        unk_dock = Product.objects.get(sku='GL-AC02')
        unk_audio = Product.objects.get(sku='EC-AU08')
        ok_d, st_d, _ = check_compatibility(nv_apex, unk_dock)
        ok_a, st_a, _ = check_compatibility(nv_apex, unk_audio)
        self.assertFalse(ok_d)
        self.assertEqual(st_d, STATUS_UNKNOWN)
        self.assertFalse(ok_a)
        self.assertEqual(st_a, STATUS_UNKNOWN)

    def test_expanded_recommendations_respect_gates_and_rank_multiple_tiers(self):
        nv_pro = Product.objects.get(sku='NV-LP02')  # ₹78,500 TB4
        cart = Cart.objects.create(user=self.user, budget=Decimal('100000.00'))
        CartItem.objects.create(cart=cart, product=nv_pro, quantity=1)
        rec = get_recommendations(cart, limit=5)
        self.assertEqual(rec['status'], 'ok')
        self.assertEqual(len(rec['recommendations']), 5)
        # Ensure unknown/OOS items never leak into recommendations
        rec_skus = {r['sku'] for r in rec['recommendations']}
        self.assertNotIn('GL-AC02', rec_skus)
        self.assertNotIn('EC-AU08', rec_skus)
        self.assertNotIn('FG-MS04', rec_skus)

    def test_expanded_catalog_benchmark_constraints_and_truncation_honesty(self):
        rep = run_expanded_catalog_benchmark_suite()
        self.assertEqual(rep['scenario_count'], 8)
        self.assertEqual(rep['constraint_violations'], 0)

        by_id = {s['id']: s for s in rep['scenarios']}
        # Exact minimum coding budget succeeds; 1-paise short proves infeasible
        self.assertEqual(by_id['exp_01_coding_exact_min']['bt']['status'], STATUS_EXACT_OPTIMAL)
        self.assertEqual(by_id['exp_01_coding_exact_min']['bt']['cost_inr'], 37099)
        self.assertEqual(by_id['exp_02_coding_one_paise_short']['bt']['status'], STATUS_PROVEN_INFEASIBLE)

        # Home office tight squeeze: BT exact optimal vs Greedy failure
        self.assertEqual(by_id['exp_03_home_office_squeeze']['bt']['status'], STATUS_EXACT_OPTIMAL)
        self.assertFalse(by_id['exp_03_home_office_squeeze']['gr']['feasible'])

        # OOS locked laptop & impossible budget return proven_infeasible cleanly
        self.assertEqual(by_id['exp_07_gaming_oos_locked']['bt']['status'], STATUS_PROVEN_INFEASIBLE)
        self.assertEqual(by_id['exp_08_impossible_budget']['bt']['status'], STATUS_PROVEN_INFEASIBLE)

        # Unconstrained generous 80-product search truncates cleanly and NEVER mislabels exact_optimal
        for trunc_id in ('exp_04_gaming_balanced', 'exp_06_coding_unconstrained_full_pool'):
            if by_id[trunc_id]['bt']['is_truncated']:
                self.assertEqual(by_id[trunc_id]['bt']['status'], STATUS_TRUNCATED_FEASIBLE)
                self.assertNotEqual(by_id[trunc_id]['bt']['status'], STATUS_EXACT_OPTIMAL)

    def test_tractable_brute_force_verification_on_expanded_subpools(self):
        by_cat = {}
        for p in Product.objects.filter(active=True, stock__gte=1).select_related('category'):
            by_cat.setdefault(p.category.slug, []).append(p)
        cats = sorted(by_cat.keys())
        strategies = [STRATEGY_BALANCED_VALUE, STRATEGY_MAX_SAVINGS, STRATEGY_MAX_SUITABILITY]

        for seed in range(15):
            rng = random.Random(5000 + seed)
            chosen = ['laptops'] + rng.sample([c for c in cats if c != 'laptops'], 3)
            pools = {c: rng.sample(sorted(by_cat[c], key=lambda x: x.sku), min(3, len(by_cat[c]))) for c in chosen}
            essential = {'laptops', chosen[1]}
            preferred = {chosen[2]}
            optional = {chosen[3]}
            strat = rng.choice(strategies)
            min_ess = sum(min(x.price_paise for x in pools[c]) for c in essential)
            budget = int(min_ess * rng.uniform(0.95, 1.35))

            bt = _solve_backtracking([], pools, essential, preferred, optional, budget, strat, {}, 10000, 2.0, time.perf_counter())
            bf = _solve_brute_force_reference([], pools, essential, preferred, optional, budget, strat, {})
            if not bt.get('is_truncated'):
                self.assertEqual(bt['feasible'], bf['feasible'], f'Seed {seed} feasibility mismatch')
                if bt['feasible']:
                    self.assertEqual(
                        frozenset(p['sku'] for p in bt['products']),
                        frozenset(p.sku for p in bf['products']),
                        f'Seed {seed} exact SKU set mismatch',
                    )
                    self.assertEqual(bt['total_cost_paise'], bf['total_cost_paise'])


class AcademicSeedDemoPreservationTest(TestCase):
    """Ensure seed_demo continues producing the clean 15-product academic fixture independently."""

    def test_seed_demo_remains_15_product_fixture(self):
        call_command('seed_demo')
        self.assertEqual(Product.objects.count(), 15)
        self.assertTrue(Product.objects.filter(sku='L1').exists())
        self.assertFalse(Product.objects.filter(sku='NV-LP01').exists())
