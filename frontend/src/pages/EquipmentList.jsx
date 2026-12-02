import { useNavigate, useSearchParams } from 'react-router-dom';
import { EquipmentStatus, ErrorNote, Loading, PageHead, Pager } from '../components/ui';
import { qs } from '../lib/api';
import { date, inr } from '../lib/format';
import { useApi } from '../lib/useApi';

const WARRANTY = { active: 'In warranty', expiring: 'Expiring soon', expired: 'Expired', none: 'No warranty' };

export default function EquipmentList() {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const f = Object.fromEntries(params);
  const page = Number(f.page || 1);
  const facets = useApi('/api/equipment/facets');
  const list = useApi('/api/equipment' + qs({ ...f, page, size: 25 }));

  const set = (k, v) => {
    const next = new URLSearchParams(params);
    if (v) next.set(k, v); else next.delete(k);
    if (k !== 'page') next.delete('page');
    setParams(next);
  };

  return (
    <div>
      <PageHead title="Equipment" sub="Search the register by name, serial number, model or maker, then narrow it down." />

      <div className="flex flex-wrap gap-2 mb-4">
        <input className="field max-w-xs" placeholder="Search name, serial, model" defaultValue={f.q}
               onKeyDown={e => e.key === 'Enter' && set('q', e.target.value)} onBlur={e => e.target.value !== (f.q ?? '') && set('q', e.target.value)} />
        <select className="field w-auto" value={f.lab_id ?? ''} onChange={e => set('lab_id', e.target.value)} aria-label="Laboratory">
          <option value="">All laboratories</option>
          {facets.data?.labs.map(l => <option key={l.lab_id} value={l.lab_id}>{l.lab_name}</option>)}
        </select>
        <select className="field w-auto" value={f.category ?? ''} onChange={e => set('category', e.target.value)} aria-label="Category">
          <option value="">All categories</option>
          {facets.data?.categories.map(c => <option key={c}>{c}</option>)}
        </select>
        <select className="field w-auto" value={f.model ?? ''} onChange={e => set('model', e.target.value)} aria-label="Model">
          <option value="">All models</option>
          {facets.data?.models.map(m => <option key={m.model_number} value={m.model_number}>{m.manufacturer} {m.model_number}</option>)}
        </select>
        <select className="field w-auto" value={f.status ?? ''} onChange={e => set('status', e.target.value)} aria-label="Status">
          <option value="">Any status</option>
          <option value="working">Working</option><option value="under_repair">Under repair</option>
          <option value="out_of_service">Out of service</option><option value="retired">Retired</option>
        </select>
        <select className="field w-auto" value={f.warranty ?? ''} onChange={e => set('warranty', e.target.value)} aria-label="Warranty">
          <option value="">Any warranty</option>
          {Object.entries(WARRANTY).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <select className="field w-auto" value={f.sort ?? 'name'} onChange={e => set('sort', e.target.value)} aria-label="Sort">
          <option value="name">Sort by name</option><option value="failures">Most failures</option>
          <option value="cost">Highest repair spend</option><option value="last_failure">Most recent fault</option><option value="lab">Laboratory</option>
        </select>
        {params.toString() && <button className="btn-ghost" onClick={() => setParams({})}>Clear</button>}
      </div>

      <ErrorNote error={list.error} onRetry={list.reload} />
      <div className="panel overflow-x-auto">
        {list.loading && !list.data ? <Loading /> : (
          <table className="table-quiet">
            <thead>
              <tr><th>Equipment</th><th>Serial</th><th>Laboratory</th><th>Status</th><th>Warranty</th>
                <th className="text-right">Failures</th><th className="text-right">Repair spend</th><th>Last fault</th></tr>
            </thead>
            <tbody>
              {list.data?.items.map(e => (
                <tr key={e.equipment_id} className="clickable" onClick={() => navigate(`/equipment/${e.equipment_id}`)}>
                  <td><span className="block font-medium">{e.equipment_name}</span><span className="block text-[12.5px] text-muted">{e.manufacturer} {e.model_number}</span></td>
                  <td className="mono text-graphite whitespace-nowrap">{e.serial_number}</td>
                  <td className="text-graphite">{e.lab_name}</td>
                  <td><EquipmentStatus value={e.equipment_status} /></td>
                  <td className={e.warranty_state === 'expiring' ? 'text-warn' : 'text-graphite'}>{WARRANTY[e.warranty_state]}</td>
                  <td className="text-right num">{e.failure_count}{e.open_failures > 0 && <span className="text-fault"> ({e.open_failures} open)</span>}</td>
                  <td className="text-right num">{inr(e.total_repair_cost)}</td>
                  <td className="text-graphite whitespace-nowrap">{date(e.last_failure_date)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        {list.data && <Pager page={page} size={25} total={list.data.total} onPage={p => set('page', p)} />}
      </div>
    </div>
  );
}
