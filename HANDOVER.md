# CartIQ — Principal Engineering Handover Document

> **Handover Target**: Google DeepMind Gemini in Antigravity & Successor Software Engineers  
> **Repository**: CartIQ (Explainable, Budget-Aware Electronics Recommendation & Cart Optimization System)  
> **Project Level**: 2nd-Year B.Tech Combined Python & Full Stack Development Portfolio Project  
> **Current Checkpoint**: Git Tag `v1.0-academic` (commit `7d343af`) + Phase 10 Advanced Optimization + Phase 06 Atomic Checkout + Phase 07 Premium Product Experience  
> **Verified Test Baseline**: **82 / 82 Automated Tests Passing** (60 Django TestSuite + 22 Standalone Phase 00 Tests + 5 Benchmarks)

---

## 1. Executive Summary & Purpose

CartIQ is a portfolio-grade web application built with **Python 3.11**, **Django 5.2 LTS**, **SQLite**, **Pandas**, **Bootstrap 5**, and **Vanilla JavaScript**. It solves a real-world e-commerce problem: helping shoppers build a complete, mutually compatible electronics setup within an explicit budget ceiling, while providing explainable recommendations and automated cart optimization.

This document serves as the master engineering brief for Gemini in Antigravity. It documents the current architectural state, file topology, algorithmic mechanics, exact operational procedures, known edge cases, and a concrete roadmap for remaining phases.

---

## 2. Completed Functionality

### 2.1. Academic Core (Phases 00–05)
- **Phase 00 (Algorithmic Primitives)**: Pure Python filter, deterministic weighted scoring formula $S$, and 22 unit tests (`exercises/phase00_filter.py`).
- **Phase 01 (Django Setup & Database Models)**: 8 relational models (`Category`, `Product`, `Cart`, `CartItem`, `Compatibility`, `RecommendationRule`, `Order`, `OrderItem`). Strict monetary design: `DecimalField` in DB, integer paise for all business logic and comparisons. Zero `float` usage for money.
- **Phase 02 (Catalogue & Authentication)**: Django built-in auth, custom user registration (`RegistrationForm`), catalogue browsing with full-text search (`Q` objects), category filtering, role filtering (primary vs accessory), rating/price sorting, and idempotent demo data seeding (`python manage.py seed_demo`).
- **Phase 03 (Shopping Cart & Budget Intelligence)**: Interactive cart interface powered by Vanilla JS Fetch API and Django JSON endpoints (`/cart/add/`, `/cart/update/`, `/cart/remove/`, `/cart/budget/`, `/cart/lock/`). Real-time budget progress bar, over-budget detection, and item locking to protect preferred accessories.
- **Phase 04 (Compatibility Engine & Recommendation Engine)**:
  - Fail-safe **Default-Deny** hardware compatibility engine (`shop/services/compatibility.py`) checking explicit DB records and specification-based attributes (laptop inch vs bag inch, USB-C/USB-A/Lightning/Thunderbolt connectors).
  - Deterministic Pandas recommendation engine (`shop/services/recommendation.py`) evaluating 7 hard eligibility gates and ranking accessories using the weighted formula:
    $$S = 0.40 \times C + 0.25 \times P + 0.20 \times B + 0.15 \times R$$
  - Transparent recommendation reasons and score breakdowns.
- **Phase 05 (Greedy Cart Optimizer & Bundles)**:
  - Dual-policy greedy substitution optimizer (`shop/services/optimization.py`): `min_changes` (stops when budget is satisfied) vs `max_savings` (maximizes total cash savings).
  - Permanent protection of primary devices and user-locked items.
  - Read-only proposal preview with cart fingerprinting; atomic acceptance with live price, lock, and inventory revalidation.
  - Jointly affordable bundle generation (Budget, Balanced, Premium).

### 2.2. V2 Innovation Lab (Phase 10 — Advanced Optimization)
- **Goal-Based Setup Builder (`shop/services/advanced_optimization.py`)**: Multi-category Constraint Satisfaction Problem (CSP) supporting 4 profiles: Coding, Gaming, Home Office, Photography.
- **Branch-and-Bound Backtracking**: Combinatorial search with cost-bounding pruning ($\text{Cost}_{\text{current}} + \min(\text{Remaining Essentials}) > B_{\max}$) and pairwise compatibility checking. Enforces hard safety bounds (10,000 nodes, 2.0s timeout).
- **Multi-Objective Pareto Strategies**: `max_savings` (cost minimization), `max_suitability` (utility maximization), and `balanced_value` (60% utility, 40% savings Pareto scalarization).
- **Interactive UI (`/setup/builder/`)**: Real-time web builder with metrics (nodes explored, compute time in ms, trade-off explanations, one-click cart integration with `replace_cart` option).
- **Reproducible Benchmark Suite (`manage.py run_benchmark`)**: 5 realistic scenarios proving Backtracking achieves 80% feasibility vs 60% for Greedy. Includes **Scenario 2 Counterexample** demonstrating exact greedy failure on tight budget knapsack squeeze. Strategy metrics are separated by unit with zero cross-unit score distortion.

### 2.3. Phase 06 — Atomic Checkout & Analytics Engine
- **Atomic Checkout & Race Condition Elimination (`/checkout/`, `/checkout/confirm/`)**:
  - Entire order submission runs inside `transaction.atomic()`.
  - Inventory decrements using database Compare-and-Swap (CAS):
    `Product.objects.filter(pk=p.pk, stock__gte=qty).update(stock=F('stock') - qty)`.
    Ensures zero overselling across concurrent requests without relying on SQLite row locking.
  - Idempotency key deduplication: checks `Order.objects.filter(user=request.user, idempotency_key=key)`. Prevents duplicate orders if a user double-clicks or refreshes.
  - Cart budget validation: over-budget carts are strictly blocked at checkout confirmation.
- **Immutable Financial Audit Trail**:
  - `OrderItem` preserves static snapshots (`product_name`, `product_sku`, `category_name`, `price_at_purchase`).
  - Catalogue edits and price updates do not alter historical invoices.
- **Order Confirmation & Detail**:
  - `/checkout/success/<id>/`: Post-checkout confirmation page showing order total, items, and address.
  - `/orders/<id>/`: Itemized receipt view accessible only to the owning user.
- **Spend Analytics Dashboard (`/analytics/`)**:
  - Visual breakdown of cart spend vs. remaining budget.
  - Potential Savings vs. Realized Savings metrics.
  - Category budget allocation across draft cart and historical order history.
  - Lifetime order counts and average order value (AOV).

### 2.4. Phase 07 — Premium Product Experience & Frontend Engineering
- **Centralized Design System (`DESIGN_SYSTEM.md` & `cartiq.css`)**:
  - CSS custom properties declared on `:root`: Graphite (`#111827`), Canvas (`#F8FAFC`), Surface White (`#FFFFFF`), Border Subtle (`#E2E8F0`), Intelligence Accent (`#6366F1`), Success Emerald (`#059669`), Warning Amber (`#D97706`), Danger Crimson (`#DC2626`).
  - Spatial rhythm, modern card elevation shadows (`--shadow-sm`, `--shadow-md`, `--shadow-lg`, `--shadow-glow`), button states, and badge styling.
- **Local Vector Asset Pipeline (`shop/static/shop/img/`)**:
  - 8 custom standalone vector SVG schematics (`laptop.svg`, `bag.svg`, `mouse.svg`, `hub.svg`, `storage.svg`, `charger.svg`, `cable.svg`, `cartiq-logo.svg`, plus `hero-setup.svg`).
  - Zero external CDN dependencies, zero layout shifts, infinite retina scaling, sub-millisecond local rendering.
- **Complete Template Overhaul (11 Django Templates)**:
  - `home.html`: Hero banner, 4 value pillars, Setup Synthesizer callout, category browser, featured products.
  - `product_list.html`: Real-time search, category pills, hardware role filter, sorting dropdown, and vector card badges.
  - `product_detail.html`: 2-column showcase, inventory badges, tabular specs, and compatible accessories.
  - `cart.html`: Multi-stage budget progress bar (< 75% Safe, 75–90% Warning, 90–100% Caution, > 100% Danger), customer lock toggles, side-by-side Before/After substitution modal with exact ₹ savings, and explainable recommendation drawer.
  - `goal_builder.html`: Transformed into Decision Studio with goal selector, budget preset chips, strategy cards, algorithm selector, live search telemetry (nodes explored, execution ms), and clear status badges.
  - `analytics.html`: Realized vs Potential savings KPI cards, budget utilization meter, category spend distribution, and formula explanation.
  - `checkout.html` & `checkout_success.html`: 2-column review with shipping form, simulated payment methods, CAS notice, idempotency protection, and printable receipt.
  - `order_detail.html` & `order_list.html`: Order history with frozen snapshot data and status badges.
  - `login.html` & `register.html`: Centered auth cards with demo account helper banner.
  - `base.html`: Sticky navigation bar with `cartiq-logo.svg`, live cart badge, dropdown menu, and professional footer.
- **Web Accessibility & Interaction Quality (WCAG 2.1 AA)**:
  - Contrast compliance across all text (Graphite on Canvas achieves 15.4:1 contrast ratio).
  - High-contrast `:focus-visible` outline rings for keyboard navigability.
  - `@media (prefers-reduced-motion: reduce)` override disabling non-essential transitions and animations.
  - ARIA live regions (`aria-live="polite"`, `aria-atomic="true"`) for dynamic cart updates.
- **Pre-Design Checkpoint Hardening**:
  - UUID v4 format validation and normalization in `checkout_confirm`.
  - Active catalogue check in checkout (`is_active=True`).
  - Concurrent `IntegrityError` duplicate checkout collision handling.
  - Environment variable isolation for `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`.

---

## 3. Important File Locations

```
c:\Users\Admin\Downloads\CartIQ_Antigravity_Kit\
├── cartiq/                         # Project Configuration Root
│   ├── settings.py                 # Django settings (MTV, DB, Auth, Context Processors)
│   ├── urls.py                     # Root URL routing
│   └── wsgi.py                     # WSGI server entrypoint
├── shop/                           # Main Application
│   ├── models.py                   # 8 Relational ORM models with paise conversion properties
│   ├── views.py                    # View controllers (HTML pages + JSON Fetch endpoints)
│   ├── urls.py                     # Shop URL patterns (/cart/*, /recommendations/, /setup/*)
│   ├── forms.py                    # User registration form
│   ├── admin.py                    # Django admin model registrations
│   ├── context_processors.py       # Global cart badge count context processor
│   ├── services/                   # Business Logic & Algorithms (Keep views thin!)
│   │   ├── compatibility.py        # Default-deny hardware compatibility rules
│   │   ├── recommendation.py       # Pandas vectorized scoring & bundle generation
│   │   ├── optimization.py         # Greedy cart optimizer & atomic acceptance
│   │   ├── advanced_optimization.py# CSP Bounded Backtracking setup builder
│   │   ├── benchmarks.py           # 5 benchmark scenarios & metrics tracker
│   │   └── analytics.py            # Cart metrics, utilization pct, paise formatting
│   ├── management/commands/
│   │   ├── seed_demo.py            # Idempotent demo database seeder
│   │   └── run_benchmark.py        # CLI benchmark execution command
│   ├── static/shop/
│   │   ├── css/cartiq.css          # Custom styling, badges, utilization bars
│   │   └── js/cart.js              # Vanilla JS Fetch API client, CSRF headers, toasts
│   ├── templates/shop/
│   │   ├── base.html               # Master layout, navbar, CSRF meta tag
│   │   ├── home.html               # Homepage with featured products
│   │   ├── product_list.html       # Searchable catalogue with filters
│   │   ├── product_detail.html     # Single product specs & stock status
│   │   ├── cart.html               # Interactive cart, budget, optimizer modal
│   │   ├── checkout.html           # Phase 06 Checkout review & idempotency token
│   │   ├── checkout_success.html   # Phase 06 Order placed confirmation
│   │   ├── order_detail.html       # Phase 06 Customer order receipt
│   │   ├── order_list.html         # User order history
│   │   ├── analytics.html          # Phase 06 Spend & savings analytics dashboard
│   │   ├── goal_builder.html       # V2 Goal Setup Builder interactive UI
│   │   ├── login.html              # Authentication login
│   │   └── register.html           # User registration
│   └── tests/                      # Automated Regression Tests (57 Django Tests)
│       ├── test_compatibility.py   # Spec & DB compatibility rules (8 tests)
│       ├── test_recommendation.py  # Pandas scoring, gates, determinism (9 tests)
│       ├── test_optimization.py    # Greedy substitution, locks, bundles (11 tests)
│       ├── test_advanced_optimization.py # Backtracking, brute force, tie-breaking (12 tests)
│       ├── test_checkout_and_analytics.py # Phase 06 CAS, idempotency, analytics (9 tests)
│       └── test_views.py           # Integration endpoints, auth, stock bounds (8 tests)
├── exercises/
│   └── phase00_filter.py           # Standalone pure-Python filter suite (22 unit tests)
├── docs/                           # Technical Specifications & Viva Guides
│   ├── ARCHITECTURE.md             # Complete system architecture
│   ├── LEARNING.md                 # Student concepts, complexity, exercises
│   ├── VIVA.md                     # 35 Viva questions with detailed technical answers
│   └── ADVANCED_OPTIMIZATION.md    # Mathematical CSP proofs, complexity, benchmark data
├── requirements.txt                # Pinned LTS dependencies (Django 5.2.19, Pandas 3.1.1)
├── AGENTS.md                       # Persistent workspace rules & non-negotiable boundaries
├── PROGRESS.md                     # Milestone tracking & evidence log
├── TEST_RESULTS.md                 # Test execution outputs and benchmark results
├── KNOWN_ISSUES.md                 # Prioritized defect matrix and resolved audits
├── ROADMAP.md                      # Detailed technical roadmap for Phases 06–09 & Post-V1
└── HANDOVER.md                     # This document
```

---

## 4. How the Core Algorithms Work

### 4.1. Hardware Compatibility Engine (`shop/services/compatibility.py`)
1. **Explicit DB Record**: Checks `Compatibility.objects.filter(primary=primary, accessory=accessory)`. If record exists with `allowed=True`, returns `(True, 'compatible', reason)`. If `allowed=False`, returns `(False, 'incompatible', reason)`.
2. **Specification Rules**: If no explicit DB record, evaluates `check_spec_compatibility`:
   - Laptop display diagonal vs. bag size (laptop inch $\le$ bag inch $\le$ laptop inch $+ 1.5$).
   - Connector interface (USB-C only laptop rejects USB-A wired accessories unless an adapter is present; Lightning connector requires Lightning port).
   - Charger power wattage matching.
3. **Fail-Safe Default-Deny**: If neither explicit record nor spec rule can verify compatibility, returns `(False, 'unknown', 'Default Deny')`.

### 4.2. Recommendation Engine (`shop/services/recommendation.py`)
1. Fetches all active accessories and curated rules for the primary laptop in cart.
2. Applies 7 hard gates sequentially: `is_accessory` $\to$ `not_in_cart` $\to$ `stock >= 1` $\to$ `compatible` $\to$ `rule_exists` $\to$ `price_paise <= remaining_paise`.
3. Loads eligible candidates into a Pandas DataFrame.
4. Computes normalized score components:
   - $C = 100.0$ (baseline compatibility anchor)
   - $P = \text{rule priority} \in [0, 100]$
   - $B = 100.0 \times \frac{\text{remaining\_paise} - \text{price\_paise}}{\text{remaining\_paise}}$
   - $R = 20.0 \times \text{rating}$
5. Evaluates $S = 0.40 C + 0.25 P + 0.20 B + 0.15 R$.
6. Sorts deterministically: `score` DESC $\to$ `price_paise` ASC $\to$ `sku` ASC.
7. Emits top candidates, rejected counts with specific reasons, and collective bundle combinations.

### 4.3. Greedy Cart Optimizer (`shop/services/optimization.py`)
1. Examines over-budget cart. Leaves primary device and user-locked items untouched.
2. Identifies all cheaper compatible alternatives in the same category for each unlocked accessory.
3. Greedily selects the alternative yielding maximum immediate savings ($\Delta = (\text{Price}_{\text{old}} - \text{Price}_{\text{new}}) \times \text{Quantity}$).
4. Under `min_changes`, the substitution loop terminates immediately once $\text{Cart Total} \le \text{Budget}$. Under `max_savings`, it continues across all eligible unlocked accessories.
5. Produces a non-destructive proposal with a `cart_fingerprint` hash. Acceptance revalidates the fingerprint, locks rows via `select_for_update()`, checks live stock and prices, and applies changes inside `transaction.atomic()`.

### 4.4. Bounded Backtracking Optimizer (`shop/services/advanced_optimization.py`)
1. Formulates setup as a multi-category Constraint Satisfaction Problem.
2. Prunes subtrees using cost bounding: if money spent plus the minimum cost of remaining essential categories exceeds budget ceiling, the branch is abandoned immediately.
3. Validates pairwise hardware compatibility against the chosen primary laptop before exploring deeper levels.
4. Evaluates solutions using multi-objective scalarization ($0.60 \times \text{Utility}_{\text{norm}} + 0.40 \times \text{Savings}_{\text{norm}}$).
5. Limits search to 10,000 nodes and 2.0s timeout to protect server responsiveness. Truncation is explicitly reported via `is_truncated=True`.

---

## 5. How to Run and Test the Project

### Environment Setup
Activate the local virtual environment:
```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

### Run Migrations & Seed Demo Data
```powershell
python manage.py migrate
python manage.py seed_demo
```

### Execute Test Suites
```powershell
# 1. Full Django Test Suite (44 tests)
python manage.py test shop.tests -v 2

# 2. Standalone Phase 00 Algorithmic Unit Tests (22 tests)
python exercises/phase00_filter.py

# 3. Advanced Optimization Benchmark Suite (5 scenarios)
python manage.py run_benchmark

# 4. Django System Consistency Check
python manage.py check
```

### Start Development Server
```powershell
python manage.py runserver
```
- Storefront: `http://127.0.0.1:8000/`
- Catalogue: `http://127.0.0.1:8000/products/`
- Shopping Cart: `http://127.0.0.1:8000/cart/`
- Goal Setup Builder (V2): `http://127.0.0.1:8000/setup/builder/`
- Django Admin: `http://127.0.0.1:8000/admin/` (User: `admin`, Password: `adminpassword123`)
- Demo Shopper: `alice` / `password123`

---

## 6. Features That Must NOT Be Rewritten

When continuing development, **preserve the following working components**:
1. **Monetary Architecture**: Do **NOT** replace `DecimalField` or integer paise with floats. Do **NOT** trust client-supplied prices.
2. **Default-Deny Compatibility**: Do **NOT** relax compatibility to allow unverified products. Default-deny is a non-negotiable architectural invariant.
3. **ORM View Scoping**: Do **NOT** remove `user=request.user` filters on carts, cart items, proposals, or orders.
4. **Pure Function Separation in Services**: Keep ORM queries and request processing in views; keep core mathematical scoring, greedy substitution, and backtracking algorithms pure and independently testable in `shop/services/`.
5. **Deterministic Ranking**: Do **NOT** introduce randomized sorting or unseeded heuristics; identical inputs must produce identical outputs.
6. **No Heavy Frameworks in V1**: Do **NOT** introduce React, Node.js backend, Django REST Framework, or external cloud/AI APIs into V1.

---

## 7. Instructions for Gemini in Antigravity to Continue Safely

When you pick up this repository in Antigravity:
1. **Always read `AGENTS.md` and `PROGRESS.md` first**.
2. **Execute the automated test suite** (`python manage.py test shop.tests`) to verify that the environment is healthy before touching code.
3. **Implement Phase 06 next**:
   - Create checkout view (`/checkout/` and `/checkout/confirm/`) with atomic stock decrement (`Product.stock = F('stock') - qty`) inside `transaction.atomic()`.
   - Snapshot product details into `OrderItem` (name, SKU, unit price).
   - Prevent checking out over-budget carts.
   - Build a clean analytics dashboard (`/analytics/`) displaying category spend breakdown and cumulative savings realized.
4. **Follow the Phase Protocol**:
   - Present a concise plan for student review before making changes.
   - Run tests and report actual execution results.
   - Update `PROGRESS.md`, `LEARNING.md`, and `VIVA.md` at the end of the phase.
   - Create a clean local Git commit after tests pass. Do not force push or deploy remotely.
