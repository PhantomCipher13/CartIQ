# CartIQ — Known Issues, Risk Matrix & Audit Findings

**Updated Date**: 2026-12-16  
**Branch**: `frontend-redesign`  
**Audit Conducted By**: Principal Django & Algorithm Review / Recovery Sprint  

---

## 1. Summary Status

- All **Critical** and **High** functional, security, optimization, compatibility, API contract, and JS bugs identified during the `e8382b7` Principal Engineering Review have been **RESOLVED** and covered by automated regression tests (`test_recovery_regressions.py`, `test_adversarial_verification.py`, `test_checkout_and_analytics.py`) and verified end-to-end in headless Chrome.
- Remaining items below are architectural constraints, unimplemented frontend visual passes (Passes 03–06), or scoped faculty checklist enhancements tracked honestly.

---

## 2. Issues Resolved in Recovery & Pre-Pass 03 Remediation (`2026-12-16`)

1. **[CRIT-01] Setup Builder HTTP 404 & Budget Parameter Mismatch** (`goal_builder.html`, `shop/views.py`): Wired `{% url 'goal_builder_optimize_api' %}` (`/setup/builder/optimize/`), switched API contract to `budget_paise` primary with `budget_inr` fallback and strict integer validation (rejecting `bool`/floats), and wired `?goal=` pre-selection.
2. **[CRIT-02] Comma-Truncated INR Display & Missing Paise Precision** (`shop/formatting.py`, `shop/models.py`, `shop/services/analytics.py`, `shop/static/shop/js/cart.js`): Extracted `format_inr_paise` / `format_inr_decimal` with proper Indian number grouping and non-zero `.XX` paise preservation; fixed `cart.js` `formatInr` stripping commas before numeric parsing and added null/paise handling in `updateCartUI`.
3. **[CRIT-03] Destructive Cart Wipe on Failed `replace_cart=True` Bundle** (`shop/views.py` `cart_add_bundle`): Moved full schema, positive integer quantity, aggregated duplicate-SKU stock, and collective budget checks *before* deleting or mutating any `CartItem` or `Cart.budget` inside `transaction.atomic()`.
4. **[HIGH-01] Per-User Checkout Idempotency DB Constraint & Session Savings Loss** (`shop/models.py`, `shop/migrations/0003_*`, `shop/views.py` `checkout_confirm`): Replaced global `unique=True` with partial `UniqueConstraint(fields=['user', 'idempotency_key'], condition=Q(idempotency_key__isnull=False))`, scoped lookups strictly by `user=request.user`, and moved `request.session.pop(...)` until *after* `transaction.atomic()` commits so stock rollbacks preserve `last_accepted_savings_paise`.
5. **[HIGH-02] Locked Product Validation, JSON Serialization & Greedy Symmetry** (`shop/services/advanced_optimization.py`): Serialized products inside `_infeasible_response`, added `'search_status'`, rejected missing/inactive/OOS/incompatible locked SKUs before search, checked locked-accessory compatibility when Greedy chooses a primary laptop, added deterministic SKU tie-breaking, and relabeled unspent budget as `"Remaining Budget"` / `"unspent"`.
6. **[HIGH-03] Multi-Primary Ambiguity & Live Compatibility Flip on Proposal Acceptance** (`shop/services/{recommendation,optimization}.py`, `shop/views.py`): Explicitly return `multiple_primaries` when >1 primary exists in cart; revalidate duplicate target SKUs, category match, quantity match, and live `check_compatibility` inside `accept_optimization_proposal` transaction; reject malformed JSON with HTTP 400.
7. **[HIGH-04] Footer GET Logout 405, Catalogue Filter Bugs & False Anon Add-to-Cart Toast** (`base.html`, `product_list.html`, `cart.js`): Converted footer Sign Out to a CSRF `<form method="post">`; exposed `selected_category_slug` and fixed `&role=&` URLs and `product.attributes` reading; added `_parseApiResponse` in `cart.js` to catch `/login/` redirects cleanly instead of showing a green toast.
8. **[MED-01/02] Homepage Copy Honesty, Charger Asset, Malformed `cart.html` Quote & `display_inch` Safety** (`home.html`, `base.html`, `product_detail.html`, `analytics.html`, `cart.html`, `compatibility.py`): Replaced ungrounded/hardcoded claims (`82 Automated Verifications Active`, `(Certified)`, fictional `$S \in [0, 100]$` literal), fixed `NB1` asset (`charger.svg`), aligned Hero/Coding/Section 05 real DB SKUs, fixed `cart.html` attribute quote, and wrapped `display_inch` `float()` conversion in `_safe_float`.

*(Plus earlier Audit / Phase 06–07 fixes: `cart_add` stock guard, `cart_add_bundle` cumulative stock, `requirements.txt`, custom `.svg`/`.jpg` local assets, backtracking `uncovered_essentials` pruning, CAS atomic stock updates.)*

---

## 3. Open Limitations, Environment Notes & Deferred Items

1. **[MED-03] SQLite Single-Writer Concurrency Limitation** (`db.sqlite3`):
   SQLite locks the whole database file during concurrent write transactions and `select_for_update()` is a no-op on SQLite. Acceptable for single-machine academic evaluation and demo; switch `DATABASES` to PostgreSQL before multi-user production load.
2. **[LOW-03] Bounded Combinatorial Search Truncation Cap** (`shop/services/advanced_optimization.py`):
   Bounded backtracking caps traversal at `node_limit=10,000` nodes / `timeout_seconds=2.0`. Truncated runs accurately surface `truncated_feasible` or `truncated_infeasible` badges and never claim global optimality.
3. **[ENV-01] Secondary System Python Blocked by Windows Application Control**:
   Always run commands using `.venv\Scripts\python.exe` (Python `3.11.9`, `Django 5.2.19`, `Pandas 3.1.1`, `NumPy 2.4.6`, `Pillow 13.0.0` verified working cleanly). Host secondary Python binaries outside `.venv` may remain blocked by Windows Application Control policy.
4. **[FACULTY-GAPS] Scoped vs Suggested Guidance Items** (see `FACULTY_REQUIREMENTS_MATRIX.md`):
   - Seeded catalogue contains **15 products / 6 categories / 14 distinct brands / 26 compat rows / 18 rules / 0 pre-seeded users** (vs PDF p.12 illustrative suggestion of 60–100 products / 80–150 rules).
   - `/products/` lacks standalone Brand dropdown and Min/Max price range filters (`FR-05`), uses `CharField` local static paths instead of uploaded `ImageField` validation (`FR-16`), and seeds via Python rather than CSV Pandas validation (`FR-19`).
   - `/analytics/` renders HTML/CSS Bootstrap bars rather than optional Plotly JS interactive charts (`FR-13`).
5. **[UI-PENDING] Passes 03–06 Visual Alignment & Minor Template Polish**:
   - Pages outside `home.html` / `base.html` still reflect Phase 07 Bootstrap card styling until Passes 03–06 run (`checkout.html`, `checkout_success.html`, `order_list.html`, `order_detail.html` display `floatformat:2` without Indian comma grouping; no `/favicon.ico` asset yet, causing Chrome to log 404 for `/favicon.ico`).
