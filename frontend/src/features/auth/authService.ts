// Mock authentication for the frontend-first phase.
// Replace these two functions with real API calls once the backend exists:
//   signIn   -> POST /custom-user/sign_in/
//   register -> POST /custom-user/sign_up/
// Demo only: this mock keeps accounts in the browser. Never store real passwords like this.

export type ApprovalStatus = 'approved' | 'pending';

export interface AuthUser {
  name: string;
  email: string;
  business: string;
  approvalStatus: ApprovalStatus;
}

export interface RegisterInput {
  name: string;
  business: string;
  email: string;
  password: string;
}

export const DEMO_ACCOUNT = { email: 'demo@acme.dev', password: 'portkey123' };

const USERS_KEY = 'pk-mock-users';
const SESSION_KEY = 'pk-session';

type StoredUser = AuthUser & { password: string };

const wait = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms));

function loadUsers(): Record<string, StoredUser> {
  try {
    return JSON.parse(localStorage.getItem(USERS_KEY) || '{}');
  } catch {
    return {};
  }
}

function saveUsers(users: Record<string, StoredUser>) {
  try {
    localStorage.setItem(USERS_KEY, JSON.stringify(users));
  } catch {
    /* storage blocked: the mock still works for this page load */
  }
}

function startSession(user: AuthUser, remember: boolean) {
  try {
    const store = remember ? localStorage : sessionStorage;
    store.setItem(SESSION_KEY, JSON.stringify({ user, token: `mock_${Math.random().toString(36).slice(2)}` }));
  } catch {
    /* ignore */
  }
}

export function currentSession(): AuthUser | null {
  try {
    const raw = sessionStorage.getItem(SESSION_KEY) || localStorage.getItem(SESSION_KEY);
    return raw ? (JSON.parse(raw).user as AuthUser) : null;
  } catch {
    return null;
  }
}

export function signOut() {
  try {
    sessionStorage.removeItem(SESSION_KEY);
    localStorage.removeItem(SESSION_KEY);
  } catch {
    /* ignore */
  }
}

export async function signIn(email: string, password: string, remember = false): Promise<AuthUser> {
  await wait(900);
  const key = email.trim().toLowerCase();

  if (key === DEMO_ACCOUNT.email && password === DEMO_ACCOUNT.password) {
    const user: AuthUser = { name: 'Demo Developer', email: key, business: 'Acme Store', approvalStatus: 'approved' };
    startSession(user, remember);
    return user;
  }

  const found = loadUsers()[key];
  if (!found || found.password !== password) {
    throw new Error("That email and password don't match an account. Check them, or use the demo account.");
  }
  const { password: _ignored, ...user } = found;
  startSession(user, remember);
  return user;
}

export async function register(input: RegisterInput): Promise<AuthUser> {
  await wait(1100);
  const key = input.email.trim().toLowerCase();
  const users = loadUsers();

  if (users[key] || key === DEMO_ACCOUNT.email) {
    throw new Error('An account with this email already exists. Sign in instead.');
  }

  // New businesses start as "pending" until Aerrand approves them (matches the TRD approval flow).
  const user: AuthUser = { name: input.name.trim(), email: key, business: input.business.trim(), approvalStatus: 'pending' };
  users[key] = { ...user, password: input.password };
  saveUsers(users);
  startSession(user, false);
  return user;
}
