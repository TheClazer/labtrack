import { useEffect, useState } from 'react';
import GradientASCII from '../components/reactbits/GradientASCII';
import StaggeredText from '../components/reactbits/StaggeredText';
import { Wordmark } from '../components/Shell';
import { api } from '../lib/api';
import { useAuth } from '../lib/auth';
import { cap } from '../lib/format';

const ROLE_NOTE = {
  admin: 'Manages labs, equipment, people and parts',
  incharge: 'Assigns and closes faults for one lab',
  technician: 'Works on assigned repairs',
  faculty: 'Reports faults',
  lab_assistant: 'Reports faults',
  student: 'Reports faults',
};

export default function Login() {
  const { signIn } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [demo, setDemo] = useState([]);

  useEffect(() => { api('/api/auth/demo-accounts', { quiet: true }).then(setDemo).catch(() => {}); }, []);

  const submit = async e => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(email, password);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-[1.15fr_1fr] bg-surface">
      <div className="relative min-h-[46vh] lg:min-h-0 bg-[#eaf2f2] overflow-hidden">
        <GradientASCII
          colors={['#0b4f5c', '#eef4f3', '#9fd0d6', '#e8952a']}
          shape="horizon"
          characters=" .:-=+*x#%@"
          cellSize={16}
          density={0.78}
          glow={0.15}
          flicker={0.15}
          lightMode
          fontFamily='"Geist Mono Variable", ui-monospace, monospace'
        />
        <div className="absolute inset-x-0 top-0 p-10"><Wordmark className="text-[17px]" /></div>
        <div className="absolute inset-x-0 bottom-0 p-10 pr-16">
          <StaggeredText
            as="h1"
            text="Every fault, every repair, on record."
            className="text-[44px] leading-[1.05] font-semibold text-ink max-w-[16ch]"
            delay={70}
          />
          <p className="mt-4 text-graphite max-w-[46ch]">
            Equipment failure and repair records for the college laboratories, kept in MySQL and MongoDB.
          </p>
        </div>
      </div>

      <div className="flex items-center justify-center p-6 sm:p-10">
        <div className="w-full max-w-[380px]">
          <div className="lg:hidden mb-10"><Wordmark className="text-[17px]" /></div>
          <h2 className="text-[24px] font-semibold">Sign in</h2>
          <p className="text-graphite mt-1 mb-7">Use your LabTrack account.</p>
          <form onSubmit={submit} className="space-y-4">
            <label className="block">
              <span className="label">Email</span>
              <input className="field" type="email" autoComplete="username" required value={email} onChange={e => setEmail(e.target.value)} />
            </label>
            <label className="block">
              <span className="label">Password</span>
              <input className="field" type="password" autoComplete="current-password" required value={password} onChange={e => setPassword(e.target.value)} />
            </label>
            {error && <p className="text-fault text-[14px]" role="alert">{error}</p>}
            <button className="btn-primary w-full h-10" disabled={busy}>{busy ? 'Signing in…' : 'Sign in'}</button>
          </form>

          {demo.length > 0 && (
            <div className="mt-10">
              <p className="text-[13px] text-muted mb-2">Sample accounts in the seeded database. Pick one to fill the email in.</p>
              <ul className="divide-y divide-rule border-y border-rule">
                {demo.map(d => (
                  <li key={d.role}>
                    <button
                      type="button"
                      className="w-full flex items-baseline justify-between gap-3 py-2.5 text-left hover:text-signal"
                      onClick={() => { setEmail(d.email); setError(null); }}
                    >
                      <span>
                        <span className="text-[14px] font-medium">{cap(d.role)}</span>
                        <span className="block text-[12.5px] text-muted">{ROLE_NOTE[d.role]}</span>
                      </span>
                      <span className="mono text-muted truncate max-w-[52%]">{d.email}</span>
                    </button>
                  </li>
                ))}
              </ul>
              <p className="text-[12.5px] text-muted mt-2">The sample password is in the project README.</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
