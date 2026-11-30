# CartIQ Learning Notes

> These notes grow phase by phase.
> Read the section for the current phase before each session.
> Type examples yourself and predict the output before running.

---

## Phase 00 — Python Fundamentals

### Why integers for money?

Computers store floating-point numbers in binary (base 2).
Most decimal fractions cannot be represented exactly in binary.

```python
# Binary float — WRONG for money
0.1 + 0.2          # → 0.30000000000000004  ← not 0.3!

# Paise integers — CORRECT
100 + 200          # → 300  ← exact always
```

**Rule:** Store prices as `int` paise for arithmetic (100 paise = ₹1).
Store for the database as `Decimal` (exact decimal type).
Display as `₹{paise // 100:,}`.

---

### list vs dict vs set — when to use which

| Structure | Use for | Lookup cost | Ordered? |
|---|---|---|---|
| `list` | Ordered sequence of items (e.g., ranked results) | O(N) scan | Yes |
| `dict` | Key → value mapping (e.g., SKU → product) | O(1) average | Yes (3.7+) |
| `set` | Membership testing, deduplication (e.g., cart SKUs) | O(1) average | No |

```python
# Example from the exercise
cart = {"L1": 1, "M1": 2}       # dict: SKU → quantity
cart_skus = set(cart)             # set: {"L1", "M1"}  — fast membership
"L1" in cart_skus                 # True  — O(1), no loop needed
```

For N products and M cart items:
- Naive nested scan: O(N × M)
- Dict/set lookup: O(N × 1) = O(N)  ← much faster at scale

---

### Pure functions

A **pure function** always returns the same output for the same input
and does not change anything outside itself.

```python
# Pure — easy to test, predictable
def compute_cart_total(cart, products_by_sku):
    return sum(products_by_sku[sku]["price_paise"] * qty
               for sku, qty in cart.items())

# Impure — depends on external state, harder to test
def get_total_from_db():
    return CartItem.objects.aggregate(...)   # depends on DB state
```

The `filter_accessories()` function in `exercises/phase00_filter.py` is pure.
The Django views will call both pure service functions and ORM queries.

---

### Hard constraints vs soft scores

| Type | Description | In CartIQ |
|---|---|---|
| **Hard constraint** | Must be satisfied — no exceptions | Stock ≥ 1, compatible, price ≤ remaining |
| **Soft score** | Preference among already-eligible items | Weighted S = 0.40C + 0.25P + 0.20B + 0.15R |

If any hard constraint fails → item is rejected immediately.
Only items that pass ALL hard constraints are ranked by their soft score.

---

### Determinism

A function is **deterministic** if the same inputs always produce the same outputs,
in the same order.

The recommendation engine is deterministic because:
1. The score formula uses only fixed inputs (price, priority, rating, remaining).
2. The sort key is fully specified: `(-score, price, sku)` — no random elements.
3. There are no timestamps, random numbers, or external state in the ranking.

This matters because:
- Tests can assert exact order.
- Evaluators and users can predict and verify results.
- Debugging is straightforward — the algorithm can be traced by hand.

---

## Phase 01 — Django and Relational Data

### Django MVT Architecture
Django structures web applications using the Model-View-Template pattern:
1. **Model (`shop/models.py`)**: Defines the data schema, relational constraints, and database ORM mappings.
2. **Template (`shop/templates/`)**: Defines the presentation layer (HTML5, Bootstrap 5, semantic tags).
3. **View (`shop/views.py`)**: Intercepts HTTP requests, coordinates with services, and renders responses (HTML or JsonResponse).

### Relational Schema & Invariants
- `User` 1:1 `Cart` (`OneToOneField`): Every authenticated customer owns exactly one active cart session.
- `Cart` 1:N `CartItem` (`ForeignKey`): Cart items link a cart to a `Product`.
- `unique_together = ('cart', 'product')`: Enforces database-level uniqueness, preventing duplicate lines for identical products.
- `Compatibility`: Stores explicit pairs of `(primary, accessory, allowed)`.
  * `primary` must have `role='primary'`.
  * `accessory` must have `role='accessory'`.
  * Enforces `default deny`: unrecorded pairs are treated as unknown/incompatible.
- `OrderItem` Snapshot: Snapshots `product_name`, `product_sku`, and `unit_price` at checkout time.
  * *Why?* If catalogue prices change later, past order history remains immutable and mathematically correct.

---

## Phase 02 — Catalogue and Authentication

### Request Lifecycle
`Browser GET /products/?q=NovaBook&category=laptops`
1. **WSGI/ASGI Handler** receives the raw HTTP stream.
2. **Middleware Pipeline**: Security, Session, Common, CSRF, Authentication, Messages.
3. **URL Dispatcher (`cartiq/urls.py` -> `shop/urls.py`)**: Matches path to `product_list`.
4. **View**: Parses GET query parameters, builds QuerySet using `select_related('category')` and `Q` objects:
   ```python
   Product.objects.filter(Q(name__icontains=q) | Q(brand__icontains=q))
   ```
5. **Template Rendering**: Merges QuerySet with context processor (`cart_item_count`).
6. **HTTP Response**: Sent back with status 200 and auto-escaped HTML.

### Security and Authorization
- **Authentication** (`who are you?`): Handled via Django's PBKDF2 password-hashed user system and session cookies.
- **Authorization** (`what can you do?`): Scoped to `request.user`. Views query `CartItem.objects.filter(cart__user=request.user)`. Bob can never see or mutate Alice's cart lines.

---

## Phase 03 — Cart, Budget and Dynamic Fetch API

### Dynamic JSON Communication
Cart mutations (add, update, remove, lock, budget) are executed dynamically using vanilla JavaScript's `fetch()` API without full page reloads:
```javascript
const response = await fetch('/cart/add/', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRFToken': getCsrfToken(),
  },
  body: JSON.stringify({ product_id: id, quantity: 1 }),
});
```

### Server-Side Validation Principle
Client-side JavaScript validation is purely for user experience (preventing unnecessary network roundtrips).
**Server-side validation is strictly mandatory**:
- The server never trusts client-supplied totals or prices.
- All monetary totals, remaining balances, and line costs are computed from the database.

---

## Phase 04 — Compatibility & Recommendation Engine

### Hard Eligibility Gates vs. Soft Ranking Scores
The recommendation engine separates **filtering** from **ranking**:

1. **Hard Eligibility Gates** (Boolean constraints):
   - Active product (`active=True`)
   - Role accessory (`role='accessory'`)
   - Not already in cart (`product_id not in cart_product_ids`)
   - In stock (`stock >= 1`)
   - Compatible with cart's primary laptop (`check_compatibility == True`)
   - Individually affordable (`price_paise <= remaining_paise`)
   - Any failure causes instant rejection with a documented reason.

2. **Soft Ranking Score** (Applied only to survivors via Pandas):
   ```python
   # Formula
   S = 0.40*C + 0.25*P + 0.20*B + 0.15*R
   ```
   - **$C = 100.0$**: Compatibility constant. All candidates passing the hard gate have proven compatibility.
   - **$P \in [0, 100]$**: Curated administrator relevance from `RecommendationRule`.
   - **$B = 100.0 \times \frac{\text{remaining} - \text{price}}{\text{remaining}}$**: Budget suitability. Favours lower price without sacrificing compatibility.
   - **$R = 20.0 \times \text{rating}$**: Normalized customer rating (rating $0.0 - 5.0 \rightarrow 0 - 100$).

### Pandas Filtering and Time Complexity
```python
mask = (df['stock'] > 0) & df['compatible'] & (df['price_paise'] <= remaining_paise)
df_filtered = df[mask].copy()
```
- Vectorized array operations execute in $O(N)$ time.
- Deterministic multi-key sort:
  `df_filtered.sort_values(by=['score', 'price_paise', 'sku'], ascending=[False, True, True])`
- Sort complexity: $O(K \log K)$ where $K$ is the number of eligible candidates.

### What the Score is NOT
- The score $S$ is **NOT a probability**. It does not represent the likelihood of purchase.
- It is a **dimensionless ranking heuristic** designed to produce transparent, explainable recommendations.

---

## Phase 05 — Greedy Cart Optimization & Bundles

### Greedy Heuristic Substitution Algorithm
When a shopper's cart exceeds their budget, the optimization engine identifies substitutions for unlocked accessories:
1. **Preserve Protected Entities**:
   - Primary laptop is permanently protected.
   - Any accessory marked `locked=True` by the customer is permanently protected.
2. **Candidate Enumeration**:
   - Find same-category alternatives compatible with the primary laptop.
   - Must have `stock >= item.quantity` and `price < current_price`.
   - Compute savings: $\text{Savings} = (\text{Price}_{\text{old}} - \text{Price}_{\text{new}}) \times \text{Quantity}$.
3. **Dual Policy Implementation**:
   - **Policy 1 (`min_changes`)**: Stop when feasible. Greedily selects the substitution with the highest savings. As soon as $\text{Cart Total} \le \text{Budget}$, the algorithm stops.
   - **Policy 2 (`max_savings`)**: Continues greedily substituting all eligible unlocked accessories to maximize total monetary savings.
4. **Time Complexity**:
   - For $M$ cart items and $A$ alternative products per category:
   - Candidate search: $O(M \times A)$.
   - Sorting / selection: $O(M \log M)$.

### Why Greedy is NOT Guaranteed Globally Optimal
Greedy makes the locally optimal choice at each step (maximum immediate savings).
Counter-example:
- Target savings needed: ₹3,000.
- Choice A saves ₹2,800. Choice B saves ₹1,600. Choice C saves ₹1,500.
- Greedy picks A (₹2,800), leaving ₹200 shortfall.
- Optimal combination might be B + C (₹1,600 + ₹1,500 = ₹3,100), reaching the goal with two smaller choices.
- Therefore, we **never claim global optimality**; we label it accurately as a **greedy heuristic**.

### Collective Bundle Affordability
A bundle must be collectively affordable:
$$\sum_{i \in \text{Bundle}} \text{Price}_i \le \text{Remaining Budget}$$
Never assume that because each accessory is individually affordable, they can all be added together.
The bundle generator evaluates cumulative cost at each addition step.

---

## Phase 06 — Checkout and Analytics

### Database Transactions & ACID Guarantees
Converting a dynamic shopping cart into a permanent customer order is a multi-step operation:
1. Validate cart contents, stock availability, and budget constraints.
2. Deduplicate intent using an idempotency key.
3. Decrement inventory for each selected item.
4. Create the parent `Order` record.
5. Create immutable `OrderItem` line items.
6. Clear the customer's active cart.

If an unhandled exception or server crash occurs midway, a database without transaction management would be left in an inconsistent state: inventory would be decremented and an order created, but line items would be missing.

Django provides `transaction.atomic()`:
```python
with transaction.atomic():
    # All database queries inside this block execute within a single transaction.
    # If any exception is raised, the database automatically issues a ROLLBACK.
```

### Race Conditions & Compare-and-Swap (CAS) via Django `F` Expressions
In high-concurrency environments, checking stock in Python before updating it creates a classic "time-of-check to time-of-use" (TOCTOU) race condition:
```python
# VULNERABLE:
if product.stock >= qty:
    # Another thread could buy the stock right here!
    product.stock -= qty
    product.save()
```
Even `select_for_update()` does not guarantee row locking on SQLite.
CartIQ employs an atomic **Compare-and-Swap (CAS)** update using Django's `F` expression:
```python
rows_updated = Product.objects.filter(
    pk=product.pk,
    stock__gte=qty
).update(stock=F('stock') - qty)

if rows_updated == 0:
    raise ValueError(f"Insufficient stock for {product.name}.")
```
Because the `stock >= qty` check and the decrement occur in the same SQL statement at the database engine level, no two concurrent threads can ever oversell an item below 0.

### Idempotency Protection
Network timeouts or impatient shoppers often lead to duplicate HTTP POST submissions.
CartIQ generates a cryptographically random UUID `idempotency_key` when rendering the `/checkout/` review page:
- On submission to `/checkout/confirm/`, CartIQ checks if an order with that `idempotency_key` already exists for the authenticated user.
- If found, it safely redirects directly to the existing order confirmation page without re-running stock deductions or creating a second order.

### Immutable Order Snapshots vs. Catalogue Mutations
Product prices, titles, and descriptions change over time. Historical orders must represent a legally binding and unalterable financial contract:
- `OrderItem` stores `product_name`, `product_sku`, `category_name`, and `price_at_purchase` as independent fields.
- If an admin edits a product's price from ₹50,000 to ₹55,000 next month, historical receipts remain unchanged at ₹50,000.

### Spend Analytics & Category Distribution
The analytics service (`shop/services/analytics.py`) computes:
- **Potential Savings**: Current Cart Total $-$ Proposed Optimizer Total.
- **Realized Savings**: Cumulative sum of `order.savings_realized` across confirmed checkouts.
- **Category Allocation**: Spend grouped by category for active cart items and historical orders.
- **Order Metrics**: Total orders, average order value (AOV), and total lifetime expenditure.

### Phase 06 Student Exercises

1. **Exercise 6.1 (Stock CAS Rollback Simulation)**:
   Write a test where two items are in the cart. Set item 1 stock to 5 and item 2 stock to 0. Call `/checkout/confirm/`. Verify that the transaction aborts with HTTP 400 and item 1's stock remains at 5 without decrementing.
2. **Exercise 6.2 (Idempotency Token Deduplication)**:
   Use `self.client.post` to submit the same `idempotency_key` twice. Verify that the second request returns a redirect to the existing order without creating a second `Order` in the database.
3. **Exercise 6.3 (Category Spend Analytics by Month)**:
   In `shop/services/analytics.py`, add a function `compute_monthly_spend_trend(user)` that groups orders by month (`created_at__month`) and calculates monthly expenditure.

## Phase 07 — Premium Product Experience & Frontend Engineering

### Design Tokens & CSS Custom Properties
Rather than hardcoding arbitrary HEX codes and padding values across individual templates, CartIQ establishes a centralized design system in `shop/static/shop/css/cartiq.css` governed by CSS custom properties (variables) declared on `:root`:
- **Primary Color Palette**: Graphite (`#111827`), Canvas Body (`#F8FAFC`), Surface White (`#FFFFFF`), Border Subtle (`#E2E8F0`).
- **Semantic Accents**: Intelligence Accent (`#6366F1` Indigo), Positive Success (`#059669` Emerald), Warning Alert (`#D97706` Amber), Negative Danger (`#DC2626` Crimson).
- **Spatial Rhythm**: Base radius (`0.5rem`), card radius (`0.75rem`), and elevation shadows (`--shadow-sm`, `--shadow-md`, `--shadow-lg`, `--shadow-glow`).

Using CSS custom properties enables clean theming, ensures that changes to the brand aesthetic require updating only a single stylesheet, and guarantees visual harmony across all Django templates.

### Local Vector Asset Pipeline
External placeholder images (e.g. Unsplash, via.placeholder.com) introduce network latency, rate limiting, and layout shifts, and they fail completely in offline college viva environments.
CartIQ created 8 standalone SVG illustrations stored directly in `shop/static/shop/img/`:
- `laptop.svg`, `bag.svg`, `mouse.svg`, `hub.svg`, `storage.svg`, `charger.svg`, `cable.svg`, and `cartiq-logo.svg`.

Each SVG is crafted with clean geometric vector paths, responsive `viewBox` definitions, and semantic color accents matching the palette. They scale infinitely to any device pixel ratio (DPI) with zero blurriness and require zero external HTTP requests.

### WCAG 2.1 AA Web Accessibility Compliance
Accessibility is not an afterthought in CartIQ; it is integrated directly into the component markup:
1. **Contrast Ratios**: All text and interactive controls comply with WCAG 2.1 AA requirements. Body text on light backgrounds achieves a 15.4:1 contrast ratio (exceeding the 4.5:1 requirement).
2. **Keyboard Navigation**: Interactive elements feature prominent `:focus-visible` styling (`outline: 2px solid var(--primary); outline-offset: 2px;`). Tab navigation flows logically without keyboard traps.
3. **Motion Sensitivity (`prefers-reduced-motion`)**: An explicit `@media (prefers-reduced-motion: reduce)` block disables CSS animations and transitions for users with vestibular disorders.
4. **ARIA Live Regions**: Asynchronous DOM modifications (such as updating the cart item count badge and dynamic budget meter) use `aria-live="polite"` and `aria-atomic="true"` so assistive screen readers announce state updates without disrupting user flow.

### Explainable AI & Cognitive Load Reduction in UI
To prevent recommendation skepticism and decision paralysis:
- **Multi-Stage Budget Progress Bar**: A visual gauge in `cart.html` maps expenditure into Safe (< 75%), Warning (75–90%), Caution (90–100%), and Over-Budget (> 100%) zones with clear contextual feedback.
- **Score Breakdown Modals**: Rather than showing an opaque score number, a clickable popover displays the exact formula:
  $$\text{Score } S = 0.40 \cdot C + 0.25 \cdot P + 0.20 \cdot B + 0.15 \cdot R$$
  alongside the exact normalized component values ($C, P, B, R$).
- **Decision Studio Telemetry**: The Goal-Based Setup Builder displays real-time combinatorial search statistics (nodes traversed, execution milliseconds, algorithm type, and exact status badge), proving how constraint satisfaction and branch-and-bound pruning operate in practice.

### Phase 07 Student Exercises

1. **Exercise 7.1 (High-Contrast Theme Toggle)**:
   In `cartiq.css`, define a `[data-theme="high-contrast"]` attribute selector that increases borders to `2px solid #000000` and adjusts primary text to `#000000`. Add a small vanilla JavaScript toggle in `base.html` that toggles this attribute on `document.documentElement` and stores the preference in `localStorage`.
2. **Exercise 7.2 (Keyboard Skip-to-Content Link)**:
   Add a visually hidden "Skip to main content" link as the first child of `<body>` in `base.html` (`class="visually-hidden-focusable"`). Verify using keyboard `Tab` that pressing Tab on page load reveals the link and navigates focus directly to `<main id="main-content">`.
3. **Exercise 7.3 (Custom Hardware Vector Schematic)**:
   Create a new vector SVG asset `shop/static/shop/img/keyboard.svg` for mechanical keyboards using XML vector paths (`<svg>`, `<rect>`, `<path>`). Update `Product.image_svg` or template logic to display this schematic when a keyboard product is rendered.

## Phase 08 — Testing and Release
*(to be filled after Phase 08)*


---

## Phase 10 — Advanced Optimization & Combinatorial Research

### Constraint Satisfaction Problems (CSP)
Setup synthesis is modeled as a Constraint Satisfaction Problem:
- **Variables**: Category slots $\mathcal{C} = \{\text{Laptop}, \text{Mouse}, \text{Hub}, \text{Bag}, \text{Storage}\}$
- **Domains**: In-stock active products in each category $D_i$
- **Constraints**:
  1. $C(X) = \sum p.\text{price} \le B_{\max}$
  2. $\text{check\_compatibility}(p_{\text{primary}}, a) = \text{True} \quad \forall a \in X$
  3. $|X \cap c| = 1 \quad \forall c \in \mathcal{E}$ (Essential category coverage)

### Combinatorial Complexity & Search Space
The unpruned search space is exponential:
$$|\Omega| = \prod_{i=1}^m (|D_i| + 1)$$
Branch-and-bound pruning eliminates non-promising subtrees early:
$$\text{Cost}_{\text{current}} + \sum_{j \in \text{Unvisited Essentials}} \min(\text{price}(D_j)) > B_{\max} \implies \text{Prune branch}$$

### Pareto Optimization & Scalarization
Rather than collapsing everything into a single arbitrary score, multi-objective optimization examines Pareto optimality: a combination $X$ dominates $Y$ if it is strictly better in one objective without being worse in another.
CartIQ uses scalarization:
$$\text{Objective} = 0.60 \times \text{Utility}_{\text{norm}} + 0.40 \times \text{Savings}_{\text{norm}}$$
Allowing shoppers to navigate the trade-off between premium quality and preserving budget margin.

### Phase 10 Student Exercises

1. **Exercise 10.1 (Pruning Verification)**:
   In `shop/services/advanced_optimization.py`, add a counter for `pruned_branches_count`. Run Scenario 1 with and without the bounding condition in `_solve_backtracking`. Document the percentage reduction in visited nodes achieved by the cost bounding heuristic.
2. **Exercise 10.2 (Custom Setup Profile)**:
   Add a 5th goal profile `GOAL_DATA_SCIENCE` to `GOAL_PROFILES` requiring a laptop with at least 16GB RAM, an external storage drive of at least 1TB, and a wireless mouse. Verify using the test suite that the optimizer correctly filters laptops and storage options based on specifications.
3. **Exercise 10.3 (Pareto Weight Exploration)**:
   Modify the weights in `STRATEGY_BALANCED_VALUE` to 80% utility and 20% savings. Run the benchmark suite and analyze how the chosen setups in Scenarios 1 and 4 shift toward higher-tier accessories at the expense of budget headroom.
