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

from dataclasses import dataclass
from typing import Dict, List, Any, Optional, Tuple, Set
import time
from decimal import Decimal

from shop.models import Product, Category
from shop.services.compatibility import check_compatibility, RequestCompatibilityChecker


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


def _compute_strategy_score(
    strategy: str,
    budget_paise: int,
    total_cost: int,
    total_utility: float,
) -> float:
    """Shared deterministic objective calculation across evaluators and B&B search."""
    if strategy == STRATEGY_MAX_SAVINGS:
        savings_paise = budget_paise - total_cost
        return float(savings_paise // 100) + (total_utility / 1000.0)

    if strategy == STRATEGY_MAX_SUITABILITY:
        savings_ratio = (budget_paise - total_cost) / budget_paise if budget_paise > 0 else 0.0
        return float(total_utility) + (savings_ratio / 10.0)

    if strategy == STRATEGY_BALANCED_VALUE:
        norm_utility = min(1.0, total_utility / 400.0)
        norm_savings = (budget_paise - total_cost) / budget_paise if budget_paise > 0 else 0.0
        return (0.60 * norm_utility + 0.40 * norm_savings) * 100.0

    return float(total_utility)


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

    objective_score = _compute_strategy_score(strategy, budget_paise, total_cost, total_utility)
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

    # Fetch active products in stock (single bulk query)
    candidate_products = list(
        Product.objects.filter(
            category__slug__in=all_target_categories,
            active=True,
            stock__gte=1,
        ).select_related('category')
    )
    cand_by_sku = {p.sku: p for p in candidate_products}

    # Validate locked products strictly before search (reuse bulk fetch for active items)
    locked_products: List[Product] = []
    extra_locked_lookup: Dict[str, Product] = {}
    if locked_product_skus:
        unique_locked_skus = list(dict.fromkeys(str(s).strip() for s in locked_product_skus if str(s).strip()))
        missing_from_candidates = [sku for sku in unique_locked_skus if sku not in cand_by_sku]
        if missing_from_candidates:
            extra_locked_lookup = {
                p.sku: p
                for p in Product.objects.filter(sku__in=missing_from_candidates).select_related('category')
            }
        missing_or_unusable = []
        for sku in unique_locked_skus:
            prod = cand_by_sku.get(sku) or extra_locked_lookup.get(sku)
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

    compat_checker = RequestCompatibilityChecker(candidate_products + locked_products)

    if locked_products and len(locked_primaries) == 1:
        primary_locked = locked_primaries[0]
        for acc in locked_products:
            if acc.role == Product.ROLE_ACCESSORY:
                is_compat, _, compat_reason = compat_checker.check(primary_locked, acc)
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
            compat_checker=compat_checker,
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
            compat_checker=compat_checker,
        )

    result['goal'] = profile['name']
    result['strategy'] = strategy
    result['algorithm'] = search_algorithm
    result['budget_paise'] = budget_paise
    result['budget_inr'] = budget_paise // 100
    return result


# ─────────────────────────────────────────────────────────────────────────────
# Search Algorithm 1: Bounded Backtracking with Constraint & B&B Pruning
# ─────────────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class _CandidateEntry:
    product: Product
    pk: Optional[int]
    sku: str
    cat_slug: str
    is_primary: bool
    is_accessory: bool
    price_paise: int
    utility: float


def _ensure_compat_checker(
    locked_products: List[Product],
    pools_by_category: Dict[str, List[Product]],
    compat_checker: Optional[RequestCompatibilityChecker],
) -> RequestCompatibilityChecker:
    if compat_checker is not None:
        return compat_checker
    all_prods = list(locked_products)
    for items in pools_by_category.values():
        all_prods.extend(items)
    return RequestCompatibilityChecker(all_prods)


def _strategy_sort_key(entry: _CandidateEntry, strategy: str, budget_paise: int):
    if strategy == STRATEGY_MAX_SAVINGS:
        return (entry.price_paise, -entry.utility, entry.sku)
    if strategy == STRATEGY_MAX_SUITABILITY:
        return (-entry.utility, entry.price_paise, entry.sku)
    if strategy == STRATEGY_BALANCED_VALUE:
        denom = max(1, budget_paise)
        marginal = 0.60 * (entry.utility / 400.0) - 0.40 * (entry.price_paise / denom)
        return (-marginal, entry.price_paise, entry.sku)
    return (entry.price_paise, -entry.utility, entry.sku)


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
    compat_checker: Optional[RequestCompatibilityChecker] = None,
) -> Dict[str, Any]:
    """
    Branch-and-bound backtracking search with request-scoped compatibility
    preloading, precomputed candidate utilities, primary-first category
    ordering, and mathematically sound objective upper-bound pruning.
    """
    checker = _ensure_compat_checker(locked_products, pools_by_category, compat_checker)

    def _importance_for(slug: str) -> float:
        if slug in essential_slugs:
            return 1.0
        if slug in preferred_slugs:
            return 0.7
        return 0.4

    locked_entries = [
        _CandidateEntry(
            product=p,
            pk=p.pk,
            sku=p.sku,
            cat_slug=p.category.slug,
            is_primary=(p.role == Product.ROLE_PRIMARY),
            is_accessory=(p.role == Product.ROLE_ACCESSORY),
            price_paise=p.price_paise,
            utility=calculate_product_utility(p, _importance_for(p.category.slug), min_specs),
        )
        for p in locked_products
    ]
    locked_primaries = [e for e in locked_entries if e.is_primary]
    locked_primary: Optional[_CandidateEntry] = locked_primaries[0] if len(locked_primaries) == 1 else None
    locked_accessories = [e for e in locked_entries if e.is_accessory]

    initial_items = list(locked_entries)
    initial_cost = sum(e.price_paise for e in initial_items)
    initial_utility = sum(e.utility for e in initial_items)
    initial_covered_cats = {e.cat_slug for e in initial_items}
    remaining_after_locked = budget_paise - initial_cost

    # Build precomputed candidate entries and determine primary-containing categories
    entries_by_cat: Dict[str, List[_CandidateEntry]] = {}
    has_primary_cat: Dict[str, bool] = {}
    for slug, items in pools_by_category.items():
        imp = _importance_for(slug)
        cat_entries: List[_CandidateEntry] = []
        any_prim = False
        for p in items:
            is_prim = p.role == Product.ROLE_PRIMARY
            if is_prim:
                any_prim = True
            # Drop candidates already exceeding remaining budget with locked items alone
            if p.price_paise > remaining_after_locked:
                continue
            # If primary is locked, pre-filter accessories against it once upfront
            if locked_primary is not None:
                if is_prim or not checker.is_compatible(locked_primary.product, p):
                    continue
            # If picking a primary while accessories are locked, check compatibility upfront
            if is_prim and locked_accessories:
                if not all(checker.is_compatible(p, acc.product) for acc in locked_accessories):
                    continue
            u = calculate_product_utility(p, imp, min_specs)
            # In BALANCED_VALUE, optional accessories with strictly negative marginal delta
            # are strictly dominated by skipping the category (lower cost & higher score).
            if (
                strategy == STRATEGY_BALANCED_VALUE
                and not is_prim
                and slug not in essential_slugs
                and budget_paise > 0
            ):
                marginal_bal = 100.0 * (0.60 * (u / 400.0) - 0.40 * (p.price_paise / budget_paise))
                if marginal_bal < -1e-7:
                    continue
            cat_entries.append(
                _CandidateEntry(
                    product=p,
                    pk=p.pk,
                    sku=p.sku,
                    cat_slug=slug,
                    is_primary=is_prim,
                    is_accessory=(p.role == Product.ROLE_ACCESSORY),
                    price_paise=p.price_paise,
                    utility=u,
                )
            )
        cat_entries.sort(key=lambda e: _strategy_sort_key(e, strategy, budget_paise))
        entries_by_cat[slug] = cat_entries
        has_primary_cat[slug] = any_prim

    # Category sequence: Essential first (with primary categories earliest), Preferred, Optional
    ess_cats = [c for c in pools_by_category if c in essential_slugs]
    ess_cats.sort(key=lambda c: 0 if has_primary_cat.get(c) else 1)
    pref_cats = [c for c in pools_by_category if c in preferred_slugs]
    pref_cats.sort(key=lambda c: 0 if has_primary_cat.get(c) else 1)
    opt_cats = [c for c in pools_by_category if c in optional_slugs]
    opt_cats.sort(key=lambda c: 0 if has_primary_cat.get(c) else 1)
    category_order = ess_cats + pref_cats + opt_cats
    n_cats = len(category_order)
    is_essential_slot = [c in essential_slugs for c in category_order]

    # Lazily memoized per-(primary_id, category_slug) compatible candidate slices
    compat_pools_by_primary: Dict[int, Dict[str, List[_CandidateEntry]]] = {}

    best_score = -1e9
    best_combination: Optional[List[Product]] = None
    best_cost = 0
    best_utility = 0.0
    best_skus = ""

    nodes_explored = 0
    is_truncated = False

    # Verify any uncovered essential category has at least one candidate slot ahead
    uncovered_init = essential_slugs - initial_covered_cats
    if not uncovered_init.issubset(set(category_order)):
        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        return {
            'status': STATUS_PROVEN_INFEASIBLE,
            'search_status': STATUS_PROVEN_INFEASIBLE,
            'feasible': False,
            'reason': 'Exhaustive search proved no combination of products can satisfy all essential categories and constraints within the budget limit.',
            'products': [],
            'total_cost_paise': 0,
            'total_cost_inr': 0,
            'execution_time_ms': elapsed_ms,
            'nodes_explored': 0,
            'is_truncated': False,
        }

    def _slot_candidates(cat_slug: str, prim: Optional[_CandidateEntry]) -> List[_CandidateEntry]:
        if prim is not None:
            if prim.pk is not None:
                per_cat = compat_pools_by_primary.setdefault(prim.pk, {})
                cached_slice = per_cat.get(cat_slug)
                if cached_slice is None:
                    cached_slice = [
                        e for e in entries_by_cat[cat_slug]
                        if not e.is_primary and (not e.is_accessory or checker.is_compatible(prim.product, e.product))
                    ]
                    per_cat[cat_slug] = cached_slice
                return cached_slice
            return [
                e for e in entries_by_cat[cat_slug]
                if not e.is_primary and (not e.is_accessory or checker.is_compatible(prim.product, e.product))
            ]
        return entries_by_cat[cat_slug]

    def _can_add_entry(chosen_accs: List[_CandidateEntry], prim: Optional[_CandidateEntry], cand: _CandidateEntry) -> bool:
        if cand.is_primary:
            if prim is not None:
                return False
            for acc in chosen_accs:
                if not checker.is_compatible(cand.product, acc.product):
                    return False
            return True
        if prim is not None and cand.is_accessory:
            return checker.is_compatible(prim.product, cand.product)
        return True

    def _compute_bounds_or_prune(
        cat_index: int,
        current_cost: int,
        current_utility: float,
        prim: Optional[_CandidateEntry],
    ) -> Optional[float]:
        """
        Check future essential reachability + minimum essential cost,
        and compute a mathematically valid upper bound on leaf score when
        an incumbent already exists. Returns None to prune, else upper bound.
        """
        rem_budget = budget_paise - current_cost
        min_ess_cost = 0
        slot_data: List[Tuple[bool, List[_CandidateEntry], int]] = []

        for j in range(cat_index, n_cats):
            slug_j = category_order[j]
            ess_j = is_essential_slot[j]
            cands_j = _slot_candidates(slug_j, prim)
            if ess_j:
                min_p = -1
                for e in cands_j:
                    if e.price_paise <= rem_budget and (min_p < 0 or e.price_paise < min_p):
                        min_p = e.price_paise
                if min_p < 0:
                    return None
                min_ess_cost += min_p
                slot_data.append((True, cands_j, min_p))
            else:
                slot_data.append((False, cands_j, 0))

        lb_total_cost = current_cost + min_ess_cost
        if lb_total_cost > budget_paise:
            return None

        if best_combination is None:
            return 1e18

        spare_budget = budget_paise - lb_total_cost
        ub_future_u = 0.0
        for ess_j, cands_j, min_p in slot_data:
            max_p_j = (min_p + spare_budget) if ess_j else spare_budget
            max_u_j = 0.0
            for e in cands_j:
                if e.price_paise <= max_p_j and e.utility > max_u_j:
                    max_u_j = e.utility
            ub_future_u += max_u_j

        if strategy == STRATEGY_MAX_SAVINGS:
            return float((budget_paise - lb_total_cost) // 100) + ((current_utility + ub_future_u) / 1000.0)

        if strategy == STRATEGY_MAX_SUITABILITY:
            curr_s = _compute_strategy_score(strategy, budget_paise, current_cost, current_utility)
            if budget_paise > 0:
                b_inv_10 = 1.0 / (10.0 * budget_paise)
            else:
                b_inv_10 = 0.0
            lin_gain = 0.0
            for ess_j, cands_j, min_p in slot_data:
                max_p_j = (min_p + spare_budget) if ess_j else spare_budget
                best_dj: Optional[float] = None
                for e in cands_j:
                    if e.price_paise <= max_p_j:
                        d = e.utility - (e.price_paise * b_inv_10)
                        if best_dj is None or d > best_dj:
                            best_dj = d
                if ess_j:
                    if best_dj is None:
                        return None
                    lin_gain += best_dj
                elif best_dj is not None and best_dj > 0.0:
                    lin_gain += best_dj
            return curr_s + lin_gain

        if strategy == STRATEGY_BALANCED_VALUE:
            sat_ub = _compute_strategy_score(strategy, budget_paise, lb_total_cost, current_utility + ub_future_u)
            if budget_paise <= 0:
                return sat_ub
            curr_bal = _compute_strategy_score(strategy, budget_paise, current_cost, current_utility)
            u_slope = (0.60 / 400.0) if current_utility < 400.0 else 0.0
            c_slope = 0.40 / budget_paise
            lin_gain = 0.0
            for ess_j, cands_j, min_p in slot_data:
                max_p_j = (min_p + spare_budget) if ess_j else spare_budget
                best_dj = None
                for e in cands_j:
                    if e.price_paise <= max_p_j:
                        d = 100.0 * (u_slope * e.utility - c_slope * e.price_paise)
                        if best_dj is None or d > best_dj:
                            best_dj = d
                if ess_j:
                    if best_dj is None:
                        return None
                    lin_gain += best_dj
                elif best_dj is not None and best_dj > 0.0:
                    lin_gain += best_dj
            return min(sat_ub, curr_bal + lin_gain)

        return current_utility + ub_future_u

    current_items: List[_CandidateEntry] = list(initial_items)
    chosen_accs: List[_CandidateEntry] = list(locked_accessories)

    initial_covered_ess = len(initial_covered_cats & essential_slugs)

    def backtrack(
        cat_index: int,
        current_cost: int,
        current_utility: float,
        prim: Optional[_CandidateEntry],
        covered_ess_count: int,
    ):
        nonlocal best_score, best_combination, best_cost, best_utility, best_skus, nodes_explored, is_truncated

        nodes_explored += 1
        if nodes_explored >= node_limit or (time.perf_counter() - start_time) >= timeout_seconds:
            is_truncated = True
            return

        if current_cost > budget_paise:
            return

        if cat_index == n_cats:
            if covered_ess_count < len(essential_slugs):
                return
            score = _compute_strategy_score(strategy, budget_paise, current_cost, current_utility)
            curr_skus = ",".join(sorted(e.sku for e in current_items))
            if (
                best_combination is None
                or score > best_score
                or (score == best_score and current_cost < best_cost)
                or (score == best_score and current_cost == best_cost and curr_skus < best_skus)
            ):
                best_score = score
                best_combination = [e.product for e in current_items]
                best_cost = current_cost
                best_utility = current_utility
                best_skus = curr_skus
            return

        ub_score = _compute_bounds_or_prune(cat_index, current_cost, current_utility, prim)
        if ub_score is None:
            return
        if best_combination is not None and ub_score < best_score - 1e-7:
            return

        current_category = category_order[cat_index]
        is_essential = is_essential_slot[cat_index]
        next_ess_count = covered_ess_count + (1 if is_essential else 0)
        cands = _slot_candidates(current_category, prim)

        # Under MAX_SAVINGS, skip non-essential categories first to establish the lowest-cost bound rapidly
        if not is_essential and strategy == STRATEGY_MAX_SAVINGS:
            backtrack(cat_index + 1, current_cost, current_utility, prim, covered_ess_count)
            if is_truncated:
                return

        for cand in cands:
            if current_cost + cand.price_paise > budget_paise:
                continue
            if prim is None and not _can_add_entry(chosen_accs, prim, cand):
                continue

            next_prim = cand if cand.is_primary else prim
            current_items.append(cand)
            if cand.is_accessory:
                chosen_accs.append(cand)
            backtrack(
                cat_index + 1,
                current_cost + cand.price_paise,
                current_utility + cand.utility,
                next_prim,
                next_ess_count,
            )
            if cand.is_accessory:
                chosen_accs.pop()
            current_items.pop()

            if is_truncated:
                return

        if not is_essential and strategy != STRATEGY_MAX_SAVINGS:
            backtrack(cat_index + 1, current_cost, current_utility, prim, covered_ess_count)

    backtrack(0, initial_cost, initial_utility, locked_primary, initial_covered_ess)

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
    compat_checker: Optional[RequestCompatibilityChecker] = None,
) -> Dict[str, Any]:
    """
    Greedy heuristic: Selects locally best item category-by-category.
    Fast ($O(\\sum |C_i|)$) but subject to getting trapped in sub-optimal states.
    """
    checker = _ensure_compat_checker(locked_products, pools_by_category, compat_checker)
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
                        if not checker.is_compatible(cand, item):
                            compat_ok = False
                            break
                if not compat_ok:
                    continue
            elif primary and cand.role == Product.ROLE_ACCESSORY:
                if not checker.is_compatible(primary, cand):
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
    compat_checker: Optional[RequestCompatibilityChecker] = None,
) -> Dict[str, Any]:
    """
    Independent, unpruned brute-force reference implementation.
    Generates the full Cartesian product of category candidate selections.
    Used in regression tests to mathematically verify the optimality of Bounded Backtracking.
    """
    import itertools

    if min_specs is None:
        min_specs = {}

    checker = _ensure_compat_checker(locked_products, pools_by_category, compat_checker)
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
                    if not checker.is_compatible(primary, acc):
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
