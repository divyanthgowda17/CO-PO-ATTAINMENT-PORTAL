# Demo script (about 10 minutes)

Start: `docker compose up --build` → http://localhost:8080. All data is synthetic.

1. **Admin** (`admin@demo.local`): Calculation rules → show the demo configuration, the explicit policies and that approval is a separate step. Course catalog → DEMO2E1 elective offering → roster shows only registered students.
2. **Faculty** (`faculty1@demo.local`): Dashboard (demo banner, charts, “courses needing attention”). Open *DEMO262 Internet of Things*:
   - Assessments: Quiz 2 is a draft with one blank mark → submit is refused with the reason.
   - Marks entry: type a value above the maximum (cell turns red, save disabled); paste a block from Excel; mark a student absent (AB ≠ 0).
   - SEE: upload a file with only a `Total` column → rejected with the explanation that totals cannot be split into COs.
   - Attainment: calculate → per-CO explanation, incomplete students listed (never zero), student breakdown, PO table labelled demonstration, “Verify reproducibility”.
   - Reports: generate → preview the six sheets → download; open in Excel and show the live formulas.
3. **Coordinator** (`coordinator@demo.local`): department dashboard filters; open a course → read-only.
4. **Admin**: Audit log → the actions just performed; Import history → rejected rows kept with reasons.

Fallback: if Docker is unavailable, run backend and frontend locally (README → Local development).
