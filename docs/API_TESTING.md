# Testing the public API with curl

A copy-paste walk through the happy path: quote, book, track, change the drop-off, cancel.
Field names follow `docs/aerrand-api-shapes.pdf`.

## Before you start

1. Start the backend: `cd backend`, then `python manage.py runserver`.
2. Sign in to the dashboard with an **approved** business and create a **Test** key with all permissions.
   Test keys skip payment and never send a real driver.
3. Set two variables. On Windows, run these in **Git Bash** (PowerShell quotes JSON differently).

```bash
export API=http://127.0.0.1:8000/v1
export KEY=aer_test_paste-your-key-here
```

## 1. Check the service area

```bash
curl -s $API/service-areas -H "Authorization: Bearer $KEY"
```

## 2. Get a quote

```bash
curl -s -X POST $API/quotes \
  -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d '{"pickup":{"lat":42.3149,"lng":-83.0364},
       "stops":[{"lat":42.3201,"lng":-83.0187,"parcels":{"small":2}}]}'
```

Copy `quote_id` from the answer. It lasts 15 minutes and can be used once.

```bash
export QUOTE=qt_paste-the-quote-id
```

## 3. Book the delivery

`lat` and `lng` are strings here. Sending the same `Idempotency-Key` again returns the same errand instead of booking twice.

```bash
curl -s -X POST $API/errands \
  -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -H "Idempotency-Key: order-1001" \
  -d '{"quote_id":"'$QUOTE'","reference":"SHOP-1001",
       "pickup":{"label":"500 Ouellette Ave, Windsor, ON","lat":"42.3149","lng":"-83.0364",
                 "contact":{"name":"Store 14","phone_number":"+15195550137","preference":"pickup"}},
       "dropoff":{"label":"1823 Wyandotte St E, Windsor, ON","lat":"42.3201","lng":"-83.0187",
                  "contact":{"name":"Jordan Alvarez","phone_number":"+15195550188","preference":"leave_at_door"}}}'
```

Copy `errand_id` from the answer.

```bash
export ERRAND=paste-the-errand-id
```

## 4. Track it

```bash
curl -s $API/errands/$ERRAND/tracking -H "Authorization: Bearer $KEY"
curl -s $API/errands/$ERRAND -H "Authorization: Bearer $KEY"
```

The customer-safe version needs no key:

```bash
curl -s $API/errands/$ERRAND/public
```

## 5. Change the drop-off instructions

Send only the fields you're changing.

```bash
curl -s -X PUT $API/errands/$ERRAND/dropoff \
  -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -d '{"instructions":"Leave with the concierge in the lobby."}'
```

## 6. Cancel

```bash
curl -s -X POST $API/errands/$ERRAND/cancel \
  -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" \
  -H "Idempotency-Key: cancel-1001" \
  -d '{"reason":"Customer cancelled the order"}'
```

## Errors you can try on purpose

| Try this | You get |
|---|---|
| Leave out the `Authorization` header | `401 invalid_api_key` |
| Use a key without "Create and update aerrands" to book | `403 insufficient_scope` |
| Book with a quote older than 15 minutes | `409 quote_expired` |
| Put the drop-off in Toronto (`"lat":"43.6532","lng":"-79.3832"`) | `412 service_area_unavailable` |
| Send `"lat":"0","lng":"0"` | `400 validation_failed` |
| Cancel the same errand twice | `409 cancel_not_allowed` |

Every error looks like `{"error": {"code": "...", "message": "...", "details": {}}}`.
