# Phase 06 — Checkout and analytics

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Implement simulated checkout (no payment gateway). Revalidate server-calculated total, budget, compatibility, ownership, quantity/stock; transaction.atomic order and stock updates; preserve price/name/SKU snapshots, clear cart only on success. Handle duplicate checkout submission safely (idempotency token or documented robust guard). Order history and detail scoped to user. Add budget usage, remaining, category spend, recommendation score breakdown and before/after savings; use simple HTML/CSS chart first, Plotly only if approved, locally available and understood. No fabricated conversion metrics. Test successful order, stock reduction, invalid/over-budget cart, rollback, double submit, order isolation and empty analytics. Explain atomicity and snapshot prices.

## Acceptance gate

Checkout creates one mock order with correct totals and inventory, rejected checkout preserves state, history isolated; student can explain atomic transaction and why SQLite is suitable for local demonstration but not high concurrency.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.
