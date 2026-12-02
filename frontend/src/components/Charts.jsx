import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { cap, inr, monthLabel, OTHER, SERIES } from '../lib/format';

const axis = { stroke: '#7f8a95', fontSize: 12, tickLine: false, axisLine: false };

function TipBox({ active, payload, label, money, labelFmt = monthLabel }) {
  if (!active || !payload?.length) return null;
  const rows = payload.filter(p => p.value);
  const total = rows.reduce((s, p) => s + p.value, 0);
  return (
    <div className="panel shadow-lg px-3 py-2 text-[12.5px] min-w-40">
      <p className="font-medium mb-1">{labelFmt(label)}</p>
      {rows.map(p => (
        <p key={p.dataKey} className="flex items-center gap-2 justify-between">
          <span className="flex items-center gap-1.5 text-graphite"><i className="size-2 rounded-sm" style={{ background: p.color }} />{cap(p.name)}</span>
          <span className="num">{money ? inr(p.value) : p.value}</span>
        </p>
      ))}
      {rows.length > 1 && <p className="flex justify-between border-t border-rule mt-1 pt-1"><span>Total</span><span className="num font-medium">{money ? inr(total) : total}</span></p>}
    </div>
  );
}

const LegendText = v => <span className="text-[12.5px] text-graphite">{cap(v)}</span>;

// Monthly failures stacked by type: top four types in fixed colors, the rest folded into "other".
export function FailureTrend({ trend }) {
  const top = trend.types.filter(t => t !== 'other').slice(0, 4);
  const data = trend.series.map(row => {
    const out = { month: row.month };
    let other = 0;
    Object.entries(row).forEach(([k, v]) => {
      if (k === 'month') return;
      if (top.includes(k)) out[k] = v; else other += v;
    });
    out.other = other;
    return out;
  });
  return (
    <ResponsiveContainer width="100%" height={240}>
      <BarChart data={data} margin={{ top: 6, right: 4, left: -22, bottom: 0 }} barCategoryGap="22%">
        <CartesianGrid vertical={false} stroke="#eef0f3" />
        <XAxis dataKey="month" tickFormatter={monthLabel} {...axis} interval={2} />
        <YAxis allowDecimals={false} {...axis} />
        <Tooltip content={<TipBox />} cursor={{ fill: 'rgba(22,32,42,.04)' }} />
        <Legend formatter={LegendText} iconType="square" iconSize={9} wrapperStyle={{ paddingTop: 6 }} />
        {top.map((t, i) => (
          <Bar key={t} dataKey={t} stackId="f" fill={SERIES[i]} stroke="#fff" strokeWidth={1} />
        ))}
        <Bar dataKey="other" stackId="f" fill={OTHER} stroke="#fff" strokeWidth={1} radius={[3, 3, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function CostTrend({ data }) {
  return (
    <ResponsiveContainer width="100%" height={240}>
      <BarChart data={data} margin={{ top: 6, right: 4, left: 4, bottom: 0 }} barCategoryGap="22%">
        <CartesianGrid vertical={false} stroke="#eef0f3" />
        <XAxis dataKey="month" tickFormatter={monthLabel} {...axis} interval={2} />
        <YAxis {...axis} tickFormatter={v => (v >= 1000 ? `${Math.round(v / 1000)}k` : v)} />
        <Tooltip content={<TipBox money />} cursor={{ fill: 'rgba(22,32,42,.04)' }} />
        <Legend formatter={v => LegendText(v === 'service' ? 'service charges' : 'spare parts')} iconType="square" iconSize={9} wrapperStyle={{ paddingTop: 6 }} />
        <Bar dataKey="service" stackId="c" fill={SERIES[0]} stroke="#fff" strokeWidth={1} />
        <Bar dataKey="parts" stackId="c" fill={SERIES[2]} stroke="#fff" strokeWidth={1} radius={[3, 3, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

// Horizontal bars with the value written at the end, so no legend is needed.
export function HBars({ rows, valueKey, labelKey, format = v => v, color = SERIES[0] }) {
  const max = Math.max(...rows.map(r => r[valueKey] ?? 0), 1);
  return (
    <div className="space-y-2">
      {rows.map(r => (
        <div key={r[labelKey]} className="grid grid-cols-[minmax(0,11rem)_1fr_4.5rem] items-center gap-3 text-[13.5px]">
          <span className="truncate text-graphite" title={r[labelKey]}>{r[labelKey]}</span>
          <span className="h-2.5 rounded-r-[3px] bg-wash" aria-hidden="true">
            <span className="block h-full rounded-r-[3px]" style={{ width: `${((r[valueKey] ?? 0) / max) * 100}%`, background: color }} />
          </span>
          <span className="num text-right">{format(r[valueKey])}</span>
        </div>
      ))}
    </div>
  );
}
