import { Navigate, Route, Routes } from 'react-router-dom';
import { RequireAuth } from './components/auth/RequireAuth';
import { ControlRoomAuditPage } from './pages/ControlRoomAuditPage';
import { EmployeeCaseViewPage } from './pages/EmployeeCaseViewPage';
import { HomePage } from './pages/HomePage';
import { LoginPage } from './pages/LoginPage';
import { NewRegistrationPage } from './pages/NewRegistrationPage';
import { SupplierCaseStatusPage } from './pages/SupplierCaseStatusPage';
import { SupplierRegistrationPage } from './pages/SupplierRegistrationPage';

function guarded(element: React.ReactNode) {
  return <RequireAuth>{element}</RequireAuth>;
}

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/" element={guarded(<HomePage />)} />
      <Route path="/supplier/cases/new" element={guarded(<NewRegistrationPage />)} />
      <Route path="/supplier/cases/:caseId/registration" element={guarded(<SupplierRegistrationPage />)} />
      <Route path="/supplier/cases/:caseId/status" element={guarded(<SupplierCaseStatusPage />)} />
      <Route path="/staff/cases/:caseId" element={guarded(<EmployeeCaseViewPage />)} />
      <Route path="/staff/control-room" element={guarded(<ControlRoomAuditPage />)} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
