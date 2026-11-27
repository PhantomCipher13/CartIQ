# CartIQ — All Antigravity phase prompts

Use with the workspace kit; paste one at a time, approve the plan, and complete its gate before continuing.

# Phase 00 — Foundation and Python baseline

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Read the kit and faculty guidance if present. Inspect installed Python/Git without changing anything. Draft docs/ARCHITECTURE.md with data flow, ER relationships, scope and decisions; create docs/LEARNING.md and docs/VIVA.md. Establish a local Git repository if approved. Write a small standalone Python exercise that filters fictional accessories by stock, compatibility and remaining budget, sorts by priority and returns explanations; use lists, dictionaries, sets, functions and basic tests (unittest). No Django implementation yet. Explain why the algorithm is deterministic and what a hard constraint is. Do not pretend the exercise is production code.

## Acceptance gate

Student can trace a sample cart by hand and predict the rejected/accepted items. Architecture and scope agreed; standalone exercise and its tests actually run; progress recorded. Student explains list vs dict vs set, function inputs and outputs, exceptions, and basic Git.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.


---

# Phase 01 — Django setup and database

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Verify local Python version and create .venv; install Django 5.2 LTS and compatible Pandas, lock exact verified dependencies in requirements.txt. Initialize project `cartiq`, app `shop`; configure templates/static, SQLite, timezone and environment-based secret for non-demo use. Implement model schema and constraints from BLUEPRINT, initial migrations, admin, forms for cross-field validation, and small idempotent seed command and documented fictional data. Use DecimalField; unique SKU, positive quantity, valid stock/rating/priority, relationship uniqueness; reject self references. Add tests for model/admin/service validation, seed idempotence. Add .gitignore; do not commit runtime DB or secrets. Use one app and plain Django. Explain settings, migrate vs makemigrations, primary/foreign keys, ORM and model validation vs database constraints.

## Acceptance gate

Django check passes, migrations apply on fresh DB, makemigrations --check --dry-run passes, admin can inspect 12–20 seeded products, seed twice gives same catalogue counts, invalid relationships rejected. Student creates one product and explains ORM SQL mapping, Decimal and relationship diagram.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.


---

# Phase 02 — Authentication and catalogue

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Implement registration, login/logout using Django built-ins; POST logout and CSRF. Add base layout, home, catalogue/search/category/price filtering, product detail; active products only; validate query values, use ORM, avoid unnecessary queries. Use Bootstrap and simple CSS, local placeholders or properly licensed images. Configure responsive semantic templates, messages, no external tracking. Add tests for auth, catalog filters, invalid inputs and hidden products. Do not implement cart/recommendation yet. Explain request URL -> view -> ORM -> template -> response, template escaping and password hashing.

## Acceptance gate

Register, sign in/out, browse/search/filter and view a product manually; test unauthenticated access and invalid queries. Student traces a URL to a view, writes one simple filter and explains template variables and authentication.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.


---

# Phase 03 — Cart and budget

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Implement one active cart per user, add/remove/update quantities, user-controlled locks (primary always protected), set positive budget, server total with Decimal, remaining and utilization. Accept over-budget drafts with clear warning; prevent stock excess, invalid quantities, unauthenticated mutations and access to another user’s cart. Use POST forms or Fetch with CSRF, safe validation, no client price trust. Show budget status and accessible dynamic cart panel; no recommendations yet. Use integer paise in JSON. Add tests for exact boundary, no budget, empty cart, negative/zero quantity, forged price, ownership, quantity>stock, locked product policy. Explain Django forms, session auth, CSRF, DOM events, JSON and integer paise.

## Acceptance gate

Cart totals reproduce hand calculation including quantity; invalid updates leave state unchanged; cart isolation and CSRF verified; student explains POST vs GET and traces a cart update end-to-end.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.


---

# Phase 04 — Compatibility and Pandas ranking

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Implement explicit curated compatibility and recommendation rules using the approved schema, no unknown compatibility assumption. Support one primary product in initial scope. Build pure service input records from ORM; filter candidates and consolidate duplicate rule matches deterministically; Pandas DataFrame filtering and scoring exactly as BLUEPRINT; top five sorted score desc, price asc, SKU asc. Return reason, score components and reject counts using JsonResponse. Wire Fetch with loading/empty/error states and safe DOM rendering. Empty cart/missing budget/zero remaining/over budget returns explicit status. No live model or automatic cart mutations. Test formula, duplicate rules, exact budget, invalid data, all hard gates and deterministic tie breaking. Explain why compatibility term is constant, how masks work, sort complexity and what score does not mean.

## Acceptance gate

Manual mouse vs hub example gives expected 94.4 and 90.8; incompatible/out-of-stock/unknown/duplicate/over-budget never recommended; test returns same order twice; browser reflects cart changes. Student traces DataFrame filter and computes one score without assistance.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.


---

# Phase 05 — Greedy cart optimization and bundles

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Implement a pure greedy optimizer per BLUEPRINT: preserve main and user-locked items, consider cheaper compatible same-category alternatives, preserve quantity, check stock and duplicate target, choose max savings first and recompute, stop when feasible or exhausted. Return preview and reason; do not mutate until confirmation. Store proposal safely with cart version/ownership; revalidate all conditions on acceptance, reject stale proposal. Build ranked bundle by decreasing remaining budget, not all individual candidates at once. Display before/after, residual shortfall and user confirmation. Test original unchanged on preview, lock protection, quantity, savings, no solution, stale stock/price, acceptance and combined budget. Explain greedy vs exact search and stopping policy.

## Acceptance gate

₹57,000 cart with ₹55,000 budget becomes ₹54,200 via bag substitution under stop-when-feasible policy. Max-savings ₹52,000 is not claimed unless separate policy implemented. Bundle total within budget. Student can hand-run greedy loop and name a limitation.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.


---

# Phase 06 — Checkout and analytics

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Implement simulated checkout (no payment gateway). Revalidate server-calculated total, budget, compatibility, ownership, quantity/stock; transaction.atomic order and stock updates; preserve price/name/SKU snapshots, clear cart only on success. Handle duplicate checkout submission safely (idempotency token or documented robust guard). Order history and detail scoped to user. Add budget usage, remaining, category spend, recommendation score breakdown and before/after savings; use simple HTML/CSS chart first, Plotly only if approved, locally available and understood. No fabricated conversion metrics. Test successful order, stock reduction, invalid/over-budget cart, rollback, double submit, order isolation and empty analytics. Explain atomicity and snapshot prices.

## Acceptance gate

Checkout creates one mock order with correct totals and inventory, rejected checkout preserves state, history isolated; student can explain atomic transaction and why SQLite is suitable for local demonstration but not high concurrency.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.


---

# Phase 07 — Portfolio UI and accessibility

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Audit all existing routes and templates before changing visuals. Propose cohesive premium electronics design: neutral background, charcoal typography, restrained accent, consistent spacing and components, product grid and cart decision panel, mobile layout. Improve hierarchy, product images with licence notes, focus states, contrast, labels, alt text, loading/empty/error states, reduced motion and keyboard navigation. Do not replace backend or introduce frontend frameworks. Preserve all functionality; verify every route and common widths (mobile/tablet/desktop), log browser console errors and actual screenshots if available. No pretend audits.

## Acceptance gate

Manual route checklist passes on desktop/mobile; keyboard can navigate, no critical console errors in tested flows; all regression tests pass. Student identifies templates, CSS tokens and event handlers and explains responsive Bootstrap grids.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.


---

# Phase 08 — Test, audit and academic release

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Read TEST_MATRIX.md and map each case to real test function or documented manual check. Add missing meaningful tests; audit security (CSRF, authorization, escaping, secrets, server price, validation), data integrity and algorithm invariants. Verify clean setup from repository in a separate temporary workspace only with permission; seed, migrate, run test suite, Django check, migrations check. Record actual outputs and environment. Document setup, architecture, algorithms, screenshots (if captured), limitations, synthetic data, AI assistance per college policy, and references in README. Prepare academic release candidate tag only after student approval; no deployment or push by default. Do not change expected tests to fit bugs.

## Acceptance gate

All mandatory gates pass or explicit blockers resolved; README reproducible; evidence saved; no secrets or DB committed; student can recreate setup and identify test coverage and limitations.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.


---

# Phase 09 — Learning and demonstration

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Freeze features. Read actual code and generated docs, produce a code-specific walkthrough mapping concepts to file/function names; update docs/VIVA.md with questions and separate answers. Run a mock viva one question at a time; ask me to compute score, explain model relationships, show request/response, modify one rule, reproduce a failure, explain greedy limitation and test a regression. Prepare 5-minute demo using seeded fictional scenario and backup screenshots only if captured. Generate concise report outline based on actual implementation, no invented results. Review professor requirements and note deviations. No new features unless critical fix.

## Acceptance gate

Student can demonstrate core flow without agent, answer why and how of each major technology, independently change one rule and run tests. Record unresolved knowledge gaps honestly. Final release only after approval.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.


---

# Phase 10 — Innovation Village upgrade (optional)

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Do not start until academic release is stable and approved. Work on separate branch. First implement goal-based setup with curated requirements (one category per slot, essential/preferred/optional, locks) and compare greedy vs bounded exhaustive search for small catalogue. Define objective and tie breaks; report feasibility, cost, documented utility, actual runtime on same test cases and bound combinatorial growth. If student approves ML after learning, train shallow DecisionTreeClassifier on independently labelled suitability examples, scenario-group split before preprocessing, no leakage, fixed random seed, baseline comparison on same test groups; report dataset provenance, metrics and limitations. Keep rule gates before and after ranking; no ML override. Use local model only, no unsafe untrusted pickle/joblib load. Add feedback collection only with consent, fictional data by default. Optional merchant adapter: configurable catalog/rules, no multi-tenant production claim. Do one extension per approved subphase, test regressions and prepare evidence-based pitch.

## Acceptance gate

Demonstrate a measurable algorithm comparison or independently evaluated model, not just features. Preserve V1 tests and rollback path. Student can explain objective, complexity, train/test split, tree splits and limitations. Verify actual Innovation Village eligibility separately; no claim of first-ever invention or revenue uplift.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.
