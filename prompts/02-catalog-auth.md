# Phase 02 — Authentication and catalogue

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Implement registration, login/logout using Django built-ins; POST logout and CSRF. Add base layout, home, catalogue/search/category/price filtering, product detail; active products only; validate query values, use ORM, avoid unnecessary queries. Use Bootstrap and simple CSS, local placeholders or properly licensed images. Configure responsive semantic templates, messages, no external tracking. Add tests for auth, catalog filters, invalid inputs and hidden products. Do not implement cart/recommendation yet. Explain request URL -> view -> ORM -> template -> response, template escaping and password hashing.

## Acceptance gate

Register, sign in/out, browse/search/filter and view a product manually; test unauthenticated access and invalid queries. Student traces a URL to a view, writes one simple filter and explains template variables and authentication.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.
