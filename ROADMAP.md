# CartIQ — Technical Roadmap & Future Phase Architecture

**Project**: CartIQ — Intelligent Product Recommendation and Cart Optimization System  
**Academic Target**: 2nd-Year B.Tech Combined Python & Full Stack Development Portfolio  
**Current Milestone**: Phase 00–05 (Academic Core) + Phase 10 (Advanced Optimization Foundation) **COMPLETE**

---

## 1. Roadmap Overview & Timeline

| Phase | Module | Target Scope | Status | Key Deliverable |
|---|---|---|---|---|
| **00** | Algorithmic Foundation | Python algorithmic primitives, scoring, unittests | **COMPLETE** | `exercises/phase00_filter.py` (22/22 tests) |
| **01** | Setup & Models | Django 5.2 LTS, SQLite, 8 relational models | **COMPLETE** | Migrations, DecimalField money, ORM guards |
| **02** | Catalogue & Auth | Auth, registration, search, filtering, seed data | **COMPLETE** | `seed_demo.py`, responsive catalogue UI |
| **03** | Cart & Budget | Dynamic Fetch API, paise math, locks | **COMPLETE** | Real-time JSON cart mutations, lock toggles |
| **04** | Compatibility & Ranking | Default deny, spec rules, Pandas scoring | **COMPLETE** | Transparent scoring $S$, eligibility gates |
| **05** | Optimization & Bundles | Dual greedy policies, bundles, atomic acceptance | **COMPLETE** | `min_changes` & `max_savings`, proposal hashes |
| **10** | Advanced Optimization (V2 Lab) | CSP, Bounded Backtracking, Benchmarks | **COMPLETE** | Goal Builder UI, Branch & Bound, Counterexamples |
| **06** | Checkout & Analytics | Atomic order placement, stock decrement, spend charts | **NEXT UP** | `/checkout/`, stock rollback, analytics |
| **07** | Premium UI & Accessibility | WCAG 2.1 AA, keyboard nav, responsive media | Scheduled | Dynamic image thumbnails, contrast audits |
| **08** | Academic Release & Packaging | Freeze checkpoint, cross-platform install script | Scheduled | Deployment guide, demo reset script |
| **09** | Demo & Viva Defense | Viva preparation, video script, examiner guide | Scheduled | Comprehensive viva handbook, live rehearsal |
| **11+**| Post-Academic Innovation | Optional ML re-ranking, multi-store comparison | Post-V1 | Feature-flagged Decision Tree classifier |

---

## 2. Next Up: Phase 06 — Checkout & Analytics Architecture

### Objectives
1. **Atomic Checkout Engine**:
   - Convert draft cart items to an immutable `Order` and `OrderItem` records.
   - Snapshot product name, SKU, and unit price at time of purchase to protect history from future catalogue changes.
   - Atomically decrement `Product.stock`. If any product drops below requested quantity during checkout, trigger a complete transaction rollback (`transaction.atomic()`) and return an informative conflict error.
   - Prevent checking out an over-budget cart (over-budget is allowed as a draft cart, but strictly blocked at checkout).
   - Clear the user's cart upon successful order creation.

2. **Spend & Savings Analytics Dashboard**:
   - Visualize customer spend distribution across categories (Laptops, Mice, Bags, Hubs, Storage).
   - Calculate cumulative savings realized through CartIQ optimization proposals.
   - Render clean, lightweight SVG/Bootstrap charts (no heavy frontend frameworks; optional Plotly or pure HTML/CSS bars).

3. **Required Endpoints**:
   - `GET /checkout/` — Summary review of cart before final placement.
   - `POST /checkout/confirm/` — Atomic transaction mutating database (CSRF & POST mandatory).
   - `GET /orders/` — Order history showing past orders with item snapshots and status badges.
   - `GET /analytics/` — Personal shopping intelligence dashboard.

---

## 3. Phase 07 — Premium UI, Media & Accessibility (WCAG 2.1 AA)

### Objectives
1. **Accessible Frontend Audit**:
   - Ensure semantic HTML5 tags (`<main>`, `<nav>`, `<section>`, `<article>`, `<aside>`).
   - Full keyboard accessibility: every interactive element (buttons, modals, lock toggles) must be reachable via `Tab` and activated via `Enter`/`Space`.
   - Accessible color contrast ratios (minimum 4.5:1 for normal text, 3:1 for large text).
   - ARIA live regions (`aria-live="polite"`) for real-time cart and optimization updates so screen readers announce changes.
   - Support `prefers-reduced-motion` CSS media queries.

2. **Responsive Media Handling**:
   - Upgrade static placeholder images to clean, modern SVG device illustrations or local media files.
   - Support responsive srcset or CSS aspect ratios so cards do not experience layout shift (CLS = 0).

---

## 4. Phase 08 — Academic Release & Verification

### Objectives
1. Create a zero-setup setup script (`setup.bat` / `setup.sh`) that provisions the venv, runs migrations, seeds demo data, and verifies tests.
2. Final test suite verification under Python 3.11 and 3.12.
3. Freeze Git tag `v1.0-final-academic`.

---

## 5. Phase 09 — Live Viva Preparation & Demonstration

### Objectives
1. Rehearse the 5-minute evaluator demonstration walkthrough.
2. Review all 25 Viva Questions across Phases 00–10 in `docs/VIVA.md`.
3. Provide the student with flashcard prompts on:
   - Why SQLite has single-writer concurrency limits.
   - Why float is strictly forbidden for currency.
   - Why greedy algorithms are sub-optimal heuristics.
   - Why classical constraint optimization was selected over deep learning.

---

## 6. Post-V1 Innovation Village: Optional Machine Learning Re-Ranking

### Architecture Guidelines for Post-V1 (Innovation Village)
- **Feature Flag Requirement**: Any machine learning model must live behind a feature flag (`ENABLE_ML_RANKING = False` by default).
- **Hard Gates Remain Absolute**: ML must **NEVER** evaluate raw eligibility. Hard constraints (stock availability, compatibility verification, budget limit) are enforced by deterministic Python/Pandas rules.
- **Reranking Role Only**: ML (e.g. Scikit-Learn Decision Tree or Logistic Regression) may only rank already-eligible candidates that have passed all gates.
- **Explainability Requirement**: Every ML prediction must output feature importances (e.g. via Tree export or SHAP values) so the student can explain why an item was ranked first.
