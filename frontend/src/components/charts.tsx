/**
 * Chart building blocks. Colour roles follow the project's data-viz rules:
 * single-series bars use the brand navy; the target reference uses neutral ink with a
 * legend; status (met / not met) is never colour-alone (icon + text in tables/tooltips).
 * Every chart card has a table view.
 */
import { Table2, BarChart3 } from "lucide-react";
import type { ReactNode } from "react";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, Line, ComposedChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Button, Card, EmptyState } from "@/components/ui";

export const VIZ = {
  series: "#257de0",
  /** Validated categorical order (CVD-safe between neighbours). Assigned by position, never cycled. */
  slots: ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"],
  target: "#3f3f46",
  grid: "#e7e7e7",
  axis: "#c2c2c2",
  ink2: "#666666",
};

const axisProps = { stroke: VIZ.axis, tick: { fill: VIZ.ink2, fontSize: 11 }, tickLine: false } as const;

export function ChartCard<T extends Record<string, unknown>>({ title, subtitle, rows, columns, children, actions, empty, className }: {
  title: ReactNode; subtitle?: ReactNode; rows: T[]; columns: { key: keyof T & string; label: string; format?: (v: unknown) => string }[];
  children: ReactNode; actions?: ReactNode; empty?: string; className?: string;
}) {
  const [table, setTable] = useState(false);
  return (
    <Card className={className} title={title} subtitle={subtitle} actions={<>
      {actions}
      <Button size="sm" variant="ghost" onClick={() => setTable(!table)} aria-pressed={table}
        icon={table ? <BarChart3 className="h-3.5 w-3.5" /> : <Table2 className="h-3.5 w-3.5" />}>{table ? "Chart" : "Table"}</Button>
    </>}>
      {rows.length === 0 ? (
        <EmptyState title={empty ?? "No calculated data yet"}>Run a calculation for a course to populate this chart.</EmptyState>
      ) : table ? (
        <div className="max-h-72 overflow-auto rounded border border-slate-200">
          <table className="table-base">
            <thead><tr>{columns.map((c) => <th key={c.key} className="th">{c.label}</th>)}</tr></thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((r, i) => <tr key={i}>{columns.map((c) => <td key={c.key} className="td">{c.format ? c.format(r[c.key]) : String(r[c.key] ?? "—")}</td>)}</tr>)}
            </tbody>
          </table>
        </div>
      ) : <div className="h-64">{children}</div>}
    </Card>
  );
}

function TooltipBox({ active, payload, label, unit = "" }: { active?: boolean; payload?: { name: string; value: number | null; color?: string }[]; label?: string; unit?: string }) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-md border border-slate-200 bg-white px-3 py-2 text-xs shadow-lg">
      <p className="mb-1 font-semibold text-slate-800">{label}</p>
      {payload.map((p) => (
        <p key={p.name} className="flex items-center gap-2 text-slate-600">
          <span className="inline-block h-2 w-2 rounded-sm" style={{ background: p.color }} />
          {p.name}: <span className="font-medium text-slate-900">{p.value === null || p.value === undefined ? "—" : `${Number(p.value).toFixed(1)}${unit}`}</span>
        </p>
      ))}
    </div>
  );
}

/** Single-series bars, optional target markers drawn as a neutral line with dots (two series → legend). */
export function BarWithTarget({ data, x, y, yLabel, target, unit = "%", domain = [0, 100] as [number, number], layout = "horizontal" }: {
  data: Record<string, unknown>[]; x: string; y: string; yLabel: string; target?: string; unit?: string; domain?: [number, number]; layout?: "horizontal" | "vertical";
}) {
  const vertical = layout === "vertical";
  return (
    <ResponsiveContainer width="100%" height="100%">
      <ComposedChart data={data} layout={vertical ? "vertical" : "horizontal"} margin={{ top: 8, right: 12, left: vertical ? 8 : -12, bottom: 0 }} barCategoryGap="28%">
        <CartesianGrid stroke={VIZ.grid} vertical={vertical} horizontal={!vertical} />
        {vertical ? (<>
          <XAxis type="number" domain={domain} {...axisProps} />
          <YAxis type="category" dataKey={x} width={96} {...axisProps} />
        </>) : (<>
          <XAxis dataKey={x} {...axisProps} interval={0} />
          <YAxis domain={domain} {...axisProps} />
        </>)}
        <Tooltip cursor={{ fill: "rgba(37,125,224,0.07)" }} content={<TooltipBox unit={unit} />} />
        {target && <Legend iconSize={8} wrapperStyle={{ fontSize: 11 }} formatter={(v) => <span style={{ color: VIZ.ink2 }}>{v}</span>} />}
        <Bar dataKey={y} name={yLabel} fill={VIZ.series} radius={vertical ? [0, 4, 4, 0] : [4, 4, 0, 0]} maxBarSize={36} isAnimationActive={false} />
        {target && <Line dataKey={target} name="Target" stroke={VIZ.target} strokeWidth={2} strokeDasharray="4 3"
          dot={{ r: 4, fill: "#fff", stroke: VIZ.target, strokeWidth: 2, strokeDasharray: "0" }} activeDot={{ r: 5 }} isAnimationActive={false} connectNulls />}
      </ComposedChart>
    </ResponsiveContainer>
  );
}

export function SimpleBars({ data, x, y, name, unit = "", domain }: { data: Record<string, unknown>[]; x: string; y: string; name: string; unit?: string; domain?: [number, number] }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} margin={{ top: 8, right: 12, left: -12, bottom: 0 }} barCategoryGap="20%">
        <CartesianGrid stroke={VIZ.grid} vertical={false} />
        <XAxis dataKey={x} {...axisProps} interval="equidistantPreserveStart" />
        <YAxis domain={domain} {...axisProps} allowDecimals={false} />
        <Tooltip cursor={{ fill: "rgba(37,125,224,0.07)" }} content={<TooltipBox unit={unit} />} />
        <Bar dataKey={y} name={name} fill={VIZ.series} radius={[4, 4, 0, 0]} maxBarSize={40} isAnimationActive={false} />
      </BarChart>
    </ResponsiveContainer>
  );
}

function MultiBars({ data, x, series, stacked, domain, unit = "" }: { data: Record<string, unknown>[]; x: string; series: string[]; stacked?: boolean; domain?: [number, number]; unit?: string }) {
  return (
    <ResponsiveContainer width="100%" height="100%">
      <BarChart data={data} margin={{ top: 8, right: 12, left: -12, bottom: 0 }} barCategoryGap={stacked ? "28%" : "18%"} barGap={2}>
        <CartesianGrid stroke={VIZ.grid} vertical={false} />
        <XAxis dataKey={x} {...axisProps} interval="equidistantPreserveStart" />
        <YAxis domain={domain} {...axisProps} allowDecimals={false} />
        <Tooltip cursor={{ fill: "rgba(37,125,224,0.07)" }} content={<TooltipBox unit={unit} />} />
        <Legend iconSize={8} wrapperStyle={{ fontSize: 11 }} formatter={(v) => <span style={{ color: VIZ.ink2 }}>{v}</span>} />
        {series.map((s, i) => (
          <Bar key={s} dataKey={s} name={s} stackId={stacked ? "a" : undefined} fill={VIZ.slots[i % VIZ.slots.length]} maxBarSize={stacked ? 44 : 18} isAnimationActive={false}
            stroke={stacked ? "#fff" : undefined} strokeWidth={stacked ? 2 : 0} radius={stacked ? undefined : [3, 3, 0, 0]} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}
type MultiProps = Omit<Parameters<typeof MultiBars>[0], "stacked">;
export const StackedBars = (p: MultiProps) => <MultiBars {...p} stacked />;
export const GroupedBars = (p: MultiProps) => <MultiBars {...p} />;
