import { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Field, PageHead, useToast } from '../components/ui';
import { api } from '../lib/api';
import { cap, date } from '../lib/format';
import { useApi } from '../lib/useApi';

const TYPES = ['electrical', 'mechanical', 'software', 'display', 'network', 'power_supply', 'calibration', 'overheating', 'physical_damage', 'other'];

export default function ReportFault() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const toast = useToast();
  const facets = useApi('/api/equipment/facets');
  const [lab, setLab] = useState('');
  const [equipmentId, setEquipmentId] = useState(params.get('equipment') ?? '');
  const [description, setDescription] = useState('');
  const [severity, setSeverity] = useState('medium');
  const [type, setType] = useState('auto');
  const [photos, setPhotos] = useState([]);
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const list = useApi(lab ? `/api/equipment?lab_id=${lab}&size=200&status=` : equipmentId ? `/api/equipment/${equipmentId}` : null, [lab]);
  const items = useMemo(() => {
    if (!list.data) return [];
    return list.data.items ? list.data.items.filter(e => e.equipment_status !== 'retired') : [list.data.equipment];
  }, [list.data]);

  useEffect(() => {
    if (list.data?.equipment && !lab) setLab(String(list.data.equipment.lab_id));
  }, [list.data, lab]);

  // live NLP preview while typing
  useEffect(() => {
    if (description.trim().length < 12) { setPreview(null); return undefined; }
    const t = setTimeout(() => {
      api('/api/nlp/analyse', { method: 'POST', body: { text: description, equipment_id: equipmentId ? Number(equipmentId) : null }, quiet: true })
        .then(setPreview).catch(() => {});
    }, 450);
    return () => clearTimeout(t);
  }, [description, equipmentId]);

  const submit = async e => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const form = new FormData();
    form.append('equipment_id', equipmentId);
    form.append('description', description);
    form.append('severity', severity);
    form.append('failure_type', type);
    photos.forEach(p => form.append('photos', p));
    try {
      const res = await api('/api/failures', { method: 'POST', form });
      toast(`Fault #${res.failure_id} reported`);
      navigate(`/faults/${res.failure_id}`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="max-w-[1000px]">
      <PageHead title="Report a fault" sub="Describe what happened in plain words. LabTrack reads the description to suggest a fault type and checks for similar past faults." />
      <form onSubmit={submit} className="grid lg:grid-cols-[1.3fr_1fr] gap-8">
        <div className="space-y-5">
          <div className="grid sm:grid-cols-2 gap-4">
            <Field label="Laboratory">
              <select className="field" value={lab} onChange={e => { setLab(e.target.value); setEquipmentId(''); }} required>
                <option value="">Choose a laboratory</option>
                {facets.data?.labs.map(l => <option key={l.lab_id} value={l.lab_id}>{l.lab_name}</option>)}
              </select>
            </Field>
            <Field label="Equipment">
              <select className="field" value={equipmentId} onChange={e => setEquipmentId(e.target.value)} required disabled={!lab}>
                <option value="">{lab ? 'Choose the item' : 'Pick a laboratory first'}</option>
                {items.map(e => <option key={e.equipment_id} value={e.equipment_id}>{e.equipment_name}, {e.serial_number}</option>)}
              </select>
            </Field>
          </div>
          <Field label="What is wrong?" hint="At least 10 characters. Mention the part and what you noticed, e.g. the fan is grinding and the PC shuts down.">
            <textarea className="field" rows={5} required minLength={10} maxLength={4000} value={description} onChange={e => setDescription(e.target.value)} />
          </Field>
          <div className="grid sm:grid-cols-2 gap-4">
            <Field label="Severity">
              <select className="field" value={severity} onChange={e => setSeverity(e.target.value)}>
                <option value="low">Low: still usable</option>
                <option value="medium">Medium: usable with problems</option>
                <option value="high">High: not usable</option>
                <option value="critical">Critical: unsafe, take out of service</option>
              </select>
            </Field>
            <Field label="Fault type">
              <select className="field" value={type} onChange={e => setType(e.target.value)}>
                <option value="auto">Let LabTrack decide{preview ? ` (${cap(preview.fault_category)})` : ''}</option>
                {TYPES.map(t => <option key={t} value={t}>{cap(t)}</option>)}
              </select>
            </Field>
          </div>
          <Field label="Photos" hint="Up to 4 images, 5 MB each. Stored in MongoDB GridFS.">
            <input type="file" accept="image/*" multiple className="block text-[14px] file:btn-quiet file:mr-3"
                   onChange={e => setPhotos([...e.target.files].slice(0, 4))} />
          </Field>
          {error && <p className="text-fault text-[14px]" role="alert">{error}</p>}
          <div className="flex gap-2">
            <button className="btn-signal" disabled={busy}>{busy ? 'Sending…' : 'Report fault'}</button>
            <Link to="/faults" className="btn-ghost">Cancel</Link>
          </div>
        </div>

        <aside className="space-y-5">
          <div className="panel p-5">
            <h2 className="text-[14px] font-semibold">What LabTrack understood</h2>
            {!preview ? (
              <p className="text-muted text-[14px] mt-2">Start describing the fault to see the components, symptoms and fault type it finds.</p>
            ) : (
              <div className="mt-3 space-y-3 text-[14px]">
                <p>Looks like <span className="font-semibold">{cap(preview.fault_category)}</span>
                  {preview.fault_category !== 'other' && <span className="text-muted"> ({Math.round(preview.confidence * 100)}% of signal)</span>}</p>
                <Chips label="Components" items={preview.components} />
                <Chips label="Symptoms" items={preview.symptoms} />
              </div>
            )}
          </div>
          {preview?.similar?.length > 0 && (
            <div className="panel p-5 border-warn/40 bg-warn-soft/40">
              <h2 className="text-[14px] font-semibold">This may have happened before</h2>
              <ul className="mt-2 space-y-2 text-[13.5px]">
                {preview.similar.slice(0, 4).map(s => (
                  <li key={s.failure_id}>
                    <Link to={`/faults/${s.failure_id}`} className="hover:text-signal" target="_blank">
                      <span className="mono text-muted">#{s.failure_id}</span> {s.same_equipment ? 'on this unit' : s.equipment_name}, {date(s.reported_date)}
                    </Link>
                    <span className="block text-muted text-[12.5px]">{cap(s.failure_type)}, {cap(s.report_status)}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </aside>
      </form>
    </div>
  );
}

function Chips({ label, items }) {
  if (!items?.length) return null;
  return (
    <div>
      <p className="text-muted text-[12.5px] mb-1">{label}</p>
      <div className="flex flex-wrap gap-1.5">{items.map(t => <span key={t} className="px-2 py-0.5 rounded bg-wash border border-rule text-[13px]">{t}</span>)}</div>
    </div>
  );
}
