const $ = (id) => document.getElementById(id);
const STORE = "savedPlaces";

const map = L.map("map", { worldCopyJump: true }).setView([30, 0], 2);
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  maxZoom: 19,
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
}).addTo(map);

let selected = null; // { name, lat, lng }
let marker = null;
let busy = false;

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
  $("message").textContent = "";
  updateButtons();
}

function pick(latlng) {
  const { lat, lng } = latlng.wrap();
  select({ name: coords(lat, lng), lat, lng });
}
map.on("click", (e) => pick(e.latlng));

function updateButtons() {
  $("set").disabled = busy || !selected;
  $("clear").disabled = busy;
  $("save").disabled = !selected;
}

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

function loadSaved() {
  try {
    const places = JSON.parse(localStorage.getItem(STORE));
    return Array.isArray(places) ? places : [];
  } catch {
    return [];
  }
}

function showSaved(places) {
  localStorage.setItem(STORE, JSON.stringify(places));
  const rows = places.map((p) => item(p, () => showSaved(loadSaved().filter((q) => q.lat !== p.lat || q.lng !== p.lng))));
  $("saved").replaceChildren(...(rows.length ? rows : [note("Nothing saved yet.")]));
}

$("save").onclick = () => {
  const name = prompt("Name this place", selected.name)?.trim();
  if (!name) return;
  const others = loadSaved().filter((p) => p.lat !== selected.lat || p.lng !== selected.lng);
  showSaved([...others, { ...selected, name }]);
};

// iPhone

function showStatus(status) {
  $("phone").classList.toggle("moved", Boolean(status.location));
  $("phone").textContent = status.location
    ? `iPhone moved to ${coords(...status.location)}`
    : status.problem || "iPhone connected";
}

async function refresh() {
  if (busy) return;
  try {
    const status = await (await fetch("/api/status")).json();
    if (!busy) showStatus(status);
  } catch {
    if (!busy) showStatus({ problem: "The app has stopped. Start it again on your computer." });
  }
}

async function send(button, working, options) {
  const label = button.textContent;
  busy = true;
  button.textContent = working;
  $("message").textContent = "";
  updateButtons();
  try {
    const response = await fetch("/api/location", options);
    const body = await response.json();
    if (response.ok) showStatus(body);
    else $("message").textContent = body.error || "That location isn't valid.";
  } catch {
    $("message").textContent = "The app has stopped. Start it again on your computer.";
  }
  busy = false;
  button.textContent = label;
  updateButtons();
}

$("set").onclick = () =>
  send($("set"), "Moving… (the first time can take a minute)", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ latitude: selected.lat, longitude: selected.lng }),
  });
$("clear").onclick = () => send($("clear"), "Restoring…", { method: "DELETE" });

showSaved(loadSaved());
refresh();
setInterval(refresh, 3000);
