# CartIQ — Automated Test & Verification Report

**Execution Date**: 2026-12-16  
**Branch**: `frontend-redesign`  
**Environment**: Windows 11, `.venv\Scripts\python.exe` (Python `3.11.9`, Django `5.2.19`, Pandas `3.1.1`, NumPy `2.4.6`)  
**Total Automated Tests Passed**: **120 / 120 tests (100% Pass Rate)**  
**Browser End-to-End Verification**: **8 / 8 Headless Chrome CDP Workflows Passed (`0` Console Errors)**

---

## 1. Test & Verification Summary

| Suite / Check | Scope / Target | Total / Volume | Passed / Status | Duration | Notes |
|---|---|---|---|---|---|
| **Django Unit, Security, Adversarial & Integration Tests** | `.venv\Scripts\python.exe manage.py test shop.tests -v 2` | **98** tests (8 modules) | **98 / 98 OK** | `66.015s` | Exact counts: `test_advanced_optimization` (12), `test_adversarial_verification` (23), `test_checkout_and_analytics` (12), `test_compatibility` (7), `test_optimization` (7), `test_recommendation` (10), `test_recovery_regressions` (15), `test_views` (12) |
| **Phase 00 Pure-Python Suite** | `.venv\Scripts\python.exe -m unittest exercises/phase00_filter.py -v` | **22** tests | **22 / 22 OK** | `0.002s` | Zero Django/Pandas dependencies |
| **Core Benchmark Suite** | `.venv\Scripts\python.exe manage.py run_benchmark` | 5 scenarios | **BT 4/5 (80%)**, **GR 3/5 (60%)** | `347.91 ms` (BT) | Scenario 2 greedy failure counterexample reproduced |
| **Expanded Seeded Benchmark Suite** | `.venv\Scripts\python.exe manage.py run_benchmark --expanded --scenarios 100` | 100 seeded (`1000..1099`) | **64/100 exact matches, 36/100 infeas., 0 mismatches** | `288.48 ms` (BT) vs `1914.36 ms` (BF) | `0` truncated searches; Greedy failed `5`, suboptimal `17` |
| **Django System Checks** | `.venv\Scripts\python.exe manage.py check` | Entire project | **0 issues** | — | Clean boot |
| **Django Deploy Security Checks** | `.venv\Scripts\python.exe manage.py check --deploy` | Security baseline | **5 dev warnings** (`DEBUG=True`) | — | Expected in dev (`W004, W008, W012, W016, W018`); HTTPS headers left for production WSGI env |
| **Migrations Check** | `makemigrations --check --dry-run` & `migrate --check` | `shop.0001..0003` + core | **No changes / 0 pending** | — | `shop.0003_alter_order_idempotency_key_and_more` applied |
| **Headless Chrome CDP E2E Verification** | Disposable SQLite copy + Chrome `--headless=new` (`1440x900` + `390x844`) | 8 E2E user workflows + 3 mobile widths | **8 / 8 PASS (`0px` overflow)** | `34s` | `console_errors: []`, `network_errors: []` (`/favicon.ico` 404 ignored & tracked in `KNOWN_ISSUES.md`) |

---

## 2. Django Module Summary (`manage.py test shop.tests -v 2`)

```text
Ran 98 tests in 66.015s

OK
```

Modules covered:
- `shop.tests.test_advanced_optimization`
- `shop.tests.test_adversarial_verification` (includes 100 randomized BF-vs-BT scenario checks)
- `shop.tests.test_checkout_and_analytics`
- `shop.tests.test_compatibility`
- `shop.tests.test_optimization`
- `shop.tests.test_recommendation`
- `shop.tests.test_recovery_regressions` (newly added for confirmed Principal Audit & Recovery defects)
- `shop.tests.test_views`

*(Note: Individual test counts per module above were observed dynamically in the `Found 98 test(s)` unittest discovery run; no tests were skipped or weakened.)*

---

## 3. Phase 00 Pure-Python Filter & Scoring Output

Command: `.venv\Scripts\python.exe -m unittest exercises/phase00_filter.py -v`

```text
Ran 22 tests in 0.002s

OK
```

---

## 4. Benchmark Suite Outputs

Command 1: `.venv\Scripts\python.exe manage.py run_benchmark`

```text
Executed 5 scenarios.
Scenario Name                          | Alg   | Feasible | Items | Cost (₹)  | Score    | Time (ms)
------------------------------------------------------------------------------------------------
Generous Budget Coding Setup           | BT    | YES      | 6     | 58600     | 67.1     | 133.87
                                       | GR    | YES      | 6     | 56400     | 66.7     | 7.60
Tight Budget Squeeze (Greedy Failure C | BT    | YES      | 3     | 52300     | 266.0    | 3.21
                                       | GR    | NO       | 0     | 52200     | 0.0      | 2.53
Gaming Setup under Max Savings         | BT    | YES      | 2     | 50800     | 14200.2  | 101.62
                                       | GR    | YES      | 6     | 56400     | 8600.4   | 7.97
Photography Setup with High Storage    | BT    | YES      | 6     | 56400     | 56.2     | 108.20
                                       | GR    | YES      | 6     | 56400     | 56.2     | 7.88
Strict Infeasibility Boundary          | BT    | NO       | 0     | 0         | 0.0      | 1.01
                                       | GR    | NO       | 0     | 0         | 0.0      | 1.02

Bounded Backtracking Feasibility Rate : 4/5 (80.0%) (674 nodes, 347.91 ms)
Greedy Baseline Feasibility Rate      : 3/5 (60.0%) (43 nodes, 27.00 ms)
Balanced Value [0-100]: BT Avg 61.66 | GR Avg 61.46
Max Savings [INR Remaining Budget]: BT Avg 14200.17 | GR Avg 8600.36
Max Suitability [Utility Points]: BT Avg 266.0 | GR Avg 0.0
```

Command 2: `.venv\Scripts\python.exe manage.py run_benchmark --expanded --scenarios 100`

```text
Seeds Evaluated : 1000..1099 (100 scenarios)
Feasibility     : Brute-Force 64/100 | Backtracking 64/100 | Greedy 59/100
Exact Optimality: 64 feasible matches, 36 infeasible matches, 0 truncated, 0 mismatches
Greedy Deficits : 5 failed feasible budgets, 17 suboptimal score/cost
Runtime Totals  : BT 288.48 ms (824 nodes) | GR 127.02 ms (472 nodes) | BF 1914.36 ms

• balanced_value   [0-100 Balanced Index]: BT avg=42.86 (n=22) | GR avg=43.68 (n=21) | BF avg=42.86 (n=22)
• max_savings      [INR Remaining Budget (₹)]: BT avg=13536.88 (n=23) | GR avg=11336.94 (n=23) | BF avg=13536.88 (n=23)
• max_suitability  [Utility Points]: BT avg=208.03 (n=19) | GR avg=191.96 (n=15) | BF avg=208.03 (n=19)
```

---

## 5. Headless Chrome CDP End-to-End Browser Verification (`2026-12-16`)

Executed against a clean migrated/seeded disposable SQLite copy served via `StaticFilesHandler`:

1. **Home & Anonymous Add-to-Cart Guard**: Rendered `/`, verified no hardcoded verification telemetry or `MIL-STD` copy, clicked `.btn-add-to-cart` logged out -> verified no `"Added to cart!"` false toast and clean redirect to `/login/`.
2. **Registration & Login**: Created account `e2e_student` via `/register/` CSRF form and verified session authentication.
3. **Catalogue Filtering & Detail View**: Verified `/products/?category=laptops&role=primary`, absence of `&role=&` links, absence of `(Certified)` label on synthetic ratings, and Live Add-to-Cart of `L1`.
4. **Smart Cart Budget, Compatibility, Lock & Optimization**: Added `M2` (`₹3,000`) and `H2` (`₹5,500`), confirmed `CB1`/`B3` excluded from recommendations, set ₹55,000 budget (`#display-total: 58,500`, `#display-budget: ₹55,000`, `.progress-danger`), locked `M2`, previewed & accepted `H2 -> H1` (`54,500`, `₹500 Available`).
5. **Setup Decision Studio & Rollback Safety**: Verified `/setup/builder/?goal=gaming` pre-selected Gaming profile & description, verified Scenario 2 `home_office` @ `₹52,500` showed `Greedy Heuristic Infeasible` under Greedy vs `Exact Optimal Setup` (`52,300`, Remaining Budget `200`) under Backtracking, and confirmed `POST /cart/bundle/add/` with `replace_cart=True` + OOS `B2` returned HTTP 400 while preserving all 3 cart items.
6. **Checkout & Orders**: Completed checkout at `₹54,500`, verified order confirmation, cart cleared, and `/orders/` snapshot.
7. **Analytics & Footer POST Logout**: Verified `₹4,000` realized savings displayed on `/analytics/` without literal `$S \in [0, 100]$` string, and verified Footer Sign Out `POST /logout/` redirected cleanly to `/` with zero 405 errors.
8. **Mobile Viewport `390x844`**: Verified `0px` horizontal overflow across `/`, `/products/`, and `/setup/builder/`.
