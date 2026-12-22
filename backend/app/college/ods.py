"""Opens .xlsx and .ods workbooks alike, as an openpyxl workbook holding the stored values."""
from __future__ import annotations

import re
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree

from openpyxl import Workbook, load_workbook

T, O, X = ("{urn:oasis:names:tc:opendocument:xmlns:%s:1.0}" % n for n in ("table", "office", "text"))
MAX_ROWS, MAX_COLS = 5000, 500


def _value(cell):
    kind = cell.get(O + "value-type")
    if kind in ("float", "percentage", "currency"):
        v = float(cell.get(O + "value"))
        return int(v) if v.is_integer() else v
    if kind == "date":
        return datetime.fromisoformat(cell.get(O + "date-value")[:19])
    if kind == "time":  # a date-time formatted as a time is stored as hours since the spreadsheet epoch
        h, m, sec = re.match(r"PT(\d+)H(\d+)M([\d.]+)S", cell.get(O + "time-value")).groups()
        return datetime(1899, 12, 30) + timedelta(hours=int(h), minutes=int(m), seconds=round(float(sec)))
    if kind == "boolean":
        return cell.get(O + "boolean-value") == "true"
    return "\n".join("".join(p.itertext()) for p in cell.findall(X + "p")) or None


def open_book(path: Path) -> Workbook:
    if path.suffix.lower() != ".ods":
        return load_workbook(path, data_only=True)
    with zipfile.ZipFile(path) as z:
        root = ElementTree.fromstring(z.read("content.xml"))
    wb = Workbook()
    wb.remove(wb.active)
    for table in root.iter(T + "table"):
        ws = wb.create_sheet(table.get(T + "name")[:31])
        r = 1
        for row in table.iter(T + "table-row"):
            values, c = [], 1
            for cell in row:
                if cell.tag not in (T + "table-cell", T + "covered-table-cell"):
                    continue
                n = int(cell.get(T + "number-columns-repeated", 1))
                v = _value(cell)
                if v is not None:
                    values += [(k, v) for k in range(c, min(c + n, MAX_COLS))]
                c += n
            times = int(row.get(T + "number-rows-repeated", 1))
            if values:
                for k in range(r, min(r + times, MAX_ROWS)):
                    for c_, v in values:
                        ws.cell(k, c_).value = v
            r += times
    return wb
