"""
Pandas CSV Catalogue Validation & Transactional Ingestion Service (FR-19).

Reads structured CSV files (categories, brands, products, compatibility,
recommendation_rules), performs strict schema, domain, referential-integrity,
and duplicate validation using Pandas DataFrames, and performs atomic
idempotent database upserts via Django ORM.

Safety Guarantees:
- Never coerces prices through floating-point types (parses CSV strings -> Decimal).
- Never deletes existing products, user accounts, carts, or historical Order snapshots.
- Supports dry_run=True without mutating a single DB row.
- Any validation error aborts before mutation (or rolls back transactionally).
"""

import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Set

import pandas as pd
from django.db import transaction
from django.utils.text import slugify

from shop.models import Category, Compatibility, Product, RecommendationRule

REQUIRED_SCHEMAS = {
    'categories.csv': ['slug', 'name', 'description'],
    'brands.csv': ['brand_code', 'name', 'positioning', 'design_language', 'material_palette'],
    'products.csv': [
        'sku', 'name', 'brand', 'category_slug', 'price', 'stock',
        'rating', 'role', 'description', 'attributes_json', 'active',
    ],
    'compatibility.csv': ['primary_sku', 'accessory_sku', 'allowed', 'reason'],
    'recommendation_rules.csv': ['source_sku', 'target_sku', 'priority', 'reason'],
}

NUMERIC_ATTR_KEYS = {
    'display_inch', 'fits_inch', 'power_w', 'min_charge_w',
    'pd_input_w', 'pd_passthrough_w', 'capacity_gb', 'dpi', 'weight_kg',
}


def _parse_bool(raw: str) -> bool:
    val = str(raw).strip().lower()
    if val in ('true', '1', 'yes'):
        return True
    if val in ('false', '0', 'no'):
        return False
    raise ValueError(f"Expected boolean string ('true'/'false'), got {raw!r}.")


def _parse_decimal(raw: str, *, min_val: Decimal = None, max_val: Decimal = None, max_dp: int = 2) -> Decimal:
    cleaned = str(raw).strip()
    if not cleaned:
        raise ValueError("Empty numeric value.")
    try:
        dec = Decimal(cleaned)
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"Invalid decimal {raw!r}.") from exc
    if not dec.is_finite():
        raise ValueError(f"Non-finite decimal {raw!r}.")
    if min_val is not None and dec < min_val:
        raise ValueError(f"Value {dec} is below minimum {min_val}.")
    if max_val is not None and dec > max_val:
        raise ValueError(f"Value {dec} exceeds maximum {max_val}.")
    scale = Decimal(10) ** (-max_dp)
    if dec.quantize(scale) != dec and (dec * (10 ** max_dp)) != int(dec * (10 ** max_dp)):
        raise ValueError(f"Value {dec} has more than {max_dp} decimal places.")
    return dec


def _load_and_validate_csvs(csv_dir: Path) -> Dict[str, Any]:
    """Read CSVs via Pandas and return validated cleaned records or structured errors."""
    errors: List[str] = []
    dfs: Dict[str, pd.DataFrame] = {}

    if not csv_dir.is_dir():
        return {'valid': False, 'errors': [f"CSV directory not found: {csv_dir}"], 'data': None}

    # 1. File existence & exact column schemas
    for fname, req_cols in REQUIRED_SCHEMAS.items():
        fpath = csv_dir / fname
        if not fpath.is_file():
            errors.append(f"Missing required CSV file: {fname}")
            continue
        try:
            df = pd.read_csv(fpath, dtype=str, keep_default_na=False)
        except Exception as exc:
            errors.append(f"Failed parsing {fname} via Pandas: {exc}")
            continue
        missing_cols = [c for c in req_cols if c not in df.columns]
        if missing_cols:
            errors.append(f"{fname} missing required columns: {', '.join(missing_cols)}")
            continue
        # Normalize leading/trailing whitespace across string columns
        for col in req_cols:
            df[col] = df[col].astype(str).str.strip()
        dfs[fname] = df

    if errors:
        return {'valid': False, 'errors': errors, 'data': None}

    # 2. Validate categories.csv
    cat_df = dfs['categories.csv']
    if cat_df.empty:
        errors.append("categories.csv cannot be empty.")
    dup_cats = cat_df[cat_df['slug'].duplicated()]['slug'].tolist()
    if dup_cats:
        errors.append(f"categories.csv contains duplicate slugs: {', '.join(dup_cats)}")

    categories_clean: List[Dict[str, str]] = []
    cat_slugs: Set[str] = set()
    for idx, row in cat_df.iterrows():
        slug = row['slug']
        name = row['name']
        if not slug or not name:
            errors.append(f"categories.csv row {idx + 2}: slug and name are required.")
            continue
        cat_slugs.add(slug)
        categories_clean.append({'slug': slug, 'name': name, 'description': row['description']})

    # 3. Validate brands.csv
    brand_df = dfs['brands.csv']
    if brand_df.empty:
        errors.append("brands.csv cannot be empty.")
    dup_brands = brand_df[brand_df['brand_code'].duplicated()]['brand_code'].tolist()
    if dup_brands:
        errors.append(f"brands.csv contains duplicate brand_codes: {', '.join(dup_brands)}")
    brand_codes = {b for b in brand_df['brand_code'].tolist() if b}

    # 4. Validate products.csv
    prod_df = dfs['products.csv']
    if prod_df.empty:
        errors.append("products.csv cannot be empty.")
    dup_skus = prod_df[prod_df['sku'].duplicated()]['sku'].tolist()
    if dup_skus:
        errors.append(f"products.csv contains duplicate SKUs: {', '.join(dup_skus)}")

    products_clean: List[Dict[str, Any]] = []
    sku_role_map: Dict[str, str] = {}
    seen_prod_slugs: Set[str] = set()
    for idx, row in prod_df.iterrows():
        rownum = idx + 2
        sku = row['sku']
        name = row['name']
        brand = row['brand']
        cat_slug = row['category_slug']
        role = row['role']
        if not sku or not name:
            errors.append(f"products.csv row {rownum}: sku and name are required.")
            continue
        if brand not in brand_codes:
            errors.append(f"products.csv row {rownum} ({sku}): unknown brand '{brand}' not in brands.csv.")
        if cat_slug not in cat_slugs:
            errors.append(f"products.csv row {rownum} ({sku}): unknown category_slug '{cat_slug}'.")
        if role not in (Product.ROLE_PRIMARY, Product.ROLE_ACCESSORY):
            errors.append(f"products.csv row {rownum} ({sku}): invalid role '{role}'.")
        try:
            price = _parse_decimal(row['price'], min_val=Decimal('0.01'), max_val=Decimal('10000000.00'), max_dp=2)
        except ValueError as exc:
            errors.append(f"products.csv row {rownum} ({sku}) price error: {exc}")
            continue
        try:
            stock_int = int(row['stock'])
            if stock_int < 0:
                raise ValueError("Stock must be non-negative.")
        except ValueError as exc:
            errors.append(f"products.csv row {rownum} ({sku}) stock error: {exc}")
            continue
        try:
            rating = _parse_decimal(row['rating'], min_val=Decimal('0.0'), max_val=Decimal('5.0'), max_dp=1)
        except ValueError as exc:
            errors.append(f"products.csv row {rownum} ({sku}) rating error: {exc}")
            continue
        try:
            active_flag = _parse_bool(row['active'])
        except ValueError as exc:
            errors.append(f"products.csv row {rownum} ({sku}) active error: {exc}")
            continue

        raw_attrs = row['attributes_json'] or '{}'
        try:
            attrs = json.loads(raw_attrs)
            if not isinstance(attrs, dict):
                raise ValueError("attributes_json must decode to a JSON object.")
            for nk in NUMERIC_ATTR_KEYS & set(attrs.keys()):
                float(attrs[nk])  # validate parseability of numeric specs
        except (ValueError, TypeError) as exc:
            errors.append(f"products.csv row {rownum} ({sku}) attributes_json error: {exc}")
            continue

        gen_slug = f"{slugify(name)}-{slugify(sku)}"[:240]
        if gen_slug in seen_prod_slugs:
            errors.append(f"products.csv row {rownum} ({sku}): generated slug collision '{gen_slug}'.")
        seen_prod_slugs.add(gen_slug)
        sku_role_map[sku] = role

        products_clean.append({
            'sku': sku,
            'name': name,
            'brand': brand,
            'slug': gen_slug,
            'category_slug': cat_slug,
            'price': price,
            'stock': stock_int,
            'rating': rating,
            'role': role,
            'description': row['description'],
            'attributes': attrs,
            'active': active_flag,
        })

    # 5. Validate compatibility.csv
    compat_df = dfs['compatibility.csv']
    dup_compat = compat_df[compat_df.duplicated(subset=['primary_sku', 'accessory_sku'])]
    if not dup_compat.empty:
        pairs = [f"{r['primary_sku']}->{r['accessory_sku']}" for _, r in dup_compat.iterrows()]
        errors.append(f"compatibility.csv contains duplicate pairs: {', '.join(pairs[:5])}")

    compat_clean: List[Dict[str, Any]] = []
    for idx, row in compat_df.iterrows():
        rownum = idx + 2
        p_sku, a_sku = row['primary_sku'], row['accessory_sku']
        if p_sku == a_sku:
            errors.append(f"compatibility.csv row {rownum}: self-referencing SKU '{p_sku}'.")
            continue
        if p_sku not in sku_role_map:
            errors.append(f"compatibility.csv row {rownum}: unknown primary_sku '{p_sku}'.")
            continue
        if a_sku not in sku_role_map:
            errors.append(f"compatibility.csv row {rownum}: unknown accessory_sku '{a_sku}'.")
            continue
        if sku_role_map[p_sku] != Product.ROLE_PRIMARY:
            errors.append(f"compatibility.csv row {rownum}: '{p_sku}' has role '{sku_role_map[p_sku]}', expected 'primary'.")
            continue
        if sku_role_map[a_sku] != Product.ROLE_ACCESSORY:
            errors.append(f"compatibility.csv row {rownum}: '{a_sku}' has role '{sku_role_map[a_sku]}', expected 'accessory'.")
            continue
        try:
            allowed_flag = _parse_bool(row['allowed'])
        except ValueError as exc:
            errors.append(f"compatibility.csv row {rownum}: {exc}")
            continue
        if not row['reason']:
            errors.append(f"compatibility.csv row {rownum} ({p_sku}->{a_sku}): reason cannot be empty.")
            continue
        compat_clean.append({
            'primary_sku': p_sku,
            'accessory_sku': a_sku,
            'allowed': allowed_flag,
            'reason': row['reason'],
        })

    # 6. Validate recommendation_rules.csv
    rules_df = dfs['recommendation_rules.csv']
    dup_rules = rules_df[rules_df.duplicated(subset=['source_sku', 'target_sku'])]
    if not dup_rules.empty:
        pairs = [f"{r['source_sku']}->{r['target_sku']}" for _, r in dup_rules.iterrows()]
        errors.append(f"recommendation_rules.csv contains duplicate pairs: {', '.join(pairs[:5])}")

    rules_clean: List[Dict[str, Any]] = []
    for idx, row in rules_df.iterrows():
        rownum = idx + 2
        s_sku, t_sku = row['source_sku'], row['target_sku']
        if s_sku == t_sku:
            errors.append(f"recommendation_rules.csv row {rownum}: self-referencing SKU '{s_sku}'.")
            continue
        if s_sku not in sku_role_map:
            errors.append(f"recommendation_rules.csv row {rownum}: unknown source_sku '{s_sku}'.")
            continue
        if t_sku not in sku_role_map:
            errors.append(f"recommendation_rules.csv row {rownum}: unknown target_sku '{t_sku}'.")
            continue
        if sku_role_map[s_sku] != Product.ROLE_PRIMARY:
            errors.append(f"recommendation_rules.csv row {rownum}: source '{s_sku}' must be 'primary'.")
            continue
        if sku_role_map[t_sku] != Product.ROLE_ACCESSORY:
            errors.append(f"recommendation_rules.csv row {rownum}: target '{t_sku}' must be 'accessory'.")
            continue
        try:
            priority_int = int(row['priority'])
            if priority_int < 0 or priority_int > 100:
                raise ValueError("Priority must be between 0 and 100.")
        except ValueError as exc:
            errors.append(f"recommendation_rules.csv row {rownum} ({s_sku}->{t_sku}): {exc}")
            continue
        if not row['reason']:
            errors.append(f"recommendation_rules.csv row {rownum} ({s_sku}->{t_sku}): reason cannot be empty.")
            continue
        rules_clean.append({
            'source_sku': s_sku,
            'target_sku': t_sku,
            'priority': priority_int,
            'reason': row['reason'],
        })

    if errors:
        return {'valid': False, 'errors': errors, 'data': None}

    return {
        'valid': True,
        'errors': [],
        'data': {
            'categories': categories_clean,
            'brands': sorted(brand_codes),
            'products': products_clean,
            'compatibility': compat_clean,
            'rules': rules_clean,
        },
    }


def import_csv_catalogue(csv_dir: Path, dry_run: bool = False) -> Dict[str, Any]:
    """
    Validate CSV directory with Pandas and optionally commit idempotently via transaction.atomic().
    """
    validation = _load_and_validate_csvs(Path(csv_dir))
    if not validation['valid']:
        return {
            'success': False,
            'dry_run': dry_run,
            'errors': validation['errors'],
            'counts': {},
        }

    data = validation['data']
    summary = {
        'categories': len(data['categories']),
        'brands': len(data['brands']),
        'products': len(data['products']),
        'compatibility': len(data['compatibility']),
        'rules': len(data['rules']),
        'created': {'categories': 0, 'products': 0, 'compatibility': 0, 'rules': 0},
        'updated': {'categories': 0, 'products': 0, 'compatibility': 0, 'rules': 0},
    }

    if dry_run:
        return {
            'success': True,
            'dry_run': True,
            'errors': [],
            'counts': summary,
        }

    with transaction.atomic():
        cat_map: Dict[str, Category] = {}
        for c in data['categories']:
            cat_obj, created = Category.objects.update_or_create(
                slug=c['slug'],
                defaults={'name': c['name'], 'description': c['description']},
            )
            cat_map[c['slug']] = cat_obj
            summary['created' if created else 'updated']['categories'] += 1

        prod_map: Dict[str, Product] = {}
        for p in data['products']:
            prod_obj, created = Product.objects.update_or_create(
                sku=p['sku'],
                defaults={
                    'name': p['name'],
                    'brand': p['brand'],
                    'slug': p['slug'],
                    'category': cat_map[p['category_slug']],
                    'price': p['price'],
                    'stock': p['stock'],
                    'rating': p['rating'],
                    'role': p['role'],
                    'description': p['description'],
                    'attributes': p['attributes'],
                    'active': p['active'],
                },
            )
            prod_map[p['sku']] = prod_obj
            summary['created' if created else 'updated']['products'] += 1

        for cm in data['compatibility']:
            _, created = Compatibility.objects.update_or_create(
                primary=prod_map[cm['primary_sku']],
                accessory=prod_map[cm['accessory_sku']],
                defaults={'allowed': cm['allowed'], 'reason': cm['reason']},
            )
            summary['created' if created else 'updated']['compatibility'] += 1

        for rl in data['rules']:
            _, created = RecommendationRule.objects.update_or_create(
                source=prod_map[rl['source_sku']],
                target=prod_map[rl['target_sku']],
                defaults={'priority': rl['priority'], 'reason': rl['reason']},
            )
            summary['created' if created else 'updated']['rules'] += 1

    return {
        'success': True,
        'dry_run': False,
        'errors': [],
        'counts': summary,
    }
