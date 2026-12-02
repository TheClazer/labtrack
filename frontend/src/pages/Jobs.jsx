import { useNavigate } from 'react-router-dom';
import { ErrorNote, Loading, PageHead, ReportStatus, Section, Severity } from '../components/ui';
import { useAuth } from '../lib/auth';
import { cap, date, inr } from '../lib/format';
import { useApi } from '../lib/useApi';

export default function Jobs() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const { data, error, loading, reload } = useApi(user.technician_id ? `/api/technicians/${user.technician_id}/jobs` : null);

  if (!user.technician_id) return <PageHead title="My jobs" sub="This account is not linked to a technician record." />;
  if (loading && !data) return <Loading />;
  if (error) return <ErrorNote error={error} onRetry={reload} />;

  const active = data.filter(j => !j.completion_date);
  const done = data.filter(j => j.completion_date);

  return (
    <div className="space-y-10">
      <PageHead title="My jobs" sub={active.length ? `${active.length} repair${active.length > 1 ? 's' : ''} assigned to you.` : 'Nothing is assigned to you right now.'} />
      <Section title="Assigned to me">
        <div className="panel overflow-x-auto">
          <table className="table-quiet">
            <thead><tr><th>Fault</th><th>Equipment</th><th>Type</th><th>Severity</th><th>Status</th><th>Since</th></tr></thead>
            <tbody>
              {active.map(j => (
                <tr key={j.repair_id} className="clickable" onClick={() => navigate(`/faults/${j.failure_id}`)}>
                  <td className="mono text-muted">#{j.failure_id}</td>
                  <td><span className="block">{j.equipment_name}</span><span className="block text-[12.5px] text-muted">{j.lab_name}</span></td>
                  <td>{cap(j.failure_type)}</td>
                  <td><Severity value={j.severity} /></td>
                  <td><ReportStatus value={j.report_status} /></td>
                  <td className="text-graphite">{date(j.start_date)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {active.length === 0 && <p className="p-5 text-muted">All clear.</p>}
        </div>
      </Section>
      <Section title="Finished recently">
        <div className="panel overflow-x-auto">
          <table className="table-quiet">
            <thead><tr><th>Fault</th><th>Equipment</th><th>Outcome</th><th className="text-right">Days</th><th className="text-right">Cost</th><th>Finished</th></tr></thead>
            <tbody>
              {done.slice(0, 20).map(j => (
                <tr key={j.repair_id} className="clickable" onClick={() => navigate(`/faults/${j.failure_id}`)}>
                  <td className="mono text-muted">#{j.failure_id}</td>
                  <td>{j.equipment_name}</td>
                  <td>{cap(j.repair_outcome)}</td>
                  <td className="text-right num">{j.downtime_days}</td>
                  <td className="text-right num">{inr(j.total_cost)}</td>
                  <td className="text-graphite">{date(j.completion_date)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
    </div>
  );
}
