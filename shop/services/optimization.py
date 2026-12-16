"""
CartIQ Cart Optimization Engine (Module 3).

Deterministic greedy cart optimization with dual strategy support:
1. 'min_changes': Minimum changes needed to satisfy budget (stop-when-feasible).
2. 'max_savings': Maximum savings achievable across all unlocked accessories.

Non-negotiable architectural requirements:
- Primary products (role='primary') are ALWAYS preserved, regardless of lock flag.
- User-locked items (locked=True) are ALWAYS preserved.
- Only unlocked accessories are candidates for substitution.
- Alternatives must be:
    * Same category
    * Compatible with the primary product
    * In stock with sufficient units for the current line quantity
    * Not already in the cart or already chosen as a substitution target
    * Strictly cheaper than current product (positive savings)
- Greedy sorting tie-breaker:
    1. Savings DESCENDING
    2. Candidate score DESCENDING
    3. Candidate SKU ASCENDING
- Safe Preview & Atomic Acceptance:
    * Preview is pure — does NOT mutate database state.
    * Proposals carry a cart state fingerprint.
    * Acceptance verifies live stock, prices, locks, and ownership inside transaction.atomic().
    * Stale proposals are rejected with explicit conflict reasons.
- Never claim greedy is globally optimal; label honestly as greedy heuristic.
"""

from typing import Dict, List, Any, Optional, Tuple
import uuid
from decimal import Decimal
from django.db import transaction
from django.utils import timezone

from shop.models import Cart, CartItem, Product
from shop.services.compatibility import check_compatibility


STRATEGY_MIN_CHANGES = 'min_changes'
STRATEGY_MAX_SAVINGS = 'max_savings'


def generate_cart_fingerprint(cart: Cart) -> str:
    """
    Generate a deterministic signature of cart items, quantities, and prices.
    Used to detect if the cart changed between proposal preview and acceptance.
    """
    items = sorted(cart.items.all(), key=lambda x: x.id)
    parts = [f"{item.id}:{item.product_id}:{item.quantity}:{item.locked}:{item.product.price_paise}:{item.product.stock}" for item in items]
    return "|".join(parts)


def preview_optimization(
    cart: Cart,
    strategy: str = STRATEGY_MIN_CHANGES,
) -> Dict[str, Any]:
    """
    Generate an optimization proposal preview without mutating the cart.

    Parameters:
        cart: The user's active Cart.
        strategy: 'min_changes' (default) or 'max_savings'.

    Returns:
        Structured proposal dictionary.
    """
    cart_items = list(cart.items.select_related('product', 'product__category').all())
    budget_paise = int(cart.budget * 100) if cart.budget else None
    cart_total_paise = cart.total_paise

    if not cart_items:
        return {
            'status': 'empty_cart',
            'feasible': True,
            'message': 'Cart is empty. Nothing to optimize.',
            'changes': [],
        }

    if budget_paise is None:
        return {
            'status': 'no_budget',
            'feasible': False,
            'message': 'Please set a budget before running cart optimization.',
            'changes': [],
        }

    if cart_total_paise <= budget_paise:
        return {
            'status': 'already_within_budget',
            'feasible': True,
            'original_total_paise': cart_total_paise,
            'original_total_inr': cart_total_paise // 100,
            'proposed_total_paise': cart_total_paise,
            'proposed_total_inr': cart_total_paise // 100,
            'total_savings_paise': 0,
            'total_savings_inr': 0,
            'budget_paise': budget_paise,
            'budget_inr': budget_paise // 100,
            'strategy': strategy,
            'changes': [],
            'message': 'Your cart is already within budget! No substitution required.',
        }

    # Locate primary products (initial scope restricts optimization to single primary device)
    primary_items = [item for item in cart_items if item.product.role == Product.ROLE_PRIMARY]
    if not primary_items:
        return {
            'status': 'no_primary',
            'feasible': False,
            'message': 'No primary device found in cart to evaluate compatibility for alternatives.',
            'changes': [],
        }
    if len(primary_items) > 1:
        return {
            'status': 'multiple_primaries',
            'feasible': False,
            'message': 'Multiple primary devices in cart are not supported for optimization. Keep one primary device in cart.',
            'changes': [],
        }
    primary_product = primary_items[0].product

    # Collect set of all current product IDs in cart
    existing_product_ids = {item.product_id for item in cart_items}

    # Filter substitutable items: unlocked accessories only
    # Primary products and user-locked items are strictly protected!
    substitutable_items = [
        item for item in cart_items
        if item.product.role == Product.ROLE_ACCESSORY and not item.locked
    ]

    if not substitutable_items:
        shortfall_paise = cart_total_paise - budget_paise
        return {
            'status': 'all_items_locked',
            'feasible': False,
            'original_total_paise': cart_total_paise,
            'original_total_inr': cart_total_paise // 100,
            'proposed_total_paise': cart_total_paise,
            'proposed_total_inr': cart_total_paise // 100,
            'total_savings_paise': 0,
            'total_savings_inr': 0,
            'residual_shortfall_paise': shortfall_paise,
            'residual_shortfall_inr': shortfall_paise // 100,
            'budget_paise': budget_paise,
            'budget_inr': budget_paise // 100,
            'strategy': strategy,
            'changes': [],
            'message': 'All accessory items in your cart are locked or protected. Unlock items to allow substitutions.',
        }

    # Greedily search for best substitutions
    proposed_changes = []
    current_total_paise = cart_total_paise
    used_replacement_ids = set()

    # Pre-fetch candidate products in relevant categories
    relevant_category_ids = {item.product.category_id for item in substitutable_items}
    candidate_pool = list(
        Product.objects.filter(
            category_id__in=relevant_category_ids,
            active=True,
            role=Product.ROLE_ACCESSORY
        ).select_related('category')
    )

    # Evaluate substitutions iteratively
    while True:
        best_candidate = None
        best_savings_paise = 0
        target_item = None

        for item in substitutable_items:
            # Skip if this item was already substituted in this proposal
            if any(ch['item_id'] == item.id for ch in proposed_changes):
                continue

            curr_prod = item.product
            qty = item.quantity

            # Find matching cheaper alternatives
            for alt in candidate_pool:
                if alt.category_id != curr_prod.category_id:
                    continue
                if alt.id == curr_prod.id:
                    continue
                if alt.id in existing_product_ids or alt.id in used_replacement_ids:
                    continue
                if alt.stock < qty:
                    continue
                if alt.price_paise >= curr_prod.price_paise:
                    continue

                # Check compatibility with primary product
                is_compat, _, _ = check_compatibility(primary_product, alt)
                if not is_compat:
                    continue

                savings_paise = (curr_prod.price_paise - alt.price_paise) * qty
                if savings_paise <= 0:
                    continue

                # Tie-breaking:
                # 1. Higher savings
                # 2. Higher product rating
                # 3. Alphabetical SKU
                if (savings_paise > best_savings_paise or
                    (savings_paise == best_savings_paise and best_candidate and alt.rating > best_candidate.rating) or
                    (savings_paise == best_savings_paise and best_candidate and alt.rating == best_candidate.rating and alt.sku < best_candidate.sku)):
                    best_savings_paise = savings_paise
                    best_candidate = alt
                    target_item = item

        # If no valid substitution could be found anywhere, break
        if not best_candidate or not target_item:
            break

        # Apply greedy substitution to proposal
        old_prod = target_item.product
        qty = target_item.quantity
        current_total_paise -= best_savings_paise
        used_replacement_ids.add(best_candidate.id)

        proposed_changes.append({
            'item_id': target_item.id,
            'original_product_id': old_prod.id,
            'original_sku': old_prod.sku,
            'original_name': old_prod.name,
            'original_unit_price_paise': old_prod.price_paise,
            'original_unit_price_inr': old_prod.price_paise // 100,
            'proposed_product_id': best_candidate.id,
            'proposed_sku': best_candidate.sku,
            'proposed_name': best_candidate.name,
            'proposed_unit_price_paise': best_candidate.price_paise,
            'proposed_unit_price_inr': best_candidate.price_paise // 100,
            'quantity': qty,
            'savings_paise': best_savings_paise,
            'savings_inr': best_savings_paise // 100,
            'reason': f"Substitute {old_prod.name} with cheaper compatible {best_candidate.name} (saves ₹{best_savings_paise // 100:,})"
        })

        # Policy check: STRATEGY_MIN_CHANGES stops as soon as cart total is feasible!
        if strategy == STRATEGY_MIN_CHANGES and current_total_paise <= budget_paise:
            break

    total_savings_paise = cart_total_paise - current_total_paise
    is_feasible = current_total_paise <= budget_paise
    residual_shortfall_paise = max(0, current_total_paise - budget_paise)

    # Build before/after comparison lines
    before_after_lines = []
    for item in cart_items:
        change = next((ch for ch in proposed_changes if ch['item_id'] == item.id), None)
        if change:
            before_after_lines.append({
                'item_id': item.id,
                'status': 'substituted',
                'name_before': change['original_name'],
                'sku_before': change['original_sku'],
                'price_before_inr': change['original_unit_price_inr'] * item.quantity,
                'name_after': change['proposed_name'],
                'sku_after': change['proposed_sku'],
                'price_after_inr': change['proposed_unit_price_inr'] * item.quantity,
                'savings_inr': change['savings_inr'],
                'quantity': item.quantity,
            })
        else:
            is_primary = item.product.role == Product.ROLE_PRIMARY
            reason_retained = "Protected Primary Device" if is_primary else ("Locked by User" if item.locked else "Retained")
            before_after_lines.append({
                'item_id': item.id,
                'status': 'retained',
                'name_before': item.product.name,
                'sku_before': item.product.sku,
                'price_before_inr': (item.product.price_paise * item.quantity) // 100,
                'name_after': item.product.name,
                'sku_after': item.product.sku,
                'price_after_inr': (item.product.price_paise * item.quantity) // 100,
                'savings_inr': 0,
                'quantity': item.quantity,
                'note': reason_retained,
            })

    proposal_id = str(uuid.uuid4())
    proposal_data = {
        'proposal_id': proposal_id,
        'cart_id': cart.id,
        'cart_fingerprint': generate_cart_fingerprint(cart),
        'strategy': strategy,
        'feasible': is_feasible,
        'original_total_paise': cart_total_paise,
        'original_total_inr': cart_total_paise // 100,
        'proposed_total_paise': current_total_paise,
        'proposed_total_inr': current_total_paise // 100,
        'total_savings_paise': total_savings_paise,
        'total_savings_inr': total_savings_paise // 100,
        'budget_paise': budget_paise,
        'budget_inr': budget_paise // 100,
        'residual_shortfall_paise': residual_shortfall_paise,
        'residual_shortfall_inr': residual_shortfall_paise // 100,
        'changes_count': len(proposed_changes),
        'changes': proposed_changes,
        'before_after_lines': before_after_lines,
        'created_at': timezone.now().isoformat(),
        'message': (
            f"Optimized proposal generated using {strategy.replace('_', ' ')} policy. "
            f"{'Feasible within budget!' if is_feasible else f'Shortfall of ₹{residual_shortfall_paise // 100:,} remaining.'}"
        ),
    }

    return proposal_data


def accept_optimization_proposal(
    cart: Cart,
    proposal: Dict[str, Any],
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Apply an optimization proposal atomically to the cart after strict revalidation.

    Revalidation checks:
    1. Cart ownership: cart.id == proposal['cart_id']
    2. Cart fingerprint / concurrency: cart items, prices, locks, stock haven't changed.
    3. Live stock availability for each proposed substitute product.
    4. Live price unchanged for both original and proposed products.
    5. Locks: original cart items have not been locked since preview.

    Returns:
        (success: bool, message: str, updated_cart_analytics: dict)
    """
    if not proposal or not isinstance(proposal, dict):
        return False, "Invalid proposal payload.", {}

    if cart.id != proposal.get('cart_id'):
        return False, "Proposal does not belong to this cart.", {}

    changes = proposal.get('changes', [])
    if not changes:
        return False, "Proposal contains no changes to apply.", {}

    current_fingerprint = generate_cart_fingerprint(cart)
    expected_fingerprint = proposal.get('cart_fingerprint')

    if current_fingerprint != expected_fingerprint:
        return False, "Cart state has changed since proposal was generated. Please refresh the proposal preview.", {}

    # Perform atomic revalidation and mutation
    with transaction.atomic():
        # Lock cart rows for update
        locked_cart_items = {
            item.id: item
            for item in CartItem.objects.select_for_update().select_related('product').filter(cart=cart)
        }

        primary_lines = [it for it in locked_cart_items.values() if it.product.role == Product.ROLE_PRIMARY]
        if len(primary_lines) != 1:
            return False, "Cart must contain exactly one primary device to apply compatibility-verified substitutions.", {}
        primary_product = primary_lines[0].product
        projected_product_ids = {it.product_id for it in locked_cart_items.values()}

        # Validate every change against fresh database state before mutating
        validated_updates = []
        for ch in changes:
            item_id = ch.get('item_id')
            prop_prod_id = ch.get('proposed_product_id')
            qty = ch.get('quantity')

            cart_item = locked_cart_items.get(item_id)
            if not cart_item:
                return False, f"Item {ch.get('original_sku', '')} no longer in cart.", {}

            if cart_item.product.role == Product.ROLE_PRIMARY:
                return False, "Primary devices are protected and cannot be substituted.", {}

            if cart_item.locked:
                return False, f"Item {cart_item.product.name} was locked after proposal generation.", {}

            if cart_item.quantity != qty:
                return False, f"Quantity for {cart_item.product.name} changed since preview.", {}

            # Verify proposed product in fresh DB
            try:
                fresh_proposed_prod = Product.objects.select_for_update().get(pk=prop_prod_id, active=True)
            except Product.DoesNotExist:
                return False, f"Proposed product {ch.get('proposed_sku', '')} is no longer active.", {}

            if fresh_proposed_prod.category_id != cart_item.product.category_id:
                return False, f"Category mismatch for substitute {fresh_proposed_prod.name}. Please preview again.", {}

            projected_product_ids.discard(cart_item.product_id)
            if fresh_proposed_prod.id in projected_product_ids:
                return False, f"{fresh_proposed_prod.name} is already present in your cart. Please preview again.", {}
            projected_product_ids.add(fresh_proposed_prod.id)

            if fresh_proposed_prod.stock < qty:
                return False, f"Insufficient stock for {fresh_proposed_prod.name} (need {qty}, available {fresh_proposed_prod.stock}).", {}

            if fresh_proposed_prod.price_paise != ch.get('proposed_unit_price_paise'):
                return False, f"Price for {fresh_proposed_prod.name} has changed. Please preview again.", {}

            is_compat, _, compat_reason = check_compatibility(primary_product, fresh_proposed_prod)
            if not is_compat:
                return False, f"{fresh_proposed_prod.name} is no longer compatible ({compat_reason}). Please preview again.", {}

            validated_updates.append((cart_item, fresh_proposed_prod))

        for cart_item, fresh_proposed_prod in validated_updates:
            cart_item.product = fresh_proposed_prod
            cart_item.save()

    # Proposal successfully applied!
    from shop.services.analytics import compute_cart_analytics
    return True, f"Cart successfully updated with {len(changes)} substitutions, saving ₹{proposal['total_savings_inr']:,}!", compute_cart_analytics(cart)
