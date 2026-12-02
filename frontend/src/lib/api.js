// Fetch wrapper: adds the token, surfaces API errors, and records the
// X-SQL-Trace id of every response so the SQL drawer can show what ran.
const listeners = new Set();
let traces = [];

export const traceStore = {
  get: () => traces,
  clear() { traces = []; listeners.forEach(l => l(traces)); },
  subscribe(fn) { listeners.add(fn); return () => listeners.delete(fn); },
  push(entry) {
    traces = [entry, ...traces.filter(t => t.id !== entry.id)].slice(0, 30);
    listeners.forEach(l => l(traces));
  },
};

export class ApiError extends Error {
  constructor(status, detail, extra = {}) {
    super(typeof detail === 'string' ? detail : 'Request failed');
    this.status = status;
    this.detail = detail;
    Object.assign(this, extra);
  }
}

export const token = {
  get: () => localStorage.getItem('labtrack.token'),
  set: t => (t ? localStorage.setItem('labtrack.token', t) : localStorage.removeItem('labtrack.token')),
};

function friendly(detail) {
  if (Array.isArray(detail)) {
    return detail.map(d => `${d.loc?.slice(-1)[0] ?? 'field'}: ${d.msg}`).join('; ');
  }
  return detail;
}

export async function api(path, { method = 'GET', body, form, quiet } = {}) {
  const headers = {};
  const t = token.get();
  if (t) headers.Authorization = `Bearer ${t}`;
  let payload;
  if (form) payload = form;
  else if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }
  const res = await fetch(path, { method, headers, body: payload });
  const traceId = res.headers.get('X-SQL-Trace');
  if (traceId && !quiet) traceStore.push({ id: traceId, method, path, status: res.status, at: Date.now() });
  if (res.status === 401 && t) {
    token.set(null);
    window.dispatchEvent(new Event('labtrack:signed-out'));
  }
  const isJson = res.headers.get('content-type')?.includes('application/json');
  const data = isJson ? await res.json() : res;
  if (!res.ok) throw new ApiError(res.status, friendly(data?.detail) ?? res.statusText, data || {});
  return data;
}

export const qs = params =>
  '?' + new URLSearchParams(Object.entries(params).filter(([, v]) => v !== '' && v !== null && v !== undefined && v !== false)).toString();
