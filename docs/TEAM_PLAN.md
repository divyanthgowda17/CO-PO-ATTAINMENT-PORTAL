# Team plan

Two developers, shared ownership of the project, specialised ownership of the code. Fill in names and GitHub usernames in the README team table before the first PR.

> This file replaces the earlier starter plan, which used different branch names (`feat/backend-calculation-export`, `feat/frontend-portal`) and six larger issues. The branch names below and the task list in [TASKS.md](TASKS.md) are now the plan of record.

## Roles

| | Developer A — Backend and data engineering | Developer B — Frontend and user experience |
|---|---|---|
| Name / GitHub | _TODO_ | _TODO_ |
| Long-lived branch | `feat/backend-development` | `feat/frontend-development` |
| Main folders | `backend/` | `frontend/` |
| Owns | Backend architecture, FastAPI endpoints, database design, CO–PO calculation engine, CIE / SEE / CES processing, Excel generation, backend validation and tests | React architecture, dashboard and navigation, course and student screens, CO–PO configuration screens, marks entry and import screens, results visualisation, frontend tests and API integration |
| Task count | 32 | 36 |

Counts come from [TASKS.md](TASKS.md). They are a plan, not a measure of contribution; reviews and integration work count too.

## What both developers do
Neither person owns documentation, testing or integration alone.

| Shared area | Developer A | Developer B |
|---|---|---|
| Pull request review | Reviews every frontend PR | Reviews every backend PR |
| Documentation | Database schema, architecture, API and setup notes for the backend (M1-10, M2-01, M6-08) | API contract, user guide, README setup check, faculty methodology record (M2-09, M4-09, M6-07) |
| Testing | Backend unit and integration tests (M2-10, M6-01, M6-03) | Hand-verified calculation cases, export tests, manual end-to-end test report, frontend tests (M4-11, M5-05, M6-02, M6-04) |
| Integration | Backend side of each integrated flow; fixes API issues found | Frontend side of each integrated flow; first to hit API problems and file them |
| Reviewing each other's area | Accessibility and responsive review of frontend (M3-08) | Schema review against screen needs (M2-02) |
| Release | Final merge and tag (M6-11) | Approves the release PR; demo script and rehearsal (M6-10) |
| Faculty contact | Joins faculty meetings; checks the record of answers | Leads the faculty question list; records answers |

Each developer should be able to explain the whole flow in the final viva: roster → assessment setup → marks → SEE and CES import → calculation → six-sheet workbook.

## Review pairing
- Developer A's PRs → reviewed by Developer B.
- Developer B's PRs → reviewed by Developer A.
- A review means: pull the branch, run it, read the diff, leave at least one substantive comment, then approve or request changes.

## Working agreement
- Never commit to `main` or `develop`; use pull requests ([CONTRIBUTING.md](../CONTRIBUTING.md)).
- Short sync at least twice a week (agenda: what merged, what is blocked, what is next, which PRs await review). Record decisions in [DEVELOPMENT_LOG.md](DEVELOPMENT_LOG.md).
- A task is blocked when it needs a faculty answer or another task. Label it `blocked` and say why.
- Anything that adds a dependency or changes the data model needs the other developer's agreement in the PR before merge.

## Definition of done (per task)
- Acceptance criteria in [TASKS.md](TASKS.md) are met.
- Tests added or updated; backend tests and frontend build pass.
- PR reviewed and approved by the other developer.
- Docs updated if behaviour, setup or decisions changed.
- No secrets and no real student data.

## Definition of done (per developer, for the final report)
- Several meaningful commits spread over the project, not one bulk commit.
- At least one PR into `develop` per milestone they own work in.
- At least one useful review comment on the other developer's PRs.
- Can demonstrate and explain their own module and the integrated flow.
- The final report lists only work that person actually did. The git history and the issue board are the evidence.

## Decisions that need both people
- Database access and migration approach (M2-04).
- Adding a frontend test runner (M3-07).
- Anything affecting the calculation rules (M4-09 first, then M4-10).
