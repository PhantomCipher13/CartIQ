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
        cart_total_paise   (int)
        cart_total_inr     (str)  formatted with commas, e.g. "51,600"
        budget_paise       (int | None)
        budget_inr         (str | None)
        remaining_paise    (int | None)  negative = over budget
        remaining_inr      (str)  absolute value, formatted
        is_over_budget     (bool)
        utilization_pct    (float | None)  0–100+
        item_count         (int)
    """
    total_paise = cart.total_paise
    budget_paise = int(cart.budget * 100) if cart.budget is not None else None
    remaining_paise = (budget_paise - total_paise) if budget_paise is not None else None
    is_over_budget = (remaining_paise is not None and remaining_paise < 0)

    if budget_paise and budget_paise > 0:
        utilization_pct = round(total_paise / budget_paise * 100, 2)
    else:
        utilization_pct = None

    return {
        'cart_total_paise': total_paise,
        'cart_total_inr': _fmt(total_paise),
        'budget_paise': budget_paise,
        'budget_inr': _fmt(budget_paise) if budget_paise is not None else None,
        'remaining_paise': remaining_paise,
        'remaining_inr': _fmt(abs(remaining_paise)) if remaining_paise is not None else None,
        'is_over_budget': is_over_budget,
        'utilization_pct': utilization_pct,
        'item_count': cart.item_count,
    }


def _fmt(paise: int) -> str:
    """Format integer paise as a human-readable INR string with commas."""
    sign = '-' if paise < 0 else ''
    val = abs(paise) // 100
    return f'{sign}{val:,}'
