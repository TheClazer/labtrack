import { useNavigate } from 'react-router-dom';
import { EquipmentStatus } from './ui';

const TICK = {
  working: 'bg-ok hover:bg-signal',
  under_repair: 'bg-petrol hover:bg-petrol-deep',
  out_of_service: 'hazard ring-1 ring-ink/40 hover:opacity-80',
  retired: 'bg-rule-strong hover:bg-retired',
};

// One row per laboratory, one tick per instrument, coloured by its status.
export default function BenchStrip({ labs, equipment }) {
  const navigate = useNavigate();
  const byLab = new Map(labs.map(l => [l.lab_id, []]));
  equipment.forEach(e => byLab.get(e.lab_id)?.push(e));
  const order = { out_of_service: 0, under_repair: 1, working: 2, retired: 3 };

  return (
    <div>
      <div className="divide-y divide-rule">
        {labs.map(lab => {
          const items = (byLab.get(lab.lab_id) ?? []).sort((a, b) => order[a.equipment_status] - order[b.equipment_status]);
          const down = items.filter(i => i.equipment_status === 'out_of_service' || i.equipment_status === 'under_repair').length;
          return (
            <div key={lab.lab_id} className="grid grid-cols-[minmax(0,15rem)_1fr_auto] items-center gap-5 py-3">
              <button className="text-left min-w-0" onClick={() => navigate(`/equipment?lab_id=${lab.lab_id}`)}>
                <span className="block text-[14px] font-medium truncate hover:text-signal">{lab.lab_name}</span>
                <span className="block text-[12.5px] text-muted truncate">{lab.building}, room {lab.room_number}</span>
              </button>
              <div className="flex flex-wrap gap-[3px]" role="list" aria-label={`${lab.lab_name} equipment`}>
                {items.map(e => (
                  <button
                    key={e.equipment_id}
                    role="listitem"
                    title={`${e.equipment_name}, ${e.serial_number}: ${e.equipment_status.replaceAll('_', ' ')}`}
                    aria-label={`${e.equipment_name} ${e.serial_number}, ${e.equipment_status.replaceAll('_', ' ')}`}
                    onClick={() => navigate(`/equipment/${e.equipment_id}`)}
                    className={`w-[7px] h-6 rounded-[2px] transition-colors ${TICK[e.equipment_status]}`}
                  />
                ))}
              </div>
              <div className="text-right num w-24">
                <span className="text-[15px] font-semibold">{lab.health_pct ?? '—'}%</span>
                <span className="block text-[12px] text-muted">{down ? `${down} down` : 'all working'}</span>
              </div>
            </div>
          );
        })}
      </div>
      <div className="flex flex-wrap gap-x-5 gap-y-1 mt-3 text-[12.5px] text-graphite">
        {Object.keys(TICK).map(s => <EquipmentStatus key={s} value={s} />)}
        <span className="text-muted">Health = working ÷ in service</span>
      </div>
    </div>
  );
}
