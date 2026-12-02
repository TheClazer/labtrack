import { Link, useNavigate } from 'react-router-dom';
import BenchStrip from '../components/BenchStrip';
import GradientASCII from '../components/reactbits/GradientASCII';
import { CostTrend, FailureTrend, HBars } from '../components/Charts';
import { ErrorNote, Loading, ReportStatus, Section, Severity } from '../components/ui';
import { useAuth } from '../lib/auth';
import { ago, cap, date, inr, num, SERIES } from '../lib/format';
import { useApi } from '../lib/useApi';

export default function Overview() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const summary = useApi('/api/analytics/summary');
  const labs = useApi('/api/labs');
  const equipment = useApi('/api/equipment?size=200&sort=lab');
  const alerts = useApi('/api/alerts');
  const open = useApi('/api/failures?status=open&size=8');

  if (summary.loading && !summary.data) return <Loading label="Reading the registers" />;
  if (summary.error) return <ErrorNote error={summary.error} onRetry={summary.reload} />;

  const s = summary.data;
  const h = s.headline;
  const inService = labs.data?.reduce((n, l) => n + (l.total_equipment - l.retired), 0) ?? 0;
  const working = labs.data?.reduce((n, l) => n + Number(l.working), 0) ?? 0;
  const waiting = open.data?.items.filter(f => f.report_status === 'reported').length ?? 0;
  const attention = (alerts.data?.stale.length ?? 0) + (alerts.data?.warranty.length ?? 0) + (alerts.data?.repeat.length ?? 0);

  return (
    <div className="space-y-12">
      <header className="relative overflow-hidden rounded-[14px] bg-petrol text-white px-7 pt-8 pb-6 -mt-2 min-h-[300px] flex flex-col justify-end">
        <GradientASCII
          className="!absolute inset-0"
          style={{ maskImage: 'linear-gradient(to right, transparent 8%, black 62%)', WebkitMaskImage: 'linear-gradient(to right, transparent 8%, black 62%)' }}
          colors={['#0b4f5c', '#1f7f8c', '#e8952a', '#ffe2b0']}
          shape="horizon"
          characters=" .:-=+*x#%@"
          cellSize={15}
          density={0.75}
          glow={0.35}
          flicker={0.18}
          gradientOpacity={0.75}
          fontFamily='"Geist Mono Variable", ui-monospace, monospace'
        />
        <div className="absolute inset-x-0 top-0 h-1.5 hazard z-10" aria-hidden="true" />
        <div className="relative z-10 pointer-events-none [&_a]:pointer-events-auto">
        <p className="text-white/60 text-[14px]">{new Date().toLocaleDateString('en-IN', { weekday: 'long', day: 'numeric', month: 'long' })}</p>
        <h1 className="text-[30px] leading-tight font-semibold mt-1 max-w-[34ch]">
          {working} of {inService} instruments are working.{' '}
          <span className="text-white/70 font-normal">
            <span className="text-saffron font-semibold">{h.open_failures} faults</span> are open{waiting ? `, ${waiting} waiting for a technician` : ''}.
          </span>
        </h1>
        <dl className="mt-6 pt-5 border-t border-white/15 flex flex-wrap gap-x-10 gap-y-3 text-[14px] [&_dt]:text-white/60">
          <Metric label="Mean time between failures" value={h.mtbf_days ? `${num(h.mtbf_days, 0)} days` : '—'} />
          <Metric label="Mean time to repair" value={h.mttr_days ? `${num(h.mttr_days)} days` : '—'} />
          <Metric label="Repair spend, last 12 months" value={inr(h.repair_spend_12m)} />
          <Metric label="Failures, last 12 months" value={h.failures_12m} />
        </dl>
        </div>
      </header>

      <Section title="Labs at a glance" aside="Each mark is one instrument. Select one to open it.">
        <div className="panel px-5 py-2">
          {labs.data && equipment.data ? <BenchStrip labs={labs.data} equipment={equipment.data.items} /> : <Loading />}
        </div>
      </Section>

      <div className="grid lg:grid-cols-[1.35fr_1fr] gap-8">
        <Section title="Open faults" aside={<Link className="text-signal hover:underline" to="/faults?status=open">All open faults</Link>}>
          <div className="panel overflow-hidden">
            <table className="table-quiet">
              <thead><tr><th>Fault</th><th>Equipment</th><th>Severity</th><th>Status</th></tr></thead>
              <tbody>
                {open.data?.items.map(f => (
                  <tr key={f.failure_id} className="clickable" onClick={() => navigate(`/faults/${f.failure_id}`)}>
                    <td className="whitespace-nowrap"><span className="mono text-muted">#{f.failure_id}</span> <span className="text-muted text-[13px]">{ago(f.reported_date)}</span></td>
                    <td className="max-w-[16rem]"><span className="block truncate">{f.equipment_name}</span><span className="block text-[12.5px] text-muted truncate">{f.lab_name}</span></td>
                    <td><Severity value={f.severity} /></td>
                    <td><ReportStatus value={f.report_status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>

        <Section title="Needs attention" aside={attention ? `${attention} items` : null}>
          {alerts.data && <Attention alerts={alerts.data} />}
        </Section>
      </div>

      <div className="grid lg:grid-cols-2 gap-8">
        <Section title="Failures per month, by type" aside="Last 24 months">
          <div className="panel p-4"><FailureTrend trend={s.failure_trend} /></div>
        </Section>
        <Section title="Repair spend per month" aside="Service charges and spare parts">
          <div className="panel p-4"><CostTrend data={s.cost_trend} /></div>
        </Section>
      </div>

      <div className="grid lg:grid-cols-3 gap-8">
        <Section title="Mean time to repair by lab" aside="days">
          <div className="panel p-5">
            <HBars rows={[...s.by_lab].sort((a, b) => (b.mttr_days ?? 0) - (a.mttr_days ?? 0))} labelKey="lab_name" valueKey="mttr_days" format={v => num(v)} />
          </div>
        </Section>
        <Section title="Least reliable models" aside="failures per unit">
          <div className="panel p-5">
            <HBars rows={s.by_model.slice(0, 7).map(m => ({ ...m, label: `${m.manufacturer} ${m.model_number}` }))} labelKey="label" valueKey="failures_per_unit" format={v => num(v, 2)} color={SERIES[2]} />
          </div>
        </Section>
        <Section title="Most-failed components" aside="from NLP tags">
          <div className="panel p-5">
            {s.top_components.length ? (
              <HBars rows={s.top_components.map(c => ({ ...c, component: cap(c.component) }))} labelKey="component" valueKey="count" color={SERIES[1]} />
            ) : <p className="text-muted text-[14px]">MongoDB is offline, so NLP tags are unavailable.</p>}
          </div>
        </Section>
      </div>

      <Section title="Failing more often" aside="Gap between failures is shrinking, or the unit has a long fault history">
        <div className="panel overflow-x-auto">
          <table className="table-quiet">
            <thead><tr><th>Equipment</th><th>Lab</th><th className="text-right">Failures</th><th className="text-right">MTBF</th><th className="text-right">Last gap</th><th className="text-right">Spent</th><th>Suggestion</th></tr></thead>
            <tbody>
              {s.watchlist.map(w => (
                <tr key={w.equipment_id} className="clickable" onClick={() => navigate(`/equipment/${w.equipment_id}`)}>
                  <td><span className="block">{w.equipment_name}</span><span className="block text-[12.5px] text-muted">{w.reasons.join('; ')}</span></td>
                  <td className="text-graphite">{w.lab_name}</td>
                  <td className="text-right num">{w.failures}</td>
                  <td className="text-right num">{num(w.mtbf_days, 0)} d</td>
                  <td className="text-right num">{w.latest_gap_days} d</td>
                  <td className="text-right num">{inr(w.repair_spend)}</td>
                  <td>{w.recommendation === 'replace'
                    ? <span className="text-fault font-medium">Replace</span>
                    : <span className="text-warn">Preventive maintenance</span>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
      <p className="text-[12.5px] text-muted">Signed in as {user.name}, {cap(user.role)}.</p>
    </div>
  );
}

function Metric({ label, value }) {
  return (
    <div>
      <dt className="text-muted text-[13px]">{label}</dt>
      <dd className="text-[19px] font-semibold num mt-0.5">{value}</dd>
    </div>
  );
}

function Attention({ alerts }) {
  const groups = [
    ['Waiting too long', alerts.stale.slice(0, 4).map(a => ({
      key: `s${a.failure_id}`, to: `/faults/${a.failure_id}`, title: `#${a.failure_id} ${a.equipment_name}`,
      note: `${cap(a.report_status)} ${a.age_days} days ago, ${a.severity} severity`,
    }))],
    ['Repeated failures', alerts.repeat.slice(0, 4).map(a => ({
      key: `r${a.equipment_id}`, to: `/equipment/${a.equipment_id}`, title: a.equipment_name,
      note: `${a.failures_365d} failures in a year${a.recurring_type ? `, ${a.recurring_type.replaceAll('_', ' ')} keeps recurring` : ''}, ${a.lab_name}`,
    }))],
    ['Warranty', alerts.warranty.slice(0, 4).map(a => ({
      key: `w${a.equipment_id}`, to: `/equipment/${a.equipment_id}`, title: a.equipment_name,
      note: a.alert_type === 'expiring' ? `Expires ${date(a.warranty_expiry)} (${a.days_left} days)` : `Expired ${date(a.warranty_expiry)} with an open fault`,
    }))],
  ].filter(([, items]) => items.length);

  if (!groups.length) return <div className="panel p-5 text-muted">Nothing needs attention right now.</div>;
  return (
    <div className="panel divide-y divide-rule">
      {groups.map(([title, items]) => (
        <div key={title} className="px-5 py-4">
          <h3 className="text-[13px] font-medium text-muted mb-2">{title}</h3>
          <ul className="space-y-2">
            {items.map(i => (
              <li key={i.key}>
                <Link to={i.to} className="block group">
                  <span className="text-[14px] group-hover:text-signal">{i.title}</span>
                  <span className="block text-[12.5px] text-muted">{i.note}</span>
                </Link>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </div>
  );
}
