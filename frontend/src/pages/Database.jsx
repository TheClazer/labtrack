import { useState } from 'react';
import ErDiagram from '../components/ErDiagram';
import StaggeredText from '../components/reactbits/StaggeredText';
import { ErrorNote, Loading, Pager, Section, SqlBlock, Tabs } from '../components/ui';
import { cap, dateTime } from '../lib/format';
import { useApi } from '../lib/useApi';

export default function Database() {
  const { data, error, loading, reload } = useApi('/api/db/schema');
  const [tab, setTab] = useState('schema');
  const [selected, setSelected] = useState('Failure_Reports');

  if (loading && !data) return <Loading label="Reading information_schema" />;
  if (error) return <ErrorNote error={error} onRetry={reload} />;

  const totalRows = data.tables.reduce((n, t) => n + t.rows, 0);
  const table = data.tables.find(t => t.name === selected);

  return (
    <div>
      <div className="mb-6">
        <StaggeredText as="h1" text="The database, as it is right now." className="text-[28px] font-semibold leading-tight" delay={55} />
        <p className="text-graphite mt-1 max-w-[75ch]">
          Read live from MySQL {data.version.split('-')[0]}'s information_schema: {data.tables.length} tables holding {totalRows.toLocaleString('en-IN')} rows,
          {' '}{data.views.length} views, {data.triggers.length} triggers and {data.routines.length} stored routines, plus the MongoDB document store.
        </p>
      </div>

      <Tabs value={tab} onChange={setTab} tabs={[
        ['schema', 'Schema'], ['data', 'Browse data'], ['triggers', 'Triggers', data.triggers.length],
        ['routines', 'Procedures and functions', data.routines.length], ['views', 'Views', data.views.length],
        ['mongo', 'MongoDB'], ['activity', 'Trigger log'],
      ]} />

      {tab === 'schema' && (
        <div className="space-y-6">
          <div className="panel p-3 overflow-x-auto">
            <div className="min-w-[860px]"><ErDiagram tables={data.tables} selected={selected} onSelect={setSelected} /></div>
          </div>
          <p className="text-[13px] text-muted -mt-3">Select a table to see its constraints. Lines run from each foreign key to the key it references; the forked end is the many side.</p>
          {table && <TableCard table={table} onBrowse={() => setTab('data')} />}
          <Section title="Relationships from the ER model">
            <div className="panel overflow-x-auto">
              <table className="table-quiet">
                <thead><tr><th>Relationship</th><th>Between</th><th>Cardinality</th><th>Mapped as</th></tr></thead>
                <tbody>
                  {data.relationships.map(r => (
                    <tr key={r.name}>
                      <td className="font-medium">{cap(r.name.toLowerCase())}</td>
                      <td className="text-graphite">{r.from} and {r.to}</td>
                      <td className="num">{r.card}</td>
                      <td className="mono text-graphite">{r.card === 'M : N' ? `junction table ${r.fk}` : `foreign key ${r.fk}`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Section>
        </div>
      )}

      {tab === 'data' && <Browser tables={data.tables} views={data.views} initial={selected} />}
      {tab === 'triggers' && <ObjectList items={data.triggers} meta={t => `${t.timing} ${t.event} on ${cap(t.table)}`} />}
      {tab === 'routines' && <ObjectList items={data.routines} meta={r => (r.kind === 'function' ? `Function returning ${r.returns}` : 'Stored procedure')} />}
      {tab === 'views' && <ObjectList items={data.views} meta={() => 'View'} />}
      {tab === 'mongo' && <Mongo />}
      {tab === 'activity' && <Activity />}
    </div>
  );
}

function TableCard({ table, onBrowse }) {
  return (
    <div className="panel p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-3">
        <h2 className="text-[19px] font-semibold">{table.name}</h2>
        <button className="btn-quiet h-8" onClick={onBrowse}>Browse {table.rows} rows</button>
      </div>
      {table.normal_form && <p className="text-graphite text-[14px] mt-1 max-w-[80ch]"><span className="font-medium text-ink">3NF: </span>{table.normal_form}</p>}
      <div className="grid lg:grid-cols-[1.3fr_1fr] gap-6 mt-5">
        <table className="table-quiet">
          <thead><tr><th>Column</th><th>Type</th><th>Null</th><th>Key</th></tr></thead>
          <tbody>
            {table.columns.map(c => (
              <tr key={c.name}>
                <td className="mono">{c.pk ? <u>{c.name}</u> : c.name}</td>
                <td className="mono text-graphite">{c.type}{c.extra ? ` ${c.extra.toLowerCase()}` : ''}</td>
                <td className="text-graphite">{c.nullable ? 'yes' : 'no'}</td>
                <td className="text-[13px]">{[c.pk && 'Primary', c.unique && 'Unique', c.references && `References ${c.references}`].filter(Boolean).join(', ')}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="space-y-5 text-[14px]">
          {table.foreign_keys.length > 0 && (
            <Group title="Foreign keys">
              {table.foreign_keys.map(f => (
                <li key={f.constraint_name}><span className="mono">{f.constraint_name}</span>
                  <span className="block text-[13px] text-graphite">{f.column_name} references {f.referenced_table_name}.{f.referenced_column_name}; on delete {f.delete_rule.toLowerCase()}, on update {f.update_rule.toLowerCase()}</span></li>
              ))}
            </Group>
          )}
          {table.checks.length > 0 && (
            <Group title="Check constraints">
              {table.checks.map(c => <li key={c.name}><span className="mono">{c.name}</span><SqlBlock sql={c.clause} className="mt-1" /></li>)}
            </Group>
          )}
          <Group title="Indexes">
            {table.indexes.map(i => (
              <li key={i.index_name} className="flex justify-between gap-3">
                <span className="mono">{i.index_name}</span>
                <span className="text-[13px] text-graphite text-right">{i.columns.replaceAll(',', ', ')}{i.non_unique ? '' : ', unique'}{i.index_type === 'FULLTEXT' ? ', full-text' : ''}</span>
              </li>
            ))}
          </Group>
        </div>
      </div>
    </div>
  );
}

function Group({ title, children }) {
  return <div><h3 className="text-[13px] text-muted font-medium mb-1.5">{title}</h3><ul className="space-y-2">{children}</ul></div>;
}

function Browser({ tables, views, initial }) {
  const [name, setName] = useState(initial);
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState(null);
  const [desc, setDesc] = useState(false);
  const q = new URLSearchParams({ page, size: 25, ...(sort ? { sort, desc } : {}) });
  const { data, error, loading } = useApi(`/api/db/relations/${name}?${q}`);

  const pick = n => { setName(n); setPage(1); setSort(null); };
  return (
    <div className="grid lg:grid-cols-[13rem_1fr] gap-6">
      <nav className="text-[14px] space-y-4" aria-label="Tables and views">
        <div>
          <p className="text-[12.5px] text-muted mb-1">Tables</p>
          {tables.map(t => (
            <button key={t.name} onClick={() => pick(t.name)}
              className={`w-full flex justify-between px-2 py-1.5 rounded ${name === t.name ? 'bg-wash font-medium' : 'hover:bg-wash text-graphite'}`}>
              <span className="truncate">{t.name}</span><span className="num text-muted text-[12.5px]">{t.rows}</span>
            </button>
          ))}
        </div>
        <div>
          <p className="text-[12.5px] text-muted mb-1">Views</p>
          {views.map(v => (
            <button key={v.name} onClick={() => pick(v.name)}
              className={`w-full text-left px-2 py-1.5 rounded mono text-[12.5px] ${name === v.name ? 'bg-wash font-medium' : 'hover:bg-wash text-graphite'}`}>{v.name}</button>
          ))}
        </div>
      </nav>
      <div className="min-w-0">
        <ErrorNote error={error} />
        <div className="panel overflow-x-auto">
          {loading && !data ? <Loading /> : data && (
            <>
              <table className="table-quiet text-[13px]">
                <thead>
                  <tr>{data.columns.map(c => (
                    <th key={c}>
                      <button className="mono hover:text-ink" onClick={() => { setDesc(sort === c ? !desc : false); setSort(c); setPage(1); }}>
                        {c}{sort === c ? (desc ? ' ↓' : ' ↑') : ''}
                      </button>
                    </th>
                  ))}</tr>
                </thead>
                <tbody>
                  {data.rows.map((r, i) => (
                    <tr key={i}>{data.columns.map(c => <td key={c} className="mono text-[12px] max-w-[18rem] truncate" title={String(r[c] ?? 'NULL')}>{r[c] === null ? <span className="text-muted">NULL</span> : String(r[c])}</td>)}</tr>
                  ))}
                </tbody>
              </table>
              <Pager page={page} size={25} total={data.total} onPage={setPage} />
            </>
          )}
        </div>
        {data?.hidden?.length > 0 && <p className="text-[12.5px] text-muted mt-2">Not shown: {data.hidden.join(', ')} (bcrypt hashes).</p>}
      </div>
    </div>
  );
}

function ObjectList({ items, meta }) {
  const [open, setOpen] = useState(items[0]?.name);
  return (
    <div className="grid lg:grid-cols-[16rem_1fr] gap-6">
      <ul className="text-[14px]">
        {items.map(o => (
          <li key={o.name}>
            <button onClick={() => setOpen(o.name)} className={`w-full text-left px-2.5 py-2 rounded ${open === o.name ? 'bg-wash' : 'hover:bg-wash'}`}>
              <span className="mono block text-[12.5px]">{o.name}</span>
              <span className="block text-[12px] text-muted">{meta(o)}</span>
            </button>
          </li>
        ))}
      </ul>
      {items.filter(o => o.name === open).map(o => (
        <div key={o.name} className="min-w-0">
          <h2 className="mono text-[15px] font-medium">{o.name}</h2>
          <p className="text-graphite text-[14px] mt-1 mb-3 max-w-[75ch]">{o.comment || meta(o)}</p>
          <SqlBlock sql={o.sql ?? '-- definition not available'} />
        </div>
      ))}
    </div>
  );
}

function Mongo() {
  const { data, loading } = useApi('/api/db/mongo');
  if (loading && !data) return <Loading />;
  if (!data?.available) return <p className="text-muted">MongoDB is not reachable right now. The relational side keeps working.</p>;
  return (
    <div className="space-y-6">
      <p className="text-graphite max-w-[75ch]">
        Free-form content lives in MongoDB database <span className="mono">{data.database}</span>. Each document carries the MySQL keys
        {' '}<span className="mono">failure_id</span> and <span className="mono">equipment_id</span>, which is how the backend joins the two stores.
      </p>
      {data.collections.map(c => (
        <div key={c.name} className="panel p-5">
          <div className="flex flex-wrap items-baseline justify-between gap-3">
            <h2 className="mono text-[15px] font-medium">{c.name}</h2>
            <span className="text-[13px] text-muted num">{c.count.toLocaleString('en-IN')} documents</span>
          </div>
          <p className="text-[13px] text-graphite mt-1">
            Linked to MySQL through {c.links_by.join(', ') || '—'}. Indexes: {c.indexes.map(i => i.keys.join('+')).join(', ')}.
          </p>
          {c.sample && <pre className="mono mt-3 bg-wash border border-rule rounded-md p-3 overflow-auto max-h-72 text-[12px] leading-relaxed">{JSON.stringify(c.sample, null, 2)}</pre>}
        </div>
      ))}
    </div>
  );
}

const ACTION = { reported: 'Reported', assigned: 'Assigned', status_changed: 'Status changed', repair_completed: 'Repair finished', closed: 'Closed', severity_changed: 'Severity changed' };

function Activity() {
  const { data, loading } = useApi('/api/db/activity?limit=60');
  if (loading && !data) return <Loading />;
  return (
    <div>
      <p className="text-graphite mb-4 max-w-[75ch]">
        Rows in <span className="mono">Failure_Audit</span>, newest first. The application never writes this table: every row comes from a trigger on
        {' '}<span className="mono">Failure_Reports</span> or <span className="mono">Repairs</span>, which reads the acting user from the session variable <span className="mono">@app_user_id</span>.
      </p>
      <div className="panel overflow-x-auto">
        <table className="table-quiet">
          <thead><tr><th>When</th><th>Fault</th><th>Action</th><th>Change</th><th>By</th><th>Remarks</th></tr></thead>
          <tbody>
            {data.map(a => (
              <tr key={a.audit_id}>
                <td className="whitespace-nowrap text-graphite">{dateTime(a.performed_at)}</td>
                <td><span className="mono text-muted">#{a.failure_id}</span> <span className="text-[13px]">{a.equipment_name}</span></td>
                <td>{ACTION[a.action]}</td>
                <td className="text-graphite whitespace-nowrap">{a.old_value && a.action !== 'reported' ? `${cap(a.old_value)} to ${cap(a.new_value)}` : cap(a.new_value)}</td>
                <td className="whitespace-nowrap">{a.performed_by ?? 'System'}</td>
                <td className="text-[13px] text-graphite max-w-[22rem]">{a.remarks}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
