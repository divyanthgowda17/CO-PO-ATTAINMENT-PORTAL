# Implementation status

Status of the project acceptance criteria, as verified on 2026-11-29.

| # | Criterion | Status | Evidence |
|---|---|---|---|
| 1 | Users log in with assigned roles | Done | `test_login_success_failure_and_audit`, frontend login tests, E2E run |
| 2 | Admins create courses and manage students | Done | Course catalog, Students page, roster import; API tests |
| 3 | Faculty access assigned courses only | Done | `test_offering_visibility_by_role` |
| 4 | Faculty configure COs and CO–PO mappings | Done | COs & CO–PO tab; `test_cos_and_matrix` |
| 5 | Faculty configure CIE assessments and question mappings | Done | Assessments tab; `test_question_configuration_validation` |
| 6 | Faculty enter student marks | Done | Marks grid (typing, Excel paste, attendance) + marks import; `test_marks_validation_is_atomic`, frontend marks tests |
| 7 | Faculty upload and validate SEE | Done | SEE tab + import; total-only rejection; fraction/percent detection |
| 8 | Faculty upload and configure CES | Done | CES tab; elective/roster checks |
| 9 | CO attainment calculated | Done | Engine tests incl. sample-workbook row reproduction; E2E |
| 10 | PO attainment with configured method | Done (method awaits approval) | `test_po_*`; provisional until approved |
| 11 | Dashboard shows real database data | Done | `test_dashboard_reflects_database` |
| 12 | Six-sheet workbook generated and downloaded | Done | Report tests; LibreOffice recalculation of every formula matched the engine (1104 + 88 cells, 0 mismatches) |
| 13 | Invalid data detected and explained | Done | Import, marks, matrix, config validation tests |
| 14 | Important operations audited | Done | Audit assertions in report test |
| 15 | Backend and frontend tests pass | Done | 54 backend, 16 frontend |
| 16 | Starts with the documented process | Done | `docker compose up --build` verified; local dev verified |
| 17 | Two independent workstreams | Partly | Backend work is in pull request [#1](https://github.com/divyanthgowda17/CO-PO-ATTAINMENT-PORTAL/pull/1) and frontend work in [#2](https://github.com/divyanthgowda17/CO-PO-ATTAINMENT-PORTAL/pull/2); both reached `main` through [#4](https://github.com/divyanthgowda17/CO-PO-ATTAINMENT-PORTAL/pull/4); the code was written with AI assistance in one session, so authorship must be represented honestly (see below) |

## Verification performed

- Backend: `pytest` (SQLite) and migrations on PostgreSQL 16 (`alembic upgrade head`, `alembic check` — no drift).
- Frontend: `tsc`, Vitest, production build.
- Docker: full stack built and started; migrations, SPA routing, API proxy and report download verified.
- End-to-end in Chrome (headless) against the Docker stack: admin created a course and offering, assigned faculty and
  enrolled students; faculty added a CO, configured a paper, pasted marks, marked an absentee, saved, submitted,
  imported SEE (with a rejected unknown USN), calculated, verified reproducibility, previewed and downloaded the report;
  coordinator saw the course read-only. No browser errors.
- Importers checked locally against the supplied real source files (not committed).

## Remaining work / limitations

- **Faculty confirmation of every rule** in `DECISIONS_AND_ASSUMPTIONS.md` §4, then create and approve the official configuration.
- **PO method** needs institutional approval (and attainment levels if level-based).
- Workbook reproduces the sample layout programmatically; if the institution has a newer official template, compare
  side by side and adjust `excel_report.py`.
- No password-reset-by-email (admins reset passwords); no SSO.
- Department coordinators cannot edit; they review. Programme-level PO aggregation across courses is shown on the
  dashboard as a simple average of course PO values.
- Large-scale performance (thousands of students per offering) was not load-tested.
- The two-developer contribution history: this code was produced in one AI-assisted session and committed with
  co-author attribution. Each developer should review, understand and present the part they own, open the pull
  requests from their branch, and review the other's PR. Do not claim commits as solely hand-written.
