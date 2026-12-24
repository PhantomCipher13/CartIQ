# CartIQ — LJ Innovation Village Roadmap & Evaluation Plan

> **Product Vision**: *CartIQ — Intelligence. In every cart.*  
> **Project Positioning**: Explainable, constraint-aware electronics shopping recommendation and cart optimization system — a practical academic decision-support platform designed for transparent hardware matching and budget defense.  
> **Honesty Commitment**: This document makes **no claims of global novelty** and **reports no fabricated user feedback, merchant revenue metrics, or real-shopper accuracy figures**. All evaluation criteria below describe measurable verification methods and planned real user protocols.

---

## 1. Real-World Problem Statement

Online electronics buyers frequently encounter four preventable purchasing friction points when assembling multi-item hardware setups (e.g., laptop + hub + mouse + storage + carry protection):

1. **Physical & Protocol Incompatibility**: Buyers routinely order incompatible accessories (such as Lightning cables for USB-C-only laptops, or 13.3-inch sleeves for 15.6-inch laptops) because storefronts list accessories individually without validating cross-item physical compatibility.
2. **Opaque Overspending & Uncontrolled Cart Creep**: Shoppers discover total cart overruns late at checkout, then remove items ad hoc or purchase unnecessarily expensive bundles instead of keeping a compatible lower-cost alternative.
3. **Unexplained "Black-Box" Recommendations**: Conventional e-commerce carousels ("Frequently Bought Together") neither explain *why* an item is recommended nor respect the shopper's remaining wallet budget.
4. **Sequential Greedy Trap on Fixed Budgets**: Simply adding the highest-rated accessories one by one exhausts budget prematurely and forces incomplete setups, even when a feasible compatible bundle exists within the same spending cap.

---

## 2. Existing Competing Solutions & Landscape Analysis

| Category | Representative Examples | Strengths | Gaps Addressed by CartIQ Prototype |
|---|---|---|---|
| **Mass Marketplaces** | Amazon, Flipkart ("Frequently Bought Together") | Massive catalogues, collaborative filtering scale | No hard user-defined cart budget ceiling; little deterministic cross-item pin/dimension checking inside the cart; recommendations are opaque. |
| **PC Component Builders** | PCPartPicker, NZXT BLD | Strong motherboard/CPU/socket compatibility matrices | Focused primarily on custom desktop components rather than general laptop/peripheral budget optimization with automated cart repair/substitutions. |
| **Static Discount Bundles** | Manufacturer combo packs | Fixed bundle discounts | Rigid contents; users cannot lock specific items they insist on keeping while letting an optimizer swap only unlocked accessories to fit a budget. |
| **LLM / Chat Shoppers** | Conversational shopping bots | Natural language flexibility | Risk hallucinating specs, compatibility claims, live stock, or prices; require external paid APIs and offer no mathematical search guarantees. |

*Scope note*: Existing PC builders already solve hardware compatibility for desktop PCs; CartIQ adapts constraint-satisfaction setup synthesis and lock-aware cart repair to lightweight Python/Django web commerce without external AI APIs.

---

## 3. Proposed Differentiation

CartIQ integrates three practical differentiators inside one inspectable shopping flow:

1. **Default-Deny Hardware Verification**: Unknown compatibility is treated strictly as **not compatible**. Items enter recommendations only after passing binary hard gates (`stock >= 1`, `active = True`, `not already in cart`, explicit DB rule OR verified spec dimension/port check, and `price <= remaining budget`).
2. **Customer-Controlled Cart Locks & Atomic Preview/Accept Swaps**: Shoppers can lock essential accessories (`CartItem.locked = True`) alongside automatically protected primary systems (`ROLE_PRIMARY`), preview exact before/after cost diffs (`min_changes` vs `max_savings`), and confirm or reject mutations explicitly.
3. **Transparent Constraint Optimization vs Greedy Baseline**: In the Setup Decision Studio, Bounded Branch-and-Bound Backtracking finds mutually compatible multi-category setups across four goals (`coding`, `gaming`, `home_office`, `photography`) and three distinct strategies (`max_savings`, `balanced_value`, `max_suitability`), explicitly distinguishing proven infeasibility and truncated searches from completed exact optimality.

---

## 4. Technical Innovation & Architecture Stack

- **Exact Monetary Integrity**: All database totals are stored as `DecimalField(decimal_places=2)` and ranked/optimized strictly in **integer paise** (`int`), eliminating IEEE-754 floating-point drift across summations and boundary checks.
- **Deterministic Multi-Stage Optimization Architecture**:
  - **Academic Core (V1)**: Pandas DataFrame filtering and weighted scoring `S = 0.40C + 0.25P + 0.20B + 0.15R` with deterministic tie-breakers (`score DESC, price_paise ASC, sku ASC`), plus greedy cart repair (`optimization.py`).
  - **Decision Studio Engine (V2)**: Bounded backtracking solver (`node_limit=10,000`, `timeout_seconds=2.0`) verified against an unpruned brute-force reference oracle across 100+ randomized seeded scenarios.
  - **Concurrency-Safe Checkout**: Conditional Compare-and-Swap (`Product.objects.filter(pk=p.pk, stock__gte=qty).update(stock=F('stock') - qty)`) inside `transaction.atomic()`, per-user UUID v4 DB `UniqueConstraint` idempotency keys, and immutable `OrderItem` purchase snapshots.
  - **Feature-Flagged Future ML Extension**: Strictly post-V1 (`ENABLE_ML_RANKING = False`); any future shallow Decision Tree ranker may only re-order *already hard-gated* compatible, in-stock, affordable candidates.

---

## 5. Signature Product Features (Academic Core -> Innovation Village)

### Currently Working & Verified
- Account registration, Django authentication, CSRF-protected mutations, and per-user cart/order isolation.
- Catalogue search, category/role filtering, and multi-field sorting (`/products/`).
- Smart Cart (`/cart/`) with live Fetch JSON updates, integer-paise budget gauge, item lock toggles, explainable recommendation scores, collectively affordable tier bundles, and Before/After optimization diff preview + atomic accept.
- Setup Decision Studio (`/setup/builder/`) supporting 4 goals, 3 mathematical strategies, Backtracking vs Greedy solver selection, locked SKU exclusion/budget enforcement, exact vs truncated status badges, and atomic cart import (`replace_cart` rollback safe).
- Atomic Checkout (`/checkout/`), Order History & Receipts (`/orders/`), and Spend Analytics (`/analytics/`) separating realized swap savings from remaining budget headroom.
- Interactive **CartIQ Canvas V1 (`/canvas/`)**: 3-pane dot-matrix visual workspace with live Discovery compatibility indicators, SVG Bezier edge map (`compatible`, `incompatible`, `unknown` Default-Deny), Ghost Missing-Essential slots, integer-paise 5-state budget slider, lock preservation, Undo/Redo, stateless Before/After optimization preview, booth presets (`15`-SKU & `80`-SKU), kiosk draft isolation, and explicit atomic **Apply Setup to Cart** -> separate Checkout.

### Planned Signature Experiences (Before Final Exhibition)
1. **Product Photography Completion (`Stage F3`, `docs/STAGE_F3_BATCH_PLAN.md`)**: Complete the `8` queued studio photography batches (`72` remaining SKUs after pilot contact sheet approval) **before** performing the full storefront redesign.
2. **Visual Redesign & Canvas Refinement (`Stage G1–G4`, `docs/VISUAL_REDESIGN_BACKLOG.md`)**: Follow both approved December 3 reference PDFs (`Screenshot 2026-12-03 203710.pdf` and `Screenshot 2026-12-03 204752.pdf`) to remove generic Bootstrap styling, excessive rounded cards, unnecessary badges, and decorative gradients; upgrade CartIQ Canvas with dominant primary framing, prominent studio photos, zoom/fit-to-view, clean connection routing, hidden default telemetry, and independent mobile UX; polish Smart Bag visuals/mobile usability while preserving all verified Smart Bag features and backend services.
3. **Side-by-Side Solver & Cart Version Comparison**: Display live Backtracking vs Greedy side-by-side in the Studio and allow saving/comparing 2 candidate setups (`Cart A vs Cart B`) in an isolated Engineering Lab tab so average shoppers remain focused while evaluators inspect complexity telemetry.

---

## 6. Algorithm Evaluation Methodology

Evaluation relies strictly on reproducible deterministic computation rather than marketing estimates:

1. **Exactness Oracle (`_solve_brute_force_reference`)**: Compare Bounded Backtracking against an unpruned exhaustive reference solver on bounded small catalogues across randomized seeds (`manage.py run_benchmark --expanded --scenarios 100`). Target metric: **0 untruncated objective/cost mismatches**.
2. **Greedy Counterexample Measurement**: Track exact count of seeded scenarios where Greedy fails feasibility while Backtracking finds a feasible compatible setup (e.g., Scenario 2: `₹52,500` tight budget), and scenarios where Greedy produces a strictly lower unit-specific objective score or higher cost.
3. **Unit-Separated Strategy Reporting**: Never average or pool scores with incomparable units:
   - `max_savings`: **Remaining Budget (INR ₹)** (`(budget - cost) // 100`)
   - `balanced_value`: **Normalized Index (0–100)** (`0.60 * norm_utility + 0.40 * norm_savings`)
   - `max_suitability`: **Aggregate Utility Points** (`rating`, priority, preferred-category bonuses)
4. **Runtime & Search Tree Bounds**: Measure node count (`nodes_explored`) and wall-clock time (`execution_time_ms`) alongside truncation rate (`is_truncated`) when catalogues scale up.

---

## 7. Genuine User Testing Plan (Pre-Exhibition Validation)

Rather than inventing synthetic questionnaire numbers, conduct a structured **10–15 participant observational usability study** among college peers and faculty evaluators after Pass 06:

1. **Task A — Budget Overrun Rescue**: Ask the participant to assemble an over-budget cart on `/cart/` with 1 locked accessory, trigger **Optimize My Cart**, inspect the Before/After diff, and complete or reject the swap.
2. **Task B — Tight-Budget Goal Synthesis**: Ask the participant to build a ₹52,500 workstation setup on `/setup/builder/` using both **Greedy** and **Bounded Backtracking** and explain in plain words why one succeeded where the other stalled.
3. **Recorded Objective Metrics (No Guessing)**:
   - Task completion rate (without moderator hints)
   - Time-on-task (seconds from goal entry to cart checkout)
   - Clarity comprehension check (can the user distinguish *Remaining Budget* from *Realized Optimization Savings*?)
   - Open qualitative usability friction notes feeding Pass 07 accessibility/UI fixes.

---

## 8. Measurable Technical & Product Outcomes

| Outcome Category | Concrete Verification Standard |
|---|---|
| **Correctness & Safety** | `100%` pass rate across `shop.tests.*` + `phase00_filter.py`; `0` BT vs Brute-Force mismatches across `100+` seeded benchmark runs; `0` client-price tampering acceptance. |
| **Compatibility Precision** | `0` known incompatible pairs recommended (`CB1 ↔ L1`, `B3 ↔ L1`, unknown compatibility blocked via Default-Deny). |
| **Transactional Reliability** | `0` negative stock decrements under conditional `F('stock') - qty` CAS updates; `0` duplicate orders per user per UUID v4 `idempotency_key`; full rollback preserving session savings on stock exhaustion. |
| **Accessibility & Responsive Rendering** | Verified desktop (`1440×900`), tablet (`768×1024`), and mobile (`360×844`, `390×844`) viewports with zero horizontal overflow, visible keyboard focus states, and zero console/network `4xx/5xx` errors during valid flows. |

---

## 9. Potential Merchant Integration & Business Model (Concept Analysis)

*(Academic feasibility concept — V1 remains a single-store Django prototype.)*

- **Potential Adaptation Paths**:
  1. **White-Label Setup Studio Widget for Specialist Electronics Retailers**: Niche laptop/camera/audio merchants could embed an explainable compatibility + budget synthesizer using their structured SKU CSV/JSON catalogue (`price`, `stock`, `specs`, `compatibility` matrix) without retraining neural models whenever SKUs change.
  2. **Affiliate / Lead-Out Comparison Engine (Academic V2+ Idea)**: Map local SKU availability and bundle pricing across participating regional electronics distributors using signed merchant catalog feeds.
- **Technical Prerequisites Before Real Commercial Use**:
  - Replace SQLite with **PostgreSQL** (`select_for_update()` true row locking) so concurrent checkouts serialize safely instead of hitting SQLite writer lock contention.
  - Add automated CSV/API catalog ingestion with Pandas schema validation (`FR-19`), server-managed media storage (`ImageField` + CDN), rate limiting, HTTPS/HSTS/cookie hardening (`manage.py check --deploy`), and real payment gateway webhooks.

---

## 10. Live Exhibition Demonstration Scenarios (5-Minute Pitch Flow)

1. **Scenario 1 — The Compatibility Trap (`0:00–1:15`)**: Open Product Catalogue/Cart with `NovaBook Pro 15.6 (L1)`, show `CB1 (Lightning Cable)` and `B3 (13.3" Sleeve)` being automatically excluded by Default-Deny + dimension/port rules, and inspect the transparent Pandas score breakdown (`0.40C + 0.25P + 0.20B + 0.15R`) on eligible suggestions.
2. **Scenario 2 — Smart Cart Optimization with Customer Locks (`1:15–2:30`)**: Set a ₹55,000 cap on an over-budget cart containing `H2 (₹5,500 Hub)` + locked `M2 (₹3,000 Mouse)`. Trigger **Optimize My Cart**, demonstrate that locked `M2` and primary `L1` are untouched while `H2` is proposed to swap cleanly to compatible `H1 (₹1,500 Hub)`, saving ₹4,000. Accept explicitly.
3. **Scenario 3 — Greedy Failure vs Backtracking Rescue (`2:30–4:00`)**: Open Setup Decision Studio with ₹52,500 Home Office budget (`L1` locked). Run **Greedy Baseline** -> show it stalling at ₹52,200 (`Greedy Heuristic Infeasible`); switch to **Bounded Backtracking** -> show the exact compatible `L1 + M1 + H1` setup (`₹52,300`), nodes explored, and atomic import to cart.
4. **Scenario 4 — Atomic Checkout & Spend Intelligence (`4:00–5:00`)**: Complete simulated COD checkout, inspect immutable `OrderItem` snapshots and realized ₹4,000 savings on `/analytics/` alongside unspent budget headroom.

---

## 11. Remaining Development Requirements (Prioritized Sequence)

1. **Pre-Pass 03 Foundation & Expanded Ecosystem (`COMPLETE`)**: Stage A completed all core Faculty PDF gaps (`FR-05`, `FR-07`, `FR-13` local Plotly.js, `FR-16` Pillow image validation, sanitized browser E2E); Stage B delivered `datasets/expanded/` (**80 products, 8 brands, 7 categories `+Audio`, 992 compatibility rows, 128 rules**), Pandas CSV importer (`FR-19`), protocol-level compatibility intelligence, and `ASSET_MANIFEST.md`.
2. **Stage C — Performance Engineering & Offline Exhibition Environment (`COMPLETE 2026-12-18`)**: Request-scoped compatibility caching (`17,227 -> 16` SQL queries) + exact Branch-and-Bound pruning (`0/8` truncations in 80-SKU benchmarks, `49.29 ms` total), locally vendored Bootstrap/Icons/Fonts (`0` external network requirements), isolated `db_exhibition.sqlite3` builder (`prepare_exhibition_db`), homepage exhibition showcase fallback, and **`142 / 142`** passing tests + offline academic & exhibition Chrome E2E verification.
3. **Product Photography Generation (`Next Asset Step`)**: Execute photography generation guided by `ASSET_MANIFEST.md` across the 80 SKUs + hero/campaign assets.
3. **Frontend Redesign Passes 03–06**: Redesign Catalogue/Detail, Smart Cart + Compatibility Map/Smart Swap, Decision Studio (CartIQ Canvas, 3-cart comparison, progressive disclosure), and Checkout/Orders/Analytics/Auth matching the approved Dec 3 PDF aesthetic blueprints (`Screenshot 2026-12-03 203710.pdf`, `Screenshot 2026-12-03 204752.pdf`).
4. **Pass 07 Accessibility, Browser QA & User Study**: Audit across 360px–1920px viewports + keyboard navigation + run genuine 10–15 user observational usability evaluation.
5. **Pass 08 Academic Release & Viva Package**: Final verification, `LEARNING.md` & `VIVA.md` updates, reproducible setup check, and final academic release tag.
