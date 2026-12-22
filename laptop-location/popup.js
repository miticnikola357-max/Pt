const $ = (id) => document.getElementById(id);

const map = L.map("map", { worldCopyJump: true }).setView([30, 0], 2);
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
}).addTo(map);

let selected = null; // { name, lat, lng }
let marker = null;

const coords = (lat, lng) => `${lat.toFixed(5)}, ${lng.toFixed(5)}`;

function select(place, zoom) {
  selected = place;
  const at = [place.lat, place.lng];
  if (marker) marker.setLatLng(at);
  else {
    marker = L.marker(at, { draggable: true }).addTo(map);
    marker.on("dragend", () => pick(marker.getLatLng()));
  }
  if (zoom) map.setView(at, Math.max(map.getZoom(), 14));
  const where = coords(place.lat, place.lng);
  $("selected").textContent = place.name === where ? where : `${place.name} (${where})`;
  $("set").disabled = false;
}

function pick(latlng) {
  const { lat, lng } = latlng.wrap();
  select({ name: coords(lat, lng), lat, lng });
}
map.on("click", (e) => pick(e.latlng));

function item(place, onRemove) {
  const li = document.createElement("li");
  const go = document.createElement("button");
  go.textContent = place.name;
  go.onclick = () => select(place, true);
  li.append(go);
  if (onRemove) {
    const remove = document.createElement("button");
    remove.textContent = "Remove";
    remove.setAttribute("aria-label", `Remove ${place.name}`);
    remove.onclick = onRemove;
    li.append(remove);
  }
  return li;
}

function note(text) {
  const li = document.createElement("li");
  li.className = "note";
  li.textContent = text;
  return li;
}

// Search

function parseCoords(text) {
  const m = text.match(/^\s*(-?\d+(?:\.\d+)?)\s*[,\s]\s*(-?\d+(?:\.\d+)?)\s*$/);
  if (!m) return null;
  const lat = Number(m[1]), lng = Number(m[2]);
  return Math.abs(lat) <= 90 && Math.abs(lng) <= 180 ? { name: coords(lat, lng), lat, lng } : null;
}

let searchId = 0;
$("search").onsubmit = async (e) => {
  e.preventDefault();
  const query = $("query").value.trim();
  if (!query) return;
  const id = ++searchId;
  const exact = parseCoords(query);
  if (exact) {
    $("results").replaceChildren();
    return select(exact, true);
  }
  $("results").replaceChildren(note("Searching…"));
  let rows;
  try {
    const url = "https://nominatim.openstreetmap.org/search?format=jsonv2&limit=5&q=" + encodeURIComponent(query);
    const response = await fetch(url);
    if (!response.ok) throw new Error();
    const found = await response.json();
    rows = found.map((r) => item({ name: r.display_name, lat: Number(r.lat), lng: Number(r.lon) }));
    if (!rows.length) rows = [note("No places found. Try a different name.")];
  } catch {
    rows = [note("Search isn't available. Check your internet connection, or click the map.")];
  }
  if (id === searchId) $("results").replaceChildren(...rows);
};

// Saved places

async function loadSaved() {
  return (await chrome.storage.local.get("saved")).saved ?? [];
}

const samePlace = (a, b) => a.lat === b.lat && a.lng === b.lng;

async function showSaved() {
  const rows = (await loadSaved()).map((place) => item(place, () => changeSaved(place)));
  $("saved").replaceChildren(...(rows.length ? rows : [note("Nothing saved yet.")]));
}

async function changeSaved(remove, add) {
  const saved = (await loadSaved()).filter((place) => !samePlace(place, remove));
  await chrome.storage.local.set({ saved: add ? [...saved, add] : saved });
  await showSaved();
}

$("save").onsubmit = async (e) => {
  e.preventDefault();
  if (!selected) return;
  await changeSaved(selected, { ...selected, name: $("name").value.trim() || selected.name });
  $("name").value = "";
};

// Location

function showStatus(location) {
  $("status").classList.toggle("moved", Boolean(location));
  $("status").textContent = location
    ? `Websites see: ${coords(location.latitude, location.longitude)}`
    : "Using your real location";
}

$("set").onclick = async () => {
  const location = { latitude: selected.lat, longitude: selected.lng };
  await chrome.storage.local.set({ location });
  showStatus(location);
};

$("clear").onclick = async () => {
  await chrome.storage.local.remove("location");
  showStatus(null);
};

chrome.storage.local.get("location").then(({ location }) => {
  showStatus(location);
  if (location) pick(L.latLng(location.latitude, location.longitude));
  if (location) map.setView([location.latitude, location.longitude], 12);
});
showSaved();
