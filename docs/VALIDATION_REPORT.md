# Validation against the department's course workbooks

Checked on 2026-12-22 with six real course workbooks. No student data is reproduced here. Repeat it with:

```bash
cd backend && python -m app.college.verify "<folder with the workbooks>"
```

Two questions were tested separately.

1. **Same inputs, same answer?** The CIE, SEE and CES percentages printed in each workbook's final sheet were given to
   the engine. The number of students attaining matches for **23 of 24 COs**. The exception (MCA141T CO2) is a formula
   in the workbook that adds CO3's CIE column instead of CO2's.
2. **Same answer from the recorded marks?** The engine started from the raw marks, SEE scores and survey answers. Where
   the result differs, the cause was traced to the workbook.

| Course | Batch | CO | Workbook: attained | Portal: attained |
|---|---|---|---|---|
| MCA101T Linux Shell Scripting | 2022 | CO1 / CO2 / CO3 / CO4 | 107 / 81 / 103 / 91 | 106 / 87 / 103 / 90 |
| 22MCA23TL Data Modeling | 2022 | CO1 / CO2 / CO3 / CO4 | 91 / 106 / 108 / 75 | 93 / 107 / 110 / 81 |
| MCA141T Linux Shell Scripting | 2023 | CO1 / CO2 / CO3 / CO4 | 75 / 99 / 97 / 109 | 75 / 47 / 23 / 58 |
| MCA262C1 Data Science - I | 2023 | CO1 / CO2 / CO3 / CO4 | 91 / 70 / 85 / 83 | 92 / 71 / 85 / 84 |
| MCA262C1 Data Science - II | 2023 | CO1 / CO2 / CO3 / CO4 | 58 / 70 / 62 / 65 | 66 / 75 / 63 / 71 |
| MCA262IA DevOps Automation | 2024 | CO1 / CO2 / CO3 / CO4 | 107 / 114 / 87 / 43 | 108 / 114 / 88 / 42 |

Similar totals can hide students whose result changed in opposite directions; the command prints those counts too.

## What was found in the workbooks

- **MCA101T:** the quiz mark is read from two rows below; CO3 uses CO1's test marks; CIE 2 columns are shifted by one
  from row 70; most CES values are not the student's own answer; SEE names slip by one row part-way down.
- **22MCA23TL:** the "best 2 of 3" formula averages tests 2 and 3 whenever test 2 is higher than test 1, even if test 3
  was not taken; CIE 2 CO3/CO4 come from the row above for the first 60 students; the final sheet holds old pasted CIE
  values for 25 students.
- **MCA141T:** CO3 and CO4 percentages are divided by the previous student's marks instead of the maximum (126 cells
  exceed 100 %); CO2 adds CO3's CIE; CO3 uses Q5A in place of Q4; CES is pasted by position, not by USN.
- **MCA262C1 Data Science - I:** an extra survey row shifts CES for 10 students; one student's CIE shows `#VALUE!`.
- **MCA262C1 Data Science - II:** the same best-of-2 fault as Data Modeling (12 tests, 3 quizzes).
- **MCA262IA:** the class size is typed in as 113 although 114 are listed, which gives 100.88 %; some CO totals were
  typed over; CES is misaligned for about 10 students.
- **Several workbooks** contain marks above the question maximum. They are kept as recorded, capped at 100 % for the CO,
  highlighted in the report and listed under "Courses to check".

## To be confirmed by the course faculty

1. No workbook contains CO–PO levels, so PO attainment is not calculated. The PO formula (average of CO attainment
   weighted by level) also needs approval: it appears in no workbook.
2. Data Science - I and - II both carry the code MCA262C1.
3. Academic years, and the semester of Data Science - II, are inferred from dates and batches.
4. The MCA141T CIE sheet is headed MCA101T.
5. In MCA262IA, Q5 is headed CO4 but counted as CO3 in the final sheet. The portal follows the final sheet.
6. The student not counted in the 2022 batch courses is the one without an SEE result.
7. The 12 programme outcome titles are the NBA titles for MCA. Check them against the department's list.
