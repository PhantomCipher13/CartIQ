# CartIQ — Architecture and Design Decisions

> **Academic scope note:** CartIQ is a second-year B.Tech portfolio project
> demonstrating Python, Django and full-stack web development.
> It is a fictional electronics recommender — not a production payment platform.
> All products, prices and ratings are synthetic demo data.

---

## 1. System Overview

CartIQ lets a shopper build a cart, set a budget, and receive two services:

| Service | What it does |
|---|---|
| **Recommendation Engine** | Suggests compatible accessories not yet in cart, ranked by a weighted score, within remaining budget |
| **Cart Optimizer** | When cart total exceeds budget, finds cheaper alternatives for unlocked accessories using a greedy substitution algorithm |

---

## 2. High-Level Data Flow

```
Browser (HTML/CSS/Bootstrap 5 + Vanilla JS)
   │
   │  GET /products/          → HTML page (catalogue)
   │  POST /cart/add/         → JSON {product_id, qty}
   │  GET  /recommendations/  → JSON {accepted, rejected, scores}
   │  POST /cart/optimize/    → JSON proposal (read-only preview)
   │  POST /cart/accept/      → JSON {proposal_id}  (accept & apply)
   │  POST /checkout/         → HTML confirmation
   │
   ▼
Django URL dispatcher
   │
   ▼
Authenticated View (views.py)
   │  Validates all input server-side
   │  Scopes every query to request.user
   │  Never trusts client-supplied prices
   │
   ▼
Service layer  (shop/services/)
   │  recommendation.py  — pure filtering + Pandas ranking
   │  optimization.py    — greedy substitution algorithm
   │  analytics.py       — cart metrics, category spend
   │
   ▼
Django ORM  (models.py)
   │  Adapters keep raw DB access out of service functions
   │
   ▼
SQLite (db.sqlite3)   — development only; file-based relational DB
```

**Key rule:** GET requests read state, never mutate it.
POST requests mutate state and always require a valid CSRF token.

---

## 3. Entity-Relationship Overview

```
User (Django built-in)
  │  OneToOne
  ▼
Cart ──────────────── CartItem ──────── Product ──── Category
  │  (1 active cart    (qty, locked)    (SKU, price,    (name, slug)
  │   per user)                          stock, role,
  │                                      rating,
  │                                      attributes JSON)
  │
  │  ForeignKey
  ▼
Order ──────────────── OrderItem
  (total Decimal,       (product name snapshot,  ← price snapshot prevents
   budget snapshot,      unit price Decimal,         history corruption
   status, created_at)   quantity)                   when catalogue changes

─── Cross-product tables ───────────────────────────────────────────────────

Compatibility          RecommendationRule
  primary  → Product     source → Product
  accessory → Product    target → Product
  allowed bool           priority 0-100
  reason text            reason text
  unique(primary,        unique directed pair
         accessory)      no self-link
  no self-link

Default: if a (primary, accessory) pair is NOT in Compatibility → REJECTED
         "Unknown compatibility = not compatible" — default deny.
```

---

## 4. Monetary Value Design

| Context | Type | Reason |
|---|---|---|
| DB storage (price, total) | `DecimalField` / `Decimal` | Exact decimal representation; no float rounding |
| Ranking and comparisons | `int` paise (1 INR = 100 paise) | Integer arithmetic — exact, fast |
| JSON API | `int` paise | Documents schema; no float conversion risk |
| Display | Format as `₹{paise // 100:,}` | Only at the final rendering step |
| Score calculation | `float` | Dimensionless ranking number — not money |

**Never use `float` for monetary values.**
`Decimal('0.1') + Decimal('0.2') == Decimal('0.3')` ✅
`0.1 + 0.2 == 0.3` ❌  (binary float rounding)

---

## 5. Recommendation Engine — Score Formula

```
Eligibility gates (hard — all must pass, in order):
  1. role == 'accessory'
  2. not already in cart
  3. stock >= 1
  4. explicit compatible pair in Compatibility table
  5. curated rule exists in RecommendationRule
  6. price_paise <= remaining_paise

Scoring (soft — only for already-eligible items):
  C = 100          (compatibility constant — all eligible passed)
  P = priority     (0–100, administrator-curated)
  B = 100 × (remaining − price) / remaining   (affordability; cheaper = higher B)
  R = 20 × rating  (rating ∈ [0,5] → R ∈ [0,100])
  S = 0.40C + 0.25P + 0.20B + 0.15R

Sort: score DESC → price ASC → SKU ASC   (deterministic tie-breakers)
Return: top 5 accepted, all rejected with reasons, score breakdowns

Note: S is a heuristic ranking number, NOT a probability.
      Do not describe it as "AI prediction" or "likelihood."
```

---

## 6. Optimization Engine — Greedy Algorithm

```
Input: cart (with over-budget total), budget, locked items
Policy: protect primary product regardless of lock flag
        protect user-locked accessories
        only substitute unlocked accessories

For each unlocked accessory in cart (sorted: highest savings first):
    Find alternatives = same category, compatible with primary,
                        sufficient stock, not already in cart,
                        cheaper than current item
    If any alternative found:
        Choose best alternative (savings DESC → score DESC → SKU ASC)
        Apply substitution to proposal (do NOT mutate live cart yet)
        Recompute remaining budget
        If cart_total <= budget: STOP — feasible

Return: proposal (original vs proposed lines), feasible bool,
        total savings, residual shortfall if infeasible,
        human-readable explanation

Important: greedy finds A solution — not necessarily THE cheapest solution.
           Label clearly. Never claim global optimality.
```

---

## 7. Technology Stack

| Layer | Technology | Version target |
|---|---|---|
| Language | Python | 3.11.9 (verified installed) |
| Web framework | Django | 5.2 LTS |
| Database | SQLite (via Django ORM) | bundled with Python |
| Data processing | Pandas | 2.3.3 (verified installed) |
| Frontend | Bootstrap 5 + Vanilla JS | 5.3.x via CDN or local |
| Charts (optional) | Plotly | added only if approved |
| Auth | Django built-in | session + CSRF |
| Tests | Django TestCase + unittest | built-in |

No React, Node, DRF, external AI APIs, payment gateways or cloud services in V1.

---

## 8. Security Design Rules

| Rule | Reason |
|---|---|
| POST + CSRF for all mutations | Prevents cross-site request forgery |
| Server-side validation for every field | Client JS validation is UX-only |
| Never trust client-supplied prices | A malicious user could POST any price; server recalculates from DB |
| Scope all queries to `request.user` | Prevents user A reading user B's cart/orders |
| Use `textContent` not `innerHTML` for user strings | Prevents XSS injection |
| `atomic()` transactions for checkout | Prevents partial orders (stock updated but order not created, or vice versa) |
| Order items snapshot product name + price | Prevents historical totals changing when catalogue is edited |

---

## 9. Known Limitations (V1)

- SQLite is not suitable for concurrent production traffic; appropriate for single-user demo.
- Greedy optimizer does not guarantee minimum-cost solution.
- Compatibility rules are manually curated; unknown pairs are rejected (safe, not smart).
- Seed data is fictional and synthetic — do not present as real market data.
- No real payment processing — checkout is a mock confirmation only.
- One primary laptop per cart is assumed for optimization; multiple primaries are reported as unsupported.

---

## 10. V2 / Innovation Gate (future, after V1 release tag)

- Goal-based cart builder (one product per requested category)
- Strategy comparison: greedy vs bounded exhaustive search
- Optional Decision Tree ranking (independently labelled data only; rules always enforce hard constraints)
- B2B merchant engine prototype (isolated tenant identifiers)

These are behind feature flags or a separate branch. They do not affect V1 evaluation.
