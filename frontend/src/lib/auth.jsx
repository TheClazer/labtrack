import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, token } from './api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!token.get()) { setReady(true); return; }
    api('/api/auth/me', { quiet: true }).then(setUser).catch(() => token.set(null)).finally(() => setReady(true));
    const out = () => setUser(null);
    window.addEventListener('labtrack:signed-out', out);
    return () => window.removeEventListener('labtrack:signed-out', out);
  }, []);

  const signIn = useCallback(async (email, password) => {
    const res = await api('/api/auth/login', { method: 'POST', body: { email, password } });
    token.set(res.token);
    setUser(res.user);
    return res.user;
  }, []);

  const signOut = useCallback(() => { token.set(null); setUser(null); }, []);

  const can = useCallback(
    (...roles) => !!user && roles.includes(user.role),
    [user],
  );

  return <AuthContext.Provider value={{ user, ready, signIn, signOut, can }}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);

export const isManager = u => u && ['incharge', 'admin'].includes(u.role);
export const isLabUser = u => u && ['student', 'faculty', 'lab_assistant'].includes(u.role);
