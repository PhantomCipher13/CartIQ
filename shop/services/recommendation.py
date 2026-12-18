"""
CartIQ Recommendation Engine (Module 2 & Module 4).

Deterministic recommendation and bundle suggestion service built with Python and Pandas.

Non-negotiable architectural requirements:
- Hard gates: stock >= 1, compatible, not in cart, price <= remaining_paise, active.
- Scoring formula (dimensionless heuristic, NOT a probability):
    C = 100.0 (compatibility constant, eligibility gate passed)
    P = priority in [0, 100] (curated administrator relevance)
    B = 100.0 * (remaining - price) / remaining (budget suitability; favours lower price)
    R = 20.0 * rating (rating in [0, 5] -> R in [0, 100])
    S = w_c*C + w_p*P + w_b*B + w_r*R  (default weights: 0.40, 0.25, 0.20, 0.15)
- Deterministic tie-breaking:
    1. Score DESCENDING
    2. Price ASCENDING
    3. SKU ASCENDING (alphabetical)
- Collective bundle affordability:
    A bundle is jointly affordable if sum(item_price) <= remaining_paise.
    Never assume individually affordable items collectively fit the budget.
"""

from typing import Dict, List, Any, Optional
import pandas as pd
from decimal import Decimal

from shop.models import Product, Cart, RecommendationRule
from shop.services.compatibility import check_compatibility, STATUS_COMPATIBLE


DEFAULT_WEIGHTS = {
    'compatibility': 0.40,
    'priority': 0.25,
    'budget': 0.20,
    'rating': 0.15,
}


def score_eligible_recommendations(
    eligible_rows: List[Dict[str, Any]],
    remaining_paise: Optional[int],
    weights: Optional[Dict[str, float]] = None,
    limit: int = 5,
    enforce_budget: bool = True,
) -> tuple:
    """
    Score, deterministically sort, and serialize eligible accessory rows with Pandas.

    Returns (recommendations_list, filtered_dataframe). When enforce_budget is False
    (no budget set on an exploratory Canvas draft), budget suitability B defaults to 0.0.
    """
    if weights is None:
        weights = DEFAULT_WEIGHTS

    if not eligible_rows:
        return [], pd.DataFrame()

    df = pd.DataFrame(eligible_rows)
    if enforce_budget:
        if remaining_paise is None or remaining_paise <= 0:
            return [], pd.DataFrame()
        mask = (df['stock'] > 0) & df['compatible'] & (df['price_paise'] <= remaining_paise)
    else:
        mask = (df['stock'] > 0) & df['compatible']

    df_filtered = df[mask].copy()
    if df_filtered.empty:
        return [], df_filtered

    df_filtered['C'] = 100.0
    df_filtered['P'] = df_filtered['priority'].astype(float)
    if enforce_budget and remaining_paise and remaining_paise > 0:
        df_filtered['B'] = 100.0 * (remaining_paise - df_filtered['price_paise']) / remaining_paise
    else:
        df_filtered['B'] = 0.0
    df_filtered['R'] = 20.0 * df_filtered['rating']

    w_c = weights.get('compatibility', 0.40)
    w_p = weights.get('priority', 0.25)
    w_b = weights.get('budget', 0.20)
    w_r = weights.get('rating', 0.15)

    df_filtered['score'] = (
        w_c * df_filtered['C'] +
        w_p * df_filtered['P'] +
        w_b * df_filtered['B'] +
        w_r * df_filtered['R']
    ).round(2)

    df_sorted = df_filtered.sort_values(
        by=['score', 'price_paise', 'sku'],
        ascending=[False, True, True]
    )

    recommendations = []
    for _, row in df_sorted.head(limit).iterrows():
        recommendations.append({
            'product_id': int(row['product_id']),
            'sku': row['sku'],
            'name': row['name'],
            'category': row['category'],
            'category_slug': row.get('category_slug', ''),
            'price_paise': int(row['price_paise']),
            'price_inr': int(row['price_inr']),
            'rating': float(row['rating']),
            'score': float(row['score']),
            'reason': row['rule_reason'],
            'compat_reason': row.get('compat_reason', ''),
            'image_url': row.get('image_url', ''),
            'components': {
                'compatibility': round(float(row['C']), 2),
                'priority': round(float(row['P']), 2),
                'budget': round(float(row['B']), 2),
                'rating': round(float(row['R']), 2),
                'formula': f"{w_c}*C + {w_p}*P + {w_b}*B + {w_r}*R",
            }
        })

    return recommendations, df_filtered


def get_recommendations(
    cart: Cart,
    weights: Optional[Dict[str, float]] = None,
    limit: int = 5,
) -> Dict[str, Any]:
    """
    Generate ranked accessory recommendations for an active cart using Pandas.

    Parameters:
        cart: The authenticated user's Cart model instance.
        weights: Optional custom dictionary of weights for (compatibility, priority, budget, rating).
        limit: Max number of accepted recommendations to return (default: 5).

    Returns:
        Structured dictionary conforming to the blueprint JSON contract:
        {
            'status': 'ok' | 'empty_cart' | 'no_primary' | 'no_budget' | 'over_budget' | 'no_candidates',
            'cart_total_paise': int,
            'budget_paise': int | None,
            'remaining_paise': int | None,
            'recommendations': List[dict],
            'rejected_counts': Dict[str, int],
            'rejected_details': List[dict],
            'bundles': Dict[str, dict], # budget, balanced, premium
            'message': str
        }
    """
    if weights is None:
        weights = DEFAULT_WEIGHTS

    cart_items = list(cart.items.select_related('product', 'product__category').all())

    if not cart_items:
        return {
            'status': 'empty_cart',
            'cart_total_paise': 0,
            'budget_paise': int(cart.budget * 100) if cart.budget else None,
            'remaining_paise': int(cart.budget * 100) if cart.budget else None,
            'recommendations': [],
            'rejected_counts': {},
            'rejected_details': [],
            'bundles': {},
            'message': 'Your cart is empty. Add a laptop or primary product to see recommendations.',
        }

    # Find primary products in the cart (initial scope supports one primary laptop at a time)
    primary_items = [item for item in cart_items if item.product.role == Product.ROLE_PRIMARY]
    if not primary_items:
        return {
            'status': 'no_primary',
            'cart_total_paise': cart.total_paise,
            'budget_paise': int(cart.budget * 100) if cart.budget else None,
            'remaining_paise': cart.remaining_paise,
            'recommendations': [],
            'rejected_counts': {},
            'rejected_details': [],
            'bundles': {},
            'message': 'Add a primary device (such as a laptop) to receive tailored accessory recommendations.',
        }

    if len(primary_items) > 1:
        return {
            'status': 'multiple_primaries',
            'cart_total_paise': cart.total_paise,
            'budget_paise': int(cart.budget * 100) if cart.budget else None,
            'remaining_paise': cart.remaining_paise,
            'recommendations': [],
            'rejected_counts': {},
            'rejected_details': [],
            'bundles': {},
            'message': 'Multiple primary devices in cart are not supported for single-primary recommendations. Keep one primary device.',
        }

    primary_product = primary_items[0].product

    if cart.budget is None:
        return {
            'status': 'no_budget',
            'cart_total_paise': cart.total_paise,
            'budget_paise': None,
            'remaining_paise': None,
            'recommendations': [],
            'rejected_counts': {},
            'rejected_details': [],
            'bundles': {},
            'message': 'Set a budget to receive budget-aware accessory recommendations.',
        }

    remaining_paise = cart.remaining_paise
    if remaining_paise <= 0:
        return {
            'status': 'over_budget',
            'cart_total_paise': cart.total_paise,
            'budget_paise': int(cart.budget * 100),
            'remaining_paise': remaining_paise,
            'recommendations': [],
            'rejected_counts': {},
            'rejected_details': [],
            'bundles': {},
            'message': 'Your cart is already at or exceeding budget. Use Cart Optimization to find savings.',
        }

    # Identify products already in cart (O(1) membership test)
    cart_product_ids = {item.product_id for item in cart_items}

    # Fetch all active accessory products
    all_accessories = list(
        Product.objects.filter(active=True, role=Product.ROLE_ACCESSORY)
        .select_related('category')
    )

    # Fetch curated recommendation rules for this primary product
    rules = list(
        RecommendationRule.objects.filter(source=primary_product)
        .select_related('target')
    )
    # Map target_id -> best rule (highest priority, stable tie-breaker)
    rules_by_target: Dict[int, RecommendationRule] = {}
    for r in sorted(rules, key=lambda x: (-x.priority, x.pk)):
        if r.target_id not in rules_by_target:
            rules_by_target[r.target_id] = r

    rejected_counts = {
        'already_in_cart': 0,
        'out_of_stock': 0,
        'incompatible_or_unknown': 0,
        'exceeds_budget': 0,
        'no_curated_rule': 0,
    }
    rejected_details = []
    eligible_rows = []

    for acc in all_accessories:
        sku = acc.sku
        name = acc.name
        price_paise = acc.price_paise

        # Gate 1: Not already in cart
        if acc.id in cart_product_ids:
            rejected_counts['already_in_cart'] += 1
            rejected_details.append({'sku': sku, 'name': name, 'reason': 'Already in cart'})
            continue

        # Gate 2: Stock availability (stock >= 1)
        if acc.stock < 1:
            rejected_counts['out_of_stock'] += 1
            rejected_details.append({'sku': sku, 'name': name, 'reason': 'Out of stock'})
            continue

        # Gate 3: Compatibility check (default deny)
        is_compat, status_code, compat_reason = check_compatibility(primary_product, acc)
        if not is_compat:
            rejected_counts['incompatible_or_unknown'] += 1
            rejected_details.append({'sku': sku, 'name': name, 'reason': f'Compatibility gate failed: {compat_reason}'})
            continue

        # Gate 4: Rule existence
        rule = rules_by_target.get(acc.id)
        if not rule:
            rejected_counts['no_curated_rule'] += 1
            rejected_details.append({'sku': sku, 'name': name, 'reason': 'No curated recommendation rule for this device'})
            continue

        # Gate 5: Individually affordable within remaining budget
        if price_paise > remaining_paise:
            rejected_counts['exceeds_budget'] += 1
            diff_inr = (price_paise - remaining_paise) // 100
            rejected_details.append({
                'sku': sku,
                'name': name,
                'reason': f'Exceeds remaining budget by ₹{diff_inr:,}'
            })
            continue

        # Passed all hard gates -> add to candidate dataset for Pandas ranking
        eligible_rows.append({
            'product_id': acc.id,
            'sku': acc.sku,
            'name': acc.name,
            'category': acc.category.name,
            'category_slug': acc.category.slug,
            'price_paise': price_paise,
            'price_inr': price_paise // 100,
            'stock': acc.stock,
            'rating': float(acc.rating),
            'priority': rule.priority,
            'rule_reason': rule.reason,
            'compat_reason': compat_reason,
            'compatible': True,
        })

    if not eligible_rows:
        return {
            'status': 'no_candidates',
            'cart_total_paise': cart.total_paise,
            'budget_paise': int(cart.budget * 100),
            'remaining_paise': remaining_paise,
            'recommendations': [],
            'rejected_counts': rejected_counts,
            'rejected_details': rejected_details,
            'bundles': {},
            'message': 'No eligible accessories found matching all compatibility, budget, and stock criteria.',
        }

    # ── Pandas DataFrame Filtering and Scoring ─────────────────────────────────
    recommendations, df_filtered = score_eligible_recommendations(
        eligible_rows=eligible_rows,
        remaining_paise=remaining_paise,
        weights=weights,
        limit=limit,
        enforce_budget=True,
    )

    if df_filtered.empty:
        return {
            'status': 'no_candidates',
            'cart_total_paise': cart.total_paise,
            'budget_paise': int(cart.budget * 100),
            'remaining_paise': remaining_paise,
            'recommendations': [],
            'rejected_counts': rejected_counts,
            'rejected_details': rejected_details,
            'bundles': {},
            'message': 'No eligible accessories found matching all compatibility, budget, and stock criteria.',
        }

    # Strip added extra keys if legacy callers inspect strict recommendation keys
    # (preserve additive compatibility cleanly without breaking existing contract)
    for rec in recommendations:
        rec.pop('category_slug', None)
        rec.pop('compat_reason', None)
        rec.pop('image_url', None)

    # ── Module 4: Bundle Suggestions ──────────────────────────────────────────
    # Generate 3 distinct bundle concepts from the ranked candidate DataFrame:
    # 1. Budget Bundle: Prioritize highest B (cheapest compatible essentials)
    # 2. Balanced Bundle: Top overall score S
    # 3. Premium Bundle: Prioritize highest priority & rating
    bundles = generate_bundles(df_filtered, remaining_paise)

    return {
        'status': 'ok',
        'cart_total_paise': cart.total_paise,
        'budget_paise': int(cart.budget * 100),
        'remaining_paise': remaining_paise,
        'recommendations': recommendations,
        'rejected_counts': rejected_counts,
        'rejected_details': rejected_details,
        'bundles': bundles,
        'message': f'Found {len(recommendations)} recommended accessories tailored to your {primary_product.name}.',
    }


def generate_bundles(df_candidates: pd.DataFrame, remaining_paise: int) -> Dict[str, Any]:
    """
    Generate collectively affordable accessory bundles.
    Ensures that sum(item_price) <= remaining_paise.
    """
    bundles = {}

    # Strategy 1: Budget Bundle (maximize budget score B / minimum cost)
    df_budget = df_candidates.sort_values(
        by=['B', 'score', 'sku'],
        ascending=[False, False, True]
    )
    bundles['budget'] = _build_bundle(
        df_budget,
        remaining_paise,
        name='Budget Essentials Bundle',
        description='Essential compatible accessories designed to maximize savings.'
    )

    # Strategy 2: Balanced Bundle (best overall weighted score S)
    df_balanced = df_candidates.sort_values(
        by=['score', 'price_paise', 'sku'],
        ascending=[False, True, True]
    )
    bundles['balanced'] = _build_bundle(
        df_balanced,
        remaining_paise,
        name='Balanced Value Bundle',
        description='Optimal mix of curated relevance, customer rating, and affordability.'
    )

    # Strategy 3: Premium Bundle (highest priority & rating)
    df_premium = df_candidates.sort_values(
        by=['rating', 'priority', 'score', 'sku'],
        ascending=[False, False, False, True]
    )
    bundles['premium'] = _build_bundle(
        df_premium,
        remaining_paise,
        name='Pro Performance Bundle',
        description='Top-rated, high-performance compatible accessories.'
    )

    return bundles


def _build_bundle(
    df_sorted: pd.DataFrame,
    remaining_paise: int,
    name: str,
    description: str,
) -> Dict[str, Any]:
    """
    Greedily construct a diverse bundle without exceeding remaining_paise.
    Limits to at most 1 item per category for practical utility.
    """
    bundle_items = []
    bundle_total_paise = 0
    used_categories = set()

    for _, row in df_sorted.iterrows():
        cat = row['category_slug']
        price = int(row['price_paise'])

        # Keep 1 accessory per category for practical bundle utility
        if cat in used_categories:
            continue

        if bundle_total_paise + price <= remaining_paise:
            bundle_items.append({
                'product_id': int(row['product_id']),
                'sku': row['sku'],
                'name': row['name'],
                'category': row['category'],
                'price_paise': price,
                'price_inr': price // 100,
                'score': float(row['score']),
                'rating': float(row['rating']),
            })
            bundle_total_paise += price
            used_categories.add(cat)

    return {
        'name': name,
        'description': description,
        'items': bundle_items,
        'item_count': len(bundle_items),
        'total_price_paise': bundle_total_paise,
        'total_price_inr': bundle_total_paise // 100,
        'remaining_after_bundle_paise': remaining_paise - bundle_total_paise,
        'remaining_after_bundle_inr': (remaining_paise - bundle_total_paise) // 100,
        'feasible': len(bundle_items) > 0 and bundle_total_paise <= remaining_paise,
    }
