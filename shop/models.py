"""
CartIQ data models — the 'M' in Django's MTV pattern.

Each class maps to a database table via Django's ORM (Object-Relational Mapper).
The ORM translates Python operations into SQL automatically.

Monetary values:
  - price, budget, total → stored as DecimalField (exact decimal arithmetic)
  - For ranking/arithmetic in services → converted to integer paise (× 100)
  - Never use float for money

Design decisions:
  - Cart: OneToOneField to User means one active cart per user
  - CartItem: unique_together prevents duplicate products in a cart
  - Compatibility: default deny — if no record exists, pair is incompatible
  - OrderItem: snapshots name, SKU, price — protects order history from catalogue changes
"""

from decimal import Decimal
from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError
from django.templatetags.static import static

from .formatting import format_inr_decimal
from .validators import product_image_upload_path, validate_product_image_upload


class Category(models.Model):
    """
    Product category — e.g., Laptops, Mice, Bags.
    slug is a URL-safe identifier: 'Bags & Cases' → 'bags-cases'
    """
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = 'categories'
        ordering = ['name']

    def __str__(self):
        return self.name


class Product(models.Model):
    """
    A product in the catalogue.

    role:
        'primary'   — the main purchase (e.g., a laptop). Locked by optimizer.
        'accessory' — an add-on (e.g., mouse, bag). Can be substituted by optimizer.

    attributes (JSON):
        Flexible key-value store for product specs without fixed columns.
        Examples: {"port": "USB-C", "size_inch": "15.6", "connectivity": "wireless"}

    price_paise property:
        Converts Decimal INR to integer paise for exact arithmetic in service functions.
        1 INR = 100 paise; ₹50,000 = 5,000,000 paise.
    """
    ROLE_PRIMARY = 'primary'
    ROLE_ACCESSORY = 'accessory'
    ROLE_CHOICES = [
        (ROLE_PRIMARY, 'Primary'),
        (ROLE_ACCESSORY, 'Accessory'),
    ]

    sku = models.CharField(max_length=20, unique=True, help_text='Stock Keeping Unit — unique product code')
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='products')
    name = models.CharField(max_length=200)
    brand = models.CharField(max_length=100)
    slug = models.SlugField(max_length=240, unique=True, help_text='URL-safe identifier generated from name')
    description = models.TextField(blank=True)

    # Price: stored as Decimal for exact representation; displayed as ₹
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text='Price in INR (Decimal). Never use float for money.',
    )

    stock = models.PositiveIntegerField(default=0, help_text='Available units; 0 = out of stock')

    rating = models.DecimalField(
        max_digits=3,
        decimal_places=1,
        default=Decimal('0.0'),
        validators=[
            MinValueValidator(Decimal('0.0')),
            MaxValueValidator(Decimal('5.0')),
        ],
        help_text='Synthetic demo rating 0.0–5.0; not from real customers',
    )

    # Static asset path fallback preserved alongside validated user/admin upload support
    image = models.CharField(
        max_length=200,
        blank=True,
        help_text='Relative static path to image asset; blank uses category illustration fallback',
    )
    uploaded_image = models.ImageField(
        upload_to=product_image_upload_path,
        blank=True,
        null=True,
        validators=[validate_product_image_upload],
        help_text='Optional validated product image upload (JPEG/PNG/WebP, max 2 MB)',
    )

    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default=ROLE_ACCESSORY)

    attributes = models.JSONField(
        default=dict,
        blank=True,
        help_text='Product specs e.g. {"port": "USB-C", "size_inch": "15.6"}',
    )

    active = models.BooleanField(default=True, help_text='Inactive products hidden from catalogue')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f'{self.sku} — {self.name}'

    @property
    def price_paise(self) -> int:
        """
        Price as integer paise (1 INR = 100 paise).
        Use this for all arithmetic in service functions — no float rounding risk.
        Example: Decimal('50000.00') → 5_000_000
        """
        return int(self.price * 100)

    @property
    def in_stock(self) -> bool:
        """True if at least one unit is available."""
        return self.stock > 0

    @property
    def formatted_price(self) -> str:
        """Formatted INR string with Indian grouping, preserving non-zero paise."""
        return format_inr_decimal(self.price)

    @property
    def display_image_url(self) -> str:
        """
        Return validated uploaded image URL when present; otherwise preserve
        static product assets and category-level vector fallbacks.
        """
        if self.uploaded_image:
            try:
                return self.uploaded_image.url
            except ValueError:
                pass
        if self.image:
            cleaned = self.image.strip()
            if cleaned.startswith('/') or cleaned.startswith('http://') or cleaned.startswith('https://'):
                return cleaned
            if cleaned.startswith('shop/'):
                return static(cleaned)
            return static(f'shop/img/{cleaned}')
        cat_slug = self.category.slug if self.category_id else ''
        cat_map = {
            'laptops': 'shop/img/laptop.svg',
            'mice': 'shop/img/mouse.svg',
            'bags-cases': 'shop/img/bag.svg',
            'hubs-adapters': 'shop/img/hub.svg',
            'storage': 'shop/img/storage.svg',
            'audio': 'shop/img/cable.svg',
        }
        if cat_slug in cat_map:
            return static(cat_map[cat_slug])
        if 'charger' in (self.slug or ''):
            return static('shop/img/charger.svg')
        return static('shop/img/cable.svg')


class Cart(models.Model):
    """
    One active cart per authenticated user (OneToOneField).

    budget:
        null until the customer sets it.
        Over-budget is a *draft* state — allowed in cart, blocked at checkout.

    total / remaining_paise / utilization_pct:
        Computed properties — not stored in DB.
        Always recalculated from live CartItem prices.
        Never store a computed total; catalogue prices may change.
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='cart',
        help_text='Each user has exactly one active cart (OneToOne)',
    )
    budget = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.01'))],
        help_text='Customer budget in INR; null until set',
    )
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'Cart({self.user.username})'

    @property
    def total(self) -> Decimal:
        """Sum of all CartItem subtotals as Decimal INR."""
        return sum(
            (item.subtotal for item in self.items.select_related('product').all()),
            Decimal('0.00'),
        )

    @property
    def total_paise(self) -> int:
        """Cart total in integer paise for arithmetic."""
        return int(self.total * 100)

    @property
    def remaining_paise(self):
        """
        Remaining budget in paise, or None if no budget set.
        Negative value means cart is over budget.
        """
        if self.budget is None:
            return None
        return int(self.budget * 100) - self.total_paise

    @property
    def utilization_pct(self):
        """
        Budget utilization percentage (0–100+), or None if no budget.
        > 100 means over budget.
        """
        if self.budget is None or self.budget == 0:
            return None
        return float(self.total / self.budget * 100)

    @property
    def item_count(self) -> int:
        """Number of distinct product lines in this cart."""
        return self.items.count()


class CartItem(models.Model):
    """
    One row per product SKU in a cart.

    unique_together = ('cart', 'product'):
        Enforces at the DB level that the same product cannot appear twice.
        The service layer also checks this, but the DB constraint is the
        final safety net even if form validation fails.

    locked:
        True = customer has pinned this item; the optimizer will not replace it.
        Primary products are always protected regardless of this flag.
    """
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name='cart_items')
    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
        help_text='Must be >= 1; use cart_remove to delete the item',
    )
    locked = models.BooleanField(
        default=False,
        help_text='Locked items are protected from optimizer substitution',
    )

    class Meta:
        unique_together = [('cart', 'product')]

    def __str__(self):
        return f'{self.quantity}× {self.product.sku} in {self.cart}'

    @property
    def subtotal(self) -> Decimal:
        """Line total as Decimal INR (live price × quantity)."""
        return self.product.price * self.quantity

    @property
    def subtotal_paise(self) -> int:
        return int(self.subtotal * 100)


class Compatibility(models.Model):
    """
    Explicit compatibility record between a primary product and an accessory.

    Default deny policy:
        If NO record exists for a (primary, accessory) pair,
        the pair is treated as INCOMPATIBLE (unknown = not approved).
        This is the safe default — we never recommend untested combinations.

    allowed=True  → compatible (may appear in recommendations)
    allowed=False → explicitly incompatible (documented reason)
    """
    primary = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='compatibility_as_primary',
        limit_choices_to={'role': 'primary'},
    )
    accessory = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='compatibility_as_accessory',
        limit_choices_to={'role': 'accessory'},
    )
    allowed = models.BooleanField(
        default=True,
        help_text='True = compatible; False = explicitly incompatible',
    )
    reason = models.CharField(max_length=300, blank=True)

    class Meta:
        unique_together = [('primary', 'accessory')]
        verbose_name_plural = 'compatibility records'

    def __str__(self):
        status = 'compatible' if self.allowed else 'incompatible'
        return f'{self.primary.sku} ↔ {self.accessory.sku}: {status}'

    def clean(self):
        """DB-level guard: a product cannot be compatible with itself."""
        if self.primary_id and self.accessory_id:
            if self.primary_id == self.accessory_id:
                raise ValidationError('A product cannot be compatible with itself.')


class RecommendationRule(models.Model):
    """
    Curated rule: when source (primary product) is in cart, recommend target (accessory).

    priority (0–100):
        Administrator-curated relevance score.
        Higher priority = more prominently recommended.
        One component of the weighted ranking formula S.

    This is NOT a machine-learning model — rules are hand-curated.
    Unknown products are not recommended until a rule is added.
    """
    source = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='rules_as_source',
        help_text='Primary product that triggers this recommendation',
    )
    target = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='rules_as_target',
        help_text='Accessory product to recommend',
    )
    priority = models.IntegerField(
        default=50,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text='Relevance 0–100; higher = higher in rankings',
    )
    reason = models.CharField(
        max_length=300,
        help_text='Human-readable explanation shown to the customer',
    )

    class Meta:
        unique_together = [('source', 'target')]

    def __str__(self):
        return f'Rule: {self.source.sku} → {self.target.sku} (P={self.priority})'

    def clean(self):
        if self.source_id and self.target_id:
            if self.source_id == self.target_id:
                raise ValidationError('A product cannot have a recommendation rule pointing to itself.')


class Order(models.Model):
    """
    A confirmed purchase (Phase 06).
    Snapshots total, budget, savings, and order lines at purchase time.
    """
    STATUS_PENDING = 'pending'
    STATUS_CONFIRMED = 'confirmed'
    STATUS_CANCELLED = 'cancelled'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_CONFIRMED, 'Confirmed'),
        (STATUS_CANCELLED, 'Cancelled'),
    ]

    PAYMENT_COD = 'cod'
    PAYMENT_SIMULATION = 'simulation'
    PAYMENT_CHOICES = [
        (PAYMENT_COD, 'Cash on Delivery (COD)'),
        (PAYMENT_SIMULATION, 'Simulated Payment (Demo Sandbox)'),
    ]

    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='orders')
    total = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text='Total at time of order (Decimal INR)',
    )
    budget_snapshot = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text='Customer budget at time of order; null if no budget was set',
    )
    savings_realized = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text='Actual savings realized via optimization proposals on this order',
    )
    payment_method = models.CharField(
        max_length=30,
        choices=PAYMENT_CHOICES,
        default=PAYMENT_COD,
        help_text='Simulated payment or COD — no live gateway integration',
    )
    idempotency_key = models.CharField(
        max_length=64,
        blank=True,
        null=True,
        help_text='Per-user unique submission token to prevent duplicate order placement',
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'idempotency_key'],
                condition=models.Q(idempotency_key__isnull=False),
                name='unique_order_idempotency_per_user',
            ),
        ]

    def __str__(self):
        return f'Order #{self.pk} by {self.user.username} — ₹{self.total:,.2f}'

    @property
    def total_paise(self) -> int:
        return int(self.total * 100)

    @property
    def budget_snapshot_paise(self):
        return int(self.budget_snapshot * 100) if self.budget_snapshot is not None else None

    @property
    def savings_realized_paise(self) -> int:
        return int(self.savings_realized * 100)


class OrderItem(models.Model):
    """
    One line of an order — snapshots product details at purchase time.

    Why snapshot?
        If the catalogue price changes after an order, the order total must
        remain accurate. We store product_name, product_sku, unit_price as
        immutable copies at the time of checkout.

    product FK:
        Points to the live product for display purposes.
        Nullable — protects order history if a product is deleted.
    """
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text='Reference to live product; null if product deleted from catalogue',
    )
    product_name = models.CharField(max_length=200, help_text='Snapshot of name at order time')
    product_sku = models.CharField(max_length=20, help_text='Snapshot of SKU at order time')
    category_name = models.CharField(max_length=100, blank=True, help_text='Snapshot of category name')
    unit_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text='Snapshot of price at order time (Decimal INR)',
    )
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    def __str__(self):
        return f'{self.quantity}× {self.product_sku} in Order #{self.order_id}'

    @property
    def subtotal(self) -> Decimal:
        return self.unit_price * self.quantity

    @property
    def subtotal_paise(self) -> int:
        return int(self.subtotal * 100)
