import { createContext, useContext, useEffect, useState } from 'react';
import { Link, NavLink, Navigate, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { AuthUser, currentSession, signOut } from '../auth/authService';
import { MOCK_MODE } from './dashboardApi';
import { Icon, Toggle, ToastProvider } from './ui';
import './dashboard.css';

interface DashboardState {
  user: AuthUser;
  approved: boolean;
  showTest: boolean;
  setShowTest: (v: boolean) => void;
}

const Ctx = createContext<DashboardState | null>(null);
export function useDashboard() {
  const v = useContext(Ctx);
  if (!v) throw new Error('useDashboard must be used inside DashboardLayout');
  return v;
}

const NAV: { group: string; items: { to: string; label: string; icon: string; dev?: boolean }[] }[] = [
  { group: '', items: [{ to: '/dashboard', label: 'Overview', icon: 'overview' }] },
  {
    group: 'Developers',
    items: [
      { to: '/dashboard/api-keys', label: 'API keys', icon: 'keys', dev: true },
      { to: '/dashboard/webhooks', label: 'Webhooks', icon: 'webhooks', dev: true },
      { to: '/dashboard/logs', label: 'API logs', icon: 'logs', dev: true },
      { to: '/dashboard/docs', label: 'Docs', icon: 'docs' },
    ],
  },
  {
    group: 'Business',
    items: [
      { to: '/dashboard/aerrands', label: 'Aerrands', icon: 'aerrands' },
      { to: '/dashboard/wallet', label: 'Wallet', icon: 'wallet' },
      { to: '/dashboard/settings', label: 'Settings', icon: 'settings' },
    ],
  },
];

const TEST_KEY = 'pk-show-test';

export default function DashboardLayout() {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [user, setUser] = useState<AuthUser | null | undefined>(undefined);
  const [menuOpen, setMenuOpen] = useState(false);
  const [previewApproved, setPreviewApproved] = useState(false);
  const [showTest, setShowTestState] = useState(() => {
    try {
      return localStorage.getItem(TEST_KEY) !== '0';
    } catch {
      return true;
    }
  });

  // Works whether currentSession() returns a user or a Promise of one.
  useEffect(() => {
    Promise.resolve(currentSession())
      .then((u) => setUser(u ?? null))
      .catch(() => setUser(null));
  }, []);

  useEffect(() => setMenuOpen(false), [pathname]);

  function setShowTest(v: boolean) {
    setShowTestState(v);
    try {
      localStorage.setItem(TEST_KEY, v ? '1' : '0');
    } catch {
      /* ignore */
    }
  }

  async function handleSignOut() {
    await Promise.resolve(signOut());
    navigate('/');
  }

  if (user === undefined) return <div className="db-boot" aria-busy="true" />;
  if (!user) return <Navigate to="/login" replace />;

  const approved = user.approvalStatus === 'approved' || previewApproved;
  const initials = user.name
    .split(' ')
    .map((p) => p[0])
    .slice(0, 2)
    .join('')
    .toUpperCase();

  return (
    <ToastProvider>
      <Ctx.Provider value={{ user, approved, showTest, setShowTest }}>
        <div className={`db${menuOpen ? ' is-menu' : ''}`}>
          <aside className="db-side" aria-label="Dashboard">
            <Link to="/" className="db-logo" aria-label="Aerrand home">
              <svg viewBox="0 0 32 32" aria-hidden="true">
                <path d="M6 22c4-10 9-15 15-16-3 4-4 8-2 12 2 5 6 6 8 5-3 4-9 5-13 2-3-2-5-3-8-3z" />
                <circle cx="22" cy="10" r="3" />
              </svg>
              <span>aerrand</span>
              <em>developers</em>
            </Link>

            <nav className="db-nav">
              {NAV.map((section) => (
                <div key={section.group || 'main'} className="db-nav-group">
                  {section.group && <p className="db-nav-label">{section.group}</p>}
                  {section.items.map((item) => (
                    <NavLink key={item.to} to={item.to} end={item.to === '/dashboard'} className="db-nav-link">
                      <Icon name={item.icon} />
                      <span>{item.label}</span>
                      {item.dev && !approved && (
                        <svg className="db-lock" viewBox="0 0 16 16" aria-label="Needs approval">
                          <path d="M4 7V5a4 4 0 0 1 8 0v2M3 7h10v7H3z" />
                        </svg>
                      )}
                    </NavLink>
                  ))}
                </div>
              ))}
            </nav>

            <div className="db-side-foot">
              <div className="db-who">
                <span className="db-avatar" aria-hidden="true">
                  {initials}
                </span>
                <span className="db-who-text">
                  <strong>{user.business}</strong>
                  <small>{user.email}</small>
                </span>
              </div>
              <button type="button" className="db-nav-link db-signout" onClick={handleSignOut}>
                <Icon name="signout" />
                <span>Sign out</span>
              </button>
            </div>
          </aside>

          <div className="db-scrim" onClick={() => setMenuOpen(false)} aria-hidden="true" />

          <div className="db-main">
            <header className="db-top">
              <button type="button" className="db-icon-btn db-menu-btn" aria-label="Open menu" aria-expanded={menuOpen} onClick={() => setMenuOpen((v) => !v)}>
                <Icon name="menu" />
              </button>
              <div className="db-top-title">
                <strong>{user.business}</strong>
                <span className={`db-status db-status--${approved ? 'ok' : 'wait'}`}>{approved ? 'Approved' : 'Pending approval'}</span>
              </div>
              <Toggle checked={showTest} onChange={setShowTest} label="Show test data" />
            </header>

            {!approved && (
              <div className="db-banner" role="status">
                <img src={`${import.meta.env.BASE_URL}media/3d/stopwatch.webp`} alt="" width={40} height={40} />
                <div>
                  <strong>Your business is waiting for approval</strong>
                  <p>
                    Aerrand checks every business before it can use the API. You can explore the dashboard and read the docs now. API keys and
                    webhooks unlock once you’re approved. We’ll email {user.email}.
                  </p>
                </div>
                {MOCK_MODE && (
                  <button type="button" className="db-btn db-btn--ghost db-btn--sm" onClick={() => setPreviewApproved(true)}>
                    Preview as approved
                  </button>
                )}
              </div>
            )}

            <main className="db-content" id="db-content">
              <Outlet />
            </main>
          </div>
        </div>
      </Ctx.Provider>
    </ToastProvider>
  );
}
