"""
CartIQ Advanced Optimization Benchmark Framework.

Compares Bounded Backtracking search vs. Greedy baseline across multiple
realistic customer shopping scenarios, constraint sets, and budget levels.

Includes explicit counterexample scenarios demonstrating where greedy
optimization fails to find a feasible solution that backtracking discovers.
"""

from typing import Dict, List, Any
import random
import time
from shop.models import Product
from shop.services.advanced_optimization import (
    optimize_goal_setup,
    _solve_backtracking,
    _solve_greedy,
    _solve_brute_force_reference,
    GOAL_CODING,
    GOAL_GAMING,
    GOAL_HOME_OFFICE,
    GOAL_PHOTOGRAPHY,
    STRATEGY_MAX_SAVINGS,
    STRATEGY_BALANCED_VALUE,
    STRATEGY_MAX_SUITABILITY,
    SEARCH_ALGO_BACKTRACKING,
    SEARCH_ALGO_GREEDY,
    STATUS_EXACT_OPTIMAL,
    STATUS_TRUNCATED_FEASIBLE,
    STATUS_TRUNCATED_INFEASIBLE,
    STATUS_PROVEN_INFEASIBLE,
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
            'unit': '0-100 Balanced Index' if strat == STRATEGY_BALANCED_VALUE else ('INR Remaining Budget (₹)' if strat == STRATEGY_MAX_SAVINGS else 'Utility Points'),
        }

    return results


def run_expanded_benchmark_suite(num_scenarios: int = 100, seed_base: int = 1000) -> Dict[str, Any]:
    """
    Reproducible expanded benchmark over seeded randomized catalogue subsets,
    comparing Bounded Backtracking and Greedy against an independent brute-force reference.
    Reports strategy metrics strictly separated by unit (no cross-unit score averaging).
    """
    all_active = list(Product.objects.filter(active=True, stock__gte=1).select_related('category'))
    by_cat: Dict[str, List[Product]] = {}
    for prod in all_active:
        by_cat.setdefault(prod.category.slug, []).append(prod)

    if 'laptops' not in by_cat or len(by_cat) < 2:
        return {
            'scenario_count': 0,
            'error': 'Insufficient seeded catalogue categories (need laptops + accessories). Run seed_demo first.',
        }

    cat_slugs = sorted(by_cat.keys())
    all_strategies = [STRATEGY_BALANCED_VALUE, STRATEGY_MAX_SAVINGS, STRATEGY_MAX_SUITABILITY]

    bt_feasible = 0
    gr_feasible = 0
    bf_feasible = 0
    exact_matches = 0
    exact_infeasible_matches = 0
    truncated_count = 0
    mismatches = 0
    greedy_failed_where_feasible = 0
    greedy_suboptimal = 0
    bt_total_ms = 0.0
    gr_total_ms = 0.0
    bf_total_ms = 0.0
    bt_total_nodes = 0
    gr_total_nodes = 0

    strategy_buckets: Dict[str, Dict[str, List[float]]] = {
        s: {'bt': [], 'gr': [], 'bf': []} for s in all_strategies
    }
    counterexamples: List[Dict[str, Any]] = []

    for offset in range(num_scenarios):
        rng = random.Random(seed_base + offset)
        n_cats = rng.randint(2, min(5, len(cat_slugs)))
        chosen = rng.sample(cat_slugs, n_cats)
        if 'laptops' not in chosen:
            chosen[0] = 'laptops'
        rng.shuffle(chosen)

        pools: Dict[str, List[Product]] = {}
        for slug in chosen:
            cat_prods = sorted(by_cat[slug], key=lambda p: p.sku)
            k = rng.randint(1, len(cat_prods))
            pools[slug] = rng.sample(cat_prods, k)

        essential = {'laptops'}
        others = [c for c in chosen if c != 'laptops']
        for c in others:
            if rng.random() < 0.45:
                essential.add(c)
        preferred = {c for c in others if c not in essential and rng.random() < 0.5}
        optional = {c for c in others if c not in essential and c not in preferred}
        strategy = rng.choice(all_strategies)

        min_ess = sum(min(p.price_paise for p in pools[c]) for c in essential)
        if offset % 12 == 0:
            budget = min_ess  # Exact minimum boundary
        elif offset % 12 == 6:
            budget = max(100, min_ess - 1)  # 1 paise below feasible boundary
        else:
            budget = max(100, int(min_ess * rng.uniform(0.92, 1.45)))

        t0 = time.perf_counter()
        bt = _solve_backtracking([], pools, essential, preferred, optional, budget, strategy, {}, 10000, 2.0, t0)
        bt_total_ms += bt.get('execution_time_ms', 0.0)
        bt_total_nodes += bt.get('nodes_explored', 0)

        t1 = time.perf_counter()
        gr = _solve_greedy([], pools, essential, preferred, optional, budget, strategy, {}, t1)
        gr_total_ms += gr.get('execution_time_ms', 0.0)
        gr_total_nodes += gr.get('nodes_explored', 0)

        t2 = time.perf_counter()
        bf = _solve_brute_force_reference([], pools, essential, preferred, optional, budget, strategy, {})
        bf_total_ms += round((time.perf_counter() - t2) * 1000, 2)

        if bt['feasible']:
            bt_feasible += 1
            strategy_buckets[strategy]['bt'].append(bt['objective_score'])
        if gr['feasible']:
            gr_feasible += 1
            strategy_buckets[strategy]['gr'].append(gr['objective_score'])
        if bf['feasible']:
            bf_feasible += 1
            strategy_buckets[strategy]['bf'].append(bf['objective_score'])

        if bt.get('is_truncated'):
            truncated_count += 1
            continue

        if bt['feasible'] != bf['feasible']:
            mismatches += 1
        elif bt['feasible']:
            bt_skus = frozenset(p['sku'] for p in bt['products'])
            bf_skus = frozenset(p.sku for p in bf['products'])
            if bt_skus == bf_skus and bt['total_cost_paise'] == bf['total_cost_paise']:
                exact_matches += 1
            else:
                mismatches += 1
        else:
            exact_infeasible_matches += 1

        if bf['feasible'] and not gr['feasible']:
            greedy_failed_where_feasible += 1
            if len(counterexamples) < 5:
                counterexamples.append({
                    'seed': seed_base + offset,
                    'strategy': strategy,
                    'budget_inr': budget // 100,
                    'bt_cost_inr': bt.get('total_cost_inr', 0),
                    'reason': gr.get('reason'),
                })
        elif bf['feasible'] and gr['feasible'] and (
            gr['objective_score'] < bf['objective_score'] - 0.01
            or (abs(gr['objective_score'] - bf['objective_score']) <= 0.01 and gr['total_cost_paise'] > bf['total_cost_paise'])
        ):
            greedy_suboptimal += 1

    strategy_summary = {}
    for strat, b in strategy_buckets.items():
        strategy_summary[strat] = {
            'feasible_bt': len(b['bt']),
            'feasible_gr': len(b['gr']),
            'feasible_bf': len(b['bf']),
            'backtracking_avg_score': round(sum(b['bt']) / len(b['bt']), 2) if b['bt'] else 0.0,
            'greedy_avg_score': round(sum(b['gr']) / len(b['gr']), 2) if b['gr'] else 0.0,
            'brute_force_avg_score': round(sum(b['bf']) / len(b['bf']), 2) if b['bf'] else 0.0,
            'unit': '0-100 Balanced Index' if strat == STRATEGY_BALANCED_VALUE else ('INR Remaining Budget (₹)' if strat == STRATEGY_MAX_SAVINGS else 'Utility Points'),
        }

    return {
        'scenario_count': num_scenarios,
        'seed_range': f'{seed_base}..{seed_base + num_scenarios - 1}',
        'feasibility': {
            'brute_force_exact': bf_feasible,
            'backtracking': bt_feasible,
            'greedy': gr_feasible,
        },
        'optimality_verification': {
            'untruncated_feasible_matches': exact_matches,
            'untruncated_infeasible_matches': exact_infeasible_matches,
            'truncated_count': truncated_count,
            'mismatches': mismatches,
        },
        'greedy_limitations': {
            'failed_feasible_scenarios': greedy_failed_where_feasible,
            'suboptimal_feasible_scenarios': greedy_suboptimal,
            'sample_counterexamples': counterexamples,
        },
        'performance': {
            'backtracking_total_ms': round(bt_total_ms, 2),
            'backtracking_total_nodes': bt_total_nodes,
            'greedy_total_ms': round(gr_total_ms, 2),
            'greedy_total_nodes': gr_total_nodes,
            'brute_force_total_ms': round(bf_total_ms, 2),
        },
        'strategy_metrics': strategy_summary,
    }
