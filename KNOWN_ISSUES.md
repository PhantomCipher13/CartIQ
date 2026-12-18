# CartIQ — Known Issues, Risk Matrix & Audit Findings

**Updated Date**: 2026-12-18 (Stage D)  
**Branch**: `frontend-redesign`  
**Audit Conducted By**: Stage D Interactive CartIQ Canvas V1 Sprint

---

## 1. Summary Status

- All **Critical**, **High**, Stage C **Performance / Exhibition / Offline Asset**, and Stage D **CartIQ Canvas V1** findings have been **RESOLVED** and covered by automated tests (`154 / 154`: adds `test_stage_d_canvas.py` spanning academic and 80-SKU exhibition tests) and verified in offline headless Chrome across desktop (`1440px`), tablet (`768px`), and mobile (`390px`).

---

## 2. Issues Resolved in Recovery, Stage A/B & Stage C

*(Includes earlier Audit / Phase 06–07 / Stage A & B items plus Stage C engineering improvements:)*

1. **[PERF-01] N+1 Compatibility ORM Queries & Unpruned Objective Search (`Stage C`)** (`compatibility.py`, `advanced_optimization.py`, `benchmarks.py`): Added request-scoped bulk loader `load_compatibility_map` + ephemeral `RequestCompatibilityChecker` (never global), lazy per-primary slice caching, strategy-aware ordering, and exact sound Branch-and-Bound upper-bound pruning. Reduced 80-SKU Backtracking SQL queries from **`17,227 -> 16`** (`<= 2` queries per optimization call), runtime from **`6,020.69 ms -> 49.29 ms`**, and truncated 80-SKU benchmark runs from **`3 / 8 -> 0 / 8`** without relaxing constraints or the 2.0s limit. Live DB `check_compatibility()` validation in `accept_optimization_proposal` remains uncached.
2. **[ENV-02] External CDN Offline Exhibition Dependency (`Stage C`)** (`base.html`, `cartiq.css`, `shop/static/shop/vendor/`): Replaced external `cdn.jsdelivr.net` Bootstrap/Icons links and external Google Fonts `@import` with locally hosted vendored Bootstrap 5.3.3, Bootstrap Icons 1.11.3, Inter/Plus Jakarta Sans/JetBrains Mono WOFF2 fonts (with OFL/MIT licenses), alongside vendored Plotly.js `2.35.2`. Verified with Chrome `--host-resolver-rules="MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"`.
3. **[EXHIB-01] Isolated Exhibition Environment & Homepage Fallback (`Stage C`)** (`settings.py`, `prepare_exhibition_db.py`, `seed_demo.py`, `import_catalogue.py`, `views.py`, `home.html`): Added `CARTIQ_ENV=academic|exhibition` (`db.sqlite3` vs `db_exhibition.sqlite3`), `prepare_exhibition_db`, anti-95-SKU mixed catalogue CLI guards, synthetic demo showcase users/carts, and `home()` fallback showcase so `/` displays curated products cleanly on both datasets.

---

## 3. Open Limitations, Environment Notes & Deferred Items

1. **[MED-03] SQLite Single-Writer Concurrency Limitation** (`db.sqlite3` / `db_exhibition.sqlite3`):
   SQLite locks the whole database file during concurrent write transactions and `select_for_update()` is a no-op on SQLite. Acceptable for single-machine academic evaluation and booth demo; switch `DATABASES` to PostgreSQL before multi-user production load.
2. **[LOW-03] Bounded Combinatorial Search Safety Limits** (`shop/services/advanced_optimization.py`):
   Bounded backtracking caps traversal at `node_limit=10,000` nodes / `timeout_seconds=2.0`. While all `8 / 8` 80-SKU benchmark scenarios now complete to exact optimality (`0` truncations), significantly larger future catalogues (`100s–1000s` SKUs) or explicit low `node_limit` values still safely trigger `truncated_feasible` or `truncated_infeasible` without falsely claiming optimality.
3. **[ENV-01] Secondary System Python Blocked by Windows Application Control**:
   Always run commands using `.venv\Scripts\python.exe` (`Python 3.11.9`, `Django 5.2.19`, `Pandas 3.1.1`, `NumPy 2.4.6`, `Pillow 13.0.0`). Host Python binaries outside `.venv` may remain blocked by OS policy.
4. **[UI-PENDING] Passes 03–08 Storefront Alignment & Product Asset Generation**:
   - CartIQ Canvas V1 (`/canvas/`) is now complete; remaining storefront passes (Catalogue, Product Detail, Cart, Decision Studio, Checkout/Orders/Analytics/Auth visual alignment, studio product photography generation for all 80 SKUs in `ASSET_MANIFEST.md`, `/favicon.ico`, and optional post-V1 ML) remain intentionally deferred to their upcoming dedicated sprints.
   - Canvas draft remains client-side per-user (`localStorage`) in V1 until explicit **Apply Setup to Cart** (no separate multi-slot named setup database model yet).
   - Fixed pre-existing Bootstrap `.g-5` + non-wrapping `.badge.font-monospace` mobile `390px` horizontal bleed (`overflow-x: clip` + badge wrap) discovered during Stage D Chromium testing.
   - `DJANGO_SECURE_HSTS_PRELOAD` defaults to `False` (`security.W021` under `check --deploy`) unless enabled via environment variable so local domains are not preloaded unintentionally.
