import { Link } from 'react-router-dom';
import { ago } from '../lib/format';

// The open-fault queue as two short lists: what nobody has picked up yet, and what is on a bench.
const BAR = { critical: 'hazard', high: 'hazard-soft', medium: 'bg-saffron/60', low: 'bg-rule-strong' };

function Row({ f, note }) {
  return (
    <li>
      <Link to={`/faults/${f.failure_id}`} className="group flex items-stretch gap-3 py-2.5 rounded-md hover:bg-wash -mx-2 px-2">
        <span className={`w-1 rounded-full shrink-0 ${BAR[f.severity]}`} title={`${f.severity} severity`} aria-label={`${f.severity} severity`} />
        <span className="min-w-0 flex-1">
          <span className="block text-[14px] truncate group-hover:text-signal">{f.equipment_name}</span>
          <span className="block text-[12.5px] text-muted truncate">{note}</span>
        </span>
        <span className="text-[12.5px] text-muted whitespace-nowrap pt-0.5">{ago(f.reported_date)}</span>
      </Link>
    </li>
  );
}

const RANK = { critical: 0, high: 1, medium: 2, low: 3 };

export default function OpenQueue({ items: raw, total }) {
  const items = [...raw].sort((a, b) => RANK[a.severity] - RANK[b.severity] || String(a.reported_date).localeCompare(String(b.reported_date)));
  const waiting = items.filter(f => f.report_status === 'reported');
  const onBench = items.filter(f => f.report_status !== 'reported');
  const groups = [
    ['Waiting for a technician', waiting, f => f.lab_name],
    ['With a technician', onBench, f => `${f.current_technician ?? 'Assigned'}, ${f.lab_name}`],
  ];
  return (
    <div className="panel px-5 py-4 grid sm:grid-cols-2 gap-x-8 gap-y-5">
      {groups.map(([title, list, note]) => (
        <div key={title}>
          <h3 className="text-[13px] text-muted mb-1">{title} <span className="num text-ink font-medium">{list.length}</span></h3>
          {list.length === 0 ? <p className="text-[14px] text-muted py-2.5">None right now.</p> : (
            <ul>{list.slice(0, 4).map(f => <Row key={f.failure_id} f={f} note={note(f)} />)}</ul>
          )}
          {list.length > 4 && (
            <Link to={`/faults?status=${title.startsWith('Waiting') ? 'reported' : 'open'}`} className="inline-block mt-1 text-[13px] text-signal hover:underline">
              {list.length - 4} more
            </Link>
          )}
        </div>
      ))}
      {total > items.length && <p className="sm:col-span-2 text-[12.5px] text-muted">Showing the {items.length} most urgent of {total} open faults.</p>}
    </div>
  );
}
