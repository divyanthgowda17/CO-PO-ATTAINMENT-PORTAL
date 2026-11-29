import { Archive, CheckCircle2, CopyPlus, Pencil, Star } from "lucide-react";
import type { ReactNode } from "react";
import { useState } from "react";
import { api, apiError, type ApiErrorInfo } from "@/api/client";
import type { CalcConfig, CalcParams } from "@/api/types";
import { useAuth } from "@/auth/AuthContext";
import { Alert, Badge, Button, Card, ErrorList, PageHeader, SelectInput, Spinner, TextArea, TextInput, fmt } from "@/components/ui";
import { Modal, useConfirm } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { useApi } from "@/lib/useApi";

const STATUS_TONE = { draft: "gray", demo: "amber", approved: "green", archived: "gray" } as const;

/** Human-readable option descriptions, so every rule is explicit for the faculty approving it. */
const OPTIONS: Record<string, Record<string, string>> = {
  aggregation: { pooled_marks: "Pooled marks: CO-mapped marks over all assessments ÷ their total maximum (sample workbook)", mean_of_assessment_percent: "Mean of each assessment's CO percentage" },
  multi_co_policy: { full_to_each: "Full marks count toward every mapped CO", split_equally: "Marks and maximum are split equally across mapped COs" },
  absent_policy: { count_as_zero: "Counted as 0 (fixed CO maxima, as in the sample workbook)", exclude_assessment: "Assessment excluded for that student" },
  missing_mark_policy: { incomplete: "Student reported incomplete (no guessing)", count_as_zero: "Counted as 0" },
  see_absent: { count_as_zero: "Counted as 0", incomplete: "Student reported incomplete" },
  normalization: { divide_by_max: "Response ÷ scale maximum (sample: response/3×10)", min_max: "(Response − min) ÷ (max − min)" },
  non_respondent_policy: { incomplete: "Student reported incomplete", renormalize: "Use remaining components, weights rescaled", count_as_zero: "CES counted as 0" },
  unavailable_component_policy: { no_renormalize: "Keep weights; CO maximum is reduced (sample: CO4 = SEE 30 + CES 10, threshold 35)", renormalize: "Rescale available weights to 100" },
  denominator_policy: { eligible_enrolled: "All eligible students; incomplete count as not attained", complete_only: "Only students with complete data" },
  target_basis: { baseline: "Course Achievable Matrix target", adjusted: "Adjusted target (falls back to baseline when unset)" },
  po_method: { weighted_average: "Σ(level × CO value) ÷ Σ level", none: "PO attainment disabled" },
  co_value: { attainment_percent: "CO attainment %", attainment_level: "CO attainment level (needs levels below)" },
};

function Row({ label, children }: { label: string; children: ReactNode }) {
  return <div className="flex gap-3 py-1.5 text-sm"><dt className="w-52 shrink-0 text-slate-500">{label}</dt><dd className="text-slate-800">{children}</dd></div>;
}

export function ParamsView({ p }: { p: CalcParams }) {
  return (
    <dl className="divide-y divide-slate-100">
      <Row label="Weights">CIE {p.weights.cie}% · SEE {p.weights.see}% · CES {p.weights.ces}%{Object.keys(p.weights_by_course_type).length > 0 &&
        <div className="text-xs text-slate-500">{Object.entries(p.weights_by_course_type).map(([t, w]) => `${fmt.courseType(t)}: ${w.cie}/${w.see}/${w.ces}`).join(" · ")}</div>}</Row>
      <Row label="Default student threshold">{p.default_student_threshold} (per-CO thresholds override)</Row>
      <Row label="CIE aggregation">{OPTIONS.aggregation[p.cie.aggregation]}</Row>
      <Row label="Multi-CO questions">{OPTIONS.multi_co_policy[p.cie.multi_co_policy]}</Row>
      <Row label="CIE absent">{OPTIONS.absent_policy[p.cie.absent_policy]}</Row>
      <Row label="CIE blank mark">{OPTIONS.missing_mark_policy[p.cie.missing_mark_policy]}</Row>
      <Row label="Draft assessments">{p.cie.include_draft_assessments ? "Included" : "Excluded (only submitted)"}</Row>
      <Row label="SEE absent">{OPTIONS.see_absent[p.see.absent_policy]}</Row>
      <Row label="CES conversion">{OPTIONS.normalization[p.ces.normalization]}</Row>
      <Row label="CES non-respondents">{OPTIONS.non_respondent_policy[p.ces.non_respondent_policy]}</Row>
      <Row label="CO not assessed in a component">{OPTIONS.unavailable_component_policy[p.unavailable_component_policy]}</Row>
      <Row label="Excluded from cohort">{p.excluded_eligibility.join(", ").toUpperCase() || "none"}</Row>
      <Row label="Denominator">{OPTIONS.denominator_policy[p.denominator_policy]}</Row>
      <Row label="Target basis">{OPTIONS.target_basis[p.target_basis]}</Row>
      <Row label="Attainment levels">{p.attainment_levels.length ? p.attainment_levels.map((l) => `L${l.level} ≥ ${l.min_percent}%`).join(" · ") : "Not defined"}</Row>
      <Row label="PO method">{OPTIONS.po_method[p.po.method]} · CO value: {OPTIONS.co_value[p.po.co_value]} · levels {p.po.allowed_levels.join("/")} · {p.po.method_approved ? <Badge tone="green">method approved</Badge> : <Badge tone="amber">method not approved (demo)</Badge>}</Row>
    </dl>
  );
}

export function RulesPage() {
  const { hasRole } = useAuth();
  const isAdmin = hasRole("admin");
  const toast = useToast();
  const confirm = useConfirm();
  const configs = useApi<CalcConfig[]>("/configs");
  const defaults = useApi<{ params: CalcParams }>("/configs/defaults");
  const [selected, setSelected] = useState<number | null>(null);
  const [editor, setEditor] = useState<{ base: CalcConfig | null; mode: "new" | "version" | "edit" } | null>(null);
  const list = configs.data ?? [];
  const cur = list.find((c) => c.id === selected) ?? list.find((c) => c.is_default) ?? list[0];

  const action = async (url: string, ok: string) => { try { await api.post(url); toast.success(ok); configs.reload(); } catch (e) { toast.fromError(e); } };

  return (
    <div>
      <PageHeader title="Calculation rules" subtitle="Versioned institutional rules used by the attainment engine. A configuration used by any calculation is frozen; changes create a new version so past runs stay reproducible."
        actions={isAdmin && <Button icon={<CopyPlus className="h-4 w-4" />} onClick={() => setEditor({ base: null, mode: "new" })}>New configuration</Button>} />
      <Alert tone="warning" className="mb-4" title="Institutional approval required">
        The built-in values reproduce the sample workbook (CIE 60 / SEE 30 / CES 10, threshold 50). They are demonstration defaults, not declared institutional rules. Only configurations with status “approved” produce results that are not labelled as demonstration output.
      </Alert>
      {configs.loading ? <Spinner /> : (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card title="Configurations" padded={false}>
            <ul className="divide-y divide-slate-100">
              {list.map((c) => (
                <li key={c.id}>
                  <button type="button" onClick={() => setSelected(c.id)} className={`w-full px-4 py-3 text-left hover:bg-slate-50 ${cur?.id === c.id ? "bg-navy-50/60" : ""}`}>
                    <p className="flex items-center gap-2 text-sm font-medium text-slate-800">{c.name} <span className="text-slate-400">v{c.version}</span>{c.is_default && <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" aria-label="Default" />}</p>
                    <p className="mt-0.5 flex gap-1"><Badge tone={STATUS_TONE[c.status]}>{c.status}</Badge>{c.in_use && <Badge tone="gray">used by runs</Badge>}</p>
                  </button>
                </li>
              ))}
              {!list.length && <li className="p-4 text-sm text-slate-500">No configurations yet: calculations use the built-in sample-workbook defaults (demo).</li>}
            </ul>
          </Card>
          <div className="lg:col-span-2">
            {cur ? (
              <Card title={<span className="flex items-center gap-2">{cur.name} v{cur.version} <Badge tone={STATUS_TONE[cur.status]}>{cur.status}</Badge>{cur.is_default && <Badge tone="amber">default</Badge>}</span>}
                subtitle={cur.approved_at ? `Approved ${fmt.date(cur.approved_at)}` : `Created ${fmt.date(cur.created_at)}`}
                actions={isAdmin && <>
                  {!cur.in_use && cur.status !== "approved" && cur.status !== "archived" && <Button size="sm" variant="secondary" icon={<Pencil className="h-3.5 w-3.5" />} onClick={() => setEditor({ base: cur, mode: "edit" })}>Edit</Button>}
                  <Button size="sm" variant="secondary" icon={<CopyPlus className="h-3.5 w-3.5" />} onClick={() => setEditor({ base: cur, mode: "version" })}>New version</Button>
                  {!cur.is_default && cur.status !== "archived" && <Button size="sm" variant="secondary" icon={<Star className="h-3.5 w-3.5" />} onClick={() => action(`/configs/${cur.id}/default`, "Default configuration set")}>Make default</Button>}
                  {cur.status !== "approved" && cur.status !== "archived" && <Button size="sm" variant="success" icon={<CheckCircle2 className="h-3.5 w-3.5" />} onClick={() => confirm.ask({
                    title: `Approve ${cur.name} v${cur.version}?`, confirmLabel: "Approve",
                    message: "Approve only after the institution/faculty has confirmed every rule shown. Results calculated with an approved configuration are no longer labelled as demonstration output. PO results additionally require the PO method to be marked approved inside the configuration.",
                    onConfirm: () => action(`/configs/${cur.id}/approve`, "Configuration approved") })}>Approve</Button>}
                  {!cur.is_default && cur.status !== "archived" && <Button size="sm" variant="ghost" icon={<Archive className="h-3.5 w-3.5" />} onClick={() => confirm.ask({ title: "Archive configuration?", tone: "danger", confirmLabel: "Archive",
                    message: "Archived configurations cannot be used for new calculations. Existing runs keep their stored snapshot.", onConfirm: () => action(`/configs/${cur.id}/archive`, "Configuration archived") })}>Archive</Button>}
                </>}>
                {cur.notes && <p className="mb-3 rounded-md bg-slate-50 p-3 text-sm text-slate-600">{cur.notes}</p>}
                <ParamsView p={cur.params} />
              </Card>
            ) : defaults.data && <Card title="Built-in defaults (sample workbook, demo)"><ParamsView p={defaults.data.params} /></Card>}
          </div>
        </div>
      )}
      {confirm.dialog}
      {editor && defaults.data && <ConfigEditor base={editor.base} mode={editor.mode} defaults={defaults.data.params} onClose={() => setEditor(null)}
        onSaved={(c) => { configs.reload(); setSelected(c.id); }} />}
    </div>
  );
}

function Sel({ label, value, opts, onChange }: { label: string; value: string; opts: Record<string, string>; onChange: (v: string) => void }) {
  return <SelectInput label={label} value={value} onChange={(e) => onChange(e.target.value)}>{Object.entries(opts).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</SelectInput>;
}

function ConfigEditor({ base, mode, defaults, onClose, onSaved }: { base: CalcConfig | null; mode: "new" | "version" | "edit"; defaults: CalcParams; onClose: () => void; onSaved: (c: CalcConfig) => void }) {
  const toast = useToast();
  const [name, setName] = useState(mode === "new" ? "" : base!.name);
  const [notes, setNotes] = useState(base?.notes ?? "");
  const [status, setStatus] = useState<"draft" | "demo">(base?.status === "demo" ? "demo" : "draft");
  const [p, setP] = useState<CalcParams>(structuredClone(base?.params ?? defaults));
  const [levels, setLevels] = useState(p.attainment_levels.map((l) => `${l.level}:${l.min_percent}`).join(", "));
  const [err, setErr] = useState<ApiErrorInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const sum = Number(p.weights.cie) + Number(p.weights.see) + Number(p.weights.ces);
  const set = <K extends keyof CalcParams>(k: K, v: CalcParams[K]) => setP({ ...p, [k]: v });
  const parsedLevels = levels.trim() ? levels.split(",").map((s) => s.trim().split(":").map(Number)) : [];
  const levelsErr = parsedLevels.some((x) => x.length !== 2 || x.some((n) => isNaN(n))) ? "Format: 1:40, 2:60, 3:70 (level:min %)" : null;
  const excl = new Set(p.excluded_eligibility);
  const save = async () => {
    setBusy(true); setErr(null);
    const params = { ...p, weights: { cie: Number(p.weights.cie), see: Number(p.weights.see), ces: Number(p.weights.ces) }, attainment_levels: parsedLevels.map(([level, min_percent]) => ({ level, min_percent })) };
    try {
      const r = mode === "edit" ? await api.put<CalcConfig>(`/configs/${base!.id}`, { name, params, notes: notes || null, status })
        : await api.post<CalcConfig>("/configs", { name, params, notes: notes || null, status });
      toast.success(mode === "edit" ? "Configuration updated" : `Saved ${r.data.name} v${r.data.version}`); onSaved(r.data); onClose();
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <Modal open onClose={onClose} size="lg" title={mode === "new" ? "New calculation configuration" : mode === "version" ? `New version of ${base!.name}` : `Edit ${base!.name} v${base!.version}`}
      footer={<><Button variant="secondary" onClick={onClose}>Cancel</Button><Button loading={busy} disabled={!name || sum !== 100 || !!levelsErr} onClick={save}>Save</Button></>}>
      {err && <div className="mb-3"><ErrorList message={err.message} errors={err.errors} /></div>}
      <div className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <TextInput label="Name" value={name} disabled={mode !== "new"} onChange={(e) => setName(e.target.value)} />
          <SelectInput label="Status" value={status} onChange={(e) => setStatus(e.target.value as "draft" | "demo")} hint="Approval is a separate, audited action.">
            <option value="draft">Draft</option><option value="demo">Demo</option></SelectInput>
        </div>
        <fieldset className="rounded-md border border-slate-200 p-3">
          <legend className="px-1 text-xs font-semibold uppercase text-slate-500">Component weights (must total 100)</legend>
          <div className="grid grid-cols-3 gap-3">
            {(["cie", "see", "ces"] as const).map((k) => <TextInput key={k} label={k.toUpperCase()} inputMode="decimal" value={String(p.weights[k])}
              onChange={(e) => set("weights", { ...p.weights, [k]: e.target.value as unknown as number })} />)}
          </div>
          {sum !== 100 && <p className="mt-1 text-xs text-red-600">Total is {sum}</p>}
          <TextInput className="mt-3" label="Default student threshold (0–100)" inputMode="decimal" value={String(p.default_student_threshold)} onChange={(e) => set("default_student_threshold", Number(e.target.value))} />
        </fieldset>
        <div className="grid gap-3 sm:grid-cols-2">
          <Sel label="CIE aggregation" value={p.cie.aggregation} opts={OPTIONS.aggregation} onChange={(v) => set("cie", { ...p.cie, aggregation: v })} />
          <Sel label="Questions mapped to several COs" value={p.cie.multi_co_policy} opts={OPTIONS.multi_co_policy} onChange={(v) => set("cie", { ...p.cie, multi_co_policy: v })} />
          <Sel label="CIE absent (AB)" value={p.cie.absent_policy} opts={OPTIONS.absent_policy} onChange={(v) => set("cie", { ...p.cie, absent_policy: v })} />
          <Sel label="CIE blank mark" value={p.cie.missing_mark_policy} opts={OPTIONS.missing_mark_policy} onChange={(v) => set("cie", { ...p.cie, missing_mark_policy: v })} />
          <Sel label="SEE absent" value={p.see.absent_policy} opts={OPTIONS.see_absent} onChange={(v) => set("see", { absent_policy: v })} />
          <Sel label="CES conversion" value={p.ces.normalization} opts={OPTIONS.normalization} onChange={(v) => set("ces", { ...p.ces, normalization: v })} />
          <Sel label="CES non-respondents" value={p.ces.non_respondent_policy} opts={OPTIONS.non_respondent_policy} onChange={(v) => set("ces", { ...p.ces, non_respondent_policy: v })} />
          <Sel label="CO not assessed in a component" value={p.unavailable_component_policy} opts={OPTIONS.unavailable_component_policy} onChange={(v) => set("unavailable_component_policy", v)} />
          <Sel label="Denominator" value={p.denominator_policy} opts={OPTIONS.denominator_policy} onChange={(v) => set("denominator_policy", v)} />
          <Sel label="Target basis" value={p.target_basis} opts={OPTIONS.target_basis} onChange={(v) => set("target_basis", v)} />
        </div>
        <div>
          <p className="label">Excluded from the cohort</p>
          <div className="flex gap-4 text-sm">{["nsar", "nssr", "withdrawn"].map((e) => (
            <label key={e} className="flex items-center gap-1.5"><input type="checkbox" checked={excl.has(e)} onChange={() => { const n = new Set(excl); if (n.has(e)) n.delete(e); else n.add(e); set("excluded_eligibility", [...n]); }} />{e.toUpperCase()}</label>))}
            <label className="flex items-center gap-1.5"><input type="checkbox" checked={p.cie.include_draft_assessments} onChange={(e) => set("cie", { ...p.cie, include_draft_assessments: e.target.checked })} />Use draft assessments</label>
          </div>
        </div>
        <TextInput label="Attainment levels (optional)" placeholder="1:40, 2:60, 3:70" value={levels} error={levelsErr} onChange={(e) => setLevels(e.target.value)} hint="Not present in the sample workbook; define only if approved." />
        <fieldset className="rounded-md border border-slate-200 p-3">
          <legend className="px-1 text-xs font-semibold uppercase text-slate-500">PO attainment</legend>
          <div className="grid gap-3 sm:grid-cols-2">
            <Sel label="Method" value={p.po.method} opts={OPTIONS.po_method} onChange={(v) => set("po", { ...p.po, method: v })} />
            <Sel label="CO value used" value={p.po.co_value} opts={OPTIONS.co_value} onChange={(v) => set("po", { ...p.po, co_value: v })} />
            <TextInput label="Allowed articulation levels" value={p.po.allowed_levels.join(",")} onChange={(e) => set("po", { ...p.po, allowed_levels: e.target.value.split(",").map((x) => Number(x.trim())).filter((x) => !isNaN(x) && x > 0) })} />
            <label className="mt-6 flex items-center gap-2 text-sm"><input type="checkbox" checked={p.po.method_approved} onChange={(e) => set("po", { ...p.po, method_approved: e.target.checked })} />PO method approved by the institution</label>
          </div>
        </fieldset>
        <TextArea label="Notes (source of each rule, approval reference)" rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} />
      </div>
    </Modal>
  );
}
