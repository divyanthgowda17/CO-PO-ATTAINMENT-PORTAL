# Task breakdown

Source of truth for GitHub issues. `docs/tasks.csv` holds the same content for import (see [GITHUB_SETUP.md](GITHUB_SETUP.md)). If you change a task, change both, or regenerate the CSV from this file.

**68 tasks**: Developer A 32, Developer B 36. Developer A = backend and data engineering. Developer B = frontend and user experience. Each developer also reviews the other's pull requests, so neither task count is the whole contribution.

Tasks marked **blocked** cannot be finished until faculty confirm the attainment method (see M4-09) or supply the institutional template. Nothing in this plan assumes an answer to those questions.

Priority: High = needed for the working demo, Medium = needed for a complete project, Low = nice to have.


## Milestone 1: Repository and project setup

| ID | Task | Assigned | Priority | Depends on |
|---|---|---|---|---|
| M1-01 | Create private GitHub repository and push initial code | Developer A | High | — |
| M1-02 | Create develop branch and protect main and develop | Developer B | High | M1-01 |
| M1-03 | Create labels and milestones on GitHub | Developer B | High | M1-01 |
| M1-04 | Create issues and project board from the task list | Developer A | High | M1-03 |
| M1-05 | Verify backend development environment | Developer A | High | M1-01 |
| M1-06 | Verify frontend development environment | Developer B | High | M1-01 |
| M1-07 | Review backend folder structure and record the target layout | Developer A | Medium | M1-05 |
| M1-08 | Review frontend folder structure and record the target layout | Developer B | Medium | M1-06 |
| M1-09 | Pin frontend dependency versions and commit the lockfile | Developer B | Medium | M1-06 |
| M1-10 | Add .env.example files and configuration conventions | Developer A | Medium | M1-05 |
| M1-11 | Add GitHub Actions workflow for backend tests | Developer A | Medium | M1-05, M1-02 |
| M1-12 | Add GitHub Actions job for frontend build | Developer B | Medium | M1-09, M1-02 |
| M1-13 | Practice pull request: Developer A details and review | Developer A | Medium | M1-02 |
| M1-14 | Practice pull request and merge-conflict drill | Developer B | Medium | M1-02, M1-13 |

### M1-01 — Create private GitHub repository and push initial code
- **Issue title:** `[M1-01] Create private GitHub repository and push initial code`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** none
- **Labels:** task, setup, high-priority
- **Description:** Create the repository and push the prepared starter as the one-time initial commit on main.
- **Acceptance criteria:**
  - [ ] Repository is private and both developers have write access
  - [ ] main contains the starter files and prepared docs
  - [ ] No secrets or real student data in the history

### M1-02 — Create develop branch and protect main and develop
- **Issue title:** `[M1-02] Create develop branch and protect main and develop`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M1-01
- **Labels:** task, setup, high-priority
- **Description:** Create the integration branch and enable branch protection so nobody commits directly to main.
- **Acceptance criteria:**
  - [ ] develop exists and is the default PR target
  - [ ] main and develop require a pull request and one approval
  - [ ] Force pushes and branch deletion are disabled

### M1-03 — Create labels and milestones on GitHub
- **Issue title:** `[M1-03] Create labels and milestones on GitHub`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M1-01
- **Labels:** task, setup
- **Description:** Create the project labels and the six milestones using scripts/github_setup.py or manually.
- **Acceptance criteria:**
  - [ ] All labels listed in docs/GITHUB_SETUP.md exist
  - [ ] Six milestones exist with the names used in docs/TASKS.md

### M1-04 — Create issues and project board from the task list
- **Issue title:** `[M1-04] Create issues and project board from the task list`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M1-03
- **Labels:** task, setup, documentation
- **Description:** Import docs/tasks.csv as GitHub issues (dry run first) and set up the GitHub Projects board.
- **Acceptance criteria:**
  - [ ] Dry run output reviewed by both developers
  - [ ] Every task exists as an issue with milestone, labels and assignee
  - [ ] Board has Backlog, Ready, In progress, In review and Done columns

### M1-05 — Verify backend development environment
- **Issue title:** `[M1-05] Verify backend development environment`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M1-01
- **Labels:** task, setup, backend
- **Description:** Create a virtual environment, install requirements, run the tests and start the API on a clean clone.
- **Acceptance criteria:**
  - [ ] pytest passes (4 tests at setup time)
  - [ ] uvicorn starts and /api/health returns status ok
  - [ ] Any README correction is committed

### M1-06 — Verify frontend development environment
- **Issue title:** `[M1-06] Verify frontend development environment`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M1-01
- **Labels:** task, setup, frontend
- **Description:** Install dependencies, run the dev server against the running backend and run a production build on a clean clone.
- **Acceptance criteria:**
  - [ ] npm install and npm run build succeed
  - [ ] Dashboard loads and shows course data with the backend running
  - [ ] Any README correction is committed

### M1-07 — Review backend folder structure and record the target layout
- **Issue title:** `[M1-07] Review backend folder structure and record the target layout`
- **Assigned:** Developer A · **Priority:** Medium · **Depends on:** M1-05
- **Labels:** task, backend, documentation
- **Description:** Review backend/ (currently one main.py and one test file) and record the intended module layout in docs/DEVELOPMENT_LOG.md.
- **Acceptance criteria:**
  - [ ] Target layout for routers, schemas, services and tests is written down
  - [ ] Developer B has reviewed and commented

### M1-08 — Review frontend folder structure and record the target layout
- **Issue title:** `[M1-08] Review frontend folder structure and record the target layout`
- **Assigned:** Developer B · **Priority:** Medium · **Depends on:** M1-06
- **Labels:** task, frontend, documentation
- **Description:** Review frontend/ (currently one App.jsx and one stylesheet) and record the intended folder layout in docs/DEVELOPMENT_LOG.md.
- **Acceptance criteria:**
  - [ ] Target layout for pages, components, API client and tests is written down
  - [ ] Developer A has reviewed and commented

### M1-09 — Pin frontend dependency versions and commit the lockfile
- **Issue title:** `[M1-09] Pin frontend dependency versions and commit the lockfile`
- **Assigned:** Developer B · **Priority:** Medium · **Depends on:** M1-06
- **Labels:** task, frontend, setup
- **Description:** package.json uses "latest" for every dependency and the starter has no lockfile, so installs can differ between machines.
- **Acceptance criteria:**
  - [ ] Versions chosen from a working install
  - [ ] package-lock.json committed
  - [ ] Both developers install identical versions and the build passes

### M1-10 — Add .env.example files and configuration conventions
- **Issue title:** `[M1-10] Add .env.example files and configuration conventions`
- **Assigned:** Developer A · **Priority:** Medium · **Depends on:** M1-05
- **Labels:** task, backend, documentation
- **Description:** Document environment variables (API base URL, database URL) using placeholders only.
- **Acceptance criteria:**
  - [ ] backend/.env.example and frontend/.env.example contain placeholders only
  - [ ] .env files are git-ignored
  - [ ] README explains how to configure each

### M1-11 — Add GitHub Actions workflow for backend tests
- **Issue title:** `[M1-11] Add GitHub Actions workflow for backend tests`
- **Assigned:** Developer A · **Priority:** Medium · **Depends on:** M1-05, M1-02
- **Labels:** task, backend, testing
- **Description:** Run pytest on pull requests to develop and main.
- **Acceptance criteria:**
  - [ ] Workflow runs on every pull request
  - [ ] Passes on a clean checkout
  - [ ] Failure blocks merge when required checks are enabled

### M1-12 — Add GitHub Actions job for frontend build
- **Issue title:** `[M1-12] Add GitHub Actions job for frontend build`
- **Assigned:** Developer B · **Priority:** Medium · **Depends on:** M1-09, M1-02
- **Labels:** task, frontend, testing
- **Description:** Run npm ci and npm run build on pull requests to develop and main.
- **Acceptance criteria:**
  - [ ] Workflow runs on every pull request
  - [ ] Passes on a clean checkout

### M1-13 — Practice pull request: Developer A details and review
- **Issue title:** `[M1-13] Practice pull request: Developer A details and review`
- **Assigned:** Developer A · **Priority:** Medium · **Depends on:** M1-02
- **Labels:** task, documentation
- **Description:** Fill in Developer A's row in the README team table from feat/backend-development and open a PR to develop.
- **Acceptance criteria:**
  - [ ] PR uses the template
  - [ ] Developer B leaves a review comment and approves
  - [ ] Merged through GitHub, not locally

### M1-14 — Practice pull request and merge-conflict drill
- **Issue title:** `[M1-14] Practice pull request and merge-conflict drill`
- **Assigned:** Developer B · **Priority:** Medium · **Depends on:** M1-02, M1-13
- **Labels:** task, documentation
- **Description:** Fill in Developer B's row in the same table from feat/frontend-development, resolve the resulting conflict locally and open a PR to develop.
- **Acceptance criteria:**
  - [ ] Conflict resolved following CONTRIBUTING.md
  - [ ] Developer A reviews and approves
  - [ ] Merged through GitHub


## Milestone 2: Backend foundation

| ID | Task | Assigned | Priority | Depends on |
|---|---|---|---|---|
| M2-01 | Draft database schema (ERD and data dictionary) | Developer A | High | M1-07 |
| M2-02 | Review the schema against screen and data needs | Developer B | High | M2-01 |
| M2-03 | Restructure backend into routers, schemas and services | Developer A | High | M1-07 |
| M2-04 | Decide and set up the database layer (PostgreSQL and migrations) | Developer A | High | M2-01 |
| M2-05 | Add course, offering and student models with CRUD API | Developer A | High | M2-03, M2-04 |
| M2-06 | Add enrolment model including elective-specific registration | Developer A | High | M2-05 |
| M2-07 | Add CO and PO models with CO-PO mapping storage | Developer A | High | M2-05 |
| M2-08 | Add backend validation layer for USNs and marks | Developer A | High | M2-05 |
| M2-09 | Write the API contract document for the frontend | Developer B | High | M2-03 |
| M2-10 | Unit tests for backend models and validation | Developer A | Medium | M2-05, M2-06, M2-07, M2-08 |
| M2-11 | Create synthetic seed data for development and demos | Developer B | Medium | M2-09 |

### M2-01 — Draft database schema (ERD and data dictionary)
- **Issue title:** `[M2-01] Draft database schema (ERD and data dictionary)`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M1-07
- **Labels:** task, database, documentation, high-priority
- **Description:** Document tables and relationships in docs/DATABASE_SCHEMA.md for students, courses and offerings, enrolments (including electives), faculty assignment, COs, POs, CO-PO matrix, assessments, questions, marks, SEE, CES and audit log.
- **Acceptance criteria:**
  - [ ] Keys and relationships stated for every table
  - [ ] Absent, missing and zero marks are distinguishable
  - [ ] Open questions for faculty listed

### M2-02 — Review the schema against screen and data needs
- **Issue title:** `[M2-02] Review the schema against screen and data needs`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M2-01
- **Labels:** task, database, frontend, high-priority
- **Description:** Walk through planned screens and list any field the schema cannot store.
- **Acceptance criteria:**
  - [ ] Review comments on the schema PR
  - [ ] Gaps resolved or recorded as issues

### M2-03 — Restructure backend into routers, schemas and services
- **Issue title:** `[M2-03] Restructure backend into routers, schemas and services`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M1-07
- **Labels:** task, backend, high-priority
- **Description:** Split app/main.py into modules without changing behaviour.
- **Acceptance criteria:**
  - [ ] All existing endpoints return the same responses
  - [ ] The existing 4 tests pass unchanged
  - [ ] Calculation and export live in separate modules

### M2-04 — Decide and set up the database layer (PostgreSQL and migrations)
- **Issue title:** `[M2-04] Decide and set up the database layer (PostgreSQL and migrations)`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M2-01
- **Labels:** task, backend, database, high-priority
- **Description:** Choose the data-access and migration approach, record it as a decision, and add local setup instructions. Adds a dependency, so Developer B must agree.
- **Acceptance criteria:**
  - [ ] Decision recorded in docs/DECISIONS_AND_ASSUMPTIONS.md
  - [ ] Connection settings read from an environment variable
  - [ ] No credentials committed

### M2-05 — Add course, offering and student models with CRUD API
- **Issue title:** `[M2-05] Add course, offering and student models with CRUD API`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M2-03, M2-04
- **Labels:** task, backend, database, enhancement, high-priority
- **Description:** Persist courses, course offerings and students with create, read, update and delete endpoints.
- **Acceptance criteria:**
  - [ ] USN is unique
  - [ ] Invalid input returns a clear validation error
  - [ ] Tests cover each endpoint

### M2-06 — Add enrolment model including elective-specific registration
- **Issue title:** `[M2-06] Add enrolment model including elective-specific registration`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M2-05
- **Labels:** task, backend, database, enhancement, high-priority
- **Description:** Link students to course offerings so an elective has its own registered list.
- **Acceptance criteria:**
  - [ ] Querying an offering returns only its registered students
  - [ ] A test covers an elective taken by a subset of the class

### M2-07 — Add CO and PO models with CO-PO mapping storage
- **Issue title:** `[M2-07] Add CO and PO models with CO-PO mapping storage`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M2-05
- **Labels:** task, backend, database, enhancement, high-priority
- **Description:** Store COs per offering, POs per programme and the CO-PO mapping values. Storage only; no attainment formula.
- **Acceptance criteria:**
  - [ ] CRUD for COs, POs and mapping
  - [ ] Mapping values validated for range
  - [ ] Tests included

### M2-08 — Add backend validation layer for USNs and marks
- **Issue title:** `[M2-08] Add backend validation layer for USNs and marks`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M2-05
- **Labels:** task, backend, testing, enhancement, high-priority
- **Description:** Central validators for USN format, duplicates, mark ranges and the zero, absent and missing distinction.
- **Acceptance criteria:**
  - [ ] Errors are returned as a list naming row and field
  - [ ] Unit tests for each rule
  - [ ] Nothing is silently dropped

### M2-09 — Write the API contract document for the frontend
- **Issue title:** `[M2-09] Write the API contract document for the frontend`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M2-03
- **Labels:** task, documentation, frontend, high-priority
- **Description:** Create docs/API_CONTRACT.md from the current OpenAPI output: endpoints, request and response shapes and the error format.
- **Acceptance criteria:**
  - [ ] Matches /docs output
  - [ ] Developer A reviews and corrects it
  - [ ] Frontend mock data follows it

### M2-10 — Unit tests for backend models and validation
- **Issue title:** `[M2-10] Unit tests for backend models and validation`
- **Assigned:** Developer A · **Priority:** Medium · **Depends on:** M2-05, M2-06, M2-07, M2-08
- **Labels:** task, backend, testing
- **Description:** Add tests for the models and validators created in this milestone.
- **Acceptance criteria:**
  - [ ] Each validator has passing and failing cases
  - [ ] Duplicate USN and out-of-range mark covered
  - [ ] pytest passes

### M2-11 — Create synthetic seed data for development and demos
- **Issue title:** `[M2-11] Create synthetic seed data for development and demos`
- **Assigned:** Developer B · **Priority:** Medium · **Depends on:** M2-09
- **Labels:** task, testing, documentation
- **Description:** Prepare fictional students, courses and marks for development, tests and demonstrations.
- **Acceptance criteria:**
  - [ ] No real names or USNs
  - [ ] Backend and frontend can both load it
  - [ ] Usage documented


## Milestone 3: Frontend foundation

| ID | Task | Assigned | Priority | Depends on |
|---|---|---|---|---|
| M3-01 | Set up React folder structure, routing and API client | Developer B | High | M1-08, M1-09 |
| M3-02 | Build navigation and layout shell | Developer B | High | M3-01 |
| M3-03 | Build the dashboard page | Developer B | High | M3-02 |
| M3-04 | Build course management screens | Developer B | High | M3-02, M2-09 |
| M3-05 | Build student management screens | Developer B | High | M3-02, M2-09 |
| M3-06 | Create shared UI components and states | Developer B | Medium | M3-01 |
| M3-07 | Set up frontend testing | Developer B | Medium | M3-01 |
| M3-08 | Review frontend accessibility and responsive layout | Developer A | Medium | M3-03 |

### M3-01 — Set up React folder structure, routing and API client
- **Issue title:** `[M3-01] Set up React folder structure, routing and API client`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M1-08, M1-09
- **Labels:** task, frontend, enhancement, high-priority
- **Description:** Organise src/ into pages, components and an API client with the base URL taken from environment configuration.
- **Acceptance criteria:**
  - [ ] Existing demo page still works
  - [ ] API base URL is not hard-coded
  - [ ] Structure matches the layout recorded in M1-08

### M3-02 — Build navigation and layout shell
- **Issue title:** `[M3-02] Build navigation and layout shell`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M3-01
- **Labels:** task, frontend, enhancement, high-priority
- **Description:** Make the sidebar items real routes with an active state.
- **Acceptance criteria:**
  - [ ] Each sidebar item opens its own page
  - [ ] Layout works at tablet width
  - [ ] Navigation works from the keyboard

### M3-03 — Build the dashboard page
- **Issue title:** `[M3-03] Build the dashboard page`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M3-02
- **Labels:** task, frontend, enhancement, high-priority
- **Description:** Show assigned courses and a status per course (roster, assessments, marks, SEE, CES).
- **Acceptance criteria:**
  - [ ] Uses mock data until the API is ready
  - [ ] Status uses text as well as colour

### M3-04 — Build course management screens
- **Issue title:** `[M3-04] Build course management screens`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M3-02, M2-09
- **Labels:** task, frontend, enhancement, high-priority
- **Description:** List, create and edit courses and offerings.
- **Acceptance criteria:**
  - [ ] Form validation with visible messages
  - [ ] Works against mock data or the API

### M3-05 — Build student management screens
- **Issue title:** `[M3-05] Build student management screens`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M3-02, M2-09
- **Labels:** task, frontend, enhancement, high-priority
- **Description:** Roster list with search, add student and an import preview screen.
- **Acceptance criteria:**
  - [ ] Import preview shows valid and invalid rows with a reason per row (sample data)
  - [ ] Search filters by USN and name

### M3-06 — Create shared UI components and states
- **Issue title:** `[M3-06] Create shared UI components and states`
- **Assigned:** Developer B · **Priority:** Medium · **Depends on:** M3-01
- **Labels:** task, frontend
- **Description:** Reusable table, form field, notice, loading and empty-state components.
- **Acceptance criteria:**
  - [ ] Each component used on at least two pages

### M3-07 — Set up frontend testing
- **Issue title:** `[M3-07] Set up frontend testing`
- **Assigned:** Developer B · **Priority:** Medium · **Depends on:** M3-01
- **Labels:** task, frontend, testing
- **Description:** Add a test runner and Testing Library. Adds dev dependencies, so Developer A must agree.
- **Acceptance criteria:**
  - [ ] npm test runs
  - [ ] One smoke test passes
  - [ ] CI runs the tests

### M3-08 — Review frontend accessibility and responsive layout
- **Issue title:** `[M3-08] Review frontend accessibility and responsive layout`
- **Assigned:** Developer A · **Priority:** Medium · **Depends on:** M3-03
- **Labels:** task, frontend, testing
- **Description:** Review three finished pages against a short checklist (labels, contrast, keyboard use, narrow screens).
- **Acceptance criteria:**
  - [ ] Review comments on the relevant PR
  - [ ] Problems found are filed as issues


## Milestone 4: Core project workflow

| ID | Task | Assigned | Priority | Depends on |
|---|---|---|---|---|
| M4-01 | Assessment configuration API | Developer A | High | M2-07 |
| M4-02 | Assessment configuration screen | Developer B | High | M4-01, M3-02 |
| M4-03 | CIE marks entry API with validation | Developer A | High | M4-01, M2-08 |
| M4-04 | CIE marks entry grid | Developer B | High | M4-02, M4-03 |
| M4-05 | SEE import: parse, validate, preview and accept | Developer A | High | M2-06, M2-08 |
| M4-06 | SEE upload screen with preview and error report | Developer B | High | M4-05 |
| M4-07 | CES import and item-to-CO mapping | Developer A | Medium | M4-09, M2-06 |
| M4-08 | CES upload and mapping screen | Developer B | Medium | M4-07 |
| M4-09 | Record faculty-approved methodology | Developer B | High | M1-01 |
| M4-10 | Refactor CO attainment engine to use configurable, versioned rules | Developer A | High | M4-09, M4-03, M4-05 |
| M4-11 | Hand-verified calculation test cases | Developer B | High | M4-09 |
| M4-12 | PO attainment calculation, subject to approved method | Developer A | Medium | M4-09, M2-07, M4-10 |
| M4-13 | CO-PO articulation matrix screen | Developer B | Medium | M2-07, M3-02 |

### M4-01 — Assessment configuration API
- **Issue title:** `[M4-01] Assessment configuration API`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M2-07
- **Labels:** task, backend, enhancement, high-priority
- **Description:** Configure assessment components (Test, Quiz, EL), questions or criteria, maximum marks and CO mapping.
- **Acceptance criteria:**
  - [ ] Editing a mapping creates a new version
  - [ ] Missing or conflicting mappings are reported
  - [ ] Tests included

### M4-02 — Assessment configuration screen
- **Issue title:** `[M4-02] Assessment configuration screen`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M4-01, M3-02
- **Labels:** task, frontend, enhancement, high-priority
- **Description:** Screen to add components, questions, maximum marks and CO mapping.
- **Acceptance criteria:**
  - [ ] Validation errors shown next to the field
  - [ ] Saved configuration reloads correctly

### M4-03 — CIE marks entry API with validation
- **Issue title:** `[M4-03] CIE marks entry API with validation`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M4-01, M2-08
- **Labels:** task, backend, enhancement, high-priority
- **Description:** Store student marks per question with validation.
- **Acceptance criteria:**
  - [ ] Marks above maximum or below zero rejected
  - [ ] Absent stored as a status, not as zero
  - [ ] Blank blocks submission
  - [ ] Per-cell error list returned

### M4-04 — CIE marks entry grid
- **Issue title:** `[M4-04] CIE marks entry grid`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M4-02, M4-03
- **Labels:** task, frontend, enhancement, high-priority
- **Description:** Marks grid per component with draft, validate and submit actions.
- **Acceptance criteria:**
  - [ ] Inline errors per cell
  - [ ] Absent can be selected
  - [ ] Entry works from the keyboard

### M4-05 — SEE import: parse, validate, preview and accept
- **Issue title:** `[M4-05] SEE import: parse, validate, preview and accept`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M2-06, M2-08
- **Labels:** task, backend, enhancement, high-priority
- **Description:** Import SEE data (CO-wise values) with a preview step before anything is saved.
- **Acceptance criteria:**
  - [ ] A file with only USN and total marks is rejected for CO-wise use with a clear message
  - [ ] Unknown, duplicate and blank rows reported
  - [ ] Unregistered elective students excluded and listed
  - [ ] Re-uploading the same file does not duplicate data

### M4-06 — SEE upload screen with preview and error report
- **Issue title:** `[M4-06] SEE upload screen with preview and error report`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M4-05
- **Labels:** task, frontend, enhancement, high-priority
- **Description:** Upload, show matched, unmatched and rejected counts and allow the error list to be downloaded.
- **Acceptance criteria:**
  - [ ] Counts shown before acceptance
  - [ ] Error list downloadable
  - [ ] Behaviour for partially valid files follows the decision in M4-09

### M4-07 — CES import and item-to-CO mapping
- **Issue title:** `[M4-07] CES import and item-to-CO mapping`
- **Assigned:** Developer A · **Priority:** Medium · **Depends on:** M4-09, M2-06
- **Labels:** task, backend, enhancement, blocked, needs-faculty
- **Description:** Import survey responses and map survey items to COs. Scale and aggregation method are pending faculty approval.
- **Acceptance criteria:**
  - [ ] Only registered students counted
  - [ ] Scale and mapping are configuration, not constants
  - [ ] Tests included

### M4-08 — CES upload and mapping screen
- **Issue title:** `[M4-08] CES upload and mapping screen`
- **Assigned:** Developer B · **Priority:** Medium · **Depends on:** M4-07
- **Labels:** task, frontend, enhancement
- **Description:** Upload survey data and edit item-to-CO mapping.
- **Acceptance criteria:**
  - [ ] Preview with counts and errors
  - [ ] Mapping editable and saved

### M4-09 — Record faculty-approved methodology
- **Issue title:** `[M4-09] Record faculty-approved methodology`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M1-01
- **Labels:** task, documentation, needs-faculty, high-priority
- **Description:** Take the nine open questions in docs/DECISIONS_AND_ASSUMPTIONS.md to faculty and record each answer, who gave it and when.
- **Acceptance criteria:**
  - [ ] Every question has an answer or is marked unresolved
  - [ ] Weights, thresholds, absent handling, CES method and PO method are written down
  - [ ] Developer A has reviewed the record

### M4-10 — Refactor CO attainment engine to use configurable, versioned rules
- **Issue title:** `[M4-10] Refactor CO attainment engine to use configurable, versioned rules`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M4-09, M4-03, M4-05
- **Labels:** task, backend, enhancement, blocked, needs-faculty, high-priority
- **Description:** Replace the hard-coded 60/30/10 weights and threshold of 50 with course-level configuration. Calculation must refuse to run when inputs are incomplete.
- **Acceptance criteria:**
  - [ ] Weights and thresholds come from configuration
  - [ ] Incomplete inputs block calculation and list the affected students
  - [ ] Result stores the rule version
  - [ ] Demo values reproducible with the demo configuration

### M4-11 — Hand-verified calculation test cases
- **Issue title:** `[M4-11] Hand-verified calculation test cases`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M4-09
- **Labels:** task, testing, backend, high-priority
- **Description:** Compute expected results by hand (spreadsheet) for at least two scenarios, including a score exactly at the threshold, an absent student and missing data.
- **Acceptance criteria:**
  - [ ] Expected values and working stored in the repository
  - [ ] Backend tests use them
  - [ ] Any mismatch is investigated and explained

### M4-12 — PO attainment calculation, subject to approved method
- **Issue title:** `[M4-12] PO attainment calculation, subject to approved method`
- **Assigned:** Developer A · **Priority:** Medium · **Depends on:** M4-09, M2-07, M4-10
- **Labels:** task, backend, enhancement, blocked, needs-faculty
- **Description:** Implement only after the method is written down in M4-09. Stays blocked otherwise.
- **Acceptance criteria:**
  - [ ] Method referenced to the M4-09 record
  - [ ] Tests use hand-verified values

### M4-13 — CO-PO articulation matrix screen
- **Issue title:** `[M4-13] CO-PO articulation matrix screen`
- **Assigned:** Developer B · **Priority:** Medium · **Depends on:** M2-07, M3-02
- **Labels:** task, frontend, enhancement
- **Description:** Edit and view the CO-PO mapping matrix for a course.
- **Acceptance criteria:**
  - [ ] Values validated
  - [ ] Saved matrix reloads correctly


## Milestone 5: Integration and reporting

| ID | Task | Assigned | Priority | Depends on |
|---|---|---|---|---|
| M5-01 | Integrate course and student screens with the API | Developer B | High | M3-04, M3-05, M2-05, M2-06 |
| M5-02 | Integrate assessment, marks and SEE flows end to end | Developer B | High | M4-02, M4-04, M4-06, M5-01 |
| M5-03 | Results dashboard | Developer B | High | M4-10, M5-02 |
| M5-04 | Excel report generation matching the institutional six-sheet template | Developer A | High | M4-10, M4-09 |
| M5-05 | Excel export tests and side-by-side template comparison | Developer B | High | M5-04 |
| M5-06 | Backend error handling and partial-import responses | Developer A | High | M2-08 |
| M5-07 | Frontend error handling and validation messages | Developer B | High | M5-06 |
| M5-08 | Audit trail for marks, mapping and enrolment changes | Developer A | Medium | M2-08, M4-03 |
| M5-09 | Show audit history and stale-result warnings in the UI | Developer B | Medium | M5-08 |
| M5-10 | Basic authentication and roles (admin and faculty) | Developer A | Medium | M2-05 |
| M5-11 | Login screen and role-based navigation | Developer B | Medium | M5-10 |

### M5-01 — Integrate course and student screens with the API
- **Issue title:** `[M5-01] Integrate course and student screens with the API`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M3-04, M3-05, M2-05, M2-06
- **Labels:** task, frontend, enhancement, high-priority
- **Description:** Replace mock data with real API calls on the course and student screens.
- **Acceptance criteria:**
  - [ ] No mock data in the normal path
  - [ ] API errors visible to the user
  - [ ] Tested with the backend running

### M5-02 — Integrate assessment, marks and SEE flows end to end
- **Issue title:** `[M5-02] Integrate assessment, marks and SEE flows end to end`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M4-02, M4-04, M4-06, M5-01
- **Labels:** task, frontend, enhancement, high-priority
- **Description:** Walk the whole flow from assessment configuration to marks to SEE import in the UI against the real API.
- **Acceptance criteria:**
  - [ ] Flow completes with valid data
  - [ ] Gaps found are filed as issues

### M5-03 — Results dashboard
- **Issue title:** `[M5-03] Results dashboard`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M4-10, M5-02
- **Labels:** task, frontend, enhancement, high-priority
- **Description:** Per-CO actual versus target, student-level scores and a chart.
- **Acceptance criteria:**
  - [ ] Blocked calculations show the list of missing inputs
  - [ ] Numbers match the backend response exactly

### M5-04 — Excel report generation matching the institutional six-sheet template
- **Issue title:** `[M5-04] Excel report generation matching the institutional six-sheet template`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M4-10, M4-09
- **Labels:** task, backend, enhancement, high-priority
- **Description:** Rework workbook export so it matches the real template. Requires the faculty template; the current export is a simplified demo.
- **Acceptance criteria:**
  - [ ] Sheet names and order exact
  - [ ] Layout matches the template per a written checklist
  - [ ] Values equal the engine results
  - [ ] Formulas versus values decision recorded
  - [ ] Opens in Excel and LibreOffice

### M5-05 — Excel export tests and side-by-side template comparison
- **Issue title:** `[M5-05] Excel export tests and side-by-side template comparison`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M5-04
- **Labels:** task, testing, backend, high-priority
- **Description:** Automated checks for sheet names, row counts and USN order, plus a manual comparison with the template.
- **Acceptance criteria:**
  - [ ] Tests pass in CI
  - [ ] Manual comparison result recorded in docs/DEVELOPMENT_LOG.md

### M5-06 — Backend error handling and partial-import responses
- **Issue title:** `[M5-06] Backend error handling and partial-import responses`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M2-08
- **Labels:** task, backend, enhancement, high-priority
- **Description:** Consistent error schema and import responses that list accepted and rejected rows.
- **Acceptance criteria:**
  - [ ] No import silently discards a row
  - [ ] Error format matches docs/API_CONTRACT.md
  - [ ] Tests included

### M5-07 — Frontend error handling and validation messages
- **Issue title:** `[M5-07] Frontend error handling and validation messages`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M5-06
- **Labels:** task, frontend, enhancement, high-priority
- **Description:** Show backend errors at the row or cell they belong to and handle an unreachable API gracefully.
- **Acceptance criteria:**
  - [ ] No blank screen when the API is down
  - [ ] Messages tell the user what to correct

### M5-08 — Audit trail for marks, mapping and enrolment changes
- **Issue title:** `[M5-08] Audit trail for marks, mapping and enrolment changes`
- **Assigned:** Developer A · **Priority:** Medium · **Depends on:** M2-08, M4-03
- **Labels:** task, backend, database, enhancement
- **Description:** Record before and after values, user and time. Flag results as stale when inputs change after calculation.
- **Acceptance criteria:**
  - [ ] Every edit is logged
  - [ ] Stale flag set on later change
  - [ ] Tests included

### M5-09 — Show audit history and stale-result warnings in the UI
- **Issue title:** `[M5-09] Show audit history and stale-result warnings in the UI`
- **Assigned:** Developer B · **Priority:** Medium · **Depends on:** M5-08
- **Labels:** task, frontend, enhancement
- **Description:** Display change history and a clear warning when results need recalculation.
- **Acceptance criteria:**
  - [ ] History visible per course
  - [ ] Warning shown on stale results

### M5-10 — Basic authentication and roles (admin and faculty)
- **Issue title:** `[M5-10] Basic authentication and roles (admin and faculty)`
- **Assigned:** Developer A · **Priority:** Medium · **Depends on:** M2-05
- **Labels:** task, backend, enhancement
- **Description:** Faculty see only their own offerings; admin manages roster and courses.
- **Acceptance criteria:**
  - [ ] Passwords are hashed
  - [ ] No default credentials committed
  - [ ] Unauthorised access returns an error and is tested

### M5-11 — Login screen and role-based navigation
- **Issue title:** `[M5-11] Login screen and role-based navigation`
- **Assigned:** Developer B · **Priority:** Medium · **Depends on:** M5-10
- **Labels:** task, frontend, enhancement
- **Description:** Sign-in screen and navigation that depends on the user's role.
- **Acceptance criteria:**
  - [ ] Faculty cannot reach admin screens
  - [ ] Session expiry handled


## Milestone 6: Testing and submission

| ID | Task | Assigned | Priority | Depends on |
|---|---|---|---|---|
| M6-01 | Backend unit test coverage for engine, validation and export | Developer A | High | M5-06 |
| M6-02 | Frontend component and workflow tests | Developer B | High | M3-07, M5-07 |
| M6-03 | API integration tests for the full workflow | Developer A | High | M5-02, M5-04 |
| M6-04 | Manual end-to-end test plan and results | Developer B | High | M5-02, M5-03 |
| M6-05 | Backend bug-fix sweep | Developer A | High | M6-04 |
| M6-06 | Frontend bug-fix sweep | Developer B | High | M6-04 |
| M6-07 | User guide and updated README setup | Developer B | Medium | M5-03 |
| M6-08 | Update architecture, database and API documentation | Developer A | Medium | M5-04 |
| M6-09 | Demo environment, seed data and fallback files | Developer A | Medium | M6-03 |
| M6-10 | Demo script, slides update and rehearsal | Developer B | Medium | M6-07 |
| M6-11 | Final release: merge develop to main and tag | Developer A | High | M6-05, M6-06, M6-10 |

### M6-01 — Backend unit test coverage for engine, validation and export
- **Issue title:** `[M6-01] Backend unit test coverage for engine, validation and export`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M5-06
- **Labels:** task, backend, testing, high-priority
- **Description:** Fill the gaps in unit tests for the rules that matter most.
- **Acceptance criteria:**
  - [ ] Coverage report reviewed
  - [ ] pytest passes in CI

### M6-02 — Frontend component and workflow tests
- **Issue title:** `[M6-02] Frontend component and workflow tests`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M3-07, M5-07
- **Labels:** task, frontend, testing, high-priority
- **Description:** Tests for marks grid validation, import preview and the results table.
- **Acceptance criteria:**
  - [ ] Tests pass in CI

### M6-03 — API integration tests for the full workflow
- **Issue title:** `[M6-03] API integration tests for the full workflow`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M5-02, M5-04
- **Labels:** task, backend, testing, high-priority
- **Description:** Automate import, configure, enter marks, calculate and export, including an incomplete-data case.
- **Acceptance criteria:**
  - [ ] Incomplete data blocks calculation
  - [ ] Workbook produced and opened by the test

### M6-04 — Manual end-to-end test plan and results
- **Issue title:** `[M6-04] Manual end-to-end test plan and results`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M5-02, M5-03
- **Labels:** task, testing, documentation, high-priority
- **Description:** Write docs/TEST_REPORT.md with at least 15 scenarios including messy data and record the outcome of each.
- **Acceptance criteria:**
  - [ ] Pass or fail recorded per scenario
  - [ ] Bugs filed as issues

### M6-05 — Backend bug-fix sweep
- **Issue title:** `[M6-05] Backend bug-fix sweep`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M6-04
- **Labels:** task, backend, bug
- **Description:** Close or consciously defer every open backend bug.
- **Acceptance criteria:**
  - [ ] Each deferred bug has a written reason

### M6-06 — Frontend bug-fix sweep
- **Issue title:** `[M6-06] Frontend bug-fix sweep`
- **Assigned:** Developer B · **Priority:** High · **Depends on:** M6-04
- **Labels:** task, frontend, bug
- **Description:** Close or consciously defer every open frontend bug.
- **Acceptance criteria:**
  - [ ] Each deferred bug has a written reason

### M6-07 — User guide and updated README setup
- **Issue title:** `[M6-07] User guide and updated README setup`
- **Assigned:** Developer B · **Priority:** Medium · **Depends on:** M5-03
- **Labels:** task, documentation
- **Description:** Write a short faculty-facing guide and bring the README setup steps up to date.
- **Acceptance criteria:**
  - [ ] Developer A follows the README on a clean machine and succeeds
  - [ ] Screenshots use synthetic data only

### M6-08 — Update architecture, database and API documentation
- **Issue title:** `[M6-08] Update architecture, database and API documentation`
- **Assigned:** Developer A · **Priority:** Medium · **Depends on:** M5-04
- **Labels:** task, documentation, backend
- **Description:** Make docs match the final code.
- **Acceptance criteria:**
  - [ ] Developer B reviews
  - [ ] No statement in the docs contradicts the code

### M6-09 — Demo environment, seed data and fallback files
- **Issue title:** `[M6-09] Demo environment, seed data and fallback files`
- **Assigned:** Developer A · **Priority:** Medium · **Depends on:** M6-03
- **Labels:** task, backend, documentation
- **Description:** Reproducible demo start, synthetic seed data and a pre-generated workbook as fallback.
- **Acceptance criteria:**
  - [ ] Fresh start works from the README
  - [ ] Fallback workbook stored outside the repo or marked synthetic

### M6-10 — Demo script, slides update and rehearsal
- **Issue title:** `[M6-10] Demo script, slides update and rehearsal`
- **Assigned:** Developer B · **Priority:** Medium · **Depends on:** M6-07
- **Labels:** task, documentation
- **Description:** Update docs/TOMORROW_DEMO.md and the slides, then rehearse.
- **Acceptance criteria:**
  - [ ] Script timed
  - [ ] Both developers present their own module
  - [ ] Limitations match docs/DECISIONS_AND_ASSUMPTIONS.md

### M6-11 — Final release: merge develop to main and tag
- **Issue title:** `[M6-11] Final release: merge develop to main and tag`
- **Assigned:** Developer A · **Priority:** High · **Depends on:** M6-05, M6-06, M6-10
- **Labels:** task, setup, high-priority
- **Description:** Open a reviewed PR from develop to main and tag the submitted version.
- **Acceptance criteria:**
  - [ ] PR approved by Developer B
  - [ ] Repository checked for secrets and real student data
  - [ ] Tag created
