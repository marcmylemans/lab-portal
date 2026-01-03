const API = ""; // same origin (served by FastAPI)

const loginBtn   = document.getElementById("loginBtn");
const logoutBtn  = document.getElementById("logoutBtn");
const bookBtn    = document.getElementById("bookBtn");
const refreshBtn = document.getElementById("refreshBtn");
const startInput = document.getElementById("start");
const statusEl   = document.getElementById("status");
const bookingsEl = document.getElementById("bookings");
const bookHint   = document.getElementById("bookHint");

function getToken() {
  return localStorage.getItem("token");
}

function setToken(t) {
  if (t) localStorage.setItem("token", t);
  else localStorage.removeItem("token");
}

function authHeaders() {
  const t = getToken();
  return t ? { "Authorization": `Bearer ${t}` } : {};
}

// Capture token from URL fragment: /app/#token=...
(function captureTokenFromHash() {
  const hash = new URLSearchParams(window.location.hash.slice(1));
  const t = hash.get("token");
  if (t) {
    setToken(t);
    window.location.hash = "";
  }
})();

async function apiGet(path) {
  const r = await fetch(`${API}${path}`, { headers: { ...authHeaders() } });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

async function apiPost(path, body) {
  const r = await fetch(`${API}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify(body || {})
  });
  if (!r.ok) throw new Error(await r.text());
  return r.json();
}

function setSignedInUI(signedIn) {
  loginBtn.hidden = signedIn;
  logoutBtn.hidden = !signedIn;
  bookBtn.disabled = !signedIn || !startInput.value;
  refreshBtn.disabled = !signedIn;
  statusEl.textContent = signedIn ? "Signed in. Ready." : "Not signed in.";
  statusEl.classList.toggle("muted", true);
}

function isoFromLocalDatetime(value) {
  // value is "YYYY-MM-DDTHH:mm"
  const dt = new Date(value);
  return dt.toISOString();
}

function renderBookings(items) {
  bookingsEl.innerHTML = "";
  if (!items.length) {
    bookingsEl.innerHTML = `<div class="muted small">No bookings yet.</div>`;
    return;
  }

  for (const b of items) {
    const el = document.createElement("div");
    el.className = "item";

    const open = b.open_lab_url
      ? `<a class="btn primary" href="${b.open_lab_url}" target="_blank" rel="noreferrer">Open Lab</a>`
      : "";

    el.innerHTML = `
      <div class="topline">
        <div><b>#${b.id}</b> ${b.lab_name ? `· ${b.lab_name}` : ""}</div>
        <div class="badge">${b.status}</div>
      </div>
      <div class="meta">
        <div><span class="muted">Start:</span> ${new Date(b.starts_at).toLocaleString()}</div>
        <div><span class="muted">End:</span> ${new Date(b.ends_at).toLocaleString()}</div>
      </div>
      <div class="buttons">
        <button class="btn" data-start="${b.id}">Start</button>
        <button class="btn" data-stop="${b.id}">Stop</button>
        ${open}
      </div>
    `;

    el.querySelector(`[data-start="${b.id}"]`).onclick = async () => {
      try {
        statusEl.textContent = `Starting booking #${b.id}...`;
        await apiPost(`/bookings/${b.id}/start`);
        await loadBookings();
        statusEl.textContent = `Start requested for #${b.id}.`;
      } catch (e) {
        statusEl.textContent = `Start failed: ${e.message}`;
      }
    };

    el.querySelector(`[data-stop="${b.id}"]`).onclick = async () => {
      try {
        statusEl.textContent = `Stopping booking #${b.id}...`;
        await apiPost(`/bookings/${b.id}/stop`);
        await loadBookings();
        statusEl.textContent = `Stop requested for #${b.id}.`;
      } catch (e) {
        statusEl.textContent = `Stop failed: ${e.message}`;
      }
    };

    bookingsEl.appendChild(el);
  }
}

async function loadBookings() {
  const items = await apiGet("/bookings/me");
  renderBookings(items);
}

loginBtn.onclick = async () => {
  const r = await fetch("/auth/google/url");
  const { url } = await r.json();
  window.location.href = url;
};

logoutBtn.onclick = () => {
  setToken(null);
  setSignedInUI(false);
  bookingsEl.innerHTML = "";
};

startInput.oninput = () => {
  bookBtn.disabled = !getToken() || !startInput.value;
  if (startInput.value) {
    bookHint.textContent = "This will reserve 4 hours starting at your selected time.";
  } else {
    bookHint.textContent = "";
  }
};

bookBtn.onclick = async () => {
  try {
    const starts_at = isoFromLocalDatetime(startInput.value);
    statusEl.textContent = "Booking slot...";
    await apiPost("/bookings", { starts_at });
    startInput.value = "";
    bookBtn.disabled = true;
    await loadBookings();
    statusEl.textContent = "Booked.";
  } catch (e) {
    statusEl.textContent = `Booking failed: ${e.message}`;
  }
};

refreshBtn.onclick = async () => {
  try {
    statusEl.textContent = "Refreshing...";
    await loadBookings();
    statusEl.textContent = "Refreshed.";
  } catch (e) {
    statusEl.textContent = `Refresh failed: ${e.message}`;
  }
};

// Init
(async function init() {
  const signedIn = !!getToken();
  setSignedInUI(signedIn);
  if (signedIn) {
    try { await loadBookings(); } catch {}
  }
})();
