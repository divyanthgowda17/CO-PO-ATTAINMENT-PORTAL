# Architecture

```mermaid
flowchart LR
  B[Browser<br/>React SPA] -->|/api, JWT| N[nginx<br/>static + reverse proxy]
  N --> A[FastAPI<br/>routes = auth + validation]
  A --> S[Services<br/>importers · attainment · reports · readiness · audit]
  S --> E[Pure engines<br/>CO engine · PO engine]
  S --> D[(PostgreSQL)]
```

## Layers

| Layer | Responsibility | Must not |
|---|---|---|
| `api/routes` | HTTP, authentication, **authorization** (`api/deps.py`), request validation, transactions, audit calls | contain formulas |
| `services/*` | Load DB data into engine inputs, run imports, build workbooks, readiness checks | depend on HTTP |
| `services/engine` | `co_engine.calculate(input, params)`, `po_engine.calculate_po(...)` — pure, deterministic, explained | touch the database |
| `models` | Normalised schema with FKs, unique constraints, check constraints, indexes | — |

## Calculation flow

1. `readiness()` checks required data (roster, COs, CIE configured; warnings for drafts, unmapped questions, SEE/CES gaps).
2. `build_input()` snapshots enrolments (with eligibility), COs, every assessment's questions/CO mapping/marks/attendance,
   SEE CO scores (or the question-wise SEE paper) and CES items/responses.
3. The engine computes per student and CO the CIE / SEE / CES percentage, each in state *value*, *missing* (→ student
   incomplete), *excluded* (→ weights renormalised for that student) or *unavailable* (CO not assessed in that component).
4. Score = Σ weight × % on the CO's scale; attained if ≥ the CO's threshold. Cohort attainment uses the configured
   denominator; target from the configured basis; explanation lines are generated per CO.
5. The PO engine combines CO attainment with the articulation matrix (method configurable; demo-labelled until approved).
6. A `CalculationRun` stores config snapshot, input snapshot, SHA-256 fingerprint, engine version and results.
   `POST /runs/{id}/verify` re-executes the snapshot and compares.
7. Reports are generated **from the run's input snapshot**, never from live data, so a report always matches its run.

## Data model (main tables)

`users` · `departments` · `programs` · `program_outcomes` · `academic_years` · `semesters` · `courses` ·
`course_offerings` (course × semester × section; SEE mode; config) · `faculty_assignments` · `students` ·
`enrolments` (registration type regular/elective, eligibility) · `course_outcomes` · `co_po_mappings` ·
`assessments` (CIE/SEE, draft/submitted) · `assessment_questions` · `question_co_mappings` · `assessment_attendance`
(present/absent/exempt) · `student_marks` · `see_co_scores` · `ces_surveys` · `ces_items` · `ces_item_co_mappings` ·
`ces_responses` · `calculation_configs` (name+version, status, JSON params) · `calculation_runs` · `generated_reports`
(file bytes + preview) · `import_batches` (rows, issues, summary) · `audit_logs`.

## Security

- Passwords: bcrypt. Tokens: HS256 JWT (`SECRET_KEY` mandatory in production; startup refuses the dev default).
- Every route checks role and offering access server-side (`get_offering_for_view` / `get_offering_for_edit`);
  closed offerings are read-only for faculty; submitted assessments are locked until an admin reopens them.
- Uploads: extension + signature check, size limit (`MAX_UPLOAD_MB`), parsed with pandas/openpyxl only (no macros).
- Marks saves are atomic: one invalid entry rejects the whole save with every error listed.
- nginx adds `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`.
