import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from './api';

// Small data hook: loads `path`, exposes reload, ignores stale responses.
export function useApi(path, deps = []) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(!!path);
  const seq = useRef(0);

  const load = useCallback(() => {
    if (!path) return Promise.resolve();
    const n = ++seq.current;
    setLoading(true);
    return api(path)
      .then(d => { if (n === seq.current) { setData(d); setError(null); } })
      .catch(e => { if (n === seq.current) setError(e); })
      .finally(() => { if (n === seq.current) setLoading(false); });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, ...deps]);

  useEffect(() => { load(); }, [load]);
  return { data, error, loading, reload: load, setData };
}
