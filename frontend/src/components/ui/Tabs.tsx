import type { ReactNode } from "react";
import { cx } from "./index";

export interface TabDef { key: string; label: ReactNode; badge?: ReactNode }

export function Tabs({ tabs, active, onChange }: { tabs: TabDef[]; active: string; onChange: (k: string) => void }) {
  return (
    <div className="mb-4 overflow-x-auto border-b border-slate-200" role="tablist">
      <div className="flex min-w-max gap-1">
        {tabs.map((t) => (
          <button key={t.key} role="tab" type="button" aria-selected={active === t.key} onClick={() => onChange(t.key)}
            className={cx("-mb-px inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-sm font-medium transition-colors",
              active === t.key ? "border-navy-600 text-navy-700" : "border-transparent text-slate-500 hover:border-slate-300 hover:text-slate-700")}>
            {t.label}{t.badge}
          </button>
        ))}
      </div>
    </div>
  );
}
