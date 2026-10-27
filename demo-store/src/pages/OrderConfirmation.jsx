import { useEffect, useState } from "react";
import { money, storeApi } from "../api.js";
import ErrorBox from "../ErrorBox.jsx";

const STATUS_TEXT = {
  pending_payment: "Waiting for payment",
  pending: "Paid, waiting for a driver",
  broadcasted: "Looking for a driver",
  accepted: "Driver on the way to the store",
  arrived: "Driver at the store",
  picked_up: "Picked up",
  in_transit: "On the way to you",
  arrived_dropoff: "Driver at your door",
  delivered: "Delivered",
  cancelled: "Cancelled",
};

export default function OrderConfirmation({ order, onShop }) {
  const [tracking, setTracking] = useState(null);
  const [publicUrl, setPublicUrl] = useState("");
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  async function refresh() {
    setLoading(true);
    setError(null);
    try {
      const result = await storeApi(`/orders/${order.errand_id}/tracking`);
      setTracking(result.data);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    refresh();
    storeApi(`/orders/${order.errand_id}/public-url`).then((r) => setPublicUrl(r.url)).catch(() => {});
  }, [order.errand_id]); // eslint-disable-line react-hooks/exhaustive-deps

  const status = tracking?.status ?? order.status;

  return (
    <section className="confirmation">
      <div className="card">
        <p className="eyebrow">Order {order.reference}</p>
        <h1>Thanks, your order is booked</h1>
        <p className="muted">Aerrand will deliver it to {order.address?.label}.</p>

        <div className="status">
          <span className={`pill pill-${status}`}>{STATUS_TEXT[status] || status}</span>
          <button type="button" className="btn small" onClick={refresh} disabled={loading}>
            {loading ? "Checking…" : "Refresh status"}
          </button>
        </div>
        <ErrorBox error={error} />

        <dl className="facts">
          <div>
            <dt>Errand ID</dt>
            <dd>
              <code>{order.errand_id}</code>
            </dd>
          </div>
          <div>
            <dt>Delivery status (from tracking)</dt>
            <dd>
              <code>{status}</code>
            </dd>
          </div>
          <div>
            <dt>Driver</dt>
            <dd>{tracking?.driver?.name || "Not assigned yet"}</dd>
          </div>
          <div>
            <dt>Delivery code</dt>
            <dd>
              <code>{order.delivery_code}</code> <span className="muted small">the customer gives this to the driver</span>
            </dd>
          </div>
          <div>
            <dt>Paid</dt>
            <dd>
              {money(order.itemsTotal)} items + {money(order.pricing.charge_total)} delivery ({order.payment.status})
            </dd>
          </div>
        </dl>

        <div className="actions">
          {publicUrl && (
            <a className="btn" href={publicUrl} target="_blank" rel="noreferrer">
              Open public tracking page
            </a>
          )}
          <button type="button" className="btn primary" onClick={onShop}>
            Keep shopping
          </button>
        </div>
      </div>
    </section>
  );
}
