import { useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import AuthPage from './features/auth/AuthPage';
import DashboardLayout from './features/dashboard/DashboardLayout';
import AerrandsPage from './features/dashboard/pages/AerrandsPage';
import ApiKeysPage from './features/dashboard/pages/ApiKeysPage';
import DocsPage from './features/dashboard/pages/DocsPage';
import LogsPage from './features/dashboard/pages/LogsPage';
import OverviewPage from './features/dashboard/pages/OverviewPage';
import SettingsPage from './features/dashboard/pages/SettingsPage';
import WalletPage from './features/dashboard/pages/WalletPage';
import WebhooksPage from './features/dashboard/pages/WebhooksPage';
import LandingPage from './pages/landing/LandingPage';

// Start each new page at the top (the landing page's #anchors still work).
function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

export function AppRoutes() {
  return (
    <>
      <ScrollToTop />
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<AuthPage initialMode="signin" />} />
        <Route path="/register" element={<AuthPage initialMode="register" />} />
        {/* DashboardLayout redirects to /login when nobody is signed in. */}
        <Route path="/dashboard" element={<DashboardLayout />}>
          <Route index element={<OverviewPage />} />
          <Route path="api-keys" element={<ApiKeysPage />} />
          <Route path="webhooks" element={<WebhooksPage />} />
          <Route path="logs" element={<LogsPage />} />
          <Route path="docs" element={<DocsPage />} />
          <Route path="aerrands" element={<AerrandsPage />} />
          <Route path="wallet" element={<WalletPage />} />
          <Route path="settings" element={<SettingsPage />} />
        </Route>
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
