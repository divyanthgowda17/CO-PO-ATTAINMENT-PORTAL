/** The graphs of one calculation run. Shown on the CO–PO page and the attainment page, and mirrored in the Excel report. */
import type { RunDetail } from "@/api/types";
import { BarWithTarget, ChartCard, GroupedBars, StackedBars } from "@/components/charts";
import { fmt } from "@/components/ui";

const COMPONENTS = ["cie", "see", "ces"] as const;
export const BANDS: [string, number, number][] = [["Below 40", -1, 40], ["40–49", 40, 50], ["50–59", 50, 60], ["60–69", 60, 70], ["70–79", 70, 80], ["80–89", 80, 90], ["90–100", 90, 1000]];

export function runGraphData(run: RunDetail) {
  const { cos, students, course } = run.results;
  const target = cos.map((c) => ({ co: c.code, attainment: c.attainment_percent, target: c.target_percent, met: c.target_met }));
  const parts = cos.map((c) => ({
    co: c.code,
    ...Object.fromEntries(COMPONENTS.map((k) => [k.toUpperCase(), c.component_averages[k] === null ? 0 : (c.component_averages[k]! * course.weights[k]) / 100])),
  }) as Record<string, string | number>);
  const bands = BANDS.map(([band, lo, hi]) => ({
    band,
    ...Object.fromEntries(cos.map((c) => [c.code, students.filter((s) => { const v = s.cos[c.code]?.score; return v !== null && v !== undefined && v >= lo && v < hi; }).length])),
  }) as Record<string, string | number>);
  return { target, parts, bands, codes: cos.map((c) => c.code) };
}

export function RunGraphs({ run }: { run: RunDetail }) {
  const { target, parts, bands, codes } = runGraphData(run);
  const po = run.results.po.pos.filter((p) => p.value !== null).map((p) => ({ po: p.code, title: p.title, value: p.value }));
  const isPercent = run.results.po.co_value === "attainment_percent";
  const pct = (v: unknown) => fmt.pct(v as number | null);
  const one = (v: unknown) => fmt.num(v as number, 1);
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <ChartCard title="CO attainment against target" subtitle="Share of students who attained each CO" rows={target}
        columns={[{ key: "co", label: "CO" }, { key: "attainment", label: "Attained", format: pct }, { key: "target", label: "Target", format: pct },
          { key: "met", label: "Result", format: (v) => (v === null ? "—" : v ? "Met" : "Not met") }]}>
        <BarWithTarget data={target} x="co" y="attainment" yLabel="Attained" target="target" />
      </ChartCard>
      <ChartCard title="Where the CO score comes from" subtitle="Average points out of 100 from CIE, SEE and CES" rows={parts}
        columns={[{ key: "co", label: "CO" }, ...COMPONENTS.map((k) => ({ key: k.toUpperCase(), label: k.toUpperCase(), format: one }))]}>
        <StackedBars data={parts} x="co" series={COMPONENTS.map((k) => k.toUpperCase())} domain={[0, 100]} />
      </ChartCard>
      <ChartCard className={po.length ? undefined : "xl:col-span-2"} title="Distribution of student scores" subtitle="Number of students in each score band, per CO" rows={bands}
        columns={[{ key: "band", label: "Score" }, ...codes.map((c) => ({ key: c, label: c }))]}>
        <GroupedBars data={bands} x="band" series={codes} />
      </ChartCard>
      {po.length > 0 && (
        <ChartCard title="PO attainment" subtitle="CO attainment weighted by the CO–PO levels" rows={po}
          columns={[{ key: "po", label: "PO" }, { key: "title", label: "Outcome" }, { key: "value", label: "Attainment", format: (v) => (isPercent ? pct(v) : fmt.num(v as number)) }]}>
          <BarWithTarget data={po} x="po" y="value" yLabel="PO attainment" unit={isPercent ? "%" : ""} domain={isPercent ? [0, 100] : [0, 3]} />
        </ChartCard>
      )}
    </div>
  );
}
