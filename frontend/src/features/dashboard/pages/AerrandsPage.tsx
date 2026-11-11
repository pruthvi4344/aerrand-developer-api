import { useEffect, useMemo, useState } from 'react';
import { listAerrands, simulateAerrand } from '../dashboardApi';
import { useDashboard } from '../DashboardLayout';
import { Aerrand, AerrandStatus } from '../types';
import { Chip, EmptyState, ErrorBox, Modal, PageHeader, Skeleton, clock, money, useLoad, useToast } from '../ui';

const REFRESH_MS = 10_000; // check for new deliveries and status changes every 10 seconds

export const STATUS_LABEL: Record<AerrandStatus, string> = {
  pending_payment: 'Waiting for payment',
  pending: 'Paid, waiting for dispatch',
  broadcasted: 'Finding a driver',
  accepted: 'Driver on the way to pickup',
  arrived: 'Driver at pickup',
  picked_up: 'Picked up',
  in_transit: 'On the way',
  arrived_dropoff: 'Driver at the door',
  delivered: 'Delivered',
  cancelled: 'Cancelled',
};

export const STATUS_TONE: Record<AerrandStatus, 'good' | 'warn' | 'bad' | 'brand' | 'neutral'> = {
  pending_payment: 'warn',
  pending: 'warn',
  broadcasted: 'warn',
  accepted: 'brand',
  arrived: 'brand',
  picked_up: 'brand',
  in_transit: 'brand',
  arrived_dropoff: 'brand',
  delivered: 'good',
  cancelled: 'neutral',
};

const FILTERS: { id: 'all' | 'active' | 'delivered' | 'cancelled'; label: string }[] = [
  { id: 'all', label: 'All' },
  { id: 'active', label: 'In progress' },
  { id: 'delivered', label: 'Delivered' },
  { id: 'cancelled', label: 'Cancelled' },
];

const statusLabel = (status: string) => STATUS_LABEL[status as AerrandStatus] ?? status;
const statusTone = (status: string) => STATUS_TONE[status as AerrandStatus] ?? 'neutral';

export default function AerrandsPage() {
  const { showTest } = useDashboard();
  const toast = useToast();
  const { data, loading, error, reload } = useLoad(() => listAerrands(showTest), [showTest]);
  const [filter, setFilter] = useState<(typeof FILTERS)[number]['id']>('all');
  const [query, setQuery] = useState('');
  const [openId, setOpenId] = useState<string | null>(null);

  // Keep the list (and an open detail panel) up to date.
  useEffect(() => {
    const timer = setInterval(reload, REFRESH_MS);
    return () => clearInterval(timer);
  }, [reload]);

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (data ?? []).filter((a) => {
      const finished = a.status === 'delivered' || a.status === 'cancelled';
      if (filter === 'active' && finished) return false;
      if (filter === 'delivered' && a.status !== 'delivered') return false;
      if (filter === 'cancelled' && a.status !== 'cancelled') return false;
      if (q && !`${a.id} ${a.reference ?? ''} ${a.dropoff} ${a.items ?? ''}`.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [data, filter, query]);

  const open = data?.find((a) => a.id === openId) ?? null;

  async function simulate(a: Aerrand) {
    try {
      await simulateAerrand(a.id);
      toast('A test driver is on the way. Watch the status change.');
      reload();
    } catch (e) {
      toast(e instanceof Error ? e.message : 'Could not start the simulation.', 'bad');
    }
  }

  return (
    <>
      <PageHeader
        title="Aerrands"
        description="Deliveries booked through your API keys. This page checks for updates every 10 seconds."
        action={
          <button type="button" className="db-btn db-btn--ghost" onClick={reload} disabled={loading}>
            {loading ? 'Refreshing…' : 'Refresh'}
          </button>
        }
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
          <input id="aerrand-search" type="search" placeholder="Search by reference, address or item" value={query} onChange={(e) => setQuery(e.target.value)} />
        </label>
      </div>

      {loading && !data && <Skeleton rows={4} />}
      {error && <ErrorBox message={error} onRetry={reload} />}

      {data && rows.length === 0 && (
        <div className="db-card">
          <EmptyState image="package" title={data.length ? 'Nothing matches' : 'No deliveries yet'}>
            {data.length
              ? 'Try a different filter or search.'
              : showTest
                ? 'Book one with an API key (for example from the demo store) and it appears here.'
                : 'Turn on “Show test data” to see test bookings.'}
          </EmptyState>
        </div>
      )}

      {rows.length > 0 && (
        <div className="db-card db-table-wrap">
          <table className="db-table db-table--click">
            <thead>
              <tr>
                <th>Delivery</th>
                <th>Reference</th>
                <th>Drop-off</th>
                <th>Driver</th>
                <th>Status</th>
                <th>Total</th>
                <th>Booked</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((a) => (
                <tr key={a.id} onClick={() => setOpenId(a.id)}>
                  <td data-label="Delivery">
                    <button type="button" className="db-row-link" onClick={() => setOpenId(a.id)}>
                      <code>{a.id.slice(0, 8)}</code>
                    </button>
                    <span className="db-badges">
                      <Chip tone="brand">API</Chip>
                      {a.testMode && <Chip tone="test">Test</Chip>}
                    </span>
                    {a.items && <small className="db-sub">{a.items}</small>}
                  </td>
                  <td data-label="Reference">{a.reference ?? <span className="db-muted">—</span>}</td>
                  <td data-label="Drop-off">
                    {a.dropoff}
                    {a.stops > 1 && <small className="db-sub">Part of a {a.stops}-stop route</small>}
                  </td>
                  <td data-label="Driver">{a.driver ? a.driver.name : <span className="db-muted">Not yet</span>}</td>
                  <td data-label="Status">
                    <Chip tone={statusTone(a.status)}>{statusLabel(a.status)}</Chip>
                  </td>
                  <td data-label="Total">{money(a.total)}</td>
                  <td data-label="Booked">{clock(a.createdAt)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {open && <DeliveryDetail delivery={open} onSimulate={() => simulate(open)} onClose={() => setOpenId(null)} />}
    </>
  );
}

function DeliveryDetail({ delivery: a, onSimulate, onClose }: { delivery: Aerrand; onSimulate: () => void; onClose: () => void }) {
  return (
    <Modal title={a.reference ?? `Delivery ${a.id.slice(0, 8)}`} onClose={onClose} wide>
      <div className="db-detail">
        <div className="db-detail-grid">
          <div>
            <span>Status</span>
            <Chip tone={statusTone(a.status)}>{statusLabel(a.status)}</Chip>
          </div>
          <div>
            <span>Driver and vehicle</span>
            <strong>{a.driver ? `${a.driver.name} · ${a.driver.vehicleModel} (${a.driver.vehicleType}), ${a.driver.plate}` : 'Not assigned yet'}</strong>
          </div>
          <div>
            <span>Pickup</span>
            <strong>{a.pickup}</strong>
          </div>
          <div>
            <span>Drop-off</span>
            <strong>{a.dropoff}</strong>
          </div>
          <div>
            <span>Items</span>
            <strong>{a.items ?? '—'}</strong>
          </div>
          <div>
            <span>Price</span>
            <strong>
              {money(a.total)} {a.stops > 1 && <small className="db-muted">({money(a.price)} for this stop)</small>}
            </strong>
          </div>
          <div>
            <span>Payment</span>
            <strong>
              {a.paid ? 'Paid' : 'Not paid yet'} · {a.paymentMethod === 'checkout_link' ? 'payment link' : a.paymentMethod}
            </strong>
          </div>
          <div>
            <span>Booked with key</span>
            <code>{a.keyPrefix ? `${a.keyPrefix}…` : '—'}</code>
          </div>
        </div>

        {a.testMode && (a.canSimulate || a.simulating) && (
          <div className="db-callout">
            {a.simulating ? (
              <>A test driver is delivering this order. The status updates every few seconds.</>
            ) : (
              <>
                This is a test delivery, so no real driver will come.{' '}
                <button type="button" className="db-btn db-btn--primary db-btn--sm" onClick={onSimulate}>
                  Simulate delivery
                </button>
              </>
            )}
          </div>
        )}

        <h3 className="db-h3">Timeline</h3>
        <ol className="db-timeline">
          {a.timeline.map((t, i) => (
            <li key={`${t.status}-${i}`}>
              <strong>{statusLabel(t.status)}</strong>
              <span className="db-muted">{clock(t.at)}</span>
            </li>
          ))}
        </ol>

        {a.proofPhotoUrl && (
          <>
            <h3 className="db-h3">Proof of delivery</h3>
            <img className="db-proof" src={a.proofPhotoUrl} alt="Proof of delivery photo" />
          </>
        )}
      </div>
    </Modal>
  );
}
