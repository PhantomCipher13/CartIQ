# CartIQ — Known Issues, Risk Matrix & Audit Findings

**Updated Date**: 2026-12-30 (Cloudflare Deployment Preparation — Phase 1 Preview & Phase 2 Containers Readiness)  
**Branch**: `frontend-redesign`  
**Audit Conducted By**: Phase 1 Waitress Preview + Phase 2 Cloudflare Containers Scaffolding & Security Tests

---

## 1. Summary Status

- All **Critical**, **High**, Stage C, Stage D, Stage E, Stage E0, Stage F1, Stage F2 pilot, Stage F3-B01, Stage F3-B02, and **Cloudflare Deployment Preparation (Phase 1 Safe Preview + Phase 2 Containers/Postgres Scaffolding)** items are complete and verified by **`185 / 185` passing automated tests** (`163` Django + `22` Phase 00), Waitress loopback preview verification, and offline Chromium E2E across both datasets, with **`0` structural asset errors** (`manage.py validate_assets`: `25/80` exhibition photos at native `1152x864`, `55/80` remaining across `6` queued batches `F3-B03..F3-B08` in [`docs/STAGE_F3_BATCH_PLAN.md`](docs/STAGE_F3_BATCH_PLAN.md); `5/15` academic curated photos). See [`docs/DEPLOYMENT_RUNBOOK.md`](docs/DEPLOYMENT_RUNBOOK.md) for deployment architecture and launch steps.
- Note for upcoming full storefront visual pass: `.product-card-img-wrap` in Catalogue/Product Detail (`#F1F5F9` padding box) subtly frames the `#F2F3F5` studio cyclorama; widening the image box to bleed seamlessly with `#F2F3F5` will polish cards further during the storefront redesign sprint.
- See [`docs/VISUAL_REDESIGN_BACKLOG.md`](docs/VISUAL_REDESIGN_BACKLOG.md) for the prioritized Canvas (`CVS-01..CVS-09`), Smart Bag (`SB-01..SB-05`), Decision Studio (`STD-01`), and Dec 3 PDF storefront redesign requirements (`Stage G1–G4`), strictly gated behind Stage F3 `72`-SKU photography completion.
- See [`docs/STAGE_F1_ASSET_PIPELINE.md`](docs/STAGE_F1_ASSET_PIPELINE.md) for the **390px Mobile UX Audit** items scheduled for the dedicated visual redesign sprint.
- See [`docs/ASSET_COVERAGE_REPORT.md`](docs/ASSET_COVERAGE_REPORT.md), [`docs/stage_f2_pilot_contact_sheet.png`](docs/stage_f2_pilot_contact_sheet.png), [`docs/stage_f3_b01_contact_sheet.png`](docs/stage_f3_b01_contact_sheet.png), and [`docs/stage_f3_b02_contact_sheet.png`](docs/stage_f3_b02_contact_sheet.png) for exact per-SKU asset status.

---

## 2. Issues Resolved in Recovery, Stage A/B, Stage C & Stage E/E0

*(Includes earlier Audit / Phase 06–07 / Stage A–D items plus Stage E & Stage E0 stabilization fixes:)*

1. **[AUTH-E0] Stale Login Demo Credentials & Non-Debug Safety (`Stage E0`)** (`shop/views.py`, `cartiq/urls.py`, `shop/templates/shop/login.html`, `recover_demo_accounts.py`): Replaced hardcoded `alice`/`bob`/`password123` hints with environment-aware `ShopLoginView` context strictly gated behind `DEBUG=True` (showing `exhibition_*` booth accounts only in exhibition mode, never exposing fixed demo passphrases when `DEBUG=False`) plus explicit opt-in `recover_demo_accounts --confirm` CLI recovery preserving existing customer orders and carts.
2. **[IMG-E0] Inconsistent Template Photo Overrides & Audio Placeholder (`Stage E0`)** (`shop/services/imagery.py`, `shop/models.py`, `home.html`, `product_detail.html`, `goal_builder.html`, `audio.svg`, `docs/ASSET_COVERAGE_REPORT.md`): Removed ad-hoc SKU/category image overrides that reused `M2`/`H1`/`S1` photos for unrelated products on `/` and ignored SKU photos on related detail cards; centralized resolution in `shop/services/imagery.py` so every page renders identical imagery per SKU and `80/80` exhibition SKUs use verified typed SVG placeholders until dedicated photography generation.
3. **[CANVAS-E0] Undo/Redo History Button Sync & E0 Acceptance Guards (`Stage E` / `Stage E0`)** (`canvas.js`, `shop/views.py`): Synchronized `undoBtn`/`redoBtn` enabled state immediately inside Undo/Redo handlers alongside draft-sync keys (`isEvalSynchronized`), `AbortController` pending optimization cancellation (`optAbortController`), explicit null budget confirmation (`confirm_clear_budget`), and locked item `409` override confirmation on replace/merge.
4. **[PERF-01] N+1 Compatibility ORM Queries & Unpruned Objective Search (`Stage C`)** (`compatibility.py`, `advanced_optimization.py`, `benchmarks.py`): Added request-scoped bulk loader `load_compatibility_map` + ephemeral `RequestCompatibilityChecker` (never global), lazy per-primary slice caching, strategy-aware ordering, and exact sound Branch-and-Bound upper-bound pruning. Reduced 80-SKU Backtracking SQL queries from **`17,227 -> 16`** (`<= 2` queries per optimization call), runtime from **`6,020.69 ms -> 49.29 ms`**, and truncated 80-SKU benchmark runs from **`3 / 8 -> 0 / 8`** without relaxing constraints or the 2.0s limit. Live DB `check_compatibility()` validation in `accept_optimization_proposal` remains uncached.
5. **[ENV-02] External CDN Offline Exhibition Dependency (`Stage C`)** (`base.html`, `cartiq.css`, `shop/static/shop/vendor/`): Replaced external `cdn.jsdelivr.net` Bootstrap/Icons links and external Google Fonts `@import` with locally hosted vendored Bootstrap 5.3.3, Bootstrap Icons 1.11.3, Inter/Plus Jakarta Sans/JetBrains Mono WOFF2 fonts (with OFL/MIT licenses), alongside vendored Plotly.js `2.35.2`. Verified with Chrome `--host-resolver-rules="MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"`.
6. **[EXHIB-01] Isolated Exhibition Environment & Homepage Fallback (`Stage C`)** (`settings.py`, `prepare_exhibition_db.py`, `seed_demo.py`, `import_catalogue.py`, `views.py`, `home.html`): Added `CARTIQ_ENV=academic|exhibition` (`db.sqlite3` vs `db_exhibition.sqlite3`), `prepare_exhibition_db`, anti-95-SKU mixed catalogue CLI guards, synthetic demo showcase users/carts, and `home()` fallback showcase so `/` displays curated products cleanly on both datasets.

---

## 3. Open Limitations, Environment Notes & Deferred Items

1. **[MED-03] SQLite Single-Writer Concurrency Limitation** (`db.sqlite3` / `db_exhibition.sqlite3`):
   SQLite locks the whole database file during concurrent write transactions and `select_for_update()` is a no-op on SQLite. Acceptable for single-machine academic evaluation and booth demo; switch `DATABASES` to PostgreSQL before multi-user production load.
2. **[LOW-03] Bounded Combinatorial Search Safety Limits** (`shop/services/advanced_optimization.py`):
   Bounded backtracking caps traversal at `node_limit=10,000` nodes / `timeout_seconds=2.0`. While all `8 / 8` 80-SKU benchmark scenarios now complete to exact optimality (`0` truncations), significantly larger future catalogues (`100s–1000s` SKUs) or explicit low `node_limit` values still safely trigger `truncated_feasible` or `truncated_infeasible` without falsely claiming optimality.
3. **[ENV-01] Secondary System Python Blocked by Windows Application Control**:
   Always run commands using `.venv\Scripts\python.exe` (`Python 3.11.9`, `Django 5.2.19`, `Pandas 3.1.1`, `NumPy 2.4.6`, `Pillow 13.0.0`). Host Python binaries outside `.venv` may remain blocked by OS policy.
4. **[UI-PENDING] Visual Redesign Backlog & Remaining Asset Production (`docs/VISUAL_REDESIGN_BACKLOG.md`)**:
   - **Execution Gate**: Complete Stage F3 `72`-SKU studio photography batches (`docs/STAGE_F3_BATCH_PLAN.md`) **before** starting the complete storefront redesign (`Stage G1–G4`).
   - **Visual Redesign Requirements**: Replace generic Bootstrap card framing, redundant pills/gradients, and repetitive dashboard containers with Dec 3 PDF industrial minimalism; overhaul Canvas spatial dominance (`CVS-01..CVS-09`, prominent product photos, zoom/fit-to-view, independent mobile UX) and polish Smart Bag styling & mobile usability (`SB-01..SB-05`, preserving all existing Smart Bag functionality); add `/favicon.ico`.
   - Canvas draft remains client-side per-user (`localStorage`) in V1 until explicit **Apply Setup to Cart** (no separate multi-slot named setup database model yet).
   - Fixed pre-existing Bootstrap `.g-5` + non-wrapping `.badge.font-monospace` mobile `390px` horizontal bleed (`overflow-x: clip` + badge wrap) discovered during Stage D Chromium testing.
5. **[ENV-02] Uninstalled External Deployment Tooling (`cloudflared`, `docker`, `wrangler`)**:
   On the current Windows workstation, `cloudflared`, `docker` (Docker Desktop), and `wrangler` are not installed on `PATH`, and paid Cloudflare / external PostgreSQL services are intentionally unprovisioned until explicit owner authorization (see [`docs/DEPLOYMENT_RUNBOOK.md`](docs/DEPLOYMENT_RUNBOOK.md)).
6. `DJANGO_SECURE_HSTS_PRELOAD` defaults to `False` (`security.W021` under `check --deploy`) unless enabled via environment variable so local/temporary preview domains (`*.trycloudflare.com`, `127.0.0.1`) are not unintentionally HSTS-preloaded.
