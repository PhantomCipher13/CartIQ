# CartIQ — Ready-to-Use Gemini Continuation Prompts

> **Stage Update (`2026-12-24`)**: Stages **C**, **D** (Canvas V1), **E/E0** (Smart Bag + 3-Strategy Decision Studio + Auth/Imagery Stabilization), and **F1/F2** (Asset Pipeline + 8-SKU Pilot) are now **COMPLETE**.  
> **Active Execution Order**: Follow [`docs/STAGE_F3_BATCH_PLAN.md`](docs/STAGE_F3_BATCH_PLAN.md) (remaining `72` SKU photos **after** pilot contact sheet approval) and [`docs/VISUAL_REDESIGN_BACKLOG.md`](docs/VISUAL_REDESIGN_BACKLOG.md) (`Stage G1–G4` Canvas, Smart Bag & Dec 3 PDF visual redesign). The legacy Pass 03–06 drafts below are retained only as historical context.

---

## Prompt 0 — Pre-Pass 03 Defect Remediation & Verification Sprint (`COMPLETED 2026-12-16`)

```text
Act as a principal software engineer, Django security specialist, and applied optimization engineer.

Read AGENTS.md, GEMINI_HANDOVER.md (especially Section 6), PROGRESS.md, and BLUEPRINT.md before changing anything.

### 0. Environment Gate First
Verify that the local virtual environment works and Windows Application Control no longer blocks pandas:
- `.venv\Scripts\python.exe manage.py check`
- `.venv\Scripts\python.exe manage.py test shop.tests`
- `.venv\Scripts\python.exe -m unittest exercises/phase00_filter.py -v`
If `manage.py check` fails, stop immediately and report the exact traceback.

### 1. Propose Compact Plan & Wait for Approval
Review every confirmed defect listed in GEMINI_HANDOVER.md Section 6.2 and propose a compact remediation plan grouped cleanly across:
1. Frontend/API Integration & JavaScript (`goal_builder.html`, `views.py`, `cart.js`, `base.html`, `home.html`, `product_list.html`, `product_detail.html`, `cart.html`, `models.py`)
2. Checkout & Bundle Security (`cart_add_bundle` pre-deletion transaction rollback bug, `qty >= 1` + bool validation, `replace_cart=True` budget sync, `checkout_confirm` user-scoped idempotency & post-atomic session cleanup)
3. Optimization & Compatibility Logic (`advanced_optimization.py` locked-product JSON serialization + validation + `_solve_greedy` locked accessory compat + SKU tie-break; `compatibility.py` safe numeric parsing; `optimization.py` / `recommendation.py` multi-primary safety & compatibility re-check on proposal acceptance)
4. Expanded 100+ Scenario Benchmarks (`benchmarks.py` + `manage.py run_benchmark --expanded`) & Regression Tests (`test_adversarial_verification.py`, `test_views.py`, `test_checkout_and_analytics.py` including `enforce_csrf_checks=True` test).

Wait for my explicit approval before editing code.

### 2. Requirements After Approval
- Implement ONLY the confirmed defect fixes cleanly without altering the core V1 algorithms or changing visual direction.
- Rename "Cash Savings" in `goal_builder.html` to "Remaining Budget" so unspent budget is never mislabeled as savings.
- Keep `run_benchmark_suite()` backward-compatible (5 scenarios) while adding `run_expanded_benchmark_suite()` (--expanded flag) with 100+ reproducible seeded scenarios compared against `_solve_brute_force_reference`.
- Re-run all tests (`manage.py test shop.tests`, `exercises/phase00_filter.py`, `manage.py run_benchmark`, `manage.py run_benchmark --expanded`, `manage.py check`, `manage.py check --deploy`, `manage.py makemigrations --check --dry-run`) and verify key user journeys in headless Chromium (add to cart logged-in vs logged-out, goal builder `?goal=gaming` optimize + add bundle, footer POST logout, product filter category+role+search).
- Commit cleanly to `frontend-redesign` (preserve `master` and `v1.0-academic`, do not push).
```

---

## Prompt 1 — Frontend Pass 03: Catalogue & Product Detail Experience

```text
Continue from `frontend-redesign` after the Pre-Pass 03 defect fixes are committed and verified green.

Act as a senior UI/UX designer, creative director, Django frontend engineer, and accessibility specialist.
Our visual benchmark remains Aurevia Skin (https://aurevia-skin.vercel.app/), adapted for precision hardware commerce.
Load and actively apply design, accessibility, and browser-inspection guidance from all 5 mandatory repositories:
- https://github.com/vercel-labs/agent-skills
- https://github.com/pbakaus/impeccable
- https://github.com/Leonxlnx/taste-skill
- https://github.com/nextlevelbuilder/ui-ux-pro-max-skill
- https://github.com/anthropics/skills

Read AGENTS.md, GEMINI_HANDOVER.md, `shop/static/shop/css/cartiq.css`, `shop/templates/shop/product_list.html`, `shop/templates/shop/product_detail.html`, and `shop/views.py`.

### Scope: Pass 03 ONLY (`product_list.html`, `product_detail.html`, supporting view context & `cartiq.css`)
First propose a compact plan and wait for my approval.

Goals:
1. Elevate `/products/` (`product_list.html`):
   - Porcelain & Titanium architectural grid cards matching Pass 02 styling.
   - Use our local studio hardware `.jpg` assets where available (L1, L2, H1/H2, M2, S1) and cleanly framed vector `.svg` schematics on matching dark/porcelain mats for the remaining SKUs (do NOT show duplicate mismatched hub photos for chargers/bags!).
   - Interactive search, category pills, role toggle (`Primary` vs `Accessory`), price/rating sort, working cleanly in any combination (using `selected_category.slug` cleanly, never broken `&` query strings).
   - Spec chips reading real `product.attributes` cleanly (no raw Python list brackets).
2. Elevate `/products/<slug>/` (`product_detail.html`):
   - 2-column architectural showcase layout with crisp media framing, synthetic demo rating label (do not label synthetic rating as physical certification), honest stock badge, formatted INR price (`product.formatted_price`), and interactive quantity + Add-to-Cart button.
   - Structured specification matrix table from `product.attributes`.
   - Rule-verified compatibility explorer panel (querying explicit `Compatibility` records in `product_detail` view so shoppers immediately see which laptops/accessories are explicitly paired or incompatible under Default-Deny!).
3. Strict Preservation:
   - Keep zero external tracking, zero frontend frameworks, zero homepage changes, accessible focus rings, and keyboard support.
4. Verification:
   - Run full Django + Phase 00 test suite, `manage.py check`, and capture real `1440x900` desktop + `390x844` mobile screenshots of `/products/` and `/products/novabook-pro-156-usb-c-l1/` via headless Chrome/CDP before reporting completion.
   - Commit locally to `frontend-redesign` and stop for review.
```

---

## Prompt 2 — Frontend Pass 04: Smart Cart, Budget Defense & Optimizer Workspace

```text
Continue from `frontend-redesign` after Pass 03 is committed and reviewed.
Apply the 5 mandatory design skill repositories (vercel-labs/agent-skills, pbakaus/impeccable, Leonxlnx/taste-skill, nextlevelbuilder/ui-ux-pro-max-skill, anthropics/skills) and benchmark quality against Aurevia Skin adapted for hardware commerce.

Read AGENTS.md, GEMINI_HANDOVER.md, `shop/templates/shop/cart.html`, `shop/static/shop/js/cart.js`, `shop/services/optimization.py`, `shop/services/recommendation.py`, and `shop/views.py`.

### Scope: Pass 04 ONLY (`cart.html`, `cart.js`, `cartiq.css`)
First propose a compact plan and wait for approval.

Goals:
1. Redesign `/cart/` into a cohesive high-clarity hardware decision workspace:
   - Configured items table with primary-device shield badge, customer lock toggle button (`aria-pressed`), live quantity controls, and formatted INR pricing.
   - Sticky Budget Defense panel: integer-paise budget setter, progressive 3-zone utilization bar (`.progress-safe`, `.progress-caution`, `.progress-danger`), clear over-budget draft banner explaining why checkout is gated.
   - Greedy Cart Optimizer panel (`Min Changes` vs `Max Savings` strategy selector) with honest label ("Greedy heuristic — not guaranteed global optimum"), loading state, and side-by-side Before / After substitution diff table showing actual cash savings (original - proposed).
   - Explainable Recommendations shelf (`S = 0.40C + 0.25P + 0.20B + 0.15R`) with interactive Score Breakdown modal (`C`, `P`, `B`, `R`) and gated-out alternative count summary.
   - Collectively Affordable Bundles shelf (Budget / Balanced / Pro Performance) with one-click atomic Add Entire Bundle action.
2. Functional Integrity:
   - Verify all Fetch mutations (`cart/add/`, `cart/update/`, `cart/remove/`, `cart/budget/`, `cart/lock/`, `cart/optimize/preview/`, `cart/optimize/accept/`, `cart/bundle/add/`) work without `NaN`, `₹null`, `₹undefined`, comma-parse bugs, or broken lock/quantity states.
   - Do NOT alter Greedy optimization logic or formula `S` calculations.
3. Verification:
   - Run full test suite + `manage.py check`, test authenticated cart + optimizer flow in headless browser, capture desktop (`1440x900`) and mobile (`390x844`) screenshots (including Over-Budget Preview state), commit locally to `frontend-redesign`, and stop for review.
```

---

## Prompt 3 — Frontend Pass 05: Decision Studio & Combinatorial Setup Builder

```text
Continue from `frontend-redesign` after Pass 04 is committed and reviewed.
Apply the 5 mandatory design skill repositories and maintain visual continuity with the Pass 01-04 Obsidian/Porcelain system.

Read AGENTS.md, GEMINI_HANDOVER.md, `shop/templates/shop/goal_builder.html`, `shop/services/advanced_optimization.py`, and `shop/views.py`.

### Scope: Pass 05 ONLY (`goal_builder.html`, `cartiq.css`, optional small view context additions in `goal_builder_view`)
First propose a compact plan and wait for approval.

Goals:
1. Redesign `/setup/builder/` to match the editorial "Decision Studio" promise on the homepage:
   - Interactive visual Goal Cards (`coding`, `gaming`, `home_office`, `photography`) honoring `?goal=` query parameters seamlessly.
   - Clean Budget Ceiling control with quick presets and integer-paise precision badge.
   - Mathematical Strategy cards (`Balanced Value`, `Max Savings` = Cost Minimization, `Max Suitability` = Performance Utility) displaying clear objective assumptions.
   - Algorithm selector (`Bounded Branch-and-Bound Backtracking` vs `Greedy Baseline`) plus optional SKU lock selector (`locked_product_skus`) populated cleanly from active catalog products.
   - Results panel with exact status differentiation (`EXACT OPTIMAL`, `TRUNCATED FEASIBLE` with honest warning that global optimality is not guaranteed, `TRUNCATED INFEASIBLE`, `PROVEN INFEASIBLE`, `GREEDY FAILURE`), telemetry strip (`Total Cost`, `Remaining Budget` — NEVER call unspent budget "Cash Savings"!, `Nodes Explored`, `Runtime ms`), itemized hardware table, explainability narrative, and working `Add Synthesized Setup to Cart` (`replace_cart` switch).
2. Verification:
   - Run all Django + Phase 00 tests + `manage.py run_benchmark --expanded`.
   - Test in headless browser: open `/setup/builder/?goal=home_office`, test Scenario 2 (`₹52,500`) under Greedy (shows `GREEDY FAILURE`) vs Backtracking (finds feasible setup), capture desktop+mobile screenshots, commit locally to `frontend-redesign`, and stop for review.
```

---

## Prompt 4 — Frontend Pass 06: Checkout, Order Receipts, Spend Analytics & Auth

```text
Continue from `frontend-redesign` after Pass 05 is committed and reviewed.
Apply the 5 mandatory design skill repositories and maintain visual continuity across the entire application.

Read AGENTS.md, GEMINI_HANDOVER.md, `shop/templates/shop/checkout.html`, `checkout_success.html`, `order_list.html`, `order_detail.html`, `analytics.html`, `login.html`, `register.html`, and `shop/services/analytics.py`.

### Scope: Pass 06 ONLY (Checkout, Order History, Analytics & Auth templates + `cartiq.css`)
First propose a compact plan and wait for approval.

Goals:
1. Upgrade Checkout (`checkout.html`) & Confirmation (`checkout_success.html`):
   - Clear editorial invoice review layout, simulated/COD payment radio cards, prominent over-budget / low-stock warning banners, visible CAS + UUIDv4 idempotency guarantee panel, preserving `idempotency_token` hidden field and `btn-place-order` single-submit guard.
2. Upgrade Orders (`order_list.html`, `order_detail.html`):
   - Clean tabular receipts, print-friendly stylesheet rules on `order_detail.html`, frozen snapshot clarity badge.
3. Upgrade Spend Analytics (`analytics.html`):
   - Polished Obsidian header + Porcelain KPI grid: `Active Cart Total`, `Budget Margin`, `Potential Savings` (draft optimizer), `Actual Realized Savings` (confirmed orders), responsive accessible CSS spend bars (percentage widths clamped <= 100%), and `S = 0.40C + 0.25P + 0.20B + 0.15R` breakdown card.
4. Upgrade Auth (`login.html`, `register.html`):
   - Dual-surface luxury auth cards with crisp validation feedback, accessible `aria-describedby` links, and evaluator demo credentials card clearly labeled as academic demo data.
5. Verification:
   - Run all Django + Phase 00 tests + `manage.py check`, test full E2E user journey (login -> checkout -> order receipt -> analytics) in headless Chrome with desktop & mobile screenshots, commit locally to `frontend-redesign`, and stop for review.
```

---

## Prompt 5 — Frontend Pass 07: Accessibility (WCAG 2.1 AA), Motion & Cross-Viewport QA

```text
Continue from `frontend-redesign` after Pass 06 is committed and reviewed.
Read AGENTS.md, GEMINI_HANDOVER.md, and DESIGN_SYSTEM.md.

### Scope: Pass 07 ONLY (Cross-route polish, contrast fixes, keyboard & mobile QA)
First propose a compact plan and wait for approval.

Goals:
1. Run an automated + manual headless browser audit across EVERY route (`/`, `/products/`, `/products/<slug>/`, `/setup/builder/`, `/cart/`, `/checkout/`, `/orders/`, `/orders/<id>/`, `/analytics/`, `/login/`, `/register/`) at:
   - Desktop: `1440 x 900`
   - Tablet: `768 x 1024`
   - Mobile: `390 x 844`
2. Fix confirmed accessibility & UI defects:
   - Ensure text contrast >= 4.5:1 everywhere (audit `.text-danger` / `.text-secondary` on Obsidian `#090A0D` & `#161920` dark cards — upgrade dark-mode semantic error text to `#F87171` and secondary text to `#D1D5DB`/`#9CA3AF` where needed!).
   - Verify keyboard `Tab` order, visible `:focus-visible` outlines, Skip-to-Content link, ARIA live regions, modal Escape-close, and zero horizontal scrollbars (`scrollWidth <= innerWidth`) on mobile `390px`.
   - Verify `@media (prefers-reduced-motion: reduce)` disables animations/transitions.
   - Verify ZERO console errors and ZERO HTTP 404/405/500 responses across all visited routes and Fetch actions.
3. Verification:
   - Run complete automated tests + `manage.py check`, save evidence screenshots of any fixed contrast/mobile issues, commit locally to `frontend-redesign`, and stop for review.
```

---

## Prompt 6 — Pass 08: Academic Release, Regression Audit & Viva Defense Pack (Phases 08–09)

```text
Read AGENTS.md, BLUEPRINT.md, GEMINI_HANDOVER.md, TEST_MATRIX.md, PROGRESS.md, and docs/VIVA.md.

### Scope: Final Release Readiness, Documentation Sync & Academic Verification (Phases 08 & 09)
First propose a compact plan and wait for my approval.

Tasks:
1. Map every item `T01`–`T37` in `TEST_MATRIX.md` to exact automated test methods in `shop/tests/` or documented manual browser verification steps; add any missing regression tests.
2. Audit repository hygiene:
   - Inspect `git ls-files` and `git status` to ensure zero `.venv`, `db.sqlite3`, `.env`, secrets, or personal data are tracked.
   - Verify `requirements.txt`, `README.md` setup instructions (test fresh `migrate` + `seed_demo` on a separate temporary SQLite file without modifying working `db.sqlite3`).
   - Ensure synthetic catalogue/ratings and AI-assisted development disclosures are explicitly stated per college policy.
3. Update documentation strictly using real observed command outputs:
   - `PROGRESS.md` (with exact final test counts and commit hash)
   - `TEST_RESULTS.md` (Django tests, adversarial tests, Phase 00 tests, expanded benchmark table, `check`, `check --deploy`, `makemigrations --check --dry-run`)
   - `KNOWN_ISSUES.md` (close fixed items, honestly retain SQLite concurrency limit and search truncation bound)
   - `docs/LEARNING.md`, `docs/VIVA.md` (+ `LEARNING.md` / `VIVA.md` root sync if present), and `README.md`
4. Produce final Academic Viva & Demo Deliverables:
   - Exact 5-minute evaluator demo script using `seed_demo` scenarios
   - Line-by-line walkthrough of key functions (`check_compatibility`, `get_recommendations`, `preview_optimization`, `_solve_backtracking`, `checkout_confirm`)
   - Mock viva questions (with separate answers) and 3 small student coding exercises
5. Hold merge/push until I inspect results and give explicit approval (`master` and `v1.0-academic` must stay preserved cleanly).
```

---

## Prompt 7 — Optional V2 Extension: Innovation Village & Feature-Flagged ML Re-Ranker

```text
Do NOT start until frontend Pass 08 and the academic release are verified, approved, and cleanly tagged!

Read AGENTS.md (`V2 experiments`), BLUEPRINT.md (`V2 innovation gate`), and GEMINI_HANDOVER.md (Sections 12–13).

Work on a dedicated feature branch (e.g., `v2-innovation-ml`). First present a compact experimental design plan and wait for approval.

### Requirements
1. Keep ML strictly behind `ENABLE_ML_RANKING = False` in `cartiq/settings.py`. The V1 academic system must remain 100% functional and unchanged when disabled.
2. Rule Hard Gates Remain Absolute: compatibility (`Default Deny`), stock `>= 1`, not in cart, and budget `<= remaining_paise` MUST filter candidates BEFORE ML scoring and be re-asserted AFTER scoring. ML may NEVER override constraints.
3. Interpretable Shallow Model + Honest Evaluation:
   - Document dataset generation/labeling rules transparently (clearly labeled synthetic scenario dataset, NOT real shopper behavior).
   - Split dataset strictly by shopping scenario group (`GroupShuffleSplit`) BEFORE fitting any preprocessing/encoder so there is zero train/test leakage across the same cart scenario; fix `random_state=42`.
   - Evaluate held-out scenario groups on `precision@k` and classification accuracy vs the deterministic weighted baseline (`S = 0.40C + 0.25P + 0.20B + 0.15R`) on the exact same held-out test scenarios.
   - Inspect model rules (export tree thresholds / JSON parameters — never load untrusted `.pickle` / `.joblib` files!) and surface top feature reasons in the UI breakdown.
   - If the model adds no defensible metric improvement or weakens explainability, report honestly and do not enable it by default.
```
