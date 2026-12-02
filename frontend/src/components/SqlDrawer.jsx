import { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { api, traceStore } from '../lib/api';
import { SqlBlock } from './ui';

// "What SQL ran for this screen?" Every API response carries an X-SQL-Trace id;
// this drawer lists the requests made on the current screen and the exact
// statements MySQL executed for each, with timings and row counts.
export default function SqlDrawer() {
  const [traces, setTraces] = useState(traceStore.get());
  const [open, setOpen] = useState(false);
  const location = useLocation();

  useEffect(() => traceStore.subscribe(t => setTraces([...t])), []);
  useEffect(() => { traceStore.clear(); }, [location.pathname]);

  const count = traces.length;

  return (
    <>
      <button
        onClick={() => setOpen(o => !o)}
        className="fixed bottom-5 right-5 z-40 h-10 pl-3 pr-4 rounded-full bg-petrol text-white text-[13.5px] font-medium shadow-[0_8px_24px_-8px_rgba(8,61,71,.6)] flex items-center gap-2 hover:bg-petrol-deep"
        aria-expanded={open}
      >
        <span className="mono text-[12px] bg-saffron text-ink font-semibold rounded px-1.5 py-0.5">SQL</span>
        {count ? `${count} ${count === 1 ? 'request' : 'requests'} on this screen` : 'No queries yet'}
      </button>
      {open && (
        <aside
          className="fixed top-0 right-0 bottom-0 z-50 w-full max-w-[560px] bg-surface border-l border-rule shadow-[-20px_0_60px_-30px_rgba(22,32,42,.35)] flex flex-col"
          style={{ animation: 'drawer-in .2s ease-out' }}
          aria-label="SQL executed on this screen"
        >
          <div className="flex items-start justify-between px-5 pt-5 pb-3 border-b border-rule">
            <div>
              <h2 className="font-semibold text-[17px]">SQL behind this screen</h2>
              <p className="text-[13px] text-muted mt-0.5">The statements MySQL ran, with their bound values filled in.</p>
            </div>
            <button className="btn-ghost h-8 w-8 px-0" onClick={() => setOpen(false)} aria-label="Close">✕</button>
          </div>
          <div className="flex-1 overflow-auto px-5 py-4 space-y-3">
            {count === 0 && <p className="text-muted text-[14px]">Nothing has run on this screen yet.</p>}
            {traces.map(t => <TraceItem key={t.id} entry={t} />)}
          </div>
        </aside>
      )}
    </>
  );
}

function TraceItem({ entry }) {
  const [detail, setDetail] = useState(null);
  const [expanded, setExpanded] = useState(false);

  useEffect(() => {
    if (expanded && !detail) api(`/api/trace/${entry.id}`, { quiet: true }).then(setDetail).catch(() => setDetail({ statements: [] }));
  }, [expanded, detail, entry.id]);

  return (
    <div className="border border-rule rounded-lg">
      <button className="w-full flex items-center gap-3 px-3.5 py-2.5 text-left hover:bg-wash rounded-lg" onClick={() => setExpanded(e => !e)}>
        <span className={`mono text-[11.5px] px-1.5 py-0.5 rounded ${entry.method === 'GET' ? 'bg-wash text-graphite' : 'bg-signal-soft text-signal'}`}>{entry.method}</span>
        <span className="mono text-[12.5px] truncate flex-1">{entry.path.replace('/api', '')}</span>
        <span className="text-muted text-[12px]">{expanded ? 'Hide' : 'Show'}</span>
      </button>
      {expanded && (
        <div className="px-3.5 pb-3.5 space-y-2.5">
          {!detail && <p className="text-[13px] text-muted">Loading…</p>}
          {detail?.statements?.length === 0 && <p className="text-[13px] text-muted">This trace has expired.</p>}
          {detail?.statements?.map((s, i) => (
            <div key={i}>
              <div className="flex justify-between text-[12px] text-muted mb-1 num">
                <span>Statement {i + 1}</span>
                <span>{s.ms} ms{s.rows !== null && s.rows !== undefined ? `, ${s.rows} ${s.rows === 1 ? 'row' : 'rows'}` : ''}</span>
              </div>
              <SqlBlock sql={s.sql} className="max-h-56" />
            </div>
          ))}
          {detail?.total_ms !== undefined && (
            <p className="text-[12px] text-muted num">{detail.statements.length} statements, {detail.total_ms} ms in MySQL</p>
          )}
        </div>
      )}
    </div>
  );
}
