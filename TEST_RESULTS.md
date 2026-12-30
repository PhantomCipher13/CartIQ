# CartIQ — Automated Test & Verification Report

**Execution Date**: 2026-12-30 (Stage G0 Visual Audit & Stage G1 Global Design System Checkpoint)  
**Branch**: `frontend-redesign`  
**Environment**: Windows 11, `.venv\Scripts\python.exe` (Python `3.11.9`, Django `5.2.19`, Pandas `3.1.1`, NumPy `2.4.6`, Pillow `13.0.0`, WhiteNoise `6.12.0`, Waitress `3.0.2`, Gunicorn `27.0.1`, dj-database-url `3.2.0`, psycopg `3.3.11`)  
**Total Automated Tests Passed**: **186 / 186 tests (100% Pass Rate)** (`164` Django tests + `22` Phase 00 pure-Python tests)  
**Browser End-to-End Verification**: **PASS on Stage G1 Waitress Preview (`127.0.0.1`, `/favicon.ico` `200`, `0` 404s, `44px+` floating nav targets) PLUS Both Academic (`15`-SKU) & Exhibition (`80`-SKU) Datasets in Forced `--offline` Chrome Mode (`0` Console Errors, `0` Network Errors, `0px` Horizontal Overflow)**

---

## 0G. Stage G0 Visual Audit & Stage G1 Global Design System (`2026-12-30`)

- **Stage G0 Preview Audit**: Inspected `14` full-page captures across `1440px` and `390px` plus responsive DOM metrics across `320/360/390/430/768/1440px`; identified SaaS cobalt theme divergence, clipped mobile selects/tabs, Canvas dock overlap, `~36px` node thumbnails, raw Python spec repr strings, and missing `/favicon.ico`.
- **Stage G1 Global Design System**: Applied `#F2F3F5` Porcelain dot-grid ground, `#0D0E11` Carbon obsidian surfaces, `#D71920` restrained Signal Red indicators, `2px`–`4px` rectangular radii, Dec 3 floating translucent navbar (`>= 44px` controls) with original dot-matrix `CARTIQ` mark, Carbon architectural footer, and multi-resolution `favicon.ico`/`favicon.svg`.
- **Verification**: **`164 / 164` Django + `22 / 22` Phase 00 = `186 / 186` PASS** (added `/favicon.ico` read-only preview test), `manage.py check` (`0` issues), `validate_assets` (`25 / 80` photos, `0` errors), Waitress preview (`0` HTTP `>=400` errors), offline Chromium E2E on both datasets PASS.

---

## 0F. Phase 1 Safe Public Preview & Phase 2 Containers Readiness (`2026-12-30`)

- **New Automated Coverage (`shop/tests/test_deployment_and_preview.py`, `10` tests)**:
  - Production/preview settings enforcement (`DEBUG=False`, CSPRNG/strong `DJANGO_SECRET_KEY` required, weak/default secrets rejected, HTTPS proxy header/secure cookies configured, `db.sqlite3`/`db_exhibition.sqlite3` paths refused under preview mode).
  - Read-only public preview access control (`404` on `/admin/`, `403` on `/login/`, `/register/`, `/checkout/`, `/orders/`, `/analytics/`, and DB cart mutations; `200` on `/`, `/products/`, `/canvas/`, `/setup/builder/`, synthetic `/cart/` demo, `/recommendations/`, and minimal `{"status": "ok"}` `/health/`).
  - Scrubbed snapshot generator (`prepare_preview_snapshot` copies `db_exhibition.sqlite3` via `?mode=ro` URI and purges user/cart/order/session rows) + SQLite `PRAGMA query_only = ON` engine write rejection.
  - PostgreSQL `DATABASE_URL` parsing (`dj_database_url`, TLS `ssl_require=True`, `atomic_requests=True`, `CARTIQ_REQUIRE_POSTGRES` guard) & `prepare_exhibition_db` non-SQLite rejection guard + WhiteNoise `DEBUG=False` static asset resolution.
- **Full Verified Run (`2026-12-30`)**:
  - `manage.py test shop.tests`: **`163 / 163` OK** (`129.486s`)
  - `exercises/phase00_filter.py`: **`22 / 22` OK** (`0.002s`) -> **`185 / 185` PASS**
  - `manage.py check`: `0` issues; `manage.py makemigrations --check --dry-run`: `No changes detected`
  - `scripts/start_public_preview.ps1 -NoServer`: built isolated `%TEMP%\cartiq_preview.sqlite3` (`80` active products, `0` user rows), collected WhiteNoise `staticfiles/`, ran `manage.py check --deploy --fail-level ERROR` (`security.W021` preload warning only — intentional so `trycloudflare.com` / localhost is not HSTS-preloaded).
  - `CARTIQ_ENV=exhibition manage.py validate_assets`: `Structural Status: PASS` (`25 / 80` photos, `55 / 80` SVG placeholders, `0` warnings/errors/duplicates).
  - Offline Chromium Verification (`Waitress 127.0.0.1` preview + Exhibition offline E2E + Academic offline E2E): **ALL PASS**, `0` JS errors, `0` failed network loads, `0px` horizontal overflow across `1440px`, `768px`, `430px`, `390px`, `360px`, `320px`.
  - Both original SQLite DBs verified byte-for-byte untouched after all runs (`db.sqlite3`: `266,240` bytes; `db_exhibition.sqlite3`: `446,464` bytes).

---

## 0E. Stage F3-B02 Creator & Campus Laptops + TB4 Docks Summary (`2026-12-29`)

- **Authorization Gate Executed**: Following visual approval of `F3-B01` (`9/10`), completed Batch `F3-B02` (`9` SKUs: `FG-LP05`, `AT-LP01`, `AT-LP02`, `AT-LP03`, `AT-LP04`, `PL-LP01`, `PL-LP02`, `AT-HB01`, `AT-HB03`); remaining batches `F3-B03`..`F3-B08` (`55` SKUs) remain strictly `queued_awaiting_batch_approval`.
- **Master & Derivative Assets (`100%` Verified via `manage.py validate_assets`)**:
  - `assets/masters/<SKU>/master.png` (`1152x864` native 4:3 PNG — never upscaled) + `prompt_provenance.json`
  - `shop/static/shop/img/catalog/<SKU>/`: `card.webp` (`960x720`, `24.52–34.15 KB`), `thumb.webp` (`480x480` square studio-padded, `9.3–12.02 KB`), `hero.webp` (`1152x864` native, `32.72–43.93 KB`)
  - Contact sheet: `docs/stage_f3_b02_contact_sheet.png` (`1,230.4 KB`)
- **`validate_assets` CLI Output**:
  - `CARTIQ_ENV=exhibition`: `Structural Status: PASS` (`25 / 80` (`31.2%`) photographed = `8` F2 Pilot + `8` F3-B01 + `9` F3-B02, `55 / 80` SVG placeholders, `0` warnings, `0` errors, `0` duplicate hashes, `0` broken references; `--strict` fails honestly while `55` SVGs remain).
  - `CARTIQ_ENV=academic`: `Structural Status: PASS` (`5 / 15` (`33.3%`) photographed, `10 / 15` SVG placeholders, `0` warnings, `0` errors).
- **Automated & Browser Suites**: **`153 / 153` Django tests (`86.006s`) + `22 / 22` Phase 00 tests = `175 / 175` PASS**, `manage.py check` (`0` issues), `makemigrations --check` (`No changes detected`), offline Chromium E2E PASS (`7f_stage_f3_b02_imagery_all_9_skus: PASS`, desktop `1440px` + mobile `390px` captures inspected).

---

## 0D. Stage F3-B01 Core & Gaming Laptops I Photography Summary (`2026-12-28`)

- **Authorization Gate Executed**: Following visual approval of the Stage F2 Pilot contact sheet, executed ONLY Batch `F3-B01` (`8` SKUs: `NV-LP01`, `NV-LP03`, `NV-LP04`, `NV-LP05`, `FG-LP01`, `FG-LP02`, `FG-LP03`, `FG-LP04`); remaining batches `F3-B02`..`F3-B08` (`64` SKUs) remain strictly `queued_awaiting_batch_approval`.
- **Master & Derivative Assets (`100%` Verified via `manage.py validate_assets`)**:
  - `assets/masters/<SKU>/master.png` (`1152x864` native 4:3 PNG — never upscaled) + `prompt_provenance.json`
  - `shop/static/shop/img/catalog/<SKU>/`: `card.webp` (`960x720`, `25.09–47.95 KB`), `thumb.webp` (`480x480` square studio-padded, `9.51–13.97 KB`), `hero.webp` (`1152x864` native, `33.69–64.64 KB`)
  - Contact sheet: `docs/stage_f3_b01_contact_sheet.png` (`1,016.7 KB`)
- **`validate_assets` CLI Output**:
  - `CARTIQ_ENV=exhibition`: `Structural Status: PASS` (`16 / 80` (`20.0%`) photographed = `8` F2 Pilot + `8` F3-B01, `64 / 80` SVG placeholders, `0` warnings, `0` errors, `0` duplicate hashes, `0` broken references; `--strict` fails honestly while `64` SVGs remain).
  - `CARTIQ_ENV=academic`: `Structural Status: PASS` (`5 / 15` (`33.3%`) photographed, `10 / 15` SVG placeholders, `0` warnings, `0` errors).
- **Automated & Browser Suites**: **`153 / 153` Django tests (`96.763s`) + `22 / 22` Phase 00 tests (`0.001s`) = `175 / 175` PASS**, `manage.py check` (`0` issues), `makemigrations --check` (`No changes detected`), offline Chromium E2E PASS (`7e_stage_f3_b01_imagery_all_8_skus: PASS`, desktop `1440px` + mobile `390px` captures inspected).

---

## 0C. Stage F2 Pilot Product Photography Summary (`2026-12-23`)

- **Nano Banana Pilot Generations**: Exact **`8` primary studio masters** generated cleanly (`100%` first-accepted-render match across all `8` brands & all `7` categories, zero repeated regeneration waste): `NV-LP02`, `PL-MS02`, `FG-MS02`, `TR-BG04`, `GL-HB01`, `AT-ST02`, `VL-AC03`, `EC-AU03`.
- **Master & Derivative Assets (`100%` Verified via `manage.py validate_assets`)**:
  - `assets/masters/<SKU>/master.png` (`1152x864` native 4:3 PNG actual — originally aspirated to `1600x1200`, never artificially upscaled) + `prompt_provenance.json`
  - `shop/static/shop/img/catalog/<SKU>/`: `card.webp` (`960x720`, `21.7–44.0 KB`), `thumb.webp` (`480x480`, `4.4–14.5 KB`), `hero.webp` (`1152x864` native, `42.5–92.2 KB`)
  - Contact sheet: `docs/stage_f2_pilot_contact_sheet.png` (`692.4 KB`)
  - Controlled Batch Plan: `docs/STAGE_F3_BATCH_PLAN.md` + `manifest.json` (`8` batches of `8–10` products = `72` queued SKUs awaiting pilot approval)
- **`validate_assets` Output**:
  - `CARTIQ_ENV=exhibition`: `Structural Status: PASS` (`8 / 80` (`10.0%`) photographed, `72 / 80` SVG placeholders, `0` warnings, `0` errors, `0` duplicates, `0` broken references; `--strict` cleanly fails while `72` SVG remain).
  - `CARTIQ_ENV=academic`: `Structural Status: PASS` (`5 / 15` (`33.3%`) photographed, `10 / 15` SVG placeholders, `0` warnings, `0` errors).
- **Offline Chromium E2E (`e2e_browser.py --offline`)**: `174 / 174` automated tests (`152` Django `101.938s` + `22` Phase 00 `0.001s`) + `7d_stage_f2_pilot_imagery_all_8_skus: PASS` (`card.webp` >= `600px`, `hero.webp` >= `800px`, Canvas & Smart Bag `thumb.webp` >= `256px` across `1440px` desktop & `390px` mobile).

---

## 0B. Stage F1 Verification Summary (`2026-12-23`)

- **Stage F1 Asset Pipeline Tests (`shop/tests/test_stage_f1_asset_pipeline.py`)**: **4 / 4 PASS** covering 95-SKU `manifest.json` integrity + 8-pilot-SKU coverage across all 8 brands & 7 categories, zero-edit drop-in `catalog/<SKU>/` variant (`card`, `thumb`, `hero`, `gallery/*.webp`) resolution, structural vs strict validation (zero false credit for SVGs), and duplicate SHA-256 / undersized / corrupt binary / unknown SKU detection.
- **`validate_assets` CLI Runs**:
  - `CARTIQ_ENV=exhibition`: **Structural `PASS`** (`0` errors, `0` warnings, `0` duplicate hashes, `0` broken refs; **`0 / 80` (`0.0%`) photographed**, `80 / 80` typed SVG placeholders; `--strict` cleanly fails until studio assets exist).
  - `CARTIQ_ENV=academic`: **Structural `PASS`** (`0` errors, `0` warnings, `0` duplicate hashes, `0` broken refs; **`5 / 15` (`33.3%`) photographed** (`L1`, `L2`, `M2`, `H1`, `S1`), `10 / 15` typed SVG placeholders).
- **Full Django Suite (`.venv\Scripts\python.exe manage.py test shop.tests`)**: **`152 / 152` OK** (`88.512s`).
- **Pure-Python Phase 00 Suite (`.venv\Scripts\python.exe exercises/phase00_filter.py`)**: **`22 / 22` OK** (`0.001s`).

---

## 0A. Stage E & Stage E0 Verification Summary (`2026-12-23`)

- **Stage E Suites (`test_stage_e_e0.py` [5] + `test_stage_e_smart_bag_studio.py` [4])**: **9 / 9 PASS** covering E0 omitted-vs-explicit null budget clear confirmation, locked cart item conflict (`409`) preservation, exact paise (`5000050`), Canvas engineering jargon disclosure, atomic `/cart/swap/` Smart Swap + stale fingerprint `409` + user scoping, `/setup/builder/compare/` Three-Strategy comparison, locked preservation across all 3 tiers, and `/cart/overlay/` guest vs authenticated summaries.
- **Stage E0 Stabilization Suite (`shop/tests/test_stage_e0_stabilization.py`)**: **7 / 7 PASS** covering `ShopLoginView` `DEBUG`-gated & environment-aware hints (never displaying `password123` or fixed credentials when `DEBUG=False`), registration / invalid login / `405` GET logout / `POST` logout / session isolation, `recover_demo_accounts --confirm` preservation of orders & products, Undo/Redo button sync + stale/abort guards in `canvas.js`, all `80` exhibition products (`8` brands, `7` categories) across pagination/filters/search/details/Canvas bootstrap, and canonical SKU imagery consistency across every surface with verified on-disk static files (`0` unrelated photo assignments).
- **Full Django Suite (`.venv\Scripts\python.exe manage.py test shop.tests`)**: **`148 / 148` OK** (`92.191s`).
- **Pure-Python Phase 00 Suite (`.venv\Scripts\python.exe exercises/phase00_filter.py`)**: **`22 / 22` OK** (`0.002s`).
- **Sanitized Headless Chrome E2E (`e2e_browser.py --offline`)**:
  - `--dataset academic --offline`: **PASS** — login env hint check, anonymous Canvas + optimize preview, registration/login, cart optimizer, Decision Studio (`19.6 ms` canvas eval, `25.6 ms` canvas opt, `23.1 ms` studio compare, `27.2 ms` cart overlay), Canvas Undo/Redo button state check, Smart Bag/Studio/Overlay mobile UX, `0px` horizontal overflow across `768/430/390/360/320px`.
  - `--dataset exhibition --offline`: **PASS** — booth login hints (`exhibition_coder`), 80-SKU filters, 3-Strategy Studio (`max_savings: ₹39,490`, `balanced_value: ₹44,585`, `max_suitability: ₹90,577`), `15.6 ms` canvas eval, `24.1 ms` canvas opt, `34.9 ms` studio compare, `55.7 ms` cart overlay, `0px` overflow across all 5 widths, `console_errors: []`, `network_errors: []`.
- **Database Integrity & Deploy Checks**: Live `db.sqlite3` (`15` products, `0` users, `0` orders) and `db_exhibition.sqlite3` (`80` products, `3` users, `1` order) verified untouched (`start_exhibition.ps1 -NoServer` exit `0`); `makemigrations --check --dry-run` reports `No changes detected`; `manage.py check` reports `0` issues.

---

## 0. Stage D Verification Summary (CartIQ Canvas V1)

- **New Canvas Suite (`shop/tests/test_stage_d_canvas.py`)**: **12 / 12 PASS** covering anonymous non-mutation, per-user cart snapshot isolation, all 5 integer-paise budget states + client-price rejection, Default-Deny `unknown` vs explicit `incompatible` vs `compatible`, missing goal essentials, optimization previews across all 4 goals & 3 strategies (plus greedy), lock preservation + diff classification, `proven_infeasible` vs `truncated_*`, stale `cart_fingerprint` & price shift `409` rollbacks, stock drop / incompatible `replace_cart=True` rollback, `32 KB` / `20`-item / `6,000`-node anonymous workload caps, **`4`-query bounded evaluation (`assertNumQueries(4)`)**, and all **5** 80-SKU Exhibition presets.
- **Full Django Suite (`.venv\Scripts\python.exe manage.py test shop.tests`)**: **`132 / 132` OK** (`76.370s`).
- **Pure-Python Phase 00 Suite (`.venv\Scripts\python.exe exercises/phase00_filter.py`)**: **`22 / 22` OK** (`0.001s`).
- **Sanitized Headless Chrome E2E (`e2e_browser.py --offline`)**:
  - `--dataset exhibition --offline`: **PASS** (incl. anonymous Canvas Default-Deny + SVG edges + keyboard inspector + optimization preview, login kiosk isolation check, Undo/Redo, Apply Setup to Cart `#cart-badge == 2`, inline Reset, Tablet `768px` `0px` overflow, Mobile `390px` `0px` overflow on `/`, `/products/`, `/setup/builder/`, `/canvas/`).
  - `--dataset academic --offline`: **PASS** (`0` console errors, `0` network errors, `0px` overflow across desktop/tablet/mobile).
- **Stage C Baseline Retest (`run_benchmark --expanded --expanded-catalog`)**: `5 / 5` core scenarios (`BT 4/5`, `GR 3/5`), `100 / 100` BF-vs-BT seeded scenarios (`0` mismatches, `0` truncated), `8 / 8` 80-SKU scenarios (`BT 5/8`, `0` truncated, `3,222` nodes in `58.89 ms`, `Constraint Violations = 0`).

---

## 1. Stage C Before-vs-After Performance & SQL Query Profiling

Measured using Django `connection.execute_wrapper` (exact uncapped SQL count) on commit `0b5d8f2` (**Before**) vs Stage C **After** (with zero timeout or constraint relaxation; `node_limit=10,000`, `timeout_seconds=2.0` unchanged):

| Suite / Scenario | Metric | Before (`0b5d8f2`) | After (Stage C) | Change / Result |
|---|---|---|---|---|
| **5 Core Scenarios (15-SKU DB)** | SQL Queries | `645` | `20` | **-96.9%** (`2` queries/solver run) |
| | Compat Decision Calls | `627` | `82` | **-86.9%** |
| | BT Nodes / Runtime | `674` / `283.77 ms` | `53` / `12.21 ms` | **-92.1% nodes / 23.2x faster** |
| **100 BF-vs-BT Seeded (`1000..1099`)** | SQL Queries | `4,148` | `2` | **-99.95%** (`0` queries per solver call) |
| | Compat Decision Calls | `4,147` | `24` | **-99.4%** (`capped_category_draws=0`) |
| | BT Runtime / Nodes | `232.25 ms` / `824` | `28.08 ms` / `471` | **8.3x faster / 0 mismatches** |
| | BF Reference Runtime | `1,533.22 ms` | `7.46 ms` | **205.5x faster** (`64/100` match) |
| **80-SKU Expanded Catalog (8 Scenarios)** | BT Total SQL Queries | `17,227` | `16` | **-99.91%** (`2` queries/scenario) |
| | BT Total Compat Evals | `17,216` | `2,264` *(lazy memoized)* | **~7.6x fewer checks** |
| | BT Truncated Scenarios | **`3 / 8`** | **`0 / 8`** | **All 8 reach Exact Optimal / Proven Infeasible** |
| | BT Total Nodes / Time | `15,414` / `6,020.69 ms` | `3,222` / `49.29 ms` | **-79.1% nodes / 122.1x faster** |
| | Constraint Violations | `0` | `0` | **100% compliant** |

---

## 2. Test & Verification Summary

| Suite / Check | Scope / Target | Total / Volume | Passed / Status | Duration | Notes |
|---|---|---|---|---|---|
| **Django Unit, Security, Adversarial, Ecosystem & Stage C Tests** | `.venv\Scripts\python.exe manage.py test shop.tests -v 2` | **120** tests (11 modules) | **120 / 120 OK** | — | Adds 9 Stage C tests in `test_stage_c_performance.py` (`1,024`-pair parity, no stale cache, `assertNumQueries(2)` across 4×3 matrix, 5-item BF checks, truncation, exhibition DB isolation, homepage showcase fallback) |
| **Phase 00 Pure-Python Suite** | `.venv\Scripts\python.exe -m unittest exercises/phase00_filter.py -v` | **22** tests | **22 / 22 OK** | `0.001s` | Zero Django/Pandas dependencies |
| **Core Benchmark Suite (15-SKU)** | `.venv\Scripts\python.exe manage.py run_benchmark` | 5 scenarios | **BT 4/5 (80.0%)**, **GR 3/5 (60.0%)** | `12.21 ms` (BT) | Scenario 2 greedy failure reproduced; 53 total BT nodes |
| **Expanded Seeded BF Comparison** | `.venv\Scripts\python.exe manage.py run_benchmark --expanded --scenarios 100` | 100 seeded (`1000..1099`) | **64/100 exact matches, 36/100 infeas., 0 mismatches** | `28.08 ms` (BT) vs `7.46 ms` (BF) | `capped_category_draws: 0`; Greedy failed `5`, suboptimal `17` |
| **80-Product Expanded Catalog Benchmark** | `.venv\Scripts\python.exe manage.py run_benchmark --expanded --expanded-catalog` | 8 goal/edge scenarios | **BT 5/8 (truncated=0), GR 4/8, 0 violations** | `49.29 ms` (BT) vs `34.13 ms` (GR) | Tested cleanly without modifying 15-SKU `db.sqlite3` |
| **Exhibition DB Builder & Isolation** | `manage.py prepare_exhibition_db --reset` | `db_exhibition.sqlite3` | **7 cats, 80 SKUs, 992 compat, 128 rules, 3 demo users, 1 order** | — | Refuses `db.sqlite3`; `seed_demo` / `import_catalogue` block mixed 95-SKU state |
| **Django System & Deploy Checks** | `manage.py check` & `DJANGO_DEBUG=False manage.py check --deploy` | Full project | `0` dev issues / only `W021` (`HSTS_PRELOAD=False`) | — | `W004, W008, W012, W016, W018` resolved when `DEBUG=False` |
| **Migrations Check** | `makemigrations --check --dry-run` & `migrate --check` | `shop.0001..0004` | **No changes / 0 pending** | — | Schema untouched since Stage A (`0004`) |
| **Offline Headless Chrome E2E (Academic & Exhibition)** | `e2e_browser.py --dataset academic --offline` & `--dataset exhibition --offline` | All flows (`1440x900` + `390x844`, `MAP * ~NOTFOUND`) | **BOTH PASS (`0px` overflow)** | — | Local vendored Bootstrap/Icons/Fonts/Plotly loaded cleanly with internet disabled; `console_errors: []`, `network_errors: []` |

---

## 3. 80-Product Expanded Catalog Benchmark Details (After Stage C)

Command: `.venv\Scripts\python.exe manage.py run_benchmark --expanded --expanded-catalog`

```text
Scenario Name                                | Alg | Status              | Cost (₹) | Nodes  | Time(ms)
------------------------------------------------------------------------------------------------------
Expanded Coding Exact Minimum (₹37,099)      | BT  | exact_optimal       | 37099    | 8      | 5.46
                                             | GR  | greedy_feasible     | 37099    | 91     | 4.7
------------------------------------------------------------------------------------------------------
Expanded Coding 1 Paise Below Min (₹37,098.9 | BT  | proven_infeasible   | 0        | 1      | 4.23
                                             | GR  | greedy_failure      | 36500    | 31     | 4.38
------------------------------------------------------------------------------------------------------
Expanded Home Office Tight Squeeze (NV-LP01  | BT  | exact_optimal       | 61298    | 10     | 4.66
                                             | GR  | greedy_failure      | 61190    | 28     | 4.47
------------------------------------------------------------------------------------------------------
Expanded Gaming Balanced (₹1,25,000)         | BT  | exact_optimal       | 45085    | 1387   | 11.23
                                             | GR  | greedy_feasible     | 42894    | 91     | 4.47
------------------------------------------------------------------------------------------------------
Expanded Photo Locked TB4 Drive (AT-ST02)    | BT  | exact_optimal       | 109576   | 251    | 5.59
                                             | GR  | greedy_feasible     | 109787   | 78     | 4.29
------------------------------------------------------------------------------------------------------
Expanded Coding Unconstrained Search (80 Pro | BT  | exact_optimal       | 43694    | 1564   | 11.01
                                             | GR  | greedy_feasible     | 42494    | 91     | 5.26
------------------------------------------------------------------------------------------------------
Expanded Gaming Out-of-Stock Locked (FG-LP05 | BT  | proven_infeasible   | 0        | 0      | 2.75
                                             | GR  | proven_infeasible   | 0        | 0      | 2.47
------------------------------------------------------------------------------------------------------
Expanded Impossible Budget (₹25,000)         | BT  | proven_infeasible   | 0        | 1      | 4.36
                                             | GR  | greedy_failure      | 0        | 17     | 4.09
------------------------------------------------------------------------------------------------------
Summary: BT feasible=5/8 (truncated=0, nodes=3222, ms=49.29) | GR feasible=4/8 (nodes=427, ms=34.13) | Constraint Violations=0
• balanced_value   [0-100 Balanced Index]: BT avg=83.58 (n=2) | GR avg=82.81 (n=2)
• max_savings      [INR Remaining Budget (₹)]: BT avg=0.17 (n=1) | GR avg=0.17 (n=1)
• max_suitability  [Utility Points]: BT avg=352.3 (n=2) | GR avg=363.8 (n=1)
```
