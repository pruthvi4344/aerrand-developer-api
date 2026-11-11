// Dashboard data layer.
//
// API keys call the real backend. Everything else is still MOCKED with in-memory sample data.
// To connect the backend, replace each body with a call to the endpoint named in its comment
// (TRD FR-UI-08). Keep the function names and return types so the pages do not change.

import type {
  Aerrand,
  AppNotification,
  ApiKey,
  ApiLog,
  CreateKeyInput,
  CreatedKey,
  Environment,
  Wallet,
  WebhookDelivery,
  WebhookEndpoint,
  WebhookEvent,
} from './types';
import { getToken } from '../auth/authService';

const wait = (ms = 450) => new Promise<void>((r) => setTimeout(r, ms));
const ago = (mins: number) => new Date(Date.now() - mins * 60_000).toISOString();
const uid = (p: string) => `${p}_${Math.random().toString(36).slice(2, 10)}`;

const BASE62 = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz';
function randomBase62(len: number) {
  const bytes = new Uint8Array(len);
  crypto.getRandomValues(bytes);
  return Array.from(bytes, (b) => BASE62[b % 62]).join('');
}

/* ---------------- Sample data ---------------- */





const wallet: Wallet = {
  balance: 489.38,
  currency: 'CAD',
  pendingTopups: 0,
  transactions: [
    { id: 'wt_5', type: 'aerrand_charge', amount: -12.15, at: ago(6), reference: 'aer_d4410a9c' },
    { id: 'wt_4', type: 'aerrand_refund', amount: 7.8, at: ago(60 * 25), reference: 'aer_0f11c2ee' },
    { id: 'wt_3', type: 'aerrand_charge', amount: -9.8, at: ago(60 * 26), reference: 'aer_0f11c2ee' },
    { id: 'wt_2', type: 'aerrand_charge', amount: -21.0, at: ago(60 * 50), reference: 'aer_a91b02e4' },
    { id: 'wt_1', type: 'topup', amount: 500, at: ago(60 * 24 * 7), reference: 'Stripe top-up' },
  ],
};

/* ---------------- API keys (real backend) ---------------- */

// Calls our Django backend with the signed-in user's login token.
async function backend(path: string, options: RequestInit = {}) {
  let response: Response;
  try {
    response = await fetch(path, {
      ...options,
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${getToken() ?? ''}`, ...options.headers },
    });
  } catch {
    throw new Error('Cannot reach the server. Check that the backend is running.');
  }
  if (response.status === 204) return null;
  const body = await response.json().catch(() => null);
  if (!response.ok) {
    // DRF errors look like {"detail": "..."} or {"field": ["..."]}.
    const first = body && (body.detail ?? Object.values(body).flat()[0]);
    throw new Error(typeof first === 'string' ? first : 'Something went wrong. Try again.');
  }
  return body;
}

// GET /v1/api-keys/
export async function listKeys(): Promise<ApiKey[]> {
  return backend('/v1/api-keys/');
}

// POST /v1/api-keys/   (returns the full key exactly once)
export async function createKey(input: CreateKeyInput): Promise<CreatedKey> {
  return backend('/v1/api-keys/', {
    method: 'POST',
    body: JSON.stringify({
      name: input.name.trim(),
      environment: input.environment,
      scopes: input.scopes,
      expires_in_days: input.expiresInDays,
    }),
  });
}

// POST /v1/api-keys/<id>/rotate/   (old key keeps working for 24 hours)
export async function rotateKey(id: string): Promise<CreatedKey> {
  return backend(`/v1/api-keys/${id}/rotate/`, { method: 'POST' });
}

// DELETE /v1/api-keys/<id>/   (immediate and permanent)
export async function revokeKey(id: string): Promise<void> {
  await backend(`/v1/api-keys/${id}/`, { method: 'DELETE' });
}

// Password check before create / rotate / revoke (TRD SEC-06).
// POST /v1/auth/confirm-password/
export async function confirmPassword(password: string): Promise<void> {
  await backend('/v1/auth/confirm-password/', { method: 'POST', body: JSON.stringify({ password }) });
}

/* ---------------- Webhooks (real) ---------------- */

// GET /v1/dashboard/webhooks/
export async function listEndpoints(): Promise<WebhookEndpoint[]> {
  return backend('/v1/dashboard/webhooks/');
}

// POST /v1/dashboard/webhooks/   (returns the signing secret once)
export async function createEndpoint(input: { url: string; description: string; events: WebhookEvent[] | ['*'] }): Promise<{ endpoint: WebhookEndpoint; secret: string }> {
  return backend('/v1/dashboard/webhooks/', { method: 'POST', body: JSON.stringify(input) });
}

// PATCH /v1/dashboard/webhooks/<id>/
export async function setEndpointEnabled(id: string, enabled: boolean): Promise<void> {
  await backend(`/v1/dashboard/webhooks/${id}/`, { method: 'PATCH', body: JSON.stringify({ enabled }) });
}

// DELETE /v1/dashboard/webhooks/<id>/
export async function deleteEndpoint(id: string): Promise<void> {
  await backend(`/v1/dashboard/webhooks/${id}/`, { method: 'DELETE' });
}

// POST /v1/dashboard/webhooks/<id>/test/   (sends a "webhook.test" event right now)
export async function sendTestEvent(id: string): Promise<WebhookDelivery> {
  return backend(`/v1/dashboard/webhooks/${id}/test/`, { method: 'POST' });
}

// GET /v1/dashboard/webhooks/<id>/deliveries/   (every send attempt, newest first)
export async function listDeliveries(id: string): Promise<WebhookDelivery[]> {
  return backend(`/v1/dashboard/webhooks/${id}/deliveries/`);
}

// POST /v1/dashboard/webhooks/attempts/<attempt_id>/resend/
export async function redeliver(_endpointId: string, delivery: WebhookDelivery): Promise<WebhookDelivery> {
  return backend(`/v1/dashboard/webhooks/attempts/${delivery.id}/resend/`, { method: 'POST' });
}

/* ---------------- Aerrands, logs, wallet ---------------- */

// GET /v1/dashboard/errands/   (real: this business's deliveries, newest first)
export async function listAerrands(showTest: boolean): Promise<Aerrand[]> {
  return backend(`/v1/dashboard/errands/?test=${showTest}`);
}

// POST /v1/dashboard/errands/<id>/simulate/   (test deliveries: a pretend driver delivers it)
export async function simulateAerrand(id: string): Promise<Aerrand> {
  return backend(`/v1/dashboard/errands/${id}/simulate/`, { method: 'POST' });
}

/* ---------------- Notifications (the bell) ---------------- */

// GET /v1/dashboard/notifications/
export async function listNotifications(showTest: boolean): Promise<{ unread: number; items: AppNotification[] }> {
  return backend(`/v1/dashboard/notifications/?test=${showTest}`);
}

// POST /v1/dashboard/notifications/read/   (the bell was opened)
export async function markNotificationsRead(showTest: boolean): Promise<void> {
  await backend(`/v1/dashboard/notifications/read/?test=${showTest}`, { method: 'POST' });
}

export interface LogFilters {
  errorsOnly?: boolean;
  keyPrefix?: string; // e.g. "aer_test_7Kc2Qm"
  day?: string; // "2026-11-10", a day in the viewer's own time zone
}

// GET /v1/api-logs/   (real: every request made with this business's API keys, last 7 days)
export async function listLogs(environment: Environment | 'all', filters: LogFilters = {}): Promise<ApiLog[]> {
  const params = new URLSearchParams();
  if (environment !== 'all') params.set('environment', environment);
  if (filters.errorsOnly) params.set('errors', 'true');
  if (filters.keyPrefix) params.set('key', filters.keyPrefix);
  if (filters.day) {
    const start = new Date(`${filters.day}T00:00:00`); // midnight, local time
    const end = new Date(start.getTime() + 86_400_000);
    params.set('from', start.toISOString());
    params.set('to', end.toISOString());
  }
  return backend(`/v1/api-logs/?${params}`);
}

// GET wallet for the signed-in business (dashboard wallet endpoint)
export async function getWallet(): Promise<Wallet> {
  await wait();
  return { ...wallet, transactions: [...wallet.transactions] };
}
