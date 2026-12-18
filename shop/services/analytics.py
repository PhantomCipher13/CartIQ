"""
Cart analytics service (Phase 03).

Computes cart metrics for JSON API responses and template context.
All functions are pure — they receive a Cart object and return computed data.
No database writes happen here.

Monetary values:
  - Returned as integer paise for the JSON API (documented contract)
  - Returned as formatted INR strings for display
"""

from decimal import Decimal
from typing import Dict, List, Any, Optional

from shop.formatting import format_inr_paise
from shop.models import Cart, Order, OrderItem, Product


def classify_budget_status(total_paise: int, budget_paise: Optional[int], item_count: Optional[int] = None) -> dict:
    """
    Classify budget state using exact integer-paise arithmetic (avoids float drift at 90% and 100%).
    Shared across cart analytics and CartIQ Canvas budget evaluation.
    """
    remaining_paise = (budget_paise - total_paise) if budget_paise is not None else None
    is_over_budget = (remaining_paise is not None and remaining_paise < 0)

    if budget_paise and budget_paise > 0:
        utilization_pct = round(total_paise / budget_paise * 100, 2)
    else:
        utilization_pct = None

    if budget_paise is None or budget_paise <= 0:
        budget_status = 'no_budget'
        budget_status_label = 'No Budget Configured'
    elif total_paise > budget_paise:
        budget_status = 'over_budget'
        budget_status_label = 'Over Budget'
    elif total_paise == budget_paise:
        budget_status = 'budget_reached'
        budget_status_label = 'Budget Reached'
    elif total_paise * 10 >= budget_paise * 9:
        budget_status = 'near_limit'
        budget_status_label = 'Near Budget Limit'
    else:
        budget_status = 'within_budget'
        budget_status_label = 'Within Budget'

    result = {
        'cart_total_paise': total_paise,
        'cart_total_inr': _fmt(total_paise),
        'budget_paise': budget_paise,
        'budget_inr': _fmt(budget_paise) if budget_paise is not None else None,
        'remaining_paise': remaining_paise,
        'remaining_inr': _fmt(abs(remaining_paise)) if remaining_paise is not None else None,
        'is_over_budget': is_over_budget,
        'utilization_pct': utilization_pct,
        'budget_status': budget_status,
        'budget_status_label': budget_status_label,
    }
    if item_count is not None:
        result['item_count'] = item_count
    return result


def compute_cart_analytics(cart) -> dict:
    """
    Compute all relevant cart metrics.

    Parameters
    ----------
    cart : Cart
        The user's active cart (may have no items or no budget).

    Returns
    -------
    dict with keys:
        cart_total_paise    (int)
        cart_total_inr      (str)  formatted with commas
        budget_paise        (int | None)
        budget_inr          (str | None)
        remaining_paise     (int | None)  negative = over budget
        remaining_inr       (str | None)  absolute value, formatted
        is_over_budget      (bool)
        utilization_pct     (float | None)  0–100+
        budget_status       (str)  'no_budget' | 'within_budget' | 'near_limit' | 'budget_reached' | 'over_budget'
        budget_status_label (str)
        item_count          (int)
    """
    total_paise = cart.total_paise
    budget_paise = int(cart.budget * 100) if cart.budget is not None else None
    return classify_budget_status(total_paise, budget_paise, item_count=cart.item_count)


def _fmt(paise: int) -> str:
    """Format integer paise as an Indian INR string without truncating fractional paise."""
    return format_inr_paise(paise)


def compute_cart_category_spend(cart: Cart) -> List[Dict[str, Any]]:
    """
    Compute breakdown of spending across product categories in the active cart.
    Returns list of dicts: [
        {'category_name': str, 'slug': str, 'total_paise': int, 'total_inr': int, 'pct_of_total': float, 'item_count': int}
    ]
    """
    category_totals: Dict[str, Dict[str, Any]] = {}
    cart_total_paise = cart.total_paise

    for item in cart.items.select_related('product', 'product__category').all():
        cat = item.product.category
        if cat.slug not in category_totals:
            category_totals[cat.slug] = {
                'category_name': cat.name,
                'slug': cat.slug,
                'total_paise': 0,
                'item_count': 0,
            }
        category_totals[cat.slug]['total_paise'] += item.subtotal_paise
        category_totals[cat.slug]['item_count'] += item.quantity

    result = []
    for cat_slug, data in sorted(category_totals.items(), key=lambda x: -x[1]['total_paise']):
        pct = round((data['total_paise'] / cart_total_paise * 100), 1) if cart_total_paise > 0 else 0.0
        result.append({
            'category_name': data['category_name'],
            'slug': data['slug'],
            'total_paise': data['total_paise'],
            'total_inr': data['total_paise'] // 100,
            'total_inr_formatted': _fmt(data['total_paise']),
            'pct_of_total': pct,
            'item_count': data['item_count'],
        })
    return result


def compute_user_order_analytics(user) -> Dict[str, Any]:
    """
    Compute historical lifetime purchase analytics for an authenticated user.
    """
    orders = list(
        Order.objects.filter(user=user, status=Order.STATUS_CONFIRMED)
        .prefetch_related('items')
        .order_by('-created_at')
    )

    total_orders = len(orders)
    lifetime_total_paise = sum(o.total_paise for o in orders)
    lifetime_savings_paise = sum(o.savings_realized_paise for o in orders)
    avg_order_paise = (lifetime_total_paise // total_orders) if total_orders > 0 else 0

    # Historical spend by category across confirmed orders
    cat_spend: Dict[str, int] = {}
    for o in orders:
        for it in o.items.all():
            cat = it.category_name or "General"
            cat_spend[cat] = cat_spend.get(cat, 0) + it.subtotal_paise

    category_history = []
    for cat_name, amt_paise in sorted(cat_spend.items(), key=lambda x: -x[1]):
        pct = round((amt_paise / lifetime_total_paise * 100), 1) if lifetime_total_paise > 0 else 0.0
        category_history.append({
            'category_name': cat_name,
            'total_paise': amt_paise,
            'total_inr': amt_paise // 100,
            'total_inr_formatted': _fmt(amt_paise),
            'pct': pct,
        })

    return {
        'total_orders': total_orders,
        'lifetime_total_paise': lifetime_total_paise,
        'lifetime_total_inr': lifetime_total_paise // 100,
        'lifetime_total_inr_formatted': _fmt(lifetime_total_paise),
        'lifetime_savings_paise': lifetime_savings_paise,
        'lifetime_savings_inr': lifetime_savings_paise // 100,
        'lifetime_savings_inr_formatted': _fmt(lifetime_savings_paise),
        'avg_order_paise': avg_order_paise,
        'avg_order_inr': avg_order_paise // 100,
        'avg_order_inr_formatted': _fmt(avg_order_paise),
        'category_history': category_history,
        'recent_orders': orders[:5],
    }


def compute_full_dashboard_analytics(user) -> Dict[str, Any]:
    """
    Aggregate all analytics data for the /analytics/ dashboard.
    Distinguishes potential savings (from draft cart) vs realized savings (from confirmed orders).
    Also prepares real structured datasets for accessible Plotly.js visualizations.
    """
    cart, _ = Cart.objects.get_or_create(user=user)
    cart_metrics = compute_cart_analytics(cart)
    cart_category_spend = compute_cart_category_spend(cart)
    order_analytics = compute_user_order_analytics(user)

    # Calculate potential optimization savings and before/after cost for current cart
    potential_savings_paise = 0
    potential_savings_inr = 0
    opt_preview = None
    if cart.item_count > 0 and cart.budget is not None and cart_metrics['is_over_budget']:
        from shop.services.optimization import preview_optimization, STRATEGY_MAX_SAVINGS
        try:
            opt_preview = preview_optimization(cart, strategy=STRATEGY_MAX_SAVINGS)
            potential_savings_paise = opt_preview.get('total_savings_paise', 0)
            potential_savings_inr = opt_preview.get('total_savings_inr', 0)
        except Exception:
            opt_preview = None

    # Fetch live top eligible recommendation breakdown when cart has remaining budget and a single primary
    rec_breakdown = []
    if cart.item_count > 0 and cart.budget is not None and not cart_metrics['is_over_budget']:
        from shop.services.recommendation import get_recommendations, DEFAULT_WEIGHTS
        try:
            rec_data = get_recommendations(cart, limit=5)
            if rec_data.get('status') == 'ok':
                for item in rec_data.get('recommendations', []):
                    comp = item.get('components', {})
                    rec_breakdown.append({
                        'sku': item['sku'],
                        'name': item['name'],
                        'score': item['score'],
                        'c_contrib': round(comp.get('compatibility', 0) * DEFAULT_WEIGHTS['compatibility'], 2),
                        'p_contrib': round(comp.get('priority', 0) * DEFAULT_WEIGHTS['priority'], 2),
                        'b_contrib': round(comp.get('budget', 0) * DEFAULT_WEIGHTS['budget'], 2),
                        'r_contrib': round(comp.get('rating', 0) * DEFAULT_WEIGHTS['rating'], 2),
                    })
        except Exception:
            rec_breakdown = []

    budget_paise = cart_metrics['budget_paise']
    total_paise = cart_metrics['cart_total_paise']
    remaining_paise = cart_metrics['remaining_paise'] or 0

    charts_payload = {
        'budget_donut': {
            'has_budget': budget_paise is not None and budget_paise > 0,
            'budget_status': cart_metrics['budget_status'],
            'budget_status_label': cart_metrics['budget_status_label'],
            'utilization_pct': cart_metrics['utilization_pct'] or 0.0,
            'spent_inr': round(total_paise / 100, 2),
            'within_budget_spent_inr': round(min(total_paise, budget_paise or 0) / 100, 2) if budget_paise else 0.0,
            'remaining_inr': round(max(0, remaining_paise) / 100, 2),
            'over_budget_excess_inr': round(max(0, -remaining_paise) / 100, 2) if cart_metrics['is_over_budget'] else 0.0,
        },
        'active_categories': [
            {
                'label': c['category_name'],
                'total_inr': round(c['total_paise'] / 100, 2),
                'pct': c['pct_of_total'],
            }
            for c in cart_category_spend
        ],
        'historical_categories': [
            {
                'label': c['category_name'],
                'total_inr': round(c['total_paise'] / 100, 2),
                'pct': c['pct'],
            }
            for c in order_analytics['category_history']
        ],
        'optimization_comparison': {
            'has_preview': bool(opt_preview and opt_preview.get('changes_count', 0) > 0),
            'original_total_inr': round((opt_preview.get('original_total_paise', 0) / 100), 2) if opt_preview else 0.0,
            'proposed_total_inr': round((opt_preview.get('proposed_total_paise', 0) / 100), 2) if opt_preview else 0.0,
            'potential_savings_inr': round(potential_savings_paise / 100, 2),
            'has_orders': order_analytics['total_orders'] > 0,
            'lifetime_spend_inr': round(order_analytics['lifetime_total_paise'] / 100, 2),
            'realized_savings_inr': round(order_analytics['lifetime_savings_paise'] / 100, 2),
        },
        'recommendation_scores': rec_breakdown,
    }

    return {
        'cart': cart,
        'cart_metrics': cart_metrics,
        'cart_category_spend': cart_category_spend,
        'order_analytics': order_analytics,
        'potential_savings_paise': potential_savings_paise,
        'potential_savings_inr': potential_savings_inr,
        'potential_savings_inr_formatted': _fmt(potential_savings_paise),
        'optimization_preview': opt_preview,
        'recommendation_breakdown': rec_breakdown,
        'charts_payload': charts_payload,
    }
