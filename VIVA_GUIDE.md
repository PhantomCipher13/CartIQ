# CartIQ viva preparation

Practice answers in your own words. The actual implementation may vary; check the code before claiming any feature works. These are model answers for the proposed design.

| Question | Expected explanation |
|---|---|
| What is CartIQ? | Explainable budget-aware shopping decisions: compatibility checks, ranked accessories and proposed cost-saving replacements. |
| How is it different from an ordinary store? | A reusable decision engine operates on the cart and explains eligibility, ranking and proposed changes. |
| Is it unique globally? | No; recommendation and bundle systems exist. Our differentiator is the specific customer-first workflow, locks, constraints and explainability. |
| Is this AI? | V1 is deterministic rule-based logic, not trained ML. If V2 uses a trained model, distinguish its role and evidence. |
| Why Django? | Built-in routing, templates, forms, ORM, admin and authentication; enough for a complete local full-stack demo. |
| What is MVT? | Model represents data, view handles request and response, template renders presentation. |
| Why SQLite? | Simple local relational database with no separate server; concurrency and scaling limitations. |
| ORM vs SQL? | ORM expresses queries using Python model APIs; database still executes SQL. |
| What is a foreign key? | Reference to a related row, e.g. product.category. |
| What is CartItem? | Join model connecting a cart with a product, quantity and lock. |
| Why store prices on OrderItem? | Preserve historical purchase total despite future catalogue changes. |
| Why Decimal and paise? | Exact monetary arithmetic; floats can introduce representation errors. |
| Where is OOP? | Django model classes and optional meaningful service strategies, not forced inheritance. |
| Where are sets useful? | Unique selected IDs and membership tests. |
| Why Pandas? | Tabular candidate filtering, score calculation, sorting and reporting. Not the database. |
| How are compatible products found? | Curated directed rules and explicit compatibility relations with approved primary; unknown excluded. |
| Why is compatibility both a filter and weight? | Faculty baseline fixes C at 100 for eligible items. It doesn't alter relative rank; other factors do. |
| Explain score formula. | 0.40C+0.25P+0.20B+0.15R, components 0–100, normalized and sorted with deterministic ties. |
| Why does lower price give higher B? | Intentional affordability preference, not a proof of higher quality. |
| Is score probability? | No; heuristic weighted score. |
| What happens with empty cart or exhausted budget? | No complementary recommendations; explanatory status, optimizer only if relevant. |
| How do you prevent duplicate or unavailable recommendations? | Candidate filtering and stable deduplication, then fresh validation before mutation. |
| Complexity? | Naive nested matching O(NM); sorting K candidates O(K log K); exact implementation and query costs must be checked. |
| Explain greedy. | Choose currently highest savings eligible substitution, re-evaluate, stop on feasibility or exhaustion. |
| Does greedy guarantee optimum? | No; depends on objective and feasible combinations. Show a counterexample. |
| Why ₹54,200 not ₹52,000? | Stop-at-budget policy changes bag only; max-savings policy changes both. Different objective. |
| What is a locked product? | Preserved by optimizer; explicit manual user actions still follow policy and validation. |
| Can individually affordable items form an unaffordable bundle? | Yes; update remaining budget after each selection and validate jointly. |
| What happens if no solution? | Explain infeasibility and shortfall; never silently remove main item or promise success. |
| Why JSON and Fetch? | Browser-server structured data exchange, dynamic updates without full page refresh. |
| How do you prevent price manipulation? | Server reads current price from DB and computes totals; client price ignored. |
| GET vs POST? | GET for reads, POST for changes with CSRF; no side effects on GET. |
| Authentication vs authorization? | Identity vs permission to access object. Scope every cart/order to user. |
| What is CSRF? | Cross-site request forgery; token verifies legitimate unsafe browser requests. |
| How do you reduce XSS? | Template autoescape, textContent, avoid rendering untrusted HTML. |
| What is atomicity? | Checkout operations succeed together or roll back. |
| How do you test? | Unit tests for pure services, Django integration tests for DB/views/auth, browser checks for user flows. |
| Did you prove increased sales? | No unless real experiments exist; demo shows constraints and savings, not conversion uplift. |
| How was data collected? | Describe actual fictional/curated dataset and licensing; do not invent real users. |
| How did you use AI coding tools? | Describe actual assistance honestly and explain how you reviewed, understood and tested it, following college policy. |
| What is a Decision Tree? (optional) | A supervised model learns feature splits that reduce class impurity. |
| Why separate training and testing? | Evaluate generalization on unseen examples; prevent leakage. |
| What is overfitting? | Fitting training peculiarities instead of generalizable patterns. |
| Can model bypass rules? | No; hard constraints always checked independently. |
| Why might synthetic accuracy be misleading? | Model may learn label generator rules rather than actual customer preferences. |
| Future scope? | Goal-based builder, comparison of strategies, real feedback, reusable merchant adapter; no production claim. |

## Practical examiner exercises
1. Change one product's stock to zero using admin; predict recommendation and show actual response.
2. Change a rule priority; recompute score by hand and verify ranking.
3. Send invalid quantity and forged price via a test; explain why no cart mutation occurs.
4. Lock the primary product, preview optimization and show original cart remains unchanged until approval.
5. Draw browser -> view -> ORM -> service -> JSON -> JS; point at actual files and functions.
6. Run test suite and explain one regression test line by line.
7. Show a failed case (unknown compatibility or impossible budget) gracefully.

## 5-minute demo
0:00–0:40 problem and differentiator; 0:40–1:30 browse laptop, add accessories, set budget; 1:30–2:20 show recommendations/reasons and rejected incompatible accessory; 2:20–3:10 over-budget optimization, preview and approval; 3:10–3:50 mock checkout and analytics; 3:50–4:30 show architecture, Pandas score and tests; 4:30–5:00 limitations and future innovation. Use actual working seeded examples, do not invent test counts. Backup with screenshots from own running app if needed.
