# CO–PO Attainment Portal

**Standardizing CO–PO Attainment** — MCA minor project, Department of MCA.

A centralized web portal that replaces manual consolidation of CIE, SEE and CES spreadsheets: faculty enter or import
assessment data, the system validates it, calculates CO and PO attainment with **configurable, versioned institutional
rules**, and generates the standard **six-sheet Excel workbook**.

> **Academic-rule notice.** The supplied sample workbook shows CIE 60 % / SEE 30 % / CES 10 % and a student threshold
> of 50. The portal ships these only as a **demonstration configuration**. Every result calculated with a non-approved
> configuration is labelled *demonstration* in the UI and in the Excel file. Faculty must confirm the rules listed in
> [docs/DECISIONS_AND_ASSUMPTIONS.md](docs/DECISIONS_AND_ASSUMPTIONS.md) before official use. All bundled data is synthetic.

## Features

| Area | What works |
|---|---|
| Authentication | JWT login, bcrypt password hashing, roles **admin / faculty / department coordinator**, password change, account disable |
| Authorization | Enforced in the API per role and per course offering (faculty: assigned offerings only; coordinators: own department, read-only) |
| Academic data | Departments, programs, POs/PSOs, academic years, semesters, courses (theory, theory+lab, lab, elective), offerings per semester/section, faculty assignment, student master list, enrolment, elective registrations, NSAR/NSSR/withdrawn status |
| Outcomes | COs with % in syllabus, student threshold, baseline and adjusted targets; CO–PO articulation matrix with configurable levels and missing-mapping warnings |
| CIE | Assessments (test, quiz, experiential, assignment, lab, improvement…), question paper with max marks and CO mapping (multi-CO supported), marks grid with keyboard navigation and Excel paste, absent/exempt (never zero), validation, draft → submit, admin reopen |
| SEE | CO-wise upload (fraction or % auto-detected safely) or manual entry; question-wise SEE paper as an alternative; **total-only files rejected** with an explanation |
| CES | Survey scale and labels, items mapped to COs, response import with elective/roster checks, item statistics, non-respondent tracking |
| Imports | Reusable wizard: upload → column detection → preview → row-level errors/warnings → correct or exclude rows → commit valid rows → summary; full import history |
| Calculation | Pure engine with every institutional rule as a parameter; versioned configs (frozen once used), approval workflow; per-student, per-CO and course results with step-by-step explanations; stored input snapshot + fingerprint; **one-click reproducibility check** |
| PO attainment | Separate engine; articulation-weighted method clearly labelled demonstration until approved |
| Reports | Six-sheet workbook reproducing the sample layout (positions, merges, fonts, borders, formats, widths, formulas), in-browser preview, download, history |
| Dashboard | Role-scoped stats and charts (CO vs target, course & semester comparison, PO overview, CIE/SEE/CES contribution, distribution) with filters and table views; incomplete-data monitor |
| Audit | Logins (incl. failures), user/course/offering changes, imports, marks saves/submissions, configuration changes, calculations, report generation/download |

## Quick start (Docker)

Requirements: Docker with Compose v2.

```bash
cp .env.example .env          # then edit POSTGRES_PASSWORD and SECRET_KEY
docker compose up --build
```

Open **http://localhost:8080**. On first start the backend applies migrations and (with `SEED_DEMO_DATA=true`) loads
synthetic demo data:

| Role | Email | Password |
|---|---|---|
| Administrator | admin@demo.local | Demo@12345 |
| Faculty | faculty1@demo.local / faculty2@demo.local | Demo@12345 |
| Department coordinator | coordinator@demo.local | Demo@12345 |

Change or disable these accounts before any real use (see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)).

## Local development

Requirements: Python 3.12, Node 22+, Docker (for PostgreSQL) or a local PostgreSQL 16.

```bash
# database
docker run -d --name copo-dev-db -e POSTGRES_USER=copo -e POSTGRES_PASSWORD=copo -e POSTGRES_DB=copo -p 127.0.0.1:5432:5432 postgres:16-alpine

# backend (terminal 1)
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head
python -m app.seed                                     # synthetic demo data (optional)
uvicorn app.main:app --reload --port 8000              # API docs: http://localhost:8000/docs

# frontend (terminal 2)
cd frontend
npm ci
npm run dev                                            # http://localhost:5173 (proxies /api to :8000)
```

## Tests

```bash
cd backend && pytest -q                 # 42 tests: engine (incl. sample-workbook reproduction), API, permissions, imports, reports
cd frontend && npm test                 # 16 tests: login, guards, dashboard, data table, marks entry, import wizard, reports
cd frontend && npm run typecheck && npm run build
```

CI (`.github/workflows/ci.yml`) runs both suites, the production build, and `alembic upgrade head && alembic check`
against PostgreSQL.

## Repository layout

```
backend/                    FastAPI application                      (Developer A)
  app/core/                 settings, database, security
  app/models/               SQLAlchemy models (academic, assessment, system)
  app/schemas/              Pydantic request/response models
  app/api/routes/           HTTP routes (auth, organisation, courses, students, assessments, SEE/CES, imports, attainment, dashboard)
  app/services/engine/      pure CO and PO calculation engines + parameter schema
  app/services/importers/   Excel/CSV reader and per-kind validators
  app/services/reports/     six-sheet workbook builder
  app/seed.py               synthetic demo data
  alembic/                  migrations
  tests/
frontend/                   React + Vite + TypeScript + Tailwind       (Developer B)
  src/api, src/auth, src/components, src/pages, src/test
docs/                       decisions, architecture, deployment, tasks, team plan, log
docker-compose.yml          db + backend + frontend (nginx)
```

## Documentation

| File | Purpose |
|---|---|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Components, data model, calculation flow, security |
| [docs/DECISIONS_AND_ASSUMPTIONS.md](docs/DECISIONS_AND_ASSUMPTIONS.md) | Evidence from the source files, demo defaults, **questions for faculty** |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Production deployment, backups, upgrades |
| [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md) | Acceptance criteria → status; what remains |
| [docs/DEVELOPMENT_LOG.md](docs/DEVELOPMENT_LOG.md) | Dated record of work |
| [CONTRIBUTING.md](CONTRIBUTING.md), [docs/TEAM_PLAN.md](docs/TEAM_PLAN.md), [docs/TASKS.md](docs/TASKS.md), [docs/GITHUB_SETUP.md](docs/GITHUB_SETUP.md) | Team workflow, branches, issues |

## Team

| Role | Name | GitHub | Focus |
|---|---|---|---|
| Developer A | _TODO: name_ | _TODO: @username_ | Backend and data engineering |
| Developer B | _TODO: name_ | _TODO: @username_ | Frontend and user experience |
| Guide / faculty | _TODO: name_ | — | Reviews methodology |

## License
No license has been selected. All rights reserved by the authors until the team and institution decide otherwise.
