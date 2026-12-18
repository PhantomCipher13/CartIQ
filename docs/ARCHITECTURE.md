# CartIQ — System Architecture & Technical Specifications

> **Academic Project**: 2nd-Year B.Tech Combined Python & Full Stack Development Portfolio  
> **Status**: Phases 00–05 (Academic Core) + Phase 10 (Advanced Optimization Foundation) Complete  
> **Architecture Style**: Django MTV (Model-Template-View) with Service Layer Isolation, Vanilla JS Fetch API, and Relational SQLite.

---

## 1. Architectural Philosophy & Layering

CartIQ separates concerns cleanly into distinct tiers:

```
┌────────────────────────────────────────────────────────────────────────┐
│                        Presentation Tier                               │
│  - Offline-Vendored Bootstrap 5.3.3 + Icons 1.11.3 + Self-Hosted Fonts │
│  - Local Plotly.js 2.35.2 + Custom CSS (cartiq.css)                    │
│  - Vanilla JavaScript (cart.js) using modern Fetch API                │
│  - Accessible Semantic HTML5 Templates (shop/templates/shop/)          │
│  - CSRF Token Integration via <meta name="csrf-token">                 │
└──────────────────────────────────┬─────────────────────────────────────┘
                                   │ HTTP GET (HTML) / POST (JSON)
                                   ▼
┌────────────────────────────────────────────────────────────────────────┐
│                        Application & Web Tier                          │
│  - Django 5.2.19 LTS URL Routing (shop/urls.py, cartiq/urls.py)        │
│  - View Controllers (shop/views.py)                                    │
│  - Authentication & Authorization (@login_required, request.user)      │
│  - Request Scoping & HTTP Method Enforcement (@require_POST, @GET)     │
│  - Server-Side Payload & Quantity Validation                           │
└──────────────────────────────────┬─────────────────────────────────────┘
                                   │ Pure Python Function Invocations
                                   ▼
┌────────────────────────────────────────────────────────────────────────┐
│                         Core Intelligence Services                     │
│  - shop/services/compatibility.py      (Default-Deny Hardware Rules)  │
│  - shop/services/recommendation.py     (Pandas Vectorized Scoring S)   │
│  - shop/services/optimization.py       (Greedy Heuristic Substitution) │
│  - shop/services/advanced_optimization.py (CSP & Bounded Backtracking) │
│  - shop/services/benchmarks.py         (Comparative Benchmark Suite)   │
│  - shop/services/analytics.py          (Cart Metrics & 5 Budget States)│
│  - shop/services/canvas.py             (Interactive Canvas Adapters)   │
└──────────────────────────────────┬─────────────────────────────────────┘
                                   │ Django ORM QuerySets / Atomic Tx
                                   ▼
┌────────────────────────────────────────────────────────────────────────┐
│                         Data Persistence Tier                          │
│  - Django ORM Models (shop/models.py)                                  │
│  - DecimalField Exact Monetary Storage                                 │
│  - Relational Integrity (UniqueConstraints, ForeignKeys)               │
│  - Environment-Isolated SQLite (academic db.sqlite3 vs                 │
│    exhibition db_exhibition.sqlite3 via CARTIQ_ENV / CARTIQ_DB_PATH)   │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Monetary Architecture & Exact Arithmetic Rules

Under no circumstances is Python `float` used for monetary storage, summation, or comparisons.

| Domain | Storage / Representation | Implementation | Justification |
|---|---|---|---|
| **Database Persistence** | `models.DecimalField` | `price`, `total`, `budget` (max_digits=10, decimal_places=2) | Exact representation; prevents binary float rounding inaccuracies in DB. |
| **Algorithms & Services** | `int` (Integer Paise) | `price_paise = int(price * 100)` (1 INR = 100 paise) | Exact integer arithmetic; zero precision loss; fast comparison operations. |
| **JSON API Contract** | `int` (Integer Paise) | `cart_total_paise`, `remaining_paise`, `budget_paise` | Eliminates serialization discrepancies across client/server boundaries. |
| **User Interface Display** | Formatted String | `₹{abs(paise) // 100:,}` | Purely aesthetic string formatting at presentation boundary. |

---

## 3. Core Algorithms & Intelligence Services

### 3.1. Compatibility Engine (`shop/services/compatibility.py`)
- **Policy**: **Default Deny (Fail-Safe)**. If compatibility cannot be verified, it is treated as incompatible.
- **Hierarchy of Verification**:
  1. **Curated Database Record** (`Compatibility` model): Explicit administrator approval or rejection.
  2. **Specification Rules** (`check_spec_compatibility`): Evaluates physical display dimensions (laptop inch vs bag inch), connector pin compatibility (USB-C, USB-A, Lightning, Thunderbolt), and power delivery thresholds.
  3. **Default Reject**: If neither source yields a definitive match, returns `STATUS_UNKNOWN` (rejected from recommendation and optimization eligibility).

### 3.2. Recommendation Engine (`shop/services/recommendation.py`)
- **Eligibility Gates (Hard)**:
  1. Active product in catalogue (`active=True`)
  2. Role is accessory (`role='accessory'`)
  3. Not already in customer cart (`product_id not in cart_ids`)
  4. In stock (`stock >= 1`)
  5. Verified compatibility with primary device (`check_compatibility == True`)
  6. Curated recommendation rule exists (`RecommendationRule.objects.filter(source=primary)`)
  7. Individually affordable (`price_paise <= remaining_paise`)
- **Soft Ranking Score ($S$)**:
  $$S = 0.40 \times C + 0.25 \times P + 0.20 \times B + 0.15 \times R$$
  - $C = 100.0$: Eligibility baseline anchor.
  - $P \in [0, 100]$: Curated administrator relevance priority.
  - $B = 100.0 \times \frac{\text{Remaining} - \text{Price}}{\text{Remaining}}$: Budget suitability score (favors lower price).
  - $R = 20.0 \times \text{rating}$: Normalized rating score ($\text{rating} \in [0, 5]$).
- **Tie-Breaking Rule**: 1) Score DESC $\to$ 2) Price ASC $\to$ 3) SKU ASC.

### 3.3. Greedy Cart Optimizer (`shop/services/optimization.py`)
- **Goal**: When cart total exceeds budget, generate a proposal replacing unlocked accessories with cheaper compatible alternatives.
- **Protected Entities**:
  - Primary device (`role='primary'`) is **permanently protected**.
  - Any accessory marked `locked=True` by the customer is **permanently protected**.
- **Dual Policy Options**:
  - `min_changes`: Stops as soon as $\text{Total} \le \text{Budget}$ (minimum disruption).
  - `max_savings`: Substitutes all eligible unlocked accessories to maximize total cash savings.
- **Fingerprinting & Concurrency**:
  Proposals carry a hash signature of cart item IDs, quantities, locks, prices, and stock. On acceptance, this fingerprint is revalidated inside a `transaction.atomic()` block with `select_for_update()`. Stale proposals are rejected with HTTP 409 Conflict.

### 3.4. Advanced Combinatorial Setup Optimizer (`shop/services/advanced_optimization.py`)
- **Model**: Multi-Category Constraint Satisfaction Problem (CSP).
- **Complexity**: Unpruned search space is $|\Omega| = \prod_{i=1}^m (|D_i| + 1)$.
- **Request-Scoped Compatibility Caching (`RequestCompatibilityChecker`)**:
  Bulk-loads explicit `Compatibility` records once per search call (`load_compatibility_map` — single SQL query) and lazily memoizes `(primary_id, accessory_id)` compatibility evaluations and per-primary category slices strictly inside the request lifecycle (zero global cache staleness).
- **Branch-and-Bound Cost & Objective Upper-Bound Pruning**:
  $$\text{Cost}_{\text{current}} + \sum_{j \in \text{Unvisited Essentials}} \min_{p \in \mathcal{P}_j}(\text{price}(p)) > B_{\max} \implies \text{Prune branch}$$
  Paired with primary-first category ordering, strategy-specific candidate sorting, strictly dominated optional filtering under `balanced_value`, and mathematically valid strategy-coupled upper bounds ($\text{UB}(\text{subtree}) < \text{best\_score} - 10^{-7}$).
- **Safety Limits**: Max 10,000 nodes, 2.0s execution timeout (never inflated). Bounded truncation is explicitly signaled via `is_truncated=True` (`STATUS_TRUNCATED_FEASIBLE` / `STATUS_TRUNCATED_INFEASIBLE`), while all 8 Stage B 80-SKU benchmark scenarios now resolve cleanly within `<= 1,564` nodes (`0` truncations).

### 3.5. Atomic Checkout & Inventory Concurrency (`shop/views.py`)
- **Compare-and-Swap (CAS)**:
  Stock decrement is executed using:
  `Product.objects.filter(pk=p.pk, stock__gte=qty).update(stock=F('stock') - qty)`
  If `rows_updated == 0`, an exception is thrown, rolling back the entire checkout transaction and preventing race-condition overselling.
- **Idempotency Protection**:
  `Order.idempotency_key` (UUID v4) prevents duplicate orders upon network retries or double submission.
- **Immutable Order Snapshots**:
  `OrderItem` records static snapshots (`price_at_purchase`, `product_name`, `product_sku`, `category_name`), completely decoupling historical financial records from catalogue mutations.
- **Analytics Service (`shop/services/analytics.py`)**:
  Computes cart budget utilization, canonical integer-paise 5-state classification (`classify_budget_status`), potential savings (Cart Total $-$ Optimizer Proposed Total), realized savings ($\sum \text{order.savings\_realized}$), category spend allocation across active cart and past orders, and lifetime order metrics.

### 3.6. Interactive CartIQ Canvas V1 (`shop/services/canvas.py`, `/canvas/`)
- **Stateless Read-Only Evaluation (`POST /canvas/evaluate/`)**:
  Evaluates an independent client-side Canvas draft (up to 20 items, 32 KB max payload) using live database prices, stock, Default-Deny `RequestCompatibilityChecker`, shared `classify_budget_status`, goal essentials coverage, and Pandas-scored compatible additions (`score_eligible_recommendations`) in **`4` bounded SQLite queries**, without mutating `Cart` or `CartItem`.
- **Non-Mutating Optimization Preview (`POST /canvas/optimize/`)**:
  Delegates cleanly to `optimize_goal_setup` while respecting explicit item locks, optional `preserve_primary` protection, and multi-quantity lock budgets (`node_limit=6,000 / 1.5s` for anonymous booth guests; `10,000 / 2.0s` for signed-in users), emitting exact integer-paise `retained`, `substituted`, `added`, and `removed` diffs alongside explicit `search_status` and `is_truncated` badges.
- **Kiosk Isolation & Atomic Cart Handoff (`POST /cart/bundle/add/`)**:
  Local drafts are isolated per `user_key` (`anon` vs `user_<id>`) and wiped on logout or user switches. Explicit **Apply Setup to Cart** triggers hardened atomic bundle validation inside `transaction.atomic()` checking `expected_unit_price_paise` (`409` on price drift), `expected_cart_fingerprint` (`409` on concurrent cart edits), stock, single-primary integrity, live compatibility, and collective budget before deleting/modifying any existing cart row.

---

## 4. Security Architecture

1. **Strict User Scoping**:
   All cart queries are bound to `request.user` (`Cart.objects.get_or_create(user=request.user)`). Cross-user cart access is architecturally impossible.
2. **CSRF Enforcement**:
   Django's `CsrfViewMiddleware` is active globally. All mutating Fetch requests send the token via `X-CSRFToken` extracted from the template `<meta name="csrf-token">`.
3. **HTTP Verb Discipline**:
   Mutation endpoints enforce `@require_POST`. Read-only endpoints enforce `@require_GET`. GET requests never modify server state.
4. **Server-Side Price Validation**:
   Prices sent from client requests are ignored. All calculations query live database `Product` records.
5. **Atomic Transactions & CAS**:
   Mutations affecting multiple rows (`cart_add_bundle`, `cart_optimize_accept`, `checkout_confirm`) are wrapped in `transaction.atomic()` with database Compare-and-Swap conditional updates to guarantee all-or-nothing execution without partial failures.
