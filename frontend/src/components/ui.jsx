import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { cap } from '../lib/format';
import StaggeredText from './reactbits/StaggeredText';

// ---- status vocabulary (status colors always come with a text label)
const EQUIPMENT = {
  working: ['bg-ok', 'Working'],
  under_repair: ['bg-brand', 'Under repair'],
  out_of_service: ['hazard', 'Out of service'],
  retired: ['bg-retired', 'Retired'],
};
const REPORT = {
  reported: ['bg-saffron', 'Reported'],
  assigned: ['bg-ok', 'Assigned'],
  in_progress: ['bg-signal', 'In progress'],
  resolved: ['bg-brand', 'Resolved'],
  closed: ['bg-retired', 'Closed'],
};
const SEVERITY = {
  low: 'text-muted',
  medium: 'text-graphite',
  high: 'text-warn font-medium',
  critical: 'text-fault font-semibold',
};

export function EquipmentStatus({ value }) {
  const [dot, label] = EQUIPMENT[value] ?? ['bg-retired', cap(value)];
  return <span className="inline-flex items-center gap-1.5 whitespace-nowrap"><i className={`size-2 rounded-full ${dot}`} />{label}</span>;
}

export function ReportStatus({ value }) {
  const [dot, label] = REPORT[value] ?? ['bg-retired', cap(value)];
  return <span className="inline-flex items-center gap-1.5 whitespace-nowrap"><i className={`size-2 rounded-full ${dot}`} />{label}</span>;
}

export function Severity({ value }) {
  return <span className={`whitespace-nowrap ${SEVERITY[value] ?? ''}`}>{cap(value)}</span>;
}

export function PageHead({ title, children, sub }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4 mb-6">
      <div className="min-w-0">
        <StaggeredText key={title} as="h1" text={title} segmentBy="chars" delay={22} duration={0.5} className="text-[30px] font-semibold leading-tight" />
        {sub && <p className="text-graphite mt-1 max-w-[70ch]">{sub}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-2">{children}</div>}
    </div>
  );
}

export function Section({ title, aside, children, className = '' }) {
  return (
    <section className={className}>
      {(title || aside) && (
        <div className="flex items-baseline justify-between gap-3 mb-3">
          <h2 className="text-[16px] font-semibold">{title}</h2>
          {aside && <div className="text-[13px] text-muted">{aside}</div>}
        </div>
      )}
      {children}
    </section>
  );
}

export function Loading({ label = 'Loading' }) {
  return (
    <div className="py-16 flex items-center justify-center gap-3 text-muted text-[14px]" role="status">
      <span className="size-4 rounded-full border-2 border-rule-strong border-t-signal animate-spin" />
      {label}
    </div>
  );
}

export function ErrorNote({ error, onRetry }) {
  if (!error) return null;
  return (
    <div className="rounded-md border border-fault/30 bg-fault-soft text-fault px-3.5 py-2.5 text-[14px] flex items-start gap-3" role="alert">
      <span className="flex-1">{error.message || String(error)}</span>
      {onRetry && <button className="underline underline-offset-2" onClick={onRetry}>Try again</button>}
    </div>
  );
}

export function Empty({ title, children }) {
  return (
    <div className="py-12 text-center">
      <p className="font-medium">{title}</p>
      {children && <div className="text-muted text-[14px] mt-1">{children}</div>}
    </div>
  );
}

export function Pager({ page, size, total, onPage }) {
  const pages = Math.max(1, Math.ceil(total / size));
  if (total <= size) return <p className="text-[13px] text-muted px-3 py-3">{total} {total === 1 ? 'record' : 'records'}</p>;
  return (
    <div className="flex items-center justify-between px-3 py-3 text-[13px] text-muted">
      <span className="num">{(page - 1) * size + 1}–{Math.min(page * size, total)} of {total}</span>
      <div className="flex gap-1">
        <button className="btn-ghost h-8" disabled={page <= 1} onClick={() => onPage(page - 1)}>Previous</button>
        <button className="btn-ghost h-8" disabled={page >= pages} onClick={() => onPage(page + 1)}>Next</button>
      </div>
    </div>
  );
}

export function Modal({ title, onClose, children, width = 520 }) {
  useEffect(() => {
    const onKey = e => e.key === 'Escape' && onClose();
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-start justify-center p-4 pt-[10vh] bg-ink/25" onMouseDown={onClose}>
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className="panel w-full shadow-[0_20px_60px_-20px_rgba(22,32,42,.35)] max-h-[80vh] overflow-auto"
        style={{ maxWidth: width, animation: 'rise-in .18s ease-out' }}
        onMouseDown={e => e.stopPropagation()}
      >
        <div className="flex items-center justify-between px-5 pt-4 pb-2">
          <h2 className="font-semibold text-[17px]">{title}</h2>
          <button className="btn-ghost h-8 w-8 px-0" onClick={onClose} aria-label="Close">✕</button>
        </div>
        <div className="px-5 pb-5">{children}</div>
      </div>
    </div>
  );
}

// ---- toasts
const ToastContext = createContext(() => {});
export const useToast = () => useContext(ToastContext);

export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const push = useCallback((text, tone = 'ok') => {
    const id = Math.random();
    setItems(i => [...i, { id, text, tone }]);
    setTimeout(() => setItems(i => i.filter(t => t.id !== id)), 4200);
  }, []);
  return (
    <ToastContext.Provider value={push}>
      {children}
      <div className="fixed bottom-5 left-1/2 -translate-x-1/2 z-[60] flex flex-col items-center gap-2" aria-live="polite">
        {items.map(t => (
          <div
            key={t.id}
            className={`px-4 py-2.5 rounded-lg text-[14px] shadow-lg ${t.tone === 'error' ? 'bg-fault text-white' : 'bg-ink text-white'}`}
            style={{ animation: 'rise-in .2s ease-out' }}
          >
            {t.text}
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function Field({ label, hint, children }) {
  return (
    <label className="block">
      <span className="label">{label}</span>
      {children}
      {hint && <span className="block text-[12.5px] text-muted mt-1">{hint}</span>}
    </label>
  );
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div className="flex gap-1 border-b border-rule mb-5 overflow-x-auto" role="tablist">
      {tabs.map(([key, label, count]) => (
        <button
          key={key}
          role="tab"
          aria-selected={value === key}
          onClick={() => onChange(key)}
          className={`px-3 h-10 -mb-px border-b-2 text-[14px] whitespace-nowrap transition-colors ${
            value === key ? 'border-ink text-ink font-medium' : 'border-transparent text-muted hover:text-ink'
          }`}
        >
          {label}
          {count !== undefined && <span className="ml-1.5 text-muted num">{count}</span>}
        </button>
      ))}
    </div>
  );
}

export function SqlBlock({ sql, className = '' }) {
  return (
    <pre className={`mono whitespace-pre-wrap break-words bg-wash border border-rule rounded-md px-3 py-2.5 text-[12.5px] leading-relaxed text-[#26313c] overflow-auto ${className}`}>
      {highlight(sql)}
    </pre>
  );
}

const KW = /\b(SELECT|FROM|WHERE|JOIN|LEFT|INNER|ON|GROUP BY|ORDER BY|HAVING|LIMIT|OFFSET|AS|AND|OR|NOT|IN|EXISTS|INSERT INTO|VALUES|UPDATE|SET|DELETE|CALL|WITH|CASE|WHEN|THEN|ELSE|END|DESC|ASC|DISTINCT|OVER|PARTITION BY|IS|NULL|BETWEEN|INTERVAL|ROLLUP|UNION|CREATE|TRIGGER|PROCEDURE|FUNCTION|VIEW|BEFORE|AFTER|FOR EACH ROW|BEGIN|DECLARE|IF|ELSEIF|SIGNAL|SQLSTATE|RETURN|RETURNS|START TRANSACTION|COMMIT|ROLLBACK|CURSOR|LOOP|FETCH|OPEN|CLOSE|LEAVE|OR REPLACE|EXPLAIN|NEW|OLD)\b/g;

export function highlight(sql = '') {
  const parts = [];
  let last = 0;
  const re = new RegExp(`('(?:[^'\\\\]|\\\\.)*')|(--[^\\n]*)|${KW.source}`, 'g');
  let m;
  while ((m = re.exec(sql))) {
    if (m.index > last) parts.push(sql.slice(last, m.index));
    const cls = m[1] ? 'text-[#b8701a]' : m[2] ? 'text-[#9aa3ad] italic' : 'text-[#14835c] font-medium';
    parts.push(<span key={m.index} className={cls}>{m[0]}</span>);
    last = re.lastIndex;
  }
  if (last < sql.length) parts.push(sql.slice(last));
  return parts;
}
