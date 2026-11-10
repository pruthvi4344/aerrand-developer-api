// The store's tiny backend. It holds the Aerrand API key and makes every Aerrand call,
// so the key never reaches the browser.
//
//   GET  /store-api/addresses?q=...     address suggestions (Photon geocoder)
//   GET  /store-api/addresses/reverse   the address at a lat/lng ("Use my current location")
//   GET  /store-api/settings            masked key + base URL
//   POST /store-api/settings            save the key (once) and base URL
//   POST /store-api/test-connection     calls GET /v1/service-areas
//   POST /store-api/quote               calls POST /v1/quotes
//   POST /store-api/orders              calls POST /v1/errands
//   GET  /store-api/orders/:id/tracking calls GET /v1/errands/{id}/tracking

import { randomUUID } from "node:crypto";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import express from "express";
import { STORE, cartToParcel, cartToParcels } from "../shared/catalog.js";

const PORT = 4000;
const SETTINGS_FILE = new URL("./settings.local.json", import.meta.url); // in .gitignore
const DEFAULT_BASE_URL = "http://localhost:8000/v1";
const KEY_FORMAT = /^aer_(test|live)_[A-Za-z0-9]{40}$/;
// Free OpenStreetMap geocoder. Results near the store come first (lat/lon), but it doesn't filter.
const PHOTON_URL = "https://photon.komoot.io";
const PHOTON_HEADERS = { "User-Agent": "RiversideGoods-AerrandDemo/0.1" };

// ---------------------------------------------------------------------------
// Settings: the API key and base URL, kept in a local file that is never committed.
// ---------------------------------------------------------------------------

function loadSettings() {
  if (!existsSync(SETTINGS_FILE)) return { apiKey: "", baseUrl: DEFAULT_BASE_URL };
  return JSON.parse(readFileSync(SETTINGS_FILE, "utf8"));
}

let settings = loadSettings();

function saveSettings(next) {
  settings = next;
  writeFileSync(SETTINGS_FILE, JSON.stringify(settings, null, 2));
}

// aer_test_••••1234 - enough to recognise the key, never the whole thing.
function maskKey(key) {
  if (!key) return null;
  const environment = key.startsWith("aer_live_") ? "aer_live_" : "aer_test_";
  return `${environment}••••${key.slice(-4)}`;
}

function publicSettings() {
  return {
    configured: Boolean(settings.apiKey),
    maskedKey: maskKey(settings.apiKey),
    environment: settings.apiKey.startsWith("aer_live_") ? "live" : settings.apiKey ? "test" : null,
    baseUrl: settings.baseUrl,
  };
}

// ---------------------------------------------------------------------------
// Calling Aerrand
// ---------------------------------------------------------------------------

// Our own errors use the same shape as Aerrand's, so the shop shows them the same way.
function storeError(res, status, code, message) {
  return res.status(status).json({ error: { code, message, details: {} } });
}

// Call the Aerrand API with the saved key, and send Aerrand's answer (or error) back to the shop.
async function callAerrand(res, method, path, body, extraHeaders = {}) {
  if (!settings.apiKey) {
    return storeError(res, 400, "not_configured", "Add your Aerrand API key in Profile → Delivery settings first.");
  }
  let response;
  try {
    response = await fetch(settings.baseUrl.replace(/\/$/, "") + path, {
      method,
      headers: {
        Authorization: `Bearer ${settings.apiKey}`,
        "Content-Type": "application/json",
        ...extraHeaders,
      },
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    return storeError(res, 502, "aerrand_unreachable", `Couldn't reach the Aerrand API at ${settings.baseUrl}. Is it running?`);
  }
  const data = await response.json().catch(() => null);
  if (data === null) {
    return storeError(res, 502, "bad_response", `Aerrand answered with status ${response.status} but no JSON. Check the API base URL.`);
  }
  return res.status(response.status).json(data);
}

// ---------------------------------------------------------------------------
// Addresses (Photon geocoder)
// ---------------------------------------------------------------------------

// Turn a Photon result into { label, lat, lng }, e.g. "1823 Wyandotte St E, Windsor, Ontario N8Y 1E3, Canada".
function photonToAddress(feature) {
  const p = feature.properties;
  const street = [p.housenumber, p.street].filter(Boolean).join(" ");
  const first = p.name && p.name !== p.street ? [p.name, street].filter(Boolean).join(", ") : street || p.name;
  const region = [p.state, p.postcode].filter(Boolean).join(" ");
  const label = [first, p.city || p.district, region, p.country].filter(Boolean).join(", ");
  const [lng, lat] = feature.geometry.coordinates;
  return { label, lat: lat.toFixed(6), lng: lng.toFixed(6) };
}

async function askPhoton(res, url) {
  try {
    const response = await fetch(url, { headers: PHOTON_HEADERS });
    if (!response.ok) throw new Error(`Photon answered ${response.status}`);
    const data = await response.json();
    // Drop duplicates (Photon sometimes returns the same place twice).
    const addresses = [];
    for (const feature of data.features) {
      const address = photonToAddress(feature);
      if (!addresses.some((a) => a.label === address.label)) addresses.push(address);
    }
    return res.json({ addresses });
  } catch {
    return storeError(res, 502, "address_search_failed", "Address search isn't working right now. Try again in a moment.");
  }
}

// The address the shop sent: { label, lat, lng }. Returns null if anything is missing or not a number.
function readAddress(address) {
  if (!address || typeof address.label !== "string" || !address.label.trim()) return null;
  const lat = Number(address.lat);
  const lng = Number(address.lng);
  if (!Number.isFinite(lat) || !Number.isFinite(lng) || (lat === 0 && lng === 0)) return null;
  return { label: address.label.trim().slice(0, 255), lat: lat.toFixed(6), lng: lng.toFixed(6) };
}

// ---------------------------------------------------------------------------
// Routes
// ---------------------------------------------------------------------------

const app = express();
app.use(express.json());

app.get("/store-api/addresses", (req, res) => {
  const q = String(req.query.q || "").trim();
  if (q.length < 3) return res.json({ addresses: [] });
  const url = `${PHOTON_URL}/api/?q=${encodeURIComponent(q)}&lat=${STORE.lat}&lon=${STORE.lng}&limit=5`;
  askPhoton(res, url);
});

app.get("/store-api/addresses/reverse", (req, res) => {
  const lat = Number(req.query.lat);
  const lng = Number(req.query.lng);
  if (!Number.isFinite(lat) || !Number.isFinite(lng)) return storeError(res, 400, "bad_location", "That location isn't valid.");
  askPhoton(res, `${PHOTON_URL}/reverse?lat=${lat}&lon=${lng}&limit=1`);
});

app.get("/store-api/settings", (req, res) => {
  res.json(publicSettings());
});

app.post("/store-api/settings", (req, res) => {
  const apiKey = (req.body.apiKey || "").trim();
  const baseUrl = (req.body.baseUrl || "").trim() || DEFAULT_BASE_URL;
  if (apiKey && !KEY_FORMAT.test(apiKey)) {
    return storeError(res, 400, "invalid_key_format", "That doesn't look like an Aerrand key. It starts with aer_test_ or aer_live_.");
  }
  if (!/^https?:\/\//.test(baseUrl)) {
    return storeError(res, 400, "invalid_base_url", "The API base URL must start with http:// or https://.");
  }
  // An empty key field means "keep the key I already saved".
  saveSettings({ apiKey: apiKey || settings.apiKey, baseUrl });
  res.json(publicSettings());
});

app.post("/store-api/test-connection", (req, res) => {
  callAerrand(res, "GET", "/service-areas");
});

// The pickup and drop-off the shop sent, checked. Sends an error and returns null if one is missing.
function readBothAddresses(req, res) {
  const pickup = readAddress(req.body.pickup);
  const dropoff = readAddress(req.body.dropoff);
  if (!pickup) {
    storeError(res, 400, "no_pickup", "Search for the pickup address and pick one from the list.");
    return null;
  }
  if (!dropoff) {
    storeError(res, 400, "no_address", "Search for the delivery address and pick one from the list.");
    return null;
  }
  return { pickup, dropoff };
}

app.post("/store-api/quote", (req, res) => {
  const addresses = readBothAddresses(req, res);
  if (!addresses) return;
  const parcels = cartToParcels(req.body.cart || {});
  if (Object.keys(parcels).length === 0) return storeError(res, 400, "empty_cart", "Your cart is empty.");

  const body = {
    pickup: { lat: Number(addresses.pickup.lat), lng: Number(addresses.pickup.lng) },
    stops: [{ lat: Number(addresses.dropoff.lat), lng: Number(addresses.dropoff.lng), parcels }],
  };
  // Optional: the vehicle the customer chose. Without it, Aerrand recommends one.
  if (req.body.vehicleType) body.vehicle_type = req.body.vehicleType;
  callAerrand(res, "POST", "/quotes", body);
});

app.post("/store-api/orders", (req, res) => {
  const { quoteId, vehicleType, customerName, customerPhone, instructions } = req.body;
  const addresses = readBothAddresses(req, res);
  if (!addresses) return;
  const { pickup, dropoff } = addresses;
  if (!quoteId) return storeError(res, 400, "no_quote", "Get a delivery price first.");

  const orderNumber = `RG-${Date.now().toString().slice(-6)}`;
  callAerrand(
    res,
    "POST",
    "/errands",
    {
      quote_id: quoteId,
      reference: orderNumber,
      vehicle_type: vehicleType || undefined, // empty = let Aerrand use the recommended vehicle
      parcel: cartToParcel(req.body.cart || {}), // what the customer bought, shown in the Aerrand dashboard
      pickup: {
        label: pickup.label,
        lat: pickup.lat,
        lng: pickup.lng,
        contact: { name: STORE.name, phone_number: STORE.phone, preference: "pickup" },
      },
      dropoff: {
        label: dropoff.label,
        lat: dropoff.lat,
        lng: dropoff.lng,
        contact: {
          name: customerName,
          phone_number: customerPhone,
          instructions: instructions || "",
          preference: "leave_at_door",
        },
      },
      metadata: { store: "riverside-goods", order_number: orderNumber },
    },
    // A fresh key per click. If the request is retried, Aerrand won't book twice.
    { "Idempotency-Key": req.body.idempotencyKey || randomUUID() },
  );
});

app.get("/store-api/orders/:errandId/tracking", (req, res) => {
  callAerrand(res, "GET", `/errands/${encodeURIComponent(req.params.errandId)}/tracking`);
});

// The public tracking link needs no key, so the shop can open it directly.
app.get("/store-api/orders/:errandId/public-url", (req, res) => {
  res.json({ url: `${settings.baseUrl.replace(/\/$/, "")}/errands/${encodeURIComponent(req.params.errandId)}/public` });
});

app.listen(PORT, () => {
  console.log(`Store server on http://localhost:${PORT} (Aerrand API: ${settings.baseUrl}, key ${maskKey(settings.apiKey) || "not set"})`);
});
