// SeatBook 1.0 – browser code (Aavaram Travels, fictional)
"use strict";
const $ = (id) => document.getElementById(id);
const rupees = (n) => "Rs. " + Number(n).toLocaleString("en-IN");
let currentTrip = null;
let selected = [];

async function api(method, path, body) {
  const opts = { method, headers: {} };
  if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const res = await fetch(path, opts);
  let data = {};
  try { data = await res.json(); } catch (e) { data = { message: "Server error (" + res.status + ")" }; }
  return { ok: res.ok, status: res.status, data };
}

async function init() {
  const h = await api("GET", "/api/health");
  if (h.ok) {
    $("version").textContent = "v" + h.data.version;
    const today = h.data.now.slice(0, 10);
    const max = new Date(today + "T00:00:00");
    max.setDate(max.getDate() + 30);
    $("date").min = today;
    $("date").max = max.toISOString().slice(0, 10);
    $("date").value = today;
  }
}

// ---------- 1. Search ----------
$("search-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const from = $("from").value, to = $("to").value, date = $("date").value;
  $("results").replaceChildren();
  $("search-msg").textContent = "";
  hideBookingSteps();
  const q = new URLSearchParams({ from, to, date });
  const r = await api("GET", "/api/trips?" + q.toString());
  if (!r.ok) { $("search-msg").textContent = r.data.message; return; }
  if (r.data.trips.length === 0) {
    $("search-msg").innerHTML = "No buses found from " + from + " to " + to + " on " + date + ".";
    return;
  }
  for (const t of r.data.trips) {
    const card = document.createElement("div");
    card.className = "trip";
    card.dataset.testid = "trip-card";
    const info = document.createElement("div");
    info.textContent = `${t.from} → ${t.to} · departs ${t.departure.replace("T", " ")} · ${rupees(t.fare)} · ${t.seats_free} seats free` +
      (t.operator_cancelled ? " · CANCELLED BY OPERATOR" : "");
    const btn = document.createElement("button");
    btn.textContent = "Select seats";
    btn.dataset.testid = "select-trip";
    btn.disabled = t.operator_cancelled;
    btn.addEventListener("click", () => openSeats(t));
    card.append(info, btn);
    $("results").append(card);
  }
});

function hideBookingSteps() {
  $("seat-section").hidden = true;
  $("passenger-section").hidden = true;
  $("confirmation").hidden = true;
}

// ---------- 2. Seats ----------
async function openSeats(t) {
  currentTrip = t;
  selected = [];
  $("trip-label").textContent = `(${t.from} → ${t.to}, ${t.departure.replace("T", " ")})`;
  const r = await api("GET", `/api/trips/${t.trip_id}/seats`);
  const taken = new Set(r.data.taken || []);
  const map = $("seat-map");
  map.replaceChildren();
  for (let row = 0; row < 10; row++) {
    for (let col = 0; col < 5; col++) {
      if (col === 2) { const a = document.createElement("span"); a.className = "aisle"; map.append(a); continue; }
      const n = row * 4 + (col < 2 ? col : col - 1) + 1;
      const b = document.createElement("button");
      b.type = "button";
      b.className = "seat" + (taken.has(n) ? " taken" : "");
      b.textContent = n;
      b.dataset.testid = "seat-" + n;
      b.disabled = taken.has(n);
      b.addEventListener("click", () => toggleSeat(n, b));
      map.append(b);
    }
  }
  $("seat-msg").textContent = "";
  $("seat-section").hidden = false;
  $("passenger-section").hidden = true;
  $("confirmation").hidden = true;
  renderPassengers();
}

function toggleSeat(n, btn) {
  const i = selected.indexOf(n);
  if (i >= 0) { selected.splice(i, 1); btn.classList.remove("selected"); }
  else {
    if (selected.length >= 6) { $("seat-msg").textContent = "You can select up to 6 seats."; return; }
    selected.push(n); btn.classList.add("selected");
  }
  $("seat-msg").textContent = selected.length ? "Selected: " + selected.join(", ") : "";
  renderPassengers();
}

function renderPassengers() {
  const box = $("passengers");
  const old = {};
  box.querySelectorAll(".pax").forEach((d) => {
    old[d.dataset.seat] = { name: d.querySelector(".pname").value, age: d.querySelector(".page").value };
  });
  box.replaceChildren();
  for (const n of selected) {
    const d = document.createElement("div");
    d.className = "pax";
    d.dataset.seat = n;
    const title = document.createElement("strong");
    title.textContent = "Seat " + n;
    const l1 = document.createElement("label"); l1.textContent = "Name";
    const name = document.createElement("input"); name.className = "pname"; name.dataset.testid = "name-" + n;
    const l2 = document.createElement("label"); l2.textContent = "Age";
    const age = document.createElement("input"); age.className = "page"; age.type = "number"; age.dataset.testid = "age-" + n;
    if (old[n]) { name.value = old[n].name; age.value = old[n].age; }
    l1.append(name); l2.append(age);
    d.append(title, document.createElement("br"), l1, l2);
    box.append(d);
  }
  $("passenger-section").hidden = selected.length === 0;
  $("price").hidden = true;
  $("book-msg").textContent = "";
}

function bookingBody() {
  const passengers = [...$("passengers").querySelectorAll(".pax")].map((d) => {
    const ageText = d.querySelector(".page").value.trim();
    return { name: d.querySelector(".pname").value, age: ageText === "" ? null : Number(ageText), seat: Number(d.dataset.seat) };
  });
  return { trip_id: currentTrip.trip_id, passengers, phone: $("phone").value.trim(), email: $("email").value.trim(),
           promo: $("promo").value, flexi: $("flexi").checked };
}

function showPrice(p) {
  $("p-subtotal").textContent = rupees(p.subtotal);
  $("p-discount").textContent = "- " + rupees(p.discount);
  $("p-gst").textContent = rupees(p.gst);
  $("p-flexi").textContent = rupees(p.flexi_fee);
  $("p-total").textContent = rupees(p.total);
  $("price").hidden = false;
}

// ---------- 3. Price and book ----------
$("quote-btn").addEventListener("click", async () => {
  $("book-msg").textContent = "";
  const r = await api("POST", "/api/quote", bookingBody());
  if (!r.ok) { $("price").hidden = true; $("book-msg").textContent = r.data.message; return; }
  showPrice(r.data);
});

$("book-btn").addEventListener("click", async () => {
  $("book-msg").textContent = "";
  const r = await api("POST", "/api/bookings", bookingBody());
  if (!r.ok) { $("book-msg").textContent = r.data.message; return; }
  $("c-pnr").textContent = r.data.pnr;
  $("c-total").textContent = rupees(r.data.price.total);
  $("seat-section").hidden = true;
  $("passenger-section").hidden = true;
  $("confirmation").hidden = false;
});

$("new-btn").addEventListener("click", () => {
  hideBookingSteps();
  $("results").replaceChildren();
  window.scrollTo(0, 0);
});

// ---------- My booking ----------
$("find-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  await showBooking($("pnr-input").value.trim());
});

async function showBooking(pnr) {
  $("find-msg").textContent = "";
  $("booking-details").hidden = true;
  if (!pnr) { $("find-msg").textContent = "Enter your PNR."; return; }
  const r = await api("GET", "/api/bookings/" + encodeURIComponent(pnr));
  if (!r.ok) { $("find-msg").textContent = r.data.message || "Could not load the booking."; return; }
  const b = r.data;
  $("b-pnr").textContent = b.pnr;
  $("b-trip").textContent = b.trip_id;
  $("b-status").textContent = b.status;
  $("b-total").textContent = rupees(b.price.total);
  const ul = $("b-passengers");
  ul.replaceChildren();
  for (const p of b.passengers) {
    const li = document.createElement("li");
    li.textContent = `Seat ${p.seat}: ${p.name} (${p.age}, ${p.category}) – ${rupees(p.fare)}`;
    ul.append(li);
  }
  $("cancel-btn").disabled = b.status !== "CONFIRMED";
  $("refund-msg").textContent = b.status === "CANCELLED" ? `Refund: ${rupees(b.refund)} (${b.refund_percent}%)` : "";
  $("booking-details").hidden = false;
}

$("cancel-btn").addEventListener("click", async () => {
  const pnr = $("b-pnr").textContent;
  const r = await api("POST", `/api/bookings/${encodeURIComponent(pnr)}/cancel`);
  if (!r.ok) { $("refund-msg").textContent = r.data.message; return; }
  await showBooking(pnr);
});

init();
