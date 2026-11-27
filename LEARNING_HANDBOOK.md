# CartIQ learning handbook

Read the corresponding section before each phase. Examples are instructional snippets, not a complete application. Type them yourself and predict outputs before running. Use actual project code for final viva.

## 00 — Python fundamentals
A list holds ordered items, a dictionary maps unique keys to values, a set efficiently tests membership and removes duplicates. `cart = {'L1': 1, 'M1': 2}` maps SKU to quantity; `in_cart = set(cart)` gives unique SKUs. For N products and M cart products, a naive nested scan is O(N*M); set lookup average O(1). Sorting K eligible candidates O(K log K).
```python
products = {'L1': {'price': 5000000}, 'M1': {'price': 80000}}
cart = {'L1': 1, 'M1': 2}
total = sum(products[sku]['price'] * qty for sku, qty in cart.items())
print(total)  # 5160000 paise = ₹51,600
```
A function receives input and returns output; pure functions don't mutate external state and are easier to test. `try/except` catches expected failures (e.g., ValueError converting input), not every exception indiscriminately. OOP bundles data and behavior; class is blueprint, object is instance; inheritance extends shared behavior, polymorphism uses one interface for different implementations. Do not invent inheritance merely to satisfy a buzzword.
Exercise: reject negative quantity, missing SKU and empty cart; add a test for two units.

## 01 — Django and relational data
Django uses Model-Template-View: model describes stored data, template renders HTML, view receives requests and returns responses. URL configuration maps a route to view. ORM converts Python query operations to database SQL. SQLite is a file-based relational DB suitable for a local demo. A primary key uniquely identifies a row; FK refers to another table; one-to-many Category->Product; CartItem joins Cart and Product with quantity; rule has two Product FKs with different roles. A unique constraint prevents duplicate SKU even if forms fail; forms/service validation gives friendly errors. `save()` alone does not automatically call full_clean. Use DB constraints for invariants.
```python
# illustrative Django model field
price = models.DecimalField(max_digits=10, decimal_places=2)
# queryset example
Product.objects.filter(active=True, stock__gt=0).order_by('price')
```
`makemigrations` generates schema change files; `migrate` applies them; migration files are version-controlled. `Decimal('0.1') + Decimal('0.2')` equals Decimal('0.3'); binary floats may not equal 0.3 exactly. For comparisons in the engine, integer paise is convenient. Do not use `Decimal(0.1)` for money.
Commands (Windows, from repo root after setup): `.venv\Scripts\python.exe manage.py check`, `... manage.py makemigrations --check --dry-run`, `... manage.py migrate`, `... manage.py test` (replace ellipses with interpreter path).
Exercise: draw an ER diagram; explain why an order item stores price snapshot.

## 02 — Request lifecycle
Browser GET /products/ -> URL dispatcher -> view validates query -> ORM -> template -> HTTP response. POST changes state, not GET. Django auth hashes passwords and stores authentication in session; browser receives session cookie. Authorization asks whether user may access a particular object; authentication asks who they are. Template autoescaping reduces XSS; do not mark untrusted content safe.
Exercise: trace one search query, then explain what changes if request is unauthenticated.

## 03 — JSON, Fetch and money
Cart total = sum(unit price * qty); remaining = budget - total; utilization = total/budget*100 only when budget >0. Example budget ₹60,000, total ₹50,000: remaining ₹10,000, utilization 83.33%. Over budget is a draft state, not confirmation to buy. Frontend sends SKU/quantity, never trusted prices. CSRF token protects authenticated browser POST against forged cross-site requests. JS validation helps UX but server validation is mandatory.
```javascript
async function loadRecommendations() {
  const response = await fetch('/recommendations/');
  if (!response.ok || !response.headers.get('content-type')?.includes('application/json')) {
    throw new Error('Unable to load recommendations');
  }
  const data = await response.json();
  return data.recommendations;
}
```
A mutation uses POST, JSON body if appropriate, and a valid CSRF header; exact code depends on project view contract. Insert user-generated strings with textContent, not innerHTML.
Exercise: use browser network tools to inspect a request and response, explain status 200 vs 400 vs 403 vs 409.

## 04 — Pandas and weighted ranking
DataFrame is a table of rows and columns. Boolean masks filter; `&` combines masks and parentheses matter. Example (run after Pandas installed):
```python
import pandas as pd
rows = [dict(sku='M1', price=80000, stock=4, compatible=True, priority=90, rating=4.5),
        dict(sku='H1', price=150000, stock=2, compatible=True, priority=80, rating=4.6),
        dict(sku='X1', price=5000, stock=0, compatible=True, priority=100, rating=5)]
remaining = 1000000
frame = pd.DataFrame(rows)
f = frame[(frame.stock > 0) & frame.compatible & (frame.price <= remaining)].copy()
f['budget_score'] = 100 * (remaining - f.price) / remaining
f['score'] = 40 + .25*f.priority + .20*f.budget_score + .15*(20*f.rating)
print(f.sort_values(['score','price','sku'], ascending=[False,True,True])[['sku','score']])
```
Expected M1 94.4, H1 90.8; X1 excluded. Full app also filters active, positive price, already selected, explicit relationship, validates fields and handles empty frames. `copy()` makes an independent frame for assigning derived columns. `to_dict(orient='records')` converts to row dictionaries. Compatibility is mandatory (all eligible C=100); ranking depends on priority, affordability and rating. Budget score prefers lower price; no claim score is probability. Rules do not learn from data. If new product has no curated relationship, don't recommend until approved.
Exercise: compute score manually for price ₹2,000, remaining ₹10,000, priority 80, rating 4: 40+20+16+12=88. Change priority and observe order.

## 05 — Greedy and optimization
A greedy algorithm makes locally best choices, not necessarily a globally best solution. Define objective: get within budget while preserving primary and locked items, choose largest available savings first; stop when feasible. Original laptop 50,000 + mouse 3,000 + bag 4,000 = 57,000. Budget 55,000. Bag alternative 1,200 saves 2,800 -> 54,200 -> stop. Mouse replacement too would make 52,000 but isn't required by this policy. If the goal were maximum savings, different policy. Preview != apply; on acceptance recheck current stock/price/budget and cart version. A bundle must be collectively affordable; two items ₹600 each individually fit ₹1,000 but not together.
Greedy counterexample for value: budget 10, item A costs 6 and utility 9; B and C cost 5 each and utility 8 each. Greedy by largest individual utility picks A (9), B+C yields 16. Exhaustive enumeration is exact for defined small search space but grows multiplicatively (5 choices in 6 categories -> 5^6=15,625 combinations). Don't claim exact optimality beyond implemented bounded search.
Exercise: lock the bag, rerun by hand; determine whether mouse alone meets budget. Test an impossible budget below laptop price.

## 06 — Checkout, transactions, analytics
Atomic transaction means all operations commit together or roll back. Use atomic order creation, stock update and cart clear. Check price/stock again, never rely on stale preview; concurrent requests and SQLite locking are limitations. Snapshot unit price on order item so historical total doesn't change when catalogue price changes. Idempotency prevents repeat order when user double-clicks. Analytics: category spend = sum(quantity*price) by category; savings = old total - proposed total. No denominator when budget zero; label demo data.
Exercise: simulate a failing stock check and verify no partial order; explain rollback.

## 07–09 — UX, testing, Git and demo
Semantic HTML and labels help accessibility; use CSS custom properties for consistency; Bootstrap grid adapts viewport; media queries and reduced-motion preference improve usability. Unit test pure ranking and optimization; integration test URL/view/ORM/auth; manual UI test actual browser. Example unittest:
```python
from unittest import TestCase
class BudgetTest(TestCase):
    def test_remaining(self):
        self.assertEqual(6000000 - 5000000, 1000000)
```
Meaningful app tests call real functions, not only trivial arithmetic. Arrange input, act, assert expected output. Test boundary equality, invalid values and authorization. Git commit records snapshot; inspect `git status`, `git diff`, `git log --oneline`; no destructive reset or force push. Never commit secrets or runtime DB. Explain observed results vs targets.
Exercise: modify one rule, predict recommendation change, run regression suite, show diff and restore through a reviewed commit if needed.

## 10 — Optional ML and research
A Decision Tree classifier learns splits of numerical/categorical encoded features to reduce impurity. Gini = 1 - sum(p_i^2); a 50/50 binary node gives 0.5, a pure node 0. Max depth/min leaf size limit overfitting. Training labels should be independently assigned suitability judgments (not generated from the exact baseline rule). Features could include budget share, rating, curated accessory priority and preference match; document their meanings. Split by scenario/user groups before fitting preprocessing to avoid leakage. Use shallow tree, fixed seed, compare on same held-out candidates. Classification accuracy=(TP+TN)/all; precision=TP/(TP+FP); recall=TP/(TP+FN); handle zero denominator; precision@k is relevant suggestions / k returned (state convention if fewer). Report class balance, confusion matrix and actual dataset counts. Do not call classifier probability calibrated or claim real customer prediction from synthetic data. Use model only after hard filters, never let it authorize checkout. Store trusted local model and exact dependency versions; loading arbitrary serialized models is unsafe. If model adds no value, retain baseline. No need to implement ML for academic approval.
Exercise: draw tree with four labelled cases, calculate root Gini and one split; explain overfit and leakage. Compare rule and ML precision@k on held-out scenarios rather than training accuracy.

## Official study references
- Antigravity workspace rules: https://antigravity.google/docs/rules/
- Django 5.2 tutorial: https://docs.djangoproject.com/en/5.2/intro/tutorial01/
- Django models: https://docs.djangoproject.com/en/5.2/topics/db/models/
- Django testing: https://docs.djangoproject.com/en/5.2/topics/testing/
- Django CSRF: https://docs.djangoproject.com/en/5.2/howto/csrf/
- Pandas indexing: https://pandas.pydata.org/docs/user_guide/indexing.html
- Pandas sorting: https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.sort_values.html
- Python tutorial: https://docs.python.org/3/tutorial/
- Fetch: https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch
- Scikit-learn tree guide (optional): https://scikit-learn.org/stable/modules/tree.html
- Faculty PDF, pages 2–15, especially 8–11 for algorithms/validation; supplied separately by student.
