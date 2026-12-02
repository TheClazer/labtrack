import { useMemo } from 'react';
import TerminalReplay from './reactbits/TerminalReplay';
import { useApi } from '../lib/useApi';

// Replays the newest rows of the trigger-written Failure_Audit table as a mysql client session.
const pad = (s, n) => (String(s ?? '').length > n ? String(s).slice(0, n - 1) + '…' : String(s ?? '').padEnd(n));

export default function AuditConsole() {
  const { data } = useApi('/api/db/activity?limit=6');

  const script = useMemo(() => {
    if (!data) return null;
    const cols = [['performed_at', 16], ['failure', 7], ['action', 16], ['change', 26], ['performed_by', 20]];
    const line = '+' + cols.map(([, w]) => '-'.repeat(w + 2)).join('+') + '+';
    const row = vals => '| ' + vals.map((v, i) => pad(v, cols[i][1])).join(' | ') + ' |';
    const rows = data.map(a => row([
      String(a.performed_at).replace('T', ' ').slice(0, 16),
      `#${a.failure_id}`,
      a.action,
      a.old_value && a.action !== 'reported' ? `${a.old_value} -> ${a.new_value}` : a.new_value,
      a.performed_by ?? 'system',
    ]));
    return [
      { type: 'command', text: 'SELECT performed_at, failure_id, action, old_value, new_value, performed_by' },
      { type: 'output', lines: ['    -> FROM Failure_Audit ORDER BY performed_at DESC LIMIT 6;'] },
      { type: 'pause', duration: 300 },
      { type: 'output', lines: [line, row(cols.map(c => c[0])), line, ...rows, line] },
      { type: 'output', lines: [`[success]${rows.length} rows in set[/success] [muted]— every row above was written by a trigger, not by the app[/muted]`] },
    ];
  }, [data]);

  if (!script) return <div className="h-[300px] rounded-xl border border-rule bg-surface" />;
  return (
    <TerminalReplay
      script={script}
      title="mysql: labtrack, live audit log"
      prompt="mysql>"
      height={300}
      typingSpeed={70}
      lineDelay={45}
      fontSize={12.5}
    />
  );
}
