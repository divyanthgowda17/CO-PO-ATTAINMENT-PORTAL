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
