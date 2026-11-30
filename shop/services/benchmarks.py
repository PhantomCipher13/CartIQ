"""
CartIQ Advanced Optimization Benchmark Framework.

Compares Bounded Backtracking search vs. Greedy baseline across multiple
realistic customer shopping scenarios, constraint sets, and budget levels.

Includes explicit counterexample scenarios demonstrating where greedy
optimization fails to find a feasible solution that backtracking discovers.
"""

from typing import Dict, List, Any
import time
from shop.services.advanced_optimization import (
    optimize_goal_setup,
    GOAL_CODING,
    GOAL_GAMING,
    GOAL_HOME_OFFICE,
    GOAL_PHOTOGRAPHY,
    STRATEGY_MAX_SAVINGS,
    STRATEGY_BALANCED_VALUE,
    STRATEGY_MAX_SUITABILITY,
    SEARCH_ALGO_BACKTRACKING,
    SEARCH_ALGO_GREEDY,
)


BENCHMARK_SCENARIOS = [
    {
        'id': 'scenario_1_generous_coding',
        'name': 'Generous Budget Coding Setup',
        'goal': GOAL_CODING,
        'budget_paise': 8_000_000,  # ₹80,000
        'strategy': STRATEGY_BALANCED_VALUE,
        'locked_skus': ['L1'],
        'description': 'Adequate budget to explore full preferred/optional category coverage.',
    },
    {
        'id': 'scenario_2_tight_budget_squeeze',
        'name': 'Tight Budget Squeeze (Greedy Failure Case)',
        'goal': GOAL_HOME_OFFICE,  # Essentials: Laptops, Mice, Hubs
        'budget_paise': 5_250_000,  # ₹52,500
        'strategy': STRATEGY_MAX_SUITABILITY,
        'locked_skus': ['L1'],  # L1 costs ₹50,000. Remaining = ₹2,500
        'description': (
            'Demonstrates Greedy failure: L1 costs ₹50,000, remaining budget is ₹2,500. '
            'Greedy prioritizes higher local utility and picks M2 (₹3,000, over-budget) or M3 (₹2,200), '
            'leaving insufficient budget for essential Hub H1 (₹1,500). '
            'Backtracking discovers M1 (₹800) + H1 (₹1,500) = ₹2,300 <= ₹2,500, successfully fulfilling all essentials!'
        ),
    },
    {
        'id': 'scenario_3_max_savings_gaming',
        'name': 'Gaming Setup under Max Savings',
        'goal': GOAL_GAMING,
        'budget_paise': 6_500_000,  # ₹65,000
        'strategy': STRATEGY_MAX_SAVINGS,
        'locked_skus': ['L1'],
        'description': 'Tests cost minimization subject to gaming constraints.',
    },
    {
        'id': 'scenario_4_photography_balanced',
        'name': 'Photography Setup with High Storage',
        'goal': GOAL_PHOTOGRAPHY,  # Essentials: Laptops, Storage
        'budget_paise': 6_000_000,  # ₹60,000
        'strategy': STRATEGY_BALANCED_VALUE,
        'locked_skus': ['L1'],
        'description': 'Tests essential category routing with storage prioritization.',
    },
    {
        'id': 'scenario_5_impossible_budget',
        'name': 'Strict Infeasibility Boundary',
        'goal': GOAL_CODING,
        'budget_paise': 4_000_000,  # ₹40,000 (cheapest laptop is ₹50,000)
        'strategy': STRATEGY_BALANCED_VALUE,
        'locked_skus': [],
        'description': 'Verifies graceful rejection and explicit infeasibility reporting without crashing.',
    },
]


def run_benchmark_suite() -> Dict[str, Any]:
    """
    Execute all benchmark scenarios under both Backtracking and Greedy algorithms.
    Computes comparative metrics:
    - Feasibility rate
    - Constraint violations
    - Average objective score
    - Average cost
    - Execution time
    """
    results = {
        'timestamp': time.strftime('%Y-%m-%d %H:%M:%S'),
        'scenario_count': len(BENCHMARK_SCENARIOS),
        'scenarios': [],
        'summary': {
            'backtracking': {
                'feasible_count': 0,
                'total_time_ms': 0.0,
                'total_nodes': 0,
                'avg_objective_score': 0.0,
            },
            'greedy': {
                'feasible_count': 0,
                'total_time_ms': 0.0,
                'total_nodes': 0,
                'avg_objective_score': 0.0,
            },
        },
        'greedy_inferior_cases': [],
    }

    bt_scores = []
    greedy_scores = []

    for sc in BENCHMARK_SCENARIOS:
        # Run Backtracking
        bt_res = optimize_goal_setup(
            goal_key=sc['goal'],
            budget_paise=sc['budget_paise'],
            strategy=sc['strategy'],
            search_algorithm=SEARCH_ALGO_BACKTRACKING,
            locked_product_skus=sc['locked_skus'],
        )

        # Run Greedy
        gr_res = optimize_goal_setup(
            goal_key=sc['goal'],
            budget_paise=sc['budget_paise'],
            strategy=sc['strategy'],
            search_algorithm=SEARCH_ALGO_GREEDY,
            locked_product_skus=sc['locked_skus'],
        )

        sc_report = {
            'id': sc['id'],
            'name': sc['name'],
            'description': sc['description'],
            'budget_inr': sc['budget_paise'] // 100,
            'strategy': sc['strategy'],
            'backtracking': {
                'feasible': bt_res['feasible'],
                'item_count': bt_res.get('item_count', 0),
                'total_cost_inr': bt_res.get('total_cost_inr', 0),
                'objective_score': bt_res.get('objective_score', 0.0),
                'nodes_explored': bt_res.get('nodes_explored', 0),
                'execution_time_ms': bt_res.get('execution_time_ms', 0.0),
                'reason': bt_res.get('reason'),
            },
            'greedy': {
                'feasible': gr_res['feasible'],
                'item_count': gr_res.get('item_count', 0),
                'total_cost_inr': gr_res.get('total_cost_inr', 0),
                'objective_score': gr_res.get('objective_score', 0.0),
                'nodes_explored': gr_res.get('nodes_explored', 0),
                'execution_time_ms': gr_res.get('execution_time_ms', 0.0),
                'reason': gr_res.get('reason'),
            },
        }

        # Update summary stats
        if bt_res['feasible']:
            results['summary']['backtracking']['feasible_count'] += 1
            bt_scores.append(bt_res['objective_score'])
        results['summary']['backtracking']['total_time_ms'] += bt_res['execution_time_ms']
        results['summary']['backtracking']['total_nodes'] += bt_res.get('nodes_explored', 0)

        if gr_res['feasible']:
            results['summary']['greedy']['feasible_count'] += 1
            greedy_scores.append(gr_res['objective_score'])
        results['summary']['greedy']['total_time_ms'] += gr_res['execution_time_ms']
        results['summary']['greedy']['total_nodes'] += gr_res.get('nodes_explored', 0)

        # Check if Backtracking outperformed Greedy
        if bt_res['feasible'] and not gr_res['feasible']:
            results['greedy_inferior_cases'].append({
                'scenario_id': sc['id'],
                'name': sc['name'],
                'type': 'greedy_failed_feasibility',
                'detail': f"Backtracking found a valid combination of {bt_res['item_count']} items (₹{bt_res['total_cost_inr']:,}), while Greedy failed with '{gr_res.get('reason')}'."
            })
        elif bt_res['feasible'] and gr_res['feasible'] and bt_res['objective_score'] > gr_res['objective_score']:
            results['greedy_inferior_cases'].append({
                'scenario_id': sc['id'],
                'name': sc['name'],
                'type': 'greedy_suboptimal_score',
                'detail': f"Backtracking achieved score {bt_res['objective_score']} vs Greedy score {gr_res['objective_score']}."
            })

        results['scenarios'].append(sc_report)

    # Compute strategy-specific score metrics (never average across differing units!)
    results['summary']['strategy_metrics'] = {}
    for strat in [STRATEGY_BALANCED_VALUE, STRATEGY_MAX_SAVINGS, STRATEGY_MAX_SUITABILITY]:
        sc_strat = [sc for sc in results['scenarios'] if sc['strategy'] == strat]
        bt_sc = [s['backtracking']['objective_score'] for s in sc_strat if s['backtracking']['feasible']]
        gr_sc = [s['greedy']['objective_score'] for s in sc_strat if s['greedy']['feasible']]
        results['summary']['strategy_metrics'][strat] = {
            'scenario_count': len(sc_strat),
            'backtracking_avg_score': round(sum(bt_sc) / len(bt_sc), 2) if bt_sc else 0.0,
            'greedy_avg_score': round(sum(gr_sc) / len(gr_sc), 2) if gr_sc else 0.0,
            'unit': '0-100 Balanced Index' if strat == STRATEGY_BALANCED_VALUE else ('INR Savings (₹)' if strat == STRATEGY_MAX_SAVINGS else 'Utility Points'),
        }

    return results
