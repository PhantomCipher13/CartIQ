# CartIQ Expanded Demonstration Dataset (`datasets/expanded/`)

> **Data Provenance & Ethics Notice**: All products, brands (`NOVA`, `GLYPH`, `FORGE`, `TERRA`, `PULSE`, `ATELIER`, `VOLT`, `ECHO`), SKUs, specifications, prices (approximate 2026 illustrative INR), stock counts, and synthetic ratings (`0.0–5.0`) in this directory are **fictional demonstration fixtures**. No scraped marketplace data, real user reviews, or external commercial endorsements exist here.  
> **Academic Preservation**: The original 15-product baseline in [`seed_demo.py`](../../shop/management/commands/seed_demo.py) remains separate and unchanged for core regression tests and baseline benchmarks.

---

## 1. File Schemas & Import Sequence

The Pandas importer ([`shop/services/catalog_importer.py`](../../shop/services/catalog_importer.py)) validates and ingests these 5 CSVs in strict foreign-key dependency order:

1. **`categories.csv`**: `slug` (PK, URL-safe), `name`, `description`
2. **`brands.csv`**: `brand_code` (matching `Product.brand`), `name`, `positioning`, `design_language`, `material_palette`
3. **`products.csv`**: `sku` (idempotent key), `name`, `brand` (must exist in `brands.csv`), `category_slug` (must exist in `categories.csv`), `price` (`Decimal > 0`, max 2 decimals), `stock` (`int >= 0`), `rating` (`Decimal 0.0–5.0`), `role` (`primary` | `accessory`), `description`, `attributes_json` (valid JSON object), `active` (`true` | `false`)
4. **`compatibility.csv`**: `primary_sku` (`role=primary`), `accessory_sku` (`role=accessory`), `allowed` (`true` | `false`), `reason` (non-empty engineering explanation; non-self-referencing; unique pair)
5. **`recommendation_rules.csv`**: `source_sku` (`role=primary`), `target_sku` (`role=accessory`), `priority` (`0–100`), `reason` (non-empty justification; non-self-referencing; unique pair)

*Default-Deny Verification*: Active accessories **`GL-AC02`** and **`EC-AU08`** are intentionally omitted from `compatibility.csv` and have insufficient protocol matches in specification checks, proving the engine strictly rejects unknown relationships.

---

## 2. Usage Commands

```powershell
# 1. Validate schemas, JSON specs, numeric ranges, duplicates, and foreign keys without DB writes
.venv\Scripts\python.exe manage.py import_catalogue --csv-dir datasets/expanded --dry-run

# 2. Import transactionally (idempotent update_or_create by SKU/slug; preserves users & Order history)
.venv\Scripts\python.exe manage.py import_catalogue --csv-dir datasets/expanded
```
