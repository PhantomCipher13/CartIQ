# Start here — CartIQ Antigravity development kit

This is an offline planning and learning kit, not a finished application. Start with the academic version; innovation is an extension. Read the faculty PDF alongside the blueprint. Keep a backup outside the project.

## Windows setup
1. Extract this ZIP. Create/open a local `CartIQ` folder in Antigravity. Copy this kit's files and `prompts/` into it (do not copy them into an unrelated repository). `AGENTS.md` belongs at the root of the workspace. If your installed Antigravity variant does not pick it up, explicitly tell the agent to read it in every session.
2. Verify Python and Git (`py --version`, `git --version`); install approved tools only if missing. Recommended Python 3.12 and Django 5.2 LTS with compatible versions of Pandas, Bootstrap 5 assets. Let the setup phase verify versions and record exact tested versions. Use a local virtual environment. Windows PowerShell can use `.venv\Scripts\python.exe` directly if activation is blocked.
3. Open a new Antigravity conversation in that workspace. Paste the initial prompt below. Review its plan; approve only after reading. Do not paste all phases into one chat.
4. After implementation, run the listed test commands, manually exercise the UI, read generated learning notes and answer the viva questions yourself. Only then approve the next phase. Save each phase as a local Git commit (no automatic push). If a new session starts, use the resume prompt below.
5. Before losing Plus, save this kit and the professor's PDF locally, and complete the early learning checkpoints if feasible. Antigravity has its own availability and limits; this kit works with any model that can edit the local repo, but does not guarantee access.

## Initial copy-paste prompt
```
Read AGENTS.md, BLUEPRINT.md, PROGRESS.md, LEARNING_HANDBOOK.md and prompts/00-foundation.md from this workspace. Act as my senior Django engineer and patient programming tutor. I am a second-year student and must explain all code to an industry evaluator. Follow the phase protocol; first propose the phase 00 plan only and wait for approval. Do not implement later phases, change the stack, or introduce machine learning yet. Ask me to confirm decisions that materially change scope. After approval, complete only phase 00 and stop at the learning gate.
```

## Resume prompt (use each new session)
```
Read AGENTS.md, BLUEPRINT.md, PROGRESS.md and the current git diff/log. Identify the first incomplete approved phase. Read its prompt file in prompts/. Report last verified status, outstanding failures, and the smallest next action. Do not assume prior conversations are available. Do not edit code until I approve the plan. If tests are failing, focus on those rather than beginning the next phase.
```

## After each phase
```
Audit the current phase against its acceptance criteria. Run relevant actual tests, Django system checks and manual browser checks where possible. Show exact commands, results, changed files and limitations. Teach me the core functions line by line and quiz me with five questions one at a time; do not reveal answers until I try. Give me a small change to implement myself. Update PROGRESS.md and docs/LEARNING.md and docs/VIVA.md based on real evidence. Do not mark my learning checkpoint complete until I can explain it. Stop.
```

## Debugging prompt
```
Do not rewrite the app. Read AGENTS.md and inspect the failing phase. Reproduce this error: [paste exact error, command and steps; remove secrets]. Explain the root cause in beginner-friendly terms, identify the smallest fix, and propose a regression test. Wait for approval, implement the fix, rerun the failing test and relevant suite, report actual output, and update PROGRESS.md. Do not silence validation or delete tests to pass.
```

## Scope control
Use the 11 prompts in order. Phase 10 is optional. Use the handbook for worked examples; VIVA_GUIDE.md for review; TEST_MATRIX.md for expected checks. Source links are for further study. Suggested schedule is adjustable, not an official deadline. No app or model was run or trained in creating this kit.
