# Riverside Goods: Aerrand demo store

A pretend shop that books its deliveries through the Aerrand API, so you can test API keys the way a real business would.

- **Shop** (React + Vite, port 5174): products, cart, checkout, order confirmation, delivery settings.
- **Store server** (Express, port 4000): holds the Aerrand API key and makes every Aerrand call.

The API key never stays in the browser. You paste it once in **Profile → Delivery settings**. The shop sends it to the store server, which saves it in `server/settings.local.json` (git-ignored) and adds `Authorization: Bearer <key>` to every Aerrand request. The browser only ever sees a masked version like `aer_test_••••1234`.

## Run it

You need the Aerrand backend running first (`cd backend`, then `python manage.py runserver`, on port 8000).

```bash
cd demo-store
npm install
npm run dev
```

Open http://localhost:5174. `npm run dev` starts both the shop and the store server.

## Test it with a test key

1. In the Aerrand dashboard (http://localhost:5173), sign in with an **approved** business and create a **Test** key with all permissions. Copy it.
2. In the shop, open **Profile**, paste the key, keep the base URL `http://localhost:8000/v1`, and click **Save**.
3. Click **Test connection**. You should see a green "Connected. Aerrand delivers in: Windsor."
4. Add a few products and open **Cart**. Type an address (for example `401 Sunset Ave Windsor`) and pick a suggestion, or click **Use my current location**. The Aerrand delivery price appears (`POST /v1/quotes`).
5. Click **Place order** (`POST /v1/errands`). The confirmation page shows the errand ID, the status from `GET /v1/errands/{id}/tracking`, and a link to the public tracking page.

Test keys never send a real driver or charge money: the order is marked paid straight away with status `pending`.

## Try the errors

| Do this | You see |
|---|---|
| Pick an address outside Windsor (e.g. type `Toronto`), then place the order | "Aerrand isn't available at drop-off #1 yet…" (`service_area_unavailable`) |
| Use a key with only "Get quotes", then place an order | "This key doesn't have the 'Create and update aerrands' permission…" |
| Revoke the key in the dashboard, then click Test connection | `invalid_api_key` |
| Use a key from a business that isn't approved | `business_not_approved` |
| Wait 15 minutes on the checkout page, then place the order | `quote_expired`, with a "Get a new price" button |
| Stop the Aerrand backend, then click Test connection | "Couldn't reach the Aerrand API…" |

## Files

| File | What it does |
|---|---|
| `shared/catalog.js` | Products and the store's pickup address |
| `src/AddressSearch.jsx` | The address search box and "Use my current location" |
| `server/index.js` | The store server: saves the key, calls Aerrand, and searches addresses with the free [Photon](https://photon.komoot.io) geocoder |
| `src/App.jsx` | Switches between the four screens and holds the cart |
| `src/pages/` | Shop, Checkout, OrderConfirmation, Settings |
| `src/api.js` | The one function the shop uses to call its server |

If `npm install` fails with `Cannot read properties of null (reading 'edgesOut')`, that's an npm 10.8 bug with Vite's optional packages. The `.npmrc` in this folder already works around it.

## Address search

As the customer types (searching 400 ms after they stop), the store server asks Photon, a free OpenStreetMap geocoder, for up to 5 matches near the store. Results near Windsor come first, but Photon doesn't filter, so an address in another city can be picked. Aerrand then refuses the booking with `service_area_unavailable`, and checkout shows its message. **Use my current location** asks the browser for your position (it works on `localhost`) and turns it into an address with Photon. Photon is a shared free service: fine for a demo, not for a real shop's traffic.
