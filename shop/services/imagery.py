"""
Centralized, scalable SKU-based product imagery resolver for CartIQ.

Ensures every surface (Homepage, Catalogue, Product Detail, Cart / Smart Bag,
Navbar Overlay, CartIQ Canvas, and Decision Studio) resolves deterministic,
provenance-tracked URLs per SKU and supports dropping web-optimized assets into
`shop/static/shop/img/catalog/<SKU>/` with zero template edits or database resets.

Asset Production Directory Structure:
    assets/masters/<SKU>/master.png        Archival native studio masters (actual 1152x864 4:3 PNG; never upscaled)
    assets/masters/<SKU>/prompt_provenance.json
    shop/static/shop/img/catalog/manifest.json
    shop/static/shop/img/catalog/<SKU>/card.webp   (4:3 catalogue card, 960x720)
    shop/static/shop/img/catalog/<SKU>/thumb.webp  (1:1 Smart Bag / Canvas thumb, 480x480)
    shop/static/shop/img/catalog/<SKU>/hero.webp   (Detail spotlight, native 1152x864 4:3)
    shop/static/shop/img/catalog/<SKU>/gallery/    (Optional numbered gallery *.webp/*.jpg)

Resolution precedence (per variant 'card' | 'thumb' | 'hero'):
    1. Validated uploaded image (`product.uploaded_image`, FR-16)
    2. Explicit DB image override (`product.image`)
    3. Drop-in SKU catalog directory (`shop/static/shop/img/catalog/<SKU>/`)
    4. Verified academic SKU studio photographs (`EXPLICIT_SKU_IMAGES`)
    5. Hardware-typed vector SVG fallback (`CATEGORY_SVG_FALLBACKS` +
       accessories GaN charger subtype detection)
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

from django.conf import settings
from django.templatetags.static import static


STATIC_IMG_ROOT = Path(settings.BASE_DIR) / 'shop' / 'static' / 'shop' / 'img'
CATALOG_REL_DIR = 'shop/img/catalog'
CATALOG_FS_ROOT = Path(settings.BASE_DIR) / 'shop' / 'static' / 'shop' / 'img' / 'catalog'
MASTER_FS_ROOT = Path(settings.BASE_DIR) / 'assets' / 'masters'
CATALOG_MANIFEST_PATH = CATALOG_FS_ROOT / 'manifest.json'

# Ordered candidate filenames per requested surface variant
VARIANT_CANDIDATES: Dict[str, tuple] = {
    'card': ('card.webp', 'card.jpg', 'card.png', 'hero.webp', 'hero.jpg', 'hero.png'),
    'thumb': ('thumb.webp', 'thumb.jpg', 'thumb.png', 'card.webp', 'card.jpg', 'card.png'),
    'hero': ('hero.webp', 'hero.jpg', 'hero.png', 'card.webp', 'card.jpg', 'card.png'),
}

ALLOWED_GALLERY_EXTS = ('.webp', '.jpg', '.jpeg', '.png')

# Verified studio product photographs mapped strictly to matching academic SKUs.
# Never reuse these assets for unrelated academic or exhibition hardware SKUs.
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


def _safe_sku_dirname(raw_sku: str) -> str:
    """Normalize SKU folder lookup without risking path traversal."""
    cleaned = ''.join(ch for ch in (raw_sku or '').strip().upper() if ch.isalnum() or ch in ('-', '_'))
    return cleaned


def _find_catalog_variant(sku: str, variant: str, catalog_root: Optional[Path] = None) -> Optional[str]:
    """Locate an existing web-optimized static relative path under catalog/<SKU>/."""
    safe_sku = _safe_sku_dirname(sku)
    if not safe_sku:
        return None
    root = catalog_root or CATALOG_FS_ROOT
    sku_dir = root / safe_sku
    if not sku_dir.is_dir():
        return None

    candidates = VARIANT_CANDIDATES.get(variant, VARIANT_CANDIDATES['card'])
    for fname in candidates:
        candidate = sku_dir / fname
        if candidate.is_file() and candidate.stat().st_size > 0:
            return f'{CATALOG_REL_DIR}/{safe_sku}/{fname}'
    return None


def get_product_gallery_urls(
    product,
    catalog_root: Optional[Path] = None,
) -> List[str]:
    """
    Auto-discover optional static gallery frames in `catalog/<SKU>/gallery/`
    sorted deterministically by filename (`01.webp`, `02.webp`, ...).
    """
    sku = _safe_sku_dirname(getattr(product, 'sku', ''))
    if not sku:
        return []
    root = catalog_root or CATALOG_FS_ROOT
    gal_dir = root / sku / 'gallery'
    if not gal_dir.is_dir():
        return []

    files = sorted(
        f for f in gal_dir.iterdir()
        if f.is_file() and f.suffix.lower() in ALLOWED_GALLERY_EXTS and f.stat().st_size > 0
    )
    return [static(f'{CATALOG_REL_DIR}/{sku}/gallery/{f.name}') for f in files]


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


def resolve_product_image(
    product,
    variant: str = 'card',
    catalog_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Resolve canonical image metadata for a Product instance and requested variant.

    Parameters:
        product: Product ORM instance or stub carrying sku/category/attributes.
        variant: 'card' (catalogue/home 4:3), 'thumb' (canvas/cart 1:1), or 'hero' (detail spotlight).
        catalog_root: Optional override Path (used for isolated automated testing).

    Returns:
        dict with keys: url, static_path, source, variant, is_placeholder, description.
    """
    uploaded = getattr(product, 'uploaded_image', None)
    if uploaded:
        try:
            url = uploaded.url
            return {
                'url': url,
                'static_path': '',
                'source': 'uploaded_image',
                'variant': variant,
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
                'variant': variant,
                'is_placeholder': False,
                'description': 'Explicit Product.image URL override',
            }
        static_path = raw_image if raw_image.startswith('shop/') else f'shop/img/{raw_image}'
        return {
            'url': static(static_path),
            'static_path': static_path,
            'source': 'db_image_field',
            'variant': variant,
            'is_placeholder': False,
            'description': 'Explicit Product.image static override',
        }

    sku = (getattr(product, 'sku', '') or '').strip().upper()
    catalog_match = _find_catalog_variant(sku, variant=variant, catalog_root=catalog_root)
    if catalog_match:
        return {
            'url': static(catalog_match),
            'static_path': catalog_match,
            'source': 'catalog_sku_asset',
            'variant': variant,
            'is_placeholder': False,
            'description': f'SKU catalog asset ({catalog_match})',
        }

    if sku in EXPLICIT_SKU_IMAGES:
        static_path = EXPLICIT_SKU_IMAGES[sku]
        return {
            'url': static(static_path),
            'static_path': static_path,
            'source': 'curated_sku_photo',
            'variant': variant,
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
        'variant': variant,
        'is_placeholder': True,
        'description': f'Typed SVG placeholder ({svg_path})',
    }


def resolve_product_image_url(
    product,
    variant: str = 'card',
    catalog_root: Optional[Path] = None,
) -> str:
    """Return canonical resolved image URL string for templates and serializers."""
    return resolve_product_image(product, variant=variant, catalog_root=catalog_root)['url']
