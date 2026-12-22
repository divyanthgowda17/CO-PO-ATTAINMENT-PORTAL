import { Calculator, CheckCircle2, FileSpreadsheet, Fingerprint, Info, ShieldCheck, XCircle } from "lucide-react";
import { useState } from "react";
import { api, apiError, type ApiErrorInfo } from "@/api/client";
import type { CalcConfig, Readiness, RunDetail, RunSummary, StudentResult } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import { RunGraphs } from "@/components/RunGraphs";
import { Alert, Badge, Button, Card, ProvisionalBadge, EmptyState, ErrorList, Spinner, fmt } from "@/components/ui";
import { DataTable } from "@/components/ui/DataTable";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { useApi } from "@/lib/useApi";
import type { TabProps } from "./OfferingPage";

export function MetBadge({ met }: { met: boolean | null }) {
  if (met === null) return <Badge tone="gray">no target</Badge>;
  return met ? <Badge tone="green"><CheckCircle2 className="h-3 w-3" /> Target met</Badge> : <Badge tone="red"><XCircle className="h-3 w-3" /> Not met</Badge>;
}

export function AttainmentTab({ offering: off, goTo }: TabProps) {
  const { hasRole } = useAuth();
  const toast = useToast();
  const readiness = useApi<Readiness>(`/offerings/${off.id}/readiness`);
  const runs = useApi<RunSummary[]>(`/offerings/${off.id}/runs`);
  const configs = useApi<CalcConfig[]>(hasRole("admin") ? "/configs" : null);
  const [runId, setRunId] = useState<number | null>(null);
  const shownId = runId ?? runs.data?.[0]?.id ?? null;
  const run = useApi<RunDetail>(shownId ? `/runs/${shownId}` : null);
  const [cfgId, setCfgId] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<ApiErrorInfo | null>(null);
  const [student, setStudent] = useState<StudentResult | null>(null);
  const [verify, setVerify] = useState<Record<string, unknown> | null>(null);

  const calculate = async () => {
    setBusy(true); setErr(null);
    try {
      const r = await api.post<RunDetail>(`/offerings/${off.id}/calculate`, cfgId ? { config_id: Number(cfgId) } : {});
      toast.success("Attainment calculated", `Run #${r.data.id} · ${r.data.config_label}`);
      setRunId(r.data.id); await runs.reload();
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  const generate = async () => {
    if (!shownId) return;
    try { await api.post(`/runs/${shownId}/report`); toast.success("Report generated"); goTo("reports"); } catch (e) { toast.fromError(e); }
  };

  const d = run.data;
  const res = d?.results;
  return (
    <div className="space-y-4">
      <Card title="Calculate attainment" subtitle="Runs the calculation engine on the current data with the configured institutional rules. Every run is stored with its configuration and input snapshot.">
        <div className="flex flex-wrap items-end gap-3">
          {readiness.data && (readiness.data.can_calculate
            ? <Alert tone={readiness.data.complete ? "success" : "warning"} className="flex-1">{readiness.data.complete ? "All data checks pass." : `${readiness.data.warnings} ${readiness.data.warnings === 1 ? "item" : "items"} to check: ${readiness.data.checks.filter((c) => c.level === "warning").map((c) => c.label).join(", ")}. You can still calculate.`}</Alert>
            : <Alert tone="error" className="flex-1">Required data missing: {readiness.data.checks.filter((c) => c.level === "error").map((c) => c.label).join(", ")}</Alert>)}
          {hasRole("admin") && (
            <select aria-label="Configuration for this run" className="input w-64" value={cfgId} onChange={(e) => setCfgId(e.target.value)}>
              <option value="">Offering / default configuration</option>
              {(configs.data ?? []).filter((c) => c.status !== "archived").map((c) => <option key={c.id} value={c.id}>{c.name} v{c.version} ({c.status})</option>)}
            </select>
          )}
          {off.can_edit && <Button icon={<Calculator className="h-4 w-4" />} loading={busy} disabled={!readiness.data?.can_calculate} onClick={calculate}>Calculate now</Button>}
        </div>
        {err && <div className="mt-3"><ErrorList message={err.message} errors={err.errors} /></div>}
      </Card>

      {runs.data && runs.data.length === 0 && <EmptyState icon={<Calculator className="h-8 w-8" />} title="No calculation yet">Complete the data checks and run the first calculation.</EmptyState>}
      {run.loading && !d && shownId && <Spinner />}
      {d && res && (
        <>
          <div className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 bg-white p-3 text-sm shadow-card">
            <span className="font-semibold">Run #{d.id}</span><ProvisionalBadge provisional={d.is_provisional} />
            <span className="text-slate-500">{fmt.date(d.created_at)} · {d.created_by} · {d.config_label} · engine {d.engine_version}</span>
            <span className="flex items-center gap-1 font-mono text-xs text-slate-400" title={d.input_fingerprint}><Fingerprint className="h-3.5 w-3.5" />{d.input_fingerprint.slice(0, 12)}</span>
            <div className="ml-auto flex gap-2">
              <Button size="sm" variant="secondary" icon={<ShieldCheck className="h-3.5 w-3.5" />} onClick={async () => { try { setVerify((await api.post(`/runs/${d.id}/verify`)).data); } catch (e) { toast.fromError(e); } }}>Verify reproducibility</Button>
              {(off.can_edit || hasRole("admin", "coordinator")) && <Button size="sm" icon={<FileSpreadsheet className="h-3.5 w-3.5" />} onClick={generate}>Generate Excel report</Button>}
            </div>
          </div>
          {d.is_provisional && <Alert tone="warning" title="Provisional result">These calculation rules are not approved yet (status: {d.config_status}). The result becomes final once an administrator approves the rules and the course is recalculated.</Alert>}
          {verify && <Alert tone={verify.reproducible ? "success" : "error"} title={verify.reproducible ? "Reproducible: re-running the stored inputs with the stored configuration gives identical results." : "Re-run differs from the stored result"}>
            Fingerprint matches: {String(verify.fingerprint_matches)} · engine then {String(verify.engine_version_then)}, now {String(verify.engine_version_now)}</Alert>}
          {res.warnings.length > 0 && <Alert tone="warning" title="Calculation warnings"><ul className="list-disc pl-4">{res.warnings.map((w) => <li key={w}>{w}</li>)}</ul></Alert>}

          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Card><p className="text-xs uppercase text-slate-500">Average CO attainment</p><p className="mt-1 text-2xl font-semibold">{fmt.pct(res.course.average_attainment_percent)}</p></Card>
            <Card><p className="text-xs uppercase text-slate-500">COs meeting target</p><p className="mt-1 text-2xl font-semibold">{res.course.cos_met} / {res.course.cos_total}</p></Card>
            <Card><p className="text-xs uppercase text-slate-500">Cohort</p><p className="mt-1 text-2xl font-semibold">{res.course.cohort_size}</p><p className="text-xs text-slate-500">{res.course.excluded_students.length} excluded (NSAR/NSSR/withdrawn)</p></Card>
            <Card><p className="text-xs uppercase text-slate-500">Weights</p><p className="mt-1 text-lg font-semibold">CIE {res.course.weights.cie} · SEE {res.course.weights.see} · CES {res.course.weights.ces}</p></Card>
          </div>

          <RunGraphs run={d} />
          <div>
            <Card title={<span className="flex items-center gap-2">PO attainment {res.po.pos.some((p) => p.value !== null) && <ProvisionalBadge provisional={res.po.is_provisional} />}</span>} subtitle="Average of CO attainment, weighted by the CO–PO levels">
              {!res.po.pos.some((p) => p.value !== null) ? (
                <EmptyState title="CO–PO levels are not entered yet" action={<Button size="sm" variant="secondary" onClick={() => goTo("outcomes")}>Open COs &amp; CO–PO</Button>}>
                  Enter the level of each CO against each PO, then calculate again to get PO attainment.
                </EmptyState>
              ) : (<>
                {res.po.warnings.length > 0 && <Alert tone="warning" className="mb-3">{res.po.warnings.join(" · ")}</Alert>}
                <div className="max-h-64 overflow-auto"><table className="table-base">
                  <thead><tr><th className="th">PO</th><th className="th text-right">Value</th><th className="th">Contributing COs (level × value)</th></tr></thead>
                  <tbody className="divide-y divide-slate-100">{res.po.pos.map((p) => (
                    <tr key={p.po_id} title={p.explanation}>
                      <td className="td font-medium">{p.code}</td>
                      <td className="td text-right">{p.value === null ? <Badge tone="gray">{p.status.replace("_", " ")}</Badge> : fmt.num(p.value)}</td>
                      <td className="td whitespace-normal text-xs text-slate-500">{p.breakdown.map((b) => `${b.co}: ${b.level}×${b.co_value ?? "—"}`).join(" · ") || "—"}</td>
                    </tr>))}</tbody>
                </table></div>
              </>)}
            </Card>
          </div>

          <div className="grid gap-3 lg:grid-cols-2 xl:grid-cols-4">
            {res.cos.map((c) => (
              <Card key={c.co_id} title={<span className="flex items-center gap-2">{c.code} <MetBadge met={c.target_met} /></span>}>
                <p className="text-3xl font-semibold text-slate-900">{fmt.pct(c.attainment_percent)}</p>
                <p className="text-xs text-slate-500">{c.attained} of {c.denominator} students · target {fmt.pct(c.target_percent, 0)} ({c.target_basis})</p>
                {c.incomplete > 0 && <Badge tone="amber" className="mt-2">{c.incomplete} incomplete</Badge>}
                <dl className="mt-3 grid grid-cols-3 gap-1 text-center text-xs">
                  {(["cie", "see", "ces"] as const).map((k) => (
                    <div key={k} className="rounded bg-slate-50 p-1.5"><dt className="uppercase text-slate-500">{k}</dt><dd className="font-medium">{c.components_available[k] ? fmt.pct(c.component_averages[k]) : "n/a"}</dd></div>
                  ))}
                </dl>
                <details className="mt-3 text-xs text-slate-600"><summary className="flex cursor-pointer items-center gap-1 font-medium text-navy-700"><Info className="h-3.5 w-3.5" /> How this was calculated</summary>
                  <ol className="mt-2 list-decimal space-y-1 pl-4">{c.explanation.map((e, i) => <li key={i}>{e}</li>)}</ol></details>
              </Card>
            ))}
          </div>

          <Card title="Student-wise attainment" subtitle="Click a student for the full component breakdown.">
            <DataTable rows={res.students} rowKey={(s) => s.student_id} dense onRowClick={setStudent} columns={[
              { key: "usn", header: "USN", render: (s) => <span className="font-mono text-xs">{s.usn}</span> },
              { key: "name", header: "Name" },
              ...res.cos.map((c) => ({ key: c.code, header: c.code, align: "center" as const, value: (s: StudentResult) => s.cos[c.code]?.score ?? -1,
                render: (s: StudentResult) => {
                  const r = s.cos[c.code];
                  if (!r || r.score === null) return <Badge tone="amber">incomplete</Badge>;
                  return <span className={r.attained ? "text-emerald-700" : "text-red-700"}>{fmt.num(r.score)} {r.attained ? "✓" : "✗"}</span>;
                } })),
            ]} />
          </Card>

          {runs.data && runs.data.length > 1 && (
            <Card title="Calculation history">
              <DataTable rows={runs.data} rowKey={(r) => r.id} dense searchable={false} onRowClick={(r) => setRunId(r.id)} columns={[
                { key: "id", header: "Run", render: (r) => <span className={r.id === shownId ? "font-semibold text-navy-700" : ""}>#{r.id}</span> },
                { key: "created_at", header: "When", render: (r) => fmt.date(r.created_at) },
                { key: "created_by", header: "By" },
                { key: "config_label", header: "Configuration" },
                { key: "is_provisional", header: "", render: (r) => <ProvisionalBadge provisional={r.is_provisional} /> },
                { key: "avg", header: "Average", value: (r) => r.course?.average_attainment_percent ?? null, render: (r) => fmt.pct(r.course?.average_attainment_percent) },
              ]} />
            </Card>
          )}
        </>
      )}
      {student && res && (
        <Modal open onClose={() => setStudent(null)} title={`${student.usn} · ${student.name}`} size="lg">
          <table className="table-base">
            <thead><tr><th className="th">CO</th><th className="th">CIE</th><th className="th">SEE</th><th className="th">CES</th><th className="th">Score</th><th className="th">Result</th></tr></thead>
            <tbody className="divide-y divide-slate-100">
              {res.cos.map((c) => {
                const r = student.cos[c.code];
                return (
                  <tr key={c.code}>
                    <td className="td font-medium">{c.code}</td>
                    {(["cie", "see", "ces"] as const).map((k) => (
                      <td key={k} className="td whitespace-normal text-xs" title={r.components[k].detail}>
                        {r.components[k].state === "value" ? <>{fmt.pct(r.components[k].percent)} <span className="text-slate-400">→ {fmt.num(r.components[k].weighted)}</span></>
                          : <Badge tone={r.components[k].state === "missing" ? "red" : "gray"}>{r.components[k].state}</Badge>}
                        {r.components[k].detail && <div className="mt-0.5 text-[11px] text-slate-500">{r.components[k].detail}</div>}
                      </td>
                    ))}
                    <td className="td">{fmt.num(r.score)} <span className="text-xs text-slate-400">/ {c.max_points}</span></td>
                    <td className="td">{r.status === "incomplete" ? <Badge tone="amber">incomplete</Badge> : r.attained ? <Badge tone="green">✓ ≥ {c.threshold}</Badge> : <Badge tone="red">✗ &lt; {c.threshold}</Badge>}
                      {r.issues.length > 0 && <div className="mt-1 text-[11px] text-red-700">{r.issues.join("; ")}</div>}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Modal>
      )}
    </div>
  );
}
