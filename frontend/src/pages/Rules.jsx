import { useState } from 'react';
import TerminalReplay from '../components/reactbits/TerminalReplay';
import { Loading, PageHead, SqlBlock } from '../components/ui';
import { api } from '../lib/api';
import { useApi } from '../lib/useApi';

// Integrity rules, demonstrated: each test sends a statement the schema must refuse,
// inside a transaction that is always rolled back.
export default function Rules() {
  const { data, loading } = useApi('/api/db/integrity');
  const [results, setResults] = useState({});
  const [running, setRunning] = useState(null);

  const run = async id => {
    setRunning(id);
    try {
      const r = await api(`/api/db/integrity/${id}/run`, { method: 'POST' });
      setResults(x => ({ ...x, [id]: r }));
    } finally {
      setRunning(null);
    }
  };
  const [session, setSession] = useState(null);
  const runAll = async () => {
    const out = [];
    for (const t of data) {
      setRunning(t.id);
      try {
        const r = await api(`/api/db/integrity/${t.id}/run`, { method: 'POST' });
        out.push([t, r]);
        setResults(x => ({ ...x, [t.id]: r }));
      } catch { /* shown per test */ }
    }
    setRunning(null);
    setSession(out);
  };

  const script = session && [
    { type: 'command', text: 'START TRANSACTION;' },
    ...session.flatMap(([t, r]) => [
      { type: 'command', text: t.sql.split('\n')[0] + (t.sql.includes('\n') ? ' …' : ';') },
      { type: 'output', lines: [r.blocked ? `[error]ERROR ${r.mysql_code}: ${r.message}[/error]` : `[success]Query OK, ${r.rows_affected} row(s) affected[/success] [muted](cascade, rolled back)[/muted]`] },
    ]),
    { type: 'command', text: 'ROLLBACK;' },
    { type: 'output', lines: ['[success]Query OK, 0 rows affected[/success] [muted]— nothing was saved[/muted]'] },
  ];

  const kinds = data ? [...new Set(data.map(t => t.kind))] : [];
  const tested = Object.keys(results).length;
  const held = Object.values(results).filter(r => r.blocked || data.find(t => t.id === r.id)?.expect_success).length;

  return (
    <div>
      <PageHead title="Rules the database enforces"
        sub="Try to break the data. Each statement below runs for real inside a transaction that is rolled back afterwards, so nothing is saved, and MySQL's own answer is shown.">
        <button className="btn-primary" onClick={runAll} disabled={!!running || !data}>Run every test</button>
      </PageHead>
      {script && (
        <div className="mb-8">
          <TerminalReplay key={session.length + String(Date.now()).slice(0, 8)} script={script} title="mysql: labtrack, integrity session" prompt="mysql>"
            height={340} typingSpeed={140} lineDelay={30} startDelay={100} fontSize={12.5} />
        </div>
      )}
      {tested > 0 && <p className="mb-6 text-[15px]"><span className="font-semibold">{held} of {tested}</span> rules held. Data in the database is unchanged.</p>}
      {loading && <Loading />}
      <div className="space-y-10">
        {kinds.map(kind => (
          <section key={kind}>
            <h2 className="text-[16px] font-semibold mb-3">{kind}</h2>
            <div className="space-y-3">
              {data.filter(t => t.kind === kind).map(t => <Test key={t.id} t={t} r={results[t.id]} busy={running === t.id} onRun={() => run(t.id)} />)}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}

function Test({ t, r, busy, onRun }) {
  const [showSql, setShowSql] = useState(false);
  return (
    <div className="panel p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h3 className="font-medium">{t.title}</h3>
          <p className="mono text-muted mt-0.5">{t.rule}</p>
        </div>
        <div className="flex gap-2">
          <button className="btn-ghost h-8" onClick={() => setShowSql(s => !s)}>{showSql ? 'Hide SQL' : 'Show SQL'}</button>
          <button className="btn-quiet h-8" onClick={onRun} disabled={busy}>{busy ? 'Running…' : r ? 'Run again' : 'Run'}</button>
        </div>
      </div>
      {showSql && <SqlBlock sql={t.sql} className="mt-3" />}
      {r && (
        <div className={`mt-4 rounded-md px-3.5 py-3 text-[14px] ${r.blocked ? 'bg-ok-soft' : t.expect_success ? 'bg-signal-soft' : 'bg-fault-soft'}`} style={{ animation: 'rise-in .2s ease-out' }}>
          {r.blocked ? (
            <>
              <p className="text-ok font-medium">Refused by MySQL</p>
              <p className="mono text-[12.5px] text-[#26313c] mt-1 break-words">ERROR {r.mysql_code}: {r.message}</p>
            </>
          ) : t.expect_success ? (
            <>
              <p className="text-signal font-medium">Allowed, and the delete cascaded (then rolled back)</p>
              <table className="mt-2 text-[13px] num">
                <tbody>
                  {r.cascade?.map(c => (
                    <tr key={c.table}><td className="pr-6 mono">{c.table}</td><td className="pr-3 text-right">{c.before}</td><td className="pr-3 text-muted">to</td><td className="text-right font-medium">{c.after}</td></tr>
                  ))}
                </tbody>
              </table>
            </>
          ) : (
            <p className="text-fault font-medium">The statement was accepted. This rule did not hold.</p>
          )}
        </div>
      )}
    </div>
  );
}
