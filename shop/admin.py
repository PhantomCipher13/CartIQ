"""
CartIQ Django Admin configuration.

The Django Admin provides a full CRUD web interface for all models at /admin/.
Access requires a superuser account: .venv\\Scripts\\python.exe manage.py createsuperuser

Admin features used:
  - list_display: columns shown in list view
  - list_filter: sidebar filter options
  - search_fields: search bar targets
  - prepopulated_fields: auto-fills slug from name
  - list_editable: inline editing in list view
  - inlines: nested model editing (CartItems inside Cart, OrderItems inside Order)
  - readonly_fields: computed properties displayed but not editable
"""

from django.contrib import admin
from .models import (
    Category, Product, Cart, CartItem,
    Compatibility, RecommendationRule, Order, OrderItem,
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'description')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)


class CartItemInline(admin.TabularInline):
    """Show CartItems nested inside the Cart admin page."""
    model = CartItem
    extra = 0
    readonly_fields = ('subtotal',)
    fields = ('product', 'quantity', 'locked', 'subtotal')


class OrderItemInline(admin.TabularInline):
    """Show OrderItems nested inside the Order admin page."""
    model = OrderItem
    extra = 0
    readonly_fields = ('subtotal',)
    fields = ('product_sku', 'product_name', 'unit_price', 'quantity', 'subtotal')


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('sku', 'name', 'brand', 'category', 'price', 'stock', 'rating', 'role', 'active')
    list_filter = ('category', 'role', 'active', 'brand')
    search_fields = ('sku', 'name', 'brand', 'description')
    prepopulated_fields = {'slug': ('name',)}
    list_editable = ('stock', 'active', 'price')
    ordering = ('sku',)
    fieldsets = (
        ('Identity', {
            'fields': ('sku', 'name', 'brand', 'slug', 'category', 'role', 'active'),
        }),
        ('Pricing & Stock', {
            'fields': ('price', 'stock', 'rating'),
        }),
        ('Content', {
            'fields': ('description', 'image', 'uploaded_image', 'attributes'),
        }),
    )


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ('user', 'budget', 'item_count', 'updated_at')
    readonly_fields = ('item_count', 'total', 'updated_at')
    inlines = [CartItemInline]
    search_fields = ('user__username',)


@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display = ('cart', 'product', 'quantity', 'locked', 'subtotal')
    list_filter = ('locked',)
    readonly_fields = ('subtotal',)


@admin.register(Compatibility)
class CompatibilityAdmin(admin.ModelAdmin):
    list_display = ('primary', 'accessory', 'allowed', 'reason')
    list_filter = ('allowed', 'primary__category', 'accessory__category')
    search_fields = ('primary__sku', 'accessory__sku', 'reason')
    ordering = ('primary__sku', 'accessory__sku')


@admin.register(RecommendationRule)
class RecommendationRuleAdmin(admin.ModelAdmin):
    list_display = ('source', 'target', 'priority', 'reason')
    list_filter = ('priority',)
    search_fields = ('source__sku', 'target__sku', 'reason')
    ordering = ('-priority', 'source__sku')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'total', 'status', 'created_at')
    list_filter = ('status',)
    readonly_fields = ('created_at',)
    search_fields = ('user__username',)
    inlines = [OrderItemInline]
