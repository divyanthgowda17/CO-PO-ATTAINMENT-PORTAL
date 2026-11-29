# Tomorrow's live demonstration

## 4–5 minute script
1. **Problem (20 sec):** faculty currently consolidate separate CIE, SEE and CES files and manually update the six-sheet report.
2. **Course setup (40 sec):** open DevOps Automation demo course and show CO1–CO4.
3. **Target setup (45 sec):** change score threshold (e.g. 50) and cohort target for CO1 (e.g. 60%). Explain these are editable policy settings.
4. **Calculation (60 sec):** click Calculate. Explain the two levels:
   - Student-level: weighted CO score >= configured score threshold.
   - Course-level: percentage of eligible students who met that threshold >= configured cohort target.
5. **Results (45 sec):** show actual percentage, target percentage and met/not-met.
6. **Export (30 sec):** download workbook and show its six sheet tabs.
7. **Limitations (20 sec):** real total-only SEE marks cannot produce CO-wise attainment; the demo uses CO-wise SEE values as in the supplied sample workbook.

## Calculation used in this demo
`CO score = (CIE CO score × 0.60) + (SEE CO score × 0.30) + (CES CO score × 0.10)`

`Student attains CO = CO score >= configured student-level score threshold`

`Actual cohort attainment % = (students attaining CO / eligible enrolled students) × 100`

`Target achieved = actual cohort attainment % >= configured cohort target %`

These weights are based on the supplied MCA262IA sample workbook's CIE 60%, SEE 30%, CES 10% columns. Treat them as course-specific sample settings pending faculty confirmation.

## Before the demo
- Start backend first and check http://localhost:8000/api/health.
- Start frontend and check that the dashboard loads.
- Click Calculate once before presenting.
- Download the Excel file in advance as a fallback.
- Keep internet off if presenting locally; no external services are required.
- Do not use real student personal data in a public repository or screenshots.
