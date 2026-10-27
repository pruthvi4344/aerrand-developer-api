import { useEffect, useState } from "react";
import { PRODUCTS } from "../../shared/catalog.js";
import AddressSearch from "../AddressSearch.jsx";
import { money, storeApi } from "../api.js";
import ErrorBox from "../ErrorBox.jsx";

export default function Checkout({ cart, onQuantity, onPlaced, onSettings }) {
  const [address, setAddress] = useState(null); // { label, lat, lng } picked from the search
  const [customerName, setCustomerName] = useState("Jordan Alvarez");
  const [customerPhone, setCustomerPhone] = useState("+15195550188");
  const [instructions, setInstructions] = useState("");
  const [quote, setQuote] = useState(null);
  const [quoting, setQuoting] = useState(false);
  const [placing, setPlacing] = useState(false);
  const [error, setError] = useState(null);

  const lines = PRODUCTS.filter((p) => cart[p.id]).map((p) => ({ ...p, quantity: cart[p.id] }));
  const itemsTotal = lines.reduce((sum, line) => sum + line.price * line.quantity, 0);
  const cartKey = JSON.stringify(cart);

  // Ask Aerrand for a delivery price whenever the address or the cart changes.
  useEffect(() => {
    setQuote(null);
    if (!address || lines.length === 0) return;
    let current = true;
    setQuoting(true);
    setError(null);
    storeApi("/quote", { method: "POST", body: { address, cart } })
      .then((result) => current && setQuote(result))
      .catch((err) => current && setError(err))
      .finally(() => current && setQuoting(false));
    return () => {
      current = false; // a newer request replaced this one
    };
  }, [address, cartKey]); // eslint-disable-line react-hooks/exhaustive-deps

  async function placeOrder(event) {
    event.preventDefault();
    setPlacing(true);
    setError(null);
    try {
      const booked = await storeApi("/orders", {
        method: "POST",
        body: {
          address,
          quoteId: quote.quote_id,
          customerName,
          customerPhone,
          instructions,
          idempotencyKey: crypto.randomUUID(),
        },
      });
      onPlaced({ ...booked, itemsTotal, address });
    } catch (err) {
      setError(err);
      setPlacing(false);
    }
  }

  async function newPrice() {
    setError(null);
    setQuoting(true);
    try {
      setQuote(await storeApi("/quote", { method: "POST", body: { address, cart } }));
    } catch (err) {
      setError(err);
    } finally {
      setQuoting(false);
    }
  }

  if (lines.length === 0) {
    return (
      <section>
        <h1>Cart</h1>
        <p className="muted">Your cart is empty. Add something from the shop first.</p>
      </section>
    );
  }

  const deliveryPrice = quote ? quote.chargeTotal : null;

  return (
    <section className="checkout">
      <div>
        <h1>Cart and checkout</h1>

        <div className="card">
          <h2>Your items</h2>
          <ul className="lines">
            {lines.map((line) => (
              <li key={line.id}>
                <span aria-hidden="true">{line.emoji}</span>
                <span className="line-name">{line.name}</span>
                <label className="qty">
                  <span className="sr-only">Quantity of {line.name}</span>
                  <input
                    id={`qty-${line.id}`}
                    type="number"
                    min="0"
                    max="20"
                    value={line.quantity}
                    onChange={(e) => onQuantity(line.id, Number(e.target.value))}
                  />
                </label>
                <span className="line-price">{money(line.price * line.quantity)}</span>
              </li>
            ))}
          </ul>
        </div>

        <form className="card form" onSubmit={placeOrder}>
          <h2>Delivery</h2>
          <AddressSearch picked={address} onPick={setAddress} />
          <div className="row">
            <label>
              <span>Name</span>
              <input id="customer-name" value={customerName} onChange={(e) => setCustomerName(e.target.value)} required />
            </label>
            <label>
              <span>Phone</span>
              <input id="customer-phone" value={customerPhone} onChange={(e) => setCustomerPhone(e.target.value)} required />
            </label>
          </div>
          <label>
            <span>Note for the driver (optional)</span>
            <input id="instructions" value={instructions} placeholder="Buzzer 4B" onChange={(e) => setInstructions(e.target.value)} />
          </label>

          <ErrorBox error={error} />
          {error?.code === "not_configured" && (
            <button type="button" className="btn" onClick={onSettings}>
              Open delivery settings
            </button>
          )}
          {error?.code === "quote_expired" && (
            <button type="button" className="btn" onClick={newPrice}>
              Get a new price
            </button>
          )}

          <button type="submit" className="btn primary big" disabled={!quote || placing}>
            {placing ? "Booking delivery…" : "Place order"}
          </button>
        </form>
      </div>

      <aside className="card summary">
        <h2>Order summary</h2>
        <dl>
          <div>
            <dt>Items</dt>
            <dd>{money(itemsTotal)}</dd>
          </div>
          <div>
            <dt>Delivery by Aerrand</dt>
            <dd>{quoting ? "Pricing…" : deliveryPrice !== null ? money(deliveryPrice) : "Pick an address"}</dd>
          </div>
          <div className="total">
            <dt>Total</dt>
            <dd>{money(itemsTotal + (deliveryPrice || 0))}</dd>
          </div>
        </dl>
        {quote && (
          <p className="muted small">
            {quote.routeKm} km, {quote.recommendedVehicle}. Price held until{" "}
            {new Date(quote.expires_at).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}.
            <br />
            Quote <code>{quote.quote_id}</code>
          </p>
        )}
      </aside>
    </section>
  );
}
