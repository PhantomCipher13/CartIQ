# Phase 01 — Django setup and database

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Verify local Python version and create .venv; install Django 5.2 LTS and compatible Pandas, lock exact verified dependencies in requirements.txt. Initialize project `cartiq`, app `shop`; configure templates/static, SQLite, timezone and environment-based secret for non-demo use. Implement model schema and constraints from BLUEPRINT, initial migrations, admin, forms for cross-field validation, and small idempotent seed command and documented fictional data. Use DecimalField; unique SKU, positive quantity, valid stock/rating/priority, relationship uniqueness; reject self references. Add tests for model/admin/service validation, seed idempotence. Add .gitignore; do not commit runtime DB or secrets. Use one app and plain Django. Explain settings, migrate vs makemigrations, primary/foreign keys, ORM and model validation vs database constraints.

## Acceptance gate

Django check passes, migrations apply on fresh DB, makemigrations --check --dry-run passes, admin can inspect 12–20 seeded products, seed twice gives same catalogue counts, invalid relationships rejected. Student creates one product and explains ORM SQL mapping, Decimal and relationship diagram.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.
