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
import os
import uuid
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import connection, transaction, IntegrityError
from django.db.models import Q, F, Count
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST, require_GET

from .forms import RegistrationForm
from .formatting import format_inr_paise
from .models import Cart, CartItem, Category, Order, OrderItem, Product
from .services.analytics import compute_cart_analytics, compute_full_dashboard_analytics
from .services.canvas import (
    DEFAULT_CANVAS_BUDGET_PAISE,
    GOAL_PROFILES as CANVAS_GOAL_PROFILES,
    build_canvas_optimization_preview,
    evaluate_canvas_draft,
    get_canvas_catalogue_payload,
    serialize_user_cart_snapshot,
    validate_canvas_inputs,
)
from .services.compatibility import RequestCompatibilityChecker, check_compatibility
from .services.recommendation import get_recommendations
from .services.smart_bag import (
    build_synthetic_preview_cart,
    compare_three_strategies,
    evaluate_smart_bag,
    get_smart_bag_overlay_payload,
)
from .services.advanced_optimization import (
    optimize_goal_setup,
    GOAL_CODING,
    GOAL_PROFILES,
    STRATEGY_MAX_SAVINGS as SETUP_STRATEGY_MAX_SAVINGS,
    STRATEGY_BALANCED_VALUE,
    STRATEGY_MAX_SUITABILITY,
    SEARCH_ALGO_BACKTRACKING,
    SEARCH_ALGO_GREEDY,
)
from .services.optimization import (
    preview_optimization,
    accept_optimization_proposal,
    generate_cart_fingerprint,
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
    Parse JSON object from request body. Returns (data_dict, error_response).
    If body is not valid JSON or not a JSON object, returns (None, JsonResponse with 400).
    """
    try:
        data = json.loads(request.body)
    except (json.JSONDecodeError, ValueError, UnicodeDecodeError):
        return None, JsonResponse(
            {'status': 'error', 'message': 'Request body must be valid JSON.'},
            status=400,
        )
    if not isinstance(data, dict):
        return None, JsonResponse(
            {'status': 'error', 'message': 'Request body must be a JSON object.'},
            status=400,
        )
    return data, None


def _parse_strict_int(value):
    """Parse an integer strictly (rejecting booleans, floats, and non-numeric values)."""
    if isinstance(value, (bool, float)) or value is None:
        raise ValueError('Value must be an integer.')
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            raise ValueError('Value cannot be empty.')
        return int(stripped)
    raise ValueError('Value must be an integer.')


def _cart_response(cart) -> JsonResponse:
    """Build a standard JSON response for cart state after a mutation."""
    analytics = compute_cart_analytics(cart)
    locked_skus = list(
        cart.items.select_related('product').filter(locked=True).values_list('product__sku', flat=True)
    )
    return JsonResponse({
        'status': 'ok',
        'cart_fingerprint': generate_cart_fingerprint(cart),
        'locked_skus': locked_skus,
        **analytics,
    })


# ─────────────────────────────────────────────────────────────────────────────
# Auth views
# ─────────────────────────────────────────────────────────────────────────────

class ShopLoginView(auth_views.LoginView):
    """
    Environment-aware login view.

    Displays local demo account hints ONLY when DEBUG=True and reflects the
    active dataset environment (exhibition vs academic) without exposing
    fixed demo passwords when DEBUG=False.
    """
    template_name = 'shop/login.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        cartiq_env = getattr(settings, 'CARTIQ_ENV', 'academic')
        show_demo_hints = bool(settings.DEBUG)
        context['cartiq_env'] = cartiq_env
        context['show_demo_hints'] = show_demo_hints

        if show_demo_hints:
            if cartiq_env == 'exhibition':
                target_names = ['exhibition_coder', 'exhibition_gamer', 'exhibition_creator']
                existing = set(
                    User.objects.filter(username__in=target_names).values_list('username', flat=True)
                )
                context['demo_usernames'] = [u for u in target_names if u in existing] or target_names
                context['demo_accounts_seeded'] = len(existing) > 0
                context['demo_password_hint'] = os.environ.get('CARTIQ_EXHIBITION_DEMO_PASSWORD', 'CartIQDemo!27')
                context['recovery_command_hint'] = 'manage.py recover_demo_accounts --env exhibition --confirm'
            else:
                dev_demo = User.objects.filter(username='demo_student').first()
                context['demo_usernames'] = ['demo_student'] if dev_demo else []
                context['demo_accounts_seeded'] = dev_demo is not None
                context['demo_password_hint'] = (
                    os.environ.get('CARTIQ_ACADEMIC_DEMO_PASSWORD', 'CartIQStudent!26')
                    if dev_demo else ''
                )
                context['recovery_command_hint'] = 'manage.py recover_demo_accounts --env academic --confirm'
        return context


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
    """Homepage with featured primary products, curated collection, and category overview."""
    featured = (
        Product.objects.filter(active=True, role=Product.ROLE_PRIMARY)
        .select_related('category')
        .order_by('-rating')[:4]
    )
    categories = (
        Category.objects.annotate(product_count=Count('products'))
        .filter(product_count__gt=0)
        .order_by('name')
    )
    # Standout products across primary and accessory categories for the curated showcase
    academic_skus = ['L2', 'H1', 'M2', 'S1', 'L1', 'NB1']
    exhibition_skus = ['NV-LP02', 'VL-HB03', 'GL-MS02', 'AT-ST02', 'NV-LP01', 'EC-AU03']
    curated_products = list(
        Product.objects.filter(active=True, sku__in=academic_skus)
        .select_related('category')
    )
    active_skus = academic_skus
    if not curated_products:
        curated_products = list(
            Product.objects.filter(active=True, sku__in=exhibition_skus)
            .select_related('category')
        )
        active_skus = exhibition_skus
    if not curated_products:
        curated_products = list(
            Product.objects.filter(active=True, stock__gte=1)
            .select_related('category')
            .order_by('-rating', 'sku')[:6]
        )
    sku_order = {sku: idx for idx, sku in enumerate(active_skus)}
    curated_products.sort(key=lambda p: (sku_order.get(p.sku, 99), p.sku))

    return render(request, 'shop/home.html', {
        'featured': featured,
        'curated_products': curated_products,
        'categories': categories,
        'categories_by_slug': {c.slug: c for c in categories},
    })


def _parse_price_filter_paise(raw_val: str, field_label: str):
    """
    Parse an optional INR price filter string into exact integer paise.
    Rejects non-finite (NaN/Inf), negative, malformed, or > 2 decimal-place values.
    Returns (paise_or_None, error_message_or_None).
    """
    cleaned = raw_val.strip()
    if not cleaned:
        return None, None
    try:
        dec = Decimal(cleaned)
    except (InvalidOperation, ValueError):
        return None, f'{field_label} must be a valid non-negative number.'
    if not dec.is_finite():
        return None, f'{field_label} must be a finite number.'
    if dec < 0:
        return None, f'{field_label} cannot be negative.'
    if dec > Decimal('10000000.00'):
        return None, f'{field_label} cannot exceed ₹1,00,00,000.'
    scaled = dec * 100
    if scaled != scaled.to_integral_value():
        return None, f'{field_label} supports at most 2 decimal places (paise).'
    return int(scaled), None


def _build_catalogue_qs(params: dict) -> str:
    """Build URL-encoded query string omitting blank filter values."""
    clean = {k: v for k, v in params.items() if v not in ('', None)}
    return urlencode(clean)


def product_list(request):
    """Searchable, filterable, paginated product catalogue (FR-05)."""
    base_active = Product.objects.filter(active=True).select_related('category')
    categories = Category.objects.all()
    available_brands = sorted(
        set(base_active.values_list('brand', flat=True))
    )

    q = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '').strip()
    brand = request.GET.get('brand', '').strip()
    min_price_raw = request.GET.get('min_price', '').strip()
    max_price_raw = request.GET.get('max_price', '').strip()
    sort = request.GET.get('sort', 'name')
    role = request.GET.get('role', '').strip()

    min_paise, min_err = _parse_price_filter_paise(min_price_raw, 'Minimum price')
    max_paise, max_err = _parse_price_filter_paise(max_price_raw, 'Maximum price')

    price_error = min_err or max_err
    if not price_error and min_paise is not None and max_paise is not None and min_paise > max_paise:
        price_error = 'Minimum price cannot be greater than maximum price.'

    selected_category = None
    if category_slug:
        selected_category = Category.objects.filter(slug=category_slug).first()

    selected_category_slug = category_slug if selected_category else ''

    if price_error:
        products_qs = Product.objects.none()
    else:
        products_qs = base_active
        if q:
            products_qs = products_qs.filter(
                Q(name__icontains=q)
                | Q(brand__icontains=q)
                | Q(description__icontains=q)
                | Q(sku__icontains=q)
            )
        if category_slug:
            products_qs = products_qs.filter(category__slug=category_slug)
        if brand:
            products_qs = products_qs.filter(brand__iexact=brand)
        if min_paise is not None:
            products_qs = products_qs.filter(price__gte=Decimal(min_paise) / 100)
        if max_paise is not None:
            products_qs = products_qs.filter(price__lte=Decimal(max_paise) / 100)
        if role in (Product.ROLE_PRIMARY, Product.ROLE_ACCESSORY):
            products_qs = products_qs.filter(role=role)

        sort_map = {
            'price_asc': 'price',
            'price_desc': '-price',
            'rating': '-rating',
            'name': 'name',
        }
        products_qs = products_qs.order_by(sort_map.get(sort, 'name'), 'sku')

    paginator = Paginator(products_qs, 12)
    page_obj = paginator.get_page(request.GET.get('page', '1'))

    active_filters = {
        'q': q,
        'category': selected_category_slug,
        'brand': brand,
        'min_price': min_price_raw,
        'max_price': max_price_raw,
        'role': role if role in (Product.ROLE_PRIMARY, Product.ROLE_ACCESSORY) else '',
        'sort': sort if sort in ('name', 'price_asc', 'price_desc', 'rating') else '',
    }

    category_links = []
    for cat in categories:
        qs = _build_catalogue_qs({**active_filters, 'category': cat.slug})
        category_links.append({
            'category': cat,
            'query_string': f'?{qs}' if qs else '',
            'is_active': selected_category_slug == cat.slug,
        })

    all_cat_qs = _build_catalogue_qs({**active_filters, 'category': ''})
    all_role_qs = _build_catalogue_qs({**active_filters, 'role': ''})
    primary_role_qs = _build_catalogue_qs({**active_filters, 'role': Product.ROLE_PRIMARY})
    accessory_role_qs = _build_catalogue_qs({**active_filters, 'role': Product.ROLE_ACCESSORY})
    pagination_base_qs = _build_catalogue_qs(active_filters)

    has_active_filters = any([
        selected_category_slug, brand, min_price_raw, max_price_raw,
        active_filters['role'], q, sort not in ('', 'name'),
    ])

    return render(request, 'shop/product_list.html', {
        'products': page_obj,
        'page_obj': page_obj,
        'categories': categories,
        'category_links': category_links,
        'all_categories_href': f'?{all_cat_qs}' if all_cat_qs else '',
        'role_links': {
            'all': f'?{all_role_qs}' if all_role_qs else '',
            'primary': f'?{primary_role_qs}' if primary_role_qs else '',
            'accessory': f'?{accessory_role_qs}' if accessory_role_qs else '',
        },
        'pagination_base_qs': pagination_base_qs,
        'brands': available_brands,
        'selected_brand': brand,
        'min_price': min_price_raw,
        'max_price': max_price_raw,
        'price_error': price_error,
        'q': q,
        'sort': sort,
        'role': active_filters['role'],
        'selected_category': selected_category,
        'selected_category_slug': selected_category_slug,
        'has_active_filters': has_active_filters,
        'total_count': paginator.count,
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

def cart_detail(request):
    """Render the Smart Bag page (or a synthetic read-only demo in CARTIQ_PUBLIC_PREVIEW)."""
    requested_goal = request.GET.get('goal', GOAL_CODING).strip()
    if getattr(settings, 'CARTIQ_PUBLIC_PREVIEW', False):
        preview_cart = build_synthetic_preview_cart()
        items = preview_cart.items.select_related('product', 'product__category').order_by('-product__role', 'id')
        smart_bag = evaluate_smart_bag(preview_cart, goal_key=requested_goal)
        return render(request, 'shop/cart.html', {
            'cart': preview_cart,
            'items': items,
            'analytics': smart_bag['analytics'],
            'smart_bag': smart_bag,
            'preview_read_only_bag': True,
        })

    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())

    cart = _get_or_create_cart(request.user)
    items = cart.items.select_related('product', 'product__category').order_by('-product__role', 'id')
    smart_bag = evaluate_smart_bag(cart, goal_key=requested_goal)
    analytics = smart_bag['analytics']

    return render(request, 'shop/cart.html', {
        'cart': cart,
        'items': items,
        'analytics': analytics,
        'smart_bag': smart_bag,
        'preview_read_only_bag': False,
    })


@login_required
@require_POST
def cart_swap(request):
    """
    POST /cart/swap/
    Atomically swap one unlocked accessory in the user's Cart with a live-verified
    compatible same-category replacement product.
    """
    data, err = _parse_json_body(request)
    if err:
        return err

    try:
        item_id = _parse_strict_int(data['item_id'])
        replacement_id = _parse_strict_int(data['replacement_product_id'])
    except (KeyError, TypeError, ValueError):
        return JsonResponse(
            {'status': 'error', 'message': 'item_id and replacement_product_id (int) are required.'},
            status=400,
        )

    expected_fp = data.get('expected_cart_fingerprint')
    if expected_fp is not None and not isinstance(expected_fp, str):
        return JsonResponse({'status': 'error', 'message': 'expected_cart_fingerprint must be a string.'}, status=400)

    cart = _get_or_create_cart(request.user)
    with transaction.atomic():
        cart = Cart.objects.select_for_update().get(pk=cart.pk)
        if expected_fp is not None and expected_fp != generate_cart_fingerprint(cart):
            return JsonResponse(
                {'status': 'conflict', 'message': 'Cart changed before swap completed. Refresh and retry.'},
                status=409,
            )

        item = CartItem.objects.select_for_update().select_related('product', 'product__category').filter(
            pk=item_id,
            cart=cart,
        ).first()
        if not item:
            return JsonResponse({'status': 'error', 'message': 'Cart item not found.'}, status=404)

        if item.product.role == Product.ROLE_PRIMARY or item.locked:
            return JsonResponse(
                {'status': 'locked_conflict', 'message': f'{item.product.name} is locked and cannot be swapped until unlocked.'},
                status=409,
            )

        replacement = Product.objects.select_for_update().select_related('category').filter(
            pk=replacement_id,
            active=True,
        ).first()
        if not replacement:
            return JsonResponse({'status': 'error', 'message': 'Replacement product is unavailable.'}, status=404)

        if replacement.role != Product.ROLE_ACCESSORY or replacement.category_id != item.product.category_id:
            return JsonResponse(
                {'status': 'error', 'message': 'Replacement must be an active accessory in the same category.'},
                status=400,
            )

        if replacement.stock < item.quantity:
            return JsonResponse(
                {'status': 'error', 'message': f'Only {replacement.stock} units of {replacement.name} available.'},
                status=400,
            )

        if CartItem.objects.filter(cart=cart, product=replacement).exclude(pk=item.pk).exists():
            return JsonResponse(
                {'status': 'error', 'message': f'{replacement.name} is already present in your Smart Bag.'},
                status=400,
            )

        all_cart_items = list(cart.items.select_related('product').all())
        primaries = [ci.product for ci in all_cart_items if ci.product.role == Product.ROLE_PRIMARY]
        if len(primaries) > 1:
            return JsonResponse(
                {'status': 'error', 'message': 'Resolve multiple primary devices in cart before swapping accessories.'},
                status=400,
            )
        if len(primaries) == 1:
            is_ok, _, compat_reason = check_compatibility(primaries[0], replacement)
            if not is_ok:
                return JsonResponse(
                    {'status': 'error', 'message': f'{replacement.name} is incompatible: {compat_reason}'},
                    status=400,
                )

        old_product = item.product
        swap_savings_paise = (old_product.price_paise - replacement.price_paise) * item.quantity
        item.product = replacement
        item.save()

    if swap_savings_paise > 0:
        prev_savings = request.session.get('last_accepted_savings_paise', 0)
        request.session['last_accepted_savings_paise'] = (
            prev_savings if isinstance(prev_savings, int) and prev_savings > 0 else 0
        ) + swap_savings_paise
        request.session.modified = True

    analytics = compute_cart_analytics(cart)
    return JsonResponse({
        'status': 'ok',
        'message': f'Swapped {old_product.name} → {replacement.name}.',
        'cart_fingerprint': generate_cart_fingerprint(cart),
        'locked_skus': list(cart.items.filter(locked=True).values_list('product__sku', flat=True)),
        **analytics,
    })


@require_GET
def cart_overlay_api(request):
    """
    GET /cart/overlay/
    Lightweight read-only payload for the navbar Smart Bag overlay (E3).
    Anonymous visitors receive a safe unauthenticated state with empty items.
    """
    if getattr(settings, 'CARTIQ_PUBLIC_PREVIEW', False):
        return JsonResponse({
            'status': 'ok',
            'is_authenticated': False,
            'preview_mode': True,
            'has_items': False,
            'item_count': 0,
            'items': [],
            'cart_total_paise': 0,
            'cart_total_inr': '0',
            'budget_status': 'no_budget',
            'budget_status_label': 'Read-Only Preview',
            'warning': None,
            'recommendation': None,
        })

    if not request.user.is_authenticated:
        return JsonResponse({
            'status': 'ok',
            'is_authenticated': False,
            'has_items': False,
            'item_count': 0,
            'items': [],
            'cart_total_paise': 0,
            'cart_total_inr': '0',
            'budget_status': 'no_budget',
            'budget_status_label': 'Sign in for Smart Bag',
            'warning': None,
            'recommendation': None,
        })

    cart = Cart.objects.filter(user=request.user).first()
    payload = get_smart_bag_overlay_payload(cart)
    payload['is_authenticated'] = True
    return JsonResponse(payload)


@login_required
@require_POST
def cart_add(request):
    """Add a product to the cart (or increment quantity if already present)."""
    data, err = _parse_json_body(request)
    if err:
        return err

    try:
        if 'product_id' not in data:
            raise KeyError('product_id')
        product_id = _parse_strict_int(data['product_id'])
        quantity = _parse_strict_int(data.get('quantity', 1))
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
        item_id = _parse_strict_int(data['item_id'])
        quantity = _parse_strict_int(data['quantity'])
    except (KeyError, TypeError, ValueError):
        return JsonResponse(
            {'status': 'error', 'message': 'item_id (int) and quantity (int) are required.'},
            status=400,
        )

    item = get_object_or_404(CartItem, pk=item_id, cart__user=request.user)
    cart = item.cart

    if quantity < 1:
        item.delete()
        if not cart.items.exists():
            request.session.pop('last_accepted_savings_paise', None)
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
        item_id = _parse_strict_int(data['item_id'])
    except (KeyError, TypeError, ValueError):
        return JsonResponse(
            {'status': 'error', 'message': 'item_id (int) is required.'},
            status=400,
        )

    item = get_object_or_404(CartItem, pk=item_id, cart__user=request.user)
    cart = item.cart
    item.delete()
    if not cart.items.exists():
        request.session.pop('last_accepted_savings_paise', None)

    return _cart_response(cart)


@login_required
@require_POST
def cart_set_budget(request):
    """Set or explicitly clear the cart budget (stored in Decimal; exact paise on wire)."""
    data, err = _parse_json_body(request)
    if err:
        return err

    cart = _get_or_create_cart(request.user)
    if ('budget_paise' in data and data['budget_paise'] is None) or data.get('clear_budget') is True:
        cart.budget = None
        cart.save()
        return _cart_response(cart)

    try:
        budget_paise = _parse_strict_int(data['budget_paise'])
    except (KeyError, TypeError, ValueError):
        return JsonResponse(
            {'status': 'error', 'message': 'budget_paise (positive int or null) is required.'},
            status=400,
        )

    if budget_paise < 100 or budget_paise > 10_000_000_00:
        return JsonResponse(
            {'status': 'error', 'message': 'Budget must be between ₹1 (100 paise) and ₹10,000,000.'},
            status=400,
        )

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
        item_id = _parse_strict_int(data['item_id'])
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

@require_GET
def recommendations_api(request):
    """
    GET /recommendations/
    Returns explainable accessory recommendations, scoring breakdowns,
    and jointly affordable bundle suggestions.
    In CARTIQ_PUBLIC_PREVIEW, evaluates a stateless synthetic preview setup
    without accessing any user accounts, carts, or orders.
    """
    if getattr(settings, 'CARTIQ_PUBLIC_PREVIEW', False):
        primary_sku = request.GET.get('primary_sku', '').strip() or None
        raw_budget = request.GET.get('budget_paise', '').strip()
        budget_paise = None
        if raw_budget:
            try:
                parsed_b = _parse_strict_int(raw_budget)
                if 10000 <= parsed_b <= 10_000_000_00:
                    budget_paise = parsed_b
            except ValueError:
                pass
        preview_cart = build_synthetic_preview_cart(primary_sku=primary_sku, budget_paise=budget_paise)
        result = get_recommendations(preview_cart)
        result['preview_mode'] = True
        result['synthetic_data'] = True
        return JsonResponse(result)

    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())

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
    strategy = STRATEGY_MIN_CHANGES
    if request.body:
        data, err = _parse_json_body(request)
        if err:
            return err
        if 'strategy' in data:
            if data['strategy'] not in (STRATEGY_MIN_CHANGES, STRATEGY_MAX_SAVINGS):
                return JsonResponse(
                    {'status': 'error', 'message': 'Invalid optimization strategy.'},
                    status=400,
                )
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
    Atomically verifies live stock, price, compatibility, locks and applies the substitution.
    Returns HTTP 409 Conflict if proposal is stale.
    """
    cart = _get_or_create_cart(request.user)
    data, err = _parse_json_body(request)
    if err:
        return err
    proposal_id = data.get('proposal_id')
    if not proposal_id or not isinstance(proposal_id, str):
        return JsonResponse(
            {'status': 'error', 'message': 'proposal_id (string) is required.'},
            status=400,
        )

    cached_proposal = request.session.get('active_proposal')
    if not cached_proposal:
        return JsonResponse(
            {'status': 'error', 'message': 'No active proposal found. Please preview optimization again.'},
            status=400,
        )

    if cached_proposal.get('proposal_id') != proposal_id:
        return JsonResponse(
            {'status': 'error', 'message': 'Proposal ID does not match the active preview.'},
            status=400,
        )

    success, message, analytics = accept_optimization_proposal(cart, cached_proposal)
    if not success:
        # 409 Conflict indicates the cart/proposal is stale and cannot be applied
        return JsonResponse({'status': 'conflict', 'message': message}, status=409)

    # Clear active proposal from session upon successful acceptance and record realized savings
    savings_paise = cached_proposal.get('total_savings_paise', 0)
    request.session['last_accepted_savings_paise'] = savings_paise if isinstance(savings_paise, int) and savings_paise > 0 else 0
    request.session.pop('active_proposal', None)
    request.session.modified = True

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
    Request JSON: {
        "bundle_items": [{"product_id": int, "quantity": int, "locked": bool (opt), "expected_unit_price_paise": int (opt)}, ...],
        "budget_paise": int (optional),
        "replace_cart": bool (optional),
        "expected_total_paise": int (optional),
        "expected_cart_fingerprint": str (optional)
    }
    Validates schema, locks, live prices, stock limits, multi-primary invariant,
    live hardware compatibility, stale cart fingerprint, and collective budget BEFORE
    mutating any cart rows inside transaction.atomic().
    """
    if len(request.body) > 32768:
        return JsonResponse({'status': 'error', 'message': 'Bundle payload exceeds maximum allowed size.'}, status=400)

    data, err = _parse_json_body(request)
    if err:
        return err

    items_to_add = data.get('bundle_items', [])
    if not items_to_add or not isinstance(items_to_add, list):
        return JsonResponse(
            {'status': 'error', 'message': 'bundle_items list is required.'},
            status=400,
        )
    if len(items_to_add) > 50:
        return JsonResponse(
            {'status': 'error', 'message': 'Too many items in a single bundle submission (max 50).'},
            status=400,
        )

    raw_replace = data.get('replace_cart', False)
    if not isinstance(raw_replace, bool):
        return JsonResponse({'status': 'error', 'message': 'replace_cart must be a boolean.'}, status=400)
    replace_cart = raw_replace

    raw_clear_confirmed = data.get('confirm_clear_budget', False)
    if not isinstance(raw_clear_confirmed, bool):
        return JsonResponse({'status': 'error', 'message': 'confirm_clear_budget must be a boolean.'}, status=400)
    confirm_clear_budget = raw_clear_confirmed

    raw_locked_override = data.get('allow_locked_override', False)
    if not isinstance(raw_locked_override, bool):
        return JsonResponse({'status': 'error', 'message': 'allow_locked_override must be a boolean.'}, status=400)
    allow_locked_override = raw_locked_override

    expected_cart_fingerprint = data.get('expected_cart_fingerprint')
    if expected_cart_fingerprint is not None and not isinstance(expected_cart_fingerprint, str):
        return JsonResponse({'status': 'error', 'message': 'expected_cart_fingerprint must be a string.'}, status=400)

    expected_total_paise = None
    if 'expected_total_paise' in data and data['expected_total_paise'] is not None:
        try:
            expected_total_paise = _parse_strict_int(data['expected_total_paise'])
        except ValueError:
            return JsonResponse({'status': 'error', 'message': 'expected_total_paise must be an integer.'}, status=400)

    has_budget_key = 'budget_paise' in data
    budget_explicit_null = has_budget_key and data['budget_paise'] is None
    if budget_explicit_null and not confirm_clear_budget:
        return JsonResponse(
            {
                'status': 'error',
                'message': 'Explicit confirmation is required to clear the cart budget limit (No Budget Cap).',
            },
            status=400,
        )

    parsed_budget_paise = None
    if has_budget_key and data['budget_paise'] is not None:
        try:
            parsed_budget_paise = _parse_strict_int(data['budget_paise'])
        except ValueError:
            return JsonResponse(
                {'status': 'error', 'message': 'budget_paise must be a valid integer.'},
                status=400,
            )
        if parsed_budget_paise < 100 or parsed_budget_paise > 10_000_000_00:
            return JsonResponse(
                {'status': 'error', 'message': 'budget_paise must be between ₹1 (100 paise) and ₹10,000,000.'},
                status=400,
            )

    # Validate entry schemas and aggregate duplicate product IDs cleanly before touching DB
    aggregated_qty_by_id = {}
    ordered_product_ids = []
    explicit_locked_by_id = {}
    expected_price_by_id = {}
    for entry in items_to_add:
        if not isinstance(entry, dict):
            return JsonResponse(
                {'status': 'error', 'message': 'Each bundle item must be an object with product_id and quantity.'},
                status=400,
            )
        try:
            if 'product_id' not in entry:
                raise KeyError('product_id')
            prod_id = _parse_strict_int(entry['product_id'])
            qty = _parse_strict_int(entry.get('quantity', 1))
        except (KeyError, TypeError, ValueError):
            return JsonResponse(
                {'status': 'error', 'message': 'Each bundle item requires integer product_id and quantity.'},
                status=400,
            )
        if qty < 1 or qty > 100:
            return JsonResponse(
                {'status': 'error', 'message': 'Quantity for every bundle item must be between 1 and 100.'},
                status=400,
            )
        if 'locked' in entry and entry['locked'] is not None:
            if not isinstance(entry['locked'], bool):
                return JsonResponse(
                    {'status': 'error', 'message': 'Item locked flag must be a boolean.'},
                    status=400,
                )
            explicit_locked_by_id[prod_id] = explicit_locked_by_id.get(prod_id, False) or entry['locked']

        if 'expected_unit_price_paise' in entry and entry['expected_unit_price_paise'] is not None:
            try:
                exp_price = _parse_strict_int(entry['expected_unit_price_paise'])
            except ValueError:
                return JsonResponse(
                    {'status': 'error', 'message': 'expected_unit_price_paise must be an integer.'},
                    status=400,
                )
            if prod_id in expected_price_by_id and expected_price_by_id[prod_id] != exp_price:
                return JsonResponse(
                    {'status': 'error', 'message': 'Conflicting expected prices for duplicate product rows.'},
                    status=400,
                )
            expected_price_by_id[prod_id] = exp_price

        if prod_id not in aggregated_qty_by_id:
            aggregated_qty_by_id[prod_id] = 0
            ordered_product_ids.append(prod_id)
        aggregated_qty_by_id[prod_id] += qty

    cart = _get_or_create_cart(request.user)
    if cart.budget is None and parsed_budget_paise is None and not (budget_explicit_null and confirm_clear_budget):
        return JsonResponse(
            {'status': 'error', 'message': 'Please set a budget before adding a bundle.'},
            status=400,
        )

    # Lock & validate completely BEFORE mutating or deleting any cart items
    with transaction.atomic():
        cart = Cart.objects.select_for_update().get(pk=cart.pk)
        existing_items = list(cart.items.select_related('product', 'product__category').select_for_update().all())

        if expected_cart_fingerprint is not None:
            live_fp = generate_cart_fingerprint(cart)
            if live_fp != expected_cart_fingerprint:
                return JsonResponse(
                    {
                        'status': 'conflict',
                        'message': 'Your cart changed since this setup was loaded. Please reload your cart on Canvas before applying.',
                    },
                    status=409,
                )

        # Determine effective budget (explicit null+confirm clears; explicit integer initializes or updates on replace)
        if budget_explicit_null and confirm_clear_budget:
            effective_budget_paise = None
        elif parsed_budget_paise is not None and (cart.budget is None or replace_cart):
            effective_budget_paise = parsed_budget_paise
        elif cart.budget is not None:
            effective_budget_paise = int(cart.budget * 100)
        else:
            effective_budget_paise = None

        if replace_cart:
            projected_qtys = {}
            remaining_for_check = effective_budget_paise
        else:
            projected_qtys = {item.product_id: item.quantity for item in existing_items}
            existing_total_paise = sum(item.subtotal_paise for item in existing_items)
            remaining_for_check = (effective_budget_paise - existing_total_paise) if effective_budget_paise is not None else None

        locked_products = {
            p.id: p
            for p in Product.objects.select_for_update().filter(pk__in=ordered_product_ids, active=True).select_related('category')
        }

        total_bundle_cost_paise = 0
        products_to_add = []
        for prod_id in ordered_product_ids:
            prod = locked_products.get(prod_id)
            if not prod:
                return JsonResponse(
                    {'status': 'error', 'message': f'Product #{prod_id} is unavailable or inactive.'},
                    status=404,
                )
            if prod_id in expected_price_by_id and prod.price_paise != expected_price_by_id[prod_id]:
                return JsonResponse(
                    {
                        'status': 'conflict',
                        'message': f'Price for {prod.name} changed in the catalogue. Re-evaluate setup before applying.',
                    },
                    status=409,
                )
            qty = aggregated_qty_by_id[prod_id]
            current_qty = projected_qtys.get(prod.id, 0)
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
            projected_qtys[prod.id] = current_qty + qty

        if expected_total_paise is not None and total_bundle_cost_paise != expected_total_paise:
            return JsonResponse(
                {
                    'status': 'conflict',
                    'message': 'Bundle total shifted due to live catalogue updates. Re-evaluate setup before applying.',
                },
                status=409,
            )

        if remaining_for_check is not None and total_bundle_cost_paise > remaining_for_check:
            rem_display = format_inr_paise(remaining_for_check) if remaining_for_check >= 0 else f'-{format_inr_paise(abs(remaining_for_check))}'
            return JsonResponse(
                {
                    'status': 'error',
                    'message': (
                        f"Collective bundle cost (₹{format_inr_paise(total_bundle_cost_paise)}) "
                        f"exceeds your remaining budget (₹{rem_display})."
                    ),
                },
                status=400,
            )

        # Hardware integrity validation: at most 1 primary unit, and verified compatibility
        projected_prod_map = {}
        if not replace_cart:
            for item in existing_items:
                projected_prod_map[item.product_id] = (item.product, item.quantity)
        for prod, qty in products_to_add:
            prev_qty = projected_prod_map.get(prod.id, (prod, 0))[1]
            projected_prod_map[prod.id] = (prod, prev_qty + qty)

        projected_primaries = [(p, q) for p, q in projected_prod_map.values() if p.role == Product.ROLE_PRIMARY]
        if len(projected_primaries) > 1 or any(q > 1 for _, q in projected_primaries):
            return JsonResponse(
                {
                    'status': 'error',
                    'message': 'A cart setup can contain at most one primary device (quantity 1).',
                },
                status=400,
            )

        if len(projected_primaries) == 1:
            primary_prod = projected_primaries[0][0]
            added_ids = {p.id for p, _ in products_to_add}
            all_projected_prods = [p for p, _ in projected_prod_map.values()]
            checker = RequestCompatibilityChecker(all_projected_prods)
            for prod, _ in projected_prod_map.values():
                if prod.role != Product.ROLE_ACCESSORY:
                    continue
                # On replace_cart verify all accessories; on merge verify newly added items (or any if primary was added)
                if replace_cart or prod.id in added_ids or primary_prod.id in added_ids:
                    is_ok, _, compat_reason = checker.check(primary_prod, prod)
                    if not is_ok:
                        return JsonResponse(
                            {
                                'status': 'error',
                                'message': f'{prod.name} is not compatible with {primary_prod.name}: {compat_reason}',
                            },
                            status=400,
                        )

        # Protect previously locked cart items from silent removal or unlocking (E0 #4)
        previously_locked = {item.product_id: item.product for item in existing_items if item.locked}
        if previously_locked and not allow_locked_override:
            conflicted_locked = []
            incoming_id_set = set(ordered_product_ids)
            for pid, locked_prod in previously_locked.items():
                if replace_cart:
                    if pid not in incoming_id_set or explicit_locked_by_id.get(pid) is False:
                        conflicted_locked.append(locked_prod)
                else:
                    if explicit_locked_by_id.get(pid) is False:
                        conflicted_locked.append(locked_prod)
            if conflicted_locked:
                return JsonResponse(
                    {
                        'status': 'locked_conflict',
                        'locked_skus': [p.sku for p in conflicted_locked],
                        'locked_names': [p.name for p in conflicted_locked],
                        'message': (
                            'Locked items in your cart would be removed or unlocked: '
                            f"{', '.join(p.name for p in conflicted_locked)}. "
                            'Confirm an explicit locked-item override to proceed.'
                        ),
                    },
                    status=409,
                )

        # All validations passed -> now commit budget update, optional replace, and item additions atomically
        if budget_explicit_null and confirm_clear_budget:
            cart.budget = None
            cart.save()
        elif parsed_budget_paise is not None and (cart.budget is None or replace_cart):
            cart.budget = Decimal(parsed_budget_paise) / 100
            cart.save()

        prev_locked_ids = set(previously_locked.keys())
        if replace_cart:
            cart.items.all().delete()
            request.session.pop('last_accepted_savings_paise', None)

        for prod, qty in products_to_add:
            has_explicit_lock = prod.id in explicit_locked_by_id
            preserved_lock = prod.id in prev_locked_ids
            lock_val = bool(explicit_locked_by_id[prod.id]) if has_explicit_lock else preserved_lock
            item, created = CartItem.objects.get_or_create(
                cart=cart,
                product=prod,
                defaults={'quantity': qty, 'locked': lock_val},
            )
            if not created:
                item.quantity += qty
                if has_explicit_lock:
                    item.locked = lock_val
                elif preserved_lock:
                    item.locked = True
                item.save()

    return _cart_response(cart)


# ─────────────────────────────────────────────────────────────────────────────
# Phase 06: Atomic Checkout & Analytics Views
# ─────────────────────────────────────────────────────────────────────────────

@login_required
def checkout_view(request):
    """
    Renders the checkout review and confirmation page.
    Validates cart contents, live stock, and budget constraints.
    Generates an idempotency token to prevent duplicate order submissions.
    """
    cart = _get_or_create_cart(request.user)
    items = list(cart.items.select_related('product', 'product__category').all())

    if not items:
        messages.warning(request, "Your cart is currently empty. Add products before checking out.")
        return redirect('cart')

    analytics = compute_cart_analytics(cart)
    is_over_budget = (cart.budget is not None and cart.total > cart.budget)

    # Check live stock for every cart item
    stock_issues = []
    for it in items:
        if it.product.stock < it.quantity:
            stock_issues.append({
                'product': it.product,
                'requested': it.quantity,
                'available': it.product.stock,
            })

    # Generate a fresh idempotency token and store in session
    idempotency_token = str(uuid.uuid4())
    request.session['checkout_token'] = idempotency_token

    return render(request, 'shop/checkout.html', {
        'cart': cart,
        'items': items,
        'analytics': analytics,
        'is_over_budget': is_over_budget,
        'stock_issues': stock_issues,
        'idempotency_token': idempotency_token,
        'payment_choices': Order.PAYMENT_CHOICES,
    })


@login_required
@require_POST
def checkout_confirm(request):
    """
    Executes atomic order creation with conditional inventory decrement.

    Safety & Reliability Guarantees:
    1. Idempotency verification prevents double-submission / multiple charges.
    2. Empty carts and over-budget carts are strictly rejected.
    3. Conditional atomic stock updates via Django F expressions verify affected row counts:
       Product.objects.filter(pk=p.pk, stock__gte=qty).update(stock=F('stock') - qty)
       If any product fails, an exception rolls back the entire transaction.
    4. Immutable OrderItem snapshots preserve unit price, SKU, product name, and category.
    5. Cart is cleared ONLY after successful order and line items commit.
    """
    idempotency_token = request.POST.get('idempotency_token', '').strip()

    # Reject missing or malformed idempotency token
    if not idempotency_token:
        messages.error(request, "Missing checkout idempotency token. Please review your order.")
        return redirect('checkout')

    try:
        token_uuid = uuid.UUID(idempotency_token, version=4)
        if str(token_uuid) != idempotency_token.lower():
            raise ValueError()
    except (ValueError, AttributeError):
        messages.error(request, "Invalid or malformed checkout idempotency token. Please review your order.")
        return redirect('checkout')

    # Protection against duplicate order submission (strictly scoped to authenticated user)
    existing_order = Order.objects.filter(
        user=request.user,
        idempotency_key=idempotency_token,
    ).first()
    if existing_order:
        messages.info(request, f"Order #{existing_order.id} was already placed.")
        return redirect('checkout_success', order_id=existing_order.id)

    expected_token = request.session.get('checkout_token')
    if idempotency_token != expected_token:
        messages.error(request, "Invalid or expired checkout session. Please review and place your order again.")
        return redirect('checkout')

    cart = _get_or_create_cart(request.user)
    cart_items = list(cart.items.select_related('product', 'product__category').all())

    if not cart_items:
        messages.error(request, "Cannot place order: your cart is empty.")
        return redirect('cart')

    if cart.budget is not None and cart.total > cart.budget:
        messages.error(
            request,
            f"Cannot place order: your cart total (₹{cart.total:,.2f}) exceeds your budget limit (₹{cart.budget:,.2f}). Please optimize or adjust your cart."
        )
        return redirect('checkout')

    payment_method = request.POST.get('payment_method', Order.PAYMENT_COD)
    if payment_method not in (Order.PAYMENT_COD, Order.PAYMENT_SIMULATION):
        payment_method = Order.PAYMENT_COD

    try:
        with transaction.atomic():
            # Step 1: Pre-flight catalog verification & atomic conditional inventory deduction
            for it in cart_items:
                prod = it.product
                if not prod.active:
                    raise ValidationError(
                        f"Product '{prod.name}' is no longer active in the catalogue. Please remove it from your cart."
                    )

                # Conditional CAS update:
                # In SQL: UPDATE shop_product SET stock = stock - qty WHERE id = ? AND stock >= qty;
                rows_updated = Product.objects.filter(
                    pk=prod.pk,
                    stock__gte=it.quantity
                ).update(stock=F('stock') - it.quantity)

                if rows_updated != 1:
                    raise ValidationError(
                        f"Insufficient stock for {prod.name}. Requested {it.quantity}, but only {prod.stock} units remain available. Order rolled back."
                    )

            # Step 2: Read (do NOT pop before commit!) realized optimization savings from session
            last_accepted = request.session.get('last_accepted_savings_paise', 0)
            savings_realized = (
                Decimal(last_accepted) / 100
                if isinstance(last_accepted, int) and not isinstance(last_accepted, bool) and last_accepted > 0
                else Decimal('0.00')
            )

            # Step 3: Create confirmed Order snapshot
            order = Order.objects.create(
                user=request.user,
                total=cart.total,
                budget_snapshot=cart.budget,
                savings_realized=savings_realized,
                payment_method=payment_method,
                idempotency_key=idempotency_token,
                status=Order.STATUS_CONFIRMED,
            )

            # Step 4: Create immutable OrderItem snapshots
            order_items = []
            for it in cart_items:
                order_items.append(OrderItem(
                    order=order,
                    product=it.product,
                    product_name=it.product.name,
                    product_sku=it.product.sku,
                    category_name=it.product.category.name,
                    unit_price=it.product.price,
                    quantity=it.quantity,
                ))
            OrderItem.objects.bulk_create(order_items)

            # Step 5: Clear cart only after order and lines are successfully created
            cart.items.all().delete()

    except IntegrityError:
        # Handles concurrent duplicate checkout collision where two requests pass the pre-check
        existing_order = Order.objects.filter(
            user=request.user,
            idempotency_key=idempotency_token,
        ).first()
        if existing_order:
            request.session.pop('checkout_token', None)
            request.session.pop('last_accepted_savings_paise', None)
            messages.info(request, f"Order #{existing_order.id} was already placed.")
            return redirect('checkout_success', order_id=existing_order.id)
        messages.error(request, "A database conflict occurred during order processing. Please check your order history.")
        return redirect('order_list')
    except ValidationError as err:
        messages.error(request, str(err.message if hasattr(err, 'message') else err))
        return redirect('checkout')

    # Clear session tokens ONLY after atomic order commit succeeds (preserves savings attribution on rollback)
    request.session.pop('checkout_token', None)
    request.session.pop('last_accepted_savings_paise', None)

    messages.success(request, f"Order #{order.id} placed successfully! Thank you for shopping with CartIQ.")
    return redirect('checkout_success', order_id=order.id)


@login_required
def checkout_success_view(request, order_id):
    """
    Renders the order confirmation page.
    """
    order = get_object_or_404(Order, pk=order_id, user=request.user)
    items = order.items.select_related('product').all()
    return render(request, 'shop/checkout_success.html', {
        'order': order,
        'items': items,
    })


@login_required
def order_list(request):
    """List the authenticated user's past orders."""
    orders = Order.objects.filter(user=request.user).prefetch_related('items').order_by('-created_at')
    return render(request, 'shop/order_list.html', {'orders': orders})


@login_required
def order_detail_view(request, order_id):
    """View details of a specific past order."""
    order = get_object_or_404(Order, pk=order_id, user=request.user)
    items = order.items.select_related('product').all()
    return render(request, 'shop/order_detail.html', {
        'order': order,
        'items': items,
    })


@login_required
def analytics_dashboard_view(request):
    """
    Renders the personal shopping intelligence and spend analytics dashboard.
    """
    data = compute_full_dashboard_analytics(request.user)
    return render(request, 'shop/analytics.html', data)


# ─────────────────────────────────────────────────────────────────────────────
# V2 Innovation Extension: Goal-based Setup Builder Views
# ─────────────────────────────────────────────────────────────────────────────

def goal_builder_view(request):
    """
    Renders the interactive Goal-based Decision Studio page (Three-Strategy Comparison + Lab).
    Respects optional '?goal=<key>' and authenticated cart budget/locks cleanly.
    """
    requested_goal = request.GET.get('goal', '').strip()
    selected_goal = requested_goal if requested_goal in GOAL_PROFILES else GOAL_CODING

    cart_snapshot = None
    if request.user.is_authenticated:
        user_cart = Cart.objects.filter(user=request.user).first()
        if user_cart is not None:
            cart_snapshot = serialize_user_cart_snapshot(user_cart)

    return render(request, 'shop/goal_builder.html', {
        'profiles': GOAL_PROFILES,
        'selected_goal': selected_goal,
        'cart_snapshot': cart_snapshot or {
            'has_items': False,
            'items': [],
            'locked_skus': [],
            'budget_paise': DEFAULT_CANVAS_BUDGET_PAISE,
            'cart_fingerprint': '',
        },
        'strategies': [
            {'key': STRATEGY_BALANCED_VALUE, 'label': 'Balanced Value (Pareto Trade-off)'},
            {'key': SETUP_STRATEGY_MAX_SAVINGS, 'label': 'Lowest Cost Within Constraints'},
            {'key': STRATEGY_MAX_SUITABILITY, 'label': 'Maximum Suitability (Performance Priority)'},
        ],
        'algorithms': [
            {'key': SEARCH_ALGO_BACKTRACKING, 'label': 'Bounded Backtracking (Branch & Bound)'},
            {'key': SEARCH_ALGO_GREEDY, 'label': 'Greedy Baseline (Fast Heuristic)'},
        ]
    })


@require_POST
def goal_builder_compare_api(request):
    """
    POST /setup/builder/compare/
    Evaluate Essential (max_savings), Balanced (balanced_value), and Performance (max_suitability)
    on identical goal, budget, locks, and live catalogue state.
    """
    if len(request.body) > MAX_CANVAS_PAYLOAD_BYTES:
        return JsonResponse({'status': 'error', 'message': 'Comparison payload exceeds 32 KB limit.'}, status=400)

    data, err = _parse_json_body(request)
    if err:
        return err

    goal = data.get('goal', GOAL_CODING)
    if not isinstance(goal, str) or goal not in GOAL_PROFILES:
        return JsonResponse({'status': 'error', 'message': 'Invalid setup goal specified.'}, status=400)

    algorithm = data.get('algorithm', SEARCH_ALGO_BACKTRACKING)
    if algorithm not in (SEARCH_ALGO_BACKTRACKING, SEARCH_ALGO_GREEDY):
        return JsonResponse({'status': 'error', 'message': 'Invalid search algorithm specified.'}, status=400)

    if 'budget_paise' in data and data['budget_paise'] is not None:
        try:
            budget_paise = _parse_strict_int(data['budget_paise'])
        except ValueError:
            return JsonResponse({'status': 'error', 'message': 'budget_paise must be an integer.'}, status=400)
    else:
        budget_paise = 65000 * 100

    if budget_paise < 10000 or budget_paise > 10_000_000_00:
        return JsonResponse(
            {'status': 'error', 'message': 'Budget must be between ₹100 and ₹10,000,000.'},
            status=400,
        )

    locked_skus = data.get('locked_product_skus')
    if locked_skus is not None:
        if (
            not isinstance(locked_skus, list)
            or len(locked_skus) > 20
            or not all(isinstance(s, str) and s.strip() for s in locked_skus)
        ):
            return JsonResponse(
                {'status': 'error', 'message': 'locked_product_skus must be a list of up to 20 non-empty SKUs.'},
                status=400,
            )

    baseline_skus = []
    if request.user.is_authenticated:
        user_cart = Cart.objects.filter(user=request.user).first()
        if user_cart is not None:
            cart_items = list(user_cart.items.select_related('product').all())
            baseline_skus = [ci.product.sku for ci in cart_items if ci.product.active]
            if locked_skus is None and data.get('use_cart_locks', True):
                locked_skus = [ci.product.sku for ci in cart_items if ci.locked and ci.product.active]

    node_limit = CANVAS_AUTH_NODE_LIMIT if request.user.is_authenticated else CANVAS_ANON_NODE_LIMIT
    timeout_seconds = CANVAS_AUTH_TIMEOUT_SECONDS if request.user.is_authenticated else CANVAS_ANON_TIMEOUT_SECONDS

    result = compare_three_strategies(
        goal_key=goal,
        budget_paise=budget_paise,
        search_algorithm=algorithm,
        locked_product_skus=locked_skus,
        baseline_skus=baseline_skus,
        node_limit=node_limit,
        timeout_seconds=timeout_seconds,
    )
    return JsonResponse(result)


@require_POST
def goal_builder_optimize_api(request):
    """
    POST /setup/builder/optimize/
    Request JSON: {
        "goal": "coding" | "gaming" | "home_office" | "photography",
        "budget_paise": int,  (primary integer-paise contract; optional "budget_inr" fallback if omitted)
        "strategy": "balanced_value" | "max_savings" | "max_suitability",
        "algorithm": "backtracking" | "greedy",
        "locked_product_skus": [str, ...] (optional)
    }
    Returns structured optimization solution with trade-off explanations.
    """
    data, err = _parse_json_body(request)
    if err:
        return err

    goal = data.get('goal', GOAL_CODING)
    if not isinstance(goal, str) or goal not in GOAL_PROFILES:
        return JsonResponse(
            {'status': 'error', 'message': 'Invalid setup goal specified.'},
            status=400,
        )

    strategy = data.get('strategy', STRATEGY_BALANCED_VALUE)
    if strategy not in (STRATEGY_BALANCED_VALUE, SETUP_STRATEGY_MAX_SAVINGS, STRATEGY_MAX_SUITABILITY):
        return JsonResponse(
            {'status': 'error', 'message': 'Invalid optimization strategy specified.'},
            status=400,
        )

    algorithm = data.get('algorithm', SEARCH_ALGO_BACKTRACKING)
    if algorithm not in (SEARCH_ALGO_BACKTRACKING, SEARCH_ALGO_GREEDY):
        return JsonResponse(
            {'status': 'error', 'message': 'Invalid search algorithm specified.'},
            status=400,
        )

    if 'budget_paise' in data:
        try:
            budget_paise = _parse_strict_int(data['budget_paise'])
        except ValueError:
            return JsonResponse({'status': 'error', 'message': 'budget_paise must be an integer.'}, status=400)
    elif 'budget_inr' in data:
        try:
            budget_inr = _parse_strict_int(data['budget_inr'])
        except ValueError:
            return JsonResponse({'status': 'error', 'message': 'budget_inr must be an integer.'}, status=400)
        budget_paise = budget_inr * 100
    else:
        budget_paise = 65000 * 100

    if budget_paise < 10000 or budget_paise > 10_000_000_00:
        return JsonResponse(
            {'status': 'error', 'message': 'Budget must be between ₹100 and ₹10,000,000.'},
            status=400,
        )

    locked_skus = data.get('locked_product_skus')
    if locked_skus is not None:
        if not isinstance(locked_skus, list) or not all(isinstance(s, str) and s.strip() for s in locked_skus):
            return JsonResponse(
                {'status': 'error', 'message': 'locked_product_skus must be a list of non-empty SKU strings.'},
                status=400,
            )

    result = optimize_goal_setup(
        goal_key=goal,
        budget_paise=budget_paise,
        strategy=strategy,
        search_algorithm=algorithm,
        locked_product_skus=locked_skus,
    )
    return JsonResponse(result)


# ─────────────────────────────────────────────────────────────────────────────
# Stage D: Interactive CartIQ Canvas V1
# ─────────────────────────────────────────────────────────────────────────────

MAX_CANVAS_PAYLOAD_BYTES = 32768
CANVAS_ANON_NODE_LIMIT = 6000
CANVAS_ANON_TIMEOUT_SECONDS = 1.5
CANVAS_AUTH_NODE_LIMIT = 10000
CANVAS_AUTH_TIMEOUT_SECONDS = 2.0


@require_GET
@ensure_csrf_cookie
def canvas_view(request):
    """
    Render the interactive CartIQ Canvas workspace.
    Allows anonymous exploration without mutating Cart/CartItem.
    Scopes bootstrap cart snapshots strictly to request.user when authenticated.
    """
    bootstrap_payload = get_canvas_catalogue_payload()

    requested_goal = request.GET.get('goal', '').strip()
    initial_goal = requested_goal if requested_goal in CANVAS_GOAL_PROFILES else GOAL_CODING

    requested_preset = request.GET.get('preset', '').strip()

    # Optional clean client-side transfer from Smart Bag or Decision Studio (?skus=L1,M2&locked=L1&budget_paise=...)
    initial_transfer = None
    raw_skus = request.GET.get('skus', '').strip()
    if raw_skus:
        transfer_skus = [s.strip() for s in raw_skus.split(',') if s.strip()][:20]
        locked_set = {s.strip() for s in request.GET.get('locked', '').split(',') if s.strip()}
        valid_active_skus = set(
            Product.objects.filter(sku__in=transfer_skus, active=True).values_list('sku', flat=True)
        )
        transfer_items = [
            {'sku': sku, 'qty': 1, 'locked': sku in locked_set}
            for sku in dict.fromkeys(transfer_skus)
            if sku in valid_active_skus
        ]
        if transfer_items:
            t_budget = None
            raw_tb = request.GET.get('budget_paise', '').strip()
            if raw_tb:
                try:
                    t_budget_val = _parse_strict_int(raw_tb)
                    if 10000 <= t_budget_val <= 10_000_000_00:
                        t_budget = t_budget_val
                except ValueError:
                    t_budget = None
            t_strat = request.GET.get('strategy', '').strip()
            if t_strat not in ('max_savings', 'balanced_value', 'max_suitability'):
                t_strat = STRATEGY_BALANCED_VALUE
            initial_transfer = {
                'items': transfer_items,
                'goal': initial_goal,
                'strategy': t_strat,
                'budget_paise': t_budget,
            }

    if request.user.is_authenticated:
        user_key = f'user_{request.user.id}'
        user_cart = Cart.objects.filter(user=request.user).first()
        initial_cart_snapshot = serialize_user_cart_snapshot(user_cart)
    else:
        user_key = 'anon'
        initial_cart_snapshot = {
            'has_items': False,
            'items': [],
            'locked_skus': [],
            'budget_paise': DEFAULT_CANVAS_BUDGET_PAISE,
            'cart_fingerprint': '',
        }

    context = {
        'canvas_bootstrap': bootstrap_payload,
        'canvas_user_snapshot': initial_cart_snapshot,
        'canvas_config': {
            'user_key': user_key,
            'is_authenticated': request.user.is_authenticated,
            'username': request.user.username if request.user.is_authenticated else '',
            'initial_goal': initial_goal,
            'initial_preset': requested_preset,
            'initial_transfer': initial_transfer,
        },
        'dataset_mode': bootstrap_payload['dataset_mode'],
        'product_count': bootstrap_payload['product_count'],
    }
    return render(request, 'shop/canvas.html', context)


@require_POST
def canvas_evaluate_api(request):
    """
    Evaluate an independent Canvas draft against live DB stock, prices,
    compatibility rules, budget status, goal essentials, and ranked suggestions.
    Read-only: never mutates Cart or CartItem.
    """
    if len(request.body) > MAX_CANVAS_PAYLOAD_BYTES:
        return JsonResponse(
            {'status': 'error', 'message': 'Canvas evaluation payload exceeds 32 KB limit.'},
            status=400,
        )

    data, error_response = _parse_json_body(request)
    if error_response:
        return error_response

    cleaned, validation_err = validate_canvas_inputs(data)
    if validation_err or cleaned is None:
        return JsonResponse({'status': 'error', 'message': validation_err}, status=400)

    evaluation, eval_err = evaluate_canvas_draft(
        cleaned_items=cleaned['items'],
        goal_key=cleaned['goal_key'],
        strategy=cleaned['strategy'],
        budget_paise=cleaned['budget_paise'],
    )
    if eval_err or evaluation is None:
        return JsonResponse({'status': 'error', 'message': eval_err}, status=400)

    return JsonResponse(evaluation)


@require_POST
def canvas_optimize_api(request):
    """
    Generate a non-mutating before/after optimization preview for a Canvas draft.
    Bounds anonymous search budgets and always preserves explicit user locks.
    """
    if len(request.body) > MAX_CANVAS_PAYLOAD_BYTES:
        return JsonResponse(
            {'status': 'error', 'message': 'Canvas optimization payload exceeds 32 KB limit.'},
            status=400,
        )

    data, error_response = _parse_json_body(request)
    if error_response:
        return error_response

    cleaned, validation_err = validate_canvas_inputs(data)
    if validation_err or cleaned is None:
        return JsonResponse({'status': 'error', 'message': validation_err}, status=400)

    if request.user.is_authenticated:
        node_limit = CANVAS_AUTH_NODE_LIMIT
        timeout_seconds = CANVAS_AUTH_TIMEOUT_SECONDS
    else:
        node_limit = CANVAS_ANON_NODE_LIMIT
        timeout_seconds = CANVAS_ANON_TIMEOUT_SECONDS

    preview, preview_err = build_canvas_optimization_preview(
        cleaned_items=cleaned['items'],
        goal_key=cleaned['goal_key'],
        strategy=cleaned['strategy'],
        algorithm=cleaned['algorithm'],
        budget_paise=cleaned['budget_paise'],
        preserve_primary=cleaned['preserve_primary'],
        node_limit=node_limit,
        timeout_seconds=timeout_seconds,
    )
    if preview_err or preview is None:
        return JsonResponse({'status': 'error', 'message': preview_err}, status=400)

    return JsonResponse(preview)


@require_GET
def health_check(request):
    """Minimal liveness & database connectivity endpoint without exposing internal details."""
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1;')
            cursor.fetchone()
    except Exception:
        return JsonResponse({'status': 'error'}, status=503)
    return JsonResponse({'status': 'ok'})
