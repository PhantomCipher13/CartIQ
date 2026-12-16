# CartIQ — Automated Test & Verification Report

**Execution Date**: 2026-12-16 (Stage A & Stage B Completion)  
**Branch**: `frontend-redesign`  
**Environment**: Windows 11, `.venv\Scripts\python.exe` (Python `3.11.9`, Django `5.2.19`, Pandas `3.1.1`, NumPy `2.4.6`, Pillow `13.0.0`)  
**Total Automated Tests Passed**: **133 / 133 tests (100% Pass Rate)**  
**Browser End-to-End Verification**: **8 / 8 Headless Chrome CDP Workflows Passed (`0` Console Errors)**

---

## 1. Test & Verification Summary

| Suite / Check | Scope / Target | Total / Volume | Passed / Status | Duration | Notes |
|---|---|---|---|---|---|
| **Django Unit, Security, Adversarial & Ecosystem Tests** | `.venv\Scripts\python.exe manage.py test shop.tests -v 2` | **111** tests (10 modules) | **111 / 111 OK** | `81.414s` | Exact counts: `test_advanced_optimization` (12), `test_adversarial_verification` (23), `test_checkout_and_analytics` (12), `test_compatibility` (7), `test_optimization` (7), `test_recommendation` (10), `test_recovery_regressions` (15), `test_stage_a_faculty` (6), `test_stage_b_ecosystem` (7), `test_views` (12) |
| **Phase 00 Pure-Python Suite** | `.venv\Scripts\python.exe -m unittest exercises/phase00_filter.py -v` | **22** tests | **22 / 22 OK** | `0.001s` | Zero Django/Pandas dependencies |
| **Core Benchmark Suite (15-Product Fixture)** | `.venv\Scripts\python.exe manage.py run_benchmark` | 5 scenarios | **BT 4/5 (80.0%)**, **GR 3/5 (60.0%)** | `305.62 ms` (BT) | Scenario 2 greedy failure reproduced |
| **Expanded Seeded Brute-Force Comparison** | `.venv\Scripts\python.exe manage.py run_benchmark --expanded --scenarios 100` | 100 seeded (`1000..1099`) | **64/100 exact matches, 36/100 infeas., 0 mismatches** | `252.45 ms` (BT) vs `1665.52 ms` (BF) | `0` truncated searches; Greedy failed `5`, suboptimal `17` |
| **80-Product Expanded Catalog Benchmark** | `.venv\Scripts\python.exe manage.py run_benchmark --expanded-catalog` | 8 goal/edge scenarios | **BT 5/8 (truncated=3), GR 4/8, 0 constraint violations** | `6022.19 ms` (BT) vs `95.58 ms` (GR) | Tested inside rolled-back atomic savepoint; preserves 15-product academic DB cleanly |
| **Pandas CSV Dry-Run Validation** | `.venv\Scripts\python.exe manage.py import_catalogue --csv-dir datasets/expanded --dry-run` | 5 CSVs (`7` cats, `8` brands, `80` products, `992` compat, `128` rules) | **Validated Clean (0 errors)** | — | Zero DB mutations during dry-run |
| **Django System & Deploy Checks** | `manage.py check` & `DJANGO_DEBUG=False manage.py check --deploy` | Full project | `0` dev issues / only `W021` (`HSTS_PRELOAD=False`) under prod env | — | `W004, W008, W012, W016, W018` resolved via HTTPS settings when `DEBUG=False` |
| **Migrations Check** | `makemigrations --check --dry-run` & `migrate --check` | `shop.0001..0004` | **No changes / 0 pending** | — | `shop.0004_product_uploaded_image_alter_product_image` applied |
| **Sanitized Headless Chrome E2E Suite** | `.venv\Scripts\python.exe shop/tests/e2e_browser.py` (`1440x900` & `390x844`) | 8 E2E workflows + mobile viewports | **8 / 8 PASS (`0px` overflow)** | `46s` combined | Verified FR-05 brand/price/pagination, inverted price alert, FR-07 budget badge, FR-13 live `.js-plotly-plot` SVGs, `console_errors: []`, `network_errors: []` |

---

## 2. 80-Product Expanded Catalog Benchmark Details

Command: `.venv\Scripts\python.exe manage.py run_benchmark --expanded --expanded-catalog`

```text
Scenario Name                                | Alg | Status              | Cost (₹) | Nodes  | Time(ms)
------------------------------------------------------------------------------------------------------
Expanded Coding Exact Minimum (₹37,099)      | BT  | exact_optimal       | 37099    | 8      | 3.36
                                             | GR  | greedy_feasible     | 37099    | 91     | 2.98
Expanded Coding 1 Paise Below Min (₹37,098.9 | BT  | proven_infeasible   | 0        | 1      | 2.37
                                             | GR  | greedy_failure      | 36500    | 31     | 2.61
Expanded Home Office Tight Squeeze (NV-LP01  | BT  | exact_optimal       | 61298    | 18     | 9.43
                                             | GR  | greedy_failure      | 61190    | 28     | 5.62
Expanded Gaming Balanced (₹1,25,000)         | BT  | truncated_feasible  | 44494    | 4487   | 2000.04
                                             | GR  | greedy_feasible     | 42894    | 91     | 29.3
Expanded Photo Locked TB4 Drive (AT-ST02)    | BT  | truncated_feasible  | 107267   | 3778   | 2000.46
                                             | GR  | greedy_feasible     | 109787   | 78     | 19.22
Expanded Coding Unconstrained Search (80 Pro | BT  | truncated_feasible  | 44494    | 4718   | 2000.22
                                             | GR  | greedy_feasible     | 42494    | 91     | 30.64
Expanded Gaming Out-of-Stock Locked (FG-LP05 | BT  | proven_infeasible   | 0        | 0      | 3.22
                                             | GR  | proven_infeasible   | 0        | 0      | 2.67
Expanded Impossible Budget (₹25,000)         | BT  | proven_infeasible   | 0        | 1      | 3.09
                                             | GR  | greedy_failure      | 0        | 17     | 2.54

Summary: BT feasible=5/8 (truncated=3, nodes=13011, ms=6022.19) | GR feasible=4/8 (nodes=427, ms=95.58) | Constraint Violations=0
• balanced_value   [0-100 Balanced Index]: BT avg=82.83 (n=2) | GR avg=82.81 (n=2)
• max_savings      [INR Remaining Budget (₹)]: BT avg=0.17 (n=1) | GR avg=0.17 (n=1)
• max_suitability  [Utility Points]: BT avg=347.6 (n=2) | GR avg=363.8 (n=1)
```

---

## 3. Search Bound & Scaling Review (`node_limit=10,000`, `timeout=2.0s`)

- On constrained/tight budgets and exact boundary checks (`exp_01`–`exp_03`, `exp_07`–`exp_08`), Branch-and-Bound completes in `0–18` nodes (`< 10 ms`) and reaches **`exact_optimal`** or **`proven_infeasible`**, including rescuing tight budgets where Greedy fails (`exp_03`).
- On unconstrained 7-category 80-product runs (`16 × 12 × 12 × 10 × 10 × 10 × 10` space), **`2.0s` wall-clock timeout is reached around ~3,778–4,718 nodes before `node_limit=10,000`** because each node invokes `check_compatibility()` ORM queries against SQLite. The solver stops cleanly, returns valid anytime feasible solutions (`0` constraint violations), and marks **`truncated_feasible`** without falsely claiming optimality.
- Conclusion: Keeping `node_limit=10,000` / `timeout_seconds=2.0` protects Django request responsiveness cleanly; a future performance-only optimization could prefetch `Compatibility` pairs into memory before recursion without changing any optimization semantics.
