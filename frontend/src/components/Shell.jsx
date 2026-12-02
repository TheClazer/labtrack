import { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { isLabUser, useAuth } from '../lib/auth';
import { cap } from '../lib/format';
import SqlDrawer from './SqlDrawer';

export function Wordmark({ className = '' }) {
  return (
    <span className={`inline-flex items-center gap-2 font-semibold tracking-tight ${className}`}>
      <svg viewBox="0 0 32 32" className="size-6" aria-hidden="true">
        <rect width="32" height="32" rx="7" fill="#0B4F5C" />
        <rect x="7" y="9" width="3" height="14" rx="1.5" fill="#00809A" />
        <rect x="12.5" y="9" width="3" height="14" rx="1.5" fill="#fff" />
        <rect x="18" y="9" width="3" height="14" rx="1.5" fill="#fff" />
        <rect x="23.5" y="9" width="3" height="14" rx="1.5" fill="#E8952A" />
      </svg>
      LabTrack
    </span>
  );
}

export default function Shell() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [menu, setMenu] = useState(false);

  const nav = [
    ['/', 'Overview', true],
    ['/equipment', 'Equipment', true],
    ['/faults', 'Faults', true],
    ['/jobs', 'My jobs', user?.role === 'technician'],
    ['/database', 'Database', true],
    ['/query-lab', 'Query lab', true],
    ['/rules', 'Rules', true],
    ['/admin', 'Admin', user?.role === 'admin'],
  ].filter(n => n[2]);

  return (
    <div className="min-h-screen flex flex-col">
      <header className="sticky top-0 z-30 bg-petrol text-white">
        <div className="max-w-[1240px] mx-auto px-5 h-14 flex items-center gap-6">
          <NavLink to="/" className="shrink-0"><Wordmark /></NavLink>
          <nav className="flex-1 flex items-stretch self-stretch gap-1 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden" aria-label="Main">
            {nav.map(([to, label]) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                className={({ isActive }) =>
                  `px-2.5 inline-flex items-center text-[14px] whitespace-nowrap border-b-[3px] transition-colors ${
                    isActive ? 'border-saffron text-white font-medium' : 'border-transparent text-white/65 hover:text-white'
                  }`
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
          <button className="btn-saffron h-8 hidden sm:inline-flex" onClick={() => navigate('/report')}>Report a fault</button>
          <div className="relative">
            <button
              className="flex items-center gap-2 h-8 pl-1 pr-2 rounded-md hover:bg-white/10"
              onClick={() => setMenu(m => !m)}
              aria-expanded={menu}
            >
              <span className="size-7 rounded-full bg-white/15 text-white text-[12px] font-semibold grid place-items-center">
                {user?.name?.split(' ').map(p => p[0]).slice(0, 2).join('')}
              </span>
              <span className="hidden md:block text-left leading-tight">
                <span className="block text-[13px] font-medium">{user?.name}</span>
                <span className="block text-[11.5px] text-white/60">{cap(user?.role)}</span>
              </span>
            </button>
            {menu && (
              <div className="absolute right-0 mt-1 w-56 panel shadow-lg p-1 text-[14px] text-ink" onMouseLeave={() => setMenu(false)}>
                <p className="px-3 py-2 text-muted text-[12.5px] truncate">{user?.email}</p>
                {isLabUser(user) && (
                  <button className="w-full text-left px-3 py-2 rounded hover:bg-wash" onClick={() => { setMenu(false); navigate('/faults?mine=1'); }}>
                    My reports
                  </button>
                )}
                <button className="w-full text-left px-3 py-2 rounded hover:bg-wash" onClick={signOut}>Sign out</button>
              </div>
            )}
          </div>
        </div>
      </header>
      <main className="flex-1 w-full max-w-[1240px] mx-auto px-5 py-8">
        <Outlet />
      </main>
      <SqlDrawer />
    </div>
  );
}
