import { useState } from 'react';

const SNIPPETS = {
  curl: `# 1. Price the route
curl https://api.aerrand.com/v1/quotes \\
  -H "Authorization: Bearer $AERRAND_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{"pickup":{"lat":42.3149,"lng":-83.0364},
       "stops":[{"lat":42.3017,"lng":-83.0646,"parcels":{"small":2}}]}'

# 2. Book it with the quote id
curl https://api.aerrand.com/v1/aerrands \\
  -H "Authorization: Bearer $AERRAND_KEY" \\
  -H "Idempotency-Key: $(uuidgen)" \\
  -H "Content-Type: application/json" \\
  -d '{"quote_id":"qt_01J8N3","payment":{"method":"wallet"}, ... }'`,
  node: `const headers = {
  Authorization: \`Bearer \${process.env.AERRAND_KEY}\`,
  'Content-Type': 'application/json',
};

const quote = await fetch('https://api.aerrand.com/v1/quotes', {
  method: 'POST',
  headers,
  body: JSON.stringify({
    pickup: { lat: 42.3149, lng: -83.0364 },
    stops: [{ lat: 42.3017, lng: -83.0646, parcels: { small: 2 } }],
  }),
}).then((r) => r.json());

const aerrand = await fetch('https://api.aerrand.com/v1/aerrands', {
  method: 'POST',
  headers: { ...headers, 'Idempotency-Key': crypto.randomUUID() },
  body: JSON.stringify({ quote_id: quote.quote_id, payment: { method: 'wallet' } /* , pickup, stops */ }),
}).then((r) => r.json());

console.log(aerrand.status); // "searching"`,
  python: `import os, uuid, requests

API = "https://api.aerrand.com/v1"
headers = {"Authorization": f"Bearer {os.environ['AERRAND_KEY']}"}

quote = requests.post(f"{API}/quotes", headers=headers, json={
    "pickup": {"lat": 42.3149, "lng": -83.0364},
    "stops": [{"lat": 42.3017, "lng": -83.0646, "parcels": {"small": 2}}],
}).json()

aerrand = requests.post(
    f"{API}/aerrands",
    headers={**headers, "Idempotency-Key": str(uuid.uuid4())},
    json={"quote_id": quote["quote_id"], "payment": {"method": "wallet"}},  # plus pickup and stops
).json()

print(aerrand["status"])  # "searching"`,
};

type Lang = keyof typeof SNIPPETS;
const LABELS: Record<Lang, string> = { curl: 'cURL', node: 'Node.js', python: 'Python' };

export default function Quickstart() {
  const [lang, setLang] = useState<Lang>('curl');
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(SNIPPETS[lang]);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1600);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="qs-code">
      <div className="qs-tabs" role="tablist" aria-label="Code language">
        {(Object.keys(SNIPPETS) as Lang[]).map((key) => (
          <button key={key} type="button" role="tab" aria-selected={lang === key} onClick={() => setLang(key)}>
            {LABELS[key]}
          </button>
        ))}
        <button type="button" className="qs-copy" onClick={copy}>
          {copied ? 'Copied' : 'Copy'}
        </button>
      </div>
      <pre tabIndex={0} aria-label={`${LABELS[lang]} example`}>
        <code>{SNIPPETS[lang]}</code>
      </pre>
    </div>
  );
}
