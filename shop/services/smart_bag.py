"""
CartIQ Smart Bag, Overlay, and Three-Strategy Studio Adapters (Stage E).

Provides server-validated intelligence helpers without duplicating core
compatibility, recommendation, or optimization algorithms:
- evaluate_smart_bag(): enriches active cart items with live compatibility status,
  same-category Smart Swap alternatives, goal essentials coverage, and summary metrics.
- get_smart_bag_overlay_payload(): builds concise authenticated Cart + status +
  top warning OR top recommendation payload for the navbar Smart Bag overlay.
- compare_three_strategies(): evaluates the same goal, budget, locks, and live
  catalogue across Essential (max_savings), Balanced (balanced_value), and
  Performance (max_suitability), comparing fairly against an optional current cart,
  detecting identical setups honestly, and surfacing truncation/infeasibility clearly.
"""

from decimal import Decimal
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple

from shop.formatting import format_inr_decimal, format_inr_paise
from shop.models import Cart, Category, Product
from shop.services.advanced_optimization import (
    GOAL_CODING,
    GOAL_PROFILES,
    SEARCH_ALGO_BACKTRACKING,
    SEARCH_ALGO_GREEDY,
    STATUS_EXACT_OPTIMAL,
    STRATEGY_BALANCED_VALUE,
    STRATEGY_MAX_SAVINGS,
    STRATEGY_MAX_SUITABILITY,
    optimize_goal_setup,
)
from shop.services.analytics import compute_cart_analytics
from shop.services.compatibility import (
    RequestCompatibilityChecker,
    STATUS_COMPATIBLE,
    STATUS_INCOMPATIBLE,
    STATUS_UNKNOWN,
)
from shop.services.optimization import generate_cart_fingerprint
from shop.services.recommendation import get_recommendations


STUDIO_STRATEGIES = [
    {
        'key': STRATEGY_MAX_SAVINGS,
        'tier': 'Essential',
        'badge': 'Lowest Cost',
        'subtitle': 'Essential — Maximum Savings',
        'description': 'Minimizes spend while covering essential hardware slots and respecting locks.',
    },
    {
        'key': STRATEGY_BALANCED_VALUE,
        'tier': 'Balanced',
        'badge': 'Recommended Balance',
        'subtitle': 'Balanced — Value & Margin',
        'description': 'Balances rating & hardware suitability (60%) against budget preservation (40%).',
    },
    {
        'key': STRATEGY_MAX_SUITABILITY,
        'tier': 'Performance',
        'badge': 'Top Specs',
        'subtitle': 'Performance — Maximum Suitability',
        'description': 'Prioritizes highest-rated, spec-compliant components within your ceiling.',
    },
]


def evaluate_smart_bag(cart: Cart, goal_key: str = GOAL_CODING) -> Dict[str, Any]:
    """
    Evaluate an authenticated user's Cart for the Smart Bag experience:
    - Live compatibility checks for every item (including Default-Deny 'unknown')
    - Same-category compatible Smart Swap alternatives for unlocked accessories
    - Goal essentials detection + missing category highlights
    - Reused integer-paise 5-state budget analytics
    """
    selected_goal = goal_key if goal_key in GOAL_PROFILES else GOAL_CODING
    profile = GOAL_PROFILES[selected_goal]
    analytics = compute_cart_analytics(cart)

    cart_items = list(
        cart.items.select_related('product', 'product__category').order_by('-product__role', 'id')
    )
    all_active = list(
        Product.objects.filter(active=True).select_related('category').order_by('price', 'sku')
    )
    category_names = {c.slug: c.name for c in Category.objects.all()}
    checker = RequestCompatibilityChecker(all_active)

    primary_items = [it for it in cart_items if it.product.role == Product.ROLE_PRIMARY]
    has_single_primary = len(primary_items) == 1
    multiple_primaries = len(primary_items) > 1
    primary_prod = primary_items[0].product if has_single_primary else None
    cart_prod_ids = {it.product_id for it in cart_items}

    enriched_items: Dict[int, Dict[str, Any]] = {}
    warnings: List[Dict[str, Any]] = []
    compatible_count = 0
    accessory_count = 0
    incompatible_count = 0
    unknown_count = 0

    if multiple_primaries:
        warnings.append({
            'severity': 'warning',
            'sku': '',
            'title': 'Multiple Primary Devices in Cart',
            'message': 'Keep one primary laptop/device so Smart Swap and recommendations can verify single-host compatibility cleanly.',
        })

    for item in cart_items:
        prod = item.product
        swaps: List[Dict[str, Any]] = []
        compat_status = 'primary'
        compat_ok = True
        compat_reason = 'Primary anchor device protected from optimizer substitution.'

        if prod.role == Product.ROLE_PRIMARY:
            if multiple_primaries:
                compat_status = 'conflict'
                compat_ok = False
                compat_reason = 'Multiple primary devices present in cart.'
        else:
            accessory_count += 1
            if multiple_primaries:
                compat_status = STATUS_UNKNOWN
                compat_ok = False
                compat_reason = 'Cannot verify accessory while multiple primary devices are in cart.'
                unknown_count += 1
            elif primary_prod is None:
                compat_status = 'no_primary'
                compat_ok = False
                compat_reason = 'Add a primary device (laptop) to verify hardware compatibility.'
                unknown_count += 1
            else:
                compat_ok, compat_status, compat_reason = checker.check(primary_prod, prod)
                if compat_status == STATUS_COMPATIBLE:
                    compatible_count += 1
                elif compat_status == STATUS_INCOMPATIBLE:
                    incompatible_count += 1
                    warnings.append({
                        'severity': 'danger',
                        'sku': prod.sku,
                        'title': f'Incompatible: {prod.name}',
                        'message': compat_reason,
                    })
                else:
                    unknown_count += 1
                    warnings.append({
                        'severity': 'warning',
                        'sku': prod.sku,
                        'title': f'Unverified (Default-Deny): {prod.name}',
                        'message': compat_reason,
                    })

                # Compatible alternatives for Smart Swap (only offered interactively when item is unlocked)
                if not item.locked:
                    alts = [
                        cand for cand in all_active
                        if cand.category_id == prod.category_id
                        and cand.role == Product.ROLE_ACCESSORY
                        and cand.id != prod.id
                        and cand.id not in cart_prod_ids
                        and cand.stock >= item.quantity
                        and checker.is_compatible(primary_prod, cand)
                    ]
                    # Prioritize savings DESC when over budget or incompatible; else balanced price/rating
                    alts.sort(key=lambda c: (-(prod.price_paise - c.price_paise), -float(c.rating), c.sku))
                    for alt in alts[:3]:
                        delta_paise = (alt.price_paise - prod.price_paise) * item.quantity
                        swaps.append({
                            'product_id': alt.id,
                            'sku': alt.sku,
                            'name': alt.name,
                            'price_paise': alt.price_paise,
                            'formatted_price': alt.formatted_price,
                            'line_delta_paise': delta_paise,
                            'formatted_line_delta': format_inr_paise(abs(delta_paise)),
                            'saves_money': delta_paise < 0,
                            'rating': float(alt.rating),
                        })

        stock_ok = prod.active and prod.stock >= item.quantity
        if not stock_ok:
            warnings.append({
                'severity': 'danger',
                'sku': prod.sku,
                'title': f'Stock Shortage: {prod.name}',
                'message': f'Cart requests {item.quantity}, available stock is {prod.stock}.',
            })

        enriched_items[item.id] = {
            'item': item,
            'compat_status': compat_status,
            'compatible': compat_ok,
            'compat_reason': compat_reason,
            'stock_ok': stock_ok,
            'swaps': swaps,
        }

    # Goal essentials detection
    covered_cats = {it.product.category.slug for it in cart_items}
    essential_slots = []
    missing_essentials = []
    for cslug in profile['essential_categories']:
        cname = category_names.get(cslug, cslug.replace('-', ' ').title())
        covered = cslug in covered_cats
        essential_slots.append({'slug': cslug, 'name': cname, 'covered': covered})
        if not covered:
            missing_essentials.append({'slug': cslug, 'name': cname})

    canvas_transfer_skus = ','.join(it.product.sku for it in cart_items)
    canvas_transfer_locked = ','.join(it.product.sku for it in cart_items if it.locked)

    return {
        'goal_key': selected_goal,
        'goal_name': profile['name'],
        'goal_profiles': GOAL_PROFILES,
        'analytics': analytics,
        'cart_fingerprint': generate_cart_fingerprint(cart),
        'enriched_rows': [enriched_items[it.id] for it in cart_items],
        'warnings': warnings,
        'compat_summary': {
            'verified': compatible_count,
            'total_accessories': accessory_count,
            'incompatible': incompatible_count,
            'unknown': unknown_count,
            'has_single_primary': has_single_primary,
            'multiple_primaries': multiple_primaries,
            'all_verified': has_single_primary and incompatible_count == 0 and unknown_count == 0 and len(warnings) == 0,
        },
        'essential_slots': essential_slots,
        'missing_essentials': missing_essentials,
        'canvas_transfer_skus': canvas_transfer_skus,
        'canvas_transfer_locked': canvas_transfer_locked,
    }


def get_smart_bag_overlay_payload(cart: Optional[Cart]) -> Dict[str, Any]:
    """
    Build the lightweight Smart Bag navbar overlay JSON payload.
    Combines cart items (thumbnails, quantities, locks), total + 5-state budget status,
    and either top compatibility/budget warning OR 1 top eligible recommendation.
    """
    if cart is None:
        return {
            'status': 'ok',
            'has_items': False,
            'item_count': 0,
            'items': [],
            'cart_total_paise': 0,
            'cart_total_inr': '0',
            'budget_paise': None,
            'budget_status': 'no_budget',
            'budget_status_label': 'No Budget Configured',
            'remaining_inr': None,
            'is_over_budget': False,
            'warning': None,
            'recommendation': None,
        }

    smart_eval = evaluate_smart_bag(cart)
    analytics = smart_eval['analytics']

    items_payload = []
    for row in smart_eval['enriched_rows']:
        it = row['item']
        p = it.product
        items_payload.append({
            'item_id': it.id,
            'product_id': p.id,
            'sku': p.sku,
            'name': p.name,
            'slug': p.slug,
            'category': p.category.name,
            'quantity': it.quantity,
            'locked': bool(it.locked),
            'is_primary': p.role == Product.ROLE_PRIMARY,
            'unit_price_paise': p.price_paise,
            'line_total_paise': it.subtotal_paise,
            'formatted_line_total': format_inr_paise(it.subtotal_paise),
            'image_url': p.thumb_image_url,
            'compat_status': row['compat_status'],
            'compat_reason': row['compat_reason'],
        })

    top_warning = None
    if smart_eval['warnings']:
        top_warning = smart_eval['warnings'][0]
    elif analytics['is_over_budget']:
        top_warning = {
            'severity': 'danger',
            'sku': '',
            'title': 'Over Budget Draft',
            'message': f"Setup exceeds budget by ₹{analytics['remaining_inr']}. Open Smart Bag to review swaps.",
        }
    elif smart_eval['missing_essentials'] and items_payload:
        miss_names = ', '.join(m['name'] for m in smart_eval['missing_essentials'])
        top_warning = {
            'severity': 'warning',
            'sku': '',
            'title': 'Missing Goal Essential',
            'message': f'Consider adding: {miss_names}.',
        }

    top_rec = None
    if items_payload:
        recs = get_recommendations(cart, limit=1)
        if recs.get('status') == 'ok' and recs.get('recommendations'):
            rec = recs['recommendations'][0]
            top_rec = {
                'product_id': rec['product_id'],
                'sku': rec['sku'],
                'name': rec['name'],
                'price_paise': rec['price_paise'],
                'formatted_price': format_inr_paise(rec['price_paise']),
                'reason': rec['reason'],
            }

    return {
        'status': 'ok',
        'has_items': len(items_payload) > 0,
        'item_count': analytics.get('item_count', 0),
        'items': items_payload,
        'cart_total_paise': analytics['cart_total_paise'],
        'cart_total_inr': analytics['cart_total_inr'],
        'budget_paise': analytics['budget_paise'],
        'budget_inr': analytics['budget_inr'],
        'budget_status': analytics['budget_status'],
        'budget_status_label': analytics['budget_status_label'],
        'remaining_paise': analytics['remaining_paise'],
        'remaining_inr': analytics['remaining_inr'],
        'is_over_budget': analytics['is_over_budget'],
        'utilization_pct': analytics['utilization_pct'],
        'warning': top_warning,
        'recommendation': top_rec,
    }


def _compute_setup_diff_against_baseline(
    proposed_products: List[Dict[str, Any]],
    baseline_products: List[Product],
) -> Dict[str, Any]:
    """Compute transparent item differences between a strategy outcome and a baseline cart/setup."""
    if not baseline_products:
        return {'has_baseline': False, 'retained': [], 'added': [], 'removed': [], 'cost_delta_paise': None}

    base_by_sku = {p.sku: p for p in baseline_products}
    prop_by_sku = {p['sku']: p for p in proposed_products}
    base_total = sum(p.price_paise for p in baseline_products)
    prop_total = sum(p['price_paise'] for p in proposed_products)

    retained = [prop_by_sku[s]['name'] for s in prop_by_sku if s in base_by_sku]
    added = [prop_by_sku[s]['name'] for s in prop_by_sku if s not in base_by_sku]
    removed = [base_by_sku[s].name for s in base_by_sku if s not in prop_by_sku]
    delta = prop_total - base_total

    return {
        'has_baseline': True,
        'baseline_total_paise': base_total,
        'formatted_baseline_total': format_inr_paise(base_total),
        'cost_delta_paise': delta,
        'formatted_cost_delta': format_inr_paise(abs(delta)),
        'cheaper_than_baseline': delta < 0,
        'retained_count': len(retained),
        'added_count': len(added),
        'removed_count': len(removed),
        'retained': retained,
        'added': added,
        'removed': removed,
    }


def compare_three_strategies(
    goal_key: str,
    budget_paise: int,
    search_algorithm: str = SEARCH_ALGO_BACKTRACKING,
    locked_product_skus: Optional[List[str]] = None,
    baseline_skus: Optional[List[str]] = None,
    node_limit: int = 10000,
    timeout_seconds: float = 2.0,
) -> Dict[str, Any]:
    """
    Evaluate Essential (max_savings), Balanced (balanced_value), and Performance (max_suitability)
    on identical goal, budget, locks, and DB catalogue snapshot.

    Honesty guarantees:
    - Never forces strategies to differ; explicitly marks 'identical_to' when SKU sets match.
    - Separates remaining_budget from baseline cost reduction.
    - Reports proven_infeasible, truncated_feasible, truncated_infeasible, and greedy statuses cleanly.
    """
    selected_goal = goal_key if goal_key in GOAL_PROFILES else GOAL_CODING
    profile = GOAL_PROFILES[selected_goal]
    algo = search_algorithm if search_algorithm in (SEARCH_ALGO_BACKTRACKING, SEARCH_ALGO_GREEDY) else SEARCH_ALGO_BACKTRACKING

    all_products_map = {
        p.sku: p
        for p in Product.objects.filter(active=True).select_related('category')
    }
    category_names = {c.slug: c.name for c in Category.objects.all()}
    checker = RequestCompatibilityChecker(all_products_map.values())

    clean_locks = list(dict.fromkeys(str(s).strip() for s in (locked_product_skus or []) if str(s).strip()))
    baseline_products = [all_products_map[s] for s in (baseline_skus or []) if s in all_products_map]

    essential_slugs = list(profile['essential_categories'])
    strategy_cards: List[Dict[str, Any]] = []
    sku_tuple_to_tiers: Dict[Tuple[str, ...], List[str]] = {}

    for meta in STUDIO_STRATEGIES:
        raw = optimize_goal_setup(
            goal_key=selected_goal,
            budget_paise=budget_paise,
            strategy=meta['key'],
            search_algorithm=algo,
            locked_product_skus=clean_locks if clean_locks else None,
            node_limit=node_limit,
            timeout_seconds=timeout_seconds,
        )

        feasible = bool(raw.get('feasible'))
        search_status = raw.get('search_status', raw.get('status', 'proven_infeasible'))
        is_truncated = bool(raw.get('is_truncated', False))
        products_list = raw.get('products', []) if feasible else []

        # Enrich products with images, compat verification vs primary, and spec labels
        primary_obj = None
        for pdict in products_list:
            pobj = all_products_map.get(pdict['sku'])
            if pobj and pobj.role == Product.ROLE_PRIMARY:
                primary_obj = pobj
                break

        enriched_products = []
        compat_verified = 0
        accessory_total = 0
        for pdict in products_list:
            pobj = all_products_map.get(pdict['sku'])
            is_locked = pdict['sku'] in clean_locks
            compat_state = 'primary'
            if pobj and pobj.role == Product.ROLE_ACCESSORY and primary_obj is not None:
                accessory_total += 1
                is_ok, status_code, _ = checker.check(primary_obj, pobj)
                compat_state = status_code
                if is_ok:
                    compat_verified += 1

            enriched_products.append({
                'product_id': pdict['product_id'],
                'sku': pdict['sku'],
                'name': pdict['name'],
                'brand': pobj.brand if pobj else '',
                'category': pdict['category'],
                'category_slug': pdict['category_slug'],
                'price_paise': pdict['price_paise'],
                'formatted_price': format_inr_paise(pdict['price_paise']),
                'rating': pdict['rating'],
                'role': pdict['role'],
                'locked': is_locked,
                'image_url': pobj.thumb_image_url if pobj else '',
                'compat_status': compat_state,
            })

        covered_slugs = set(raw.get('covered_categories', []))
        essential_coverage = [
            {
                'slug': s,
                'name': category_names.get(s, s.replace('-', ' ').title()),
                'covered': s in covered_slugs,
            }
            for s in essential_slugs
        ]

        total_cost_paise = raw.get('total_cost_paise', 0) if feasible else 0
        rem_budget_paise = (budget_paise - total_cost_paise) if feasible else 0
        sorted_sku_tuple = tuple(sorted(p['sku'] for p in enriched_products))
        if feasible:
            sku_tuple_to_tiers.setdefault(sorted_sku_tuple, []).append(meta['tier'])

        diff_info = _compute_setup_diff_against_baseline(enriched_products, baseline_products) if feasible else {'has_baseline': False}

        avg_rating = (
            round(sum(p['rating'] for p in enriched_products) / len(enriched_products), 2)
            if enriched_products else 0.0
        )

        # Build concise plain-English trade-off note
        if not feasible:
            tradeoff_note = raw.get('reason', 'No valid setup fits all active locks and budget constraints.')
        elif meta['key'] == STRATEGY_MAX_SAVINGS:
            tradeoff_note = f"Leaves ₹{format_inr_paise(rem_budget_paise)} within your budget by picking minimum-cost compatible essentials."
        elif meta['key'] == STRATEGY_MAX_SUITABILITY:
            tradeoff_note = f"Selects top-rated compatible components (avg {avg_rating}/5.0) utilizing available headroom."
        else:
            tradeoff_note = f"Balances component quality (avg {avg_rating}/5.0) while keeping ₹{format_inr_paise(rem_budget_paise)} under budget."

        strategy_cards.append({
            'strategy': meta['key'],
            'tier': meta['tier'],
            'badge': meta['badge'],
            'subtitle': meta['subtitle'],
            'description': meta['description'],
            'feasible': feasible,
            'search_status': search_status,
            'is_truncated': is_truncated,
            'reason': raw.get('reason', ''),
            'products': enriched_products,
            'item_count': len(enriched_products),
            'total_cost_paise': total_cost_paise,
            'formatted_total_cost': format_inr_paise(total_cost_paise),
            'remaining_budget_paise': rem_budget_paise,
            'formatted_remaining_budget': format_inr_paise(rem_budget_paise),
            'essential_coverage': essential_coverage,
            'essentials_met': all(e['covered'] for e in essential_coverage) if feasible else False,
            'omitted_preferred': [category_names.get(s, s) for s in (raw.get('explanation', {}).get('omitted_preferred') or [])],
            'compat_summary': f'{compat_verified}/{accessory_total} verified' if feasible else 'Not feasible',
            'avg_rating': avg_rating,
            'tradeoff_note': tradeoff_note,
            'diff': diff_info,
            'sku_signature': '|'.join(sorted_sku_tuple),
            'canvas_query': f"goal={selected_goal}&strategy={meta['key']}&budget_paise={budget_paise}&skus={','.join(p['sku'] for p in enriched_products)}&locked={','.join(p['sku'] for p in enriched_products if p['locked'])}",
            # Keep solver telemetry clearly separated for expandable Engineering Lab section
            'telemetry': {
                'algorithm': algo,
                'nodes_explored': raw.get('nodes_explored', 0),
                'execution_time_ms': raw.get('execution_time_ms', 0.0),
                'objective_score': raw.get('objective_score'),
                'total_utility': raw.get('total_utility'),
                'search_status': search_status,
            },
        })

    # Honest duplicate / identical outcome annotations (never fabricate differences)
    for card in strategy_cards:
        if card['feasible']:
            sig = tuple(card['sku_signature'].split('|')) if card['sku_signature'] else ()
            peers = [t for t in sku_tuple_to_tiers.get(sig, []) if t != card['tier']]
            card['identical_to'] = peers
        else:
            card['identical_to'] = []

    feasible_cards = [c for c in strategy_cards if c['feasible']]
    unique_sigs = {c['sku_signature'] for c in feasible_cards if c['sku_signature']}

    return {
        'status': 'ok',
        'goal': selected_goal,
        'goal_name': profile['name'],
        'algorithm': algo,
        'budget_paise': budget_paise,
        'formatted_budget': format_inr_paise(budget_paise),
        'locked_skus': clean_locks,
        'all_identical': len(feasible_cards) > 1 and len(unique_sigs) == 1,
        'all_infeasible': len(feasible_cards) == 0,
        'strategies': strategy_cards,
    }


class _PreviewItemsQueryStub:
    """In-memory queryset shim matching select_related/order_by/all for read-only previews."""

    def __init__(self, rows: List[Any]):
        self._rows = list(rows)

    def select_related(self, *args):
        return self

    def order_by(self, *args):
        ordered = sorted(
            self._rows,
            key=lambda r: (0 if r.product.role == Product.ROLE_PRIMARY else 1, r.id),
        )
        return _PreviewItemsQueryStub(ordered)

    def all(self):
        return list(self._rows)

    def __iter__(self):
        return iter(self._rows)


class _PreviewCartItemStub:
    """Unsaved in-memory cart line item for synthetic read-only Smart Bag & recommendation demos."""

    def __init__(self, idx: int, product: Product, quantity: int = 1, locked: bool = False):
        self.id = idx
        self.product = product
        self.product_id = product.id
        self.quantity = quantity
        self.locked = locked

    @property
    def subtotal(self) -> Decimal:
        return self.product.price * self.quantity

    @property
    def subtotal_paise(self) -> int:
        return self.product.price_paise * self.quantity


class _PreviewCartStub:
    """Unsaved in-memory cart shim guaranteeing zero auth_user or shop_cart DB access."""

    def __init__(self, rows: List[_PreviewCartItemStub], budget: Optional[Decimal]):
        self.items = _PreviewItemsQueryStub(rows)
        self.budget = budget

    @property
    def item_count(self) -> int:
        return sum(r.quantity for r in self.items.all())

    @property
    def total(self) -> Decimal:
        return sum((r.subtotal for r in self.items.all()), Decimal('0.00'))

    @property
    def total_paise(self) -> int:
        return sum(r.subtotal_paise for r in self.items.all())

    @property
    def remaining_paise(self) -> Optional[int]:
        if self.budget is None:
            return None
        return int(self.budget * 100) - self.total_paise

    @property
    def formatted_total(self) -> str:
        return format_inr_decimal(self.total)

    @property
    def formatted_budget(self) -> str:
        return format_inr_decimal(self.budget) if self.budget is not None else 'Not set'


def build_synthetic_preview_cart(
    primary_sku: Optional[str] = None,
    budget_paise: Optional[int] = None,
) -> _PreviewCartStub:
    """
    Build a deterministic, unsaved synthetic preview cart strictly from active catalogue SKUs.
    Never touches User, Cart, CartItem, or Order database tables.
    """
    if primary_sku:
        prim = Product.objects.filter(
            sku=primary_sku.strip(),
            active=True,
            role=Product.ROLE_PRIMARY,
            stock__gte=1,
        ).select_related('category').first()
        if prim:
            budget_dec = (
                Decimal(budget_paise) / Decimal(100)
                if budget_paise and budget_paise > 0
                else Decimal(prim.price_paise + 25000_00) / Decimal(100)
            )
            return _PreviewCartStub([_PreviewCartItemStub(1, prim, quantity=1, locked=True)], budget=budget_dec)

    ex_prods = {
        p.sku: p
        for p in Product.objects.filter(
            sku__in=['NV-LP02', 'GL-MS02', 'VL-HB04'],
            active=True,
            stock__gte=1,
        ).select_related('category')
    }
    if {'NV-LP02', 'GL-MS02', 'VL-HB04'}.issubset(ex_prods.keys()):
        rows = [
            _PreviewCartItemStub(1, ex_prods['NV-LP02'], quantity=1, locked=True),
            _PreviewCartItemStub(2, ex_prods['GL-MS02'], quantity=1, locked=True),
            _PreviewCartItemStub(3, ex_prods['VL-HB04'], quantity=1, locked=False),
        ]
        b_dec = (
            Decimal(budget_paise) / Decimal(100)
            if budget_paise and budget_paise > 0
            else Decimal('110000.00')
        )
        return _PreviewCartStub(rows, budget=b_dec)

    # Academic fixture fallback
    ac_prods = {
        p.sku: p
        for p in Product.objects.filter(
            sku__in=['L1', 'M2', 'H1'],
            active=True,
            stock__gte=1,
        ).select_related('category')
    }
    if 'L1' in ac_prods:
        rows = [_PreviewCartItemStub(1, ac_prods['L1'], quantity=1, locked=True)]
        if 'M2' in ac_prods:
            rows.append(_PreviewCartItemStub(2, ac_prods['M2'], quantity=1, locked=False))
        b_dec = (
            Decimal(budget_paise) / Decimal(100)
            if budget_paise and budget_paise > 0
            else Decimal('70000.00')
        )
        return _PreviewCartStub(rows, budget=b_dec)

    first_prim = Product.objects.filter(active=True, role=Product.ROLE_PRIMARY, stock__gte=1).select_related('category').first()
    if first_prim:
        b_dec = (
            Decimal(budget_paise) / Decimal(100)
            if budget_paise and budget_paise > 0
            else (first_prim.price + Decimal('20000.00'))
        )
        return _PreviewCartStub([_PreviewCartItemStub(1, first_prim, quantity=1, locked=True)], budget=b_dec)

    return _PreviewCartStub([], budget=None)
