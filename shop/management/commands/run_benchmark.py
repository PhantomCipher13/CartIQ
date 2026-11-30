"""
Management command to run the reproducible optimization benchmark framework.

Usage:
    .venv\\Scripts\\python.exe manage.py run_benchmark
"""

from django.core.management.base import BaseCommand
from shop.services.benchmarks import run_benchmark_suite


class Command(BaseCommand):
    help = 'Run reproducible benchmarks comparing Bounded Backtracking vs Greedy optimization.'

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
