"""
CartIQ shop URL patterns.

Included by cartiq/urls.py via include('shop.urls').
No app_name namespace — URL names are global (e.g., {% url 'home' %}).

URL structure:
  /                        → home
  /products/               → product catalogue (search + filter)
  /products/<slug>/        → product detail
  /cart/                   → cart page (GET)
  /cart/add/               → add to cart (POST → JSON)
  /cart/update/            → update quantity (POST → JSON)
  /cart/remove/            → remove item (POST → JSON)
  /cart/budget/            → set budget (POST → JSON)
  /cart/lock/              → toggle item lock (POST → JSON)
  /recommendations/        → get intelligent recommendations & bundles (GET → JSON)
  /cart/optimize/preview/  → preview greedy optimization proposal (POST → JSON)
  /cart/optimize/accept/   → accept optimization proposal atomically (POST → JSON)
  /cart/bundle/add/        → add collective bundle to cart (POST → JSON)
  /orders/                 → order history
  /register/               → user registration
"""

from django.urls import path
from . import views

urlpatterns = [
    # Catalogue
    path('', views.home, name='home'),
    path('products/', views.product_list, name='product_list'),
    path('products/<slug:slug>/', views.product_detail, name='product_detail'),

    # Cart — JSON API (POST only except cart_detail & cart_overlay_api)
    path('cart/', views.cart_detail, name='cart'),
    path('cart/overlay/', views.cart_overlay_api, name='cart_overlay_api'),
    path('cart/add/', views.cart_add, name='cart_add'),
    path('cart/update/', views.cart_update, name='cart_update'),
    path('cart/remove/', views.cart_remove, name='cart_remove'),
    path('cart/swap/', views.cart_swap, name='cart_swap'),
    path('cart/budget/', views.cart_set_budget, name='cart_set_budget'),
    path('cart/lock/', views.cart_toggle_lock, name='cart_toggle_lock'),

    # Intelligence & Optimization APIs
    path('recommendations/', views.recommendations_api, name='recommendations_api'),
    path('cart/optimize/preview/', views.cart_optimize_preview, name='cart_optimize_preview'),
    path('cart/optimize/accept/', views.cart_optimize_accept, name='cart_optimize_accept'),
    path('cart/bundle/add/', views.cart_add_bundle, name='cart_add_bundle'),

    # V2 Innovation Extension: Goal-based Setup Builder & Three-Strategy Studio
    path('setup/builder/', views.goal_builder_view, name='goal_builder'),
    path('setup/builder/optimize/', views.goal_builder_optimize_api, name='goal_builder_optimize_api'),
    path('setup/builder/compare/', views.goal_builder_compare_api, name='goal_builder_compare_api'),

    # Stage D: Interactive CartIQ Canvas V1
    path('canvas/', views.canvas_view, name='canvas'),
    path('canvas/evaluate/', views.canvas_evaluate_api, name='canvas_evaluate_api'),
    path('canvas/optimize/', views.canvas_optimize_api, name='canvas_optimize_api'),

    # Checkout & Orders (Phase 06)
    path('checkout/', views.checkout_view, name='checkout'),
    path('checkout/confirm/', views.checkout_confirm, name='checkout_confirm'),
    path('checkout/success/<int:order_id>/', views.checkout_success_view, name='checkout_success'),
    path('orders/', views.order_list, name='order_list'),
    path('orders/<int:order_id>/', views.order_detail_view, name='order_detail'),

    # Analytics Dashboard (Phase 06)
    path('analytics/', views.analytics_dashboard_view, name='analytics_dashboard'),

    # Auth & Health Check
    path('register/', views.register_view, name='register'),
    path('health/', views.health_check, name='health_check'),
]
