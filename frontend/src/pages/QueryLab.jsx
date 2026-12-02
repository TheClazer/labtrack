import { useMemo, useState } from 'react';
import TerminalReplay from '../components/reactbits/TerminalReplay';
import { ErrorNote, Loading, PageHead, SqlBlock } from '../components/ui';
import { api } from '../lib/api';
import { useApi } from '../lib/useApi';

export default function QueryLab() {
  const list = useApi('/api/query-lab');
  const [current, setCurrent] = useState(null);
  const [result, setResult] = useState(null);
  const [plan, setPlan] = useState(null);
  const [error, setError] = useState(null);
  const [replayDone, setReplayDone] = useState(false);
  const [view, setView] = useState('result');

  const run = async q => {
    setCurrent(q);
    setResult(null);
    setPlan(null);
    setError(null);
    setReplayDone(false);
    setView('result');
    try {
      const [r, p] = await Promise.all([
        api(`/api/query-lab/${q.id}/run`, { method: 'POST' }),
        api(`/api/db/explain/${q.id}`, { method: 'POST' }).catch(() => null),
      ]);
      setResult(r);
      setPlan(p?.plan ?? null);
    } catch (e) {
      setError(e);
    }
  };

  // The terminal replays the query as a mysql client session, then prints the real row count and timing.
  const script = useMemo(() => {
    if (!current) return [];
    const lines = current.sql.split('\n').map(l => l.trimEnd());
    const steps = [{ type: 'command', text: lines[0] }];
    if (lines.length > 1) steps.push({ type: 'output', lines: lines.slice(1).map(l => `    -> ${l.trim()}`) });
    if (result) {
      steps.push({ type: 'pause', duration: 250 });
      steps.push({ type: 'output', lines: [`[success]${result.row_count} ${result.row_count === 1 ? 'row' : 'rows'} in set[/success] [muted](${(result.elapsed_ms / 1000).toFixed(3)} sec)[/muted]`] });
    } else if (error) {
      steps.push({ type: 'output', lines: [`[error]ERROR: ${error.message}[/error]`] });
    }
    return steps;
  }, [current, result, error]);

  const groups = useMemo(() => {
    const g = new Map();
    list.data?.forEach(q => {
      const key = q.topic.split(',')[0].trim() || 'Other';
      g.set(q.id, key);
    });
    return g;
  }, [list.data]);

  return (
    <div>
      <PageHead title="Query lab" sub="Twenty prepared queries over the live data, from joins and grouping to window functions, cursors and full-text search. Run one to watch it execute, then read its result and the optimizer's plan." />
      {list.loading && <Loading />}
      <div className="grid lg:grid-cols-[22rem_1fr] gap-8">
        <ol className="space-y-0.5 lg:max-h-[calc(100vh-14rem)] lg:overflow-auto pr-1">
          {list.data?.map(q => (
            <li key={q.id}>
              <button onClick={() => run(q)}
                className={`w-full text-left px-3 py-2.5 rounded-md grid grid-cols-[2rem_1fr] gap-1 ${current?.id === q.id ? 'bg-signal-soft' : 'hover:bg-wash'}`}>
                <span className="mono text-muted pt-0.5">Q{q.id}</span>
                <span>
                  <span className="block text-[14px] leading-snug">{q.title}</span>
                  <span className="block text-[12px] text-muted mt-0.5">{groups.get(q.id)}</span>
                </span>
              </button>
            </li>
          ))}
        </ol>

        <div className="min-w-0 space-y-5">
          {!current ? (
            <div className="panel p-8 text-center text-graphite">Pick a query on the left. It runs read-only against the same database the app uses.</div>
          ) : (
            <>
              <div>
                <h2 className="text-[19px] font-semibold">Q{current.id}. {current.title}</h2>
                <p className="text-[13.5px] text-muted mt-0.5">Concepts: {current.topic}</p>
              </div>
              <TerminalReplay
                key={`${current.id}-${!!result}-${!!error}`}
                script={script}
                title="mysql: labtrack"
                prompt="mysql>"
                height={Math.min(320, 70 + script.reduce((n, s) => n + (s.lines?.length ?? 1), 0) * 22)}
                typingSpeed={90}
                lineDelay={28}
                startDelay={150}
                onComplete={() => setReplayDone(true)}
              />
              <ErrorNote error={error} />
              {result && (
                <div style={{ opacity: replayDone ? 1 : 0.35, transition: 'opacity .3s' }}>
                  <div className="flex gap-1 mb-3" role="tablist">
                    {[['result', `Result (${result.row_count})`], ['plan', 'Query plan'], ['sql', 'SQL']].map(([k, l]) => (
                      <button key={k} role="tab" aria-selected={view === k} onClick={() => setView(k)}
                        className={`px-3 h-8 rounded-md text-[13.5px] ${view === k ? 'bg-ink text-white' : 'text-graphite hover:bg-wash'}`}>{l}</button>
                    ))}
                  </div>
                  {view === 'result' && <ResultTable result={result} />}
                  {view === 'plan' && (plan ? <pre className="mono panel p-4 overflow-auto text-[12px] leading-relaxed whitespace-pre">{plan}</pre> : <p className="text-muted">No plan for this statement.</p>)}
                  {view === 'sql' && <SqlBlock sql={current.sql} />}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function ResultTable({ result }) {
  if (!result.row_count) return <p className="panel p-5 text-muted">The query ran and returned no rows.</p>;
  return (
    <div className="panel overflow-auto max-h-[60vh]">
      <table className="table-quiet text-[13px]">
        <thead className="sticky top-0 bg-surface"><tr>{result.columns.map(c => <th key={c} className="mono">{c}</th>)}</tr></thead>
        <tbody>
          {result.rows.map((r, i) => (
            <tr key={i}>{result.columns.map(c => {
              const v = r[c];
              const numeric = typeof v === 'number' || (typeof v === 'string' && /^-?\d+(\.\d+)?$/.test(v));
              return <td key={c} className={`max-w-[22rem] truncate ${numeric ? 'text-right num' : ''}`} title={String(v ?? '')}>{v === null ? <span className="text-muted">NULL</span> : String(v)}</td>;
            })}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
