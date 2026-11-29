import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Search } from "lucide-react";
import type { ReactNode } from "react";
import { useMemo, useState } from "react";
import { Button, cx } from "./index";

export interface Column<T> {
  key: string;
  header: ReactNode;
  render?: (row: T) => ReactNode;
  /** Value used for sorting and searching. Defaults to row[key]. */
  value?: (row: T) => string | number | null | undefined;
  sortable?: boolean;
  className?: string;
  align?: "left" | "right" | "center";
}

interface Props<T> {
  rows: T[];
  columns: Column<T>[];
  rowKey: (row: T) => string | number;
  searchable?: boolean;
  searchPlaceholder?: string;
  pageSize?: number;
  filters?: ReactNode;
  empty?: ReactNode;
  onRowClick?: (row: T) => void;
  initialSort?: { key: string; dir: "asc" | "desc" };
  dense?: boolean;
}

export function DataTable<T>({ rows, columns, rowKey, searchable = true, searchPlaceholder = "Search…", pageSize = 15, filters, empty, onRowClick, initialSort, dense }: Props<T>) {
  const [q, setQ] = useState("");
  const [sort, setSort] = useState(initialSort ?? null);
  const [page, setPage] = useState(1);
  const get = (row: T, c: Column<T>) => (c.value ? c.value(row) : (row as Record<string, unknown>)[c.key] as string | number | null | undefined);

  const filtered = useMemo(() => {
    const needle = q.trim().toLowerCase();
    let out = needle ? rows.filter((r) => columns.some((c) => String(get(r, c) ?? "").toLowerCase().includes(needle))) : rows;
    if (sort) {
      const c = columns.find((x) => x.key === sort.key);
      if (c) {
        out = [...out].sort((a, b) => {
          const av = get(a, c), bv = get(b, c);
          if (av === bv) return 0;
          if (av === null || av === undefined) return 1;
          if (bv === null || bv === undefined) return -1;
          const r = typeof av === "number" && typeof bv === "number" ? av - bv : String(av).localeCompare(String(bv), undefined, { numeric: true });
          return sort.dir === "asc" ? r : -r;
        });
      }
    }
    return out;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rows, q, sort, columns]);

  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  const current = Math.min(page, pages);
  const slice = filtered.slice((current - 1) * pageSize, current * pageSize);

  return (
    <div>
      {(searchable || filters) && (
        <div className="mb-3 flex flex-wrap items-center gap-2">
          {searchable && (
            <div className="relative w-full max-w-xs">
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-slate-400" aria-hidden />
              <input aria-label="Search table" className="input pl-8" placeholder={searchPlaceholder} value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
            </div>
          )}
          {filters}
        </div>
      )}
      <div className="overflow-x-auto rounded-md border border-slate-200">
        <table className="table-base">
          <thead>
            <tr>
              {columns.map((c) => {
                const active = sort?.key === c.key;
                return (
                  <th key={c.key} scope="col" className={cx("th", c.align === "right" && "text-right", c.align === "center" && "text-center", c.className)}
                    aria-sort={active ? (sort!.dir === "asc" ? "ascending" : "descending") : undefined}>
                    {c.sortable !== false ? (
                      <button type="button" className="inline-flex items-center gap-1 uppercase hover:text-slate-900"
                        onClick={() => setSort(active && sort!.dir === "asc" ? { key: c.key, dir: "desc" } : { key: c.key, dir: "asc" })}>
                        {c.header}
                        {active && (sort!.dir === "asc" ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />)}
                      </button>
                    ) : c.header}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white">
            {slice.length === 0 ? (
              <tr><td colSpan={columns.length} className="px-3 py-8 text-center text-sm text-slate-500">{empty ?? (q ? "No matching rows." : "No records yet.")}</td></tr>
            ) : slice.map((r) => (
              <tr key={rowKey(r)} onClick={onRowClick ? () => onRowClick(r) : undefined}
                className={cx(onRowClick && "cursor-pointer hover:bg-navy-50/50")}>
                {columns.map((c) => (
                  <td key={c.key} className={cx("td", dense && "py-1.5", c.align === "right" && "text-right", c.align === "center" && "text-center", c.className)}>
                    {c.render ? c.render(r) : String(get(r, c) ?? "—")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {filtered.length > pageSize && (
        <div className="mt-2 flex items-center justify-between text-xs text-slate-500">
          <span>{(current - 1) * pageSize + 1}–{Math.min(current * pageSize, filtered.length)} of {filtered.length}</span>
          <div className="flex items-center gap-1">
            <Button size="sm" variant="secondary" aria-label="Previous page" disabled={current <= 1} onClick={() => setPage(current - 1)} icon={<ChevronLeft className="h-3.5 w-3.5" />} />
            <span className="px-2">Page {current} / {pages}</span>
            <Button size="sm" variant="secondary" aria-label="Next page" disabled={current >= pages} onClick={() => setPage(current + 1)} icon={<ChevronRight className="h-3.5 w-3.5" />} />
          </div>
        </div>
      )}
    </div>
  );
}
