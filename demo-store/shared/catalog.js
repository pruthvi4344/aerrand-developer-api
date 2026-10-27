// The store's fixed data. Both the shop (browser) and the server import this file.

// Where Aerrand picks orders up.
export const STORE = {
  name: "Riverside Goods",
  label: "Riverside Goods, 500 Ouellette Ave, Windsor, ON N9A 1B3",
  lat: "42.3149",
  lng: "-83.0364",
  phone: "+15195550137",
};

// size = the Aerrand parcel size each item ships as (small, medium, large or xl).
export const PRODUCTS = [
  { id: "mug", name: "Stoneware mug", price: 18.0, emoji: "☕", size: "small" },
  { id: "candle", name: "Cedar candle", price: 24.0, emoji: "🕯️", size: "small" },
  { id: "plant", name: "Potted monstera", price: 42.0, emoji: "🪴", size: "medium" },
  { id: "lamp", name: "Brass desk lamp", price: 89.0, emoji: "💡", size: "medium" },
  { id: "rug", name: "Wool runner rug", price: 129.0, emoji: "🧶", size: "large" },
  { id: "chair", name: "Oak side chair", price: 175.0, emoji: "🪑", size: "large" },
];

// Turn a cart ({ productId: quantity }) into Aerrand parcel counts, e.g. { small: 2, medium: 1 }.
export function cartToParcels(cart) {
  const parcels = {};
  for (const [productId, quantity] of Object.entries(cart)) {
    const product = PRODUCTS.find((p) => p.id === productId);
    if (product && quantity > 0) parcels[product.size] = (parcels[product.size] || 0) + quantity;
  }
  return parcels;
}
