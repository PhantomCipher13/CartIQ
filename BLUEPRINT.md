# CartIQ master blueprint

## Identity
Academic title: CartIQ — Intelligent Product Recommendation and Cart Optimization System Using Python and Full Stack Web Technologies.
Tagline: Shop smarter. Spend better. Demo domain: fictional electronics retailer, with laptop and accessory compatibility as the primary scenario. Name is an academic working title, not trademark-cleared.

## Problem and scope
A shopper selecting multiple products must balance price, stock, compatibility and usefulness. The application recommends explainable, compatible accessories within budget and proposes cheaper alternatives when an existing cart exceeds budget. The consumer controls final changes. It is not a claim to be the world's first recommendation engine or a production payment platform.

V1 must ship: registration/login/logout, catalogue/search/filter/detail, cart quantities and budget, curated compatibility rules, Pandas ranking, budget and stock validation, greedy substitution, jointly affordable bundles, confirmation, mock order/history, default Django Admin, analytics and testing. Product locking is included in V1 to preserve the primary item. V1.1 if time permits: goal-based setup and savings/balanced/quality strategy comparison. V2 after stable V1: independently evaluated optional model and reusable merchant engine prototype. No cross-store price claims, live scraping or real checkout.

## Architecture
Browser -> Django URL -> authenticated view / form validation -> ORM -> service functions (pure data where possible) -> JsonResponse / Django template -> JavaScript DOM. Browser sends product ID, quantity, budget or selected proposal; server calculates prices and never trusts derived client fields. Read-only recommendation GET; POST for cart mutations, optimize preview (read-only logically, but request parameters/proposal storage), accept, checkout. Separate score calculation from eligibility and from database access. Use ordinary Django views, not DRF.

## Suggested repository
```
AGENTS.md
BLUEPRINT.md
PROGRESS.md
manage.py
cartiq/settings.py, urls.py, wsgi.py
shop/models.py, admin.py, forms.py, urls.py, views.py
shop/services/{compatibility,recommendation,optimization,analytics}.py
shop/management/commands/seed_demo.py
shop/templates/shop/{base,home,products,product_detail,cart,orders,order_detail}.html
shop/static/shop/{css,js,images}/
shop/tests/{test_models,test_cart,test_recommendation,test_optimization,test_views,test_checkout}.py
datasets/{products,compatibility,rules}.csv
docs/{LEARNING,VIVA,ARCHITECTURE,DEMO}.md
requirements.txt
README.md
```

## Database design
| Entity | Core fields/constraints |
|---|---|
| User | Django built-in user; password hashing and login |
| Category | name unique, slug unique |
| Product | SKU unique, category FK, name, brand, price Decimal(positive), stock nonnegative integer, rating 0–5, image path, role (primary/accessory), attributes JSON (port, size, etc.), active |
| Cart | user OneToOne for active cart, budget positive or null before setup, updated_at |
| CartItem | cart FK, product FK, quantity positive, locked bool; unique(cart,product) |
| Compatibility | primary FK, accessory FK, allowed bool, reason; unique pair, no self link; default deny unknown |
| RecommendationRule | source product FK, target product FK, priority 0–100, reason; unique directed pair, no self link |
| Order | user FK, total Decimal, budget snapshot, status, created_at |
| OrderItem | order FK, product FK (protect or documented deletion behavior), product name/SKU snapshot, unit price Decimal, quantity |

Choose explicit accessory-to-primary requirements. A candidate must be compatible with all relevant locked primary products; define relevance by supported category/target use, and don't treat unrelated products as necessarily compatible. For initial demo restrict to one primary laptop per cart; reject or clearly report unsupported multiple-primary optimization. Curate alternatives of same category, compatible with the preserved primary, not already in the cart; preserve quantity, roles and user locks. Use database constraints plus form/service validation. Admin should validate cross-field relationship rules as well.

## Data plan
Start with 12–20 fictional products, 3–5 categories (laptops, mice, bags, hubs, storage), 25 curated directed relationships. Later expand to 60 products and 80+ rules only after tests. Include explicit compatible, incompatible and unknown examples; ratings synthetic. Seed command idempotent using SKU keys, no delete of user data. Keep datasets, provenance and licence notes. Examples: laptop L1 USB-C 15.6 inch ₹50,000; mouse M1 ₹800 / M2 ₹3,000; bag B1 ₹1,200 / B2 ₹4,000; hub H1 ₹1,500; Lightning-only cable and 13-inch bag incompatible with L1. Ensure any price-based example is reproducible from seed data.

## Recommendation engine V1
Input: cart snapshot, budget, candidates, compatibility and rule records. Validate budget >0; compute remaining paise = budget - sum(qty*price). Empty cart -> prompt; no budget -> request budget; remaining <=0 -> no add-on recommendations (optimizer separately). Build candidate records only for curated relevant rule matches. Filter out inactive, stock<1, already-in-cart, incompatible/unknown, price>remaining; reject invalid ratings/priorities. Consolidate duplicate candidate rule matches deterministically (highest priority, then stable source ID; preserve source reasons). Use Pandas DataFrame for filtering and ranking. Score 0–100:
- C=100 after compatibility gate (constant, does not discriminate among eligible items).
- P=priority in [0,100], administrator-curated.
- B=100*(remaining-price)/remaining; intentionally favors cheaper items, not a quality metric.
- R=20*rating; rating in [0,5].
- S=.40*C+.25*P+.20*B+.15*R; sort score desc, price asc, SKU asc. Return top five and reasons, breakdown and rejected counts (no private data). Use float only for dimensionless score, not money. Do not describe score as probability.
Worked example: remaining ₹10,000, mouse ₹800, priority 90, rating 4.5: C100, B92, R90, S=94.4. Hub ₹1,500, P80, rating 4.6: B85, R92, S=90.8. Mouse ranks first. Verify formula in tests. Bundle picks from eligible ranked products while reducing remaining budget and checking combined stock and compatibility; cannot blindly combine top five. Label as greedy selection.

## Optimization
When cart total exceeds budget, identify unlocked accessory items; enumerate cheaper compatible alternatives of same category and sufficient stock for quantity. Compute savings = (old_price-new_price)*qty; prioritize larger savings, then better score, then stable SKU. Recompute candidates after each chosen substitution, respecting remaining stock and avoiding duplicate target products. Stop when budget met or no candidate; return original/proposed lines, savings, remaining, feasibility, explanation and changed lines; do not mutate cart. Protect primary item regardless of lock flag. If cannot satisfy budget, show best effort and residual shortfall, never imply feasible. On acceptance recalculate from fresh database state; reject stale proposals and require fresh preview. Use server-stored session snapshot or signed identifier with ownership and version check; avoid trusting arbitrary proposed prices. Checkout atomic, recalculate totals and stock, verify compatibility for relevant accessories, require budget and nonempty cart. No real payment.

Demo: ₹50,000 laptop + ₹3,000 mouse + ₹4,000 bag = ₹57,000, budget ₹55,000. Greedy highest savings first changes bag to ₹1,200 (savings ₹2,800), total ₹54,200 and stops. A max-savings variant could also change mouse, total ₹52,000. This resolves the difference between professor's illustrative ₹52,000 and stop-when-feasible algorithm. Explain the policy explicitly.

## JSON contract (proposed)
GET /recommendations/ -> {status, cart_total_paise, budget_paise, remaining_paise, recommendations:[{sku,name,price_paise,score,components,reason}], rejected_counts}. Errors use appropriate HTTP status and safe message. No Decimal float conversion. POST cart updates include product ID/quantity/budget only; send CSRF token via template and Fetch. Preview returns proposal_id, original/proposed totals, feasible, changes, explanation. Accept uses proposal_id only. Distinguish expected invalid input (400), unauthenticated (login redirect or documented JSON 401), forbidden (403/404), stale stock or proposal (409). Avoid leaking other users' records. JS handles non-OK response and non-JSON login redirects; insert untrusted text using textContent.

## UI
Premium calm electronics design: white/off-white canvas, charcoal type, restrained blue accent, clean grids, consistent design tokens, locally stored product images or placeholders with alt text. Home, catalogue, product details, cart/decision panel, order confirmation/history. Budget meter, recommendation reasons, before/after card and clear confirmation action are hero features. Use Bootstrap layout and custom CSS, not another framework. Optional Plotly budget/category/score charts with accessible text alternative; no fake metrics. Analytics are current cart metrics, not real customer conversion. Responsive keyboard accessible UI; avoid excessive animation.

## Verification and delivery
Minimum tests: valid/invalid registration, isolation of carts/orders, stock and quantity, invalid budget, zero/empty budget, exact budget boundary, duplicate products, incompatible and unknown, deterministic ranking, score math, bundle combined budget, locked item protected, greedy feasibility and impossible case, stale proposal, no automatic mutations, malicious price ignored, checkout inventory updates and rollback, CSRF, empty analytics, seed idempotency. Run Django check, migrations check and test suite. Manual demo on desktop and mobile. Maintain docs for known limitations and actual results. No guaranteed sales improvement.

## V2 innovation gate
After release tag, try goal-based setup (one product per requested category with priority/locks), compare greedy vs bounded exhaustive search on a small catalogue. Compare objectives (min cost satisfying essentials vs maximize documented suitability within budget); count feasible combinations, runtime and constraints, not speculative quality. Optional Decision Tree on independently labelled suitability examples, split by customer scenario to avoid leakage, compare against baseline on same held-out cases using precision@k and classification metrics; keep constraints outside model. No external AI API. Remove feature if no defensible value. B2B extension: isolate tenant/catalog identifiers and service interface; prototype only, no claim production readiness.

## Sources
Faculty PDF: CartIQ_Project_Guidance_Vishal_Acharya.pdf (pages 2–15; provided by student). See LEARNING_HANDBOOK.md for official documentation links. The schema and algorithms here are proposed adaptations, not faculty-mandated exact implementation.
