# CartIQ progress — update only with evidence

Start target: 26 Nov 2026. Approximate academic deadline: late Jan 2027; confirm actual date. Plus expiry assumed before 18 Dec. Antigravity access/quota is separate and not guaranteed by this plan.

| Phase | Target window | Status | Test evidence / commit | Student checkpoint |
|---|---|---|---|---|
| 00 Foundation | Nov 26–28 | **Complete** | 22/22 unittest pass · commit `31ce110` | Verified |
| 01 Setup and models | Nov 29–Dec 4 | **Complete** | Django 5.2 LTS, SQLite, 8 models migrated · 33/33 tests pass | Verified |
| 02 Catalogue and auth | Dec 5–9 | **Complete** | Search, filter, sorting, auth views · 33/33 tests pass | Verified |
| 03 Cart and budget | Dec 10–13 | **Complete** | Dynamic Fetch API, paise math, lock toggle · 33/33 tests pass | Verified |
| 04 Compatibility and ranking | Dec 14–17 | **Complete** | Spec & explicit rules, Pandas scoring S (40C+25P+20B+15R) · 33/33 tests pass | Verified |
| 05 Optimization and bundles | Dec 18–24 | **Complete** | Greedy dual-strategy (min_changes & max_savings), bundles, atomic acceptance · 33/33 tests pass | Verified |
| 06 Checkout and analytics | Dec 25–30 | **Complete** | Atomic CAS, Idempotency, Snapshots, Analytics · 9/9 tests pass (57/57 Django total) | Verified |
| 07 UI and accessibility | Dec 31–Jan 5 | **Complete** | Design System, Vector Schematics, WCAG AA, 82/82 tests pass | Verified |
| 08 Testing and academic release | Jan 6–12 | Not started | — | — |
| 09 Learning, demo and viva | Jan 13–20 | Not started | — | — |
| 10 Optional innovation extensions | after V1 gate; after submission if time tight | **Complete (Optimization Foundation)** | Benchmark framework, 44/44 Django tests pass · Tag `v1.0-academic` | Verified |

Jan 21–24 buffer (adjust to actual deadline). Approximately 2 hours/day, 6 days/week is suggested. Prioritize understanding; if a phase slips, reduce optional scope instead of skipping tests.

---

## Session handoff — Stage G0 Audit & Stage G1 Global Design System (`2026-12-30`)

Date: `2026-12-30` / Branch: `frontend-redesign` / Status: **Stage G1 Global Design System Complete & Pushed (`186 / 186` Tests + Offline E2E PASS — Awaiting Manual G1 Review Before G2–G4)**

1. **Deployment Baseline Checkpointed & Preview Isolated (`c85ad6d`)**: Committed/pushed Cloudflare Phase 1 & 2 changes on `frontend-redesign` (`master` & `v1.0-academic` preserved) and isolated the active Cloudflare Quick Tunnel preview daemon onto a detached read-only worktree at `%TEMP%\cartiq_preview_c85ad6d` (`%TEMP%\cartiq_preview_immutable.sqlite3`).
2. **Stage G0 Live Preview Audit**: Audited `14` captures (`1440px`/`390px`) and DOM metrics (`320–1440px`) against the Dec 3 blueprints (`Screenshot 2026-12-03 203710.pdf` & `204752.pdf`), documenting mobile clipping, Canvas node thumbnails, raw spec repr, and cobalt SaaS theme divergence for G1–G4.
3. **Stage G1 Architectural Identity (`cartiq.css`, `base.html`, `favicon.svg/.ico`, `cartiq/urls.py`, `shop/middleware.py`)**: Replaced cobalt `#2563EB` pill styling with Porcelain `#F2F3F5` (`48px` sparse single-pixel dot grid), Carbon obsidian `#0D0E11`, restrained Signal Red `#D71920`, `2px–4px` sharp rectangular geometry, Dec 3 floating rectangular navbar (`>= 44px` hit targets) with original dot-matrix `CARTIQ` mark, and HTTP `200` `/favicon.ico`.
4. **Verification**: **`164 / 164` Django + `22 / 22` Phase 00 = `186 / 186` PASS**, `validate_assets` (`25/80` photos, `0` errors), Waitress preview (`0` 404/network errors), academic & exhibition offline Chrome E2E PASS; awaiting manual review before Stage G2–G4.

---

## Session handoff — Cloudflare Deployment Preparation: Phase 1 Safe Preview & Phase 2 Containers Readiness (`2026-12-30`)

Date: `2026-12-30` / Branch: `frontend-redesign` / Status: **Phase 1 & Phase 2 Readiness Complete & Locally Verified — `185 / 185` Tests + Waitress Loopback Preview + Offline E2E PASS (Zero Cloud Provisioning or Public Exposure Executed)**

1. **Approved Dependency Additions (`.venv` & `requirements.txt`)**: Pinned `whitenoise==6.12.0`, `waitress==3.0.2`, `gunicorn==27.0.1`, `dj-database-url==3.2.0`, `psycopg==3.3.11`, `psycopg-binary==3.3.11` while keeping `Django==5.2.19`, `pandas==3.1.1`, `numpy==2.4.6`, and `pillow==13.0.0` unchanged.
2. **Phase 1 — Safe Strict Read-Only Public Preview (`cartiq/settings_preview.py`, `shop/middleware.py`, `cartiq/preview_server.py`, `scripts/start_public_preview.ps1`, `prepare_preview_snapshot`)**:
   - Enforces `DEBUG=False`, strong env `DJANGO_SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `SECURE_PROXY_SSL_HEADER`, signed-cookie sessions, WhiteNoise staticfiles, and Waitress bound strictly to `127.0.0.1` (`trusted_proxy='127.0.0.1'`).
   - Isolates preview queries to `%TEMP%\cartiq_preview.sqlite3` (created from `db_exhibition.sqlite3` via `?mode=ro` with user/cart/order/session tables scrubbed and `PRAGMA query_only = ON` enforced on connection); refuses protected `db.sqlite3` and `db_exhibition.sqlite3` paths.
   - Explicit route allowlist permits `/`, `/products/`, `/products/<slug>/`, `/canvas/` (+ stateless evaluate/optimize), `/setup/builder/` (+ stateless optimize/compare), `/recommendations/`, `/cart/overlay/` preview, synthetic `/cart/` demo (`build_synthetic_preview_cart`), and minimal `/health/` (`{"status": "ok"}`); returns `404` for `/admin/` and `403` for auth, checkout, orders, analytics, and DB mutations.
3. **Phase 2 — Cloudflare Containers + External Managed PostgreSQL Scaffolding (`Dockerfile`, `.dockerignore`, `cloudflare/*`, `cartiq/settings.py`, `docs/DEPLOYMENT_RUNBOOK.md`)**:
   - Added `DATABASE_URL` support (`dj-database-url` + `psycopg`), `CARTIQ_REQUIRE_POSTGRES` guard, non-SQLite protection in `prepare_exhibition_db`, `python:3.11-slim` + Gunicorn + WhiteNoise `Dockerfile`, `@cloudflare/containers` Worker (`enableInternet = true`, `/health/` readiness probe, `wrangler secret put` secret injection), backup/restore workflow, and monthly cost estimates.
4. **Verification**: `163/163` Django + `22/22` Phase 00 = **`185/185` PASS**, `manage.py check`, `makemigrations --check`, `start_public_preview.ps1 -NoServer`, `validate_assets`, Waitress offline Chrome (`1440px` + `390px`), and academic + exhibition offline Chrome E2E all passed with `db.sqlite3` & `db_exhibition.sqlite3` verified byte-for-byte untouched.

---

## Session handoff — Stage F3-B02: Creator & Campus Laptops + TB4 Docks (`2026-12-29`)

Date: `2026-12-29` / Branch: `frontend-redesign` / Status: **Stage F3-B02 Completed — `25 / 80` (`31.2%`) Exhibition Photography Integrated, `175/175` Tests + Offline Chrome E2E PASS (Awaiting B02 Contact Sheet Review Before B03)**

1. **Gate Transition & Batch `F3-B02` Generation (`9` SKUs)**:
   - Recorded Stage F3-B01 visual approval (`9/10`) and generated/integrated all `9` authorized `F3-B02` masters natively at `1152x864`: `FG-LP05` (distinct utilitarian Legacy `15.6"` chassis), `AT-LP01`–`AT-LP04` (`ATELIER` brushed billet creator laptops with verified SD/TB4/jackless/Bluetooth-airgap port layouts), `PL-LP01`–`PL-LP02` (approachable everyday `PULSE` campus notebooks), and `AT-HB01` & `AT-HB03` (substantial CNC brushed billet TB4 workstation dock & dual DisplayPort bridge).
   - Left remaining batches `F3-B03`..`F3-B08` (`55` SKUs) strictly `queued_awaiting_batch_approval` in [`docs/STAGE_F3_BATCH_PLAN.md`](docs/STAGE_F3_BATCH_PLAN.md) and [`manifest.json`](shop/static/shop/img/catalog/manifest.json).
2. **Masters, WebP Derivatives, Manifest & Contact Sheet**:
   - Archived native `1152x864` PNG masters + `prompt_provenance.json` under `assets/masters/<SKU>/` and derived `card.webp` (`960x720`, `24.52–34.15 KB`), seamlessly padded `thumb.webp` (`480x480`, `9.3–12.02 KB`), and native `hero.webp` (`1152x864`, `32.72–43.93 KB`), updated [`docs/ASSET_COVERAGE_REPORT.md`](docs/ASSET_COVERAGE_REPORT.md), and produced [`docs/stage_f3_b02_contact_sheet.png`](docs/stage_f3_b02_contact_sheet.png).
3. **Verification**: `validate_assets` passes cleanly (`25 / 80` (`31.2%`) photographed, `55 / 80` SVG placeholders, `0` warnings/errors/duplicates); **153/153 Django + 22/22 Phase 00 = 175/175 tests**; offline Chrome E2E verifies `7f_stage_f3_b02_imagery_all_9_skus: PASS` (`1440px` + `390px`, zero console/network errors, `0px` horizontal overflow).

---

## Session handoff — Stage F3-B01: Core & Gaming Laptops I (`2026-12-28`)

Date: `2026-12-28` / Branch: `frontend-redesign` / Status: **Stage F3-B01 Completed — `16 / 80` (`20.0%`) Exhibition Photography Integrated, `175/175` Tests + Offline Chrome E2E PASS (Awaiting B01 Contact Sheet Review Before B02)**

1. **Gate Transition & Batch `F3-B01` Generation (`8` Laptop SKUs)**:
   - Recorded Stage F2 Pilot approval (`NV-LP02`..`EC-AU03`) and generated the `8` authorized `F3-B01` laptop masters at native `1152x864`: `NV-LP01`, `NV-LP03`, `NV-LP04`, `NV-LP05` (`NOVA`) and `FG-LP01`, `FG-LP02`, `FG-LP03`, `FG-LP04` (`FORGE`), matching exact CSV port/power/bezel specs (`180W`/`240W` DC barrel jacks vs USB-C PD, `NV-LP04` jackless TB4, `FG-LP04` no HDMI) with zero external logos.
   - Left remaining batches `F3-B02`..`F3-B08` (`64` SKUs) strictly `queued_awaiting_batch_approval` in [`docs/STAGE_F3_BATCH_PLAN.md`](docs/STAGE_F3_BATCH_PLAN.md) and [`manifest.json`](shop/static/shop/img/catalog/manifest.json).
2. **Masters, WebP Derivatives, Manifest & Contact Sheet**:
   - Archived native `1152x864` PNG masters + `prompt_provenance.json` under `assets/masters/<SKU>/` and derived `card.webp` (`960x720`, `25.09–47.95 KB`), seamlessly padded `thumb.webp` (`480x480`, `9.51–13.97 KB`), and native `hero.webp` (`1152x864`, `33.69–64.64 KB`), updated [`docs/ASSET_COVERAGE_REPORT.md`](docs/ASSET_COVERAGE_REPORT.md), and produced [`docs/stage_f3_b01_contact_sheet.png`](docs/stage_f3_b01_contact_sheet.png).
3. **Verification**: `validate_assets` passes cleanly (`16 / 80` (`20.0%`) photographed, `64 / 80` SVG placeholders, `0` warnings/errors/duplicates); **153/153 Django + 22/22 Phase 00 = 175/175 tests**; offline Chrome E2E verifies `7e_stage_f3_b01_imagery_all_8_skus: PASS` (`1440px` + `390px`, zero console/network errors, `0px` horizontal overflow).

---

## Session handoff — Manual Review & Visual Redesign Backlog (`2026-12-24`)

Date: `2026-12-24` / Branch: `frontend-redesign` / Status: **Backlog Recorded in `docs/VISUAL_REDESIGN_BACKLOG.md` — Strictly Gated Behind Stage F3 (`72`-SKU Photography)**

1. **Preserved Positive Baseline**: Confirmed manual user approval of the **Smart Bag** experience (`/cart/`, `/cart/swap/`, `/cart/overlay/`) — all functionality, compatibility warnings, Smart Swap, locks, 5-state budget controls, Before/After optimization previews, and bundles stay intact.
2. **Visual Redesign Backlog ([`docs/VISUAL_REDESIGN_BACKLOG.md`](docs/VISUAL_REDESIGN_BACKLOG.md))**:
   - De-Bootstrap complete theme toward Dec 3 PDFs (`Screenshot 2026-12-03 203710.pdf` & `Screenshot 2026-12-03 204752.pdf`): Nothing industrial minimalism + Apple hardware presentation (`floating navbar`, dot grids, seamless `#F2F3F5` media framing, zero card-in-card / pill / gradient clutter).
   - **Canvas Overhaul (`CVS-01..CVS-09`)**: Dominant primary anchor, prominent attached product photography, improved node layout & connector routing without overlaps, clear `compatible`/`incompatible`/`unknown` semantics, zoom/fit-to-view controls, telemetry isolated from default shopper UI, and independent mobile interaction.
   - **Smart Bag Polish (`SB-01..SB-05`) & Studio (`STD-01`)**: Visual hierarchy, typography, product media sizing, budget indicator polish, bottom mobile sticky bar + `390px` tab wrapping fix.
3. **Mandatory Execution Order**: Complete approved `72`-SKU photography (`F3-B01..B08` after contact sheet sign-off) **first**, then execute Visual Redesign (`Stage G1–G4`) without rewriting verified backend services.

---

## Session handoff — Stage F2: Pilot Product Photography (`2026-12-23`)

Date: `2026-12-23` / Branch: `frontend-redesign` / Status: **Stage F2 Verified — 8/8 Pilot Masters & Derivatives Integrated, 174/174 Tests + Offline Chromium E2E PASS (Awaiting Contact Sheet Review)**

1. **8-SKU Pilot Studio Generation (All 8 Brands & All 7 Categories)**:
   - Generated `8` original primary studio masters (`1152x864`) via Nano Banana (`NV-LP02`, `PL-MS02`, `FG-MS02`, `TR-BG04`, `GL-HB01`, `AT-ST02`, `VL-AC03`, `EC-AU03`) strictly respecting `#F2F3F5` cyclorama continuity and verified `datasets/expanded/products.csv` port/connector/material specs (`0` wasted retries, `72` remaining exhibition SKUs untouched pending approval).
2. **Archival & Web Derivatives, Contact Sheet & Batch Preparation**:
   - Saved lossless native `1152x864` `assets/masters/<SKU>/master.png` (honestly documenting `1152x864` native output vs original `1600x1200` target with zero artificial upscaling) + `prompt_provenance.json`, derived optimized `.webp` (`960x720` `card.webp` `21.7–44.0 KB`, `480x480` `thumb.webp` `4.4–14.5 KB`, `1152x864` `hero.webp` `42.5–92.2 KB`), updated `catalog/manifest.json` + [`docs/ASSET_COVERAGE_REPORT.md`](docs/ASSET_COVERAGE_REPORT.md), produced [`docs/stage_f2_pilot_contact_sheet.png`](docs/stage_f2_pilot_contact_sheet.png), and structured remaining `72` exhibition SKUs into `8` controlled batches (`8–10` items each) in [`docs/STAGE_F3_BATCH_PLAN.md`](docs/STAGE_F3_BATCH_PLAN.md).
3. **Verification**: `validate_assets` passes structurally (`8/80` photographed `10.0%`, `72/80` SVG, `0` warnings/errors/duplicates); **152/152 Django + 22/22 Phase 00 = 174/174 tests**; offline Chrome E2E verifies `card.webp`, `hero.webp`, and `thumb.webp` rendering across Catalogue, Product Detail, Canvas, and Smart Bag at `1440px` and `390px`.

---

## Session handoff — Stage F1: Product Art Direction & Asset Production Pipeline (`2026-12-23`)

Date: `2026-12-23` / Branch: `frontend-redesign` / Status: **Stage F1 Verified — 174/174 Automated Tests + Structural Validation PASS (Pilot Approval Gate Ready)**

1. **Scalable Drop-In Asset Pipeline (`imagery.py`, `models.py`, `catalog/manifest.json`)**:
   - Defined `assets/masters/<SKU>/master.png` + `prompt_provenance.json` and web-optimized `shop/static/shop/img/catalog/<SKU>/{card,thumb,hero}.webp` + `gallery/*.webp`, backed by canonical 95-SKU `manifest.json`.
   - Extended `shop/services/imagery.py` + `Product` (`display_image_url`, `thumb_image_url`, `hero_image_url`, `gallery_image_urls`) + `product_detail.html` interactive gallery strip so SKU assets activate across all views cleanly without template edits or DB resets.
2. **8-Brand Art Direction, 8 Pilot Prompts & Mobile Audit ([`docs/STAGE_F1_ASSET_PIPELINE.md`](docs/STAGE_F1_ASSET_PIPELINE.md))**:
   - Grounded visual systems for NOVA, GLYPH, FORGE, TERRA, PULSE, ATELIER, VOLT, and ECHO in actual `datasets/expanded/products.csv` specs and Dec 3 PDF blueprints.
   - Authored production prompts (`NV-LP02`, `PL-MS02`, `FG-MS02`, `TR-BG04`, `GL-HB01`, `AT-ST02`, `VL-AC03`, `EC-AU03` across all 8 brands & 7 categories) and audited real `390px` mobile captures (catching Decision Studio `Ta...` 4th tab clip, Smart Bag unit/subtotal price label duplication + sticky bar overlap, and Canvas 7-row mobile header + 80-item linear list).
3. **Reproducible Validator (`asset_validator.py`, `validate_assets`, `test_stage_f1_asset_pipeline.py`)**:
   - Confirmed `0` errors & `0` warnings structurally on both exhibition (`0/80` photographed, `80/80` SVG) and academic (`5/15` photographed, `10/15` SVG) DBs without miscounting SVGs as photography; **152/152 Django + 22/22 Phase 00 = 174/174 tests pass**.

---

## Session handoff — Stage E & Stage E0: Smart Bag, 3-Strategy Studio & Stabilization (`2026-12-23`)

Date: `2026-12-23` / Branch: `frontend-redesign` / Status: **Stage E + Stage E0 Verified — 170/170 Automated Tests + Offline Academic & Exhibition Chrome E2E Passed**

1. **Stage E Core Capabilities (`smart_bag.py`, `cart.html`, `goal_builder.html`, `base.html`, `cart.js`, `canvas.js`)**:
   - Upgraded Cart into Intelligent **Smart Bag** with inline Smart Swap (`/cart/swap/`), compatibility reasoning badges, goal essentials checklist, mobile sticky summary bar, and responsive navbar **Smart Bag Overlay** (`/cart/overlay/`).
   - Upgraded Setup Builder into the **Three-Strategy Decision Studio** (`/setup/builder/compare/`) comparing Essential (`max_savings`), Balanced (`balanced_value`), and Performance (`max_suitability`) with identical-configuration notices, lock preservation (`allow_locked_override`), and Canvas handoff.
   - Completed all **E0 Canvas Acceptance Fixes**: draft sync verification (`isEvalSynchronized`), `AbortController` pending preview invalidation (`optAbortController`), explicit `No Budget Cap` confirmation, locked cart item `409` protection, exact integer-paise inputs, and expandable technical solver telemetry.
2. **Stage E0 Stabilization & Catalogue Correction**:
   - **Priority 1 — Auth**: Replaced hardcoded `alice`/`bob`/`password123` login hints with `DEBUG`-gated environment-aware `ShopLoginView` + `login.html`, plus opt-in `recover_demo_accounts --confirm` CLI preserving carts/orders.
   - **Priority 2 — Canvas Correctness**: Fixed `updateHistoryButtons()` synchronization inside `canvas.js` Undo/Redo handlers and verified E0 invariants in tests + offline Chromium.
   - **Priority 3 — Catalogue & Startup**: Verified all `80` exhibition SKUs, `8` brands, and `7` categories across pagination, filters, search, details, homepage category bar, and Canvas; added non-destructive Windows `start_exhibition.ps1` / `.bat`.
   - **Priority 4 — Centralized SKU Imagery**: Added [`shop/services/imagery.py`](shop/services/imagery.py), bespoke `audio.svg`, unified `Product.display_image_url` usage across Homepage, Product Detail, Catalogue, Canvas, Smart Bag, and Decision Studio, removed unrelated photo reuse, and generated [`docs/ASSET_COVERAGE_REPORT.md`](docs/ASSET_COVERAGE_REPORT.md).
3. **Verification**: `148 / 148` Django tests + `22 / 22` Phase 00 tests (`170/170`), `start_exhibition.ps1 -NoServer`, and offline Chromium E2E across both Academic and Exhibition datasets (`0` console/network errors, `0px` horizontal overflow across `768/430/390/360/320px`).

---

## Session handoff — Stage D: Interactive CartIQ Canvas V1 (`2026-12-18`)

Date: `2026-12-18` / Branch: `frontend-redesign` / Status: **Stage D Verified — 154/154 Automated Tests + Offline Academic & Exhibition Chrome E2E Passed**

1. **Interactive Canvas Workspace & Stateless Services (`canvas.py`, `canvas.html`, `canvas.js`, `cartiq.css`)**:
   - Implemented dedicated `/canvas/`, `/canvas/evaluate/`, and `/canvas/optimize/` routes matching the dark dot-matrix CartIQ aesthetic across desktop (`1440px`), tablet (`768px`), and mobile (`390px`) with keyboard/ARIA navigation, Undo/Redo history, two-step Reset confirmation, and SVG compatibility edges (`compatible`, `incompatible`, `unknown` Default-Deny).
   - Shared `analytics.classify_budget_status` and `recommendation.score_eligible_recommendations` (Pandas Formula `S`) cleanly without duplicating ranking/compatibility/optimization business logic; added `RequestCompatibilityChecker` bulk evaluation inside `4` SQL queries per draft eval.
   - Provided dataset-aware booth presets adapting transparently between the 15-SKU academic fixture and 80-SKU exhibition database.
2. **Draft Isolation & Atomic Cart Handoff (`shop/views.py`)**:
   - Enforced user-scoped `cartiq_canvas_draft_v1_<user_key>` client isolation with automatic cleanup on logout/user switches, anonymous `node_limit=6000 / 1.5s` optimization caps, and debounced fetch sequence guards.
   - Hardened `cart_add_bundle` (`expected_cart_fingerprint`, `expected_unit_price_paise` `409` conflict guards, multi-primary invariant, live compatibility check, atomic lock persistence, and non-destructive rollback on failures).
3. **Verification**: `132 / 132` Django tests + `22 / 22` Phase 00 tests (`154/154`), `run_benchmark --expanded --expanded-catalog` (`0` mismatches, `0` truncated), and `--offline` Chromium E2E across both Academic and Exhibition datasets (`0` console/network errors, `0px` horizontal overflow).

---

## Session handoff — Stage C: Performance Engineering & Exhibition Environment (`2026-12-18`)

Date: `2026-12-18` / Branch: `frontend-redesign` / Status: **Stage C Verified — 142/142 Automated Tests + Offline Academic & Exhibition Chrome E2E Passed**

1. **Request-Scoped Compatibility & Branch-and-Bound Optimization**:
   - Added `load_compatibility_map` and ephemeral request-scoped `RequestCompatibilityChecker` (`shop/services/compatibility.py`) eliminating N+1 ORM queries inside recursion without introducing global stale caches or skipping live DB checks in `accept_optimization_proposal`.
   - Updated `_solve_backtracking`, `_solve_greedy`, and `_solve_brute_force_reference` (`shop/services/advanced_optimization.py`) with precomputed `_CandidateEntry` utilities, primary-first category ordering, lazy per-primary slice memoization, strategy-specific ordering, and sound strategy-coupled Branch-and-Bound upper-bound pruning (`node_limit=10,000`, `timeout_seconds=2.0` unchanged).
   - **Measured 80-SKU Benchmark Impact**: SQL queries dropped **`17,227 -> 16`** (`<= 2`/call), runtime dropped **`6,020.69 ms -> 49.29 ms`**, and truncated 80-SKU runs dropped **`3/8 -> 0/8`** (`0` constraint violations). `100` seeded BF-vs-BT runs executed in `2` SQL queries (`capped_category_draws: 0`, `0` mismatches).
2. **Isolated Innovation Village Exhibition DB (`prepare_exhibition_db`)**:
   - Added `CARTIQ_ENV=academic|exhibition` (`db.sqlite3` vs `db_exhibition.sqlite3`) and `CARTIQ_DB_PATH` in `cartiq/settings.py` + `*.sqlite3` rules in `.gitignore`.
   - Added [`prepare_exhibition_db.py`](shop/management/commands/prepare_exhibition_db.py) building a clean 80-product DB with synthetic showcase users (`exhibition_coder`, `exhibition_gamer`, `exhibition_creator`) + order, plus anti-95-product mixing guards in `seed_demo.py` and `import_catalogue.py`.
3. **100% Offline Booth Assets & Homepage Showcase Fallback**:
   - Vendored Bootstrap 5.3.3 CSS/JS, Bootstrap Icons 1.11.3, and Inter/Plus Jakarta Sans/JetBrains Mono WOFF2 fonts locally under `shop/static/shop/vendor/` (zero CDN URLs in `base.html` or `cartiq.css`).
   - Updated `views.py` `home()` + `home.html` so `/` populates curated products cleanly under both 15-SKU academic and 80-SKU exhibition catalogues.
   - Added `shop/tests/test_stage_c_performance.py` (`9` tests -> `120` Django + `22` Phase 00 = `142/142`) and `--dataset exhibition --offline` support in `shop/tests/e2e_browser.py`.

---

## Session handoff — Sprint 02 & 03: Faculty Completion (Stage A) & Expanded 80-Product Ecosystem (Stage B) (`2026-12-16`)

Date: `2026-12-16` / Branch: `frontend-redesign` / Status: **Stage A (`609829d`) & Stage B Complete — 133/133 Tests + 8/8 Browser E2E Passed**

1. **Stage A — Faculty Requirements Completion (`609829d`)**:
   - **Part 1 & Path Hygiene**: Added sanitized, self-contained headless browser E2E runner [`shop/tests/e2e_browser.py`](shop/tests/e2e_browser.py) and cleaned local username paths from handover/audit docs.
   - **FR-05**: Added brand dropdown, Decimal-validated `min_price`/`max_price` inputs (rejecting negative, non-finite, malformed, and inverted ranges), clean filter-preserving links, and 12-item `Paginator` to `product_list` + `product_list.html`.
   - **FR-07**: Added exact integer-paise 5-state `budget_status` (`no_budget`, `within_budget`, `near_limit >= 90%`, `budget_reached 100%`, `over_budget > 100%`) in `analytics.py`, `cart.html`, `cart.js`, and `analytics.html`.
   - **FR-16**: Installed `pillow==13.0.0`, added validated `Product.uploaded_image` (`shop/validators.py`: JPEG/PNG/WebP, 2 MB limit, pixel decode check, 16x16–4096x4096 dims, 16 MP decompression-bomb guard, safe UUID filenames) + migration `0004` + `display_image_url` static fallback preservation.
   - **FR-13 & Part 7**: Bundled offline MIT `plotly-basic-2.35.2.min.js` on `/analytics/` with 4 real-data charts + accessible HTML fallbacks; configured production HTTPS security defaults when `DEBUG=False` (`manage.py check --deploy` shows only intentional `W021`).
2. **Stage B — Expanded Product Ecosystem, CSV Importer & Optimization Scaling**:
   - Authored maintainable 5-CSV dataset [`datasets/expanded/`](datasets/expanded/README.md): **7 categories** (`+Audio`), **8 fictional brands** (`NOVA`, `GLYPH`, `FORGE`, `TERRA`, `PULSE`, `ATELIER`, `VOLT`, `ECHO`), **80 synthetic products**, **992 protocol/wattage/dimension/audio compatibility pairs** (+ Default-Deny traps `GL-AC02`, `EC-AU08`), and **128 curated rules**.
   - Built strict Pandas validator & atomic idempotent importer (`shop/services/catalog_importer.py` + `manage.py import_catalogue`) preserving the original 15-product `seed_demo` fixture and historical `Order`/`OrderItem` snapshots.
   - Enhanced protocol/DP Alt Mode/Thunderbolt 4/wattage/audio compatibility logic in `shop/services/compatibility.py` while keeping Default-Deny strict.
   - Authored [`ASSET_MANIFEST.md`](ASSET_MANIFEST.md) covering all 80 SKUs and 8 brand design languages.
3. **Final Verification Evidence**:
   - `manage.py test shop.tests -v 2`: **111 / 111 OK** (`81.414s`).
   - `unittest exercises/phase00_filter.py`: **22 / 22 OK** (`0.001s`) -> **133 / 133 automated tests passing**.
   - `run_benchmark`: **5 / 5 scenarios** (`BT 4/5`, `GR 3/5`); `--expanded --scenarios 100`: **`0` BT/BF mismatches**; `--expanded-catalog`: **BT 5/8 (`truncated=3`), GR 4/8, `0` constraint violations**.
   - `shop/tests/e2e_browser.py`: **8 / 8 PASS**, `0` console errors, `0` app network errors, live `.js-plotly-plot` SVGs rendered, `0px` mobile overflow (`390x844`).

---

## Session handoff — Development Resumption, Defect Remediation & Innovation Village Prep (`2026-12-16`)

Date: `2026-12-16` / Branch: `frontend-redesign` / Status: **Verified Clean Baseline Ahead of Pass 03**

1. **Environment & Baseline Verification**:
   - Verified `.venv\Scripts\python.exe` (Python `3.11.9`, `Django 5.2.19`, `Pandas 3.1.1`, `NumPy 2.4.6`) imports cleanly without OS Application Control errors (`manage.py check` -> 0 issues, `makemigrations --check --dry-run` -> clean).
2. **Confirmed Critical & High Defects Fixed**:
   - Setup Builder `/setup/builder/optimize/` route & `budget_paise` contract, `?goal=` pre-selection, locked SKU JSON serialization/compatibility/OOS validation, `_solve_greedy` locked accessory symmetry + SKU tie-breaking, `"Remaining Budget"` label cleanup.
   - `cart_add_bundle` pre-deletion `replace_cart=True` rollback safety, positive non-bool quantity validation, and duplicate product ID stock aggregation.
   - `Order` per-user `UniqueConstraint(fields=['user', 'idempotency_key'])` (`shop/migrations/0003_*`), post-atomic session realized-savings preservation on stock rollback.
   - Multi-primary explicit detection in `recommendation.py` & `optimization.py`, live compatibility revalidation on `accept_optimization_proposal`, safe numeric parsing in `compatibility.py`.
   - `shop/formatting.py` Indian grouping with `.XX` paise preservation; `cart.js` comma stripping, null budget safety, `.progress-*` class syncing, `NaN` guards, and anonymous `/login/` redirect handling; `base.html` POST logout form; `product_list.html` slug/query/attribute fixes; `home.html` / `product_detail.html` / `analytics.html` copy & asset fixes.
3. **Faculty Audit & Innovation Village Planning**:
   - Produced [`FACULTY_REQUIREMENTS_MATRIX.md`](FACULTY_REQUIREMENTS_MATRIX.md) (auditing every page/section of the 15-page guidance PDF honestly).
   - Produced [`INNOVATION_VILLAGE_ROADMAP.md`](INNOVATION_VILLAGE_ROADMAP.md).
4. **Full Verification Evidence**:
   - `manage.py test shop.tests -v 2`: **98 / 98 OK** (`66.015s`).
   - `unittest exercises/phase00_filter.py -v`: **22 / 22 OK** (`0.002s`) — **120 / 120 automated tests passing**.
   - `manage.py run_benchmark`: **5 / 5 scenarios** (`BT 4/5`, `GR 3/5`); `run_benchmark --expanded --scenarios 100`: **100 / 100 seeded scenarios (`0` BT vs Brute-Force mismatches)**.
   - Headless Chrome CDP E2E check: **8 / 8 workflows PASSED**, `0` console errors, `0` app network errors, `0px` horizontal overflow at `390x844`.

---

## Session handoff — Phase 07: Premium Product Experience & Frontend Engineering

Date: 2026-11-30 / Branch: master / Status: Phase 07 Complete & All Tests Passing

Completed features & deliverables:
1. **Part A — Pre-Design Correctness Checkpoint & Security Hardening**:
   - **Environment Variable Isolation (`cartiq/settings.py`)**: Configured `SECRET_KEY`, `DEBUG`, and `ALLOWED_HOSTS` to read from environment variables; added a startup check raising `ImproperlyConfigured` if `DEBUG=False` without a secure custom key.
   - **Idempotency Key Format Validation (`shop/views.py`)**: Enforced UUID v4 structure and hyphenated canonical representation (`str(uuid.UUID(token, version=4))`), rejecting malformed or empty tokens with HTTP 400.
   - **Pre-Flight Catalogue & Active Product Check**: Cart checkout asserts all products in cart are active (`is_active=True`), rolling back transaction and warning shopper if an item was deactivated.
   - **Concurrent Collision Handling**: Caught database `IntegrityError` on duplicate checkout submissions, redirecting smoothly to the existing order confirmation.
   - Added 3 regression tests in `shop/tests/test_checkout_and_analytics.py`.
2. **Part B & C — Design System Specification & Local Vector Asset Pipeline**:
   - Created `DESIGN_SYSTEM.md` establishing color tokens (Graphite `#111827`, Canvas `#F8FAFC`, Intelligence Accent `#6366F1`, Success Emerald `#059669`, Warning Amber `#D97706`), typography scale, elevation shadows, and component patterns.
   - Crafted 8 local SVG vector illustrations in `shop/static/shop/img/`: `laptop.svg`, `bag.svg`, `mouse.svg`, `hub.svg`, `storage.svg`, `charger.svg`, `cable.svg`, `cartiq-logo.svg`, plus `hero-setup.svg`. Zero external image dependencies, zero broken image URLs, infinite crispness on high-DPI displays.
   - Overhauled `shop/static/shop/css/cartiq.css` with CSS custom properties, buttons, badges, card elevation, budget meters, and accessible focus outlines.
3. **Parts D–I — Complete Template Redesign**:
   - `home.html`: High-conversion hero banner, 4 value proposition cards, Setup Synthesizer showcase, category directory, and featured products.
   - `product_list.html`: Clean search bar, category pills, primary vs accessory role toggles, sorting controls, and vector card badges.
   - `product_detail.html`: 2-column layout with high-resolution vector artwork, live stock pills, specifications table, and compatible accessory suggestions.
   - `cart.html`: Multi-stage budget utilization progress bar (< 75% Safe, 75-90% Warning, 90-100% Caution, > 100% Danger), customer lock toggles, side-by-side Before/After substitution modal with exact savings, and explainable recommendation drawer.
   - `goal_builder.html`: Transformed into Decision Studio with goal selector (Coding, Gaming, Office, Photography), budget preset chips, strategy mathematical cards, algorithm selector, live search telemetry (nodes explored, execution ms), and clear status badges.
   - `analytics.html`: Realized vs Potential savings KPI cards, budget utilization meter, category spend distribution, formula explanation, and order history.
   - `checkout.html` & `checkout_success.html`: 2-column review with shipping form, simulated payment methods, CAS guarantee notice, idempotency protection, and printable receipt.
   - `order_detail.html` & `order_list.html`: Historical order view with frozen price/sku/name snapshots and status badges.
   - `login.html` & `register.html`: Clean centered authentication cards with demo account helper banner.
   - `base.html`: Sticky navigation bar with `cartiq-logo.svg`, live cart badge, dropdown menu, and professional footer.
4. **Parts J & K — Web Accessibility & Interaction Polish**:
   - WCAG 2.1 Level AA color contrast compliance (Graphite on Canvas achieves 15.4:1 contrast).
   - High-contrast `:focus-visible` styling (`2px solid var(--primary); outline-offset: 2px`) for keyboard accessibility.
   - `@media (prefers-reduced-motion: reduce)` override disabling non-essential transitions and animations.
   - ARIA live regions (`aria-live="polite"`, `aria-atomic="true"`) for dynamic cart updates.
5. **Part L & M — Verification & Documentation**:
   - **60 / 60 Django tests passing** (including 3 new checkout regression tests).
   - **22 / 22 Phase 00 standalone algorithmic tests passing**.
   - **5 / 5 benchmark scenarios passing cleanly**.
   - **Total verified automated tests**: **82 / 82 passing tests (100% pass rate)**.
   - Updated `VIVA.md` with 10 frontend/accessibility questions (Q36–Q45).
   - Updated `LEARNING.md` with Phase 07 design system theory and 3 student exercises.
   - Resolved issue LOW-02 in `KNOWN_ISSUES.md`.

---

## Session handoff — Phase 06 & Correctness Review: Atomic Checkout, Spend Analytics & Verified Optimization

Date: 2026-11-30 / Branch: master / Status: Phase 06 Complete & All Tests Passing

Completed features & audit resolutions:
1. **Targeted Correctness Review (Part A)**:
   - **Backtracking Pruning Invariant**: Fixed pruning heuristic in `shop/services/advanced_optimization.py` by computing remaining essentials as `uncovered_essentials = essential_slugs - covered_slugs` against `future_categories`. Added regression test for interleaved categories.
   - **Brute-Force Reference Solver**: Implemented unpruned exhaustive solver `_solve_brute_force_reference` and proved Backtracking produces identical global optima on small catalogues.
   - **Deterministic Tie-Breaking**: Established strict secondary/tertiary tie-breakers (1. Score DESC, 2. Cost ASC, 3. SKU ASC).
   - **Search Status Differentiation**: Separated 5 distinct status codes (`STATUS_EXACT_OPTIMAL`, `STATUS_TRUNCATED_FEASIBLE`, `STATUS_TRUNCATED_INFEASIBLE`, `STATUS_PROVEN_INFEASIBLE`, `STATUS_GREEDY_FAILURE`).
   - **Scientific Benchmark Reporting**: Removed cross-unit score averages; benchmark now separates metrics by strategy with clear physical units (₹ for savings, 0-100 for balanced value, points for suitability).
   - **Setup Cart Integration**: Added `replace_cart` option to `cart_add_bundle` and `goal_builder.html`.
2. **Phase 06 Atomic Checkout & Analytics (Part B)**:
   - **Checkout Review**: Responsive order review page (`/checkout/`) with address collection, payment method selection, and auto-generated UUID idempotency key.
   - **Atomic Compare-and-Swap (CAS)**: `/checkout/confirm/` executes within `transaction.atomic()`, decrementing stock via `Product.objects.filter(pk=p.pk, stock__gte=qty).update(stock=F('stock') - qty)`. Guarantees zero overselling even in multi-threaded environments.
   - **Idempotency Protection**: Re-submitting the same key redirects safely to the existing order without duplicate charges or stock deductions.
   - **Immutable Snapshots**: `OrderItem` captures `price_at_purchase`, `product_name`, `product_sku`, and `category_name`, freezing the financial audit trail against future catalogue mutations.
   - **Confirmation & Receipts**: Order success view (`/checkout/success/<id>/`) and customer invoice view (`/orders/<id>/`).
   - **Spend Analytics Dashboard**: `/analytics/` displays potential vs. realized savings, category budget distribution bars, and lifetime order statistics.
3. **Automated Verification**:
   - 9 new integration tests in `shop/tests/test_checkout_and_analytics.py`.
   - 4 new algorithmic tests in `shop/tests/test_advanced_optimization.py`.
   - **57 / 57 Django tests passing** (30.48s).
   - **22 / 22 Phase 00 standalone algorithmic tests passing** (0.001s).
   - **Total verified automated tests**: **79 / 79 passing tests (100% pass rate)**.
   - 5 benchmark scenarios cleanly executed with detailed greedy counterexamples.
4. **Learning & Viva (Part C)**:
   - Added 10 new Viva questions and answers (Q26–Q35) in `VIVA.md` and `docs/VIVA.md`.
   - Added Phase 06 theory, architectural concepts, and 3 student exercises in `LEARNING.md` and `docs/LEARNING.md`.

Date: 2026-11-30 / Branch: master / Status: Audit Complete & Verified

Completed features & audit resolutions:
1. **Engineering Security & Integrity Audit**:
   - Fixed High-priority stock boundary in `cart_add` when creating new item lines (`quantity > product.stock`).
   - Fixed High-priority cumulative stock validation in `cart_add_bundle` inside `transaction.atomic()`.
   - Fixed Medium-priority setup builder cart budget synchronization in `cart_add_bundle` and `goal_builder.html`.
   - Created frozen `requirements.txt` manifest matching tested runtime.
   - Refactored `_fmt` in `shop/services/analytics.py` for sign-safe paise formatting.
2. **Test Suite Expansion**:
   - 3 new automated integration tests added to `shop/tests/test_views.py`.
   - **44 / 44 Django tests passing** (20.18s).
   - **22 / 22 Phase 00 standalone algorithmic tests passing** (0.001s).
   - **Total verified automated tests**: **66 / 66 passing tests**.
3. **Comprehensive Handover Suite Created**:
   - `HANDOVER.md` — Complete architecture, algorithms, and continuation guide for Gemini in Antigravity.
   - `ARCHITECTURE.md` (root and docs) — Multi-tier MTV architecture, monetary design, security rules.
   - `TEST_RESULTS.md` — Real test execution outputs, system checks, and benchmark tables.
   - `KNOWN_ISSUES.md` — Prioritized risk and defect matrix with resolutions.
   - `ROADMAP.md` — Detailed step-by-step specifications for Phases 06–09 and post-V1 innovation.
   - `LEARNING.md` & `VIVA.md` — Synced student learning handbook and 25 viva Q&As.

---

## Session handoff — Advanced Optimization Foundation (V2 Lab)

Date: 2026-11-30 / Branch: master / Tag: v1.0-academic

Completed features:
1. **Academic Checkpoint Tagged**: `v1.0-academic` preserves the pure academic baseline.
2. **Goal-Based Setup Optimization (`shop/services/advanced_optimization.py`)**:
   - 4 Goal Profiles: Coding, Gaming, Home Office, Photography.
   - 3 Mathematical Strategies: Max Savings (Cost Minimization), Balanced Value (Pareto 60/40), Max Suitability (Performance Utility).
   - Bounded Branch-and-Bound Backtracking with cost and compatibility pruning (10k node threshold).
   - Greedy baseline solver for comparative performance analysis.
   - Comprehensive explainability justifications and trade-off summaries.
3. **Reproducible Benchmark Suite (`shop/services/benchmarks.py` & `manage.py run_benchmark`)**:
   - 5 Realistic Scenarios executed across both algorithms.
   - Backtracking achieved 80% feasibility vs 60% for Greedy baseline.
   - Proven counterexample: Scenario 2 demonstrated Greedy failing due to myopic subset-sum choice, while Backtracking succeeded with a feasible combination.
4. **Interactive Goal Builder UI (`/setup/builder/`)**:
   - Web interface allowing interactive goal, budget, strategy, and algorithm experimentation.
   - Displays real-time state space exploration count and time in milliseconds.
   - One-click setup transfer to cart.
5. **Comprehensive Automated Tests (`shop/tests/test_advanced_optimization.py`)**:
   - 8 new unit tests covering goals, strategies, constraints, bounding, and benchmark execution.
   - Total Django tests: **41 / 41 passing**. Total workspace tests: **63 passing**.

---

## Session handoff — Phases 01–05 Complete

Date: 2026-11-30 / Phases: 01–05 / branch: master

Completed features:
1. **Django Project & Database Architecture (Phase 01)**:
   - Configured `cartiq` project with Django 5.2.19, SQLite, Pandas 3.1.1.
   - Designed 8 core relational models in `shop/models.py`:
     `Category`, `Product`, `Cart`, `CartItem`, `Compatibility`, `RecommendationRule`, `Order`, `OrderItem`.
   - DecimalField for persisted currency, integer paise for all business logic.
   - Idempotent `seed_demo` command with 6 categories, 15 products, 26 compatibility records, 18 recommendation rules.
2. **Catalogue & Authentication (Phase 02)**:
   - Full user registration, login, logout, and session isolation.
   - Product catalogue with full-text search (`Q` objects), category filtering, role filtering (primary vs accessory), and sorting.
   - Comprehensive Django Admin configuration with inlines and filters.
3. **Shopping Cart & Budget Intelligence (Phase 03)**:
   - Dynamic Fetch API integration without page reloads.
   - CSRF protection, server-side validation, quantity boundary enforcement.
   - Customer budget tracking, utilization progress bar, over-budget detection.
   - User locking mechanism to pin items against substitution.
4. **Compatibility & Recommendation Engine (Phase 04)**:
   - Curated explicit compatibility + specification-based dimensional and connector verification (`shop/services/compatibility.py`).
   - Hard eligibility gates: stock, compatibility (default deny), not in cart, budget limit.
   - Deterministic Pandas ranking using the blueprint weighted formula:
     `S = 0.40*C + 0.25*P + 0.20*B + 0.15*R`.
   - Dimensionless score, transparent reasons, and score breakdowns.
5. **Greedy Cart Optimizer & Bundle Suggestions (Phase 05)**:
   - Dual optimization strategy: `min_changes` (stops when feasible) vs `max_savings` (maximizes total savings).
   - Permanent protection of primary laptop and customer-locked accessories.
   - Safe proposal preview (before/after comparison) with cart fingerprinting.
   - Atomic acceptance with live stock and price revalidation; rejects stale proposals (409 Conflict).
   - Jointly affordable bundle generation (Budget, Balanced, Premium).

Tests actually run and outputs:
- **Django Test Suite (`shop.tests`)**:
  `manage.py test shop.tests -v 2`
  **33 / 33 tests passed** in 16.08s (0 failures, 0 errors).
- **Standalone Python Filter Exercise (`exercises/phase00_filter.py`)**:
  **22 / 22 tests passed** in 0.001s (0 failures, 0 errors).
- **Total verified automated tests**: **55 passing tests**.

What I can explain without help:
- The distinction between hard gates and soft ranking scores.
- How the Pandas DataFrame vectorized mask filters candidates.
- The greedy substitution loop and why greedy is a heuristic, not globally optimal.
- Why collective bundle affordability requires checking cumulative cost.
- How cart fingerprinting prevents accepting stale proposals.

Remaining bugs and risks:
- Full checkout transaction with inventory decrement is stubbed for Phase 06.
- SQLite is single-writer (local demo only, not concurrent production scale).

Next smallest task:
- Phase 06: Atomic checkout with stock decrement, order creation, order history view, and analytics dashboard.

Decisions/deviations approved:
- Python 3.11.9 utilized (verified compatible LTS environment).
- Added dual optimization strategies (`min_changes` and `max_savings`) to fulfill both faculty demo expectations and maximum savings exploration.

---

## Session handoff — Phase 00

Date: 2026-11-27 / Phase 00 / branch: master / commit: 31ce110

Completed features:
- docs/ARCHITECTURE.md (data flow, ER, monetary design, security rules, known limitations)
- docs/LEARNING.md (Python fundamentals: list/dict/set, pure functions, determinism, paise, Git)
- docs/VIVA.md (5 viva Q&A pairs for Phase 00)
- exercises/phase00_filter.py (filter + rank algorithm, demo trace, 22 unit tests)
- .gitignore, .gitattributes, Git repository initialised

Tests actually run and outputs:
  Command: C:\Python311\python.exe exercises/phase00_filter.py
  Result : Ran 22 tests in 0.001s — OK (all pass)
  Demo   : 4 accepted (H1 92.05, M2 90.0, B1 89.0, M1 87.9), 3 rejected
