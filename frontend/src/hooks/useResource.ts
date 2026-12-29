import { useCallback, useEffect, useRef, useState } from "react";
import { type ApiError, toApiError } from "@/services/http";

export interface Resource<T> {
  data: T | undefined;
  error: ApiError | null;
  loading: boolean;
  reload: () => Promise<void>;
  set: (value: T) => void;
}

/** Loads data when the component mounts or `key` changes. A late reply to an old request is ignored. */
export function useResource<T>(load: () => Promise<T>, key: string): Resource<T> {
  const [state, setState] = useState<{ data?: T; error: ApiError | null; loading: boolean }>({
    error: null,
    loading: true,
  });
  const latest = useRef(0);
  const loader = useRef(load);
  loader.current = load;

  const reload = useCallback(async () => {
    const request = ++latest.current;
    setState((current) => ({ ...current, error: null, loading: true }));
    try {
      const data = await loader.current();
      if (request === latest.current) setState({ data, error: null, loading: false });
    } catch (error) {
      if (request === latest.current) {
        setState((current) => ({ ...current, error: toApiError(error), loading: false }));
      }
    }
  }, []);

  const set = useCallback((data: T) => {
    latest.current += 1;
    setState({ data, error: null, loading: false });
  }, []);

  useEffect(() => {
    setState({ error: null, loading: true });
    void reload();
    return () => {
      latest.current += 1;
    };
  }, [key, reload]);

  return { data: state.data, error: state.error, loading: state.loading, reload, set };
}
