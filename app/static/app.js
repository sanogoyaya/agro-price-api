// Agro-Price web interface: talks to the JSON API of the same app.
"use strict";

const MARKET_LABELS = { Yaounde: "Yaoundé" };
const marketLabel = (m) => MARKET_LABELS[m] || m;
const capitalize = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const fcfa = (n) => new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 }).format(n);

const $ = (id) => document.getElementById(id);
const priceCache = {};

async function getJSON(url, options) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || `The server answered with error ${response.status}.`);
  }
  return data;
}

async function getPrices(product) {
  if (!priceCache[product]) {
    priceCache[product] = await getJSON(`/prices/${encodeURIComponent(product)}`);
  }
  return priceCache[product];
}

// ---- Version and pod (shows which replica answered) ----
async function refreshRuntime() {
  try {
    const info = await getJSON("/info");
    $("runtime").innerHTML = `Version <strong>${info.version}</strong>, served by pod <strong>${info.pod}</strong>`;
    return info;
  } catch {
    $("runtime").textContent = "Version unknown: the API did not answer.";
    return null;
  }
}

// ---- Price board ----
function renderBoard(data) {
  const entries = Object.entries(data.markets).sort((a, b) => a[1] - b[1]); // cheapest first
  const values = entries.map(([, v]) => v);
  const max = Math.max(...values);
  const min = Math.min(...values);

  $("board-product").textContent = data.product;
  $("markets").innerHTML = entries
    .map(([market, price]) => `
      <li class="market${price === min ? " cheapest" : ""}">
        <span class="market-name">${marketLabel(market)}</span>
        <span class="market-track" aria-hidden="true"><span class="market-bar" style="--w:0%" data-w="${(price / max) * 100}%"></span></span>
        <span class="market-price">${fcfa(price)}<small>FCFA/kg</small></span>
      </li>`)
    .join("");

  // let the bars grow after they are on the page
  requestAnimationFrame(() => {
    document.querySelectorAll(".market-bar").forEach((bar) => {
      bar.style.setProperty("--w", bar.dataset.w);
    });
  });

  const spread = max - min;
  $("board-note").innerHTML =
    `Average <strong>${fcfa(data.average)} FCFA/kg</strong> across ${entries.length} markets. ` +
    `Buying in the cheapest market saves <strong>${fcfa(spread)} FCFA</strong> per kg.`;
}

async function selectProduct(product) {
  document.querySelectorAll("#picker button").forEach((b) => {
    b.setAttribute("aria-checked", String(b.dataset.product === product));
  });
  try {
    renderBoard(await getPrices(product));
  } catch (err) {
    $("markets").innerHTML = `<li class="error">${err.message}</li>`;
  }
}

// ---- Calculator ----
async function fillMarkets(product) {
  const data = await getPrices(product);
  const current = $("f-market").value;
  $("f-market").innerHTML = Object.entries(data.markets)
    .sort((a, b) => a[1] - b[1])
    .map(([m, p]) => `<option value="${m}">${marketLabel(m)} (${fcfa(p)} FCFA/kg)</option>`)
    .join("");
  if (data.markets[current] !== undefined) $("f-market").value = current;
}

function showError(message) {
  $("calc-error").textContent = message;
  $("calc-error").hidden = false;
}

function renderReceipt(input, result, unitPrice, pod) {
  const goods = unitPrice * input.quantity_kg;
  const marginAmount = result.total_fcfa - goods - input.transport_cost;
  $("receipt").innerHTML = `
    <h3>${input.quantity_kg} kg of ${result.product}</h3>
    <p class="receipt-sub">Bought at ${marketLabel(result.market)} market, ${fcfa(unitPrice)} FCFA/kg</p>
    <dl>
      <dt>Produce</dt><dd>${fcfa(goods)} FCFA</dd>
      <dt>Transport</dt><dd>${fcfa(input.transport_cost)} FCFA</dd>
      <dt>Margin (${input.margin_percent}%)</dt><dd>${fcfa(marginAmount)} FCFA</dd>
      <dt class="total-label">Total cost</dt><dd class="total-value">${fcfa(result.total_fcfa)}<small>FCFA</small></dd>
    </dl>
    ${pod ? `<p class="receipt-pod">Calculated by pod ${pod}</p>` : ""}`;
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

  if (!(input.quantity_kg > 0)) return showError("Enter a quantity greater than 0 kg.");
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
    const info = await refreshRuntime();
    renderReceipt(input, result, unitPrice, info && info.pod);
  } catch (err) {
    showError(err.message);
  } finally {
    button.disabled = false;
    button.textContent = "Calculate cost";
  }
}

// ---- Start ----
async function start() {
  refreshRuntime();
  try {
    const { products } = await getJSON("/products");
    const first = products.includes("maize") ? "maize" : products[0];

    $("picker").innerHTML = products
      .map((p) => `<button type="button" role="radio" aria-checked="false" data-product="${p}">${capitalize(p)}</button>`)
      .join("");
    $("picker").addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-product]");
      if (btn) selectProduct(btn.dataset.product);
    });

    $("f-product").innerHTML = products.map((p) => `<option value="${p}">${capitalize(p)}</option>`).join("");
    $("f-product").value = first;
    $("f-product").addEventListener("change", () => fillMarkets($("f-product").value));

    await selectProduct(first);
    await fillMarkets(first);
    $("calc-form").addEventListener("submit", onCalculate);
  } catch (err) {
    $("markets").innerHTML = `<li class="error">Prices could not be loaded: ${err.message}</li>`;
  }
}

start();
