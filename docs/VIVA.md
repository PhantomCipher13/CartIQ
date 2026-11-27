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
---
---

## Phase 00 — Answers

*(Read only after attempting the questions yourself.)*

---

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

## Phase 01 — Django and Relational Data
*(to be filled after Phase 01 is approved and completed)*

## Phase 02 — Catalogue and Authentication
*(to be filled after Phase 02 is approved and completed)*

## Phase 03 — Cart and Budget
*(to be filled after Phase 03 is approved and completed)*

## Phase 04 — Compatibility and Ranking
*(to be filled after Phase 04 is approved and completed)*

## Phase 05 — Optimization and Bundles
*(to be filled after Phase 05 is approved and completed)*

## Phase 06 — Checkout and Analytics
*(to be filled after Phase 06 is approved and completed)*
