import { useNavigate, useSearchParams } from 'react-router-dom';
import { ErrorNote, Loading, PageHead, Pager, ReportStatus, Severity } from '../components/ui';
import { qs } from '../lib/api';
import { ago, cap } from '../lib/format';
import { useApi } from '../lib/useApi';

const TYPES = ['electrical', 'mechanical', 'software', 'display', 'network', 'power_supply', 'calibration', 'overheating', 'physical_damage', 'other'];

export default function Faults() {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const f = Object.fromEntries(params);
  const page = Number(f.page || 1);
  const facets = useApi('/api/equipment/facets');
  const techs = useApi('/api/technicians');
  const vendors = useApi('/api/vendors');
  const list = useApi('/api/failures' + qs({ ...f, mine: f.mine ? 'true' : '', page, size: 25 }));

  const set = (k, v) => {
    const next = new URLSearchParams(params);
    if (v) next.set(k, v); else next.delete(k);
    if (k !== 'page') next.delete('page');
    setParams(next);
  };

  return (
    <div>
      <PageHead title={f.mine ? 'My reports' : 'Faults'} sub="Every reported failure, from the first report to closure.">
        <button className="btn-signal" onClick={() => navigate('/report')}>Report a fault</button>
      </PageHead>

      <div className="flex flex-wrap gap-2 mb-2">
        <input className="field max-w-xs" placeholder="Search description, equipment, #id" defaultValue={f.q}
               onKeyDown={e => e.key === 'Enter' && set('q', e.target.value)} onBlur={e => e.target.value !== (f.q ?? '') && set('q', e.target.value)} />
        <select className="field w-auto" value={f.status ?? ''} onChange={e => set('status', e.target.value)} aria-label="Status">
          <option value="">Any status</option><option value="open">Open (not resolved)</option>
          {['reported', 'assigned', 'in_progress', 'resolved', 'closed'].map(s => <option key={s} value={s}>{cap(s)}</option>)}
        </select>
        <select className="field w-auto" value={f.lab_id ?? ''} onChange={e => set('lab_id', e.target.value)} aria-label="Laboratory">
          <option value="">All laboratories</option>
          {facets.data?.labs.map(l => <option key={l.lab_id} value={l.lab_id}>{l.lab_name}</option>)}
        </select>
        <select className="field w-auto" value={f.failure_type ?? ''} onChange={e => set('failure_type', e.target.value)} aria-label="Failure type">
          <option value="">Any type</option>{TYPES.map(t => <option key={t} value={t}>{cap(t)}</option>)}
        </select>
        <select className="field w-auto" value={f.severity ?? ''} onChange={e => set('severity', e.target.value)} aria-label="Severity">
          <option value="">Any severity</option>{['critical', 'high', 'medium', 'low'].map(s => <option key={s} value={s}>{cap(s)}</option>)}
        </select>
      </div>
      <div className="flex flex-wrap gap-2 mb-4">
        <select className="field w-auto" value={f.category ?? ''} onChange={e => set('category', e.target.value)} aria-label="Category">
          <option value="">All categories</option>{facets.data?.categories.map(c => <option key={c}>{c}</option>)}
        </select>
        <select className="field w-auto" value={f.model ?? ''} onChange={e => set('model', e.target.value)} aria-label="Model">
          <option value="">All models</option>
          {facets.data?.models.map(m => <option key={m.model_number} value={m.model_number}>{m.manufacturer} {m.model_number}</option>)}
        </select>
        <select className="field w-auto" value={f.technician_id ?? ''} onChange={e => set('technician_id', e.target.value)} aria-label="Technician">
          <option value="">Any technician</option>{techs.data?.map(t => <option key={t.technician_id} value={t.technician_id}>{t.name}</option>)}
        </select>
        <select className="field w-auto" value={f.vendor_id ?? ''} onChange={e => set('vendor_id', e.target.value)} aria-label="Vendor">
          <option value="">Any vendor</option>{vendors.data?.map(v => <option key={v.vendor_id} value={v.vendor_id}>{v.vendor_name}</option>)}
        </select>
        <label className="flex items-center gap-2 text-[13.5px] text-graphite">From <input type="date" className="field w-auto" value={f.date_from ?? ''} onChange={e => set('date_from', e.target.value)} /></label>
        <label className="flex items-center gap-2 text-[13.5px] text-graphite">to <input type="date" className="field w-auto" value={f.date_to ?? ''} onChange={e => set('date_to', e.target.value)} /></label>
        {params.toString() && <button className="btn-ghost" onClick={() => setParams({})}>Clear</button>}
      </div>

      <ErrorNote error={list.error} onRetry={list.reload} />
      <div className="panel overflow-x-auto">
        {list.loading && !list.data ? <Loading /> : (
          <table className="table-quiet">
            <thead><tr><th>Fault</th><th>Equipment</th><th>Description</th><th>Type</th><th>Severity</th><th>Status</th><th>With</th></tr></thead>
            <tbody>
              {list.data?.items.map(x => (
                <tr key={x.failure_id} className="clickable" onClick={() => navigate(`/faults/${x.failure_id}`)}>
                  <td className="whitespace-nowrap"><span className="mono text-muted">#{x.failure_id}</span><span className="block text-[12.5px] text-muted">{ago(x.reported_date)}</span></td>
                  <td className="max-w-[14rem]"><span className="block truncate">{x.equipment_name}</span><span className="block text-[12.5px] text-muted truncate">{x.lab_name}</span></td>
                  <td className="max-w-[22rem]"><span className="line-clamp-2 text-graphite">{x.description}</span></td>
                  <td className="whitespace-nowrap">{cap(x.failure_type)}</td>
                  <td><Severity value={x.severity} /></td>
                  <td><ReportStatus value={x.report_status} /></td>
                  <td className="text-graphite whitespace-nowrap">{x.current_technician ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {list.data?.items.length === 0 && <p className="p-5 text-muted">No faults match these filters.</p>}
        {list.data && <Pager page={page} size={25} total={list.data.total} onPage={p => set('page', p)} />}
      </div>
    </div>
  );
}
