// Shapes follow the Aerrand Developer API TRD (sections 5.1, 5.9, 5.13 and 6).

export type Environment = 'live' | 'test';

export const SCOPES = [
  { id: 'quotes:read', label: 'Get quotes', hint: 'Price a route before booking' },
  { id: 'aerrands:read', label: 'Read aerrands', hint: 'List, view and track deliveries' },
  { id: 'aerrands:write', label: 'Create and update aerrands', hint: 'Book new deliveries and change them afterwards' },
  { id: 'aerrands:cancel', label: 'Cancel aerrands', hint: 'Cancel and get a refund to your wallet' },
  { id: 'wallet:read', label: 'Read wallet', hint: 'See balance and transactions' },
  { id: 'webhooks:manage', label: 'Manage webhooks', hint: 'Add, change and test endpoints' },
] as const;

export type Scope = (typeof SCOPES)[number]['id'];

export type KeyStatus = 'active' | 'rotating' | 'revoked' | 'expired';

export interface ApiKey {
  id: string;
  name: string;
  prefix: string; // e.g. aer_live_7Kc2Qm
  environment: Environment;
  scopes: Scope[];
  status: KeyStatus;
  createdAt: string;
  lastUsedAt: string | null;
  expiresAt: string | null;
}

export interface CreateKeyInput {
  name: string;
  environment: Environment;
  scopes: Scope[];
  expiresInDays: number | null;
}

export interface CreatedKey {
  key: ApiKey;
  secret: string; // full key, shown once
}

export const WEBHOOK_EVENTS = [
  'aerrand.created',
  'aerrand.paid',
  'aerrand.searching',
  'aerrand.accepted',
  'aerrand.arrived_at_pickup',
  'aerrand.picked_up',
  'aerrand.in_transit',
  'aerrand.stop_delivered',
  'aerrand.delivered',
  'aerrand.cancelled',
  'aerrand.payment_expired',
] as const;

export type WebhookEvent = (typeof WEBHOOK_EVENTS)[number];

export interface WebhookEndpoint {
  id: string;
  url: string;
  description: string;
  events: WebhookEvent[] | ['*'];
  enabled: boolean;
  disabledReason: string | null;
  lastDelivery: { at: string; status: number } | null;
  createdAt: string;
}

export interface WebhookDelivery {
  id: string;
  eventId: string;
  type: WebhookEvent;
  status: number | null; // null = timed out
  latencyMs: number;
  attempt: number;
  at: string;
  testMode: boolean;
}

// Same values the backend stores on api_errands.
export type AerrandStatus =
  | 'pending_payment'
  | 'pending'
  | 'accepted'
  | 'arrived'
  | 'picked_up'
  | 'in_transit'
  | 'arrived_dropoff'
  | 'delivered'
  | 'cancelled';

export interface Aerrand {
  id: string;
  channel: 'api' | 'business';
  externalReference: string | null;
  status: AerrandStatus;
  pickup: string;
  dropoff: string;
  stops: number;
  total: number;
  createdAt: string;
  testMode: boolean;
  driver: string | null;
  timeline: { status: AerrandStatus; at: string }[];
  customer: string | null; // receiver at the drop-off
  items: string | null; // e.g. "Shoes (small)" or "2 x medium"
  vehicle: string | null;
  keyName: string | null; // the API key that booked it
  keyPrefix: string | null;
}

export interface ApiLog {
  id: string; // request id
  at: string;
  method: 'GET' | 'POST' | 'PUT' | 'DELETE' | 'PATCH';
  path: string;
  status: number;
  errorCode: string | null; // e.g. "insufficient_scope" when the request failed
  latencyMs: number;
  keyPrefix: string;
  environment: Environment;
}

export interface WalletTransaction {
  id: string;
  type: 'topup' | 'aerrand_charge' | 'aerrand_refund';
  amount: number;
  at: string;
  reference: string;
}

export interface Wallet {
  balance: number;
  currency: 'CAD';
  pendingTopups: number;
  transactions: WalletTransaction[];
}
