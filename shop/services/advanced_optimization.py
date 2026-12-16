"""
CartIQ Advanced Optimization Engine (V2 Innovation Extension).

Implements:
1. Goal-based setup optimization (Coding, Gaming, Home Office, Photography).
2. Multi-objective mathematical formulations (Max Savings, Balanced Value, Max Suitability).
3. Bounded Exhaustive / Branch-and-Bound Backtracking search with pruning.
4. Greedy baseline search for comparison.
5. Infeasibility analysis and transparent trade-off explanations.

Non-negotiable architectural requirements:
- Isolated from academic core: core cart recommendation & greedy cart repair remain intact.
- Deterministic tie-breaking across all strategies.
- Bounded search: node limit (10,000) and time limit (2.0s). Truncation is explicitly reported;
  never claim global optimality when search is truncated.
"""

from typing import Dict, List, Any, Optional, Tuple, Set
import time
from decimal import Decimal

from shop.models import Product, Category
from shop.services.compatibility import check_compatibility


# ─────────────────────────────────────────────────────────────────────────────
# Search Status Constants
# ─────────────────────────────────────────────────────────────────────────────

STATUS_EXACT_OPTIMAL = 'exact_optimal'
STATUS_TRUNCATED_FEASIBLE = 'truncated_feasible'
STATUS_TRUNCATED_INFEASIBLE = 'truncated_infeasible'
STATUS_PROVEN_INFEASIBLE = 'proven_infeasible'
STATUS_GREEDY_FAILURE = 'greedy_failure'
STATUS_GREEDY_FEASIBLE = 'greedy_feasible'

# Backward-compatibility alias
STATUS_INFEASIBLE = 'infeasible'
STATUS_OK = 'ok'


# ─────────────────────────────────────────────────────────────────────────────
# Goal Definitions & Pre-configured Profiles
# ─────────────────────────────────────────────────────────────────────────────

GOAL_CODING = 'coding'
GOAL_GAMING = 'gaming'
GOAL_HOME_OFFICE = 'home_office'
GOAL_PHOTOGRAPHY = 'photography'

GOAL_PROFILES = {
    GOAL_CODING: {
        'name': 'Software Engineering & Coding Setup',
        'description': 'Optimized for high-productivity coding, dual-display workflows, and reliable peripherals.',
        'essential_categories': ['laptops', 'mice'],
        'preferred_categories': ['hubs-adapters', 'storage'],
        'optional_categories': ['bags-cases', 'accessories', 'audio'],
        'min_specs': {'ports': ['USB-C']},
    },
    GOAL_GAMING: {
        'name': 'High-Performance Gaming & Media Setup',
        'description': 'High-refresh display, responsive pointing, high-bandwidth hubs, and fast charging.',
        'essential_categories': ['laptops', 'mice'],
        'preferred_categories': ['hubs-adapters', 'accessories'],
        'optional_categories': ['bags-cases', 'storage', 'audio'],
        'min_specs': {},
    },
    GOAL_HOME_OFFICE: {
        'name': 'Ergonomic Home Office Setup',
        'description': 'All-day comfort, multi-port docking, and protective carry for hybrid work.',
        'essential_categories': ['laptops', 'mice', 'hubs-adapters'],
        'preferred_categories': ['bags-cases'],
        'optional_categories': ['storage', 'accessories', 'audio'],
        'min_specs': {},
    },
    GOAL_PHOTOGRAPHY: {
        'name': 'Digital Media & Photography Setup',
        'description': 'Large high-speed external storage, card expansion, and protective field transport.',
        'essential_categories': ['laptops', 'storage'],
        'preferred_categories': ['hubs-adapters', 'bags-cases'],
        'optional_categories': ['mice', 'accessories', 'audio'],
        'min_specs': {},
    },
}

# Optimization Strategies
STRATEGY_MAX_SAVINGS = 'max_savings'
STRATEGY_BALANCED_VALUE = 'balanced_value'
STRATEGY_MAX_SUITABILITY = 'max_suitability'

SEARCH_ALGO_BACKTRACKING = 'backtracking'
SEARCH_ALGO_GREEDY = 'greedy'


# ─────────────────────────────────────────────────────────────────────────────
# Utility & Scoring Functions
# ─────────────────────────────────────────────────────────────────────────────

def calculate_product_utility(
    product: Product,
    category_importance: float,
    min_specs: Optional[Dict[str, Any]] = None,
) -> float:
    """
    Compute normalized product utility u(p) on a [0, 100] scale.

    Utility factors:
    - Base quality from customer rating: 20 * rating (0-100)
    - Spec compliance bonus: +10 if attributes satisfy preferred specs
    - Weighted by category importance (Essential = 1.0, Preferred = 0.7, Optional = 0.4)
    """
    base_rating_score = float(product.rating) * 20.0  # 0 to 100
    spec_bonus = 0.0

    if min_specs and product.attributes:
        p_attrs = product.attributes
        matched = True
        for k, v in min_specs.items():
            if k in p_attrs:
                val = p_attrs.get(k)
                if isinstance(v, list):
                    if isinstance(val, (list, tuple, set)):
                        if not any(item in val for item in v):
                            matched = False
                    elif str(val) not in v:
                        matched = False
                elif val != v:
                    matched = False
            else:
                matched = False
        if matched:
            spec_bonus = 10.0

    raw_utility = min(100.0, base_rating_score + spec_bonus)
    return raw_utility * category_importance


def evaluate_combination(
    selected_products: List[Product],
    budget_paise: int,
    strategy: str,
    essential_slugs: Set[str],
    preferred_slugs: Set[str],
    optional_slugs: Set[str],
    min_specs: Optional[Dict[str, Any]] = None,
) -> Tuple[float, int, float, bool]:
    """
    Evaluate a candidate product combination X.

    Returns:
        (objective_score, total_cost_paise, raw_utility, is_feasible)
    """
    total_cost = sum(p.price_paise for p in selected_products)
    if total_cost > budget_paise:
        return -1e9, total_cost, 0.0, False

    # Check essential category coverage
    covered_categories = {p.category.slug for p in selected_products}
    if not essential_slugs.issubset(covered_categories):
        return -1e9, total_cost, 0.0, False

    # Compute total utility U(X)
    total_utility = 0.0
    for p in selected_products:
        cat_slug = p.category.slug
        if cat_slug in essential_slugs:
            imp = 1.0
        elif cat_slug in preferred_slugs:
            imp = 0.7
        else:
            imp = 0.4
        total_utility += calculate_product_utility(p, imp, min_specs)

    # Calculate strategy-specific objective score
    if strategy == STRATEGY_MAX_SAVINGS:
        # Objective: Maximize monetary savings in INR
        # Score is directly the savings in INR, with total utility as a fractional secondary tie-breaker
        savings_paise = budget_paise - total_cost
        objective_score = float(savings_paise // 100) + (total_utility / 1000.0)

    elif strategy == STRATEGY_MAX_SUITABILITY:
        # Objective: Maximize total utility U(X)
        # Score is directly total utility points, with remaining budget ratio as a fractional secondary tie-breaker
        savings_ratio = (budget_paise - total_cost) / budget_paise if budget_paise > 0 else 0.0
        objective_score = float(total_utility) + (savings_ratio / 10.0)

    elif strategy == STRATEGY_BALANCED_VALUE:
        # Balanced Pareto scalarization: 60% utility, 40% budget preservation on a 0-100 index
        norm_utility = min(1.0, total_utility / 400.0)
        norm_savings = (budget_paise - total_cost) / budget_paise if budget_paise > 0 else 0.0
        objective_score = (0.60 * norm_utility + 0.40 * norm_savings) * 100.0

    else:
        objective_score = float(total_utility)

    return objective_score, total_cost, total_utility, True


# ─────────────────────────────────────────────────────────────────────────────
# Core Optimization Algorithms: Backtracking vs Greedy
# ─────────────────────────────────────────────────────────────────────────────

def _serialize_product(product: Product) -> Dict[str, Any]:
    """Serialize a Product model instance into a JSON-safe setup item dictionary."""
    return {
        'product_id': product.id,
        'sku': product.sku,
        'name': product.name,
        'category': product.category.name,
        'category_slug': product.category.slug,
        'price_paise': product.price_paise,
        'price_inr': product.price_paise // 100,
        'rating': float(product.rating),
        'role': product.role,
    }


def _infeasible_response(
    *,
    goal_name: str,
    reason: str,
    budget_paise: int,
    strategy: str,
    search_algorithm: str,
    start_time: float,
    products: Optional[List[Dict[str, Any]]] = None,
    total_cost_paise: int = 0,
    nodes_explored: int = 0,
    is_truncated: bool = False,
    search_status: str = STATUS_PROVEN_INFEASIBLE,
) -> Dict[str, Any]:
    """Construct a consistent JSON-serializable infeasibility response."""
    return {
        'status': search_status,
        'search_status': search_status,
        'feasible': False,
        'reason': reason,
        'products': products or [],
        'item_count': len(products) if products else 0,
        'total_cost_paise': total_cost_paise,
        'total_cost_inr': total_cost_paise // 100,
        'remaining_budget_paise': budget_paise - total_cost_paise,
        'remaining_budget_inr': (budget_paise - total_cost_paise) // 100,
        'budget_paise': budget_paise,
        'budget_inr': budget_paise // 100,
        'execution_time_ms': round((time.perf_counter() - start_time) * 1000, 2),
        'nodes_explored': nodes_explored,
        'is_truncated': is_truncated,
        'goal': goal_name,
        'strategy': strategy,
        'algorithm': search_algorithm,
    }


def optimize_goal_setup(
    goal_key: str,
    budget_paise: int,
    strategy: str = STRATEGY_BALANCED_VALUE,
    search_algorithm: str = SEARCH_ALGO_BACKTRACKING,
    locked_product_skus: Optional[List[str]] = None,
    node_limit: int = 10000,
    timeout_seconds: float = 2.0,
) -> Dict[str, Any]:
    """
    Solve goal-based setup optimization using either Bounded Backtracking or Greedy search.

    Parameters:
        goal_key: Key in GOAL_PROFILES (e.g., 'coding', 'gaming', 'home_office').
        budget_paise: Budget constraint in paise.
        strategy: 'max_savings' | 'balanced_value' | 'max_suitability'.
        search_algorithm: 'backtracking' | 'greedy'.
        locked_product_skus: SKUs of products user requires to be included.
        node_limit: Maximum search states to visit before bounding.
        timeout_seconds: Maximum wall-clock time in seconds.

    Returns:
        Structured result dictionary with chosen items, metrics, and explanation data.
    """
    start_time = time.perf_counter()
    profile = GOAL_PROFILES.get(goal_key, GOAL_PROFILES[GOAL_CODING])
    goal_name = profile['name']

    essential_slugs = set(profile['essential_categories'])
    preferred_slugs = set(profile['preferred_categories'])
    optional_slugs = set(profile['optional_categories'])
    min_specs = profile.get('min_specs', {})

    # 1. Candidate Filtering & Categorization
    all_target_categories = profile['essential_categories'] + profile['preferred_categories'] + profile['optional_categories']

    # Fetch active products in stock
    candidate_products = list(
        Product.objects.filter(
            category__slug__in=all_target_categories,
            active=True,
            stock__gte=1,
        ).select_related('category')
    )

    # Validate locked products strictly before search
    locked_products: List[Product] = []
    if locked_product_skus:
        unique_locked_skus = list(dict.fromkeys(str(s).strip() for s in locked_product_skus if str(s).strip()))
        locked_lookup = {
            p.sku: p
            for p in Product.objects.filter(sku__in=unique_locked_skus).select_related('category')
        }
        missing_or_unusable = []
        for sku in unique_locked_skus:
            prod = locked_lookup.get(sku)
            if not prod:
                missing_or_unusable.append(f"{sku} (not found)")
            elif not prod.active:
                missing_or_unusable.append(f"{sku} (inactive)")
            elif prod.stock < 1:
                missing_or_unusable.append(f"{sku} (out of stock)")
            elif prod.category.slug not in all_target_categories:
                missing_or_unusable.append(f"{sku} (unsupported category '{prod.category.slug}')")
            else:
                locked_products.append(prod)

        if missing_or_unusable:
            return _infeasible_response(
                goal_name=goal_name,
                reason=f"Locked product constraints cannot be satisfied: {', '.join(missing_or_unusable)}.",
                budget_paise=budget_paise,
                strategy=strategy,
                search_algorithm=search_algorithm,
                start_time=start_time,
                search_status=STATUS_PROVEN_INFEASIBLE,
            )

        locked_primaries = [p for p in locked_products if p.role == Product.ROLE_PRIMARY]
        if len(locked_primaries) > 1:
            return _infeasible_response(
                goal_name=goal_name,
                reason="Cannot lock multiple primary devices in a single setup.",
                budget_paise=budget_paise,
                strategy=strategy,
                search_algorithm=search_algorithm,
                start_time=start_time,
                products=[_serialize_product(p) for p in locked_products],
                total_cost_paise=sum(p.price_paise for p in locked_products),
                search_status=STATUS_PROVEN_INFEASIBLE,
            )

        seen_locked_cats: Set[str] = set()
        for p in locked_products:
            if p.category.slug in seen_locked_cats:
                return _infeasible_response(
                    goal_name=goal_name,
                    reason=f"Cannot lock multiple items from the same category ('{p.category.slug}').",
                    budget_paise=budget_paise,
                    strategy=strategy,
                    search_algorithm=search_algorithm,
                    start_time=start_time,
                    products=[_serialize_product(p) for p in locked_products],
                    total_cost_paise=sum(p.price_paise for p in locked_products),
                    search_status=STATUS_PROVEN_INFEASIBLE,
                )
            seen_locked_cats.add(p.category.slug)

        if len(locked_primaries) == 1:
            primary_locked = locked_primaries[0]
            for acc in locked_products:
                if acc.role == Product.ROLE_ACCESSORY:
                    is_compat, _, compat_reason = check_compatibility(primary_locked, acc)
                    if not is_compat:
                        return _infeasible_response(
                            goal_name=goal_name,
                            reason=f"Locked product conflict: {acc.sku} is incompatible with {primary_locked.sku} ({compat_reason}).",
                            budget_paise=budget_paise,
                            strategy=strategy,
                            search_algorithm=search_algorithm,
                            start_time=start_time,
                            products=[_serialize_product(p) for p in locked_products],
                            total_cost_paise=sum(p.price_paise for p in locked_products),
                            search_status=STATUS_PROVEN_INFEASIBLE,
                        )

    locked_cost = sum(p.price_paise for p in locked_products)
    if locked_cost > budget_paise:
        return _infeasible_response(
            goal_name=goal_name,
            reason=f"Locked products alone (₹{locked_cost // 100:,}) exceed the maximum budget (₹{budget_paise // 100:,}).",
            budget_paise=budget_paise,
            strategy=strategy,
            search_algorithm=search_algorithm,
            start_time=start_time,
            products=[_serialize_product(p) for p in locked_products],
            total_cost_paise=locked_cost,
            search_status=STATUS_PROVEN_INFEASIBLE,
        )

    # Group candidates by category slug (excluding already locked categories)
    locked_categories = {p.category.slug for p in locked_products}
    locked_ids = {p.id for p in locked_products}
    pools_by_category: Dict[str, List[Product]] = {}

    for cat_slug in all_target_categories:
        if cat_slug in locked_categories:
            continue
        items = [p for p in candidate_products if p.category.slug == cat_slug and p.id not in locked_ids]
        if items:
            # Sort candidates by price ascending (cheaper first helps pruning)
            items.sort(key=lambda x: (x.price_paise, -float(x.rating), x.sku))
            pools_by_category[cat_slug] = items

    # Verify essential categories have candidates
    missing_essential = [slug for slug in essential_slugs if slug not in locked_categories and slug not in pools_by_category]
    if missing_essential:
        return _infeasible_response(
            goal_name=goal_name,
            reason=f"No in-stock candidates available for essential categories: {', '.join(missing_essential)}.",
            budget_paise=budget_paise,
            strategy=strategy,
            search_algorithm=search_algorithm,
            start_time=start_time,
            search_status=STATUS_PROVEN_INFEASIBLE,
        )

    # 2. Execute Chosen Search Algorithm
    if search_algorithm == SEARCH_ALGO_GREEDY:
        result = _solve_greedy(
            locked_products=locked_products,
            pools_by_category=pools_by_category,
            essential_slugs=essential_slugs,
            preferred_slugs=preferred_slugs,
            optional_slugs=optional_slugs,
            budget_paise=budget_paise,
            strategy=strategy,
            min_specs=min_specs,
            start_time=start_time,
        )
    else:
        result = _solve_backtracking(
            locked_products=locked_products,
            pools_by_category=pools_by_category,
            essential_slugs=essential_slugs,
            preferred_slugs=preferred_slugs,
            optional_slugs=optional_slugs,
            budget_paise=budget_paise,
            strategy=strategy,
            min_specs=min_specs,
            node_limit=node_limit,
            timeout_seconds=timeout_seconds,
            start_time=start_time,
        )

    result['goal'] = profile['name']
    result['strategy'] = strategy
    result['algorithm'] = search_algorithm
    result['budget_paise'] = budget_paise
    result['budget_inr'] = budget_paise // 100
    return result


# ─────────────────────────────────────────────────────────────────────────────
# Search Algorithm 1: Bounded Backtracking with Constraint Pruning
# ─────────────────────────────────────────────────────────────────────────────

def _solve_backtracking(
    locked_products: List[Product],
    pools_by_category: Dict[str, List[Product]],
    essential_slugs: Set[str],
    preferred_slugs: Set[str],
    optional_slugs: Set[str],
    budget_paise: int,
    strategy: str,
    min_specs: Dict[str, Any],
    node_limit: int,
    timeout_seconds: float,
    start_time: float,
) -> Dict[str, Any]:
    """
    Branch-and-bound backtracking search across ordered category pools.
    """
    # Ordered category evaluation sequence: Essential first, then Preferred, then Optional
    category_order = (
        [c for c in pools_by_category if c in essential_slugs] +
        [c for c in pools_by_category if c in preferred_slugs] +
        [c for c in pools_by_category if c in optional_slugs]
    )

    best_score = -1e9
    best_combination: Optional[List[Product]] = None
    best_cost = 0
    best_utility = 0.0

    nodes_explored = 0
    is_truncated = False

    # Pre-calculate minimum possible costs for remaining categories to prune early
    min_cost_by_category = {slug: min(p.price_paise for p in pools_by_category[slug]) for slug in category_order}

    def can_add_product(current_items: List[Product], candidate: Product) -> bool:
        """Verify candidate is compatible with all selected items (especially primary device)."""
        # Primary check
        primary = next((p for p in current_items if p.role == Product.ROLE_PRIMARY), None)
        if candidate.role == Product.ROLE_PRIMARY and primary is not None:
            return False  # Only 1 primary allowed per setup

        if primary:
            if candidate.role == Product.ROLE_ACCESSORY:
                is_compat, _, _ = check_compatibility(primary, candidate)
                if not is_compat:
                    return False
        else:
            if candidate.role == Product.ROLE_PRIMARY:
                # Check compatibility with already chosen accessories
                for item in current_items:
                    if item.role == Product.ROLE_ACCESSORY:
                        is_compat, _, _ = check_compatibility(candidate, item)
                        if not is_compat:
                            return False
        return True

    def backtrack(cat_index: int, current_items: List[Product], current_cost: int):
        nonlocal best_score, best_combination, best_cost, best_utility, nodes_explored, is_truncated

        nodes_explored += 1
        if nodes_explored >= node_limit or (time.perf_counter() - start_time) >= timeout_seconds:
            is_truncated = True
            return

        # Prune 1: Cost already exceeds budget
        if current_cost > budget_paise:
            return

        # Prune 2: Calculate remaining uncovered essential categories
        covered_slugs = {p.category.slug for p in current_items}
        uncovered_essentials = essential_slugs - covered_slugs

        # Remaining categories available in future search steps (from cat_index to end)
        future_categories = set(category_order[cat_index:])

        # If any essential category is neither currently covered nor available in future slots, prune!
        if not uncovered_essentials.issubset(future_categories):
            return

        # Prune if minimum possible cost to fulfill remaining essential categories exceeds budget
        min_remaining_essential_cost = sum(
            min_cost_by_category[c] for c in uncovered_essentials
        )
        if current_cost + min_remaining_essential_cost > budget_paise:
            return

        # If all categories visited, evaluate combination
        if cat_index == len(category_order):
            score, cost, utility, feasible = evaluate_combination(
                current_items, budget_paise, strategy, essential_slugs, preferred_slugs, optional_slugs, min_specs
            )
            if feasible:
                # Deterministic comparison: higher score wins, then cheaper cost, then stable SKUs
                curr_skus = ",".join(sorted(p.sku for p in current_items))
                best_skus = ",".join(sorted(p.sku for p in best_combination)) if best_combination else ""

                if (score > best_score or
                    (score == best_score and cost < best_cost) or
                    (score == best_score and cost == best_cost and curr_skus < best_skus)):
                    best_score = score
                    best_combination = list(current_items)
                    best_cost = cost
                    best_utility = utility
            return

        current_category = category_order[cat_index]
        is_essential = current_category in essential_slugs

        # Branch 1: Try selecting a product from this category
        for candidate in pools_by_category[current_category]:
            if current_cost + candidate.price_paise > budget_paise:
                continue  # Exceeds budget

            if not can_add_product(current_items, candidate):
                continue  # Incompatible

            current_items.append(candidate)
            backtrack(cat_index + 1, current_items, current_cost + candidate.price_paise)
            current_items.pop()

            if is_truncated:
                return

        # Branch 2: Skip this category (ONLY allowed if NOT essential!)
        if not is_essential:
            backtrack(cat_index + 1, current_items, current_cost)

    # Initialize with locked products
    initial_items = list(locked_products)
    initial_cost = sum(p.price_paise for p in initial_items)

    backtrack(0, initial_items, initial_cost)

    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

    if not best_combination:
        if is_truncated:
            search_status = STATUS_TRUNCATED_INFEASIBLE
            reason = 'Search reached safety limits (node limit / timeout) before finding a feasible combination. Problem is not proven infeasible.'
        else:
            search_status = STATUS_PROVEN_INFEASIBLE
            reason = 'Exhaustive search proved no combination of products can satisfy all essential categories and constraints within the budget limit.'

        return {
            'status': search_status,
            'search_status': search_status,
            'feasible': False,
            'reason': reason,
            'products': [],
            'total_cost_paise': 0,
            'total_cost_inr': 0,
            'execution_time_ms': elapsed_ms,
            'nodes_explored': nodes_explored,
            'is_truncated': is_truncated,
        }

    search_status = STATUS_TRUNCATED_FEASIBLE if is_truncated else STATUS_EXACT_OPTIMAL

    # Format output items and trade-offs
    formatted_items = [_serialize_product(p) for p in best_combination]

    covered = {p.category.slug for p in best_combination}
    uncovered_preferred = [s for s in preferred_slugs if s not in covered]
    uncovered_optional = [s for s in optional_slugs if s not in covered]

    explanation = _generate_setup_explanation(
        best_combination, best_cost, budget_paise, strategy, uncovered_preferred, uncovered_optional, is_truncated
    )

    remaining_paise = budget_paise - best_cost
    return {
        'status': search_status,
        'search_status': search_status,
        'feasible': True,
        'products': formatted_items,
        'item_count': len(formatted_items),
        'total_cost_paise': best_cost,
        'total_cost_inr': best_cost // 100,
        'remaining_budget_paise': remaining_paise,
        'remaining_budget_inr': remaining_paise // 100,
        'savings_paise': remaining_paise,
        'savings_inr': remaining_paise // 100,
        'objective_score': round(best_score, 2),
        'total_utility': round(best_utility, 2),
        'nodes_explored': nodes_explored,
        'is_truncated': is_truncated,
        'execution_time_ms': elapsed_ms,
        'explanation': explanation,
        'covered_categories': list(covered),
        'uncovered_categories': uncovered_preferred + uncovered_optional,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Search Algorithm 2: Greedy Baseline Search
# ─────────────────────────────────────────────────────────────────────────────

def _solve_greedy(
    locked_products: List[Product],
    pools_by_category: Dict[str, List[Product]],
    essential_slugs: Set[str],
    preferred_slugs: Set[str],
    optional_slugs: Set[str],
    budget_paise: int,
    strategy: str,
    min_specs: Dict[str, Any],
    start_time: float,
) -> Dict[str, Any]:
    """
    Greedy heuristic: Selects locally best item category-by-category.
    Fast ($O(\\sum |C_i|)$) but subject to getting trapped in sub-optimal states.
    """
    selected_items = list(locked_products)
    current_cost = sum(p.price_paise for p in selected_items)
    covered_categories = {p.category.slug for p in selected_items}
    nodes_explored = 0

    # Process in strict priority: Essential first, then Preferred, then Optional
    category_order = (
        [c for c in pools_by_category if c in essential_slugs] +
        [c for c in pools_by_category if c in preferred_slugs] +
        [c for c in pools_by_category if c in optional_slugs]
    )

    for cat_slug in category_order:
        if cat_slug in covered_categories:
            continue

        is_essential = cat_slug in essential_slugs
        candidates = pools_by_category[cat_slug]

        # Score all eligible candidates locally
        best_candidate = None
        best_local_score = -1e9

        for cand in candidates:
            nodes_explored += 1
            if current_cost + cand.price_paise > budget_paise:
                continue

            # Compatibility check (symmetric: primary->acc AND cand primary vs existing locked accessories)
            primary = next((p for p in selected_items if p.role == Product.ROLE_PRIMARY), None)
            if cand.role == Product.ROLE_PRIMARY:
                if primary is not None:
                    continue
                compat_ok = True
                for item in selected_items:
                    if item.role == Product.ROLE_ACCESSORY:
                        is_compat, _, _ = check_compatibility(cand, item)
                        if not is_compat:
                            compat_ok = False
                            break
                if not compat_ok:
                    continue
            elif primary and cand.role == Product.ROLE_ACCESSORY:
                is_compat, _, _ = check_compatibility(primary, cand)
                if not is_compat:
                    continue

            # Local score heuristic
            imp = 1.0 if is_essential else (0.7 if cat_slug in preferred_slugs else 0.4)
            u = calculate_product_utility(cand, imp, min_specs)

            if strategy == STRATEGY_MAX_SAVINGS:
                local_score = float(budget_paise - (current_cost + cand.price_paise)) + u
            elif strategy == STRATEGY_MAX_SUITABILITY:
                local_score = u * 1000.0 - (cand.price_paise / 1000.0)
            else:  # balanced
                local_score = u + (budget_paise - cand.price_paise) / 10000.0

            if (
                local_score > best_local_score
                or (
                    local_score == best_local_score
                    and best_candidate is not None
                    and (cand.price_paise, cand.sku) < (best_candidate.price_paise, best_candidate.sku)
                )
            ):
                best_local_score = local_score
                best_candidate = cand

        if best_candidate:
            selected_items.append(best_candidate)
            current_cost += best_candidate.price_paise
            covered_categories.add(cat_slug)
        elif is_essential:
            # Greedy could not fulfill an essential category -> Infeasible!
            elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
            return {
                'status': STATUS_GREEDY_FAILURE,
                'search_status': STATUS_GREEDY_FAILURE,
                'feasible': False,
                'reason': f"Greedy search failed to satisfy essential category '{cat_slug}' within remaining budget.",
                'products': [],
                'total_cost_paise': current_cost,
                'total_cost_inr': current_cost // 100,
                'execution_time_ms': elapsed_ms,
                'nodes_explored': nodes_explored,
                'is_truncated': False,
            }

    # Evaluate final greedy combination
    score, cost, utility, feasible = evaluate_combination(
        selected_items, budget_paise, strategy, essential_slugs, preferred_slugs, optional_slugs, min_specs
    )
    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)

    if not feasible:
        return {
            'status': STATUS_GREEDY_FAILURE,
            'search_status': STATUS_GREEDY_FAILURE,
            'feasible': False,
            'reason': 'Greedy solution violated budget or essential category coverage.',
            'products': [],
            'total_cost_paise': cost,
            'total_cost_inr': cost // 100,
            'execution_time_ms': elapsed_ms,
            'nodes_explored': nodes_explored,
            'is_truncated': False,
        }

    formatted_items = [_serialize_product(p) for p in selected_items]

    covered = {p.category.slug for p in selected_items}
    uncovered_preferred = [s for s in preferred_slugs if s not in covered]
    uncovered_optional = [s for s in optional_slugs if s not in covered]

    explanation = _generate_setup_explanation(
        selected_items, cost, budget_paise, strategy, uncovered_preferred, uncovered_optional, False
    )

    remaining_paise = budget_paise - cost
    return {
        'status': STATUS_GREEDY_FEASIBLE,
        'search_status': STATUS_GREEDY_FEASIBLE,
        'feasible': True,
        'products': formatted_items,
        'item_count': len(formatted_items),
        'total_cost_paise': cost,
        'total_cost_inr': cost // 100,
        'remaining_budget_paise': remaining_paise,
        'remaining_budget_inr': remaining_paise // 100,
        'savings_paise': remaining_paise,
        'savings_inr': remaining_paise // 100,
        'objective_score': round(score, 2),
        'total_utility': round(utility, 2),
        'nodes_explored': nodes_explored,
        'is_truncated': False,
        'execution_time_ms': elapsed_ms,
        'explanation': explanation,
        'covered_categories': list(covered),
        'uncovered_categories': uncovered_preferred + uncovered_optional,
    }


def _generate_setup_explanation(
    items: List[Product],
    total_cost_paise: int,
    budget_paise: int,
    strategy: str,
    uncovered_preferred: List[str],
    uncovered_optional: List[str],
    is_truncated: bool,
) -> Dict[str, Any]:
    """Generate explainable trade-off information for the user."""
    remaining_inr = (budget_paise - total_cost_paise) // 100
    strat_text = {
        STRATEGY_MAX_SAVINGS: "minimized total monetary expenditure while satisfying all essential requirements",
        STRATEGY_MAX_SUITABILITY: "maximized cumulative product performance and customer ratings within budget",
        STRATEGY_BALANCED_VALUE: "optimized the trade-off between premium quality and preserving budget margin",
    }.get(strategy, "balanced trade-offs")

    notes = [
        f"This combination {strat_text}, keeping ₹{remaining_inr:,} of your budget unspent.",
        f"Selected {len(items)} items across distinct categories with verified hardware compatibility.",
    ]

    if uncovered_preferred:
        notes.append(f"Preferred categories omitted to stay within budget: {', '.join(uncovered_preferred)}.")

    if is_truncated:
        notes.append("Search exploration reached the bounded threshold (10,000 nodes). Solution is feasible, but global optimality is not mathematically guaranteed.")

    return {
        'summary': " ".join(notes),
        'strategy_applied': strategy,
        'remaining_budget_inr': remaining_inr,
        'savings_inr': remaining_inr,
        'omitted_preferred': uncovered_preferred,
        'omitted_optional': uncovered_optional,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Verification Helper: Independent Brute-Force Reference Solver
# ─────────────────────────────────────────────────────────────────────────────

def _solve_brute_force_reference(
    locked_products: List[Product],
    pools_by_category: Dict[str, List[Product]],
    essential_slugs: Set[str],
    preferred_slugs: Set[str],
    optional_slugs: Set[str],
    budget_paise: int,
    strategy: str,
    min_specs: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Independent, unpruned brute-force reference implementation.
    Generates the full Cartesian product of category candidate selections.
    Used in regression tests to mathematically verify the optimality of Bounded Backtracking.
    """
    import itertools

    if min_specs is None:
        min_specs = {}

    category_list = list(pools_by_category.keys())
    choice_lists = []
    for cat in category_list:
        items = list(pools_by_category[cat])
        if cat not in essential_slugs:
            # Non-essential categories can be omitted (None candidate)
            choice_lists.append(items + [None])
        else:
            choice_lists.append(items)

    best_score = -1e9
    best_combination: Optional[List[Product]] = None
    best_cost = 0
    best_utility = 0.0

    for combo in itertools.product(*choice_lists):
        selected = [p for p in combo if p is not None] + list(locked_products)

        # Enforce maximum 1 primary product per setup
        primary = next((p for p in selected if p.role == Product.ROLE_PRIMARY), None)
        has_multiple_primaries = sum(1 for p in selected if p.role == Product.ROLE_PRIMARY) > 1
        if has_multiple_primaries:
            continue

        if primary:
            compat_ok = True
            for acc in selected:
                if acc.role == Product.ROLE_ACCESSORY:
                    is_c, _, _ = check_compatibility(primary, acc)
                    if not is_c:
                        compat_ok = False
                        break
            if not compat_ok:
                continue

        score, cost, utility, feasible = evaluate_combination(
            selected, budget_paise, strategy, essential_slugs, preferred_slugs, optional_slugs, min_specs
        )
        if feasible:
            curr_skus = ",".join(sorted(p.sku for p in selected))
            best_skus = ",".join(sorted(p.sku for p in best_combination)) if best_combination else ""

            if (score > best_score or
                (score == best_score and cost < best_cost) or
                (score == best_score and cost == best_cost and curr_skus < best_skus)):
                best_score = score
                best_combination = list(selected)
                best_cost = cost
                best_utility = utility

    if not best_combination:
        return {
            'status': STATUS_PROVEN_INFEASIBLE,
            'search_status': STATUS_PROVEN_INFEASIBLE,
            'feasible': False,
            'products': [],
            'total_cost_paise': 0,
            'objective_score': -1e9,
        }

    return {
        'status': STATUS_EXACT_OPTIMAL,
        'search_status': STATUS_EXACT_OPTIMAL,
        'feasible': True,
        'products': best_combination,
        'total_cost_paise': best_cost,
        'objective_score': round(best_score, 2),
        'total_utility': round(best_utility, 2),
    }
