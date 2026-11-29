import { CheckCircle2, Info, X, XCircle } from "lucide-react";
import type { ReactNode } from "react";
import { createContext, useCallback, useContext, useMemo, useState } from "react";
import { apiError } from "@/api/client";

type Kind = "success" | "error" | "info";
interface ToastItem { id: number; kind: Kind; title: string; body?: string }
interface ToastApi { success: (t: string, b?: string) => void; error: (t: string, b?: string) => void; info: (t: string, b?: string) => void; fromError: (e: unknown, fallback?: string) => void }

const Ctx = createContext<ToastApi | null>(null);
let nextId = 1;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const remove = useCallback((id: number) => setItems((x) => x.filter((t) => t.id !== id)), []);
  const push = useCallback((kind: Kind, title: string, body?: string) => {
    const id = nextId++;
    setItems((x) => [...x.slice(-3), { id, kind, title, body }]);
    setTimeout(() => remove(id), kind === "error" ? 8000 : 4000);
  }, [remove]);
  const api = useMemo<ToastApi>(() => ({
    success: (t, b) => push("success", t, b), error: (t, b) => push("error", t, b), info: (t, b) => push("info", t, b),
    fromError: (e, fallback) => {
      const info = apiError(e);
      push("error", info.message || fallback || "Something went wrong", info.errors.slice(0, 3).join(" · ") || undefined);
    },
  }), [push]);
  const icon = { success: <CheckCircle2 className="h-4 w-4 text-emerald-600" />, error: <XCircle className="h-4 w-4 text-red-600" />, info: <Info className="h-4 w-4 text-navy-600" /> };
  return (
    <Ctx.Provider value={api}>
      {children}
      <div aria-live="polite" className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-80 flex-col gap-2">
        {items.map((t) => (
          <div key={t.id} role={t.kind === "error" ? "alert" : "status"} className="pointer-events-auto flex gap-2 rounded-md border border-slate-200 bg-white p-3 shadow-lg">
            <div className="mt-0.5">{icon[t.kind]}</div>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium text-slate-800">{t.title}</p>
              {t.body && <p className="mt-0.5 break-words text-xs text-slate-500">{t.body}</p>}
            </div>
            <button type="button" onClick={() => remove(t.id)} className="text-slate-400 hover:text-slate-600" aria-label="Dismiss notification"><X className="h-4 w-4" /></button>
          </div>
        ))}
      </div>
    </Ctx.Provider>
  );
}

export function useToast(): ToastApi {
  const c = useContext(Ctx);
  if (!c) throw new Error("useToast must be used inside ToastProvider");
  return c;
}
