"""
Management command to run the reproducible optimization benchmark framework.

Usage:
    .venv\\Scripts\\python.exe manage.py run_benchmark
"""

from pathlib import Path
from django.core.management.base import BaseCommand
from django.db import transaction

from shop.models import Product
from shop.services.benchmarks import (
    run_benchmark_suite,
    run_expanded_benchmark_suite,
    run_expanded_catalog_benchmark_suite,
)
from shop.services.catalog_importer import import_csv_catalogue


class Command(BaseCommand):
    help = 'Run reproducible benchmarks comparing Bounded Backtracking vs Greedy optimization.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--expanded',
            action='store_true',
            help='Also run the 100-scenario randomized adversarial brute-force comparison suite.',
        )
        parser.add_argument(
            '--scenarios',
            type=int,
            default=100,
            help='Number of randomized scenarios when --expanded is enabled (default: 100).',
        )
        parser.add_argument(
            '--expanded-catalog',
            action='store_true',
            help='Evaluate the 80-product dataset (temporarily loaded inside a rolled-back savepoint if not in DB).',
        )

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("=" * 80))
        self.stdout.write(self.style.NOTICE("CartIQ Advanced Optimization Benchmark Suite"))
        self.stdout.write(self.style.NOTICE("=" * 80))

        results = run_benchmark_suite()

        self.stdout.write(f"\nExecuted {results['scenario_count']} scenarios.\n")

        # Table Header
        self.stdout.write(f"{'Scenario Name':<38} | {'Alg':<5} | {'Feasible':<8} | {'Items':<5} | {'Cost (₹)':<9} | {'Score':<8} | {'Time (ms)':<9}")
        self.stdout.write("-" * 96)

        for sc in results['scenarios']:
            bt = sc['backtracking']
            gr = sc['greedy']

            bt_status = "YES" if bt['feasible'] else "NO"
            gr_status = "YES" if gr['feasible'] else "NO"

            self.stdout.write(
                f"{sc['name'][:38]:<38} | {'BT':<5} | {bt_status:<8} | {bt['item_count']:<5} | {bt['total_cost_inr']:<9} | {bt['objective_score']:<8.1f} | {bt['execution_time_ms']:<9.2f}"
            )
            self.stdout.write(
                f"{'':<38} | {'GR':<5} | {gr_status:<8} | {gr['item_count']:<5} | {gr['total_cost_inr']:<9} | {gr['objective_score']:<8.1f} | {gr['execution_time_ms']:<9.2f}"
            )
            self.stdout.write("-" * 96)

        # Summary
        bt_sum = results['summary']['backtracking']
        gr_sum = results['summary']['greedy']
        total_scenarios = results['scenario_count']

        self.stdout.write("\n" + self.style.SUCCESS("=== SUMMARY COMPARISON ==="))
        self.stdout.write(f"Bounded Backtracking Feasibility Rate : {bt_sum['feasible_count']}/{total_scenarios} ({bt_sum['feasible_count']/total_scenarios*100:.1f}%)")
        self.stdout.write(f"Greedy Baseline Feasibility Rate      : {gr_sum['feasible_count']}/{total_scenarios} ({gr_sum['feasible_count']/total_scenarios*100:.1f}%)")
        self.stdout.write(f"Backtracking Total Nodes Explored     : {bt_sum['total_nodes']} nodes ({bt_sum['total_time_ms']:.2f} ms total)")
        self.stdout.write(f"Greedy Total Nodes Explored           : {gr_sum['total_nodes']} nodes ({gr_sum['total_time_ms']:.2f} ms total)")

        self.stdout.write("\n" + self.style.SUCCESS("=== STRATEGY-SPECIFIC METRICS (No Cross-Unit Averaging) ==="))
        for strat, data in results['summary']['strategy_metrics'].items():
            strat_label = strat.replace('_', ' ').title()
            self.stdout.write(f"• {strat_label:<20} [{data['unit']}]:")
            self.stdout.write(f"    Backtracking Avg : {data['backtracking_avg_score']}")
            self.stdout.write(f"    Greedy Avg       : {data['greedy_avg_score']}")

        if results['greedy_inferior_cases']:
            self.stdout.write("\n" + self.style.WARNING("=== DETECTED GREEDY SUB-OPTIMALITY & FAILURE CASES ==="))
            for case in results['greedy_inferior_cases']:
                self.stdout.write(self.style.WARNING(f"• [{case['scenario_id']}] {case['name']}"))
                self.stdout.write(f"  {case['detail']}")
        self.stdout.write("\n" + self.style.SUCCESS("Benchmark execution completed successfully!"))

        if options.get('expanded'):
            n_scen = max(1, options.get('scenarios', 100))
            self.stdout.write("\n" + self.style.NOTICE("=" * 80))
            self.stdout.write(self.style.NOTICE(f"Expanded Seeded Benchmark Suite ({n_scen} Scenarios vs Brute-Force)"))
            self.stdout.write(self.style.NOTICE("=" * 80))
            exp = run_expanded_benchmark_suite(num_scenarios=n_scen)
            if 'error' in exp:
                self.stdout.write(self.style.ERROR(exp['error']))
                return
            feas = exp['feasibility']
            opt = exp['optimality_verification']
            gr_lim = exp['greedy_limitations']
            perf = exp['performance']
            meth = exp.get('methodology', {})
            self.stdout.write(f"Seeds Evaluated : {exp['seed_range']} ({exp['scenario_count']} scenarios)")
            self.stdout.write(
                f"Subpool Cap     : {meth.get('max_subpool_per_cat')} items/cat "
                f"(capped draws: {meth.get('capped_category_draws', 0)})"
            )
            self.stdout.write(
                f"Feasibility     : Brute-Force {feas['brute_force_exact']}/{exp['scenario_count']} | "
                f"Backtracking {feas['backtracking']}/{exp['scenario_count']} | "
                f"Greedy {feas['greedy']}/{exp['scenario_count']}"
            )
            self.stdout.write(
                f"Exact Optimality: {opt['untruncated_feasible_matches']} feasible matches, "
                f"{opt['untruncated_infeasible_matches']} infeasible matches, "
                f"{opt['truncated_count']} truncated, {opt['mismatches']} mismatches"
            )
            self.stdout.write(
                f"Greedy Deficits : {gr_lim['failed_feasible_scenarios']} failed feasible budgets, "
                f"{gr_lim['suboptimal_feasible_scenarios']} suboptimal score/cost"
            )
            self.stdout.write(
                f"Runtime Totals  : BT {perf['backtracking_total_ms']} ms ({perf['backtracking_total_nodes']} nodes) | "
                f"GR {perf['greedy_total_ms']} ms ({perf['greedy_total_nodes']} nodes) | "
                f"BF {perf['brute_force_total_ms']} ms"
            )
            self.stdout.write("\n=== EXPANDED STRATEGY METRICS (Separated by Physical Unit) ===")
            for strat, data in exp['strategy_metrics'].items():
                self.stdout.write(
                    f"• {strat:<16} [{data['unit']}]: "
                    f"BT avg={data['backtracking_avg_score']} (n={data['feasible_bt']}) | "
                    f"GR avg={data['greedy_avg_score']} (n={data['feasible_gr']}) | "
                    f"BF avg={data['brute_force_avg_score']} (n={data['feasible_bf']})"
                )

        if options.get('expanded_catalog'):
            self.stdout.write("\n" + self.style.NOTICE("=" * 80))
            self.stdout.write(self.style.NOTICE("80-Product Expanded Catalog Benchmark (No DB Mutation)"))
            self.stdout.write(self.style.NOTICE("=" * 80))
            already_present = Product.objects.filter(sku='NV-LP01').exists()
            with transaction.atomic():
                if not already_present:
                    imp = import_csv_catalogue(Path('datasets/expanded'), dry_run=False)
                    if not imp['success']:
                        self.stdout.write(self.style.ERROR(f"Import failed: {imp['errors']}"))
                        transaction.set_rollback(True)
                        return
                ec_rep = run_expanded_catalog_benchmark_suite()
                if not already_present:
                    transaction.set_rollback(True)

            self.stdout.write(
                f"{'Scenario Name':<44} | {'Alg':<3} | {'Status':<19} | {'Cost (₹)':<8} | {'Nodes':<6} | {'Time(ms)'}"
            )
            self.stdout.write("-" * 102)
            for sc in ec_rep['scenarios']:
                bt = sc['bt']
                gr = sc['gr']
                self.stdout.write(
                    f"{sc['name'][:44]:<44} | BT  | {str(bt['status']):<19} | {bt['cost_inr']:<8} | {bt['nodes']:<6} | {bt['time_ms']}"
                )
                self.stdout.write(
                    f"{'':<44} | GR  | {str(gr['status']):<19} | {gr['cost_inr']:<8} | {gr['nodes']:<6} | {gr['time_ms']}"
                )
                self.stdout.write("-" * 102)
            self.stdout.write(
                f"Summary: BT feasible={ec_rep['bt_feasible']}/{ec_rep['scenario_count']} "
                f"(truncated={ec_rep['bt_truncated']}, nodes={ec_rep['bt_nodes_total']}, ms={ec_rep['bt_time_ms']}) | "
                f"GR feasible={ec_rep['gr_feasible']}/{ec_rep['scenario_count']} "
                f"(nodes={ec_rep['gr_nodes_total']}, ms={ec_rep['gr_time_ms']}) | "
                f"Constraint Violations={ec_rep['constraint_violations']}"
            )
            self.stdout.write("=== EXPANDED CATALOG STRATEGY METRICS ===")
            for strat, data in ec_rep['by_strategy'].items():
                self.stdout.write(f"• {strat:<16} [{data['unit']}]: BT avg={data['bt_avg']} (n={data['bt_n']}) | GR avg={data['gr_avg']} (n={data['gr_n']})")
