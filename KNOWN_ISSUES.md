# CartIQ — Known Issues, Risk Matrix & Audit Findings

**Date**: 2026-11-30  
**Audit Conducted By**: Principal Software Engineer & QA Specialist  
**Repository**: CartIQ (`master` branch)

---

## 1. Audit Severity Summary

| Severity | Total Identified | Resolved in Audit / Phase 06 | Remaining / Scheduled |
|---|---|---|---|
| **Critical** | 0 | 0 | 0 |
| **High** | 2 | 2 (Resolved) | 0 |
| **Medium** | 5 | 4 (Resolved) | 1 (PostgreSQL for Prod) |
| **Low** | 3 | 2 (Resolved) | 1 (Truncated Search Flag) |

---

## 2. Issues Resolved in this Audit

### [HIGH-01] Quantity Exceeding Stock on Initial Cart Addition
- **Component**: `shop/views.py` (`cart_add`)
- **Vulnerability / Flaw**: When a product was added for the first time (`created == True`), the view checked `if not product.in_stock:` (checking `stock > 0`), but failed to check `if quantity > product.stock:`. An attacker or browser bug submitting `quantity=100` on a product with only 2 available units would succeed in creating a CartItem with 100 units.
- **Resolution**: Added explicit pre-creation check `if quantity > product.stock: return 400 JsonResponse`. Added automated regression test `test_cart_add_initial_quantity_exceeding_stock_rejected`.
- **Status**: **RESOLVED**.

### [HIGH-02] Cumulative Stock Depletion Blindspot in Bundle Addition
- **Component**: `shop/views.py` (`cart_add_bundle`)
- **Vulnerability / Flaw**: `cart_add_bundle` checked `prod.stock < qty` for the bundle item, but ignored existing quantities in the cart (`item.quantity`). If a customer already had 9 units of a mouse in their cart (total stock 10) and added a bundle containing 2 units of the same mouse, cumulative quantity became 11, exceeding stock.
- **Resolution**: Updated `cart_add_bundle` inside `transaction.atomic()` to map `existing_qtys = {item.product_id: item.quantity for item in cart.items.select_for_update()}` and strictly assert `prod.stock < (current_qty + qty)`. Added regression test `test_bundle_add_cumulative_stock_validation`.
- **Status**: **RESOLVED**.

### [MED-01] Goal Builder Cart Budget Desynchronization
- **Component**: `shop/views.py` (`cart_add_bundle`), `shop/templates/shop/goal_builder.html`
- **Issue**: When an authenticated user optimized a setup on the V2 Goal Builder (`/setup/builder/`), they entered a setup budget (e.g. ₹65,000). Clicking "Add Synthesized Setup to Cart" failed with HTTP 400 ("Please set a budget before adding a bundle.") if the user had not previously visited `/cart/` and explicitly submitted a budget.
- **Resolution**: Extended `cart_add_bundle` to accept an optional `budget_paise` parameter. If `cart.budget is None`, it automatically initializes the cart budget from the setup budget. Updated `goal_builder.html` to pass `budget_paise` and gracefully redirect unauthenticated users to `/login/?next=/setup/builder/`. Added test `test_bundle_add_with_budget_paise_initializes_unset_cart_budget`.
- **Status**: **RESOLVED**.

### [MED-02] Missing Pinned Dependency Manifest
- **Component**: Project Root (`requirements.txt`)
- **Issue**: Dependencies were installed in `.venv` but lacked a frozen `requirements.txt` manifest, risking dependency drift during onboarding or model handover.
- **Resolution**: Generated `requirements.txt` with exact tested and verified LTS packages (`Django==5.2.19`, `pandas==3.1.1`, `numpy==2.4.6`, `asgiref==3.13.0`, `sqlparse==0.6.1`, `python-dateutil==4.0.0`, `tzdata==2026.6`).
- **Status**: **RESOLVED**.

### [LOW-01] Integer Division Sign Distortion on Negative Paise
- **Component**: `shop/services/analytics.py` (`_fmt`)
- **Issue**: In Python, `//` is floor division (`-150 // 100 == -2`). If `_fmt` received negative paise directly, it produced a 1-unit ceiling error.
- **Resolution**: Refactored `_fmt(paise)` to extract sign and divide `abs(paise) // 100`.
- **Status**: **RESOLVED**.

### [LOW-02] Product Media Assets & Resolution Scaling
- **Component**: `shop/templates/shop/` and `shop/static/shop/img/`
- **Issue**: Products relied on external URLs or placeholder services that could fail or load slowly in offline presentation environments and render blurry on high-DPI displays.
- **Resolution**: Phase 07 created 8 custom standalone vector SVG illustrations (`laptop.svg`, `bag.svg`, `mouse.svg`, `hub.svg`, `storage.svg`, `charger.svg`, `cable.svg`, `cartiq-logo.svg`) stored locally in `shop/static/shop/img/`. Completely eliminated broken image links, external CDN requests, and retina scaling distortion.
- **Status**: **RESOLVED**.

### [MED-04] Full Checkout Transaction & Order Completion (Phase 06)
- **Component**: `shop/views.py` (`checkout_view`, `checkout_confirm`, `checkout_success_view`, `order_detail_view`), `shop/models.py`
- **Issue / Scope**: Shopping cart conversion required atomic checkout, stock decrement without race conditions, idempotency deduplication, immutable order line snapshots, and spend analytics.
- **Resolution**: Implemented `checkout_view` and `checkout_confirm` inside `transaction.atomic()`. Used atomic Compare-and-Swap (CAS) `Product.objects.filter(pk=p.pk, stock__gte=qty).update(stock=F('stock') - qty)`. Added UUID idempotency token support in `Order.idempotency_key`, immutable snapshots on `OrderItem` (`product_name`, `product_sku`, `category_name`, `price_at_purchase`), and analytics dashboard `/analytics/`. Tested with 9 automated integration tests in `shop/tests/test_checkout_and_analytics.py`.
- **Status**: **RESOLVED**.

### [MED-05] Backtracking Pruning Invariant on Interleaved Categories
- **Component**: `shop/services/advanced_optimization.py` (`_solve_backtracking`)
- **Issue**: Pruning condition relied on sequential slicing `essential_cats[cat_idx:]`, which failed when essential and optional categories were interleaved.
- **Resolution**: Refactored pruning to compute `uncovered_essentials = essential_slugs - covered_slugs` and verified `uncovered_essentials.issubset(future_categories)`. Implemented unpruned brute-force reference solver `_solve_brute_force_reference` and added automated regression tests.
- **Status**: **RESOLVED**.

---

## 3. Remaining Documented Architectural Limitations & Roadmap Items

### [MED-03] SQLite Single-Writer Concurrency Limitation
- **Component**: `db.sqlite3`
- **Description**: SQLite uses file-level locking. Under high concurrent writes (e.g. multiple simultaneous checkouts or cart updates), transactions will wait or raise `OperationalError: database is locked`.
- **Mitigation / Architecture Decision**: Acceptable for local academic evaluation and portfolio demonstration. The project uses `select_for_update()` and `transaction.atomic()` with CAS `F('stock') - qty`, which will translate cleanly to PostgreSQL in production without code modifications.

### [LOW-03] Truncated Combinatorial Search Flag
- **Component**: `shop/services/advanced_optimization.py` (`_solve_backtracking`)
- **Description**: When catalogue sizes expand, backtracking caps iteration at 10,000 nodes and 2.0s timeout to protect server responsiveness. When capped, `is_truncated=True` is returned.
- **Policy**: The system explicitly reports `is_truncated` in UI and API; it never falsely claims global optimality when search is bounded.
