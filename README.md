# CartIQ — Explainable, Budget-Aware Electronics Recommendation & Cart Optimization System

> *"Buy smarter. Not just more."*

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.12-blue?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.2%20LTS-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Pandas](https://img.shields.io/badge/Pandas-Vectorized%20Scoring-150458?logo=pandas&logoColor=white)](https://pandas.pydata.org/)
[![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3%20(Local)-7952B3?logo=bootstrap&logoColor=white)](https://getbootstrap.com/)
[![WCAG](https://img.shields.io/badge/Accessibility-WCAG%202.1%20AA-059669)](https://www.w3.org/WAI/WCAG21/quickref/)
[![Tests](https://img.shields.io/badge/Automated%20Tests-185%20Passing%20(100%25)-brightgreen)](https://github.com/PhantomCipher13/CartIQ)
[![License](https://img.shields.io/badge/License-Academic%20Evaluation-indigo)](LICENSE)

---

## 1. Executive Overview

**CartIQ** is a portfolio-grade commerce intelligence web application developed as a second-year B.Tech combined Python and Full-Stack Web Development project. 

Conventional e-commerce platforms maximize seller gross merchandise value (GMV) by pushing high-margin, incompatible, or redundant accessories onto shoppers without regard for real physical constraints or the customer's hard budget ceiling.

CartIQ inverts this dynamic. It acts as an **explainable customer advocate**:
1. **Hard Compatibility Gates**: Guarantees that every recommended accessory physically and electronically pairs with the primary device (e.g. laptop connector standards, physical sleeve dimensions, display protocols). Unknown compatibility is treated as incompatible (*Default-Deny*).
2. **Exact Budget Constraints**: Prevents over-spending by dynamically enforcing an absolute budget ceiling ($B_{\max}$).
3. **Transparent Mathematical Scoring**: Eliminates mysterious "black-box" predictions. Candidates are scored using an explainable, deterministic weighted formula that can be hand-verified by an evaluator.
4. **Automated Cart Optimization**: Offers dual-policy greedy substitutions (`min_changes` and `max_savings`) to bring over-budget carts back within budget while permanently protecting primary devices and customer-locked preferences.
5. **Combinatorial Setup Studio**: Formulates multi-item electronics setup synthesis as a Constraint Satisfaction Problem (CSP), solved using **Bounded Branch-and-Bound Backtracking** and Pareto scalarization.
6. **Concurrency-Safe Atomic Checkout**: Protects against overselling in concurrent multi-user environments via atomic Compare-and-Swap (CAS) inventory operations and eliminates duplicate orders via UUID v4 idempotency tokens.

---

## 2. Core Architecture & Capabilities

```
CartIQ Architecture
├── shop/services/compatibility.py        # Default-Deny physical & electronic compatibility engine
├── shop/services/recommendation.py       # Deterministic Pandas vectorized scoring engine (S = 40C+25P+20B+15R)
├── shop/services/optimization.py         # Dual-policy greedy cart substitution & bundle generator
├── shop/services/advanced_optimization.py# CSP Bounded Backtracking setup builder (4 profiles, 3 strategies)
├── shop/services/benchmarks.py           # 5 scenario benchmark suite (Greedy vs Backtracking)
├── shop/services/analytics.py            # Realized vs Potential savings & 5-state budget analytics
├── shop/services/canvas.py               # Interactive 3-pane CartIQ Canvas stateless evaluation & optimization preview
├── shop/static/shop/css/cartiq.css       # Centralized design system tokens, WCAG AA, reduced motion
└── shop/static/shop/img/                 # 8 custom standalone vector SVG schematics (zero external CDNs)
```

### The Recommendation Scoring Formula
Every candidate accessory that survives the 5 hard eligibility gates is scored using:

$$\text{Score } S = 0.40 \cdot C + 0.25 \cdot P + 0.20 \cdot B + 0.15 \cdot R$$

Where:
- $C = 100.0$: Compatibility anchor verified by explicit database record or physical specification match.
- $P \in [0, 100]$: Curated business priority assigned to the hardware relationship.
- $B = 100 \cdot \frac{B_{\text{remaining}} - \text{Price}}{B_{\text{remaining}}}$: Budget headroom factor (rewards preserving margin).
- $R = 20 \cdot \text{Rating}$: Normalized customer satisfaction score.
- **Tie-Breaking**: Guaranteed deterministic order via secondary sort key: $\text{Price ASC}$, then $\text{SKU ASC}$.

### Combinatorial Setup Studio (Constraint Satisfaction Problem)
The Decision Studio synthesizes complete setups across 5 hardware categories ($\mathcal{C} = \{\text{Laptop}, \text{Mouse}, \text{Hub}, \text{Bag}, \text{Storage}\}$):
- **Branch-and-Bound Pruning**:
  $$\text{Cost}_{\text{current}} + \sum_{c \in \text{Unvisited Essentials}} \min_{p \in D_c}(\text{price}(p)) > B_{\max} \implies \text{Prune branch}$$
- **Pareto Multi-Objective Strategies**:
  - `max_savings`: Minimizes total expenditure ($\max(B_{\max} - \text{Cost})$).
  - `max_suitability`: Maximizes cumulative hardware performance utility points.
  - `balanced_value`: Pareto scalarization ($0.60 \cdot \text{Utility}_{\text{norm}} + 0.40 \cdot \text{Savings}_{\text{norm}}$).
- **Search Status Differentiation**: Clearly reports `STATUS_EXACT_OPTIMAL`, `STATUS_TRUNCATED_FEASIBLE`, `STATUS_TRUNCATED_INFEASIBLE`, `STATUS_PROVEN_INFEASIBLE`, or `STATUS_GREEDY_FAILURE`.

### Monetary Design: Strict Integer Paise Arithmetic
- To prevent binary floating-point rounding errors (e.g. `0.1 + 0.2 = 0.30000000000000004`), **monetary values are NEVER handled as `float`**.
- Database: Persisted as exact fixed-point `DecimalField` (`max_digits=10`, `decimal_places=2`).
- Python Algorithms & JSON APIs: Handled strictly as integer paise ($1 \text{ INR} = 100 \text{ paise}$).
- UI Presentation: Formatted as Indian Rupees (`₹ 54,200.00`).

---

## 3. Technology Stack

| Layer | Technology | Rationale |
|---|---|---|
| **Language** | Python 3.11 / 3.12 | Pure standard library for algorithms; robust scientific ecosystem. |
| **Backend Framework** | Django 5.2 LTS | Industry-standard MVT architecture, built-in ORM, secure authentication. |
| **Data Engine** | SQLite via Django ORM | Lightweight, zero-config relational database; strict ACID transactions. |
| **Scientific Computing** | Pandas 3.1 & NumPy 2.4 | Vectorized scoring, fast boolean filtering, and tabular manipulations. |
| **Presentation** | Django Templates & HTML5 | Server-rendered semantic markup, high accessibility, fast initial load. |
| **Styling & Design System** | Local Bootstrap 5.3.3 & Custom CSS | Offline-vendored CSS/JS/Icons, bundled WOFF2 fonts (`Inter`, `Plus Jakarta Sans`, `JetBrains Mono`), WCAG AA, `:focus-visible`. |
| **Client Scripting & Charts** | Vanilla JavaScript & Local Plotly.js | Native Fetch API + locally bundled `plotly-basic-2.35.2.min.js` (zero CDN or internet dependency). |
| **Visual & Product Media** | Local SVG Schematics, `.jpg` & Pillow Upload | Offline-safe local static visuals + Pillow `ImageField` upload validation (`<= 2 MB`, JPEG/PNG/WebP). |

---

## 4. Installation & Quickstart

### Prerequisites
- Python 3.11 or 3.12 installed on your system.
- Git installed on your system.

### Step 1: Clone the Repository
```bash
git clone https://github.com/PhantomCipher13/CartIQ.git
cd CartIQ
```

### Step 2: Set Up Virtual Environment
```bash
# On Windows PowerShell
python -m venv .venv
.venv\Scripts\Activate.ps1

# On macOS / Linux
python3 -m venv .venv
source .venv/bin/activate
```

### Step 3: Install Pinned Dependencies
```bash
pip install -r requirements.txt
```

### Step 4: Run Database Migrations
```bash
python manage.py migrate
```

### Step 5: Choose Environment (Academic 15-SKU vs Innovation Village 80-SKU Exhibition)
CartIQ isolates the academic baseline from the 80-product exhibition catalogue so a mixed 95-product database is prevented by command guards:

#### Option A — Academic Baseline (`db.sqlite3`, 15 Products)
```powershell
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py seed_demo
.venv\Scripts\python.exe manage.py createsuperuser
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

#### Option B — Innovation Village Offline Exhibition Mode (`db_exhibition.sqlite3`, 80 Products)
Builds a separate, gitignored SQLite DB from `datasets/expanded/` (`7` categories, `8` brands, `80` products, `992` compatibility relationships, `128` recommendation rules) plus three synthetic local booth accounts (`exhibition_coder`, `exhibition_gamer`, `exhibition_creator`):
```powershell
# 1. Build isolated exhibition SQLite DB cleanly
.venv\Scripts\python.exe manage.py prepare_exhibition_db --reset

# 2. Launch CartIQ against db_exhibition.sqlite3 (runs 100% offline with zero internet, never resets DB!)
.\start_exhibition.ps1
# Or set CARTIQ_ENV manually:
$env:CARTIQ_ENV="exhibition"; .venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```
*Override exhibition path anytime via `$env:CARTIQ_DB_PATH="path\to\custom.sqlite3"`. Recover booth demo passwords locally if ever needed without altering orders or carts via `$env:CARTIQ_ENV="exhibition"; .venv\Scripts\python.exe manage.py recover_demo_accounts --confirm`. Return to academic mode cleanly in PowerShell via `Remove-Item Env:CARTIQ_ENV`.*

#### Option C — Phase 1 Safe Public Preview (Waitress + Optional Quick Tunnel) & Phase 2 Cloud Containers
For read-only local Waitress preview behind HTTPS Cloudflare Quick Tunnel (isolated scrubbed SQLite snapshot + `PRAGMA query_only = ON`, signed cookies, WhiteNoise, `DEBUG=False`, auth/checkout/admin disabled) or Cloudflare Containers + PostgreSQL production setup, see [`docs/DEPLOYMENT_RUNBOOK.md`](docs/DEPLOYMENT_RUNBOOK.md):
```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start_public_preview.ps1 -NoServer
powershell -ExecutionPolicy Bypass -File .\scripts\start_public_preview.ps1 -Port 8000
```

### Step 6: Verification & Automated Tests (`185 / 185` Passing)
```powershell
# Full Django unit, security, adversarial, Stage A–F1 & Deployment tests (163 tests)
.venv\Scripts\python.exe manage.py test shop.tests

# Standalone Phase 00 pure-Python tests (22 tests)
.venv\Scripts\python.exe -m unittest exercises/phase00_filter.py

# SKU imagery structure & duplicate/dimension validation
.venv\Scripts\python.exe manage.py validate_assets

# Optimization benchmarks (5 core + 100 BF-vs-BT + 80-SKU catalog)
.venv\Scripts\python.exe manage.py run_benchmark --expanded --expanded-catalog

# Offline headless Chrome CDP browser verification (academic + exhibition)
.venv\Scripts\python.exe shop/tests/e2e_browser.py --dataset academic --offline
.venv\Scripts\python.exe shop/tests/e2e_browser.py --dataset exhibition --offline
```
*Note: Catalogue SKUs, prices, ratings, and exhibition showcase accounts are purely synthetic fixtures for academic and Innovation Village evaluation.*

---

## 6. Project Structure

```
CartIQ/
├── cartiq/                         # Project Configuration Root
│   ├── settings.py                 # Django settings (MTV, DB, Auth, Context Processors)
│   ├── urls.py                     # Root URL routing
│   └── wsgi.py                     # WSGI server entrypoint
├── shop/                           # Main Application
│   ├── models.py                   # 8 Relational ORM models with paise properties
│   ├── views.py                    # View controllers (HTML pages + JSON Fetch endpoints)
│   ├── urls.py                     # Shop URL routing (/cart/*, /setup/*, /orders/*)
│   ├── forms.py                    # User registration form
│   ├── admin.py                    # Django admin model registrations
│   ├── context_processors.py       # Global cart badge count processor
│   ├── services/                   # Business Logic & Algorithms
│   │   ├── compatibility.py        # Default-deny hardware compatibility rules
│   │   ├── recommendation.py       # Pandas vectorized scoring & bundle generation
│   │   ├── optimization.py         # Greedy cart optimizer & atomic acceptance
│   │   ├── advanced_optimization.py# CSP Bounded Backtracking setup builder
│   │   ├── benchmarks.py           # 5 scenario benchmark suite & metrics tracker
│   │   └── analytics.py            # Cart metrics, utilization pct, paise formatting
│   ├── static/shop/                # Static UI Assets
│   │   ├── css/cartiq.css          # Design system tokens, WCAG AA, focus-visible
│   │   ├── js/cart.js              # Vanilla JS Fetch API client & budget gauge
│   │   └── img/*.svg               # 8 vector SVG hardware schematics
│   ├── templates/shop/             # 11 Semantic Django HTML5 Templates
│   │   ├── base.html               # Sticky navbar, cart badge, accessible footer
│   │   ├── home.html               # Hero banner, 4 pillars, Setup Synthesizer
│   │   ├── product_list.html       # Catalogue, search, category pills, role filter
│   │   ├── product_detail.html     # Specs table, stock pill, compatible accessories
│   │   ├── cart.html               # Multi-stage budget progress bar, locks, optimizer modal
│   │   ├── goal_builder.html       # Decision Studio setup builder with search telemetry
│   │   ├── analytics.html          # Realized vs Potential savings KPI cards
│   │   ├── checkout.html           # 2-column review, CAS notice, idempotency key
│   │   ├── checkout_success.html   # Post-checkout receipt confirmation
│   │   ├── order_detail.html       # Printable invoice with frozen snapshot data
│   │   ├── order_list.html         # Historical customer orders table
│   │   ├── login.html              # Clean centered auth card
│   │   └── register.html           # User registration card
│   └── tests/                      # Automated Test Suite (60 test cases)
├── exercises/
│   └── phase00_filter.py           # Algorithmic primitives & standalone test suite
├── docs/                           # Technical & Academic Documentation
│   ├── ARCHITECTURE.md             # System architecture & monetary rules
│   ├── DESIGN_SYSTEM.md            # Master UI design tokens & accessibility specification
│   ├── ADVANCED_OPTIMIZATION.md    # CSP & Bounded Backtracking mathematical specification
│   ├── LEARNING.md                 # Student learning notes & phase-by-phase exercises
│   └── VIVA.md                     # Comprehensive 45-question viva question bank & answers
├── requirements.txt                # Pinned dependencies
├── manage.py                       # Django CLI management script
└── README.md                       # Master project overview
```

---

## 7. Evaluator Demo Walkthrough (5-Minute Tour)

1. **Intelligent Homepage (`/`)**: Explore the design system, value pillars, and vector SVG hardware schematics.
2. **Product Catalogue (`/products/`)**: Test full-text search, category pills, hardware role filters, and inspect the NovaBook Pro 15.6 specs table with compatible accessories.
3. **Smart Cart & Explainable Optimization (`/cart/`)**:
   - Add a laptop, mouse, and bag to cart.
   - Set budget to **₹54,000** (notice the gauge turns **Danger Red**, disabling checkout).
   - Lock the laptop and mouse.
   - Run the **CartIQ Optimizer**: examine the side-by-side Before/After substitution proposal and accept it to bring the cart within budget atomically.
4. **CartIQ Canvas (`/canvas/`) & Decision Studio (`/setup/builder/`)**:
   - Visually assemble hardware configurations on the 3-pane **CartIQ Canvas** (`/canvas/`), inspect physical/protocol compatibility (`compatible`, `incompatible`, `unknown` Default-Deny), fill missing essential slots, lock protected devices, drag the target budget slider, preview Before/After optimizations, and explicitly **Apply Setup to Cart** before checkout.
   - Compare **Bounded Backtracking** vs **Greedy** telemetry directly in `/setup/builder/`.
5. **Atomic Checkout & Spend Analytics (`/checkout/` → `/analytics/`)**:
   - Confirm order with idempotency protection and Compare-and-Swap inventory locking.
   - View historical receipts with frozen pricing snapshots.
   - Visit the **Analytics Dashboard** to inspect cumulative Realized Savings vs Potential Savings.

---

## 8. Academic Integrity & Non-Negotiable Standards

CartIQ is designed to be fully defendable in an academic viva session:
- **No Black-Box APIs**: All recommendations and optimization routines run locally via deterministic Python and Pandas algorithms. Zero third-party proprietary AI APIs (OpenAI, Anthropic, etc.) are used for core logic.
- **No Float Money**: Absolute adherence to integer paise and `DecimalField` ensures zero accounting drift.
- **Honest Algorithmic Reporting**: The system distinguishes between mathematically guaranteed global optima (`STATUS_EXACT_OPTIMAL`), truncated bounded searches (`STATUS_TRUNCATED_FEASIBLE`), and greedy failure cases (`STATUS_GREEDY_FAILURE`). It never falsely claims greedy choices are globally optimal.

---

## 9. License & Authorship

Developed by **PhantomCipher13** for second-year B.Tech computer science portfolio evaluation.  
Licensed under the MIT License for educational and academic assessment purposes.
