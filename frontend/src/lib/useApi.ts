import { useCallback, useEffect, useRef, useState } from "react";
import { api, apiError, type ApiErrorInfo } from "@/api/client";

/** GET a resource; re-fetches when `url` changes. Pass null to skip. */
export function useApi<T>(url: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiErrorInfo | null>(null);
  const [loading, setLoading] = useState<boolean>(!!url);
  const seq = useRef(0);

  const load = useCallback(async () => {
    if (!url) { setLoading(false); return; }
    const my = ++seq.current;
    setLoading(true);
    setError(null);
    try {
      const r = await api.get<T>(url);
      if (my === seq.current) setData(r.data);
    } catch (e) {
      if (my === seq.current) setError(apiError(e));
    } finally {
      if (my === seq.current) setLoading(false);
    }
  }, [url]);

  useEffect(() => { void load(); }, [load]);
  return { data, error, loading, reload: load, setData };
}
