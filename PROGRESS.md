# CartIQ progress — update only with evidence

Start target: 26 Nov 2026. Approximate academic deadline: late Jan 2027; confirm actual date. Plus expiry assumed before 18 Dec. Antigravity access/quota is separate and not guaranteed by this plan.

| Phase | Target window | Status | Test evidence / commit | Student checkpoint |
|---|---|---|---|---|
| 00 Foundation | Nov 26–28 | **Complete** | 22/22 unittest pass · commit `31ce110` | Pending student viva sign-off |
| 01 Setup and models | Nov 29–Dec 4 | Not started | — | — |
| 02 Catalogue and auth | Dec 5–9 | Not started | — | — |
| 03 Cart and budget | Dec 10–13 | Not started | — | — |
| 04 Compatibility and ranking | Dec 14–17 | Not started | — | — |
| 05 Optimization and bundles | Dec 18–24 | Not started | — | — |
| 06 Checkout and analytics | Dec 25–30 | Not started | — | — |
| 07 UI and accessibility | Dec 31–Jan 5 | Not started | — | — |
| 08 Testing and academic release | Jan 6–12 | Not started | — | — |
| 09 Learning, demo and viva | Jan 13–20 | Not started | — | — |
| 10 Optional innovation extensions | after V1 gate; after submission if time tight | Not started | — | — |

Jan 21–24 buffer (adjust to actual deadline). Approximately 2 hours/day, 6 days/week is suggested. Prioritize understanding; if a phase slips, reduce optional scope instead of skipping tests.

## Session handoff — Phase 00

Date: 2026-11-27 / Phase 00 / branch: master / commit: 31ce110

Completed features:
- docs/ARCHITECTURE.md (data flow, ER, monetary design, security rules, known limitations)
- docs/LEARNING.md (Python fundamentals: list/dict/set, pure functions, determinism, paise, Git)
- docs/VIVA.md (5 viva Q&A pairs for Phase 00)
- exercises/phase00_filter.py (filter + rank algorithm, demo trace, 22 unit tests)
- .gitignore, .gitattributes, Git repository initialised

Tests actually run and outputs:
  Command: C:\Python311\python.exe exercises/phase00_filter.py
  Result : Ran 22 tests in 0.001s — OK (all pass)
  Demo   : 4 accepted (H1 92.05, M2 90.0, B1 89.0, M1 87.9), 3 rejected

What I can explain without help:
  (Student to fill in after reviewing the code and docs)

Remaining bugs and risks:
  - Python 3.11.9 used instead of 3.12; documented as approved deviation
  - Django not yet installed (Phase 01 task)
  - No venv yet (Phase 01 task)

Next smallest task:
  Phase 01 — create venv, install Django 5.2 LTS, scaffold Django project

Decisions/deviations approved:
  - Python 3.11.9 (not 3.12) — compatible with Django 5.2 and Pandas 2.x; approved in plan

---

## Session handoff template
Date / phase / branch / last commit:
Completed features:
Tests actually run and outputs:
What I can explain without help:
Remaining bugs and risks:
Next smallest task:
Decisions/deviations approved:
