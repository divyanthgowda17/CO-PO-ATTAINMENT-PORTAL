# Decisions, evidence and questions for faculty

This file separates three things: what the supplied source material **shows**, what the portal **implements as
configurable defaults**, and what **must be confirmed** by faculty before any result is treated as official.
Nothing here is presented as an institutional rule.

## 1. Evidence: sample workbook `MCA262IA_DevOps_Batch_2024.xlsx`

Six sheets: `1. Course Details`, `2. Student List`, `3. CIE`, `4. SEE`, `5. CES`, `6. CO Attainment`.

| Sheet | Observed structure and method |
|---|---|
| 1. Course Details | Header A1–A5 (institution, department, semester/batch, course code at A4 and title at L4, faculty). `Course Outcomes` merged C8:M8, one CO per row from row 9 (description merged D:M). Three matrices from row 16: *Course Articulation Matrix* (% in syllabus), *Course Achievable Matrix* (% of students to attain, e.g. 0.50/0.50/0.50/0.35), and *Adjusted* matrix with its own targets (0.85/0.85/0.85/0.75) and “% of Students attained”. `Co-Attained` = AVERAGE. Totals: admitted, NSAR, NSSR, appeared. |
| 2. Student List | `Sl.No.`, `USN`, `STUDENT NAME`, headers merged over rows 1–3, Cambria 14 bold. |
| 3. CIE | One column block per assessment (Test 1, Test 2, Improvement test, Quiz 1, Quiz 2): row 4 question labels, row 5 CO of each question, row 6 maximum marks (“Marks Split Up”), then per-student marks, `Total` = SUM and per-CO subtotal columns. Final blocks **CO ATTAINMENT** (sum of CO-mapped marks over Test 1, Test 2, Quiz 1, Quiz 2 — Improvement test not included) and **CO PERCENTAGE** = obtained ÷ total CO maximum × 100 (e.g. CO1 ÷ 58, CO2 ÷ 42). |
| 4. SEE | `Sno`, `USN`, `SIN`, CO1–CO4 as fractions (0.80), and `SEE-CO-ATTAINMENT PERCENTAGE` block = fraction × 100. |
| 5. CES | Google-Forms export (Timestamp, Email, USN, Name, 4 questions), responses 1–3, `CO-n = ROUND(response/3*10, 2)` — i.e. CES already scaled to its 10-point weight. |
| 6. CO Attainment | `CIE 100` → `CIE 60` (×0.6), `SEE 100` → `SEE 30` (×0.3), `CES 10%`, `CO ATTAINMENT` = SUM, and `IF(score<target,"NO","YES")` per CO with headers `TARGET =50` (CO1–CO3) and `TARGET = 35` (CO4). Bottom: AVERAGE, `No. of Students Attained` (COUNTIF YES), `Attainment` = count ÷ 113. |

**Inconsistencies found in the sample workbook (reported, not reproduced):**
1. The CIE sheet's third CO block contains **CO4** questions (Test Q5), but `6. CO Attainment` uses it as **CO3** (header `C03`); CO4's score there is SEE + CES only.
2. The attainment denominator is a **hard-coded 113** while 114 students are listed and 114 “appeared”.
3. The `AVERAGE` row averages **rows 23–119**, skipping the first 17 students.

The portal computes these values from data instead, so none of these errors can occur in generated reports.

## 2. Evidence: source ZIP `IOT - CO - PO Attainment.zip` and DevOps source files

- CIE workbooks have one sheet per assessment (Test 1–3, Quiz 1–2, EL, Lab, Improvement, Compensatory) with the header
  row, a **CO-mapping row** and a **maximum-marks row** before the students; some questions map to **several COs**
  (`"CO1, CO2"`); absent students are written **`AB`**; some sheets end with summary rows (“No. of Students Absent”).
- SEE files are CO-wise fractions (`Sno, USN, SIN, CO1..CO4`) with a trailing “Total percentage” row.
- CES files are form exports with long question headers (`"1.Does this course…"`); some responses come from students
  of **another batch** (e.g. a 2022 USN in a 2024 file) and some rows have **no responses**.

The import system was checked against all of these files locally (header detection, meta rows, summary rows, `AB`,
multi-CO mapping, long CES headers). The files contain real student data and are **not** committed.

## 3. Implemented as configurable defaults

The built-in default rules reproduce section 1 (a unit test reproduces a row of the sample):

| Rule | Default | Alternatives available |
|---|---|---|
| Weights | CIE 60 / SEE 30 / CES 10 | any split summing to 100; per course type override |
| Student threshold | 50, per-CO override (CO4 = 35 in the sample) | any 0–100 |
| CIE aggregation | pooled CO-mapped marks ÷ CO maximum | mean of per-assessment CO % |
| Question mapped to several COs | full marks to each CO | split equally |
| CIE absent (`AB`) | counted as 0 (fixed CO maxima, as the sample) | exclude that assessment for the student |
| Blank mark for a present student | **student incomplete** (never silently zero) | count as 0 |
| Draft (not submitted) assessments | not used | include |
| SEE absent | counted as 0 | incomplete |
| CES conversion | response ÷ scale maximum | (response − min) ÷ (max − min) |
| CES non-respondent | **student incomplete** | renormalise remaining weights; count as 0 |
| CO with no data in a component | keep weights (CO maximum reduced, as CO4 in the sample) | renormalise to 100 |
| Cohort exclusions | NSAR, NSSR, withdrawn | any subset |
| Denominator | all eligible students (incomplete = not attained) | students with complete data only |
| Target basis | baseline achievable matrix | adjusted matrix |
| PO method | Σ(level × CO attainment %) ÷ Σ level, **marked provisional** | disabled; CO level instead of % (needs attainment levels) |

Every run stores the configuration snapshot, the full input snapshot and its SHA-256 fingerprint; “Verify
reproducibility” re-runs the engine on the stored snapshot. Results are marked provisional unless the configuration
is **approved** (and PO results additionally need “PO method approved”).

### Rules loaded for the department

"RVCE MCA CO attainment method" differs from the defaults in two places, because all six supplied workbooks do: a blank
mark and a missing survey answer both count as 0. It also uses best-of groups (best 2 of 3 tests or quizzes), scaled
assessments, fixed CO shares of a mark and declared CO maxima, which are set per assessment and per CO. A CO's CIE is
capped at 100 %. Evidence and differences: [VALIDATION_REPORT.md](VALIDATION_REPORT.md).

## 4. Must be confirmed with faculty

1. Are 60/30/10 the approved weights, and do they differ for theory+lab, lab-only and elective courses?
2. Is the student threshold 50 for every CO? Why is CO4 35 in the sample — a rule or a per-course decision?
3. Which target matrix is authoritative: baseline or adjusted? Who approves adjusted targets?
4. How are absentees (`AB`), exemptions, NSAR/NSSR and missing marks treated in the numerator and denominator? (The sample's 113 vs 114 suggests one exclusion.)
5. Which assessments count toward CIE attainment (Improvement / Compensatory tests? EL? Lab?) and with what weight each?
6. How are questions mapped to several COs counted?
7. What is the approved CES scale, item-to-CO mapping and conversion? How are non-respondents handled?
8. Are SEE results always CO-wise? If only totals exist, the portal refuses to derive CO values; is a question-wise SEE upload available?
9. What is the approved PO attainment method (articulation-weighted average? attainment levels 1–3 with thresholds?) and do direct/indirect assessments combine for PO?
10. Is the CIE “CO4 shown as CO3” in the sample workbook an error (we believe so)?

## 5. Engineering decisions

- **Template fidelity without shipping real data:** the workbook is generated programmatically with the sample's cell
  positions, merges, fonts, fills, borders, number formats, column widths and formulas. The sample file itself is not
  used as a template at runtime because it contains real student data. A LibreOffice recalculation check confirmed
  that every formula in generated reports evaluates to the stored engine value.
- **Formulas where they are true:** cells use the template's formulas when they reproduce the engine result; otherwise
  (renormalised weights, exclusions, incomplete data) the engine value is written with a cell comment explaining why.
- **PO section:** the sample has no PO sheet, so CO–PO matrix and PO values are appended below the provenance block of
  `1. Course Details`, keeping the six-sheet structure.
- **SEE “SIN” column:** the portal does not store exam serial numbers; column C of `4. SEE` holds the student name.
- **Tests on SQLite, production on PostgreSQL:** models are portable; migrations are generated against and verified on PostgreSQL 16 (`alembic check` in CI).
