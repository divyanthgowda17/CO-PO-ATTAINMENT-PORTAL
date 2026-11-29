"""Read an uploaded Excel/CSV file into a header + raw rows structure.

The institutional source files put a header row first, sometimes followed by
"meta" rows (CO mapping, maximum marks) before student rows, and sometimes a
summary row at the end (e.g. "Total percentage"). We locate the header row by
looking for a USN-like column, keep meta rows separately and never drop a row
without reporting it.
"""
import io
import re
from datetime import date, datetime

import pandas as pd

USN_ALIASES = {"usn", "usnno", "usnnumber", "studentid", "rollno", "rollnumber", "registerno", "regno"}
NAME_ALIASES = {"name", "studentname", "studentfullname", "fullname", "nameofthestudent"}
ALLOWED_EXT = (".xlsx", ".xlsm", ".csv")


class FileFormatError(ValueError):
    pass


def norm(s) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower()) if s is not None else ""


def clean(v):
    """JSON-safe cell value."""
    if v is None:
        return None
    if isinstance(v, float) and pd.isna(v):
        return None
    if v is pd.NaT:
        return None
    if isinstance(v, (datetime, date, pd.Timestamp)):
        return v.isoformat()
    if isinstance(v, str):
        v = v.strip()
        return v or None
    if isinstance(v, (int, float)):
        return float(v)
    return str(v)


def list_sheets(content: bytes, filename: str) -> list[str]:
    if filename.lower().endswith(".csv"):
        return ["CSV"]
    try:
        return pd.ExcelFile(io.BytesIO(content), engine="openpyxl").sheet_names
    except Exception as e:  # noqa: BLE001
        raise FileFormatError(f"Could not open the workbook: {e}") from e


def read_table(content: bytes, filename: str, sheet: str | None = None, max_rows: int = 5000) -> dict:
    name = filename.lower()
    if not name.endswith(ALLOWED_EXT):
        raise FileFormatError("Unsupported file type. Upload .xlsx or .csv (save .xls files as .xlsx first).")
    if name.endswith((".xlsx", ".xlsm")) and not content.startswith(b"PK"):
        raise FileFormatError("The file does not look like a valid .xlsx workbook.")
    try:
        if name.endswith(".csv"):
            text = content.decode("utf-8-sig", errors="replace")
            df = pd.read_csv(io.StringIO(text), header=None, dtype=object, keep_default_na=False)
            sheets = ["CSV"]
            sheet = "CSV"
        else:
            sheets = list_sheets(content, filename)
            sheet = sheet if sheet in sheets else sheets[0]
            df = pd.read_excel(io.BytesIO(content), sheet_name=sheet, header=None, dtype=object, engine="openpyxl")
    except FileFormatError:
        raise
    except Exception as e:  # noqa: BLE001
        raise FileFormatError(f"Could not read the file: {e}") from e

    grid = [[clean(v) for v in row] for row in df.itertuples(index=False)]
    grid = [r for r in grid]
    if not grid:
        raise FileFormatError("The sheet is empty.")

    header_idx = None
    for i, row in enumerate(grid[:15]):
        if any(norm(v) in USN_ALIASES or norm(v).startswith("usn") for v in row if v is not None):
            header_idx = i
            break
    if header_idx is None:
        raise FileFormatError("No USN column found in the first 15 rows. Add a header row with a 'USN' column.")

    raw_headers = grid[header_idx]
    headers: list[str] = []
    seen: dict[str, int] = {}
    for j, h in enumerate(raw_headers):
        h = "" if h is None else (str(int(h)) if isinstance(h, float) and h.is_integer() else str(h))
        h = h.strip() or f"Column {j + 1}"
        if h in seen:
            seen[h] += 1
            h = f"{h} ({seen[h]})"
        else:
            seen[h] = 1
        headers.append(h)
    usn_col = next(j for j, h in enumerate(headers) if norm(h) in USN_ALIASES or norm(h).startswith("usn"))

    meta_rows, rows, skipped = [], [], []
    seen_data = False
    for i in range(header_idx + 1, len(grid)):
        row = grid[i]
        if all(v is None for v in row):
            continue
        rec = {headers[j]: (row[j] if j < len(row) else None) for j in range(len(headers))}
        usn = row[usn_col] if usn_col < len(row) else None
        if usn is None or str(usn).strip() in ("--", "-"):
            preview = ", ".join(str(v) for v in row if v is not None)[:80]
            if not seen_data:
                meta_rows.append({"row_number": i + 1, "values": rec})
            else:
                skipped.append({"row_number": i + 1, "reason": f"No USN (summary or note row): {preview}"})
            continue
        seen_data = True
        rows.append({"row_number": i + 1, "raw": rec})
        if len(rows) >= max_rows:
            skipped.append({"row_number": i + 2, "reason": f"Row limit {max_rows} reached; remaining rows not read"})
            break
    return {"sheet": sheet, "sheets": sheets, "header_row": header_idx + 1, "headers": headers,
            "usn_header": headers[usn_col], "meta_rows": meta_rows, "rows": rows, "skipped": skipped}


def parse_number(v) -> tuple[float | None, str | None]:
    """Returns (number, error). Blank -> (None, None)."""
    if v is None:
        return None, None
    if isinstance(v, (int, float)):
        return float(v), None
    s = str(v).strip()
    if s == "":
        return None, None
    try:
        return float(s), None
    except ValueError:
        return None, f"'{s}' is not a number"


ABSENT_TOKENS = {"ab", "a", "absent", "abs"}
EXEMPT_TOKENS = {"ex", "exempt", "exempted", "ne"}
