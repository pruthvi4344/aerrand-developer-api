// Everything the Aerrand admin page talks to. Admins are rows in the `aerrand_admins`
// collection; the backend checks every request (see backend/accounts/admin_api.py).
//
//   adminSignIn      -> POST  /v1/admin/login/
//   currentAdmin     -> GET   /v1/admin/me/
//   listRequests     -> GET   /v1/admin/verifications/
//   setCheck         -> PATCH /v1/admin/verifications/<id>/
//   approveRequest   -> POST  /v1/admin/verifications/<id>/approve/
//   rejectRequest    -> POST  /v1/admin/verifications/<id>/reject/
//   requestMoreInfo  -> POST  /v1/admin/verifications/<id>/request-info/
//   addNote          -> POST  /v1/admin/verifications/<id>/notes/

import { VerificationRequest as BusinessView } from '../verification/verificationApi';

export { LINKEDIN_RE, onVerificationsChanged } from '../verification/verificationApi';
export type { VerificationStatus } from '../verification/verificationApi';

export interface AdminUser {
  id: string;
  username: string;
  name: string;
}

export interface ReviewChecks {
  nameMatches: boolean;
  worksAtBusiness: boolean;
  profileLooksReal: boolean;
  websiteWorks: boolean;
}

export interface Note {
  id: string;
  author: string;
  text: string;
  at: string;
}

export interface ActivityItem {
  id: string;
  kind: 'submitted' | 'resubmitted' | 'approved' | 'rejected' | 'more_info' | 'note';
  text: string;
  actor: string;
  at: string;
}

// The admin sees the business's request plus private review data.
export interface VerificationRequest extends BusinessView {
  checks: ReviewChecks;
  notes: Note[];
  activity: ActivityItem[];
}

/* ---------------- Sign in ---------------- */

// Kept for this browser session only, separate from any business login.
const TOKEN_KEY = 'pk-admin-token';

function getToken() {
  try {
    return sessionStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

async function adminFetch(path: string, method = 'GET', body?: unknown) {
  let response: Response;
  try {
    response = await fetch(path, {
      method,
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${getToken() ?? ''}` },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error('Cannot reach the server. Check that the backend is running.');
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    // DRF errors look like {"detail": "..."} or {"field": ["..."]}.
    const first = data && (data.detail ?? Object.values(data).flat()[0]);
    throw new Error(typeof first === 'string' ? first : 'Something went wrong. Try again.');
  }
  return data;
}

export async function adminSignIn(username: string, password: string): Promise<AdminUser> {
  const data = await adminFetch('/v1/admin/login/', 'POST', { username: username.trim(), password });
  try {
    sessionStorage.setItem(TOKEN_KEY, data.token);
  } catch {
    /* storage blocked: signed in until the page reloads */
  }
  return data.admin;
}

export async function currentAdmin(): Promise<AdminUser | null> {
  if (!getToken()) return null;
  try {
    return await adminFetch('/v1/admin/me/');
  } catch {
    adminSignOut();
    return null;
  }
}

export function adminSignOut() {
  try {
    sessionStorage.removeItem(TOKEN_KEY);
  } catch {
    /* ignore */
  }
}

/* ---------------- Verification review ---------------- */

export async function listRequests(): Promise<VerificationRequest[]> {
  return adminFetch('/v1/admin/verifications/');
}

export async function setCheck(id: string, key: keyof ReviewChecks, value: boolean): Promise<VerificationRequest> {
  return adminFetch(`/v1/admin/verifications/${id}/`, 'PATCH', { checks: { [key]: value } });
}

export async function approveRequest(id: string): Promise<VerificationRequest> {
  return adminFetch(`/v1/admin/verifications/${id}/approve/`, 'POST', {});
}

export async function rejectRequest(id: string, reason: string): Promise<VerificationRequest> {
  return adminFetch(`/v1/admin/verifications/${id}/reject/`, 'POST', { reason });
}

export async function requestMoreInfo(id: string, message: string): Promise<VerificationRequest> {
  return adminFetch(`/v1/admin/verifications/${id}/request-info/`, 'POST', { message });
}

export async function addNote(id: string, text: string): Promise<VerificationRequest> {
  return adminFetch(`/v1/admin/verifications/${id}/notes/`, 'POST', { text });
}

/* ---------------- Automatic checks shown to the reviewer ---------------- */

const FREE_MAIL = ['gmail.com', 'outlook.com', 'hotmail.com', 'yahoo.com', 'icloud.com', 'live.com', 'aol.com', 'proton.me', 'protonmail.com'];

export function domainOf(url: string) {
  try {
    return new URL(url.startsWith('http') ? url : `https://${url}`).hostname.replace(/^www\./, '').toLowerCase();
  } catch {
    return '';
  }
}

export function emailCheck(email: string, website: string): { tone: 'good' | 'warn' | 'bad'; text: string } {
  const d = email.split('@')[1]?.toLowerCase() ?? '';
  if (FREE_MAIL.includes(d)) return { tone: 'bad', text: `Personal email (${d})` };
  const site = domainOf(website);
  if (site && (d === site || d.endsWith(`.${site}`))) return { tone: 'good', text: 'Work email matches website' };
  return { tone: 'warn', text: site ? `Email domain differs from ${site}` : 'No website to compare' };
}

/* ---------------- Payments (invoice bookings) ---------------- */

export interface UnpaidInvoice {
  errand_id: string;
  business: string;
  reference: string | null;
  dropoff: string;
  stops: number;
  total: string;
  method: string;
  test_mode: boolean;
  created_at: string;
}

export async function listUnpaidInvoices(): Promise<UnpaidInvoice[]> {
  return adminFetch('/v1/admin/payments/');
}

export async function markInvoicePaid(errandId: string): Promise<UnpaidInvoice> {
  return adminFetch(`/v1/admin/payments/${errandId}/mark-paid/`, 'POST', {});
}

/* ---------------- Businesses and overview ---------------- */

export interface AdminBusiness {
  id: string;
  name: string;
  business: string;
  email: string;
  status: 'pending' | 'approved' | 'rejected' | 'suspended';
  activeKeys: number;
  deliveries: number;
  lastApiUse: string | null;
  joinedAt: string;
}

export interface AdminOverview {
  pendingApprovals: number;
  deliveriesToday: number;
  liveDeliveriesToday: number;
  apiCallsToday: number;
  apiErrorsToday: number;
  failedWebhooksToday: number;
  webhooksGivenUp: number;
  suspendedBusinesses: number;
}

export async function listBusinesses(): Promise<AdminBusiness[]> {
  return adminFetch('/v1/admin/businesses/');
}

export async function setSuspended(id: string, suspend: boolean): Promise<AdminBusiness> {
  return adminFetch(`/v1/admin/businesses/${id}/${suspend ? 'suspend' : 'unsuspend'}/`, 'POST', {});
}

export async function getAdminOverview(): Promise<AdminOverview> {
  return adminFetch('/v1/admin/overview/');
}
