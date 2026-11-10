import { useEffect, useRef, useMemo, useState } from 'react';
import { listAerrands } from '../dashboardApi';
import { useDashboard } from '../DashboardLayout';
import { Aerrand, AerrandStatus } from '../types';
import { Chip, EmptyState, ErrorBox, Modal, PageHeader, Skeleton, clock, money, useLoad, useToast } from '../ui';

const LABEL: Record<AerrandStatus, string> = {
  pending_payment: 'Waiting for payment',
  pending: 'Finding a driver',
  accepted: 'Driver on the way',
  arrived: 'Driver at pickup',
  picked_up: 'Picked up',
  in_transit: 'On the way',
  arrived_dropoff: 'At drop-off',
  delivered: 'Delivered',
  cancelled: 'Cancelled',
};
const TONE: Record<AerrandStatus, 'good' | 'warn' | 'bad' | 'brand' | 'neutral'> = {
  pending_payment: 'warn',
  pending: 'warn',
  accepted: 'brand',
  arrived: 'brand',
  picked_up: 'brand',
  in_transit: 'brand',
  arrived_dropoff: 'brand',
  delivered: 'good',
  cancelled: 'neutral',
};

const POLL_MS = 15_000; // how often to check for new bookings while this page is open
const SEEN_KEY = 'pk-aerrands-seen'; // when this browser last opened the page

function readSeen(email: string) {
  try {
    return localStorage.getItem(`${SEEN_KEY}:${email}`);
  } catch {
    return null;
  }
}

function writeSeen(email: string, at: string) {
  try {
    localStorage.setItem(`${SEEN_KEY}:${email}`, at);
  } catch {
    /* storage blocked: deliveries just won't be marked new next time */
  }
}

const FILTERS: { id: 'all' | 'active' | 'delivered' | 'cancelled'; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'active', label: 'In progress' },
  { id: 'delivered', label: 'Delivered' },
  { id: 'cancelled', label: 'Cancelled' },
];

export default function AerrandsPage() {
  const { showTest, user } = useDashboard();
  const toast = useToast();
  const { data, setData, loading, error, reload } = useLoad(() => listAerrands(showTest), [showTest]);
  const [filter, setFilter] = useState<(typeof FILTERS)[number]['id']>('all');
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState<Aerrand | null>(null);

  // Deliveries booked since the last visit, or while the page is open, get a "New" badge.
  const [lastSeen] = useState(() => readSeen(user.email));
  const [arrived, setArrived] = useState<Set<string>>(() => new Set());
  const known = useRef<Set<string> | null>(null);
  const isNew = (a: Aerrand) => arrived.has(a.id) || (lastSeen !== null && a.createdAt > lastSeen);

  useEffect(() => {
    if (!data) return;
    if (known.current !== null) {
      const fresh = data.filter((a) => !known.current!.has(a.id));
      if (fresh.length) {
        setArrived((s) => new Set([...s, ...fresh.map((a) => a.id)]));
        fresh.forEach((a) =>
          toast(`New delivery ${a.externalReference ?? ''} to ${a.dropoff}${a.keyName ? ` (key: ${a.keyName})` : ''}`),
        );
      }
    }
    known.current = new Set(data.map((a) => a.id));
    writeSeen(user.email, new Date().toISOString());
  }, [data, toast, user.email]);

  useEffect(() => {
    known.current = null; // switching test data on or off is not "new deliveries"
    const timer = setInterval(() => {
      if (document.visibilityState !== 'visible') return;
      listAerrands(showTest).then(setData).catch(() => undefined); // keep the last list if a check fails
    }, POLL_MS);
    return () => clearInterval(timer);
  }, [showTest, setData]);

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (data ?? []).filter((a) => {
      if (filter === 'active' && (a.status === 'delivered' || a.status === 'cancelled')) return false;
      if (filter === 'delivered' && a.status !== 'delivered') return false;
      if (filter === 'cancelled' && a.status !== 'cancelled') return false;
      if (q && !`${a.id} ${a.externalReference ?? ''} ${a.dropoff}`.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [data, filter, query]);

  return (
    <>
      <PageHeader
        title="Aerrands"
        description="Deliveries your customers booked through your API keys. New bookings show up here automatically."
      />

      <div className="db-toolbar">
        <div className="db-tabs" role="tablist" aria-label="Filter by status">
          {FILTERS.map((f) => (
            <button key={f.id} type="button" role="tab" aria-selected={filter === f.id} onClick={() => setFilter(f.id)}>
              {f.label}
            </button>
          ))}
        </div>
        <label className="db-search">
          <span className="db-sr">Search aerrands</span>
          <input id="aerrand-search" type="search" placeholder="Search by order reference or address" value={query} onChange={(e) => setQuery(e.target.value)} />
        </label>
      </div>

      {loading && !data && <Skeleton rows={4} />}
      {error && <ErrorBox message={error} onRetry={reload} />}

      {data && rows.length === 0 && (
        <div className="db-card">
          <EmptyState image="package" title={data.length ? 'Nothing matches' : 'No aerrands yet'}>
            {data.length ? 'Try a different filter or search.' : showTest ? 'Book one with a test key to see it here.' : 'Turn on “Show test data” to see test bookings.'}
          </EmptyState>
        </div>
      )}

      {rows.length > 0 && (
        <div className="db-card db-table-wrap">
          <table className="db-table db-table--click">
            <thead>
              <tr>
                <th>Delivery</th>
                <th>Order ref</th>
                <th>Customer</th>
                <th>Drop-off</th>
                <th>API key</th>
                <th>Status</th>
                <th>Total</th>
                <th>Booked</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((a) => (
                <tr key={a.id} onClick={() => setOpen(a)} className={isNew(a) ? 'is-new' : undefined}>
                  <td data-label="Delivery">
                    <button type="button" className="db-row-link" onClick={() => setOpen(a)} title={a.id}>
                      <code>{a.id.slice(0, 8)}</code>
                    </button>
                    <span className="db-badges">
                      {isNew(a) && <Chip tone="good">New</Chip>}
                      {a.channel === 'api' && <Chip tone="brand">API</Chip>}
                      {a.testMode && <Chip tone="test">Test</Chip>}
                    </span>
                  </td>
                  <td data-label="Order ref">{a.externalReference ?? <span className="db-muted">—</span>}</td>
                  <td data-label="Customer">
                    {a.customer ?? <span className="db-muted">—</span>}
                    {a.items && <small className="db-sub">{a.items}</small>}
                  </td>
                  <td data-label="Drop-off">
                    {a.dropoff}
                    {a.stops > 1 && <small className="db-sub">+{a.stops - 1} more stop</small>}
                  </td>
                  <td data-label="API key">
                    {a.keyName ?? <span className="db-muted">—</span>}
                    {a.keyPrefix && (
                      <small className="db-sub">
                        <code>{a.keyPrefix}…</code>
                      </small>
                    )}
                  </td>
                  <td data-label="Status">
                    <Chip tone={TONE[a.status]}>{LABEL[a.status]}</Chip>
                  </td>
                  <td data-label="Total">{money(a.total)}</td>
                  <td data-label="Booked">{clock(a.createdAt)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {open && (
        <Modal title={open.externalReference ?? open.id} onClose={() => setOpen(null)} wide>
          <div className="db-detail">
            <div className="db-detail-grid">
              <div>
                <span>Status</span>
                <Chip tone={TONE[open.status]}>{LABEL[open.status]}</Chip>
              </div>
              <div>
                <span>Driver</span>
                <strong>{open.driver ?? 'Not assigned yet'}</strong>
              </div>
              <div>
                <span>Customer</span>
                <strong>{open.customer ?? '—'}</strong>
              </div>
              <div>
                <span>Items</span>
                <strong>{open.items ?? '—'}</strong>
              </div>
              <div>
                <span>Booked with key</span>
                <strong>{open.keyName ?? '—'}</strong>
              </div>
              <div>
                <span>Vehicle</span>
                <strong>{open.vehicle ?? '—'}</strong>
              </div>
              <div>
                <span>Pickup</span>
                <strong>{open.pickup}</strong>
              </div>
              <div>
                <span>Drop-off</span>
                <strong>{open.dropoff}</strong>
              </div>
              <div>
                <span>Total</span>
                <strong>{money(open.total)}</strong>
              </div>
              <div>
                <span>Aerrand ID</span>
                <code>{open.id}</code>
              </div>
            </div>
            <h3 className="db-h3">Timeline</h3>
            <ol className="db-timeline">
              {open.timeline.map((t, i) => (
                <li key={`${t.status}-${i}`}>
                  <strong>{LABEL[t.status] ?? t.status}</strong>
                  <span className="db-muted">{clock(t.at)}</span>
                </li>
              ))}
            </ol>
          </div>
        </Modal>
      )}
    </>
  );
}
