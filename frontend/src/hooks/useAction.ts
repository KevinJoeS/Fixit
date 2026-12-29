import { useCallback, useRef, useState } from "react";
import { type ApiError, toApiError } from "@/services/http";

/** Runs one request at a time and keeps its pending and error state for the interface. */
export function useAction<Args extends unknown[]>(action: (...args: Args) => Promise<void>) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const busy = useRef(false);
  const current = useRef(action);
  current.current = action;

  const run = useCallback(async (...args: Args) => {
    if (busy.current) return;
    busy.current = true;
    setPending(true);
    setError(null);
    try {
      await current.current(...args);
    } catch (failure) {
      setError(toApiError(failure));
    } finally {
      busy.current = false;
      setPending(false);
    }
  }, []);

  return { run, pending, error, clear: useCallback(() => setError(null), []) };
}
