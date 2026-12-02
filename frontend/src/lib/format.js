export const words = s => (s ?? '').toString().replaceAll('_', ' ');
export const cap = s => { const w = words(s); return w.charAt(0).toUpperCase() + w.slice(1); };

export const date = d => (d ? new Date(d).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '—');
export const shortDate = d => (d ? new Date(d).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) : '—');
export const dateTime = d =>
  d ? new Date(d).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }) : '—';

export const inr = n =>
  n === null || n === undefined ? '—' : '₹' + Number(n).toLocaleString('en-IN', { maximumFractionDigits: 0 });
export const num = (n, d = 1) => (n === null || n === undefined ? '—' : Number(n).toLocaleString('en-IN', { maximumFractionDigits: d }));

export const ago = d => {
  if (!d) return '—';
  const days = Math.round((Date.now() - new Date(d).getTime()) / 86400000);
  if (days <= 0) return 'today';
  if (days === 1) return 'yesterday';
  if (days < 45) return `${days} days ago`;
  return date(d);
};

export const monthLabel = m => {
  const [y, mm] = m.split('-');
  return new Date(+y, +mm - 1, 1).toLocaleDateString('en-IN', { month: 'short' }) + (mm === '01' ? ` ’${y.slice(2)}` : '');
};

// Categorical series colors, validated for CVD and normal vision (fixed order, never cycled).
// Only the signature hues and their tints: cobalt, ember, light cobalt, light ember.
export const SERIES = ['#2F5BEA', '#C8553D', '#7F9AF0', '#DB8C74'];
export const OTHER = '#C3CBD6';
