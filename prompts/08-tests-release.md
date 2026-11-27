# Phase 08 — Test, audit and academic release

Copy the text below into Antigravity (or ask it to read this file).

## Prompt

Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and relevant existing code. Follow the phase protocol. Act as senior engineer and tutor, not an autonomous feature factory. First give a small plan and wait for my approval.

Read TEST_MATRIX.md and map each case to real test function or documented manual check. Add missing meaningful tests; audit security (CSRF, authorization, escaping, secrets, server price, validation), data integrity and algorithm invariants. Verify clean setup from repository in a separate temporary workspace only with permission; seed, migrate, run test suite, Django check, migrations check. Record actual outputs and environment. Document setup, architecture, algorithms, screenshots (if captured), limitations, synthetic data, AI assistance per college policy, and references in README. Prepare academic release candidate tag only after student approval; no deployment or push by default. Do not change expected tests to fit bugs.

## Acceptance gate

All mandatory gates pass or explicit blockers resolved; README reproducible; evidence saved; no secrets or DB committed; student can recreate setup and identify test coverage and limitations.

Before stopping, provide the actual test results, exact commands, files changed, demo steps, five viva questions with answers separate, and three exercises. Update PROGRESS.md and learning docs. Do not proceed to next phase until I approve.
