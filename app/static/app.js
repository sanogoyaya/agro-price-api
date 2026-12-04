// Agro-Price web interface: talks to the JSON API of the same app.
"use strict";

const MARKET_LABELS = { Yaounde: "Yaoundé" };
const marketLabel = (m) => MARKET_LABELS[m] || m;
const capitalize = (s) => s.charAt(0).toUpperCase() + s.slice(1);
// One shared formatter: building an Intl.NumberFormat is far more costly than using one.
const FCFA_FORMAT = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 });
const fcfa = (n) => FCFA_FORMAT.format(n);

const $ = (id) => document.getElementById(id);
// Every value from the network goes through esc() before it reaches innerHTML.
const esc = (v) => String(v).replace(/[&<>"']/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const priceCache = new Map(); // product -> Promise, so parallel callers share one request

// Data the server embedded in the page (see home() in main.py). With it the first
// render needs no API call at all; without it (or if it is broken) we fall back to the API.
function readInitialData() {
  try {
    const data = JSON.parse($("initial-data").textContent);
    for (const [product, prices] of Object.entries(data.prices || {})) {
      priceCache.set(product, Promise.resolve(prices));
    }
    return data;
  } catch {
    return null;
  }
}

async function getJSON(url, options) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || `The server answered with error ${response.status}.`);
  }
  return data;
}

function getPrices(product) {
  if (!priceCache.has(product)) {
    const request = getJSON(`/prices/${encodeURIComponent(product)}`);
    priceCache.set(product, request);
    request.catch(() => priceCache.delete(product)); // never cache a failure
  }
  return priceCache.get(product);
}

// Returns a function that tells whether a request is still the latest one, so a
// slow old response cannot overwrite a newer one (the user clicks quickly).
function latestOnly() {
  let counter = 0;
  return () => {
    const ticket = ++counter;
    return () => ticket === counter;
  };
}
const boardRequest = latestOnly();
const marketsRequest = latestOnly();

// ---- Version and pod (shows which replica answered) ----
async function refreshRuntime() {
  try {
    const info = await getJSON("/info");
    $("runtime").innerHTML = `Version <strong>${esc(info.version)}</strong>, served by pod <strong>${esc(info.pod)}</strong>`;
    return info;
  } catch {
    $("runtime").textContent = "Version unknown: the API did not answer.";
    return null;
  }
}

// ---- Price board ----
function renderBoard(data) {
  const entries = Object.entries(data.markets).sort((a, b) => a[1] - b[1]); // cheapest first
  if (entries.length === 0) {
    $("markets").innerHTML = `<li class="error">No market prices for this product yet.</li>`;
    $("board-note").textContent = "";
    return;
  }
  const values = entries.map(([, v]) => v);
  const max = Math.max(...values);
  const min = Math.min(...values);

  $("board-product").textContent = data.product;
  $("markets").innerHTML = entries
    .map(([market, price]) => `
      <li class="market${price === min ? " cheapest" : ""}">
        <span class="market-name">${esc(marketLabel(market))}</span>
        <span class="market-track" aria-hidden="true"><span class="market-bar" style="--w:0%" data-w="${(price / max) * 100}%"></span></span>
        <span class="market-price">${fcfa(price)}<small>FCFA/kg</small></span>
      </li>`)
    .join("");

  // let the bars grow after they are on the page
  requestAnimationFrame(() => {
    $("markets").querySelectorAll(".market-bar").forEach((bar) => {
      bar.style.setProperty("--w", bar.dataset.w);
    });
  });

  const spread = max - min;
  $("board-note").innerHTML =
    `Average <strong>${fcfa(data.average)} FCFA/kg</strong> across ${entries.length} markets. ` +
    `Buying in the cheapest market saves <strong>${fcfa(spread)} FCFA</strong> per kg.`;
}

let shownProduct = null;

async function selectProduct(product) {
  if (product === shownProduct) return; // already on screen: skip re-render and bar animation
  const isLatest = boardRequest();
  document.querySelectorAll("#picker button").forEach((b) => {
    b.setAttribute("aria-checked", String(b.dataset.product === product));
  });
  try {
    const data = await getPrices(product);
    if (isLatest()) {
      renderBoard(data);
      shownProduct = product;
    }
  } catch (err) {
    if (isLatest()) {
      $("markets").innerHTML = `<li class="error">${esc(err.message)}</li>`;
      shownProduct = null; // let the user retry by clicking the same product
    }
  }
}

// ---- Calculator ----
async function fillMarkets(product) {
  const isLatest = marketsRequest();
  // Block submit until the market list matches the chosen product
  $("calc-btn").disabled = true;
  try {
    const data = await getPrices(product);
    if (!isLatest()) return;
    const current = $("f-market").value;
    $("f-market").innerHTML = Object.entries(data.markets)
      .sort((a, b) => a[1] - b[1])
      .map(([m, p]) => `<option value="${esc(m)}">${esc(marketLabel(m))} (${fcfa(p)} FCFA/kg)</option>`)
      .join("");
    if (data.markets[current] !== undefined) $("f-market").value = current;
    $("calc-error").hidden = true;
    $("calc-btn").disabled = false;
  } catch (err) {
    if (!isLatest()) return;
    $("f-market").innerHTML = "";
    showError(`Markets could not be loaded: ${err.message}`);
    // stays disabled: choosing the product again retries
  }
}

function showError(message) {
  $("calc-error").textContent = message;
  $("calc-error").hidden = false;
}

function renderReceipt(input, result, unitPrice, pod) {
  const goods = unitPrice * input.quantity_kg;
  const marginAmount = result.total_fcfa - goods - input.transport_cost;
  $("receipt").innerHTML = `
    <h3>${esc(input.quantity_kg)} kg of ${esc(result.product)}</h3>
    <p class="receipt-sub">Bought at ${esc(marketLabel(result.market))} market, ${fcfa(unitPrice)} FCFA/kg</p>
    <dl>
      <dt>Produce</dt><dd>${fcfa(goods)} FCFA</dd>
      <dt>Transport</dt><dd>${fcfa(input.transport_cost)} FCFA</dd>
      <dt>Margin (${esc(input.margin_percent)}%)</dt><dd>${fcfa(marginAmount)} FCFA</dd>
      <dt class="total-label">Total cost</dt><dd class="total-value">${fcfa(result.total_fcfa)}<small>FCFA</small></dd>
    </dl>
    ${pod ? `<p class="receipt-pod">Calculated by pod ${esc(pod)}</p>` : ""}`;
}

async function onCalculate(event) {
  event.preventDefault();
  $("calc-error").hidden = true;

  const input = {
    product: $("f-product").value,
    market: $("f-market").value,
    quantity_kg: Number($("f-qty").value),
    transport_cost: Number($("f-transport").value || 0),
    margin_percent: Number($("f-margin").value || 0),
  };

  // Number.isFinite also rejects Infinity ("1e400"), which JSON.stringify would send as null
  if (!Number.isFinite(input.quantity_kg) || input.quantity_kg <= 0) {
    return showError("Enter a quantity greater than 0 kg.");
  }
  if (!Number.isFinite(input.transport_cost) || !Number.isFinite(input.margin_percent)) {
    return showError("Transport cost and margin must be numbers.");
  }
  if (input.transport_cost < 0 || input.margin_percent < 0) {
    return showError("Transport cost and margin cannot be negative.");
  }

  const button = $("calc-btn");
  button.disabled = true;
  button.textContent = "Calculating…";
  try {
    const result = await getJSON("/calculate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    });
    const unitPrice = (await getPrices(input.product)).markets[input.market];
    // Use the pod that did the calculation. A second /info call can hit another replica.
    renderReceipt(input, result, unitPrice, result.pod);
  } catch (err) {
    showError(err.message);
  } finally {
    button.textContent = "Calculate cost";
    button.disabled = $("f-market").options.length === 0;
  }
}

// ---- Start ----
async function start() {
  const initial = readInitialData();
  // The header already shows the version and pod that served this page; ask /info only as a fallback.
  if (!initial) refreshRuntime();
  try {
    const products = initial && Array.isArray(initial.products)
      ? initial.products
      : (await getJSON("/products")).products;
    if (products.length === 0) throw new Error("no products are configured.");
    const first = products.includes("maize") ? "maize" : products[0];

    $("picker").innerHTML = products
      .map((p) => `<button type="button" role="radio" aria-checked="false" data-product="${esc(p)}">${esc(capitalize(p))}</button>`)
      .join("");
    $("picker").addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-product]");
      if (btn) selectProduct(btn.dataset.product);
    });

    $("f-product").innerHTML = products.map((p) => `<option value="${esc(p)}">${esc(capitalize(p))}</option>`).join("");
    $("f-product").value = first;
    $("f-product").addEventListener("change", () => fillMarkets($("f-product").value));

    $("calc-form").addEventListener("submit", onCalculate);
    await Promise.all([selectProduct(first), fillMarkets(first)]);
  } catch (err) {
    $("markets").innerHTML = `<li class="error">Prices could not be loaded: ${esc(err.message)}</li>`;
  }
}

start();
