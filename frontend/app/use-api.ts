"use client";

import { useEffect, useState } from "react";
import { api } from "./api-client";

type Remote<T> = { data?: T; error?: unknown; loading: boolean };

export function useApi<T>(path: string | null, refresh: number, token?: string): Remote<T> {
  const key = path === null ? null : `${path}|${refresh}|${token ?? ""}`;
  const [result, setResult] = useState<{ key: string | null; value: Remote<T> }>({ key: null, value: { loading: false } });

  useEffect(() => {
    if (!path) return;
    const controller = new AbortController();
    api<T>(path, { signal: controller.signal, token })
      .then(data => setResult({ key, value: { data, loading: false } }))
      .catch(error => {
        if (!controller.signal.aborted) setResult({ key, value: { error, loading: false } });
      });
    return () => controller.abort();
  }, [path, key, token]);

  return result.key === key ? result.value : { loading: key !== null };
}
