import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import Photo from '../components/Photo';
import { EquipmentStatus, ErrorNote, Field, Loading, Modal, ReportStatus, Section, Severity, useToast } from '../components/ui';
import { api } from '../lib/api';
import { cap, date, dateTime, inr } from '../lib/format';
import { useApi } from '../lib/useApi';

const STEPS = ['reported', 'assigned', 'in_progress', 'resolved', 'closed'];
const ACTION_LABEL = {
  reported: 'Reported', assigned: 'Assigned', status_changed: 'Status changed', repair_completed: 'Repair finished',
  closed: 'Closed', severity_changed: 'Severity changed',
};

export default function FaultDetail() {
  const { id } = useParams();
  const toast = useToast();
  const { data, error, loading, reload } = useApi(`/api/failures/${id}`);
  const [dialog, setDialog] = useState(null);

  if (loading && !data) return <Loading />;
  if (error) return <ErrorNote error={error} onRetry={reload} />;
  const { failure: f, repairs, audit, documents: docs, similar, can } = data;
  const active = repairs.find(r => !r.completion_date);

  const act = async (fn, msg) => {
    try { await fn(); toast(msg); setDialog(null); reload(); }
    catch (e) { toast(e.message, 'error'); }
  };

  return (
    <div className="space-y-10">
      <div>
        <Link to="/faults" className="text-[13px] text-muted hover:text-ink">Faults</Link>
        <div className="flex flex-wrap items-end justify-between gap-4 mt-1">
          <div className="min-w-0">
            <h1 className="text-[28px] font-semibold leading-tight">
              <span className="text-muted font-normal mono text-[22px] mr-2">#{f.failure_id}</span>{cap(f.failure_type)} fault
            </h1>
            <p className="text-graphite mt-1">
              <Link className="hover:text-signal underline-offset-2 hover:underline" to={`/equipment/${f.equipment_id}`}>{f.equipment_name}</Link>
              {' '}<span className="mono text-muted">{f.serial_number}</span> in {f.lab_name}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {can.start && <button className="btn-quiet" onClick={() => act(() => api(`/api/repairs/${active.repair_id}/start`, { method: 'POST' }), 'Work started')}>Start work</button>}
            {can.complete && <button className="btn-signal" onClick={() => setDialog('complete')}>Record repair</button>}
            {can.assign && <button className="btn-signal" onClick={() => setDialog('assign')}>Assign technician</button>}
            {can.close && <button className="btn-primary" onClick={() => setDialog('close')}>Close report</button>}
          </div>
        </div>
      </div>

      <Progress status={f.report_status} />

      <div className="grid lg:grid-cols-[1.5fr_1fr] gap-8">
        <div className="space-y-8">
          <Section title="What was reported">
            <div className="panel p-5">
              <p className="text-[16px] leading-relaxed max-w-[65ch]">{f.description}</p>
              <dl className="grid grid-cols-2 sm:grid-cols-4 gap-4 mt-5 text-[14px]">
                <div><dt className="text-muted text-[12.5px]">Reported by</dt><dd>{f.reporter_name}<span className="block text-[12.5px] text-muted">{cap(f.reporter_role)}</span></dd></div>
                <div><dt className="text-muted text-[12.5px]">On</dt><dd>{date(f.reported_date)}</dd></div>
                <div><dt className="text-muted text-[12.5px]">Severity</dt><dd className="flex items-center gap-2"><Severity value={f.severity} />{can.severity && <SeverityEdit id={f.failure_id} value={f.severity} onDone={reload} />}</dd></div>
                <div><dt className="text-muted text-[12.5px]">Equipment now</dt><dd><EquipmentStatus value={f.equipment_status} /></dd></div>
              </dl>
            </div>
          </Section>

          <Section title="Repairs" aside={repairs.length ? `${repairs.length} on record` : null}>
            {repairs.length === 0 ? (
              <div className="panel p-5 text-muted">No technician has been assigned yet.</div>
            ) : (
              <div className="space-y-3">
                {repairs.map(r => (
                  <div key={r.repair_id} className="panel p-5">
                    <div className="flex flex-wrap justify-between gap-3">
                      <div>
                        <p className="font-medium">{r.technician_name}
                          <span className="text-muted font-normal"> {r.technician_type === 'external' ? `from ${r.vendor_name}` : 'in-house'}</span></p>
                        <p className="text-[13px] text-muted">Repair #{r.repair_id}, started {date(r.start_date)}{r.completion_date ? `, finished ${date(r.completion_date)}` : ''}</p>
                      </div>
                      <div className="text-right">
                        <p className={r.repair_outcome === 'pending' ? 'text-signal' : r.repair_outcome === 'not_repairable' ? 'text-fault' : 'text-ok'}>{cap(r.repair_outcome)}</p>
                        <p className="text-[13px] text-muted num">{r.downtime_days} {r.downtime_days === 1 ? 'day' : 'days'} downtime</p>
                      </div>
                    </div>
                    {r.action_taken && <p className="mt-3 text-graphite max-w-[65ch]">{r.action_taken}</p>}
                    {r.completion_date && (
                      <div className="mt-4 border-t border-rule pt-3 text-[13.5px]">
                        {r.parts.map(p => (
                          <div key={p.part_id} className="flex justify-between gap-3">
                            <span className="text-graphite">{p.quantity_used} × {p.part_name} <span className="mono text-muted">{p.part_number}</span></span>
                            <span className="num">{inr(p.line_cost)}</span>
                          </div>
                        ))}
                        <div className="flex justify-between gap-3"><span className="text-graphite">Service charge</span><span className="num">{inr(r.repair_cost)}</span></div>
                        <div className="flex justify-between gap-3 font-medium mt-1"><span>Total</span><span className="num">{inr(r.total_cost)}</span></div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </Section>

          {(docs.notes.length > 0 || docs.diagnostics.length > 0 || can.note) && (
            <Notes failureId={f.failure_id} docs={docs} canNote={can.note} onAdded={reload} />
          )}
        </div>

        <div className="space-y-8">
          <Section title="Read by NLP" aside={docs.nlp?.computed_live ? 'computed now' : 'stored in MongoDB'}>
            <NlpCard nlp={docs.nlp} chosen={f.failure_type} />
          </Section>

          <Section title="Similar faults" aside="same unit, or same model this year">
            <div className="panel divide-y divide-rule">
              {similar.length === 0 && <p className="p-4 text-muted text-[14px]">No similar faults on record.</p>}
              {similar.map(s => (
                <Link key={s.failure_id} to={`/faults/${s.failure_id}`} className="block px-4 py-3 hover:bg-wash">
                  <div className="flex justify-between gap-3 text-[14px]">
                    <span><span className="mono text-muted">#{s.failure_id}</span> {s.same_equipment ? 'This unit' : s.equipment_name}</span>
                    <span className="num text-muted">{Math.round(s.score * 100)}% match</span>
                  </div>
                  <p className="text-[12.5px] text-muted">{date(s.reported_date)}, {cap(s.failure_type)}{s.shared.length ? `, shares ${s.shared.join(', ')}` : ''}</p>
                </Link>
              ))}
            </div>
          </Section>

          <Section title="Audit trail" aside="written by triggers">
            <ol className="relative border-l border-rule ml-1.5 space-y-4">
              {audit.map(a => (
                <li key={a.audit_id} className="pl-4">
                  <i className="absolute -left-[4.5px] mt-1.5 size-2 rounded-full bg-rule-strong" />
                  <p className="text-[14px]"><span className="font-medium">{ACTION_LABEL[a.action]}</span>
                    {a.old_value && a.new_value && a.action !== 'reported' && <span className="text-graphite"> {cap(a.old_value)} to {cap(a.new_value)}</span>}</p>
                  <p className="text-[12.5px] text-muted">{a.performed_by_name ?? 'System'}{a.performed_by_role ? `, ${cap(a.performed_by_role)}` : ''}. {dateTime(a.performed_at)}</p>
                  {a.remarks && <p className="text-[12.5px] text-graphite mt-0.5">{a.remarks}</p>}
                </li>
              ))}
            </ol>
          </Section>

          {docs.photos.length > 0 && (
            <Section title="Photos">
              <div className="grid grid-cols-2 gap-2">{docs.photos.map(p => <Photo key={p.id} id={p.id} alt={p.filename} />)}</div>
            </Section>
          )}
        </div>
      </div>

      {dialog === 'assign' && <AssignDialog f={f} onClose={() => setDialog(null)} onDone={(fn, m) => act(fn, m)} />}
      {dialog === 'complete' && <CompleteDialog repair={active} onClose={() => setDialog(null)} onDone={(fn, m) => act(fn, m)} />}
      {dialog === 'close' && <CloseDialog f={f} onClose={() => setDialog(null)} onDone={(fn, m) => act(fn, m)} />}
    </div>
  );
}

function Progress({ status }) {
  const at = STEPS.indexOf(status);
  return (
    <ol className="grid grid-cols-5 gap-1.5" aria-label="Report progress">
      {STEPS.map((s, i) => (
        <li key={s}>
          <div className={`h-1.5 rounded-full ${i <= at ? (status === 'closed' ? 'bg-ink' : 'bg-signal') : 'bg-rule'}`} />
          <p className={`text-[12.5px] mt-1.5 ${i === at ? 'text-ink font-medium' : 'text-muted'}`}>{cap(s)}</p>
        </li>
      ))}
    </ol>
  );
}

function NlpCard({ nlp, chosen }) {
  if (!nlp) return null;
  return (
    <div className="panel p-5 space-y-4 text-[14px]">
      <div>
        <p className="text-muted text-[12.5px]">Fault category</p>
        <p className="text-[17px] font-semibold">{cap(nlp.fault_category)} <span className="text-muted text-[13px] font-normal num">{Math.round(nlp.confidence * 100)}% of signal</span></p>
        {nlp.fault_category !== chosen && <p className="text-[12.5px] text-warn mt-0.5">The report was filed as {cap(chosen)}.</p>}
      </div>
      <Tags label="Components" items={nlp.components} />
      <Tags label="Symptoms" items={nlp.symptoms} />
    </div>
  );
}

function Tags({ label, items }) {
  return (
    <div>
      <p className="text-muted text-[12.5px] mb-1">{label}</p>
      {items?.length ? (
        <div className="flex flex-wrap gap-1.5">{items.map(t => <span key={t} className="px-2 py-0.5 rounded bg-wash border border-rule text-[13px]">{t}</span>)}</div>
      ) : <p className="text-muted">None found</p>}
    </div>
  );
}

function Notes({ failureId, docs, canNote, onAdded }) {
  const toast = useToast();
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const entries = [
    ...docs.notes.map(n => ({ ...n, entry: 'note', at: n.created_at })),
    ...docs.diagnostics.map(d => ({ ...d, entry: 'diag', at: d.logged_at })),
  ].sort((a, b) => new Date(a.at) - new Date(b.at));

  const add = async e => {
    e.preventDefault();
    setBusy(true);
    try { await api(`/api/failures/${failureId}/notes`, { method: 'POST', body: { text } }); setText(''); toast('Note added'); onAdded(); }
    catch (err) { toast(err.message, 'error'); }
    finally { setBusy(false); }
  };

  return (
    <Section title="Technician notes and diagnostics" aside="MongoDB documents">
      {!docs.available && <p className="text-muted text-[14px] mb-2">MongoDB is offline; notes can't be shown.</p>}
      <div className="space-y-3">
        {entries.map(e => (
          <div key={e.id} className="panel p-4">
            <div className="flex justify-between gap-3 text-[12.5px] text-muted mb-1.5">
              <span>{e.entry === 'note' ? `${e.author_name ?? 'Technician'}${e.kind === 'completion' ? ', on completion' : ''}` : `Diagnostic log, ${e.source}`}</span>
              <span>{dateTime(e.at)}</span>
            </div>
            {e.entry === 'note' ? <p className="text-[14px] max-w-[65ch]">{e.text}</p> : (
              <>
                <p className="text-[14px]">{e.summary}</p>
                <pre className="mono mt-2 bg-wash rounded-md p-2.5 overflow-auto text-[12px]">{JSON.stringify(e.readings, null, 2)}</pre>
              </>
            )}
          </div>
        ))}
      </div>
      {canNote && docs.available && (
        <form onSubmit={add} className="mt-3 flex gap-2">
          <input className="field" placeholder="Add a note: what you checked, what you found" value={text} onChange={e => setText(e.target.value)} minLength={3} required />
          <button className="btn-quiet" disabled={busy}>Add note</button>
        </form>
      )}
    </Section>
  );
}

function SeverityEdit({ id, value, onDone }) {
  const toast = useToast();
  return (
    <select className="text-[12.5px] text-muted bg-transparent border-0 underline underline-offset-2 cursor-pointer" value={value} aria-label="Change severity"
      onChange={async e => {
        try { await api(`/api/failures/${id}/severity`, { method: 'PATCH', body: { severity: e.target.value } }); toast('Severity changed'); onDone(); }
        catch (err) { toast(err.message, 'error'); }
      }}>
      {['low', 'medium', 'high', 'critical'].map(s => <option key={s} value={s}>{cap(s)}</option>)}
    </select>
  );
}

function AssignDialog({ f, onClose, onDone }) {
  const techs = useApi('/api/technicians');
  const [tech, setTech] = useState('');
  const groups = [['In-house', 'internal'], ['Vendor engineers', 'external']];
  return (
    <Modal title={`Assign fault #${f.failure_id}`} onClose={onClose}>
      <p className="text-graphite text-[14px] mb-4">{f.equipment_name}, {cap(f.failure_type)}. The assignment is written through sp_assign_failure, and a trigger moves the equipment to under repair.</p>
      {techs.loading ? <Loading /> : (
        <div className="space-y-4 max-h-[46vh] overflow-auto">
          {groups.map(([label, type]) => (
            <fieldset key={type}>
              <legend className="label">{label}</legend>
              <div className="divide-y divide-rule border-y border-rule">
                {techs.data.filter(t => t.technician_type === type).map(t => (
                  <label key={t.technician_id} className="flex items-center gap-3 py-2.5 cursor-pointer">
                    <input type="radio" name="tech" value={t.technician_id} checked={tech === String(t.technician_id)} onChange={e => setTech(e.target.value)} />
                    <span className="flex-1">
                      <span className="block text-[14px]">{t.name}</span>
                      <span className="block text-[12.5px] text-muted">{t.specialization}{t.vendor_name ? `, ${t.vendor_name}` : ''}</span>
                    </span>
                    <span className="text-[12.5px] text-muted num text-right">{t.active_jobs} active<br />{t.avg_repair_days ?? '—'} d avg</span>
                  </label>
                ))}
              </div>
            </fieldset>
          ))}
        </div>
      )}
      <div className="flex justify-end gap-2 mt-5">
        <button className="btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn-signal" disabled={!tech} onClick={() => onDone(() => api(`/api/failures/${f.failure_id}/assign`, { method: 'POST', body: { technician_id: Number(tech) } }), 'Technician assigned')}>Assign</button>
      </div>
    </Modal>
  );
}

function CompleteDialog({ repair, onClose, onDone }) {
  const parts = useApi('/api/parts');
  const [form, setForm] = useState({ repair_outcome: 'repaired', action_taken: '', repair_cost: 0, completion_date: new Date().toISOString().slice(0, 10) });
  const [lines, setLines] = useState([]);
  const set = (k, v) => setForm(f => ({ ...f, [k]: v }));
  const partsCost = lines.reduce((s, l) => s + (Number(parts.data?.find(p => p.part_id === Number(l.part_id))?.unit_cost) || 0) * l.quantity_used, 0);

  const submit = e => {
    e.preventDefault();
    onDone(() => api(`/api/repairs/${repair.repair_id}/complete`, {
      method: 'POST',
      body: { ...form, repair_cost: Number(form.repair_cost), parts: lines.filter(l => l.part_id).map(l => ({ part_id: Number(l.part_id), quantity_used: Number(l.quantity_used) })) },
    }), 'Repair recorded');
  };

  return (
    <Modal title={`Record repair #${repair.repair_id}`} onClose={onClose} width={600}>
      <form onSubmit={submit} className="space-y-4">
        <div className="grid sm:grid-cols-2 gap-4">
          <Field label="Outcome">
            <select className="field" value={form.repair_outcome} onChange={e => set('repair_outcome', e.target.value)}>
              <option value="repaired">Repaired</option><option value="replaced">Part replaced</option>
              <option value="partially_repaired">Partially repaired (needs more work)</option><option value="not_repairable">Not repairable</option>
            </select>
          </Field>
          <Field label="Finished on">
            <input type="date" className="field" value={form.completion_date} min={repair.start_date} max={new Date().toISOString().slice(0, 10)} onChange={e => set('completion_date', e.target.value)} required />
          </Field>
        </div>
        <Field label="What was done">
          <textarea className="field" rows={3} minLength={5} required value={form.action_taken} onChange={e => set('action_taken', e.target.value)} placeholder="Checked the supply rails, replaced the SMPS, ran a 30-minute burn-in." />
        </Field>
        <div>
          <span className="label">Spare parts used</span>
          <div className="space-y-2">
            {lines.map((l, i) => (
              <div key={i} className="flex gap-2">
                <select className="field" value={l.part_id} onChange={e => setLines(ls => ls.map((x, j) => (j === i ? { ...x, part_id: e.target.value } : x)))} aria-label="Part">
                  <option value="">Choose a part</option>
                  {parts.data?.map(p => <option key={p.part_id} value={p.part_id}>{p.part_name} ({p.part_number}), {inr(p.unit_cost)}</option>)}
                </select>
                <input type="number" min={1} max={500} className="field w-20" value={l.quantity_used} aria-label="Quantity"
                       onChange={e => setLines(ls => ls.map((x, j) => (j === i ? { ...x, quantity_used: e.target.value } : x)))} />
                <button type="button" className="btn-ghost" onClick={() => setLines(ls => ls.filter((_, j) => j !== i))} aria-label="Remove part">✕</button>
              </div>
            ))}
            <button type="button" className="btn-quiet h-8" onClick={() => setLines(ls => [...ls, { part_id: '', quantity_used: 1 }])}>Add a part</button>
          </div>
        </div>
        <div className="grid sm:grid-cols-2 gap-4 items-end">
          <Field label="Service charge (₹)" hint="Labour or vendor charge, without parts">
            <input type="number" min={0} step="0.01" className="field" value={form.repair_cost} onChange={e => set('repair_cost', e.target.value)} />
          </Field>
          <p className="text-[14px] text-graphite pb-6">Parts {inr(partsCost)}, total <span className="font-semibold text-ink">{inr(partsCost + Number(form.repair_cost || 0))}</span></p>
        </div>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn-signal">Save repair</button>
        </div>
      </form>
    </Modal>
  );
}

function CloseDialog({ f, onClose, onDone }) {
  const [remarks, setRemarks] = useState('Verified working and closed');
  return (
    <Modal title={`Close fault #${f.failure_id}`} onClose={onClose}>
      <p className="text-graphite text-[14px] mb-4">A closed report cannot be reopened; a trigger enforces this. If the fault comes back, report it again.</p>
      <Field label="Remarks for the audit trail"><input className="field" maxLength={255} value={remarks} onChange={e => setRemarks(e.target.value)} /></Field>
      <div className="flex justify-end gap-2 mt-5">
        <button className="btn-ghost" onClick={onClose}>Cancel</button>
        <button className="btn-primary" onClick={() => onDone(() => api(`/api/failures/${f.failure_id}/close`, { method: 'POST', body: { remarks } }), 'Report closed')}>Close report</button>
      </div>
    </Modal>
  );
}
