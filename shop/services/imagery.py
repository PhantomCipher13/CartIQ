"""
Centralized SKU-based product imagery resolver for CartIQ.

Ensures every surface (homepage, catalogue, product detail, Canvas, Smart Bag,
Smart Bag navbar overlay, and Decision Studio) resolves identical image URLs
for every product without assigning unrelated photographs to unphotographed SKUs.

Resolution order:
    1. Validated uploaded image (`product.uploaded_image`, FR-16)
    2. Explicit DB image override (`product.image`)
    3. Verified SKU-matched static studio photograph (`EXPLICIT_SKU_IMAGES`)
    4. Accurate hardware-typed SVG placeholder (`CATEGORY_SVG_FALLBACKS` +
       accessories subtype detection)
"""

from typing import Any, Dict

from django.templatetags.static import static


# Verified studio product photographs mapped strictly to matching SKUs.
# Do NOT reuse these assets for distinct exhibition or academic hardware SKUs.
EXPLICIT_SKU_IMAGES: Dict[str, str] = {
    'L1': 'shop/img/products/prod-novabook-pro.jpg',
    'L2': 'shop/img/products/prod-swiftbook-air.jpg',
    'M2': 'shop/img/products/prod-ergoslide-mouse.jpg',
    'H1': 'shop/img/products/prod-connectall-hub.jpg',
    'S1': 'shop/img/products/prod-speeddrive-ssd.jpg',
}

CATEGORY_SVG_FALLBACKS: Dict[str, str] = {
    'laptops': 'shop/img/laptop.svg',
    'mice': 'shop/img/mouse.svg',
    'bags-cases': 'shop/img/bag.svg',
    'hubs-adapters': 'shop/img/hub.svg',
    'storage': 'shop/img/storage.svg',
    'audio': 'shop/img/audio.svg',
}

CHARGER_SKUS = frozenset({'NB1', 'VL-AC01', 'VL-AC02', 'VL-AC03', 'VL-AC04'})


def _is_charger_product(product) -> bool:
    """Identify GaN chargers / PD bricks within the Accessories category."""
    sku = (getattr(product, 'sku', '') or '').strip().upper()
    if sku in CHARGER_SKUS:
        return True
    attrs = getattr(product, 'attributes', None)
    if isinstance(attrs, dict) and 'power_w' in attrs:
        return True
    slug = (getattr(product, 'slug', '') or '').lower()
    name = (getattr(product, 'name', '') or '').lower()
    return any(tok in slug or tok in name for tok in ('charger', 'gan', 'brick', 'fastcharge'))


def resolve_product_image(product) -> Dict[str, Any]:
    """
    Resolve canonical image metadata for a Product instance.

    Returns:
        dict with keys: url, static_path, source, is_placeholder, description.
    """
    uploaded = getattr(product, 'uploaded_image', None)
    if uploaded:
        try:
            url = uploaded.url
            return {
                'url': url,
                'static_path': '',
                'source': 'uploaded_image',
                'is_placeholder': False,
                'description': f'Uploaded product image ({getattr(uploaded, "name", "")})',
            }
        except ValueError:
            pass

    raw_image = (getattr(product, 'image', '') or '').strip()
    if raw_image:
        if raw_image.startswith('/') or raw_image.startswith('http://') or raw_image.startswith('https://'):
            return {
                'url': raw_image,
                'static_path': raw_image,
                'source': 'db_image_field',
                'is_placeholder': False,
                'description': 'Explicit Product.image URL override',
            }
        static_path = raw_image if raw_image.startswith('shop/') else f'shop/img/{raw_image}'
        return {
            'url': static(static_path),
            'static_path': static_path,
            'source': 'db_image_field',
            'is_placeholder': False,
            'description': 'Explicit Product.image static override',
        }

    sku = (getattr(product, 'sku', '') or '').strip().upper()
    if sku in EXPLICIT_SKU_IMAGES:
        static_path = EXPLICIT_SKU_IMAGES[sku]
        return {
            'url': static(static_path),
            'static_path': static_path,
            'source': 'curated_sku_photo',
            'is_placeholder': False,
            'description': f'Dedicated studio photograph for SKU {sku}',
        }

    category = getattr(product, 'category', None)
    cat_slug = (getattr(category, 'slug', '') or '').strip().lower() if getattr(product, 'category_id', None) or category else ''

    if cat_slug in CATEGORY_SVG_FALLBACKS:
        svg_path = CATEGORY_SVG_FALLBACKS[cat_slug]
    elif cat_slug == 'accessories' and _is_charger_product(product):
        svg_path = 'shop/img/charger.svg'
    elif _is_charger_product(product):
        svg_path = 'shop/img/charger.svg'
    else:
        svg_path = 'shop/img/cable.svg'

    return {
        'url': static(svg_path),
        'static_path': svg_path,
        'source': 'category_svg_fallback',
        'is_placeholder': True,
        'description': f'Typed SVG placeholder ({svg_path})',
    }


def resolve_product_image_url(product) -> str:
    """Return canonical resolved image URL string for templates and serializers."""
    return resolve_product_image(product)['url']
