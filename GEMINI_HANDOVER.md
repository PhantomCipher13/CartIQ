# CartIQ — Gemini Continuation & Principal Engineering Handover

> **Prepared For**: Gemini in Antigravity & Successor Engineers  
> **Updated By**: Cloudflare Deployment Preparation — Phase 1 Safe Preview & Phase 2 Containers Readiness (`2026-12-30`)  
> **Project Title**: CartIQ — Explainable, Budget-Aware Electronics Recommendation and Cart Optimization System  
> **Repository Branch**: `frontend-redesign` (continuing from `3831022` synced Stage F3-B02 checkpoint)  
> **Environment Status**: **VERIFIED HEALTHY & OFFLINE-READY** in `.venv\Scripts\python.exe` (Python `3.11.9`, Django `5.2.19`, Pandas `3.1.1`, NumPy `2.4.6`, Pillow `13.0.0`, WhiteNoise `6.12.0`, Waitress `3.0.2`, Gunicorn `27.0.1`, dj-database-url `3.2.0`, psycopg `3.3.11`). Always use `.venv\Scripts\python.exe`; all frontend CSS/JS/Icons/Fonts/Plotly run 100% locally.

---

## 1. Current Repository & Branch State

- **Active Local Workspace**: `CartIQ_Antigravity_Kit/` (repository root)
- **Active Branch**: `frontend-redesign`
- **Prior Verified Checkpoints**: `e3c285c` (Stage F3-B01 `16/80`), `e364417` (Manual Review & Redesign Backlog), `5f32208` (Native `1152x864` spec + `72`-SKU Batch Plan), `c8c37eb` (Stage F2 8-SKU Pilot Photos), `514cb54` (Stage F1 Asset Pipeline), `a948948` (Stage E + E0), `3f32ef4` (Stage D Canvas V1), `f112d63` (Stage C), `0b5d8f2` (Stage B), `609829d` (Stage A), `c066d30` (Recovery)
- **Recent Commit History**:
  - **Cloudflare Deployment Prep (`2026-12-30`, verified working tree on `frontend-redesign`)**: Implemented Phase 1 Strict Read-Only Waitress Preview (`cartiq/settings_preview.py`, `shop/middleware.py`, `cartiq/preview_server.py`, `prepare_preview_snapshot`, `PRAGMA query_only = ON`, synthetic Smart Bag demo, `/health/`, `scripts/start_public_preview.ps1`) and Phase 2 Cloudflare Containers + External PostgreSQL scaffolding (`Dockerfile`, `.dockerignore`, `cloudflare/`, `DATABASE_URL`, [`docs/DEPLOYMENT_RUNBOOK.md`](docs/DEPLOYMENT_RUNBOOK.md)); pinned `whitenoise`, `waitress`, `gunicorn`, `dj-database-url`, `psycopg[binary]`; verified **`185/185` tests**, offline Waitress preview browser verification, and untouched `db.sqlite3`/`db_exhibition.sqlite3`.
  - `3831022` (`frontend-redesign`): Stage F3-B02 — Completed second authorized 9-SKU production batch (`FG-LP05`, `AT-LP01`–`AT-LP04`, `PL-LP01`–`PL-LP02`, `AT-HB01`, `AT-HB03` — exhibition photo coverage now **`25 / 80` (`31.2%`)**, `55 / 80` SVGs remaining in queued `F3-B03..F3-B08`), generated [`docs/stage_f3_b02_contact_sheet.png`](docs/stage_f3_b02_contact_sheet.png), updated [`docs/STAGE_F3_BATCH_PLAN.md`](docs/STAGE_F3_BATCH_PLAN.md) & [`docs/ASSET_COVERAGE_REPORT.md`](docs/ASSET_COVERAGE_REPORT.md), verified `175/175` automated tests + offline Chrome E2E (`1440px`/`390px`).
  - `e3c285c` (`frontend-redesign`): Stage F3-B01 — Completed first authorized 8-SKU production batch (`NV-LP01`, `NV-LP03`, `NV-LP04`, `NV-LP05`, `FG-LP01`, `FG-LP02`, `FG-LP03`, `FG-LP04` — `16 / 80`), [`docs/stage_f3_b01_contact_sheet.png`](docs/stage_f3_b01_contact_sheet.png), `175/175` tests.
  - `e364417` (`frontend-redesign`): Recorded [`docs/VISUAL_REDESIGN_BACKLOG.md`](docs/VISUAL_REDESIGN_BACKLOG.md) preserving Smart Bag logic while specifying Dec 3 PDF industrial-minimalist theme overhaul (`Stage G1–G4`), dominant-primary Canvas visual redesign (`CVS-01..CVS-09`), Smart Bag visual/mobile refinement (`SB-01..SB-05`), and strict gate order (`Stage F3 72-SKU Photography -> Full Visual Redesign`).
  - `5f32208` (`frontend-redesign`): Honest `1152x864` native master resolution + anti-upscale validator + `8` controlled batches (`72` SKUs) in [`docs/STAGE_F3_BATCH_PLAN.md`](docs/STAGE_F3_BATCH_PLAN.md) (`175 / 175` tests)
  - `c8c37eb` (`frontend-redesign`): `8/8` Pilot studio photography (`NV-LP02`, `PL-MS02`, `FG-MS02`, `TR-BG04`, `GL-HB01`, `AT-ST02`, `VL-AC03`, `EC-AU03`), WebP derivatives (`card`/`thumb`/`hero`), [`docs/stage_f2_pilot_contact_sheet.png`](docs/stage_f2_pilot_contact_sheet.png), offline Chrome E2E (`1440px`/`390px`)
  - `514cb54` (frontend-redesign): Stage F1 — Scalable SKU asset pipeline (`shop/static/shop/img/catalog/<SKU>/`, `assets/masters/<SKU>/`, 95-SKU `manifest.json`), variant-aware `imagery.py`, 8-brand art direction & pilot prompts, `manage.py validate_assets`, `390px` mobile UX audit, **`174 / 174` tests**
  - `a948948` (frontend-redesign): Stage E & E0 — Intelligent **Smart Bag**, **Three-Strategy Decision Studio**, **Smart Bag Navbar Overlay**, env-aware & `DEBUG`-gated `ShopLoginView` + `recover_demo_accounts`, centralized SKU imagery + `docs/ASSET_COVERAGE_REPORT.md`, `start_exhibition.ps1`/`.bat`, **`170 / 170` tests**
  - `3f32ef4` (frontend-redesign): Stage D Interactive **CartIQ Canvas V1** (`/canvas/`, `/canvas/evaluate/`, `/canvas/optimize/`), 3-pane dot-matrix workspace, stateless evaluation (`4` queries) & lock-preserving optimization preview, shared `classify_budget_status` + `score_eligible_recommendations`, hardened `cart_add_bundle` conflict/rollback safety, booth kiosk draft isolation, responsive `1440`/`768`/`390` polish, and **`154/154` tests**
  - `f112d63` (frontend-redesign): Stage C Request-scoped compatibility caching, B&B upper-bound pruning, offline vendored Bootstrap/Icons/Fonts, `CARTIQ_ENV=exhibition` DB isolation (`prepare_exhibition_db`), homepage showcase fallback, and `142/142` tests
  - `0b5d8f2` (frontend-redesign): Stage B 80-product 8-brand CSV ecosystem, Pandas CSV importer, compatibility refinements, `ASSET_MANIFEST.md`, expanded catalog benchmarks & tests
  - `609829d` (frontend-redesign): Stage A Faculty Completion (`FR-05` filters/pagination, `FR-07` 5-state budget thresholds, `FR-16` Pillow image validation + `0004`, `FR-13` Plotly.js charts, `DEBUG=False` security hardening, sanitized `e2e_browser.py`)
  - `c066d30` (frontend-redesign): Recovery & Principal Defect Remediation + `FACULTY_REQUIREMENTS_MATRIX.md` + `INNOVATION_VILLAGE_ROADMAP.md`
  - `e8382b7` (frontend-redesign): Pass 02 Homepage & Footer (15 files changed, 10 studio `.jpg` assets added)
  - `d4eecad` (frontend-redesign): Pass 01 Brand Identity, Design Tokens, Frosted Nav, Cinematic Hero
  - `b98d536` (master): README.md
  - `23579c5` (master): Phase 07 Premium Product Experience
  - `dfa973e` (master): Phase 06 Atomic Checkout, Analytics, Backtracking Pruning Fix
  - `df3ae69` (master): Audit & Handover Suite
  - `59c59bc` (master): Phase 10 Advanced Optimization Foundation
  - `7d343af` (master): Phases 01–05 Academic Core (**Tag: `v1.0-academic`**)
- **Preserved References**:
  - `master` branch and `v1.0-academic` Git tag remain completely untouched. Do **NOT** rebase, force-push, or overwrite them.
- **Runtime Dependencies Installed in `.venv`** (Python `3.11.9` Win64):
  - `Django==5.2.19`, `pandas==3.1.1`, `numpy==2.4.6`, `pillow==13.0.0`, `whitenoise==6.12.0`, `waitress==3.0.2`, `gunicorn==27.0.1`, `dj-database-url==3.2.0`, `psycopg[binary]==3.3.11` (plus transitive packages recorded in `requirements.txt`).
  - Locally vendored frontend bundle: `shop/static/shop/js/vendor/plotly-basic-2.35.2.min.js` + `PLOTLY_LICENSE.txt` (zero CDN requirement for offline academic demos).
- **Gitignore Policy**: `.venv/`, `db.sqlite3`, `db_exhibition.sqlite3`, `*.sqlite3`, `media/`, `staticfiles/`, `.env`, `__pycache__/`, and secrets are excluded from tracking. Verify `git ls-files` before every push.

---

## 2. Architecture & Important File Locations

CartIQ follows **Django 5.2 LTS MVT** with strict **service-layer isolation** inside a single Django app (`shop`).

```text
CartIQ_Antigravity_Kit/
├── AGENTS.md                        # Persistent rules & non-negotiable boundaries
├── ASSET_MANIFEST.md                # Stage B photography & industrial-design manifest (80 SKUs, 8 brands)
├── BLUEPRINT.md                     # Academic specification & worked math examples
├── DESIGN_SYSTEM.md                 # Earlier design system spec (superseded in Passes 01+ by cartiq.css tokens)
├── HANDOVER.md                      # Earlier Phase 07 handover
├── GEMINI_HANDOVER.md               # This master principal handover
├── FACULTY_REQUIREMENTS_MATRIX.md   # Page-by-page audit of 15-page guidance PDF (all core FRs complete)
├── INNOVATION_VILLAGE_ROADMAP.md    # LJ Innovation Village problem/differentiation/plan
├── NEXT_PROMPTS.md                  # Ready-to-use prompts for Passes 03-08 + Phases 08-10
├── datasets/
│   └── expanded/                    # Stage B CSV ecosystem (7 categories, 8 brands, 80 SKUs, 992 compat pairs, 128 rules)
├── KNOWN_ISSUES.md                  # Historical issue log (pre-Pass 02)
├── PROGRESS.md                      # Phase-by-phase checkpoint log
├── TEST_MATRIX.md                   # T01–T40 formal acceptance matrix
├── TEST_RESULTS.md                  # Historical test results snapshot
├── requirements.txt                 # Pinned runtime packages
├── manage.py
├── cartiq/
│   ├── settings.py                  # Env-based SECRET_KEY / DEBUG / ALLOWED_HOSTS + ImproperlyConfigured guard
│   ├── urls.py                      # Admin, LoginView, LogoutView, include('shop.urls')
│   └── wsgi.py
├── exercises/
│   └── phase00_filter.py            # Pure-Python Phase 00 algorithm + 22 unittest cases (no Django/Pandas)
├── docs/
│   ├── ARCHITECTURE.md
│   ├── ADVANCED_OPTIMIZATION.md
│   ├── LEARNING.md
│   └── VIVA.md
└── shop/
    ├── formatting.py                # Centralized Indian INR & exact paise formatting helpers
    ├── validators.py                # Server-side uploaded_image validation (JPEG/PNG/WebP, 2MB, dims, 16MP limit)
    ├── models.py                    # Category, Product (+uploaded_image & display_image_url), Cart, CartItem, Compatibility, RecommendationRule, Order (per-user UniqueConstraint), OrderItem
    ├── migrations/                  # 0001..0004 (0004 adds Product.uploaded_image + safe UUID upload_to)
    ├── views.py                     # Catalogue (brand/min-max price/pagination), Cart JSON APIs, Optimizer, Checkout, Analytics, Goal Builder
    ├── urls.py                      # All routes (note API URL is /setup/builder/optimize/ named goal_builder_optimize_api)
    ├── forms.py                     # RegistrationForm (unique email validation)
    ├── admin.py                     # Custom ModelAdmin + inlines
    ├── context_processors.py        # Global cart_item_count
    ├── management/commands/
    │   ├── seed_demo.py             # Idempotent seeder: 6 categories, 15 products (refuses 80-SKU DB)
    │   ├── import_catalogue.py      # Pandas CSV importer CLI (--csv-dir, --dry-run, mixed-DB guard)
    │   ├── prepare_exhibition_db.py # Builds isolated 80-SKU db_exhibition.sqlite3 + showcase carts
    │   └── run_benchmark.py         # 5-core, --expanded (100 BF-vs-BT), & --expanded-catalog (80-SKU) benchmark CLI
    ├── services/
    │   ├── compatibility.py         # Default-deny compat, spec rules + RequestCompatibilityChecker
    │   ├── recommendation.py        # Pandas hard-gate filter, formula S, and collectively affordable bundles
    │   ├── optimization.py          # Greedy cart repair (min_changes / max_savings) + live-DB accept validation
    │   ├── advanced_optimization.py # V2 Goal Builder CSP: Request-scoped B&B Pruning, Greedy, Brute-Force ref
    │   ├── catalog_importer.py      # Pandas CSV validation, referential/range/JSON checks & atomic import
    │   ├── benchmarks.py            # Core, BF-vs-BT sub-pool (w/ methodology telemetry), & 80-SKU benchmarks
    │   ├── canvas.py                # Stage D stateless Canvas evaluation, SVG edge & diff preview adapters
    │   └── analytics.py             # Shared 5-state budget classifier, category spend, Plotly chart specs + order stats
    ├── static/shop/
    │   ├── css/cartiq.css           # Pass 01-02 editorial dark/porcelain + Stage D Canvas workspace CSS
    │   ├── js/cart.js               # Fetch JSON helpers, CSRF header, Cart DOM updates, Recommendations, Optimizer
    │   ├── js/canvas.js             # Stage D interactive Canvas state, Undo/Redo, SVG edges, kiosk isolation & bundle apply
    │   ├── js/vendor/plotly-basic-2.35.2.min.js # Offline Plotly.js bundle
    │   └── vendor/                  # Offline Bootstrap 5.3.3, Bootstrap Icons 1.11.3, Inter/Jakarta/JetBrains fonts
    │   └── img/
    │       ├── *.svg                # 8 SVG vector schematics + cartiq-logo.svg + hero-setup.svg
    │       ├── hero-cinematic.jpg   # Pass 01 hero photo
    │       ├── goals/*.jpg          # 4 Pass 02 goal workstation photos
    │       ├── feature/decision-studio-feature.jpg
    │       └── products/*.jpg       # 5 Pass 02 product studio photos (L1, L2, H1, M2, S1)
    ├── templates/shop/
    │   ├── base.html                # Master layout, Obsidian frosted navbar, 4-col footer
    │   ├── home.html                # Passes 01-02 7-section commercial homepage
    │   ├── canvas.html              # Stage D Interactive 3-Pane CartIQ Canvas workspace (/canvas/)
    │   ├── product_list.html        # Pass 03 storefront target (FR-05 backend filters & pagination live)
    │   ├── product_detail.html      # Pass 03 target
    │   ├── cart.html                # Pass 04 target
    │   ├── goal_builder.html        # Pass 05 target (currently has broken 404 API URL & budget param bug!)
    │   ├── checkout.html            # Pass 06 target
    │   ├── checkout_success.html    # Pass 06 target
    │   ├── order_list.html          # Pass 06 target
    │   ├── order_detail.html        # Pass 06 target
    │   ├── analytics.html           # Pass 06 target
    │   ├── login.html               # Pass 06 target
    │   └── register.html            # Pass 06 target
    └── tests/
        ├── test_compatibility.py
        ├── test_recommendation.py
        ├── test_optimization.py
        ├── test_advanced_optimization.py
        ├── test_checkout_and_analytics.py
        ├── test_views.py
        ├── test_adversarial_verification.py  # 100 BF-vs-BT randomized scenarios, security, monetary
        ├── test_recovery_regressions.py      # Targeted regression suite for recovery/audit fixes
        ├── test_stage_a_faculty.py           # FR-05 filters/pagination, FR-07 5 budget states, FR-16 Pillow, FR-13 Plotly
        ├── test_stage_b_ecosystem.py         # 80-SKU CSV dry-run/atomic import, tech compat rules, expanded suite
        ├── test_stage_c_performance.py       # Compat parity, SQL bounds (<=2/call), BF parity, exhibition isolation
        ├── test_stage_d_canvas.py            # Canvas draft/cart separation, 5 budget states, Default-Deny, locks, 409/rollback
        └── e2e_browser.py                    # Offline & academic/exhibition Chrome CDP E2E runner (incl. Canvas 1440/768/390)
```

---

## 3. Completed Functionality

1. **Catalogue, Image Uploads, Filtering & Authentication**:
   - Search (`Q` across name, brand, description, SKU), category slug filter, brand filter, validated min/max INR price filtering (`_parse_price_filter_paise`), role filter (`primary`/`accessory`), sorting (`name`, `price_asc`, `price_desc`, `rating`), 12-item `Paginator` preserving active filters, idempotent `seed_demo` (15-SKU fixture), and repeatable Pandas CSV importer (`datasets/expanded/`: 80 SKUs across 8 fictional brands & 7 categories).
   - Validated `Product.uploaded_image` (`Pillow`: JPEG/PNG/WebP decoded checks, 2 MB max, 16x16–4096x4096 dimensions, 16 MP decompression-bomb limit, UUID filename) with static fallback via `display_image_url`.
   - Built-in Django auth + custom `RegistrationForm`.
2. **Cart, 5-State Budget Status & Locks**:
   - `OneToOneField` Cart per user, `CartItem` with `unique_together(cart, product)`.
   - Exact integer-paise 5-state budget classification (`no_budget`, `within_budget < 90%`, `near_limit 90%-99.99%`, `budget_reached == 100%`, `over_budget > 100%`).
   - Over-budget carts permitted as drafts; blocked at checkout.
   - Customer `locked` flag on accessories; `ROLE_PRIMARY` devices permanently protected from substitution.
   - Atomic checkout + lifetime analytics featuring locally hosted `Plotly.js` interactive charts (`plotly-basic-2.35.2.min.js`) paired with accessible HTML fallback tables.
3. **Compatibility & Pandas Recommendations**:
   - Default-deny compatibility (`Compatibility` DB table -> attribute specification checks -> reject unknown).
   - Sequential hard gates (`role == 'accessory'`, not in cart, `stock >= 1`, compatible, curated `RecommendationRule`, `price_paise <= remaining_paise`).
   - Vectorized Pandas scoring $S = 0.40 C + 0.25 P + 0.20 B + 0.15 R$, deterministic tie-breaking (`score DESC, price_paise ASC, sku ASC`), and greedy multi-category bundles obeying cumulative `sum(price) <= remaining_paise`.
4. **Greedy Cart Optimization**:
   - `min_changes` (stops as soon as `total <= budget`) vs `max_savings` (maximizes total accessory savings).
   - Non-mutating preview returning `cart_fingerprint`, `proposal_id`, and `before_after_lines`; atomic acceptance checks fingerprint, stock, prices, and locks inside `transaction.atomic()`.
5. **Goal-Based Setup Studio (`advanced_optimization.py`)**:
   - 4 profiles (`coding`, `gaming`, `home_office`, `photography`), 3 strategies (`max_savings`, `balanced_value`, `max_suitability`), Branch-and-Bound Backtracking vs Greedy baseline, brute-force reference solver.
6. **Atomic Checkout & Spend Analytics**:
   - UUID v4 idempotency key enforced per user in SQLite via `UniqueConstraint(fields=['user', 'idempotency_key'], condition=Q(idempotency_key__isnull=False))` (`shop.0003_*`).
   - Conditional CAS stock update: `Product.objects.filter(pk=p.pk, stock__gte=qty).update(stock=F('stock') - qty)` inside `transaction.atomic()`.
   - Immutable `OrderItem` snapshots (`product_name`, `product_sku`, `category_name`, `unit_price`, `quantity`).
   - Spend analytics dashboard distinguishing potential vs realized optimization savings.
7. **Frontend Redesign (Passes 01–02 Complete)**:
   - Obsidian/Porcelain design tokens (`cartiq.css`), frosted-glass sticky nav (`base.html`), 7-section storytelling homepage (`home.html`), editorial 4-column footer (`base.html`), and 11 studio photography `.jpg` assets (`hero-cinematic.jpg` + 10 Pass 02 assets).

---

## 4. Verified Algorithm Behavior

- **Bounded Backtracking vs Independent Brute-Force Reference**:
  - Verified on `2026-11-30` (100 randomized scenarios, seeds `0..99`) and verified again on `2026-12-01` via in-memory Django ORM probe (150 randomized scenarios, seeds `0..149`, including interleaved categories, exact/1-paise-short budget boundaries, equal-score tie-breaks, unknown-compatibility `UNK1`, explicitly incompatible `CB1`, and out-of-stock `B2`):
  - **150/150 scenarios matched** (`105` exact optimal SKU-set + cost matches, `45` proven infeasible matches, `0` mismatches, `0` truncated).
  - Greedy failed feasibility in `1` scenario and produced suboptimal cost/score in `37` scenarios across those 150 seeds.
- **5 Benchmark Scenarios** (`run_benchmark_suite()` verified in-memory on `2026-12-01`):
  - Scenario 1 (`coding`, `₹80,000`, `balanced_value`): BT `₹58,600` (score `67.1`, 6 items) vs Greedy `₹56,400` (score `66.7`, 6 items).
  - Scenario 2 (`home_office`, `₹52,500`, `max_suitability`, `L1` locked): **BT `YES` (`₹52,300`, 3 items: `L1+M1+H1`, score `266.0`)** vs **Greedy `NO` (`₹52,200` stalled, score `0.0`)** — classic subset-sum counterexample.
  - Scenario 3 (`gaming`, `₹65,000`, `max_savings`): BT `₹50,800` (score `14200.17`, 2 items) vs Greedy `₹56,400` (score `8600.36`, 6 items).
  - Scenario 4 (`photography`, `₹60,000`, `balanced_value`): BT `₹56,400` (score `56.22`) vs Greedy `₹56,400` (score `56.22`).
  - Scenario 5 (`coding`, `₹40,000`): Both `NO` (Proven Infeasible).
- **Important Mathematical Clarifications**:
  - Truncated searches (`nodes_explored >= 10000` or `elapsed >= 2.0s`) set `is_truncated=True` and `STATUS_TRUNCATED_FEASIBLE` / `STATUS_TRUNCATED_INFEASIBLE` — **never claim global optimality when truncated**.
  - Objective strategies have incompatible units (`₹` vs `0–100 Index` vs `Utility Points`) and are **never averaged together**.
  - `min_specs` in `GOAL_PROFILES` currently acts as a `+10.0` utility bonus in `calculate_product_utility`, NOT a hard exclusion filter.
  - `norm_utility = min(1.0, total_utility / 400.0)` in `STRATEGY_BALANCED_VALUE` clamps at `400.0`; document/scale if expanding profiles beyond ~5 categories.

---

## 5. Critical Engineering Invariants (Do Not Violate)

1. **Zero `float` for Money**: Persist with `DecimalField(decimal_places=2)`; compute/compare in integer `paise` (`int(price * 100)`); expose `*_paise` integers in JSON APIs.
2. **Server Price Authority**: Never read or trust item prices submitted by the client.
3. **Default-Deny Compatibility**: Any pair without an explicit `Compatibility(allowed=True)` record OR verified physical spec match is rejected.
4. **Hard Gates Before Soft Scoring**: Stock `>= 1`, active `= True`, role eligibility, not in cart, compatibility, and affordability are hard binary gates.
5. **User Isolation & Auth**: Every cart/order/analytics query filters strictly by `request.user`.
6. **POST + CSRF for All Mutations**: `@require_POST` on every mutating endpoint; **Logout links in templates MUST use a `<form method="post" action="{% url 'logout' %}">{% csrf_token %}`**, never `<a href="{% url 'logout' %}">` (Django 5.2 returns 405 on GET logout).
7. **Over-Budget Draft Policy**: Permitted in cart; strictly forbidden at `checkout_confirm`.
8. **Honest Copy & Metrics**:
   - Remaining/unspent budget (`budget - cost`) must **NEVER** be labeled `"Cash Savings"` or `"Savings"` unless comparing against a prior higher baseline (like an accepted cart substitution). Use `"Remaining Budget"` / `"Budget Headroom"`.
   - Do not describe synthetic demo ratings or rule-matrix matches as official manufacturer/regulatory certification or real user feedback.
   - Do not present hardcoded static numbers as live telemetry or real database queries unless queried from ORM.

---

## 6. Environment Notes & Stage C Remediation Status (`2026-12-18`)

### 6.1 Dual-Environment SQLite & Offline Static Asset Setup
- **Active Sanctioned Environment**: `.venv\Scripts\python.exe` (`Python 3.11.9`, `Django==5.2.19`, `pandas==3.1.1`, `numpy==2.4.6`, `pillow==13.0.0`).
- **Database Isolation (`cartiq/settings.py`)**: `CARTIQ_ENV=academic` (default) uses `db.sqlite3` (`15` academic products); `CARTIQ_ENV=exhibition` uses gitignored `db_exhibition.sqlite3` (`80` products built via `manage.py prepare_exhibition_db --reset`); `CARTIQ_DB_PATH` overrides path cleanly. Both `seed_demo` and `import_catalogue` reject mixing `L1/L2` with `NV-LP01` (preventing a 95-SKU mixed DB).
- **100% Offline Frontend Assets**: Bootstrap `5.3.3` CSS/JS, Bootstrap Icons `1.11.3` (+ woff2/woff), Inter / Plus Jakarta Sans / JetBrains Mono WOFF2 fonts, and Plotly `2.35.2` live in `shop/static/shop/vendor/` and `shop/static/shop/js/vendor/`.

### 6.2 Stage C Performance & Integration Fixes (`2026-12-18`)
- **Request-Scoped Compatibility & Exact B&B Pruning**: Replaced recursive `check_compatibility()` SQL calls with bulk-loaded `RequestCompatibilityChecker` + ephemeral per-request memoization, precomputed `_CandidateEntry` utilities, primary-first category ordering, strategy-aware sorting, and sound strategy-coupled Branch-and-Bound upper bounds. Reduced 80-SKU Backtracking SQL queries from **`17,227 -> 16`** (`<= 2` per call), runtime **`6,020.69 ms -> 49.29 ms`**, and truncated 80-SKU runs **`3/8 -> 0/8`**. Live DB checks in `accept_optimization_proposal` remain untouched.
- **Exhibition Homepage Fallback (`views.py`, `home.html`)**: `home()` falls back cleanly from academic `L1..NB1` showcase SKUs to `NV-LP02..EC-AU03` when running against `db_exhibition.sqlite3`.

---

## 7. Actual Observed Test & Benchmark Results (`2026-12-18`)

See [`TEST_RESULTS.md`](TEST_RESULTS.md) for full Stage C Before-vs-After profiling tables and offline Chrome verification:
- **Tests**: `manage.py test shop.tests` (**`132 / 132 OK`** including 12 Stage D Canvas academic & exhibition tests) + `unittest exercises/phase00_filter.py` (**`22 / 22 OK`**) = **`154 / 154`** passing tests.
- **Benchmarks (`run_benchmark --expanded --expanded-catalog`)**: 5 Core (`BT 4/5`, `53` nodes, `14.78 ms` vs `GR 3/5`, `10.89 ms`), 100 BF-vs-BT (`BT 40.42 ms`, `BF 9.78 ms`, `64/100` match, `0` mismatches, `capped_category_draws: 0`), 80-SKU Catalog (`BT 5/8`, `0` truncated, `3,222` nodes, `58.89 ms` vs `GR 4/8`, `42.81 ms`, `Constraint Violations=0`).
- **Offline Browser E2E (`e2e_browser.py --offline`)**: Passed on both `--dataset academic` and `--dataset exhibition` with `MAP * ~NOTFOUND, EXCLUDE 127.0.0.1` (`0` console errors, `0` network errors, `0px` horizontal overflow across `1440px` desktop, `768px` tablet, and `390px` mobile on `/`, `/products/`, `/setup/builder/`, and `/canvas/`).

---

## 8. Frontend Design Direction

- **Quality Benchmark**: [Aurevia Skin](https://aurevia-skin.vercel.app/) — apply its layout discipline, micro-typography, generous whitespace, editorial contrast, product framing, and polish to **high-precision technology hardware** (Apple Newsroom / Nothing / Linear / NZXT aesthetic — do NOT copy skincare imagery or pastel branding).
- **Design Tokens (`shop/static/shop/css/cartiq.css`)**:
  - **Dark Theatre Surfaces**: `--bg-obsidian: #090A0D`, `--bg-graphite: #0F1116`, `--bg-graphite-card: #161920`, `--border-dark-hairline: rgba(255,255,255,0.08)`
  - **Porcelain Reading Surfaces**: `--bg-porcelain: #F8F9FA`, `--bg-porcelain-subtle: #F1F3F5`, `--bg-surface-white: #FFFFFF`, `--border-porcelain: rgba(0,0,0,0.07)`
  - **Accents**: Signal Cobalt `--color-accent: #2563EB`, Emerald `--color-success: #10B981`, Amber `--color-warning: #F59E0B`, Crimson `--color-danger: #EF4444`
  - **Typography**: `'Plus Jakarta Sans'` (display headings), `'Inter'` (UI body), `'JetBrains Mono'` (SKU tags, telemetry eyebrows, tabular INR).
- **Important Rendering Lessons from Pass 02**:
  - Keep `.reveal-on-scroll` at `opacity: 1` by default so headless CDP full-page captures and no-JS states never show blank white sections.
  - Avoid `loading="lazy"` on critical below-the-fold product images if verifying via `Page.captureScreenshot` with `captureBeyondViewport: true` (eager loading prevents blank/dark un-intersected cards).

---

## 9. Five Mandatory Design Skill Repositories

Inspect and apply active guidance (typography, spacing, accessibility, avoiding generic AI slop, browser screenshot inspection) from:
1. `https://github.com/vercel-labs/agent-skills`
2. `https://github.com/pbakaus/impeccable`
3. `https://github.com/Leonxlnx/taste-skill`
4. `https://github.com/nextlevelbuilder/ui-ux-pro-max-skill`
5. `https://github.com/anthropics/skills`

---

## 10. Instructions for Completing Remaining Passes Safely (Pre-Pass 03 -> Pass 08)

Do **not** skip passes or bundle multiple templates blindly. Follow the incremental Git-checkpointed cadence:

1. **Step 0 — Environment & Pre-Pass 03 Principal Audit Fix Sprint (`COMPLETED 2026-12-16`)**:
   - Confirmed `manage.py check`, `manage.py test shop.tests` (`98/98`), `exercises/phase00_filter.py` (`22/22`), `run_benchmark --expanded` (`100` scenarios, `0` mismatches), and headless Chrome E2E verification (`8/8` flows) execute cleanly under `.venv\Scripts\python.exe`.
   - Closed all confirmed critical/high/medium audit defects and authored `FACULTY_REQUIREMENTS_MATRIX.md` and `INNOVATION_VILLAGE_ROADMAP.md`. Start next sprint cleanly at **Pass 03**!
2. **Pass 03 — Catalogue & Product Detail Experience (`product_list.html`, `product_detail.html`)**:
   - Upgrade catalog grid, filter bar, role toggles, spec chips (`product.attributes`), product cards using photorealistic `.jpg` assets where available + crisp framed SVG schematics for remaining items (`B1`, `B2`, `B3`, `CB1`, `NB1`, `S2`, `S3`), compatibility matrix indicator, and related products on `product_detail.html`. Preserve search/category/role/sort query functionality and capture desktop+mobile CDP screenshots.
3. **Pass 04 — Smart Cart, Budget Defense & Optimizer Workspace (`cart.html`, `cart.js`)**:
   - Redesign 2-column cart workspace with live integer-paise budget gauge, item lock shields, side-by-side Before/After greedy substitution diff matrix, explainable score modal (`0.40C + 0.25P + 0.20B + 0.15R`), and collectively affordable bundles panel. Test all Fetch mutations (`add`, `update`, `remove`, `budget`, `lock`, `preview`, `accept`, `bundle/add`) live in headless browser.
4. **Pass 05 — Decision Studio & Combinatorial Setup Builder (`goal_builder.html`)**:
   - Match the homepage's editorial studio aesthetic. Support `?goal=` deep-links, budget presets, strategy objective formulas (clearly labeling `Remaining Budget` instead of `Cash Savings`), algorithm selector (`Bounded Backtracking` vs `Greedy`), locked SKU selector, search truncation badge, honest trade-off narrative, and working `"Add Synthesized Setup to Cart"` (`replace_cart` toggle).
5. **Pass 06 — Checkout, Order History, Analytics & Authentication (`checkout.html`, `checkout_success.html`, `order_list.html`, `order_detail.html`, `analytics.html`, `login.html`, `register.html`)**:
   - Align checkout review, printable invoice receipts, analytics spend charts, and login/registration pages to the Obsidian/Porcelain design tokens while keeping CAS, UUIDv4 idempotency hidden fields, CSRF forms, and error banners intact.
6. **Pass 07 — Cross-Route Polish, WCAG 2.1 AA Accessibility & Browser Verification**:
   - Audit every route at `1440×900` desktop and `390×844` mobile via Chrome DevTools Protocol: keyboard `Tab` focus rings, contrast >= 4.5:1 (check `.text-danger` on dark surfaces — prefer `#F87171` on `#161920`), zero horizontal overflow, zero console/network 404/405/500 errors, and `prefers-reduced-motion`.
7. **Pass 08 — Final Verification, Academic Docs & Release Readiness**:
   - Run full regression suite (`manage.py test shop.tests`, `exercises/phase00_filter.py`, `manage.py check`, `manage.py check --deploy`, `manage.py makemigrations --check --dry-run`, `manage.py run_benchmark`), map `TEST_MATRIX.md` T01–T37 to test names, update `PROGRESS.md`, `TEST_RESULTS.md`, `KNOWN_ISSUES.md`, `LEARNING.md`, `VIVA.md`, `README.md`. Wait for explicit student approval before merging `frontend-redesign` -> `master` or pushing remotely.

---

## 11. Academic Release Requirements (Phases 08 & 09)

- Reproducible clean setup on Windows/macOS/Linux from `requirements.txt`.
- Zero tracked `.venv`, `db.sqlite3`, `.env`, caches, or secrets.
- Synthetic/fictional catalogue disclaimer visible and accurate.
- AI assistance disclosed transparently per college academic integrity policy.
- Complete 5-minute viva demo script + code walkthrough + viva Q&A (`docs/VIVA.md` / `VIVA.md`) + student hands-on understanding check (computing `S`, tracing greedy vs backtracking, changing one compatibility rule and re-running tests).

---

## 12. Innovation Village Upgrade Roadmap (Phase 10+ Extensions)

- Complete constrained setup builder with optional user-specified locked products (`locked_product_skus` selector in `goal_builder.html`), hard minimum specifications mode (e.g. `min_ram_gb`, `min_ssd_gb`, `required_ports`) vs soft spec bonuses, and multi-primary setup support.
- Side-by-side live comparison mode (`Backtracking vs Greedy` dual-run output in Studio showing exact gap on tight budgets).
- Counterfactual explanations (*"Why was SKU X excluded?"* per item in setup search).
- Optional PostgreSQL adapter notes + prototype configurable merchant catalog JSON importer (explicitly scoped as academic prototype, not multi-tenant production SaaS).

---

## 13. Optional Machine Learning Implementation Plan (Strictly Feature-Flagged V2+)

Per `AGENTS.md` and `BLUEPRINT.md`:
1. Keep behind explicit flag `ENABLE_ML_RANKING = False` in `settings.py` (default disabled; V1 academic release must work identically with it off).
2. **Never use ML to bypass hard constraints**: compatibility, stock `>= 1`, budget `<= remaining_paise`, and duplicate exclusion ALWAYS run deterministically before and after ML ranking.
3. Model choice: Shallow interpretable `DecisionTreeClassifier` (Scikit-Learn) predicting relative preference among **already-eligible** accessories.
4. Leakage-free evaluation: Use `GroupShuffleSplit` / `GroupKFold` grouped strictly by shopping scenario/session ID *before* any feature encoding or scaling, fixed `random_state=42`.
5. Compare `precision@k` and ROC-AUC / accuracy on held-out scenario groups against the deterministic formula `S` baseline on identical test groups.
6. Safe serialization: Do **NOT** load untrusted `.pickle` / `.joblib` artifacts; export tree parameters/thresholds as safe JSON or inspectable code constants, or train reproducibly from curated repo CSV with explicit provenance notice ("Trained on synthetic labeled suitability scenarios — not real customer behavior").
7. Export human-readable decision path rules so every recommendation remains explainable in viva.

---

## 14. Features That Must Not Be Rewritten

- `shop/models.py` Monetary schema (`DecimalField` + `price_paise` integer math + `Order.idempotency_key` DB `unique=True` + `OrderItem` snapshot columns).
- `shop/services/compatibility.py` Default-Deny rule precedence (DB explicit record -> safe spec rules -> `STATUS_UNKNOWN` rejected).
- `shop/services/recommendation.py` Pandas filtering + formula $S = 0.40 C + 0.25 P + 0.20 B + 0.15 R$ + tie-breakers + collective bundle check.
- `shop/services/optimization.py` Dual greedy policies (`min_changes`, `max_savings`) + primary/locked-item protection + cart fingerprint validation.
- `shop/views.py` `checkout_confirm` Conditional CAS (`stock__gte=qty`) inside `transaction.atomic()` + `user=request.user` ownership scoping + no client price trust.
- `exercises/phase00_filter.py` Standalone pure-Python Phase 00 exercise & 22 unit tests.

---

## 15. Exact Commands for Running & Testing

```powershell
# Activate virtual environment (Windows PowerShell)
cd <path-to-CartIQ_Antigravity_Kit>
.\.venv\Scripts\Activate.ps1

# 1. Verify environment & migrations
.venv\Scripts\python.exe manage.py check
.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.venv\Scripts\python.exe manage.py migrate --check

# 2. Check security deployment warnings
.venv\Scripts\python.exe manage.py check --deploy

# 3. Seed fictional 15-SKU academic baseline (idempotent)
.venv\Scripts\python.exe manage.py seed_demo

# 4. Build isolated 80-SKU Innovation Village exhibition DB (preserves academic db.sqlite3)
.venv\Scripts\python.exe manage.py prepare_exhibition_db --reset

# 5. Run full Django test suite + Phase 00 tests (174 total) + asset validator
.venv\Scripts\python.exe manage.py test shop.tests -v 2
.venv\Scripts\python.exe exercises/phase00_filter.py -v
.venv\Scripts\python.exe manage.py validate_assets

# 6. Run optimization benchmarks (5 core + 100 BF-vs-BT + 80-SKU catalog)
.venv\Scripts\python.exe manage.py run_benchmark --expanded --expanded-catalog

# 7. Run offline headless Chromium/Chrome E2E suites (academic + exhibition)
.venv\Scripts\python.exe shop/tests/e2e_browser.py --dataset academic --offline
.venv\Scripts\python.exe shop/tests/e2e_browser.py --dataset exhibition --offline

# 8. Launch local development server (Academic vs Exhibition)
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
# Exhibition mode (one-command PowerShell launcher, never resets DBs):
.\start_exhibition.ps1
# Or manually:
$env:CARTIQ_ENV="exhibition"; .venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```
