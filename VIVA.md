# CartIQ Viva Question Bank

> Questions grow phase by phase.
> Try to answer each question yourself first.
> Scroll past the separator for the answers only after you have attempted.
> An industry evaluator may ask any of these in a live viva session.

---

## Phase 00 — Python Fundamentals and Architecture

### Questions (attempt before reading answers)

**Q1.** You have a list of 500 products and a cart with 10 items. 
Explain two different approaches to check whether a product is already in the cart.
Which approach is faster and why?

**Q2.** The recommendation engine always produces the same ranked list for the same 
input. What property does this demonstrate? Why is this property important for a 
recommendation system that will be evaluated by an industry professional?

**Q3.** A customer's cart total is ₹57,000 and their budget is ₹55,000.
The optimizer finds a bag alternative that saves ₹2,800, reducing the total to ₹54,200.
Is this the cheapest possible cart? How would you explain this to the evaluator?

**Q4.** Look at this code from `phase00_filter.py`:
```python
price_paise = 80_000
remaining_paise = 1_000_000
B = 100.0 * (remaining_paise - price_paise) / remaining_paise
```
(a) What is the value of B?  
(b) Why are prices stored in paise instead of rupees with decimal points?

**Q5.** A student proposes this change to the filter function:
```python
if product["stock"] >= 0:   # allow zero stock
```
What is the bug? What would happen if this code shipped?
What term describes a condition that must always be satisfied with no exceptions?

---

## Phase 01–03 — Django, ORM & Cart Architecture

**Q6.** Explain how Django's MVT architecture differs from traditional MVC. What role does `models.py`, `views.py`, and the templates folder play in CartIQ?

**Q7.** Why do we store product prices and order totals as `DecimalField` in the database, while using `int` paise in Python services, and never `float`?

**Q8.** Explain what `unique_together = ('cart', 'product')` does on the `CartItem` model. Why is a database constraint superior to relying solely on frontend or view validation?

**Q9.** How does CartIQ prevent cross-user cart tampering? Trace how `request.user` is used to enforce data ownership.

**Q10.** What is CSRF, why is `@require_POST` important for cart mutations, and how does the Fetch API pass the CSRF token to Django?

---

## Phase 04 — Compatibility & Pandas Ranking Engine

**Q11.** What is the difference between a **hard eligibility gate** and a **soft ranking score**? Name the 5 hard gates applied in CartIQ before an accessory can be scored.

**Q12.** In the formula $S = 0.40C + 0.25P + 0.20B + 0.15R$, why is $C$ fixed at 100.0 for all candidates? Does $C$ discriminate among eligible accessories?

**Q13.** Walk through the exact calculation of score $S$ for:
- Item: Mouse M2 (Price ₹3,000, Priority 90, Rating 4.5, Remaining Budget ₹10,000)
- Item: Hub H1 (Price ₹1,500, Priority 80, Rating 4.6, Remaining Budget ₹10,000)
Why does H1 rank higher than M2 despite M2 having higher priority?

**Q14.** How does Pandas handle boolean filtering, and why is `copy()` necessary after filtering before assigning derived score columns?

**Q15.** Can the score $S$ be described as the probability that a customer will buy the product? Why or why not?

---

## Phase 05 — Greedy Optimization & Bundle Intelligence

**Q16.** Walk through the greedy substitution loop for a cart with Laptop (₹50k), Mouse (₹3k), and Bag (₹4k), with a budget of ₹55k. Compare the `min_changes` policy vs the `max_savings` policy.

**Q17.** Why is the primary laptop permanently protected from substitution, and how does CartIQ protect items that the customer explicitly locks?

**Q18.** Give a counterexample proving why a greedy algorithm does not guarantee a globally optimal minimum-cost solution.

**Q19.** Why does the optimizer preview not mutate the database directly? What prevents a user from accepting a stale proposal if another user bought the remaining stock in the meantime?

**Q20.** What is the concept of **collective bundle affordability**, and why can we not simply take the top 3 individually affordable accessories and call them a bundle?

---
---
---

# Answers

*(Read only after attempting the questions yourself.)*

---

### Phase 00 Answers

**A1.**
- **Naive approach:** Loop through the cart list each time — O(N) per lookup.
  For 10 cart items × 500 products = up to 5,000 comparisons.
- **Set approach:** `cart_skus = set(cart)` once — O(N).
  Then `sku in cart_skus` — O(1) average per lookup.
  Total: 500 × O(1) = O(500) = much faster.
- **Why faster?** A set uses a hash table internally. Hashing a string key takes constant time regardless of how many elements the set contains.

**A2.**
- The property is **determinism**: same input always produces the same output in the same order.
- Importance: (a) Tests can assert the exact ranking — if it changes, something broke. (b) Evaluators and users can verify the result by hand using the formula. (c) The system is explainable — we can show exactly why item A ranked above item B. (d) No hidden randomness means no "lucky" or "unlucky" runs during a demo.

**A3.**
- No, it is not guaranteed to be the cheapest. The optimizer uses a **greedy algorithm**: it makes the best local choice at each step (largest savings first) and stops as soon as the cart is within budget.
- If we also replaced the mouse (₹3,000 → ₹800), we could save an additional ₹2,200, reaching ₹52,000 — cheaper overall.
- The greedy policy stops when budget is met, not when savings are maximised. This is a documented design decision, not a bug. We must state clearly: *"This is a greedy algorithm; it finds a feasible solution, not necessarily the minimum-cost solution."*

**A4.**
- (a) `B = 100 * (1,000,000 − 80,000) / 1,000,000 = 100 * 920,000 / 1,000,000 = 92.0`
- (b) Binary floating-point cannot represent most decimal fractions exactly. Example: `0.1 + 0.2 = 0.30000000000000004` in Python. Using integer paise (multiply by 100) makes all arithmetic exact. We only use `float` for the dimensionless score S, never for monetary values.

**A5.**
- **Bug:** `stock >= 0` allows stock = 0 (out of stock). A customer could add an item that cannot be shipped.
- **What happens:** The recommendation engine suggests items that cannot be fulfilled. When the customer tries to check out, the stock check will fail — a poor UX and potential data integrity problem.
- **Fix:** `stock >= 1` or equivalently `stock > 0`.
- **Term:** A **hard constraint** — a condition that must be satisfied with no exceptions. Any item that fails a hard constraint is rejected regardless of its score.

---

### Phase 01–03 Answers

**A6.**
- In Django's MTV, the "Controller" is handled by the framework itself (URL routing + middleware).
- `models.py` = Model (data schema, relationships, ORM queries).
- `templates/` = View in standard MVC (presentation layer, HTML).
- `views.py` = Controller in standard MVC (business logic coordination, request processing, returning HttpResponse/JsonResponse).

**A7.**
- Floating-point representations in computers use base-2 binary scientific notation ($1.m \times 2^e$), which cannot represent base-10 decimals like `0.1` or `0.01` without precision loss.
- `DecimalField` in PostgreSQL/SQLite uses fixed-point decimal arithmetic, storing exact digits.
- In Python algorithmic code, integer paise ($1 \text{ INR} = 100 \text{ paise}$) gives fast, exact integer arithmetic ($+$ and $-$ without any rounding).
- Floating point is used ONLY for the dimensionless ranking score $S$.

**A8.**
- `unique_together = ('cart', 'product')` creates a composite UNIQUE constraint at the SQL table level.
- Even if two concurrent browser requests arrive simultaneously (race condition) or a view validation bug exists, the database engine will reject duplicate inserts with an `IntegrityError`. Database constraints are the ultimate guarantees of data integrity.

**A9.**
- All cart and cart-item queries are scoped to `request.user`:
  ```python
  cart = Cart.objects.get_or_create(user=request.user)
  item = get_object_or_404(CartItem, pk=item_id, cart__user=request.user)
  ```
- If an attacker (Bob) crafts an HTTP POST requesting to delete `item_id=5` belonging to Alice, the ORM lookup fails with 404 because `cart__user` does not match Bob.

**A10.**
- CSRF (Cross-Site Request Forgery) occurs when an unauthorized site forces a user's browser to execute an unwanted action on a trusted site where the user is authenticated.
- `@require_POST` ensures state mutations cannot be triggered via simple GET links (e.g. `<img src="/cart/remove/?id=5">`).
- For Fetch requests, JavaScript reads the CSRF token from the `<meta name="csrf-token">` header and sends it via the `X-CSRFToken` HTTP header on every POST request.

---

### Phase 04 Answers

**A11.**
- A **hard eligibility gate** is a binary pass/fail condition: if a candidate fails even one gate, it is rejected immediately and never scored.
- A **soft ranking score** orders the surviving candidates that have already satisfied all gates.
- The 5 hard gates:
  1. Stock availability (`stock >= 1`)
  2. Compatibility (`check_compatibility == True`, default deny)
  3. Not already in cart (`product_id not in cart_product_ids`)
  4. Individually affordable (`price_paise <= remaining_paise`)
  5. Active product with valid recommendation rule.

**A12.**
- $C = 100.0$ represents that the candidate has passed the mandatory compatibility gate.
- It is constant for all eligible items, meaning **it does not discriminate among eligible items**. It serves as an explainable baseline anchor (contributing 40 points to the total score) ensuring that compatibility is recognized as the foundational requirement.

**A13.**
- Remaining budget = ₹10,000 (1,000,000 paise).
- Mouse M2 (Price ₹3,000):
  * $B = 100 \times \frac{10000 - 3000}{10000} = 70.0$
  * $R = 20 \times 4.5 = 90.0$
  * $S = 0.40(100) + 0.25(90) + 0.20(70) + 0.15(90) = 40 + 22.5 + 14.0 + 13.5 = 90.0$
- Hub H1 (Price ₹1,500):
  * $B = 100 \times \frac{10000 - 1500}{10000} = 85.0$
  * $R = 20 \times 4.6 = 92.0$
  * $S = 0.40(100) + 0.25(80) + 0.20(85) + 0.15(92) = 40 + 20.0 + 17.0 + 13.8 = 90.8$
- H1 ranks higher ($90.8 > 90.0$) because H1 is half the price of M2, yielding a much higher budget suitability score $B$ (85 vs 70), which outweighs M2's advantage in priority $P$ (90 vs 80).

**A14.**
- Boolean masks in Pandas evaluate element-wise boolean arrays using bitwise operators (`&`, `|`, `~`). Each condition must be enclosed in parentheses due to Python operator precedence:
  `mask = (df['stock'] > 0) & df['compatible'] & (df['price_paise'] <= remaining)`
- `.copy()` is required to avoid the `SettingWithCopyWarning`, ensuring that we are modifying a standalone DataFrame rather than a view into the original array.

**A15.**
- **No.** The score $S$ is strictly an engineering heuristic ranking value between 0 and 100.
- It is not calibrated to probability (it does not sum to 1 across candidates and has no likelihood distribution). Calling it a probability or claiming it predicts shopper conversion would be misleading and factually false.

---

### Phase 05 Answers

**A16.**
- Cart: Laptop (₹50k) + Mouse M2 (₹3k) + Bag Luxury (₹4k) = ₹57,000. Budget = ₹55,000. Over budget by ₹2,000.
- Available substitutions:
  * Bag Luxury $\rightarrow$ Bag B1 (₹1,200): Savings = ₹2,800
  * Mouse M2 $\rightarrow$ Mouse M1 (₹800): Savings = ₹2,200
- **`min_changes` policy**: Evaluates largest savings first (Bag saves ₹2,800).
  * New total = ₹57,000 - ₹2,800 = ₹54,200.
  * Since ₹54,200 $\le$ ₹55,000, budget is satisfied! The loop stops immediately with 1 change.
- **`max_savings` policy**: Does not stop at feasibility. Continues to substitute the Mouse as well (saves ₹2,200).
  * New total = ₹52,000. Total savings = ₹5,000.

**A17.**
- The primary product (e.g. laptop) defines the root device around which compatibility is established. Changing the laptop would invalidate all accessories in the cart.
- Therefore, the optimizer explicitly skips any item where `role == 'primary'`.
- Customer-locked items (`locked=True`) are preserved because user intent overrides automated cost-cutting.

**A18.**
- Suppose shortfall is ₹3,000.
  * Option A saves ₹2,800.
  * Option B saves ₹1,600.
  * Option C saves ₹1,500.
- A greedy algorithm selects Option A (largest immediate savings of ₹2,800). But A alone leaves a ₹200 shortfall.
- The optimal combination is B + C (₹1,600 + ₹1,500 = ₹3,100), which satisfies the budget.
- This proves greedy is a heuristic, not an optimal exhaustive search.

**A19.**
- Preview is read-only so the customer remains in complete control and no cart items are modified without consent.
- To prevent applying stale proposals, CartIQ generates a `cart_fingerprint` hash combining item IDs, quantities, prices, locks, and stock.
- On acceptance, the server verifies this fingerprint and checks live stock inside an `atomic()` transaction. If another user bought the stock or the cart changed, the request is rejected with HTTP 409 Conflict.

**A20.**
- **Collective bundle affordability** means $\sum \text{Price}_i \le \text{Remaining Budget}$.
- If accessory X costs ₹4,000 and accessory Y costs ₹4,000, and remaining budget is ₹5,000:
  * X is individually affordable (₹4,000 $\le$ ₹5,000).
  * Y is individually affordable (₹4,000 $\le$ ₹5,000).
  * But collectively, X + Y = ₹8,000, which exceeds the budget by ₹3,000!
- CartIQ's bundle generator deducts each chosen item's price from the remaining pool iteratively, ensuring every proposed bundle is collectively affordable.


---

## Phase 10 — Advanced Optimization & Combinatorial Research

### Questions

**Q21.** What is the combinatorial size of the search space when selecting 1 product from each of 5 categories containing 6 candidates each? Why is exhaustive search without pruning impractical for large catalogues?

**Q22.** Describe the mathematical pruning condition used in CartIQ's Branch-and-Bound Backtracking search to eliminate subtrees without visiting them.

**Q23.** How did your benchmark framework prove that a greedy algorithm can fail to find a feasible combination even when a feasible solution exists? Walk through the specific numbers from Scenario 2.

**Q24.** Explain the difference between single-objective optimization and multi-objective Pareto optimization in CartIQ's "Balanced Value" strategy.

**Q25.** An industry evaluator asks: *"Why did you use classical constraint satisfaction and branch-and-bound search rather than training a machine learning model?"* How do you justify this decision?

---

### Answers

**A21.**
- Space size: $(6 + 1)^5 = 7^5 = 16,807$ combinations (including the option to skip non-essential categories).
- For larger catalogues (e.g. 10 categories with 20 items each), the space explodes to $21^{10} \approx 1.66 \times 10^{13}$ combinations. Unpruned brute-force evaluation would take hours or days, making branch-and-bound pruning and candidate filtering essential.

**A22.**
- The cost bounding condition:
  $$\text{Current Cost } C_{\text{curr}} + \sum_{j \in \text{Remaining Essentials}} \min_{p \in \mathcal{P}_j}(\text{price}(p)) > B_{\max}$$
- If the money already spent plus the minimum possible cost to acquire the remaining mandatory essential items exceeds the budget ceiling, the algorithm immediately abandons (prunes) the entire branch, saving hundreds or thousands of redundant state evaluations.

**A23.**
- In Scenario 2 (Home Office with ₹52,500 budget; Laptop L1 costs ₹50,000):
  * Remaining budget is ₹2,500 for Mouse and Hub.
  * Greedy evaluates Mice first and greedily selects M3 (₹2,200) for its local utility.
  * Remaining budget drops to ₹300.
  * Essential Hub H1 costs ₹1,500 > ₹300, so Greedy fails to fulfill Hubs and declares the problem INFEASIBLE.
  * Backtracking prunes M3 because ₹50,000 + ₹2,200 + min(Hub) = ₹53,700 > ₹52,500.
  * It tests M1 (₹800). Remaining budget = ₹1,700.
  * H1 (₹1,500) fits (₹1,500 $\le$ ₹1,700).
  * Total = ₹52,300 $\le$ ₹52,500. Backtracking successfully finds the feasible setup!

**A24.**
- In single-objective optimization (e.g. Max Savings), we optimize one scalar ($C(X)$).
- In multi-objective Pareto optimization, goals conflict: higher quality equipment costs more money. A solution is Pareto-optimal if no other setup can improve quality without increasing cost.
- "Balanced Value" scalarizes this trade-off using a weighted convex combination:
  $$\text{Score} = 0.60 \times \text{Utility}_{\text{norm}} + 0.40 \times \text{Savings}_{\text{norm}}$$
  guaranteeing that neither cost nor quality completely dominates the solution.

**A25.**
- 1. **Hard Constraint Guarantees**: A machine learning model (e.g. neural network or matrix factorization) outputs probabilistic predictions; it cannot mathematically guarantee that total cost will never exceed the budget ceiling by ₹1 or that a chosen accessory is physically pin-compatible.
- 2. **Cold-Start & Zero-Data**: Combinatorial optimization solves the problem using product specifications and curated compatibility directly, without needing thousands of user interaction logs.
- 3. **Explainability**: Every decision can be defended to an evaluator with mathematical proofs, constraint checks, and trade-off metrics.

---

## Phase 06 & Correctness Review — Atomic Checkout, Spend Analytics & Verification

### Questions (attempt before reading answers)

**Q26.** What is database atomicity, and why is `transaction.atomic()` critical when placing an order in CartIQ? What would happen if a failure occurred mid-way without a transaction?

**Q27.** Explain race conditions in e-commerce inventory management. Why did CartIQ implement Django's `F('stock') - qty` conditional update (`filter(pk=p.pk, stock__gte=qty).update(...)`) rather than `select_for_update()` alone?

**Q28.** What is an idempotency key? How does CartIQ prevent duplicate orders and double-charges if a customer double-clicks "Confirm Order" or refreshes their browser during checkout?

**Q29.** Why do `Order` and `OrderItem` store immutable price and category snapshots (`price_at_purchase`, `product_name`, `product_sku`, `category_name`) instead of simply relying on foreign keys to `Product` and `Category`?

**Q30.** In the analytics engine (`shop/services/analytics.py`), explain the difference between *Potential Savings* and *Realized Savings*. How are both tracked and displayed?

**Q31.** What are the specific concurrency limitations of SQLite's file-based locking mechanism? How does CartIQ's architecture make it easy to migrate to PostgreSQL or MySQL in production?

**Q32.** In the optimization correctness review, how did an unpruned brute-force reference solver (`_solve_brute_force_reference`) validate the correctness of the Branch-and-Bound Backtracking search?

**Q33.** Describe the pruning bug discovered in backtracking where categories could be interleaved (essential and optional alternating). How does computing `uncovered_essentials = essential_slugs - covered_slugs` against `future_categories` guarantee correctness regardless of category permutation?

**Q34.** Why was averaging benchmark objective scores across different strategies considered scientifically flawed? What units do `max_savings`, `max_suitability`, and `balanced_value` actually measure, and how are benchmark results now separated?

**Q35.** Explain the 5 distinct optimization search status codes (`STATUS_EXACT_OPTIMAL`, `STATUS_TRUNCATED_FEASIBLE`, `STATUS_TRUNCATED_INFEASIBLE`, `STATUS_PROVEN_INFEASIBLE`, `STATUS_GREEDY_FAILURE`). Why is it vital never to report a truncated search as "optimal"?

---

### Answers

**A26.**
- **Atomicity** is the "A" in ACID (Atomicity, Consistency, Isolation, Durability). It dictates that a database transaction must execute as an indivisible unit: either all modifications succeed, or none do.
- In CartIQ, checkout requires: 1) creating the `Order` record, 2) creating multiple `OrderItem` records, 3) decrementing stock for each product, and 4) clearing the user's cart.
- Without `transaction.atomic()`, if stock decrement succeeds for product 1 but fails for product 2 (e.g. sudden stockout or network crash), product 1's stock would remain decremented without an order being recorded, or an order would be created without stock being reduced, corrupting database consistency. Inside `transaction.atomic()`, any exception triggers an immediate `ROLLBACK`.

**A27.**
- A **race condition** occurs when two concurrent requests read the same initial stock (e.g. stock=1), both pass validation, and both decrement stock, resulting in stock = -1 (overselling).
- In SQLite, `select_for_update()` is largely a no-op because SQLite does not support row-level locking.
- CartIQ solves this at the database engine level using an atomic **Compare-and-Swap (CAS)** update:
  `Product.objects.filter(pk=p.pk, stock__gte=qty).update(stock=F('stock') - qty)`
- This executes a single atomic SQL statement (`UPDATE shop_product SET stock = stock - 1 WHERE id = ? AND stock >= 1`). If another thread took the last unit first, the `stock >= 1` predicate fails and `rows_updated == 0`. CartIQ detects this and immediately raises an exception that rolls back the entire checkout transaction.

**A28.**
- An **idempotency key** is a unique client-generated token (UUID) representing an individual intent to perform a mutating action. An idempotent operation produces the exact same outcome regardless of how many times it is called.
- When `/checkout/` renders, a unique `idempotency_key` is embedded in the form.
- When `/checkout/confirm/` is submitted:
  1. It checks `Order.objects.filter(user=request.user, idempotency_key=key).first()`.
  2. If an order with that key already exists, CartIQ does NOT re-process the cart, re-decrement stock, or create a duplicate order. Instead, it gracefully redirects directly to `/checkout/success/<existing_order.id>/`.
  3. This completely prevents duplicate orders and accidental double-charges.

**A29.**
- E-commerce catalogues are mutable: products are renamed, prices fluctuate with inflation or promotions, categories are reorganized, and discontinued items may be deleted.
- If `OrderItem` only had a ForeignKey to `Product`, viewing an order from 6 months ago would dynamically recalculate the receipt using *today's* price and *today's* name, violating accounting principles, tax audits, and legal contracts.
- By copying immutable snapshots (`price_at_purchase`, `product_name`, `product_sku`, `category_name`) onto `OrderItem` at checkout time, the historical record remains completely frozen forever, regardless of future catalogue edits.

**A30.**
- **Potential Savings**: The money a customer *could* save right now by accepting the CartIQ Optimizer's recommended substitutions on their active draft cart:
  $$\text{Potential Savings} = \text{Current Cart Total} - \text{Optimizer Proposed Total}$$
- **Realized Savings**: The actual, cumulative money the customer saved when they accepted optimization proposals and completed checkout:
  $$\text{Realized Savings} = \sum_{\text{All Orders}} \text{order.savings_realized}$$
- On the `/analytics/` dashboard, both metrics are presented side by side, allowing shoppers to see their historical efficiency and motivating them to optimize future carts.

**A31.**
- **SQLite Concurrency**: SQLite employs database-level file locking. A write operation acquires an exclusive lock on the entire `.sqlite3` database file. While multiple readers can read concurrently (especially in WAL mode), only one writer can write at any moment. High concurrent checkouts will queue or raise `OperationalError: database is locked`.
- **Portability**: CartIQ encapsulates all database interactions through Django ORM idioms (`transaction.atomic()`, `F()` expressions, conditional `.update()`, `select_for_update()`). Migrating to PostgreSQL or MySQL requires only changing `DATABASES['default']` in `settings.py`—zero application code changes are needed.

**A32.**
- The brute-force reference solver (`_solve_brute_force_reference`) generates the complete Cartesian product across all eligible category candidates without any pruning, evaluates every combination, filters by budget and compatibility, and identifies the exact global optimum.
- By running unit tests comparing `_solve_backtracking` against `_solve_brute_force_reference` on small catalogues, we mathematically verified that the branch-and-bound bounding heuristics prune non-optimal and invalid branches without ever pruning a branch containing the true global optimum.

**A33.**
- **The Bug**: An earlier draft assumed categories were ordered with all essential categories first, pruning using `essential_cats[cat_idx:]`. If essential and optional categories were interleaved (e.g. `[Laptop (E), Bag (Opt), Mouse (E), Hub (Opt)]`), advancing past `cat_idx=1` (Bag) would mistakenly skip the remaining cost requirement of Mouse.
- **The Invariant Fix**: The remaining essential cost must be dynamically calculated as the set difference:
  `uncovered_essentials = essential_slugs - covered_slugs`
  Then, we verify that `uncovered_essentials` is a subset of the unvisited category slots:
  `if not uncovered_essentials.issubset(future_categories): return  # Prune!`
  And bound remaining cost by:
  $$\text{Min Remaining} = \sum_{c \in \text{uncovered\_essentials}} \min_{p \in D_c}(\text{price}(p))$$
  This is mathematically invariant to any ordering or permutation of categories.

**A34.**
- **Dimensional Inconsistency**: `max_savings` measures currency saved in Indian Rupees (₹), `max_suitability` measures dimensionless performance utility points (0–300+), and `balanced_value` measures a normalized 0–100 index.
- Averaging ₹14,200 with 61.6 points and 266 points produces a meaningless aggregate number ($\approx 4,842$) that has no physical or mathematical meaning.
- CartIQ's refactored benchmark reports each strategy's performance separately with clear units and brackets, upholding strict scientific integrity.

**A35.**
- `STATUS_EXACT_OPTIMAL`: The entire search space was explored (or proven bounded), mathematically guaranteeing the global optimum.
- `STATUS_TRUNCATED_FEASIBLE`: Search reached safety limits (node limit or timeout); a valid setup satisfying all constraints was found, but a better one might exist in unvisited branches.
- `STATUS_TRUNCATED_INFEASIBLE`: Search reached limits without discovering any valid setup; feasibility in unvisited branches is unknown.
- `STATUS_PROVEN_INFEASIBLE`: Search exhaustively proved that no combination can satisfy the essential categories, budget, and compatibility constraints.
- `STATUS_GREEDY_FAILURE`: Greedy heuristic failed to find a valid combination due to myopic early choices, even though a feasible solution may exist.
- Claiming global optimality on a truncated search is academically dishonest and could lead shoppers to believe no better setup exists.

---

## Phase 07 — Premium Product Experience & Frontend Engineering

### Questions (attempt before reading answers)

**Q36.** What is a design token and why did CartIQ establish a dedicated design system (`DESIGN_SYSTEM.md` and CSS custom properties) rather than relying on unconstrained, ad-hoc Bootstrap utility classes?

**Q37.** What are the WCAG 2.1 AA contrast requirements for normal text, large text, and interactive user interface components? How does CartIQ guarantee compliance across its color palette?

**Q38.** Explain what the `prefers-reduced-motion` CSS media query does. Why is it an essential accessibility requirement, and how does CartIQ's stylesheet implement it?

**Q39.** In a dynamic web application, what problem do ARIA live regions (`aria-live="polite"`, `aria-atomic="true"`) solve for visually impaired users using screen readers? Give two examples from CartIQ.

**Q40.** Why did CartIQ replace external placeholder image services with custom SVG vector schematics (`laptop.svg`, `bag.svg`, etc.) stored directly in `shop/static/shop/img/`? Discuss offline reliability, DPI scaling, and latency.

**Q41.** Explain the cognitive purpose and UI threshold logic of CartIQ's multi-stage budget progress bar in `cart.html` (< 75% Safe, 75–90% Warning, 90–100% Caution, > 100% Danger).

**Q42.** How does CartIQ implement "Explainable AI" in the user interface rather than presenting recommendations as a mysterious black box? What information is surfaced in the score breakdown modal?

**Q43.** In the Decision Studio (`goal_builder.html`), what state space telemetry is surfaced to the shopper upon completing an optimization search, and why is this valuable for academic evaluation?

**Q44.** When stock is exhausted by a concurrent checkout, how does CartIQ translate database-level transaction rollback into a clear, non-cryptic user interface notification?

**Q45.** How does CartIQ prevent accidental double-submission of orders on the frontend during high-latency network calls, and how does the server-side idempotency mechanism act as a failsafe?

---

### Answers

**A36.**
- **Design tokens** are named entities that store visual design attributes (such as colors, spacing, border radii, shadows, and font weights) in a centralized, machine-readable format.
- In CartIQ, design tokens are implemented as CSS custom properties (`--primary: #6366F1`, `--bg-dark: #111827`, `--bg-body: #F8FAFC`, `--radius-md: 0.5rem`, etc.) inside `:root` in `cartiq.css`.
- Centralized tokens ensure brand cohesion, maintainable global theming, consistent interactive states (`:hover`, `:focus-visible`), and predictable visual rhythm throughout all Django templates.

**A37.**
- **WCAG 2.1 Level AA Requirements**:
  1. **Normal text** (< 18pt or < 14pt bold): Minimum contrast ratio of **4.5:1** against its background.
  2. **Large text** (>= 18pt or >= 14pt bold): Minimum contrast ratio of **3.0:1**.
  3. **UI components & graphical objects** (form inputs, buttons, borders): Minimum contrast ratio of **3.0:1** against adjacent background colors.
- In CartIQ, text on Canvas (`#F8FAFC`) uses Graphite `#111827` (contrast ratio **15.4:1**, far exceeding the 4.5:1 threshold). Subdued text uses `#64748B` (contrast ratio **4.7:1**). Interactive primary buttons use Indigo `#6366F1` with crisp `#FFFFFF` text (contrast ratio **4.75:1**).

**A38.**
- The `@media (prefers-reduced-motion: reduce)` media query detects if the user has enabled a system setting indicating that they minimize non-essential motion or animations.
- Motion sensitivity and vestibular disorders can cause dizziness, nausea, or migraines when users encounter abrupt animations, sliding drawers, or parallax effects.
- CartIQ includes a global accessibility override in `cartiq.css`:
  ```css
  @media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
      animation-duration: 0.01ms !important;
      animation-iteration-count: 1 !important;
      transition-duration: 0.01ms !important;
      scroll-behavior: auto !important;
    }
  }
  ```
  This immediately disables CSS transitions, pulse effects, and sliding modals for users who request reduced motion, while preserving full visual functionality.

**A39.**
- When JavaScript asynchronously updates DOM elements via `fetch()` without a full page reload, screen readers do not automatically detect or announce the change unless the container is an **ARIA live region**.
- `aria-live="polite"` instructs the assistive technology to announce the update when the user finishes speaking, without interrupting ongoing speech. `aria-atomic="true"` ensures the entire updated message is read as a coherent whole rather than just fragmented text additions.
- Examples in CartIQ:
  1. The live shopping cart count badge in `base.html` updates asynchronously when an accessory is added or deleted.
  2. The budget utilization gauge and customer lock toggles in `cart.html` announce modified totals and lock state confirmations dynamically.

**A40.**
- Relying on external image URLs or services introduces:
  1. Vulnerability to network failures, rate limiting, and zero-connectivity presentation environments (crucial for college offline vivas).
  2. Layout shifts and latency while raster images download.
  3. Blurry artifacts on high-DPI (Retina) displays.
- CartIQ crafted 8 lightweight, standalone vector SVGs (`laptop.svg`, `bag.svg`, `mouse.svg`, `hub.svg`, `storage.svg`, `charger.svg`, `cable.svg`, `cartiq-logo.svg`) stored locally in `shop/static/shop/img/`.
- SVGs scale infinitely to any display resolution without losing crispness, have zero network dependencies, and render in under 1ms with minified file footprints (< 2KB each).

**A41.**
- Shopping with an absolute budget creates cognitive anxiety. Showing a raw numeric difference alone forces users to perform mental subtraction.
- The multi-stage budget progress bar in `cart.html` visually maps spending into four intuitive cognitive zones:
  1. **Safe (< 75%, Success Green `#059669`)**: Ample headroom remains; encourages considering recommended accessories.
  2. **Moderate / Warning (75%–90%, Accent Blue `#6366F1`)**: Budget is efficiently utilized; shopping goal is nearing completion.
  3. **Caution (90%–100%, Warning Amber `#D97706`)**: Dangerously close to budget ceiling; alerts the user before adding expensive accessories.
  4. **Over-budget (> 100%, Danger Red `#DC2626`)**: Budget ceiling exceeded; triggers immediate prompt to run the CartIQ Optimizer or remove non-essential items.

**A42.**
- Black-box recommender systems merely output an unranked or ranked list without justifying *why* an item was selected, diminishing user trust and frustrating academic examiners.
- CartIQ implements **Explainable AI (XAI)** principles by surfacing:
  1. Clear badges indicating which compatibility requirements were verified (e.g. "USB-C Compatible", "15.6-inch Sleeve Fit").
  2. The exact mathematical scoring formula:
     $$\text{Score } S = 0.40 \cdot C + 0.25 \cdot P + 0.20 \cdot B + 0.15 \cdot R$$
  3. A clickable **"Why this score?"** modal showing the itemized component values: normalized compatibility ($C=100$), rule priority ($P \in [0, 100]$), budget headroom ($B \in [0, 100]$), and normalized customer rating ($R \in [0, 100]$).
  4. Explicit before-and-after substitution tables in the Cart Optimizer modal comparing old price, proposed price, and exact net savings in ₹.

**A43.**
- The Decision Studio displays real-time combinatorial search telemetry in an audit card immediately following optimization:
  1. **Nodes Explored**: The exact count of recursive state evaluations traversed before terminating (demonstrating how branch-and-bound pruning eliminated billions of redundant subtrees).
  2. **Execution Time (ms)**: The CPU duration of the search run.
  3. **Algorithm Selected**: Greedy heuristic vs Bounded Backtracking.
  4. **Search Outcome Status**: Distinct color-coded badge (`STATUS_EXACT_OPTIMAL`, `STATUS_TRUNCATED_FEASIBLE`, `STATUS_PROVEN_INFEASIBLE`, or `STATUS_GREEDY_FAILURE`).
- This makes the algorithmic process transparent and provides empirical proof during academic defense.

**A44.**
- When two users attempt to purchase the last available unit of a product simultaneously, one transaction succeeds while the second fails the Compare-and-Swap conditional update (`Product.objects.filter(..., stock__gte=qty).update(...)`), raising an `OutOfStockError` and triggering a database transaction `ROLLBACK`.
- The view catches this exception, restores the user's cart intact, and redirects back to `/cart/` with a prominent Django warning message:
  `"Item [Product Name] ran out of stock before your checkout completed. Your card was not charged and no order was created."`
- The user is spared a cryptic 500 Internal Server Error page and can immediately swap the out-of-stock item or re-run the optimizer.

**A45.**
- **Frontend Layer**: When the customer clicks "Place Order", JavaScript listens to the submit event, disables the submit button (`btn.disabled = true`), and changes the button text to a loading spinner (`"Securing Inventory & Processing..."`). This physically stops impatient users from triggering multiple HTTP requests on high-latency connections.
- **Server Failsafe Layer**: If an impatient user bypasses the JavaScript disablement (e.g. pressing browser Refresh or submitting via curl), the server checks the unique `idempotency_key` embedded in the form. If an `Order` with that key already exists, the server short-circuits execution, creates zero new orders, decrements zero inventory, and safely redirects to the existing order confirmation page.
