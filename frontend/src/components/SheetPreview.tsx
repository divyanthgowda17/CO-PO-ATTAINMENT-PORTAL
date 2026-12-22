import { useMemo, useState } from "react";
import type { SheetPreview as Sheet } from "@/api/types";
import { cx } from "@/components/ui";

function colName(n: number) {
  let s = "";
  for (let x = n + 1; x > 0; x = Math.floor((x - 1) / 26)) s = String.fromCharCode(65 + ((x - 1) % 26)) + s;
  return s;
}
function parseRange(r: string) {
  const m = /^([A-Z]+)(\d+):([A-Z]+)(\d+)$/.exec(r);
  if (!m) return null;
  const col = (s: string) => s.split("").reduce((a, c) => a * 26 + c.charCodeAt(0) - 64, 0) - 1;
  return { c1: col(m[1]), r1: +m[2] - 1, c2: col(m[3]), r2: +m[4] - 1 };
}

/** Spreadsheet-like preview of the generated workbook (computed values, merged cells honoured). */
export function SheetPreview({ sheets }: { sheets: Sheet[] }) {
  const [active, setActive] = useState(0);
  const sheet = sheets[active];
  const merges = useMemo(() => {
    const span = new Map<string, { rs: number; cs: number }>();
    const hidden = new Set<string>();
    for (const m of sheet?.merged ?? []) {
      const r = parseRange(m);
      if (!r) continue;
      span.set(`${r.r1}:${r.c1}`, { rs: r.r2 - r.r1 + 1, cs: r.c2 - r.c1 + 1 });
      for (let i = r.r1; i <= r.r2; i++) for (let j = r.c1; j <= r.c2; j++) if (i !== r.r1 || j !== r.c1) hidden.add(`${i}:${j}`);
    }
    return { span, hidden };
  }, [sheet]);
  if (!sheet) return null;
  const width = Math.max(0, ...sheet.rows.map((r) => r.length));
  return (
    <div>
      <div className="max-h-[55vh] overflow-auto rounded-t-md border border-slate-300 bg-white">
        <table className="border-collapse text-[11px]">
          <thead className="sticky top-0 z-10">
            <tr>
              <th className="sticky left-0 z-20 border border-slate-300 bg-slate-100 px-1.5 text-slate-500" />
              {Array.from({ length: width }, (_, j) => <th key={j} className="min-w-[56px] border border-slate-300 bg-slate-100 px-1.5 font-normal text-slate-500">{colName(j)}</th>)}
            </tr>
          </thead>
          <tbody>
            {sheet.rows.map((row, i) => (
              <tr key={i}>
                <th className="sticky left-0 border border-slate-300 bg-slate-100 px-1.5 font-normal text-slate-500">{i + 1}</th>
                {Array.from({ length: width }, (_, j) => {
                  if (merges.hidden.has(`${i}:${j}`)) return null;
                  const sp = merges.span.get(`${i}:${j}`);
                  const v = row[j];
                  const isNum = typeof v === "number";
                  return (
                    <td key={j} rowSpan={sp?.rs} colSpan={sp?.cs}
                      className={cx("max-w-[260px] truncate border border-slate-200 px-1.5 py-0.5", isNum && "text-right tabular-nums", sp && "bg-navy-50/50 text-center font-medium",
                        v === "INCOMPLETE" || v === "MISSING" ? "text-red-700" : v === "YES" ? "text-emerald-700" : v === "NO" ? "text-amber-800" : "")}
                      title={v === null || v === undefined ? undefined : String(v)}>
                      {v === null || v === undefined ? "" : isNum ? (Number.isInteger(v) ? v : (v as number).toFixed(2)) : String(v)}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex overflow-x-auto rounded-b-md border border-t-0 border-slate-300 bg-slate-100" role="tablist" aria-label="Worksheets">
        {sheets.map((s, i) => (
          <button key={s.name} type="button" role="tab" aria-selected={i === active} onClick={() => setActive(i)}
            className={cx("whitespace-nowrap border-r border-slate-300 px-3 py-1.5 text-xs", i === active ? "bg-white font-semibold text-navy-700" : "text-slate-600 hover:bg-slate-50")}>
            {s.name}
          </button>
        ))}
      </div>
      {sheet.truncated && <p className="mt-1 text-xs text-slate-500">Preview shows the first {sheet.rows.length} rows / {width} columns of {sheet.total_rows} × {sheet.total_cols}. Download for the full workbook.</p>}
    </div>
  );
}
