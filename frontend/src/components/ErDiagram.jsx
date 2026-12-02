// Relational schema diagram drawn from information_schema: one box per table,
// one connector per foreign key (crow's foot on the many side).
const W = 232;
const HEAD = 32;
const ROW = 19;
const POS = {
  Users: [20, 20],
  Failure_Audit: [20, 330],
  Laboratories: [312, 20],
  Failure_Reports: [312, 300],
  Equipment: [604, 20],
  Repairs: [604, 330],
  Repair_Parts: [604, 560],
  Vendors: [896, 20],
  Technicians: [896, 190],
  Spare_Parts: [896, 420],
};

export default function ErDiagram({ tables, selected, onSelect }) {
  const byName = Object.fromEntries(tables.map(t => [t.name, t]));
  const box = name => {
    const [x, y] = POS[name] ?? [20, 700];
    const t = byName[name];
    return { x, y, h: HEAD + (t?.columns.length ?? 0) * ROW + 8 };
  };
  const rowY = (name, col) => {
    const t = byName[name];
    const i = t ? t.columns.findIndex(c => c.name === col) : 0;
    return box(name).y + HEAD + i * ROW + ROW / 2 + 2;
  };

  const links = tables.flatMap(t => t.foreign_keys.map(fk => ({ ...fk, from: t.name })));
  const height = Math.max(...tables.map(t => box(t.name).y + box(t.name).h)) + 20;

  return (
    <svg viewBox={`0 0 1150 ${height}`} className="w-full h-auto select-none" role="img" aria-label="Relational schema diagram">
      <defs>
        <marker id="one" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="10" markerHeight="10" orient="auto-start-reverse">
          <path d="M8 1 V9" stroke="#8a949e" strokeWidth="1.4" />
        </marker>
        <marker id="many" viewBox="0 0 12 12" refX="11" refY="6" markerWidth="12" markerHeight="12" orient="auto-start-reverse">
          <path d="M11 1 L1 6 L11 11 M11 6 H1" stroke="#8a949e" strokeWidth="1.4" fill="none" />
        </marker>
      </defs>

      {links.map(l => {
        const a = box(l.from);
        const b = box(l.referenced_table_name);
        const y1 = rowY(l.from, l.column_name);
        const y2 = rowY(l.referenced_table_name, l.referenced_column_name);
        const right = b.x > a.x + 10;
        const same = Math.abs(a.x - b.x) < 10;
        const x1 = same ? a.x : right ? a.x + W : a.x;
        const x2 = same ? b.x : right ? b.x : b.x + W;
        const bend = same ? -34 : (x2 - x1) / 2;
        const d = same
          ? `M${x1} ${y1} C${x1 + bend} ${y1}, ${x2 + bend} ${y2}, ${x2} ${y2}`
          : `M${x1} ${y1} C${x1 + bend} ${y1}, ${x2 - bend} ${y2}, ${x2} ${y2}`;
        const hot = selected && (selected === l.from || selected === l.referenced_table_name);
        return (
          <path key={l.constraint_name} d={d} fill="none" stroke={hot ? '#2f5bea' : '#b9c1ca'} strokeWidth={hot ? 1.8 : 1.2}
                markerStart="url(#many)" markerEnd="url(#one)">
            <title>{`${l.from}.${l.column_name} → ${l.referenced_table_name}.${l.referenced_column_name} (on delete ${l.delete_rule.toLowerCase()})`}</title>
          </path>
        );
      })}

      {tables.map(t => {
        const { x, y, h } = box(t.name);
        const active = selected === t.name;
        return (
          <g key={t.name} transform={`translate(${x} ${y})`} className="cursor-pointer" onClick={() => onSelect(t.name)}
             role="button" tabIndex={0} aria-label={`Table ${t.name}`} onKeyDown={e => e.key === 'Enter' && onSelect(t.name)}>
            <rect width={W} height={h} rx="8" fill="#fff" stroke={active ? '#2f5bea' : '#d5dbe1'} strokeWidth={active ? 2 : 1} />
            <path d={`M0 8 a8 8 0 0 1 8 -8 h${W - 16} a8 8 0 0 1 8 8 v${HEAD - 8} h-${W} z`} fill={active ? '#ebf0fe' : '#f3f5f7'} />
            <text x="12" y="21" fontSize="13.5" fontWeight="600" fill="#16202a" fontFamily="Instrument Sans Variable, sans-serif">{t.name}</text>
            <text x={W - 12} y="21" fontSize="11" textAnchor="end" fill="#7f8a95" fontFamily="Geist Mono Variable, monospace">{t.rows} rows</text>
            {t.columns.map((c, i) => (
              <g key={c.name} transform={`translate(0 ${HEAD + i * ROW})`}>
                <text x="12" y="14" fontSize="11.5" fontFamily="Geist Mono Variable, monospace"
                      fill={c.pk ? '#16202a' : '#4f5b67'} fontWeight={c.pk ? 600 : 400} textDecoration={c.pk ? 'underline' : 'none'}>
                  {c.name}
                </text>
                <text x={W - 12} y="14" fontSize="10.5" textAnchor="end" fontFamily="Geist Mono Variable, monospace" fill={c.references ? '#2f5bea' : '#9aa3ad'}>
                  {c.pk && c.references ? 'PK FK' : c.pk ? 'PK' : c.references ? 'FK' : c.unique ? 'UQ' : ''}
                </text>
              </g>
            ))}
          </g>
        );
      })}
    </svg>
  );
}
