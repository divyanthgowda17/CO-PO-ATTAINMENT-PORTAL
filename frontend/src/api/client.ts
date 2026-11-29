import axios, { AxiosError } from "axios";

const TOKEN_KEY = "copo.token";

export const tokenStore = {
  get: (): string | null => {
    try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
  },
  set: (t: string) => { try { localStorage.setItem(TOKEN_KEY, t); } catch { /* storage unavailable */ } },
  clear: () => { try { localStorage.removeItem(TOKEN_KEY); } catch { /* storage unavailable */ } },
};

export const api = axios.create({ baseURL: import.meta.env.VITE_API_BASE ?? "/api" });

api.interceptors.request.use((config) => {
  const t = tokenStore.get();
  if (t) config.headers.Authorization = `Bearer ${t}`;
  return config;
});

api.interceptors.response.use(
  (r) => r,
  (err: AxiosError) => {
    if (err.response?.status === 401 && !String(err.config?.url).includes("/auth/login")) {
      tokenStore.clear();
      window.dispatchEvent(new Event("copo:unauthorized"));
    }
    return Promise.reject(err);
  },
);

export interface ApiErrorInfo { message: string; errors: string[]; status?: number }

/** Normalises FastAPI error payloads ({detail: string} or {detail: {message, errors}}) into one shape. */
export function apiError(err: unknown): ApiErrorInfo {
  if (axios.isAxiosError(err)) {
    const status = err.response?.status;
    const detail = (err.response?.data as { detail?: unknown } | undefined)?.detail;
    if (typeof detail === "string") return { message: detail, errors: [], status };
    if (detail && typeof detail === "object" && !Array.isArray(detail)) {
      const d = detail as { message?: string; errors?: unknown[] };
      return { message: d.message ?? "Request failed", errors: (d.errors ?? []).map(formatErrorItem), status };
    }
    if (!err.response) return { message: "Cannot reach the server. Check that the API is running.", errors: [], status };
    return { message: `Request failed (${status})`, errors: [], status };
  }
  return { message: err instanceof Error ? err.message : "Unexpected error", errors: [] };
}

function formatErrorItem(e: unknown): string {
  if (typeof e === "string") return e;
  if (e && typeof e === "object" && "error" in e) {
    const { usn, question, error } = e as { usn?: string; question?: string; error: string };
    return [usn, question ? `Q${question}` : null, error].filter(Boolean).join(" · ");
  }
  return JSON.stringify(e);
}

export async function downloadFile(url: string, fallbackName: string) {
  const res = await api.get(url, { responseType: "blob" });
  const cd = (res.headers["content-disposition"] as string | undefined) ?? "";
  const m = /filename="?([^"]+)"?/.exec(cd);
  const name = m?.[1] ?? fallbackName;
  const href = URL.createObjectURL(res.data as Blob);
  const a = document.createElement("a");
  a.href = href;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(href), 1000);
  return name;
}
