import { useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import AuthPage from './features/auth/AuthPage';
import { currentSession, signOut } from './features/auth/authService';
import LandingPage from './pages/landing/LandingPage';

// Start each new page at the top (the landing page's #anchors still work).
function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

// Temporary page until the real dashboard is built.
function DashboardPlaceholder() {
  const navigate = useNavigate();
  const user = currentSession();
  if (!user) return <Navigate to="/login" replace />;
  return (
    <main style={{ fontFamily: 'system-ui, sans-serif', padding: 40 }}>
      <h1>Hi {user.name}</h1>
      <p>
        Signed in for {user.business}. Approval status: {user.approvalStatus}.
      </p>
      <button
        onClick={() => {
          signOut();
          navigate('/');
        }}
      >
        Sign out
      </button>
    </main>
  );
}

export function AppRoutes() {
  return (
    <>
      <ScrollToTop />
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<AuthPage initialMode="signin" />} />
        <Route path="/register" element={<AuthPage initialMode="register" />} />
        <Route path="/dashboard" element={<DashboardPlaceholder />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
