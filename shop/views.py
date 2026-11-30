"""
CartIQ views — the 'V' in Django's MTV pattern.

A view receives an HttpRequest and returns an HttpResponse (or JsonResponse).
Views contain the request-handling logic; business logic lives in services/.

Request lifecycle for a typical page:
  Browser GET /products/ → URL dispatcher → product_list() → ORM query
  → render(request, template, context) → HttpResponse with HTML

For cart mutations & intelligence:
  Browser Fetch POST /cart/add/ → cart_add() → validate → ORM → JsonResponse
  Browser Fetch GET /recommendations/ → recommendations_api() → Pandas ranking → JsonResponse
  Browser Fetch POST /cart/optimize/preview/ → cart_optimize_preview() → Greedy optimizer → JsonResponse
  Browser Fetch POST /cart/optimize/accept/ → cart_optimize_accept() → Atomic revalidation → JsonResponse
  → JS updates DOM with returned data

Security rules enforced here:
  - @login_required: redirects unauthenticated requests to LOGIN_URL
  - @require_POST: returns 405 for GET requests on mutation endpoints
  - request.user scoping: all cart queries filter by request.user
  - JSON responses never include other users' data
  - Prices recalculated server-side — client-supplied prices are ignored
"""

import json
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST, require_GET

from .forms import RegistrationForm
from .models import Cart, CartItem, Category, Order, Product
from .services.analytics import compute_cart_analytics
from .services.recommendation import get_recommendations
from .services.advanced_optimization import (
    optimize_goal_setup,
    GOAL_PROFILES,
    STRATEGY_MAX_SAVINGS,
    STRATEGY_BALANCED_VALUE,
    STRATEGY_MAX_SUITABILITY,
    SEARCH_ALGO_BACKTRACKING,
    SEARCH_ALGO_GREEDY,
)
from .services.optimization import (
    preview_optimization,
    accept_optimization_proposal,
    STRATEGY_MIN_CHANGES,
    STRATEGY_MAX_SAVINGS,
)


# ─────────────────────────────────────────────────────────────────────────────
# Internal helpers
# ─────────────────────────────────────────────────────────────────────────────

def _get_or_create_cart(user) -> Cart:
    """
    Return the user's active cart, creating it if it doesn't exist yet.
    """
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def _parse_json_body(request):
    """
    Parse JSON from request body. Returns (data, error_response).
    If body is not valid JSON, returns (None, JsonResponse with 400).
    """
    try:
        data = json.loads(request.body)
        return data, None
    except (json.JSONDecodeError, ValueError):
        return None, JsonResponse(
            {'status': 'error', 'message': 'Request body must be valid JSON.'},
            status=400,
        )


def _cart_response(cart) -> JsonResponse:
    """Build a standard JSON response for cart state after a mutation."""
    analytics = compute_cart_analytics(cart)
    return JsonResponse({'status': 'ok', **analytics})


# ─────────────────────────────────────────────────────────────────────────────
# Auth views
# ─────────────────────────────────────────────────────────────────────────────

def register_view(request):
    """Registration page (GET) and form submission handler (POST)."""
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Welcome to CartIQ, {user.username}! Start shopping.')
            return redirect('home')
    else:
        form = RegistrationForm()

    return render(request, 'shop/register.html', {'form': form})


# ─────────────────────────────────────────────────────────────────────────────
# Catalogue views
# ─────────────────────────────────────────────────────────────────────────────

def home(request):
    """Homepage with featured primary products and category overview."""
    featured = (
        Product.objects.filter(active=True, role=Product.ROLE_PRIMARY)
        .select_related('category')
        .order_by('-rating')[:4]
    )
    categories = Category.objects.all()
    return render(request, 'shop/home.html', {
        'featured': featured,
        'categories': categories,
    })


def product_list(request):
    """Searchable, filterable product catalogue."""
    products = Product.objects.filter(active=True).select_related('category')
    categories = Category.objects.all()

    q = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '').strip()
    sort = request.GET.get('sort', 'name')
    role = request.GET.get('role', '').strip()

    if q:
        products = products.filter(
            Q(name__icontains=q)
            | Q(brand__icontains=q)
            | Q(description__icontains=q)
            | Q(sku__icontains=q)
        )

    if category_slug:
        products = products.filter(category__slug=category_slug)

    if role in (Product.ROLE_PRIMARY, Product.ROLE_ACCESSORY):
        products = products.filter(role=role)

    sort_map = {
        'price_asc': 'price',
        'price_desc': '-price',
        'rating': '-rating',
        'name': 'name',
    }
    products = products.order_by(sort_map.get(sort, 'name'))

    selected_category = None
    if category_slug:
        selected_category = Category.objects.filter(slug=category_slug).first()

    return render(request, 'shop/product_list.html', {
        'products': products,
        'categories': categories,
        'q': q,
        'sort': sort,
        'role': role,
        'selected_category': selected_category,
        'total_count': products.count(),
    })


def product_detail(request, slug):
    """Full product detail page."""
    product = get_object_or_404(Product, slug=slug, active=True)

    in_cart = False
    if request.user.is_authenticated:
        in_cart = CartItem.objects.filter(
            cart__user=request.user,
            product=product,
        ).exists()

    related = (
        Product.objects.filter(category=product.category, active=True)
        .exclude(pk=product.pk)
        .order_by('-rating')[:4]
    )

    return render(request, 'shop/product_detail.html', {
        'product': product,
        'related': related,
        'in_cart': in_cart,
    })


# ─────────────────────────────────────────────────────────────────────────────
# Cart views — JSON API for Fetch-based interactions
# ─────────────────────────────────────────────────────────────────────────────

@login_required
def cart_detail(request):
    """Render the cart page (GET only)."""
    cart = _get_or_create_cart(request.user)
    items = cart.items.select_related('product', 'product__category').all()
    analytics = compute_cart_analytics(cart)

    return render(request, 'shop/cart.html', {
        'cart': cart,
        'items': items,
        'analytics': analytics,
    })


@login_required
@require_POST
def cart_add(request):
    """Add a product to the cart (or increment quantity if already present)."""
    data, err = _parse_json_body(request)
    if err:
        return err

    try:
        product_id = int(data['product_id'])
        quantity = int(data.get('quantity', 1))
    except (KeyError, TypeError, ValueError):
        return JsonResponse(
            {'status': 'error', 'message': 'product_id (int) and quantity (int) are required.'},
            status=400,
        )

    if quantity < 1:
        return JsonResponse(
            {'status': 'error', 'message': 'Quantity must be at least 1.'},
            status=400,
        )

    product = get_object_or_404(Product, pk=product_id, active=True)

    if not product.in_stock:
        return JsonResponse(
            {'status': 'error', 'message': f'{product.name} is currently out of stock.'},
            status=400,
        )

    if quantity > product.stock:
        return JsonResponse(
            {'status': 'error', 'message': f'Cannot add {quantity}. Only {product.stock} units available.'},
            status=400,
        )

    cart = _get_or_create_cart(request.user)

    item, created = CartItem.objects.get_or_create(
        cart=cart,
        product=product,
        defaults={'quantity': quantity},
    )

    if not created:
        new_qty = item.quantity + quantity
        if new_qty > product.stock:
            return JsonResponse(
                {
                    'status': 'error',
                    'message': (
                        f'Cannot add {quantity} more. Only {product.stock} units available; '
                        f'you already have {item.quantity} in cart.'
                    ),
                },
                status=400,
            )
        item.quantity = new_qty
        item.save()

    return _cart_response(cart)


@login_required
@require_POST
def cart_update(request):
    """Update the quantity of a specific cart item."""
    data, err = _parse_json_body(request)
    if err:
        return err

    try:
        item_id = int(data['item_id'])
        quantity = int(data['quantity'])
    except (KeyError, TypeError, ValueError):
        return JsonResponse(
            {'status': 'error', 'message': 'item_id (int) and quantity (int) are required.'},
            status=400,
        )

    item = get_object_or_404(CartItem, pk=item_id, cart__user=request.user)
    cart = item.cart

    if quantity < 1:
        item.delete()
    else:
        if quantity > item.product.stock:
            return JsonResponse(
                {'status': 'error', 'message': f'Only {item.product.stock} units available.'},
                status=400,
            )
        item.quantity = quantity
        item.save()

    return _cart_response(cart)


@login_required
@require_POST
def cart_remove(request):
    """Remove a cart item entirely."""
    data, err = _parse_json_body(request)
    if err:
        return err

    try:
        item_id = int(data['item_id'])
    except (KeyError, TypeError, ValueError):
        return JsonResponse(
            {'status': 'error', 'message': 'item_id (int) is required.'},
            status=400,
        )

    item = get_object_or_404(CartItem, pk=item_id, cart__user=request.user)
    cart = item.cart
    item.delete()

    return _cart_response(cart)


@login_required
@require_POST
def cart_set_budget(request):
    """Set the cart budget in paise."""
    data, err = _parse_json_body(request)
    if err:
        return err

    try:
        budget_paise = int(data['budget_paise'])
    except (KeyError, TypeError, ValueError):
        return JsonResponse(
            {'status': 'error', 'message': 'budget_paise (positive int) is required.'},
            status=400,
        )

    if budget_paise < 100:
        return JsonResponse(
            {'status': 'error', 'message': 'Budget must be at least ₹1 (100 paise).'},
            status=400,
        )

    cart = _get_or_create_cart(request.user)
    cart.budget = Decimal(budget_paise) / 100
    cart.save()

    return _cart_response(cart)


@login_required
@require_POST
def cart_toggle_lock(request):
    """Toggle the locked status of a cart item."""
    data, err = _parse_json_body(request)
    if err:
        return err

    try:
        item_id = int(data['item_id'])
    except (KeyError, TypeError, ValueError):
        return JsonResponse(
            {'status': 'error', 'message': 'item_id (int) is required.'},
            status=400,
        )

    item = get_object_or_404(CartItem, pk=item_id, cart__user=request.user)
    item.locked = not item.locked
    item.save()

    # Collect list of all locked item IDs in cart for frontend sync
    locked_ids = list(item.cart.items.filter(locked=True).values_list('id', flat=True))

    return JsonResponse({
        'status': 'ok',
        'item_id': item.pk,
        'locked': item.locked,
        'locked_items': locked_ids,
        **compute_cart_analytics(item.cart),
    })


# ─────────────────────────────────────────────────────────────────────────────
# Module 2 & 4: Recommendation Engine & Bundles API
# ─────────────────────────────────────────────────────────────────────────────

@login_required
@require_GET
def recommendations_api(request):
    """
    GET /recommendations/
    Returns explainable accessory recommendations, scoring breakdowns,
    and jointly affordable bundle suggestions.
    """
    cart = _get_or_create_cart(request.user)
    result = get_recommendations(cart)
    return JsonResponse(result)


# ─────────────────────────────────────────────────────────────────────────────
# Module 3: Cart Optimization APIs
# ─────────────────────────────────────────────────────────────────────────────

@login_required
@require_POST
def cart_optimize_preview(request):
    """
    POST /cart/optimize/preview/
    Request JSON: {"strategy": "min_changes" | "max_savings"}
    Returns a greedy optimization proposal without mutating the database cart.
    Stores proposal in session for atomic acceptance.
    """
    cart = _get_or_create_cart(request.user)
    data, err = _parse_json_body(request)
    strategy = STRATEGY_MIN_CHANGES
    if data and 'strategy' in data:
        if data['strategy'] in (STRATEGY_MIN_CHANGES, STRATEGY_MAX_SAVINGS):
            strategy = data['strategy']

    proposal = preview_optimization(cart, strategy=strategy)

    # Store active proposal in user session for acceptance verification
    request.session['active_proposal'] = proposal
    request.session.modified = True

    return JsonResponse(proposal)


@login_required
@require_POST
def cart_optimize_accept(request):
    """
    POST /cart/optimize/accept/
    Request JSON: {"proposal_id": str}
    Atomically verifies live stock, price, locks and applies the substitution.
    Returns HTTP 409 Conflict if proposal is stale.
    """
    cart = _get_or_create_cart(request.user)
    data, err = _parse_json_body(request)
    proposal_id = data.get('proposal_id') if data else None

    cached_proposal = request.session.get('active_proposal')
    if not cached_proposal:
        return JsonResponse(
            {'status': 'error', 'message': 'No active proposal found. Please preview optimization again.'},
            status=400,
        )

    if proposal_id and cached_proposal.get('proposal_id') != proposal_id:
        return JsonResponse(
            {'status': 'error', 'message': 'Proposal ID does not match the active preview.'},
            status=400,
        )

    success, message, analytics = accept_optimization_proposal(cart, cached_proposal)
    if not success:
        # 409 Conflict indicates the cart/proposal is stale and cannot be applied
        return JsonResponse({'status': 'conflict', 'message': message}, status=409)

    # Clear active proposal from session upon successful acceptance
    request.session.pop('active_proposal', None)

    return JsonResponse({
        'status': 'ok',
        'message': message,
        **analytics,
    })


@login_required
@require_POST
def cart_add_bundle(request):
    """
    POST /cart/bundle/add/
    Request JSON: {"bundle_items": [{"product_id": int, "quantity": int}, ...]}
    Validates collective affordability against current remaining budget and adds items atomically.
    """
    data, err = _parse_json_body(request)
    if err:
        return err

    items_to_add = data.get('bundle_items', [])
    if not items_to_add or not isinstance(items_to_add, list):
        return JsonResponse(
            {'status': 'error', 'message': 'bundle_items list is required.'},
            status=400,
        )

    cart = _get_or_create_cart(request.user)
    if cart.budget is None:
        budget_paise = data.get('budget_paise')
        if budget_paise and isinstance(budget_paise, (int, float)) and int(budget_paise) >= 100:
            cart.budget = Decimal(int(budget_paise)) / 100
            cart.save()
        else:
            return JsonResponse(
                {'status': 'error', 'message': 'Please set a budget before adding a bundle.'},
                status=400,
            )

    # Pre-validation inside atomic transaction
    with transaction.atomic():
        total_bundle_cost_paise = 0
        products_to_add = []

        # Map current quantities in cart for accurate cumulative stock validation
        existing_qtys = {
            item.product_id: item.quantity
            for item in cart.items.select_for_update()
        }

        for entry in items_to_add:
            prod_id = entry.get('product_id')
            qty = entry.get('quantity', 1)
            prod = get_object_or_404(Product, pk=prod_id, active=True)

            current_qty = existing_qtys.get(prod.id, 0)
            if prod.stock < (current_qty + qty):
                return JsonResponse(
                    {
                        'status': 'error',
                        'message': (
                            f'Cannot add {qty} of {prod.name}. '
                            f'Only {prod.stock} units available (you already have {current_qty} in cart).'
                        ),
                    },
                    status=400,
                )

            total_bundle_cost_paise += prod.price_paise * qty
            products_to_add.append((prod, qty))
            existing_qtys[prod.id] = current_qty + qty

        # Check collective budget limit!
        if cart.remaining_paise is not None and total_bundle_cost_paise > cart.remaining_paise:
            return JsonResponse(
                {
                    'status': 'error',
                    'message': (
                        f"Collective bundle cost (₹{total_bundle_cost_paise // 100:,}) "
                        f"exceeds your remaining budget (₹{cart.remaining_paise // 100:,})."
                    ),
                },
                status=400,
            )

        # Add items
        for prod, qty in products_to_add:
            item, created = CartItem.objects.get_or_create(
                cart=cart,
                product=prod,
                defaults={'quantity': qty},
            )
            if not created:
                item.quantity += qty
                item.save()

    return _cart_response(cart)


# ─────────────────────────────────────────────────────────────────────────────
# Order views (Phase 06 stubs — full checkout in Phase 06)
# ─────────────────────────────────────────────────────────────────────────────

@login_required
def order_list(request):
    """List the authenticated user's orders."""
    orders = Order.objects.filter(user=request.user).prefetch_related('items')
    return render(request, 'shop/order_list.html', {'orders': orders})


# ─────────────────────────────────────────────────────────────────────────────
# V2 Innovation Extension: Goal-based Setup Builder Views
# ─────────────────────────────────────────────────────────────────────────────

def goal_builder_view(request):
    """
    Renders the interactive Goal-based Setup Optimizer page (V2 Lab).
    """
    return render(request, 'shop/goal_builder.html', {
        'profiles': GOAL_PROFILES,
        'strategies': [
            {'key': STRATEGY_BALANCED_VALUE, 'label': 'Balanced Value (Pareto Trade-off)'},
            {'key': STRATEGY_MAX_SAVINGS, 'label': 'Maximum Savings (Cost Minimization)'},
            {'key': STRATEGY_MAX_SUITABILITY, 'label': 'Maximum Suitability (Performance Priority)'},
        ],
        'algorithms': [
            {'key': SEARCH_ALGO_BACKTRACKING, 'label': 'Bounded Backtracking (Branch & Bound)'},
            {'key': SEARCH_ALGO_GREEDY, 'label': 'Greedy Baseline (Fast Heuristic)'},
        ]
    })


@require_POST
def goal_builder_optimize_api(request):
    """
    POST /setup/builder/optimize/
    Request JSON: {
        "goal": "coding" | "gaming" | "home_office" | "photography",
        "budget_inr": int,
        "strategy": "balanced_value" | "max_savings" | "max_suitability",
        "algorithm": "backtracking" | "greedy"
    }
    Returns structured optimization solution with trade-off explanations.
    """
    data, err = _parse_json_body(request)
    if err:
        return err

    goal = data.get('goal', 'coding')
    budget_inr = data.get('budget_inr', 65000)
    strategy = data.get('strategy', STRATEGY_BALANCED_VALUE)
    algorithm = data.get('algorithm', SEARCH_ALGO_BACKTRACKING)

    try:
        budget_paise = int(budget_inr) * 100
    except (ValueError, TypeError):
        return JsonResponse({'status': 'error', 'message': 'Invalid budget amount.'}, status=400)

    if budget_paise < 10000:
        return JsonResponse({'status': 'error', 'message': 'Budget must be at least ₹100.'}, status=400)

    result = optimize_goal_setup(
        goal_key=goal,
        budget_paise=budget_paise,
        strategy=strategy,
        search_algorithm=algorithm,
    )
    return JsonResponse(result)
