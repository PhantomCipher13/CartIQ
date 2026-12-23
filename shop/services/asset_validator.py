"""
Reproducible product asset validator for CartIQ (Stage F1+).

Audits:
- Missing SKU photography (strictly separating completed real photos from typed SVGs)
- Manifest & CSV SKU alignment (incorrect mappings or unknown directories)
- Broken image references / non-existent static or uploaded files
- Duplicate binary image files across distinct SKUs via SHA-256 content hashes
- Web image dimensions, aspect ratios, pixel decoding & file-size ceilings
- Offline availability (no external http:// / https:// URLs in catalogue imagery)
- Honest placeholder coverage metrics (SVGs are NEVER counted as product photos)
"""

import csv
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from django.conf import settings
from PIL import Image, UnidentifiedImageError

from shop.models import Product
from shop.services.imagery import (
    ALLOWED_GALLERY_EXTS,
    CATALOG_FS_ROOT,
    CATALOG_MANIFEST_PATH,
    EXPLICIT_SKU_IMAGES,
    MASTER_FS_ROOT,
    VARIANT_CANDIDATES,
    get_product_gallery_urls,
    resolve_product_image,
)


STATIC_ROOT = Path(settings.BASE_DIR) / 'shop' / 'static'
EXPANDED_CSV_PATH = Path(settings.BASE_DIR) / 'datasets' / 'expanded' / 'products.csv'

WEB_SIZE_CAPS_KB: Dict[str, int] = {
    'card': 250,
    'thumb': 90,
    'hero': 450,
    'gallery': 300,
    'legacy': 1200,
}

VARIANT_MIN_DIMS: Dict[str, tuple] = {
    'card': (600, 450),
    'thumb': (256, 256),
    'hero': (800, 600),
    'gallery': (600, 450),
    'legacy': (400, 300),
}

REAL_PHOTO_SOURCES = frozenset({'catalog_sku_asset', 'curated_sku_photo', 'uploaded_image'})


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _variant_from_filename(filename: str) -> str:
    stem = Path(filename).stem.lower()
    if stem in ('card', 'thumb', 'hero'):
        return stem
    return 'gallery'


def _inspect_raster_file(
    file_path: Path,
    role: str,
    context_label: str,
    errors: List[str],
    warnings: List[str],
) -> Optional[Dict[str, Any]]:
    if not file_path.is_file():
        errors.append(f'{context_label}: missing image file {file_path}')
        return None
    size_bytes = file_path.stat().st_size
    if size_bytes == 0:
        errors.append(f'{context_label}: empty 0-byte image {file_path}')
        return None

    size_kb = round(size_bytes / 1024, 2)
    max_kb = WEB_SIZE_CAPS_KB.get(role, 450)
    if size_kb > max_kb:
        errors.append(f'{context_label}: file {file_path.name} is {size_kb} KB (exceeds {max_kb} KB {role} budget)')

    try:
        with Image.open(file_path) as im:
            im.verify()
        with Image.open(file_path) as im2:
            width, height = im2.size
            fmt = (im2.format or '').upper()
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        errors.append(f'{context_label}: corrupted or unreadable raster image {file_path.name}: {exc}')
        return None

    if fmt not in {'WEBP', 'JPEG', 'PNG'}:
        errors.append(f'{context_label}: unsupported format {fmt} for {file_path.name} (allowed: WEBP, JPEG, PNG)')

    min_w, min_h = VARIANT_MIN_DIMS.get(role, (400, 300))
    if width < min_w or height < min_h:
        errors.append(
            f'{context_label}: dimensions {width}x{height} below minimum {min_w}x{min_h} for {role} ({file_path.name})'
        )

    if role == 'thumb' and abs(width - height) > max(4, int(max(width, height) * 0.05)):
        warnings.append(f'{context_label}: thumb {file_path.name} ({width}x{height}) is not square (expected 1:1)')

    return {
        'path': str(file_path),
        'format': fmt,
        'width': width,
        'height': height,
        'size_kb': size_kb,
        'sha256': _sha256_file(file_path),
    }


def validate_catalogue_assets(
    catalog_root: Optional[Path] = None,
    manifest_path: Optional[Path] = None,
    static_root: Optional[Path] = None,
    master_root: Optional[Path] = None,
    strict_completed: bool = False,
) -> Dict[str, Any]:
    """
    Validate all active product images, catalog SKU asset folders, manifest consistency,
    duplicate binaries, file sizes/dimensions, anti-upscaling invariants, and placeholder honesty.
    """
    cat_root = catalog_root or CATALOG_FS_ROOT
    m_path = manifest_path or (cat_root / 'manifest.json' if catalog_root else CATALOG_MANIFEST_PATH)
    s_root = static_root or STATIC_ROOT
    mas_root = master_root or MASTER_FS_ROOT

    errors: List[str] = []
    warnings: List[str] = []

    known_csv_skus = set()
    if EXPANDED_CSV_PATH.is_file():
        with EXPANDED_CSV_PATH.open(encoding='utf-8') as fh:
            for row in csv.DictReader(fh):
                if row.get('sku'):
                    known_csv_skus.add(row['sku'].strip().upper())

    db_products = list(Product.objects.filter(active=True).select_related('category').order_by('sku'))
    db_sku_set = {p.sku.strip().upper() for p in db_products}
    from shop.management.commands.seed_demo import PRODUCTS as ACADEMIC_PRODUCTS
    known_academic_skus = {p['sku'].strip().upper() for p in ACADEMIC_PRODUCTS}
    valid_sku_universe = known_csv_skus | db_sku_set | known_academic_skus

    # 1. Validate manifest.json structure & SKU alignment
    manifest_data: Dict[str, Any] = {}
    if not m_path.is_file():
        errors.append(f'Missing catalog asset manifest: {m_path}')
    else:
        try:
            manifest_data = json.loads(m_path.read_text(encoding='utf-8'))
        except (ValueError, OSError) as exc:
            errors.append(f'Invalid JSON in {m_path}: {exc}')

    manifest_skus = {}
    if isinstance(manifest_data, dict):
        for entry in manifest_data.get('skus', []):
            if isinstance(entry, dict) and entry.get('sku'):
                sku_key = entry['sku'].strip().upper()
                manifest_skus[sku_key] = entry
        for sku in known_csv_skus:
            if manifest_data and sku not in manifest_skus:
                errors.append(f'Manifest missing expanded CSV SKU entry: {sku}')
        for m_sku, m_entry in manifest_skus.items():
            dataset_tag = m_entry.get('dataset', '')
            if dataset_tag == 'exhibition' and known_csv_skus and m_sku not in known_csv_skus:
                warnings.append(f'Exhibition manifest SKU {m_sku} not in expanded CSV')
            elif dataset_tag == 'academic' and m_sku not in known_academic_skus:
                warnings.append(f'Academic manifest SKU {m_sku} not in academic fixture')
            elif not dataset_tag and m_sku not in valid_sku_universe:
                warnings.append(f'Manifest SKU {m_sku} not in known catalog universe')

    # 2. Scan drop-in catalog/<SKU>/ directories for orphan SKUs, disallowed files, & invalid specs
    allowed_top_filenames = set().union(*VARIANT_CANDIDATES.values())
    catalog_sku_dirs: List[str] = []
    hash_to_skus: Dict[str, List[str]] = {}
    gallery_files_count = 0

    if cat_root.is_dir():
        for child in sorted(cat_root.iterdir()):
            if child.is_file():
                if child.name not in {'manifest.json', 'README.md', '.gitkeep'}:
                    warnings.append(f'Unexpected top-level file in catalog root: {child.name}')
                continue
            sku_name = child.name.strip().upper()
            catalog_sku_dirs.append(sku_name)
            if valid_sku_universe and sku_name not in valid_sku_universe:
                errors.append(f'Unrecognized catalog directory for unknown SKU: {sku_name}')
            sku_hero_size = None
            for item in sorted(child.iterdir()):
                if item.is_file():
                    if item.name not in allowed_top_filenames:
                        errors.append(f'{sku_name}: unsupported file name {item.name} in SKU directory')
                        continue
                    role = _variant_from_filename(item.name)
                    meta = _inspect_raster_file(item, role=role, context_label=f'{sku_name}/{item.name}', errors=errors, warnings=warnings)
                    if meta:
                        hash_to_skus.setdefault(meta['sha256'], []).append(f'{sku_name}/{item.name}')
                        if role == 'hero':
                            sku_hero_size = (meta['width'], meta['height'])
                elif item.is_dir() and item.name == 'gallery':
                    for gfile in sorted(item.iterdir()):
                        if not gfile.is_file():
                            continue
                        if gfile.suffix.lower() not in ALLOWED_GALLERY_EXTS:
                            errors.append(f'{sku_name}/gallery/{gfile.name}: disallowed extension')
                            continue
                        gallery_files_count += 1
                        meta = _inspect_raster_file(gfile, role='gallery', context_label=f'{sku_name}/gallery/{gfile.name}', errors=errors, warnings=warnings)
                        if meta:
                            hash_to_skus.setdefault(meta['sha256'], []).append(f'{sku_name}/gallery/{gfile.name}')
                else:
                    errors.append(f'{sku_name}: unexpected subdirectory {item.name}')

            # Anti-upscaling integrity check when archival master.png is present
            master_png = mas_root / sku_name / 'master.png'
            if master_png.is_file() and sku_hero_size is not None:
                try:
                    with Image.open(master_png) as mim:
                        mw, mh = mim.size
                    hw, hh = sku_hero_size
                    if hw > mw or hh > mh:
                        errors.append(
                            f'{sku_name}: hero dimensions {hw}x{hh} exceed native master {mw}x{mh} (artificial upscaling forbidden)'
                        )
                except (UnidentifiedImageError, OSError, ValueError) as exc:
                    errors.append(f'{sku_name}: unreadable archival master {master_png.name}: {exc}')

    # 3. Validate legacy curated SKU studio images on disk
    for leg_sku, rel_static in EXPLICIT_SKU_IMAGES.items():
        fpath = s_root / rel_static
        meta = _inspect_raster_file(fpath, role='legacy', context_label=f'legacy:{leg_sku}', errors=errors, warnings=warnings)
        if meta:
            hash_to_skus.setdefault(meta['sha256'], []).append(f'{leg_sku}:{rel_static}')

    # 4. Detect duplicate raster content hashes across DIFFERENT SKUs
    duplicate_hashes: Dict[str, List[str]] = {}
    for digest, owners in hash_to_skus.items():
        owner_skus = {o.split('/')[0].split(':')[0] for o in owners}
        if len(owner_skus) > 1:
            duplicate_hashes[digest] = owners
            errors.append(f'Duplicate image binary shared across SKUs {sorted(owner_skus)}: {owners}')

    # 5. Inspect resolution per active DB product across variants
    photographed_skus: List[str] = []
    placeholder_skus: List[str] = []
    missing_refs: List[str] = []
    per_sku: List[Dict[str, Any]] = []

    for prod in db_products:
        sku = prod.sku.strip().upper()
        card_info = resolve_product_image(prod, variant='card', catalog_root=cat_root)
        thumb_info = resolve_product_image(prod, variant='thumb', catalog_root=cat_root)
        hero_info = resolve_product_image(prod, variant='hero', catalog_root=cat_root)
        gal_urls = get_product_gallery_urls(prod, catalog_root=cat_root)

        for v_name, v_info in (('card', card_info), ('thumb', thumb_info), ('hero', hero_info)):
            url = v_info['url']
            if url.startswith('http://') or url.startswith('https://'):
                errors.append(f'{sku} ({v_name}): external non-offline URL forbidden: {url}')
            sp = v_info['static_path']
            if sp:
                disk_file = s_root / sp
                if not disk_file.is_file() or disk_file.stat().st_size == 0:
                    msg = f'{sku} ({v_name}): broken static reference {sp}'
                    missing_refs.append(msg)
                    errors.append(msg)
            elif v_info['source'] == 'uploaded_image':
                try:
                    up_path = Path(prod.uploaded_image.path)
                    if not up_path.is_file():
                        msg = f'{sku}: uploaded_image missing on disk ({up_path})'
                        missing_refs.append(msg)
                        errors.append(msg)
                except Exception:
                    pass

        is_real_photo = (card_info['source'] in REAL_PHOTO_SOURCES) and (not card_info['is_placeholder'])
        if is_real_photo:
            photographed_skus.append(sku)
        else:
            placeholder_skus.append(sku)

        per_sku.append({
            'sku': sku,
            'name': prod.name,
            'brand': prod.brand,
            'category': prod.category.slug,
            'source': card_info['source'],
            'is_placeholder': card_info['is_placeholder'],
            'is_real_photo': is_real_photo,
            'card_url': card_info['url'],
            'thumb_url': thumb_info['url'],
            'hero_url': hero_info['url'],
            'gallery_count': len(gal_urls),
        })

    if strict_completed and placeholder_skus:
        errors.append(
            f'--strict mode: {len(placeholder_skus)}/{len(db_products)} active SKUs still rely on SVG placeholders '
            f'({", ".join(placeholder_skus[:8])}{"..." if len(placeholder_skus) > 8 else ""}).'
        )

    total_db = len(db_products)
    photo_count = len(photographed_skus)
    photographed_pct = round((photo_count / total_db) * 100.0, 1) if total_db > 0 else 0.0

    return {
        'structural_ok': len(errors) == 0,
        'strict_ok': len(errors) == 0 and len(placeholder_skus) == 0,
        'db_product_count': total_db,
        'expanded_csv_sku_count': len(known_csv_skus),
        'manifest_sku_count': len(manifest_skus),
        'catalog_sku_dir_count': len(catalog_sku_dirs),
        'gallery_files_count': gallery_files_count,
        'photographed_count': photo_count,
        'placeholder_count': len(placeholder_skus),
        'photographed_pct': photographed_pct,
        'photographed_skus': photographed_skus,
        'placeholder_skus': placeholder_skus,
        'duplicate_hashes': duplicate_hashes,
        'missing_references': missing_refs,
        'errors': errors,
        'warnings': warnings,
        'per_sku': per_sku,
    }


def format_validation_summary(report: Dict[str, Any]) -> str:
    """Format human-readable audit summary distinguishing real photos vs SVG placeholders."""
    lines = [
        'CartIQ Asset Production Validation Report',
        '=' * 44,
        f"Structural Status     : {'PASS' if report['structural_ok'] else 'FAIL'}",
        f"Full Photo Coverage   : {report['photographed_count']} / {report['db_product_count']} SKUs ({report['photographed_pct']}%)",
        f"SVG Placeholder Only  : {report['placeholder_count']} / {report['db_product_count']} SKUs (NOT counted as completed photography)",
        f"Catalog SKU Folders   : {report['catalog_sku_dir_count']} ({report['gallery_files_count']} gallery assets)",
        f"Manifest Entries      : {report['manifest_sku_count']} SKUs",
        f"Duplicate Hashes      : {len(report['duplicate_hashes'])}",
        f"Broken References     : {len(report['missing_references'])}",
        f"Warnings              : {len(report['warnings'])}",
        f"Errors                : {len(report['errors'])}",
    ]
    if report['errors']:
        lines.append('\nErrors:')
        lines.extend([f'  - {err}' for err in report['errors']])
    if report['warnings']:
        lines.append('\nWarnings:')
        lines.extend([f'  - {warn}' for warn in report['warnings']])
    return '\n'.join(lines)
