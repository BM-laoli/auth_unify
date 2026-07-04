import { Routes, Route, Navigate } from 'react-router-dom';
import AdminLogin from './pages/AdminLogin';
import AdminChangePassword from './pages/AdminChangePassword';
import UserLogin from './pages/UserLogin';
import DemoHost from './pages/DemoHost';
import Dashboard from './pages/Dashboard';

export default function App() {
  return (
    <Routes>
      <Route path="/admin/login" element={<AdminLogin />} />
      <Route path="/change-password" element={<AdminChangePassword />} />
      <Route path="/login-user" element={<UserLogin />} />
      <Route path="/demo-host" element={<DemoHost />} />
      <Route path="/dashboard/*" element={<Dashboard />} />
      <Route path="*" element={<Navigate to="/admin/login" replace />} />
    </Routes>
  );
}
