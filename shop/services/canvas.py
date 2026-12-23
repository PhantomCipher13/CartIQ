"""
CartIQ Canvas Service Layer (Stage D).

Provides stateless, read-only evaluation and optimization-preview adapters
for the interactive CartIQ Canvas workspace without mutating Cart or Order state.

Non-negotiable invariants:
- Never trust client-supplied prices; resolve every SKU against live DB products.
- Compatibility uses Default-Deny via RequestCompatibilityChecker ('compatible',
  'incompatible', 'unknown'); unknown is NEVER treated as verified compatible.
- Budget classification delegates to analytics.classify_budget_status (integer paise).
- Recommendation scoring delegates to recommendation.score_eligible_recommendations (Pandas).
- Goal optimization delegates to advanced_optimization.optimize_goal_setup.
- No database Cart/CartItem mutation occurs in Canvas evaluation or optimization preview.
"""

import hashlib
from typing import Any, Dict, List, Optional, Tuple

from shop.formatting import format_inr_paise
from shop.models import Cart, Category, Product, RecommendationRule
from shop.services.advanced_optimization import (
    GOAL_CODING,
    GOAL_GAMING,
    GOAL_HOME_OFFICE,
    GOAL_PHOTOGRAPHY,
    GOAL_PROFILES,
    SEARCH_ALGO_BACKTRACKING,
    SEARCH_ALGO_GREEDY,
    STATUS_EXACT_OPTIMAL,
    STATUS_GREEDY_FAILURE,
    STATUS_GREEDY_FEASIBLE,
    STATUS_PROVEN_INFEASIBLE,
    STATUS_TRUNCATED_FEASIBLE,
    STATUS_TRUNCATED_INFEASIBLE,
    STRATEGY_BALANCED_VALUE,
    STRATEGY_MAX_SAVINGS,
    STRATEGY_MAX_SUITABILITY,
    optimize_goal_setup,
)
from shop.services.analytics import classify_budget_status
from shop.services.compatibility import (
    RequestCompatibilityChecker,
    STATUS_COMPATIBLE,
    STATUS_INCOMPATIBLE,
    STATUS_UNKNOWN,
)
from shop.services.optimization import generate_cart_fingerprint
from shop.services.recommendation import DEFAULT_WEIGHTS, score_eligible_recommendations


MAX_DRAFT_ITEMS = 20
MAX_ITEM_QTY = 100
DEFAULT_CANVAS_BUDGET_PAISE = 65000 * 100

VALID_GOALS = tuple(GOAL_PROFILES.keys())
VALID_STRATEGIES = (
    STRATEGY_BALANCED_VALUE,
    STRATEGY_MAX_SAVINGS,
    STRATEGY_MAX_SUITABILITY,
)
VALID_ALGORITHMS = (
    SEARCH_ALGO_BACKTRACKING,
    SEARCH_ALGO_GREEDY,
)

STRATEGY_METADATA = [
    {
        'key': STRATEGY_BALANCED_VALUE,
        'label': 'Balanced Value',
        'short': 'Quality vs savings trade-off',
    },
    {
        'key': STRATEGY_MAX_SAVINGS,
        'label': 'Max Savings',
        'short': 'Minimize cost while meeting goals',
    },
    {
        'key': STRATEGY_MAX_SUITABILITY,
        'label': 'Max Suitability',
        'short': 'Highest ratings & spec fit in budget',
    },
]

ALGORITHM_METADATA = [
    {
        'key': SEARCH_ALGO_BACKTRACKING,
        'label': 'Bounded Backtracking',
        'short': 'Branch-and-bound exact search (up to node limit)',
    },
    {
        'key': SEARCH_ALGO_GREEDY,
        'label': 'Greedy Heuristic',
        'short': 'Fast greedy baseline for comparison',
    },
]


def _extract_specs_summary(product: Product) -> List[str]:
    """Derive concise human-readable hardware spec labels strictly from product attributes."""
    attrs = product.attributes if isinstance(product.attributes, dict) else {}
    specs: List[str] = []

    if attrs.get('display_inch') is not None:
        specs.append(f"{attrs['display_inch']}\" display")
    elif attrs.get('fits_inch') is not None:
        specs.append(f"Fits up to {attrs['fits_inch']}\"")

    if attrs.get('ports') and isinstance(attrs['ports'], list):
        ports_str = ', '.join(str(p) for p in attrs['ports'][:3])
        specs.append(ports_str)
    elif attrs.get('interface'):
        specs.append(str(attrs['interface']))
    elif attrs.get('connection'):
        specs.append(str(attrs['connection']))
    elif attrs.get('connector'):
        specs.append(str(attrs['connector']))

    if attrs.get('min_charge_w'):
        pd_label = 'PD' if attrs.get('pd_supported') else 'proprietary power'
        specs.append(f"{attrs['min_charge_w']}W {pd_label}")
    elif attrs.get('power_w'):
        specs.append(f"{attrs['power_w']}W output")
    elif attrs.get('capacity_gb'):
        cap = int(attrs['capacity_gb'])
        specs.append(f"{cap // 1000}TB" if cap >= 1000 and cap % 1000 == 0 else f"{cap}GB")
    elif attrs.get('dpi'):
        specs.append(f"{attrs['dpi']} DPI")
    elif attrs.get('dac_bit'):
        specs.append(f"{attrs['dac_bit']}-bit DAC")
    elif attrs.get('anc_db'):
        specs.append(f"{attrs['anc_db']}dB ANC")

    if attrs.get('requires_dp_alt_mode'):
        specs.append('Needs DP Alt Mode')
    if attrs.get('requires_thunderbolt'):
        specs.append('Needs Thunderbolt 4')

    return specs[:3]


def serialize_canvas_product(product: Product) -> Dict[str, Any]:
    """Serialize an active Product model instance for CartIQ Canvas discovery & nodes."""
    return {
        'product_id': product.id,
        'sku': product.sku,
        'name': product.name,
        'brand': product.brand,
        'slug': product.slug,
        'category': product.category.name,
        'category_slug': product.category.slug,
        'role': product.role,
        'price_paise': product.price_paise,
        'formatted_price': product.formatted_price,
        'stock': product.stock,
        'in_stock': product.in_stock,
        'rating': float(product.rating),
        'image_url': product.display_image_url,
        'description': product.description,
        'attributes': product.attributes if isinstance(product.attributes, dict) else {},
        'specs_summary': _extract_specs_summary(product),
    }


def _build_dataset_presets(active_by_sku: Dict[str, Product]) -> List[Dict[str, Any]]:
    """
    Generate live demonstration scenarios tailored to whichever dataset is mounted
    (80-SKU Exhibition ecosystem OR 15-SKU Academic baseline).
    Only emits presets whose SKUs all exist and are active in the current database.
    """
    presets: List[Dict[str, Any]] = []

    if 'NV-LP01' in active_by_sku:
        candidates = [
            {
                'id': 'exhibition-tight-repair',
                'label': 'Tight Budget Repair',
                'description': 'Over-budget creator build saved via smart substitutions.',
                'goal': GOAL_CODING,
                'strategy': STRATEGY_MAX_SAVINGS,
                'algorithm': SEARCH_ALGO_BACKTRACKING,
                'budget_paise': 80000 * 100,
                'items': [
                    {'sku': 'NV-LP02', 'qty': 1, 'locked': True},
                    {'sku': 'AT-HB01', 'qty': 1, 'locked': False},
                    {'sku': 'AT-ST02', 'qty': 1, 'locked': False},
                    {'sku': 'GL-MS03', 'qty': 1, 'locked': False},
                ],
            },
            {
                'id': 'exhibition-locked-defense',
                'label': 'Locked Flagship Preservation',
                'description': 'Locked FORGE rig + mouse preserved while optimizing unlocked slots.',
                'goal': GOAL_GAMING,
                'strategy': STRATEGY_BALANCED_VALUE,
                'algorithm': SEARCH_ALGO_BACKTRACKING,
                'budget_paise': 92000 * 100,
                'items': [
                    {'sku': 'FG-LP01', 'qty': 1, 'locked': True},
                    {'sku': 'FG-MS02', 'qty': 1, 'locked': True},
                    {'sku': 'FG-ST02', 'qty': 1, 'locked': False},
                    {'sku': 'VL-HB03', 'qty': 1, 'locked': False},
                ],
            },
            {
                'id': 'exhibition-compat-default-deny',
                'label': 'Incompatible & Default-Deny',
                'description': 'Exposes USB-A mismatch, missing TB4, and unverified Default-Deny gear.',
                'goal': GOAL_CODING,
                'strategy': STRATEGY_BALANCED_VALUE,
                'algorithm': SEARCH_ALGO_BACKTRACKING,
                'budget_paise': 82000 * 100,
                'items': [
                    {'sku': 'NV-LP01', 'qty': 1, 'locked': True},
                    {'sku': 'PL-MS01', 'qty': 1, 'locked': False},
                    {'sku': 'VL-HB04', 'qty': 1, 'locked': False},
                    {'sku': 'GL-AC02', 'qty': 1, 'locked': False},
                ],
            },
            {
                'id': 'exhibition-photography-suite',
                'label': 'Media Field Suite',
                'description': 'Calibrated creator rig with UHS-II SD & missing sleeve alert.',
                'goal': GOAL_PHOTOGRAPHY,
                'strategy': STRATEGY_MAX_SUITABILITY,
                'algorithm': SEARCH_ALGO_BACKTRACKING,
                'budget_paise': 105000 * 100,
                'items': [
                    {'sku': 'AT-LP01', 'qty': 1, 'locked': True},
                    {'sku': 'AT-ST04', 'qty': 1, 'locked': False},
                    {'sku': 'AT-MS01', 'qty': 1, 'locked': False},
                ],
            },
            {
                'id': 'exhibition-impossible-budget',
                'label': 'Impossible Budget Proof',
                'description': 'Proves mathematically when no compatible goal setup can fit ₹25,000.',
                'goal': GOAL_CODING,
                'strategy': STRATEGY_MAX_SAVINGS,
                'algorithm': SEARCH_ALGO_BACKTRACKING,
                'budget_paise': 25000 * 100,
                'items': [
                    {'sku': 'NV-LP01', 'qty': 1, 'locked': True},
                ],
            },
        ]
    else:
        candidates = [
            {
                'id': 'academic-tight-rescue',
                'label': 'Tight Budget Rescue',
                'description': 'Over-budget setup trimmed cleanly while locking the primary laptop.',
                'goal': GOAL_CODING,
                'strategy': STRATEGY_MAX_SAVINGS,
                'algorithm': SEARCH_ALGO_BACKTRACKING,
                'budget_paise': 62000 * 100,
                'items': [
                    {'sku': 'L1', 'qty': 1, 'locked': True},
                    {'sku': 'M3', 'qty': 1, 'locked': False},
                    {'sku': 'B2', 'qty': 1, 'locked': False},
                    {'sku': 'H1', 'qty': 1, 'locked': False},
                ],
            },
            {
                'id': 'academic-locked-protection',
                'label': 'Locked Item Protection',
                'description': 'Preserves locked L2 laptop + M2 mouse while replacing unlocked accessories.',
                'goal': GOAL_HOME_OFFICE,
                'strategy': STRATEGY_BALANCED_VALUE,
                'algorithm': SEARCH_ALGO_BACKTRACKING,
                'budget_paise': 80000 * 100,
                'items': [
                    {'sku': 'L2', 'qty': 1, 'locked': True},
                    {'sku': 'M2', 'qty': 1, 'locked': True},
                    {'sku': 'B2', 'qty': 1, 'locked': False},
                ],
            },
            {
                'id': 'academic-compat-conflict',
                'label': 'Incompatible Accessories',
                'description': 'Highlights 13.3" sleeve & Lightning connector mismatches on L1.',
                'goal': GOAL_CODING,
                'strategy': STRATEGY_BALANCED_VALUE,
                'algorithm': SEARCH_ALGO_BACKTRACKING,
                'budget_paise': 70000 * 100,
                'items': [
                    {'sku': 'L1', 'qty': 1, 'locked': True},
                    {'sku': 'B3', 'qty': 1, 'locked': False},
                    {'sku': 'CB1', 'qty': 1, 'locked': False},
                ],
            },
            {
                'id': 'academic-impossible-budget',
                'label': 'Impossible Budget Proof',
                'description': 'Shows proven infeasibility under ₹30,000 for essential coding coverage.',
                'goal': GOAL_CODING,
                'strategy': STRATEGY_MAX_SAVINGS,
                'algorithm': SEARCH_ALGO_BACKTRACKING,
                'budget_paise': 30000 * 100,
                'items': [
                    {'sku': 'L1', 'qty': 1, 'locked': True},
                ],
            },
        ]

    for preset in candidates:
        if all(item['sku'] in active_by_sku for item in preset['items']):
            presets.append(preset)
    return presets


def get_canvas_catalogue_payload() -> Dict[str, Any]:
    """Build initial bootstrap configuration for the CartIQ Canvas frontend."""
    categories = list(Category.objects.all().order_by('name'))
    products = list(
        Product.objects.filter(active=True)
        .select_related('category')
        .order_by('-role', 'category__name', 'price', 'sku')
    )
    active_by_sku = {p.sku: p for p in products}

    goals_payload = []
    for key, profile in GOAL_PROFILES.items():
        goals_payload.append({
            'key': key,
            'name': profile['name'],
            'description': profile['description'],
            'essential_categories': list(profile['essential_categories']),
            'preferred_categories': list(profile['preferred_categories']),
            'optional_categories': list(profile['optional_categories']),
            'min_specs': profile.get('min_specs', {}),
        })

    return {
        'categories': [
            {'id': c.id, 'name': c.name, 'slug': c.slug, 'description': c.description}
            for c in categories
        ],
        'products': [serialize_canvas_product(p) for p in products],
        'goals': goals_payload,
        'strategies': STRATEGY_METADATA,
        'algorithms': ALGORITHM_METADATA,
        'presets': _build_dataset_presets(active_by_sku),
        'dataset_mode': 'exhibition' if 'NV-LP01' in active_by_sku else 'academic',
        'product_count': len(products),
        'default_budget_paise': DEFAULT_CANVAS_BUDGET_PAISE,
    }


def serialize_user_cart_snapshot(cart: Optional[Cart]) -> Dict[str, Any]:
    """Serialize an authenticated user's Cart for safe read-only 'Load My Cart' bootstrap."""
    if cart is None:
        return {
            'has_items': False,
            'items': [],
            'locked_skus': [],
            'budget_paise': DEFAULT_CANVAS_BUDGET_PAISE,
            'cart_fingerprint': '',
        }

    items = list(cart.items.select_related('product', 'product__category').order_by('-product__role', 'id'))
    return {
        'has_items': len(items) > 0,
        'items': [
            {
                'sku': item.product.sku,
                'qty': item.quantity,
                'locked': bool(item.locked),
            }
            for item in items
            if item.product.active
        ],
        'locked_skus': [item.product.sku for item in items if item.product.active and item.locked],
        'budget_paise': int(cart.budget * 100) if cart.budget is not None else None,
        'cart_fingerprint': generate_cart_fingerprint(cart),
    }


def validate_canvas_inputs(data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Validate and normalize common Canvas JSON request parameters.
    Returns (cleaned_dict, error_message).
    """
    raw_items = data.get('items', [])
    if not isinstance(raw_items, list):
        return None, 'items must be a JSON array.'
    if len(raw_items) > MAX_DRAFT_ITEMS:
        return None, f'Canvas draft cannot contain more than {MAX_DRAFT_ITEMS} distinct items.'

    cleaned_items: List[Dict[str, Any]] = []
    seen_skus = set()
    for idx, entry in enumerate(raw_items):
        if not isinstance(entry, dict):
            return None, f'items[{idx}] must be an object with sku, qty, and locked fields.'
        sku = entry.get('sku')
        if not isinstance(sku, str) or not sku.strip():
            return None, f'items[{idx}].sku must be a non-empty string.'
        sku = sku.strip()
        if sku in seen_skus:
            return None, f'Duplicate SKU "{sku}" in Canvas draft.'
        seen_skus.add(sku)

        raw_qty = entry.get('qty', 1)
        if isinstance(raw_qty, bool) or not isinstance(raw_qty, int):
            return None, f'items[{idx}].qty must be an integer.'
        if raw_qty < 1 or raw_qty > MAX_ITEM_QTY:
            return None, f'items[{idx}].qty must be between 1 and {MAX_ITEM_QTY}.'

        raw_locked = entry.get('locked', False)
        if not isinstance(raw_locked, bool):
            return None, f'items[{idx}].locked must be a boolean.'

        cleaned_items.append({
            'sku': sku,
            'qty': raw_qty,
            'locked': raw_locked,
        })

    goal_key = data.get('goal', GOAL_CODING)
    if not isinstance(goal_key, str) or goal_key not in GOAL_PROFILES:
        return None, f'Invalid goal "{goal_key}". Choose from: {", ".join(VALID_GOALS)}.'

    strategy = data.get('strategy', STRATEGY_BALANCED_VALUE)
    if not isinstance(strategy, str) or strategy not in VALID_STRATEGIES:
        return None, f'Invalid strategy "{strategy}". Choose from: {", ".join(VALID_STRATEGIES)}.'

    algorithm = data.get('algorithm', SEARCH_ALGO_BACKTRACKING)
    if not isinstance(algorithm, str) or algorithm not in VALID_ALGORITHMS:
        return None, f'Invalid algorithm "{algorithm}". Choose from: {", ".join(VALID_ALGORITHMS)}.'

    budget_paise = data.get('budget_paise', None)
    if budget_paise is not None:
        if isinstance(budget_paise, bool) or not isinstance(budget_paise, int):
            return None, 'budget_paise must be an integer or null.'
        if budget_paise < 10000 or budget_paise > 10_000_000_00:
            return None, 'Budget must be between ₹100 (10,000 paise) and ₹1,00,00,000.'

    preserve_primary = data.get('preserve_primary', False)
    if not isinstance(preserve_primary, bool):
        return None, 'preserve_primary must be a boolean.'

    return {
        'items': cleaned_items,
        'goal_key': goal_key,
        'strategy': strategy,
        'algorithm': algorithm,
        'budget_paise': budget_paise,
        'preserve_primary': preserve_primary,
    }, None


def _compute_draft_fingerprint(
    resolved_items: List[Dict[str, Any]],
    goal_key: str,
    strategy: str,
    budget_paise: Optional[int],
) -> str:
    """Compute a deterministic live-state hash for stale-response & staleness detection."""
    sorted_parts = sorted(
        f"{item['product'].sku}:{item['qty']}:{int(item['locked'])}:{item['product'].price_paise}:{item['product'].stock}"
        for item in resolved_items
    )
    raw = f"{goal_key}|{strategy}|{budget_paise}|" + "|".join(sorted_parts)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()[:24]


def _check_min_specs(primary: Optional[Product], min_specs: Dict[str, Any]) -> Dict[str, Any]:
    """Evaluate goal minimum specs on the selected primary product cleanly."""
    if not min_specs:
        return {'satisfied': True, 'missing': [], 'message': 'No special hardware port mandates.'}
    if primary is None:
        return {'satisfied': False, 'missing': list(min_specs.keys()), 'message': 'Select a primary device to check hardware specs.'}

    attrs = primary.attributes if isinstance(primary.attributes, dict) else {}
    missing: List[str] = []
    for k, expected in min_specs.items():
        val = attrs.get(k)
        if isinstance(expected, list):
            if isinstance(val, list):
                if not any(req in val for req in expected):
                    missing.append(f"{k}: needs {' / '.join(str(x) for x in expected)}")
            elif str(val) not in expected:
                missing.append(f"{k}: needs {' / '.join(str(x) for x in expected)}")
        elif val != expected:
            missing.append(f"{k}: needs {expected}")

    if missing:
        return {
            'satisfied': False,
            'missing': missing,
            'message': f"Primary lacks goal-preferred spec ({'; '.join(missing)}).",
        }
    return {'satisfied': True, 'missing': [], 'message': 'Primary satisfies goal hardware specification.'}


def evaluate_canvas_draft(
    cleaned_items: List[Dict[str, Any]],
    goal_key: str,
    strategy: str,
    budget_paise: Optional[int] = None,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Evaluate an independent Canvas setup draft against live DB stock, prices,
    compatibility rules, budget ceiling, and goal requirements.
    Never mutates Cart or CartItem.
    """
    all_active_products = list(
        Product.objects.filter(active=True).select_related('category').order_by('price', 'sku')
    )
    active_by_sku = {p.sku: p for p in all_active_products}
    all_categories = {c.slug: c.name for c in Category.objects.all()}

    resolved: List[Dict[str, Any]] = []
    for entry in cleaned_items:
        prod = active_by_sku.get(entry['sku'])
        if prod is None:
            return None, f"Product SKU '{entry['sku']}' is unavailable or inactive."
        resolved.append({
            'product': prod,
            'qty': entry['qty'],
            'locked': entry['locked'],
            'line_total_paise': prod.price_paise * entry['qty'],
        })

    # Single bulk compatibility check across all active items
    compat_checker = RequestCompatibilityChecker(all_active_products)

    primary_entries = [item for item in resolved if item['product'].role == Product.ROLE_PRIMARY]
    has_single_primary = len(primary_entries) == 1
    multiple_primaries = len(primary_entries) > 1
    primary_product = primary_entries[0]['product'] if has_single_primary else None

    draft_skus = {item['product'].sku for item in resolved}
    total_cost_paise = sum(item['line_total_paise'] for item in resolved)
    budget_status = classify_budget_status(total_cost_paise, budget_paise, item_count=len(resolved))
    remaining_paise = budget_status['remaining_paise']
    over_budget_paise = abs(remaining_paise) if (remaining_paise is not None and remaining_paise < 0) else 0
    budget_status['status'] = budget_status['budget_status']
    budget_status['label'] = budget_status['budget_status_label']
    budget_status['over_budget_by_paise'] = over_budget_paise
    budget_status['formatted_remaining'] = budget_status['remaining_inr']
    budget_status['formatted_over_budget_by'] = format_inr_paise(over_budget_paise)

    nodes: List[Dict[str, Any]] = []
    verified_compat_count = 0
    incompatible_count = 0
    unknown_count = 0
    stock_issue_count = 0
    accessory_count = 0
    conflict_details: List[Dict[str, Any]] = []

    for item in resolved:
        prod = item['product']
        qty = item['qty']
        stock_ok = prod.stock >= qty
        if not stock_ok:
            stock_issue_count += 1

        swap_alternatives: List[Dict[str, Any]] = []
        if prod.role == Product.ROLE_PRIMARY:
            if multiple_primaries:
                edge_status = 'conflict'
                edge_compat = False
                edge_reason = 'Multiple primary devices selected; single-primary setup recommended.'
                conflict_details.append({'sku': prod.sku, 'name': prod.name, 'status': 'conflict', 'reason': edge_reason})
            else:
                edge_status = 'primary'
                edge_compat = True
                edge_reason = 'Anchor device for compatibility checks.'
        else:
            accessory_count += 1
            if multiple_primaries:
                edge_status = STATUS_UNKNOWN
                edge_compat = False
                edge_reason = 'Resolve multiple primary devices before verifying compatibility.'
                unknown_count += 1
            elif primary_product is None:
                edge_status = 'no_primary'
                edge_compat = False
                edge_reason = 'Add a primary device to verify compatibility.'
                unknown_count += 1
            else:
                is_ok, status_code, reason = compat_checker.check(primary_product, prod)
                edge_compat = is_ok
                edge_status = status_code
                edge_reason = reason
                if status_code == STATUS_COMPATIBLE:
                    verified_compat_count += 1
                elif status_code == STATUS_INCOMPATIBLE:
                    incompatible_count += 1
                    conflict_details.append({'sku': prod.sku, 'name': prod.name, 'status': status_code, 'reason': reason})
                else:
                    unknown_count += 1
                    conflict_details.append({'sku': prod.sku, 'name': prod.name, 'status': STATUS_UNKNOWN, 'reason': reason})

                # Provide deterministic same-category compatible swaps when conflicted or expensive
                if not is_ok or not stock_ok or (remaining_paise is not None and remaining_paise < 0):
                    alts = [
                        cand for cand in all_active_products
                        if cand.category_id == prod.category_id
                        and cand.role == Product.ROLE_ACCESSORY
                        and cand.stock >= qty
                        and cand.sku not in draft_skus
                        and compat_checker.is_compatible(primary_product, cand)
                    ]
                    alts.sort(key=lambda c: (c.price_paise, -float(c.rating), c.sku))
                    for alt in alts[:3]:
                        delta_paise = (alt.price_paise * qty) - item['line_total_paise']
                        swap_alternatives.append({
                            'sku': alt.sku,
                            'name': alt.name,
                            'price_paise': alt.price_paise,
                            'formatted_price': alt.formatted_price,
                            'delta_paise': delta_paise,
                            'formatted_delta': format_inr_paise(abs(delta_paise)),
                            'saves_money': delta_paise < 0,
                            'rating': float(alt.rating),
                        })

        node_data = serialize_canvas_product(prod)
        node_data.update({
            'qty': qty,
            'locked': item['locked'],
            'line_total_paise': item['line_total_paise'],
            'formatted_line_total': format_inr_paise(item['line_total_paise']),
            'stock_sufficient': stock_ok,
            'compat_status': edge_status,
            'compatible': edge_compat,
            'compat_reason': edge_reason,
            'swap_alternatives': swap_alternatives,
        })
        nodes.append(node_data)

    # Goal coverage & missing essentials
    profile = GOAL_PROFILES[goal_key]
    skus_by_cat: Dict[str, List[str]] = {}
    for item in resolved:
        cslug = item['product'].category.slug
        skus_by_cat.setdefault(cslug, []).append(item['product'].sku)

    def _slot_list(slugs: List[str]) -> List[Dict[str, Any]]:
        out = []
        for s in slugs:
            matched_skus = skus_by_cat.get(s, [])
            out.append({
                'slug': s,
                'name': all_categories.get(s, s.replace('-', ' ').title()),
                'covered': len(matched_skus) > 0,
                'covered_by_skus': matched_skus,
            })
        return out

    essential_slots = _slot_list(profile['essential_categories'])
    preferred_slots = _slot_list(profile['preferred_categories'])
    optional_slots = _slot_list(profile['optional_categories'])
    missing_essentials = [
        {'slug': slot['slug'], 'name': slot['name']}
        for slot in essential_slots if not slot['covered']
    ]

    # Discovery compatibility matrix for all accessories against current primary
    discovery_compatibility: Dict[str, Dict[str, Any]] = {}
    for prod in all_active_products:
        if prod.role == Product.ROLE_PRIMARY:
            discovery_compatibility[prod.sku] = {
                'status': 'primary',
                'compatible': True,
                'reason': 'Primary anchor device',
            }
        elif primary_product is not None:
            is_ok, status_code, reason = compat_checker.check(primary_product, prod)
            discovery_compatibility[prod.sku] = {
                'status': status_code,
                'compatible': is_ok,
                'reason': reason,
            }
        elif multiple_primaries:
            discovery_compatibility[prod.sku] = {
                'status': STATUS_UNKNOWN,
                'compatible': False,
                'reason': 'Multiple primaries in setup; keep one primary to verify.',
            }
        else:
            discovery_compatibility[prod.sku] = {
                'status': 'no_primary',
                'compatible': False,
                'reason': 'Select a laptop first to verify compatibility.',
            }

    # Explainable Pandas-ranked compatible addition suggestions
    suggestions: List[Dict[str, Any]] = []
    suggestions_status = 'ready'
    suggestions_message = ''

    if primary_product is None:
        suggestions_status = 'no_primary' if not multiple_primaries else 'multiple_primaries'
        suggestions_message = (
            'Keep one primary device to rank compatible accessories.'
            if multiple_primaries
            else 'Add a primary device to inspect explainable compatible recommendations.'
        )
    elif budget_paise is not None and (remaining_paise is None or remaining_paise <= 0):
        suggestions_status = 'budget_exhausted'
        suggestions_message = 'Budget has zero remaining headroom. Optimize setup or unlock items to free margin.'
    else:
        rules = list(
            RecommendationRule.objects.filter(source=primary_product).select_related('target')
        )
        rules_by_target: Dict[int, RecommendationRule] = {}
        for r in sorted(rules, key=lambda x: (-x.priority, x.pk)):
            if r.target_id not in rules_by_target:
                rules_by_target[r.target_id] = r

        eligible_rows: List[Dict[str, Any]] = []
        for acc in all_active_products:
            if acc.role != Product.ROLE_ACCESSORY or acc.sku in draft_skus or acc.stock < 1:
                continue
            is_ok, _, compat_reason = compat_checker.check(primary_product, acc)
            if not is_ok:
                continue
            rule = rules_by_target.get(acc.id)
            if not rule:
                continue
            if budget_paise is not None and acc.price_paise > remaining_paise:
                continue
            eligible_rows.append({
                'product_id': acc.id,
                'sku': acc.sku,
                'name': acc.name,
                'category': acc.category.name,
                'category_slug': acc.category.slug,
                'price_paise': acc.price_paise,
                'price_inr': acc.price_paise // 100,
                'stock': acc.stock,
                'rating': float(acc.rating),
                'priority': rule.priority,
                'rule_reason': rule.reason,
                'compat_reason': compat_reason,
                'compatible': True,
                'image_url': acc.display_image_url,
            })

        enforce_budget = budget_paise is not None
        ranked, _ = score_eligible_recommendations(
            eligible_rows=eligible_rows,
            remaining_paise=remaining_paise,
            weights=DEFAULT_WEIGHTS,
            limit=8,
            enforce_budget=enforce_budget,
        )
        for rec in ranked:
            rec['formatted_price'] = format_inr_paise(rec['price_paise'])
            rec['budget_mode'] = 'within_budget' if enforce_budget else 'no_budget_ceiling'
        suggestions = ranked
        if not suggestions:
            suggestions_status = 'no_candidates'
            suggestions_message = 'No additional curated compatible accessories fit your remaining budget.'
        else:
            suggestions_message = (
                f'Showing top {len(suggestions)} compatible suggestions within ₹{format_inr_paise(remaining_paise)} remaining.'
                if enforce_budget
                else f'Showing top {len(suggestions)} compatible suggestions (set a budget target to filter by affordability).'
            )

    draft_fingerprint = _compute_draft_fingerprint(resolved, goal_key, strategy, budget_paise)
    draft_sync_key = f"{goal_key}|{strategy}|{budget_paise if budget_paise is not None else 'null'}|" + "|".join(
        sorted(f"{item['product'].sku}:{item['qty']}:{1 if item['locked'] else 0}" for item in resolved)
    )
    min_specs_status = _check_min_specs(primary_product, profile.get('min_specs', {}))

    all_compatible = (
        has_single_primary
        and incompatible_count == 0
        and unknown_count == 0
        and stock_issue_count == 0
    )

    return {
        'status': 'ok',
        'draft_fingerprint': draft_fingerprint,
        'draft_sync_key': draft_sync_key,
        'goal': {
            'key': goal_key,
            'name': profile['name'],
            'description': profile['description'],
            'min_specs_status': min_specs_status,
        },
        'strategy': strategy,
        'nodes': nodes,
        'primary_sku': primary_product.sku if primary_product else None,
        'multiple_primaries': multiple_primaries,
        'total_cost_paise': total_cost_paise,
        'formatted_total': format_inr_paise(total_cost_paise),
        'budget_paise': budget_paise,
        'formatted_budget': format_inr_paise(budget_paise) if budget_paise is not None else None,
        'budget_status': budget_status,
        'locked_skus': [item['product'].sku for item in resolved if item['locked']],
        'compatibility_summary': {
            'verified_compatible': verified_compat_count,
            'incompatible': incompatible_count,
            'unknown': unknown_count,
            'total_accessories': accessory_count,
            'stock_issues': stock_issue_count,
            'all_compatible': all_compatible,
            'conflicts': conflict_details,
        },
        'goal_coverage': {
            'essential_categories': essential_slots,
            'preferred_categories': preferred_slots,
            'optional_categories': optional_slots,
            'missing_essentials': missing_essentials,
            'essentials_satisfied': len(missing_essentials) == 0,
        },
        'suggestions_status': suggestions_status,
        'suggestions_message': suggestions_message,
        'suggestions': suggestions,
        'discovery_compatibility': discovery_compatibility,
    }, None


def build_canvas_optimization_preview(
    cleaned_items: List[Dict[str, Any]],
    goal_key: str,
    strategy: str,
    algorithm: str,
    budget_paise: Optional[int],
    preserve_primary: bool = False,
    node_limit: int = 10000,
    timeout_seconds: float = 2.0,
) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Generate an explainable, non-mutating before/after Canvas optimization preview.
    Respects all user locks (and optionally preserves current primary), computes exact
    integer paise diffs (retained, substituted, added, removed), and transparently marks
    exact_optimal, truncated_feasible, truncated_infeasible, proven_infeasible, or greedy statuses.
    """
    if budget_paise is None:
        return {
            'status': 'no_budget',
            'feasible': False,
            'message': 'Set a budget target before running setup optimization.',
            'draft_fingerprint': '',
        }, None

    before_eval, err = evaluate_canvas_draft(
        cleaned_items=cleaned_items,
        goal_key=goal_key,
        strategy=strategy,
        budget_paise=budget_paise,
    )
    if err or before_eval is None:
        return None, err or 'Unable to evaluate setup.'

    before_nodes = before_eval['nodes']
    before_by_sku = {n['sku']: n for n in before_nodes}
    before_total_paise = before_eval['total_cost_paise']

    # Determine locked SKUs, applying optional preserve_primary lock when single primary exists
    effective_locked: List[str] = []
    seen_locked = set()
    for n in before_nodes:
        should_lock = bool(n['locked']) or (preserve_primary and n['role'] == Product.ROLE_PRIMARY and not before_eval['multiple_primaries'])
        if should_lock and n['sku'] not in seen_locked:
            seen_locked.add(n['sku'])
            effective_locked.append(n['sku'])

    # Check locked stock & multi-quantity surcharges for locked items (since optimizer uses qty=1/slot)
    extra_locked_paise = 0
    locked_qty_map: Dict[str, int] = {}
    for sku in effective_locked:
        n = before_by_sku[sku]
        if not n['stock_sufficient']:
            return {
                'status': STATUS_PROVEN_INFEASIBLE,
                'search_status': STATUS_PROVEN_INFEASIBLE,
                'feasible': False,
                'is_truncated': False,
                'draft_fingerprint': before_eval['draft_fingerprint'],
                'before_total_paise': before_total_paise,
                'formatted_before_total': format_inr_paise(before_total_paise),
                'budget_paise': budget_paise,
                'formatted_budget': format_inr_paise(budget_paise),
                'reason': f"Locked item {n['sku']} ({n['name']}) requires {n['qty']} units, but only {n['stock']} in stock.",
                'diff': {'retained': [], 'substituted': [], 'added': [], 'removed': []},
            }, None
        locked_qty_map[sku] = n['qty']
        if n['qty'] > 1:
            extra_locked_paise += (n['qty'] - 1) * n['price_paise']

    search_budget_paise = budget_paise - extra_locked_paise
    if search_budget_paise < 10000:
        return {
            'status': STATUS_PROVEN_INFEASIBLE,
            'search_status': STATUS_PROVEN_INFEASIBLE,
            'feasible': False,
            'is_truncated': False,
            'draft_fingerprint': before_eval['draft_fingerprint'],
            'before_total_paise': before_total_paise,
            'formatted_before_total': format_inr_paise(before_total_paise),
            'budget_paise': budget_paise,
            'formatted_budget': format_inr_paise(budget_paise),
            'reason': 'Locked multi-quantity items leave insufficient remaining budget for an essential setup.',
            'diff': {'retained': [], 'substituted': [], 'added': [], 'removed': []},
        }, None

    opt_result = optimize_goal_setup(
        goal_key=goal_key,
        budget_paise=search_budget_paise,
        strategy=strategy,
        search_algorithm=algorithm,
        locked_product_skus=effective_locked if effective_locked else None,
        node_limit=node_limit,
        timeout_seconds=timeout_seconds,
    )

    search_status = opt_result.get('search_status', opt_result.get('status', STATUS_PROVEN_INFEASIBLE))
    is_truncated = bool(opt_result.get('is_truncated', False))

    if not opt_result.get('feasible'):
        return {
            'status': search_status,
            'search_status': search_status,
            'feasible': False,
            'is_truncated': is_truncated,
            'draft_fingerprint': before_eval['draft_fingerprint'],
            'before_total_paise': before_total_paise,
            'formatted_before_total': format_inr_paise(before_total_paise),
            'budget_paise': budget_paise,
            'formatted_budget': format_inr_paise(budget_paise),
            'execution_time_ms': opt_result.get('execution_time_ms', 0.0),
            'nodes_explored': opt_result.get('nodes_explored', 0),
            'reason': opt_result.get('reason', 'No feasible setup could be constructed within constraints.'),
            'diff': {'retained': [], 'substituted': [], 'added': [], 'removed': []},
        }, None

    # Reconstruct proposed items honoring locked quantities
    proposed_items: List[Dict[str, Any]] = []
    after_by_sku: Dict[str, Dict[str, Any]] = {}
    after_total_paise = 0

    for item in opt_result.get('products', []):
        sku = item['sku']
        qty = locked_qty_map.get(sku, 1)
        is_locked = sku in seen_locked
        line_total = item['price_paise'] * qty
        after_total_paise += line_total
        entry = {
            'sku': sku,
            'name': item['name'],
            'category': item['category'],
            'category_slug': item['category_slug'],
            'role': item['role'],
            'price_paise': item['price_paise'],
            'formatted_price': format_inr_paise(item['price_paise']),
            'qty': qty,
            'line_total_paise': line_total,
            'formatted_line_total': format_inr_paise(line_total),
            'locked': is_locked,
            'rating': item['rating'],
        }
        proposed_items.append(entry)
        after_by_sku[sku] = entry

    # Deterministic Before/After diff: retained, substituted (same category), added, removed
    retained: List[Dict[str, Any]] = []
    unmatched_before_by_cat: Dict[str, List[Dict[str, Any]]] = {}
    unmatched_after_by_cat: Dict[str, List[Dict[str, Any]]] = {}

    for b in before_nodes:
        sku = b['sku']
        if sku in after_by_sku:
            a = after_by_sku[sku]
            retained.append({
                'sku': sku,
                'name': b['name'],
                'category': b['category'],
                'qty': a['qty'],
                'line_total_paise': a['line_total_paise'],
                'formatted_line_total': a['formatted_line_total'],
                'locked': a['locked'],
            })
        else:
            unmatched_before_by_cat.setdefault(b['category_slug'], []).append(b)

    for a in proposed_items:
        sku = a['sku']
        if sku not in before_by_sku:
            unmatched_after_by_cat.setdefault(a['category_slug'], []).append(a)

    substituted: List[Dict[str, Any]] = []
    removed: List[Dict[str, Any]] = []
    added: List[Dict[str, Any]] = []

    all_diff_cats = sorted(set(unmatched_before_by_cat.keys()) | set(unmatched_after_by_cat.keys()))
    for cat_slug in all_diff_cats:
        b_list = sorted(unmatched_before_by_cat.get(cat_slug, []), key=lambda x: x['sku'])
        a_list = sorted(unmatched_after_by_cat.get(cat_slug, []), key=lambda x: x['sku'])
        pair_count = min(len(b_list), len(a_list))
        for idx in range(pair_count):
            old_item = b_list[idx]
            new_item = a_list[idx]
            delta_paise = new_item['line_total_paise'] - old_item['line_total_paise']
            substituted.append({
                'category': old_item['category'],
                'from_sku': old_item['sku'],
                'from_name': old_item['name'],
                'from_total_paise': old_item['line_total_paise'],
                'formatted_from_total': old_item['formatted_line_total'],
                'to_sku': new_item['sku'],
                'to_name': new_item['name'],
                'to_total_paise': new_item['line_total_paise'],
                'formatted_to_total': new_item['formatted_line_total'],
                'delta_paise': delta_paise,
                'formatted_delta': format_inr_paise(abs(delta_paise)),
                'cost_reduced': delta_paise < 0,
                'reason': (
                    old_item['compat_reason']
                    if old_item['compat_status'] in (STATUS_INCOMPATIBLE, STATUS_UNKNOWN)
                    else f'Aligned with {strategy.replace("_", " ")} strategy'
                ),
            })
        for old_item in b_list[pair_count:]:
            removed.append({
                'sku': old_item['sku'],
                'name': old_item['name'],
                'category': old_item['category'],
                'line_total_paise': old_item['line_total_paise'],
                'formatted_line_total': old_item['formatted_line_total'],
                'reason': (
                    old_item['compat_reason']
                    if old_item['compat_status'] in (STATUS_INCOMPATIBLE, STATUS_UNKNOWN)
                    else 'Omitted to satisfy budget or category constraints'
                ),
            })
        for new_item in a_list[pair_count:]:
            added.append({
                'sku': new_item['sku'],
                'name': new_item['name'],
                'category': new_item['category'],
                'line_total_paise': new_item['line_total_paise'],
                'formatted_line_total': new_item['formatted_line_total'],
                'reason': 'Added to satisfy goal essentials or compatibility fit',
            })

    cost_delta_paise = before_total_paise - after_total_paise  # >0 means setup became cheaper
    remaining_budget_paise = budget_paise - after_total_paise

    # Re-evaluate proposed combination explicitly so inspector badge guarantees match
    proposed_draft_items = [
        {'sku': p['sku'], 'qty': p['qty'], 'locked': p['locked']}
        for p in proposed_items
    ]
    proposed_budget_status = classify_budget_status(after_total_paise, budget_paise, item_count=len(proposed_items))

    return {
        'status': search_status,
        'search_status': search_status,
        'feasible': True,
        'is_truncated': is_truncated,
        'optimality_note': (
            'Search reached bounded node/time limit; feasible solution shown, global optimality is not guaranteed.'
            if is_truncated
            else (
                'Exact optimum verified within bounded search.'
                if search_status == STATUS_EXACT_OPTIMAL
                else 'Heuristic solution computed via deterministic greedy baseline.'
            )
        ),
        'draft_fingerprint': before_eval['draft_fingerprint'],
        'goal_key': goal_key,
        'strategy': strategy,
        'algorithm': algorithm,
        'before_total_paise': before_total_paise,
        'formatted_before_total': format_inr_paise(before_total_paise),
        'after_total_paise': after_total_paise,
        'formatted_after_total': format_inr_paise(after_total_paise),
        'cost_reduction_paise': cost_delta_paise,
        'formatted_cost_reduction': format_inr_paise(abs(cost_delta_paise)),
        'cost_decreased': cost_delta_paise > 0,
        'cost_increased': cost_delta_paise < 0,
        'remaining_budget_paise': remaining_budget_paise,
        'formatted_remaining_budget': format_inr_paise(remaining_budget_paise),
        'budget_paise': budget_paise,
        'formatted_budget': format_inr_paise(budget_paise),
        'proposed_budget_status': proposed_budget_status,
        'objective_score': opt_result.get('objective_score'),
        'total_utility': opt_result.get('total_utility'),
        'execution_time_ms': opt_result.get('execution_time_ms', 0.0),
        'nodes_explored': opt_result.get('nodes_explored', 0),
        'explanation': opt_result.get('explanation', {}),
        'diff': {
            'retained': retained,
            'substituted': substituted,
            'added': added,
            'removed': removed,
        },
        'proposed_draft_items': proposed_draft_items,
        'proposed_items': proposed_items,
    }, None
