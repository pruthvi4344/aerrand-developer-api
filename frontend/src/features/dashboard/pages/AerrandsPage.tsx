import { useMemo, useState } from 'react';
import { listAerrands } from '../dashboardApi';
import { useDashboard } from '../DashboardLayout';
import { Aerrand, AerrandStatus } from '../types';
import { Chip, EmptyState, ErrorBox, Modal, PageHeader, Skeleton, clock, money, useLoad } from '../ui';

const LABEL: Record<AerrandStatus, string> = {
  pending_payment: 'Waiting for payment',
  searching: 'Finding a driver',
  accepted: 'Driver on the way',
  picked_up: 'Picked up',
  in_transit: 'On the way',
  delivered: 'Delivered',
  cancelled: 'Cancelled',
};
const TONE: Record<AerrandStatus, 'good' | 'warn' | 'bad' | 'brand' | 'neutral'> = {
  pending_payment: 'warn',
  searching: 'warn',
  accepted: 'brand',
  picked_up: 'brand',
  in_transit: 'brand',
  delivered: 'good',
  cancelled: 'neutral',
};

const FILTERS: { id: 'all' | 'active' | 'delivered' | 'cancelled'; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'active', label: 'In progress' },
  { id: 'delivered', label: 'Delivered' },
  { id: 'cancelled', label: 'Cancelled' },
];

export default function AerrandsPage() {
  const { showTest } = useDashboard();
  const { data, loading, error, reload } = useLoad(() => listAerrands(showTest), [showTest]);
  const [filter, setFilter] = useState<(typeof FILTERS)[number]['id']>('all');
  const [query, setQuery] = useState('');
  const [open, setOpen] = useState<Aerrand | null>(null);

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
        description="Deliveries booked through the API and from your dashboard. API bookings carry your order reference."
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
                <th>Drop-off</th>
                <th>Status</th>
                <th>Total</th>
                <th>Booked</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((a) => (
                <tr key={a.id} onClick={() => setOpen(a)}>
                  <td data-label="Delivery">
                    <button type="button" className="db-row-link" onClick={() => setOpen(a)}>
                      <code>{a.id}</code>
                    </button>
                    <span className="db-badges">
                      {a.channel === 'api' && <Chip tone="brand">API</Chip>}
                      {a.testMode && <Chip tone="test">Test</Chip>}
                    </span>
                  </td>
                  <td data-label="Order ref">{a.externalReference ?? <span className="db-muted">—</span>}</td>
                  <td data-label="Drop-off">
                    {a.dropoff}
                    {a.stops > 1 && <small className="db-sub">+{a.stops - 1} more stop</small>}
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
              {open.timeline.map((t) => (
                <li key={t.status}>
                  <strong>{LABEL[t.status]}</strong>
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
