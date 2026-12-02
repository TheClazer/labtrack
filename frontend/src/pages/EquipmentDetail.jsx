import { Link, useNavigate, useParams } from 'react-router-dom';
import Photo from '../components/Photo';
import { EquipmentStatus, ErrorNote, Loading, ReportStatus, Section, useToast } from '../components/ui';
import { api } from '../lib/api';
import { useAuth } from '../lib/auth';
import { cap, date, inr, num } from '../lib/format';
import { useApi } from '../lib/useApi';

export default function EquipmentDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();
  const { data, error, loading, reload } = useApi(`/api/equipment/${id}`);

  if (loading && !data) return <Loading />;
  if (error) return <ErrorNote error={error} onRetry={reload} />;
  const e = data.equipment;
  const r = data.reliability;
  const canManage = user.role === 'admin' || (user.role === 'incharge' && user.managed_lab_ids.includes(e.lab_id));

  const setStatus = async status => {
    if (status === 'retired' && !window.confirm('Retire this equipment? A retired item cannot be returned to service.')) return;
    try {
      await api(`/api/equipment/${id}/status`, { method: 'PATCH', body: { equipment_status: status } });
      toast(`Marked as ${status.replaceAll('_', ' ')}`);
      reload();
    } catch (err) { toast(err.message, 'error'); }
  };

  return (
    <div className="space-y-10">
      <div>
        <Link to="/equipment" className="text-[13px] text-muted hover:text-ink">Equipment</Link>
        <div className="flex flex-wrap items-end justify-between gap-4 mt-1">
          <div>
            <h1 className="text-[28px] font-semibold leading-tight">{e.equipment_name}</h1>
            <p className="text-graphite mt-1">{e.manufacturer} {e.model_number} in {e.lab_name}</p>
          </div>
          <div className="flex gap-2">
            {canManage && e.equipment_status !== 'retired' && (
              <select className="field w-auto" value="" onChange={ev => ev.target.value && setStatus(ev.target.value)} aria-label="Change status">
                <option value="">Change status</option>
                {['working', 'out_of_service', 'retired'].filter(s => s !== e.equipment_status).map(s => <option key={s} value={s}>{cap(s)}</option>)}
              </select>
            )}
            {e.equipment_status !== 'retired' && (
              <button className="btn-signal" onClick={() => navigate(`/report?equipment=${e.equipment_id}`)}>Report a fault</button>
            )}
          </div>
        </div>
      </div>

      <div className="grid md:grid-cols-[1fr_1.4fr] gap-8">
        <dl className="panel p-5 grid grid-cols-2 gap-x-6 gap-y-4 text-[14px] content-start">
          <Item label="Status"><EquipmentStatus value={e.equipment_status} /></Item>
          <Item label="Serial number"><span className="mono">{e.serial_number}</span></Item>
          <Item label="Category">{e.category}</Item>
          <Item label="Department">{e.department}</Item>
          <Item label="Purchased">{date(e.purchase_date)}</Item>
          <Item label="Warranty until">
            <span className={e.warranty_state === 'expiring' ? 'text-warn' : e.warranty_state === 'expired' ? 'text-muted' : ''}>
              {date(e.warranty_expiry)}{e.warranty_state === 'expiring' ? ' (soon)' : e.warranty_state === 'expired' ? ' (expired)' : ''}
            </span>
          </Item>
        </dl>
        <div className="panel p-5">
          <h2 className="text-[13px] text-muted mb-3">Reliability, computed from its history</h2>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-5">
            <Big label="Failures" value={r.failures} />
            <Big label="Mean time between failures" value={r.mtbf_days ? `${num(r.mtbf_days, 0)} d` : '—'} />
            <Big label="Mean time to repair" value={r.mttr_days ? `${num(r.mttr_days)} d` : '—'} />
            <Big label="Total downtime" value={`${r.total_downtime_days} d`} />
          </div>
          <p className="text-[13.5px] text-graphite mt-5">Lifetime repair spend <span className="font-semibold text-ink num">{inr(r.total_cost)}</span>, service charges and spare parts combined.</p>
        </div>
      </div>

      <Section title="Repair history" aside="From the stored procedure sp_equipment_history">
        <div className="panel overflow-x-auto">
          {data.history.length === 0 ? <p className="p-5 text-muted">No faults have been reported for this item.</p> : (
            <table className="table-quiet">
              <thead><tr><th>Fault</th><th>Type</th><th>Status</th><th>Technician</th><th>Repair window</th>
                <th className="text-right">Downtime</th><th>Outcome</th><th className="text-right">Cost</th></tr></thead>
              <tbody>
                {data.history.map((h, i) => (
                  <tr key={`${h.failure_id}-${h.repair_id ?? i}`} className="clickable" onClick={() => navigate(`/faults/${h.failure_id}`)}>
                    <td className="whitespace-nowrap"><span className="mono text-muted">#{h.failure_id}</span> {date(h.reported_date)}</td>
                    <td>{cap(h.failure_type)}</td>
                    <td><ReportStatus value={h.report_status} /></td>
                    <td className="text-graphite">{h.technician ?? '—'}</td>
                    <td className="text-graphite whitespace-nowrap">{h.start_date ? `${date(h.start_date)} to ${h.completion_date ? date(h.completion_date) : 'now'}` : '—'}</td>
                    <td className="text-right num">{h.downtime_days ?? '—'}{h.downtime_days !== null && ' d'}</td>
                    <td className="text-graphite">{h.repair_outcome ? cap(h.repair_outcome) : '—'}</td>
                    <td className="text-right num">{h.repair_id ? inr(Number(h.repair_cost) + Number(h.parts_cost)) : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </Section>

      {data.photos.length > 0 && (
        <Section title="Photos" aside="Stored in MongoDB GridFS">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {data.photos.map(p => <Photo key={p.id} id={p.id} alt={`Fault #${p.failure_id}`} />)}
          </div>
        </Section>
      )}
    </div>
  );
}

function Item({ label, children }) {
  return <div><dt className="text-muted text-[12.5px]">{label}</dt><dd className="mt-0.5">{children}</dd></div>;
}

function Big({ label, value }) {
  return <div><div className="text-[22px] font-semibold num">{value}</div><div className="text-[12.5px] text-muted leading-snug">{label}</div></div>;
}
