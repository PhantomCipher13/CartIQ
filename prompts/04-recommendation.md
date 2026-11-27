# Phase 04 — Compatibility and Pandas ranking

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Implement explicit curated compatibility and recommendation rules using the approved schema, no unknown compatibility assumption. Support one primary product in initial scope. Build pure service input records from ORM; filter candidates and consolidate duplicate rule matches deterministically; Pandas DataFrame filtering and scoring exactly as BLUEPRINT; top five sorted score desc, price asc, SKU asc. Return reason, score components and reject counts using JsonResponse. Wire Fetch with loading/empty/error states and safe DOM rendering. Empty cart/missing budget/zero remaining/over budget returns explicit status. No live model or automatic cart mutations. Test formula, duplicate rules, exact budget, invalid data, all hard gates and deterministic tie breaking. Explain why compatibility term is constant, how masks work, sort complexity and what score does not mean.

## Acceptance gate

Manual mouse vs hub example gives expected 94.4 and 90.8; incompatible/out-of-stock/unknown/duplicate/over-budget never recommended; test returns same order twice; browser reflects cart changes. Student traces DataFrame filter and computes one score without assistance.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.
