# Phase 03 — Cart and budget

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Implement one active cart per user, add/remove/update quantities, user-controlled locks (primary always protected), set positive budget, server total with Decimal, remaining and utilization. Accept over-budget drafts with clear warning; prevent stock excess, invalid quantities, unauthenticated mutations and access to another user’s cart. Use POST forms or Fetch with CSRF, safe validation, no client price trust. Show budget status and accessible dynamic cart panel; no recommendations yet. Use integer paise in JSON. Add tests for exact boundary, no budget, empty cart, negative/zero quantity, forged price, ownership, quantity>stock, locked product policy. Explain Django forms, session auth, CSRF, DOM events, JSON and integer paise.

## Acceptance gate

Cart totals reproduce hand calculation including quantity; invalid updates leave state unchanged; cart isolation and CSRF verified; student explains POST vs GET and traces a cart update end-to-end.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.
