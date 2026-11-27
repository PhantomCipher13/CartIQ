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

### try / except — expected errors vs unexpected errors

```python
# Catch only the specific, expected error
try:
    qty = int(user_input)
except ValueError:
    print("Please enter a whole number.")

# DO NOT catch everything — hides real bugs
try:
    result = compute_something()
except Exception:   # ← too broad; don't do this
    pass
```

In `phase00_filter.py`, we raise `ValueError` for:
- Empty cart
- Unknown SKU
- Zero or negative quantity
- Zero or negative budget

We do NOT raise an exception for "no items accepted" — that is a valid result
(e.g., remaining budget is zero).

---

### Git basics (Phase 00 introduced)

```
git init             → create a new local repository
git status           → see which files are staged/unstaged
git add <file>       → stage a file for commit
git diff             → see unstaged changes
git commit -m "..."  → save a snapshot with a message
git log --oneline    → see commit history (compact)
```

**Rules for this project:**
- Never: `git reset --hard`, `git push --force`, commit `.venv/` or `db.sqlite3`
- Always: small commits after reviewing changes; meaningful commit messages
- Commit message format: `"Phase NN: brief description of change"`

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

## Phase 07 — UI and Accessibility
*(to be filled after Phase 07 is approved and completed)*

## Phase 08 — Testing and Release
*(to be filled after Phase 08 is approved and completed)*
