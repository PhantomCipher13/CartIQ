# Acceptance and regression test matrix

These are proposed tests, not executed results. Map each to a real automated test or explicit manual check. Record commands/results and actual counts in PROGRESS.md. A failing test blocks release until resolved or scope explicitly reduced with faculty approval.

| ID | Scenario | Expected result | Type |
|---|---|---|---|
| T01 | Fresh setup/migrations | Works on clean DB | Manual/CI |
| T02 | Seed twice | Same catalogue keys/counts, no user deletion | Integration |
| T03 | Duplicate SKU/invalid stock | Reject | Model |
| T04 | Rule priority >100, self link, duplicate pair | Reject | Model/service |
| T05 | Register, login, logout | Correct access; POST logout | Integration |
| T06 | User A requests B cart/order | Denied, no leak | Integration |
| T07 | Add product quantity 2 | Accurate total | Integration |
| T08 | Quantity -2 or 0 | Reject update (remove separate action) | Integration |
| T09 | Quantity > available stock | Reject | Integration |
| T10 | Forged client price | Ignore or reject; DB price used | Integration |
| T11 | Budget zero/negative/non-numeric | Reject | Integration |
| T12 | Budget equals cart total | Remaining zero; no add-ons | Unit |
| T13 | Empty cart / unset budget | Clear status, no crash | Unit/UI |
| T14 | Explicit compatible item in stock | Eligible when affordable | Unit |
| T15 | Incompatible or unknown candidate | Exclude | Unit |
| T16 | Price exceeds remaining by one paise | Exclude | Unit |
| T17 | Price equals remaining | Eligible, B=0 | Unit |
| T18 | Out of stock/inactive/already in cart | Exclude | Unit |
| T19 | Duplicate candidate rules | Stable deduplication | Unit |
| T20 | Mouse/hub example | 94.4 and 90.8 in correct order | Unit |
| T21 | Equal score | Price then SKU tie-break | Unit |
| T22 | Same input repeatedly | Same output | Unit |
| T23 | Two ₹600 items with ₹1,000 remaining | Never offer both in one bundle | Unit |
| T24 | Preview ₹57k -> ₹54.2k | Original unchanged, expected savings ₹2.8k | Unit/integration |
| T25 | Locked accessory/primary | No substitutions of locked items | Unit |
| T26 | Impossible budget | Infeasible, residual shortfall | Unit |
| T27 | Alternative not same category/insufficient quantity | Reject | Unit |
| T28 | Accept valid proposal | Apply only approved proposal, recompute totals | Integration |
| T29 | Stale price/stock/cart or other user proposal | Reject and refresh, no partial mutation | Integration |
| T30 | Valid checkout | Single order, stock update, cart clear | Integration |
| T31 | Over-budget/stock shortage checkout | Reject, no partial DB writes | Integration |
| T32 | Double checkout submission | No duplicate confirmed order | Integration |
| T33 | Catalogue price changes after order | Historical price unchanged | Integration |
| T34 | Missing CSRF token on authenticated POST | Reject using enforce_csrf_checks | Integration |
| T35 | Empty analytics / malformed JSON | Friendly result/error | Integration |
| T36 | Mobile/desktop, keyboard, loading/error | Usable, no critical console errors | Manual |
| T37 | Clean environment reproducibility | Instructions work, actual versions recorded | Manual |
| T38 | Optional model ranking | All hard constraints remain enforced | V2 |
| T39 | Optional exact vs greedy | Same objective, feasible sets and measured results | V2 |
| T40 | Optional ML split | Disjoint scenario groups, held-out metrics, baseline | V2 |

Suggested commands on Windows: `.venv\Scripts\python.exe manage.py check`, `.venv\Scripts\python.exe manage.py makemigrations --check --dry-run`, `.venv\Scripts\python.exe manage.py test`. Run from repo root after setup. For phase 00 use standard Python unittest. Record exact stdout and failures. Do not report suggested tests as passed.
