// Dashboard data layer.
//
// API keys call the real backend. Everything else is still MOCKED with in-memory sample data.
// To connect the backend, replace each body with a call to the endpoint named in its comment
// (TRD FR-UI-08). Keep the function names and return types so the pages do not change.

import type {
  Aerrand,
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

let endpoints: WebhookEndpoint[] = [
  {
    id: 'we_1',
    url: 'https://acme-store.example/hooks/aerrand',
    description: 'Order status updates for the storefront',
    events: ['*'],
    enabled: true,
    disabledReason: null,
    lastDelivery: { at: ago(3), status: 200 },
    createdAt: ago(60 * 24 * 5),
  },
];

const deliveries: Record<string, WebhookDelivery[]> = {
  we_1: [
    { id: 'wd_6', eventId: 'evt_9f1c', type: 'aerrand.delivered', status: 200, latencyMs: 73, attempt: 1, at: ago(3), testMode: true },
    { id: 'wd_5', eventId: 'evt_8e2b', type: 'aerrand.in_transit', status: 200, latencyMs: 66, attempt: 1, at: ago(12), testMode: true },
    { id: 'wd_4', eventId: 'evt_7d3a', type: 'aerrand.picked_up', status: 200, latencyMs: 70, attempt: 2, at: ago(19), testMode: true },
    { id: 'wd_3', eventId: 'evt_7d3a', type: 'aerrand.picked_up', status: 503, latencyMs: 1010, attempt: 1, at: ago(20), testMode: true },
    { id: 'wd_2', eventId: 'evt_6c49', type: 'aerrand.accepted', status: 200, latencyMs: 77, attempt: 1, at: ago(31), testMode: true },
    { id: 'wd_1', eventId: 'evt_5b58', type: 'aerrand.paid', status: 200, latencyMs: 61, attempt: 1, at: ago(33), testMode: true },
  ],
};

const timeline = (steps: Aerrand['status'][], start: number) =>
  steps.map((status, i) => ({ status, at: ago(start - i * 7) }));

const aerrands: Aerrand[] = [
  {
    id: 'aer_b7b6a4b2',
    channel: 'api',
    externalReference: 'ORDER-1001',
    status: 'delivered',
    pickup: 'Acme Warehouse, 3200 Deziel Dr',
    dropoff: '401 Sunset Ave, Windsor',
    stops: 1,
    total: 10.62,
    createdAt: ago(40),
    testMode: true,
    driver: 'Alex M.',
    timeline: timeline(['searching', 'accepted', 'picked_up', 'in_transit', 'delivered'], 36),
  },
  {
    id: 'aer_c19e27d0',
    channel: 'api',
    externalReference: 'ORDER-1002',
    status: 'in_transit',
    pickup: 'Acme Warehouse, 3200 Deziel Dr',
    dropoff: '1550 Ouellette Ave, Windsor',
    stops: 2,
    total: 18.4,
    createdAt: ago(22),
    testMode: true,
    driver: 'Priya S.',
    timeline: timeline(['searching', 'accepted', 'picked_up', 'in_transit'], 20),
  },
  {
    id: 'aer_d4410a9c',
    channel: 'business',
    externalReference: null,
    status: 'searching',
    pickup: '25 Pitt St W, Windsor',
    dropoff: '2600 Howard Ave, Windsor',
    stops: 1,
    total: 12.15,
    createdAt: ago(6),
    testMode: false,
    driver: null,
    timeline: timeline(['searching'], 5),
  },
  {
    id: 'aer_e08f3b11',
    channel: 'api',
    externalReference: 'ORDER-0998',
    status: 'cancelled',
    pickup: 'Acme Warehouse, 3200 Deziel Dr',
    dropoff: '880 University Ave W, Windsor',
    stops: 1,
    total: 9.8,
    createdAt: ago(60 * 26),
    testMode: true,
    driver: null,
    timeline: timeline(['searching', 'cancelled'], 60 * 26 - 2),
  },
];

const PATHS = ['/v1/quotes', '/v1/aerrands', '/v1/aerrands/aer_b7b6a4b2', '/v1/me', '/v1/wallet', '/v1/aerrands/aer_c19e27d0/tracking'];
const logs: ApiLog[] = Array.from({ length: 36 }, (_, i) => {
  const path = PATHS[i % PATHS.length];
  const method: ApiLog['method'] = path === '/v1/quotes' || path === '/v1/aerrands' ? 'POST' : 'GET';
  const status = i === 4 ? 401 : i === 11 ? 422 : i === 17 ? 429 : i === 23 ? 402 : method === 'POST' && path === '/v1/aerrands' ? 201 : 200;
  return {
    id: `req_${(91234 - i * 37).toString(36)}${i}`,
    at: ago(i * 41 + 2),
    method,
    path,
    status,
    latencyMs: 40 + ((i * 53) % 260),
    keyPrefix: i % 3 === 0 ? 'aer_test_Xv9pT4' : 'aer_test_7Kc2Qm',
    environment: 'test',
  };
});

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

/* ---------------- Webhooks ---------------- */

// GET /custom-user/webhooks/
export async function listEndpoints(): Promise<WebhookEndpoint[]> {
  await wait();
  return [...endpoints];
}

// POST /custom-user/webhooks/   (returns the signing secret once)
export async function createEndpoint(input: { url: string; description: string; events: WebhookEvent[] | ['*'] }): Promise<{ endpoint: WebhookEndpoint; secret: string }> {
  await wait(700);
  if (!/^https:\/\//i.test(input.url)) throw new Error('Webhook URLs must start with https://');
  if (endpoints.length >= 5) throw new Error('You can add up to 5 endpoints.');
  const endpoint: WebhookEndpoint = {
    id: uid('we'),
    url: input.url.trim(),
    description: input.description.trim(),
    events: input.events,
    enabled: true,
    disabledReason: null,
    lastDelivery: null,
    createdAt: new Date().toISOString(),
  };
  endpoints = [...endpoints, endpoint];
  deliveries[endpoint.id] = [];
  return { endpoint, secret: `aer_whsec_${randomBase62(40)}` };
}

// PATCH /custom-user/webhooks/<id>/
export async function setEndpointEnabled(id: string, enabled: boolean): Promise<void> {
  await wait(300);
  endpoints = endpoints.map((e) => (e.id === id ? { ...e, enabled, disabledReason: enabled ? null : 'disabled_by_user' } : e));
}

// DELETE /custom-user/webhooks/<id>/
export async function deleteEndpoint(id: string): Promise<void> {
  await wait(300);
  endpoints = endpoints.filter((e) => e.id !== id);
}

// POST /custom-user/webhooks/<id>/test/
export async function sendTestEvent(id: string): Promise<WebhookDelivery> {
  await wait(900);
  const d: WebhookDelivery = { id: uid('wd'), eventId: uid('evt'), type: 'aerrand.created', status: 200, latencyMs: 68, attempt: 1, at: new Date().toISOString(), testMode: true };
  deliveries[id] = [d, ...(deliveries[id] ?? [])];
  endpoints = endpoints.map((e) => (e.id === id ? { ...e, lastDelivery: { at: d.at, status: 200 } } : e));
  return d;
}

// GET /custom-user/webhooks/<id>/deliveries/
export async function listDeliveries(id: string): Promise<WebhookDelivery[]> {
  await wait(350);
  return [...(deliveries[id] ?? [])];
}

// POST /v1/events/<event_id>/redeliver  (or a dashboard proxy for it)
export async function redeliver(endpointId: string, delivery: WebhookDelivery): Promise<WebhookDelivery> {
  await wait(800);
  const d: WebhookDelivery = { ...delivery, id: uid('wd'), status: 200, latencyMs: 71, attempt: delivery.attempt + 1, at: new Date().toISOString() };
  deliveries[endpointId] = [d, ...(deliveries[endpointId] ?? [])];
  return d;
}

/* ---------------- Aerrands, logs, wallet ---------------- */

// GET /order/... with channel=business,api  (TRD FR-UI-07)
export async function listAerrands(showTest: boolean): Promise<Aerrand[]> {
  await wait();
  return aerrands.filter((a) => showTest || !a.testMode);
}

// GET /custom-user/api-logs/   (last 7 days)
export async function listLogs(environment: Environment | 'all'): Promise<ApiLog[]> {
  await wait();
  return logs.filter((l) => environment === 'all' || l.environment === environment);
}

// GET wallet for the signed-in business (dashboard wallet endpoint)
export async function getWallet(): Promise<Wallet> {
  await wait();
  return { ...wallet, transactions: [...wallet.transactions] };
}
