# Development log

A dated record of meaningful progress: what was done, by whom, what was decided and what is next. Add an entry when a milestone task finishes, a decision is made, a faculty answer arrives, or something important goes wrong. Keep entries short and factual. Do not record work that was not done.

## How to add an entry
Copy the template, put the newest entry at the top of the "Entries" section, and include the log update in the same PR as the work where possible.

```
### YYYY-MM-DD — short title
- Who: Developer A / Developer B / both
- Tasks: M2-05, M2-06
- What was done:
- Decisions (and why):
- Problems or open questions:
- Next:
```

## Entries

### 2026-12-22 — Real courses, validation and report graphs
- What was done: compared the engine with six real course workbooks (docs/VALIDATION_REPORT.md); added best-of groups, scaling, CO shares and declared CO maxima; replaced the synthetic seed data with a loader for the department's workbooks; added graphs to the Excel report and the CO–PO page; redesigned the dashboard and sign-in page.
- Decisions: results from unapproved rules are marked "provisional"; marks above a question's maximum are kept, reported and capped at 100 % per CO.
- Next: faculty enter CO–PO levels and confirm the points listed in the validation report.

### 2026-11-29 — Full portal implemented (AI-assisted), on three branches for review
- Who: generated with AI assistance (Claude) at the team's request; commits carry co-author attribution. Developer A owns review of `feat/backend-development`, Developer B of `feat/frontend-development`; both review `chore/deployment-and-docs`.
- What was done:
  - Source analysis of `MCA262IA_DevOps_Batch_2024.xlsx`, the IOT ZIP and DevOps CIE/SEE/CES files (findings and three sample-workbook inconsistencies in DECISIONS_AND_ASSUMPTIONS.md).
  - Backend: PostgreSQL schema + Alembic migration, JWT/bcrypt auth, role and offering authorization, academic data, assessments and marks, SEE/CES, import workflow, versioned calculation configs, CO and PO engines, reproducible runs, six-sheet workbook, dashboard, audit, seed data. 42 tests.
  - Frontend: TypeScript migration, Tailwind UI kit, dashboard with charts, offering workspace (9 tabs), import wizard, report preview, admin pages. 16 tests.
  - Docker Compose (db + backend + nginx frontend), CI workflow, documentation.
- Decisions: sample-workbook method implemented as a *demo* configuration; blank marks and CES non-respondents make a student incomplete rather than zero; total-only SEE files rejected; reports built from run snapshots.
- Verified: tests, PostgreSQL migration drift check, Docker stack, browser end-to-end workflow, LibreOffice recalculation of all report formulas (0 mismatches).
- Open questions: DECISIONS_AND_ASSUMPTIONS.md §4 (weights, thresholds, absentees/denominator, CES and PO methods).
- Next: each developer reviews and walks through their branch; open PRs into `develop`; meet the guide to confirm rules and approve a configuration.

### 2026-11-27 — Repository prepared for collaboration (not yet committed)
- Who: prepared with AI assistance from the supplied starter ZIP; to be committed by the team
- Tasks: groundwork for M1-01 to M1-04
- What was prepared:
  - README, CONTRIBUTING, `.gitignore`, PR and issue templates.
  - `docs/TEAM_PLAN.md`, `docs/PROJECT_ROADMAP.md`, `docs/TASKS.md` and `docs/tasks.csv` (68 tasks, 6 milestones), `docs/GITHUB_SETUP.md`.
  - `scripts/github_setup.py` to create labels, milestones and issues (dry run by default; nothing has been run against GitHub).
- Application code: not changed. All files under `backend/` and `frontend/` are exactly as supplied.
- Checked in a scratch copy of the starter: backend `pytest` passed (4 tests); `npm install` and `npm run build` succeeded.
- Observations:
  - `frontend/package.json` uses `"latest"` for every dependency and the starter has no lockfile (task M1-09).
  - The backend is a single `main.py` with in-memory data and hard-coded demo weights (tasks M2-03, M4-10).
  - The export is a simplified six-sheet workbook, not the institutional layout (task M5-04).
- Not done: no GitHub repository, issues, branches, pull requests or commits have been created.
- Next: Developer A creates the repository and pushes the initial code (M1-01); Developer B enables branch protection (M1-02).
