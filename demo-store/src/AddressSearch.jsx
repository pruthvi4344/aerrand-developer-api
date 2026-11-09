import { useEffect, useState } from "react";
import { storeApi } from "./api.js";
import ErrorBox from "./ErrorBox.jsx";

const WAIT_MS = 400; // search once the customer stops typing for this long

// An address search box (used for both pickup and drop-off). Calls onPick({ label, lat, lng })
// when the customer picks a suggestion, or onPick(null) when they start typing again.
// `id` must be different for each box on the page.
export default function AddressSearch({ id, label, placeholder, picked, onPick }) {
  const [query, setQuery] = useState(picked ? picked.label : "");
  const [suggestions, setSuggestions] = useState([]);
  const [searching, setSearching] = useState(false);
  const [noResults, setNoResults] = useState(false); // the last search found nothing
  const [locating, setLocating] = useState(false);
  const [error, setError] = useState(null);

  // Search 400 ms after the last keystroke. Typing again cancels the waiting search.
  useEffect(() => {
    setNoResults(false);
    setSearching(false);
    if (picked || query.trim().length < 3) {
      setSuggestions([]);
      return;
    }
    let current = true;
    const timer = setTimeout(() => {
      setSearching(true);
      storeApi(`/addresses?q=${encodeURIComponent(query.trim())}`)
        .then((result) => {
          if (!current) return;
          setSuggestions(result.addresses);
          setNoResults(result.addresses.length === 0);
        })
        .catch((err) => current && setError(err))
        .finally(() => current && setSearching(false));
    }, WAIT_MS);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [query, picked]);

  function type(text) {
    setQuery(text);
    setError(null);
    if (picked) onPick(null); // changing the text means a new search
  }

  function choose(address) {
    setQuery(address.label);
    setSuggestions([]);
    onPick(address);
  }

  function useMyLocation() {
    setError(null);
    if (!navigator.geolocation) {
      setError({ message: "This browser can't share your location. Type your address instead." });
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      async (position) => {
        const lat = position.coords.latitude.toFixed(6);
        const lng = position.coords.longitude.toFixed(6);
        let label = `My location (${lat}, ${lng})`;
        try {
          // Turn the coordinates into a street address, if Photon knows one.
          const result = await storeApi(`/addresses/reverse?lat=${lat}&lng=${lng}`);
          if (result.addresses[0]) label = result.addresses[0].label;
        } catch {
          // Keep the coordinates as the label; the delivery still works.
        }
        setLocating(false);
        choose({ label, lat, lng });
      },
      () => {
        setLocating(false);
        setError({ message: "We couldn't get your location. Allow location access, or type your address." });
      },
      { timeout: 10000 },
    );
  }

  return (
    <div className="address-search">
      <label htmlFor={id}>{label}</label>
      <div className="address-row">
        <input
          id={id}
          type="search"
          autoComplete="off"
          placeholder={placeholder}
          value={query}
          onChange={(e) => type(e.target.value)}
          aria-autocomplete="list"
          aria-controls={`${id}-suggestions`}
        />
        <button type="button" className="btn" onClick={useMyLocation} disabled={locating}>
          {locating ? "Locating…" : "📍 Use my current location"}
        </button>
      </div>

      {searching && <p className="muted small">Searching…</p>}
      {suggestions.length > 0 && (
        <ul id={`${id}-suggestions`} className="suggestions" role="listbox">
          {suggestions.map((address) => (
            <li key={address.label}>
              <button type="button" role="option" aria-selected="false" onClick={() => choose(address)}>
                {address.label}
              </button>
            </li>
          ))}
        </ul>
      )}
      {noResults && <p className="muted small">No matches. Keep typing, or add the city.</p>}
      {picked && <p className="picked small">✓ {picked.label}</p>}
      <ErrorBox error={error} />
    </div>
  );
}
