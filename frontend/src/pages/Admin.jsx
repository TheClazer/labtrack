import { useState } from 'react';
import { ErrorNote, Field, Loading, Modal, PageHead, Tabs, useToast } from '../components/ui';
import { api } from '../lib/api';
import { useAuth } from '../lib/auth';
import { cap, date, inr } from '../lib/format';
import { useApi } from '../lib/useApi';

// One generic editor per record type. Validation happens twice: in the form and in MySQL.
const RESOURCES = {
  equipment: {
    label: 'Equipment', list: '/api/equipment?size=200&sort=lab', key: 'equipment_id', path: '/api/equipment',
    columns: [['equipment_name', 'Name'], ['serial_number', 'Serial', 'mono'], ['lab_name', 'Laboratory'], ['category', 'Category'], ['equipment_status', 'Status', 'cap']],
    fields: [
      ['lab_id', 'Laboratory', 'lab'], ['equipment_name', 'Name'], ['category', 'Category'], ['manufacturer', 'Manufacturer'],
      ['model_number', 'Model'], ['serial_number', 'Serial number'], ['purchase_date', 'Purchased', 'date'], ['warranty_expiry', 'Warranty until', 'date'],
      ['equipment_status', 'Status', ['working', 'under_repair', 'out_of_service', 'retired']],
    ],
  },
  labs: {
    label: 'Laboratories', list: '/api/labs', key: 'lab_id', path: '/api/labs',
    columns: [['lab_name', 'Name'], ['department', 'Department'], ['building', 'Building'], ['room_number', 'Room'], ['incharge_name', 'Incharge'], ['total_equipment', 'Items', 'num']],
    fields: [['lab_name', 'Name'], ['department', 'Department'], ['building', 'Building'], ['room_number', 'Room'], ['incharge_id', 'Incharge', 'incharge']],
  },
  technicians: {
    label: 'Technicians', list: '/api/technicians', key: 'technician_id', path: '/api/technicians',
    columns: [['name', 'Name'], ['specialization', 'Specialization'], ['technician_type', 'Type', 'cap'], ['vendor_name', 'Vendor'], ['completed_jobs', 'Jobs done', 'num']],
    fields: [['name', 'Name'], ['specialization', 'Specialization'], ['contact_number', 'Phone'], ['technician_type', 'Type', ['internal', 'external']], ['vendor_id', 'Vendor (external only)', 'vendor']],
  },
  vendors: {
    label: 'Vendors', list: '/api/vendors', key: 'vendor_id', path: '/api/vendors',
    columns: [['vendor_name', 'Name'], ['contact_email', 'Email'], ['contact_number', 'Phone'], ['technicians', 'Engineers', 'num']],
    fields: [['vendor_name', 'Name'], ['contact_email', 'Email', 'email'], ['contact_number', 'Phone'], ['address', 'Address']],
  },
  parts: {
    label: 'Spare parts', list: '/api/parts', key: 'part_id', path: '/api/parts',
    columns: [['part_name', 'Part'], ['part_number', 'Number', 'mono'], ['unit_cost', 'Unit cost', 'inr'], ['quantity_used', 'Used', 'num'], ['total_cost', 'Spent', 'inr']],
    fields: [['part_name', 'Name'], ['part_number', 'Part number'], ['unit_cost', 'Unit cost (₹)', 'number']],
  },
  users: {
    label: 'Users', list: '/api/users', key: 'user_id', path: '/api/users',
    columns: [['name', 'Name'], ['email', 'Email'], ['role', 'Role', 'cap'], ['department', 'Department'], ['manages', 'Manages'], ['created_at', 'Joined', 'date']],
    fields: [['name', 'Name'], ['email', 'Email', 'email'], ['department', 'Department'],
      ['role', 'Role', ['student', 'faculty', 'lab_assistant', 'technician', 'incharge', 'admin']], ['password', 'New password', 'password']],
  },
};

export default function Admin() {
  const { user } = useAuth();
  const [tab, setTab] = useState('equipment');
  if (user.role !== 'admin') return <PageHead title="Admin" sub="Only administrators can manage records." />;
  return (
    <div>
      <PageHead title="Records" sub="Add and correct the master data. Keys, checks and foreign keys in MySQL have the final say." />
      <Tabs value={tab} onChange={setTab} tabs={Object.entries(RESOURCES).map(([k, r]) => [k, r.label])} />
      <Resource key={tab} conf={RESOURCES[tab]} />
    </div>
  );
}

function Resource({ conf }) {
  const toast = useToast();
  const { data, error, loading, reload } = useApi(conf.list);
  const [editing, setEditing] = useState(null);
  const [q, setQ] = useState('');
  const rows = (data?.items ?? data ?? []).filter(r => !q || JSON.stringify(r).toLowerCase().includes(q.toLowerCase()));

  const remove = async row => {
    if (!window.confirm('Delete this record? Foreign keys will refuse it if other records still point to it.')) return;
    try { await api(`${conf.path}/${row[conf.key]}`, { method: 'DELETE' }); toast('Deleted'); reload(); }
    catch (e) { toast(e.message, 'error'); }
  };

  return (
    <div>
      <div className="flex justify-between gap-3 mb-4">
        <input className="field max-w-xs" placeholder={`Filter ${conf.label.toLowerCase()}`} value={q} onChange={e => setQ(e.target.value)} />
        <button className="btn-primary" onClick={() => setEditing({})}>Add {conf.label.toLowerCase().replace(/s$/, '').replace('laboratorie', 'laboratory')}</button>
      </div>
      <ErrorNote error={error} onRetry={reload} />
      <div className="panel overflow-x-auto">
        {loading && !data ? <Loading /> : (
          <table className="table-quiet">
            <thead><tr>{conf.columns.map(([k, l, f]) => <th key={k} className={f === 'num' || f === 'inr' ? 'text-right' : ''}>{l}</th>)}<th /></tr></thead>
            <tbody>
              {rows.map(r => (
                <tr key={r[conf.key]}>
                  {conf.columns.map(([k, , f]) => <td key={k} className={f === 'mono' ? 'mono' : f === 'num' || f === 'inr' ? 'text-right num' : ''}>{show(r[k], f)}</td>)}
                  <td className="text-right whitespace-nowrap">
                    <button className="btn-ghost h-7 text-[13px]" onClick={() => setEditing(r)}>Edit</button>
                    <button className="btn-ghost h-7 text-[13px] hover:text-fault" onClick={() => remove(r)}>Delete</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
      {editing && <Editor conf={conf} row={editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reload(); }} />}
    </div>
  );
}

function show(v, f) {
  if (v === null || v === undefined || v === '') return <span className="text-muted">—</span>;
  if (f === 'cap') return cap(v);
  if (f === 'inr') return inr(v);
  if (f === 'date') return date(v);
  return String(v);
}

function Editor({ conf, row, onClose, onSaved }) {
  const toast = useToast();
  const isNew = row[conf.key] === undefined;
  const needs = new Set(conf.fields.map(f => f[2]));
  const labs = useApi(needs.has('lab') ? '/api/equipment/facets' : null);
  const vendors = useApi(needs.has('vendor') ? '/api/vendors' : null);
  const users = useApi(needs.has('incharge') ? '/api/users' : null);
  const [form, setForm] = useState(() => Object.fromEntries(conf.fields.map(([k]) => [k, row[k] ?? (k === 'password' ? '' : row[k] ?? '')])));
  const [error, setError] = useState(null);

  const save = async e => {
    e.preventDefault();
    setError(null);
    const body = Object.fromEntries(Object.entries(form).map(([k, v]) => {
      if (v === '') return [k, null];
      if (['lab_id', 'vendor_id', 'incharge_id'].includes(k)) return [k, Number(v)];
      if (k === 'unit_cost') return [k, Number(v)];
      return [k, v];
    }));
    if (conf.key === 'user_id' && !body.password) delete body.password;
    try {
      await api(isNew ? conf.path : `${conf.path}/${row[conf.key]}`, { method: isNew ? 'POST' : 'PUT', body });
      toast(isNew ? 'Added' : 'Saved');
      onSaved();
    } catch (err) { setError(err.message); }
  };

  const input = ([k, label, type]) => {
    const value = form[k] ?? '';
    const set = v => setForm(f => ({ ...f, [k]: v }));
    if (Array.isArray(type)) {
      return <select className="field" value={value} onChange={e => set(e.target.value)} required>{type.map(o => <option key={o} value={o}>{cap(o)}</option>)}</select>;
    }
    if (type === 'lab') return <select className="field" value={value} onChange={e => set(e.target.value)} required><option value="">Choose</option>{labs.data?.labs.map(l => <option key={l.lab_id} value={l.lab_id}>{l.lab_name}</option>)}</select>;
    if (type === 'vendor') return <select className="field" value={value} onChange={e => set(e.target.value)}><option value="">None (internal)</option>{vendors.data?.map(v => <option key={v.vendor_id} value={v.vendor_id}>{v.vendor_name}</option>)}</select>;
    if (type === 'incharge') return <select className="field" value={value} onChange={e => set(e.target.value)}><option value="">No incharge</option>{users.data?.filter(u => ['incharge', 'faculty'].includes(u.role)).map(u => <option key={u.user_id} value={u.user_id}>{u.name}</option>)}</select>;
    const htmlType = type === 'date' ? 'date' : type === 'email' ? 'email' : type === 'number' ? 'number' : type === 'password' ? 'password' : 'text';
    const optional = ['warranty_expiry', 'address', 'department', 'password'].includes(k);
    return <input className="field" type={htmlType} step={type === 'number' ? '0.01' : undefined} value={value ?? ''} onChange={e => set(e.target.value)}
                  required={!optional && !(k === 'password' && !isNew)} minLength={k === 'password' ? 8 : undefined} placeholder={k === 'password' && !isNew ? 'Leave blank to keep' : undefined} />;
  };

  return (
    <Modal title={`${isNew ? 'Add' : 'Edit'} ${conf.label.toLowerCase().replace(/s$/, '').replace('laboratorie', 'laboratory')}`} onClose={onClose} width={560}>
      <form onSubmit={save} className="grid sm:grid-cols-2 gap-4">
        {conf.fields.map(f => <Field key={f[0]} label={f[1]}>{input(f)}</Field>)}
        {error && <p className="sm:col-span-2 text-fault text-[14px]" role="alert">{error}</p>}
        <div className="sm:col-span-2 flex justify-end gap-2">
          <button type="button" className="btn-ghost" onClick={onClose}>Cancel</button>
          <button className="btn-primary">{isNew ? 'Add' : 'Save changes'}</button>
        </div>
      </form>
    </Modal>
  );
}
