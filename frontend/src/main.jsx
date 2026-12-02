import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import './index.css';
import { AuthProvider, useAuth } from './lib/auth';
import { Loading, ToastProvider } from './components/ui';
import Shell from './components/Shell';
import Login from './pages/Login';
import Overview from './pages/Overview';
import EquipmentList from './pages/EquipmentList';
import EquipmentDetail from './pages/EquipmentDetail';
import Faults from './pages/Faults';
import FaultDetail from './pages/FaultDetail';
import ReportFault from './pages/ReportFault';
import Jobs from './pages/Jobs';
import Database from './pages/Database';
import QueryLab from './pages/QueryLab';
import Rules from './pages/Rules';
import Admin from './pages/Admin';

function Gate() {
  const { user, ready } = useAuth();
  if (!ready) return <Loading label="Opening LabTrack" />;
  if (!user) return <Login />;
  return (
    <Routes>
      <Route element={<Shell />}>
        <Route index element={<Overview />} />
        <Route path="equipment" element={<EquipmentList />} />
        <Route path="equipment/:id" element={<EquipmentDetail />} />
        <Route path="faults" element={<Faults />} />
        <Route path="faults/:id" element={<FaultDetail />} />
        <Route path="report" element={<ReportFault />} />
        <Route path="jobs" element={<Jobs />} />
        <Route path="database" element={<Database />} />
        <Route path="query-lab" element={<QueryLab />} />
        <Route path="rules" element={<Rules />} />
        <Route path="admin" element={<Admin />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <Gate />
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  </StrictMode>,
);
