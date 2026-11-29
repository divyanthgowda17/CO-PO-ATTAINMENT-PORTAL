# Decisions, evidence and questions

## Observed in the supplied MCA262IA sample workbook
- Six sheets: `1. Course Details`, `2. Student List`, `3. CIE`, `4. SEE`, `5. CES`, `6. CO Attainment`.
- Course: MCA262IA — DevOps Automation.
- Four course outcomes: CO1–CO4.
- Course Details contains a Course Articulation Matrix and two Course Achievable Matrix sections.
- The baseline matrix has per-CO `% of Students to attain` values (for example 0.50, 0.50, 0.50, 0.35).
- The adjusted matrix has separate per-CO target percentages and `% of Students attained` values.
- CO Attainment sheet includes CIE 100, CIE 60, SEE 100, SEE 30, CES 10 and CO Attainment columns.
- A visible target label in the CO Attainment sheet is `TARGET =50`.
- CIE/SEE/CES are combined in the sample output using 60/30/10 contribution columns.

## Observed in ZIP source files
- CIE workbooks contain separate assessment sheets such as Test 1, Test 2, Quiz 1, Quiz 2 and EL.
- Some CIE sheets map individual questions to COs and include maximum marks.
- SEE source workbooks include USN and CO-wise columns in the inspected 2023/2024 examples.
- CES workbooks include survey response sheets with USN, name and question response columns.

## Implemented demo defaults
- CIE weight 60%, SEE weight 30%, CES weight 10%.
- Student-level CO score threshold 50/100.
- Per-CO cohort target percentages are editable.
- Synthetic students only.

## Must confirm with faculty
1. Are 60/30/10 weights valid for this course and for all course types?
2. Is the student-level threshold exactly 50 for every CO?
3. Which target matrix is active: baseline or adjusted target? Who can set/approve adjusted targets?
4. How should NSAR/NSSR, absent students, missing marks and non-respondents affect the denominator?
5. How are multiple CIE assessments aggregated to a CO score?
6. What is the official CES response scale, item-to-CO mapping and conversion method?
7. Are SEE files always CO-wise? If only total SEE marks are supplied, what approved method should be used?
8. How should theory+lab and lab-only courses combine assessment components?
9. What is the exact PO attainment mapping and calculation method? This MVP does not calculate PO attainment yet.
