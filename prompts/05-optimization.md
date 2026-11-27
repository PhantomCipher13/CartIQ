# Phase 05 — Greedy cart optimization and bundles

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Implement a pure greedy optimizer per BLUEPRINT: preserve main and user-locked items, consider cheaper compatible same-category alternatives, preserve quantity, check stock and duplicate target, choose max savings first and recompute, stop when feasible or exhausted. Return preview and reason; do not mutate until confirmation. Store proposal safely with cart version/ownership; revalidate all conditions on acceptance, reject stale proposal. Build ranked bundle by decreasing remaining budget, not all individual candidates at once. Display before/after, residual shortfall and user confirmation. Test original unchanged on preview, lock protection, quantity, savings, no solution, stale stock/price, acceptance and combined budget. Explain greedy vs exact search and stopping policy.

## Acceptance gate

₹57,000 cart with ₹55,000 budget becomes ₹54,200 via bag substitution under stop-when-feasible policy. Max-savings ₹52,000 is not claimed unless separate policy implemented. Bundle total within budget. Student can hand-run greedy loop and name a limitation.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.
