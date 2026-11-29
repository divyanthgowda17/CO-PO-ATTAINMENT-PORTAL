# CO–PO Attainment Portal

**Standardizing CO–PO Attainment** — an MCA minor project (RV College of Engineering, Department of MCA).

The goal is a centralized web portal that replaces the manual consolidation of CIE, SEE and CES data in separate Excel files with a validated, auditable workflow that produces the institutional six-sheet CO–PO attainment workbook.

> **Academic-rule notice:** The sample workbook supplied for analysis shows CIE 60%, SEE 30%, CES 10%, a student-level CO score target of 50, and editable cohort target percentages in the Course Details sheet. These are implemented as **demo defaults**, not declared universal RVCE rules. Confirm the applicable course's official method with faculty before using real marks. See [docs/DECISIONS_AND_ASSUMPTIONS.md](docs/DECISIONS_AND_ASSUMPTIONS.md).

## Objectives
- Reduce manual Excel consolidation and repeated calculation.
- Standardize data entry and attainment calculation across courses.
- Catch errors early: duplicate or malformed USNs, missing or out-of-range marks, students not registered for a course or elective.
- Support theory, theory-plus-lab, lab-only and elective courses through configuration rather than hard-coded rules.
- Produce a reproducible, downloadable six-sheet Excel report.
- Provide access control and an audit trail.

## Current status
**Demo MVP only.** The starter code runs, but it is a prototype, not the finished system.

| Area | State |
|---|---|
| Backend (FastAPI) | Runs. In-memory data for 8 synthetic students. 4 tests pass (checked when this repository was prepared). |
| Frontend (React + Vite) | Builds. Single-page demo: edit targets, calculate, download. |
| Excel export | Simplified workbook with the six expected sheet names. Not yet a copy of the institutional template. |
| Database | None. PostgreSQL is planned. |
| Authentication | None. |
| Methodology | Demo defaults only. Faculty confirmation pending. |

Planned work is broken into milestones in [docs/PROJECT_ROADMAP.md](docs/PROJECT_ROADMAP.md) and individual tasks in [docs/TASKS.md](docs/TASKS.md).

## Team

| Role | Name | GitHub | Focus |
|---|---|---|---|
| Developer A | _TODO: name_ | _TODO: @username_ | Backend and data engineering |
| Developer B | _TODO: name_ | _TODO: @username_ | Frontend and user experience |
| Guide / faculty | _TODO: name_ | — | Reviews methodology |

Division of work and review pairing: [docs/TEAM_PLAN.md](docs/TEAM_PLAN.md).

## Stack
- Frontend: React + Vite
- Backend: Python + FastAPI
- Export: openpyxl
- Demo storage: in-memory seed data (resets when the backend restarts)
- Planned storage: PostgreSQL
- Version control: Git and GitHub

## Repository layout
```
.
├── backend/                 FastAPI application (Developer A)
│   ├── app/main.py
│   ├── tests/
│   └── requirements.txt
├── frontend/                React + Vite application (Developer B)
│   ├── src/
│   └── package.json
├── docs/                    Plans, tasks, decisions, development log
├── scripts/github_setup.py  Optional helper to create labels, milestones and issues
├── .github/                 PR template and issue templates
├── CONTRIBUTING.md
└── README.md
```

## Setup

### Requirements
- Python 3.10+
- Node.js 18+ and npm
- Git

### Backend
```bash
cd backend
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest                          # should pass
uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs · Health check: http://localhost:8000/api/health

### Frontend
Open a second terminal:
```bash
cd frontend
npm install
npm run dev
```
Open the URL printed by Vite (normally http://localhost:5173). The backend must be running on port 8000.

> `frontend/package.json` currently uses `"latest"` for every dependency and has no lockfile, so two machines can install different versions. Task M1-09 fixes this.

## Features in the demo
- Course and CO metadata for an illustrative DevOps Automation course
- Editable student-level CO score threshold and per-CO cohort target %
- Sample CIE / SEE / CES CO-wise data for 8 synthetic students
- Validation of target ranges
- CO score = CIE × 0.60 + SEE × 0.30 + CES × 0.10
- A student attains a CO when the weighted score meets the configured threshold
- Course actual attainment % = students attaining the CO ÷ eligible enrolled students × 100
- Target met when actual attainment % ≥ configured cohort target %
- Six-sheet Excel export: Course Details, Student List, CIE, SEE, CES, CO Attainment

Demo walkthrough: [docs/TOMORROW_DEMO.md](docs/TOMORROW_DEMO.md).

## Important data limitations
- The sample workbook has a SEE sheet with CO1–CO4 values, and the supplied source folders include CO-wise SEE files, so the demo accepts **CO-wise SEE values**.
- A SEE file with only USN and total marks cannot give defensible CO-wise scores. The portal must reject it for CO-wise calculation, or mark SEE as pending, until a question-level mapping or a faculty-approved alternative exists.
- The demo uses synthetic student IDs. **Do not commit real student names, USNs or marks.**
- CES scale, item-to-CO mapping and aggregation are simplified in the demo and need faculty confirmation.

## Known limitations
- No authentication or role-based access.
- Data resets when the API restarts.
- No PostgreSQL integration.
- CIE is CO-wise percentages; question-level assessment setup is not built.
- CES import parsing and exact template fidelity are not built.
- No CO-to-PO calculation yet.

## Working on this project
Read [CONTRIBUTING.md](CONTRIBUTING.md) before your first commit. In short: never commit to `main`; branch from `develop`; open a pull request; the other developer reviews it.

## Documentation index
| File | Purpose |
|---|---|
| [CONTRIBUTING.md](CONTRIBUTING.md) | Branches, commits, pull requests, reviews, merge conflicts |
| [docs/TEAM_PLAN.md](docs/TEAM_PLAN.md) | Who owns what, review pairing |
| [docs/PROJECT_ROADMAP.md](docs/PROJECT_ROADMAP.md) | Phases, milestones, dependencies, risks |
| [docs/TASKS.md](docs/TASKS.md) | All tasks with IDs, owners, acceptance criteria |
| [docs/GITHUB_SETUP.md](docs/GITHUB_SETUP.md) | Creating the repository, labels, board; kickoff checklist |
| [docs/DEVELOPMENT_LOG.md](docs/DEVELOPMENT_LOG.md) | Dated record of meaningful progress |
| [docs/DECISIONS_AND_ASSUMPTIONS.md](docs/DECISIONS_AND_ASSUMPTIONS.md) | Evidence, demo defaults, open faculty questions |
| [docs/TOMORROW_DEMO.md](docs/TOMORROW_DEMO.md) | Demo script and fallback plan |

## License
No license has been selected. All rights reserved by the authors until the team and institution decide otherwise.
