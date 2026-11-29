# Project roadmap

Six milestones, taken in order, with some work running in parallel between the two developers. Task-level detail is in [TASKS.md](TASKS.md). Dates are deliberately left blank: add them once the team knows the submission deadline and the faculty review dates.

## Where the project starts
A working demo MVP exists (in-memory data, hard-coded demo rules, simplified six-sheet export). The roadmap turns it into a configurable, validated, persistent system **without assuming any attainment rule that faculty have not confirmed**.

## Milestone overview

| # | Milestone | Main outcome | Lead | Tasks | Target date |
|---|---|---|---|---|---|
| 1 | Repository and project setup | GitHub repo, protected branches, labels, issues, working environments, CI, practice PRs | Both | 14 | _TBD_ |
| 2 | Backend foundation | Schema, modular API, course / student / enrolment / CO / PO models, validation layer | A | 11 | _TBD_ |
| 3 | Frontend foundation | Project structure, navigation, dashboard, course and student screens | B | 8 | _TBD_ |
| 4 | Core project workflow | Assessment setup, CIE marks, SEE and CES import, configurable CO engine, PO calculation if method approved | Both | 13 | _TBD_ |
| 5 | Integration and reporting | Frontend and backend joined, results dashboard, template-matching Excel report, error handling, audit trail | Both | 11 | _TBD_ |
| 6 | Testing and submission | Unit, integration and manual tests, bug fixes, documentation, demo, release | Both | 11 | _TBD_ |

## Milestone dependencies

```mermaid
flowchart LR
    M1[M1 Repository and setup] --> M2[M2 Backend foundation]
    M1 --> M3[M3 Frontend foundation]
    M2 --> M4[M4 Core workflow]
    M3 --> M4
    F{{Faculty answers: M4-09}} --> M4
    M4 --> M5[M5 Integration and reporting]
    M5 --> M6[M6 Testing and submission]
    T{{Institutional workbook template}} --> M5
```

M2 and M3 run in parallel. M4 starts for the parts that do not depend on the methodology (assessment configuration, marks entry, imports) and waits for faculty on the calculation tasks.

## Milestones in detail

### Milestone 1 — Repository and project setup
- Work: create the private repository, `develop` branch and branch protection; labels, milestones, issues and board; verify backend and frontend on clean clones; pin frontend versions; `.env.example`; CI; practice PRs including a conflict drill.
- Exit criteria: both developers have cloned, run the tests and the build, merged a reviewed PR into `develop`, and resolved one conflict.

### Milestone 2 — Backend foundation
- Work: database schema document; split `main.py` into modules; database layer decision and setup; course, offering, student, enrolment (with electives), CO and PO models; validation layer for USNs and marks; API contract.
- Exit criteria: CRUD endpoints for core entities with tests; every validator returns row-level errors; the existing demo behaviour still works.
- Depends on: M1.

### Milestone 3 — Frontend foundation
- Work: folder structure, routing and API client; navigation; dashboard; course and student screens with import preview; shared components; test setup.
- Exit criteria: all screens reachable and usable against mock data; build passes; accessibility review done.
- Depends on: M1. Uses the API contract from M2 (M2-09).

### Milestone 4 — Core project workflow
- Work: assessment configuration (API and screen); CIE marks entry (API and grid); SEE import (CO-wise values, totals-only rejected); CES import and mapping; CO–PO matrix screen; **faculty methodology record**; configurable, versioned CO engine; hand-verified test cases; PO calculation only if the method is approved.
- Exit criteria: a complete course can be configured, marks entered and SEE and CES imported; incomplete data blocks calculation and says what is missing; calculation results match hand-computed cases.
- Depends on: M2, M3; the calculation tasks also depend on M4-09.
- Blocked until faculty respond: M4-07 (CES method), M4-10 (engine rules), M4-12 (PO method).

### Milestone 5 — Integration and reporting
- Work: connect screens to the real API; end-to-end flows; results dashboard; Excel export that matches the institutional template; consistent error handling for partial imports; audit trail and stale-result warning; basic authentication and roles.
- Exit criteria: faculty can go from roster to downloaded workbook in the UI; the workbook is compared side by side with the real template; every rejected row is explained.
- Depends on: M4 and the real template.

### Milestone 6 — Testing and submission
- Work: unit and integration tests; manual end-to-end test report; bug-fix sweeps; user guide; documentation update; demo environment and rehearsal; release PR and tag.
- Exit criteria: all High-priority bugs closed or deferred with a reason; README works on a clean machine; release PR approved; both developers can present the full flow.
- Depends on: M5.

## Open questions that gate the roadmap
These are not decided. They are tracked in [DECISIONS_AND_ASSUMPTIONS.md](DECISIONS_AND_ASSUMPTIONS.md) and recorded as answered in task M4-09.

1. Are the 60/30/10 weights and the threshold of 50 valid for every course type?
2. Which target matrix applies (baseline or adjusted), and who approves adjusted targets?
3. How do absent, NSAR/NSSR, missing marks and non-respondents affect the denominator?
4. How are multiple CIE assessments combined into one CO score?
5. What is the CES scale, item-to-CO mapping and conversion method?
6. Are SEE files always CO-wise? What is the approved method if only totals exist?
7. How do theory-plus-lab and lab-only courses combine components?
8. What is the PO attainment calculation?
9. Will the workbook carry live Excel formulas or fixed values?

## Risks

| Risk | Effect | Response |
|---|---|---|
| Faculty answers arrive late | Calculation, CES and PO tasks stay blocked | Ask early (M4-09 depends only on M1-01); build the configurable parts first |
| Institutional template not available in time | M5-04 cannot be finished | Keep the simplified export working; request the template at the start of M5 |
| Frontend dependency drift (`"latest"` versions, no lockfile) | "Works on my machine" failures | M1-09 pins versions and commits the lockfile |
| Merge conflicts in shared docs | Lost time | Small PRs, pull before editing, own folders |
| One developer carries integration alone | Uneven contribution | Integration tasks are split between A and B (see TEAM_PLAN) |
| Real student data enters the repository | Privacy breach | `.gitignore` excludes spreadsheets, reviewer checklist, synthetic fixtures (M2-11) |
| Scope too large for the available time | Unfinished project | High-priority tasks first; Medium tasks such as authentication (M5-10, M5-11) can be deferred with a written reason |

## Mapping to the earlier proposal
The proposal slides described four phases: Foundation, CIE, SEE and CES, and Engine and export. They correspond roughly to M2 and M3, M4 (assessment and CIE, SEE, CES), M4 and M5 (engine, export).
