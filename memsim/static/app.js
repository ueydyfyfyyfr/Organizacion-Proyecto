const $ = (id) => document.getElementById(id);

const state = {
  snapshot: null,
  lastAccess: null,
  reportText: "",
};

const elements = {
  avgLatency: $("avg-latency"),
  throughput: $("throughput"),
  totalAccesses: $("total-accesses"),
  cacheAccesses: $("cache-accesses"),
  hitRate: $("hit-rate"),
  cacheHitRate: $("cache-hit-rate"),
  totalLatency: $("total-latency"),
  ramAccesses: $("ram-accesses"),
  storageAccesses: $("storage-accesses"),
  levels: $("levels"),
  chain: $("access-chain"),
  compare: $("compare-results"),
  chart: $("chart"),
  btnReport: $("btn-report"),
};

function fmt(value) {
  if (typeof value !== "number") return value;
  if (Math.abs(value) >= 1000) return value.toFixed(0);
  return value.toFixed(2);
}

function pct(value) {
  return `${Math.max(0, Math.min(100, value)).toFixed(1)}%`;
}

async function apiGet(path) {
  const res = await fetch(path);
  return res.json();
}

async function apiPost(path, data) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  return res.json();
}

function calcHitRate(metrics) {
  const hits =
    metrics.hits.registers +
    metrics.hits.cache +
    metrics.hits.ram +
    metrics.hits.storage;
  const misses =
    metrics.misses.registers +
    metrics.misses.cache +
    metrics.misses.ram +
    metrics.misses.storage;
  const total = hits + misses;
  return total === 0 ? 0 : (hits / total) * 100;
}

function calcCacheHitRate(metrics) {
  const hits = metrics.hits.cache;
  const total = metrics.hits.cache + metrics.misses.cache;
  return total === 0 ? 0 : (hits / total) * 100;
}

function renderSnapshot(snapshot) {
  if (!snapshot) return;
  state.snapshot = snapshot;
  const metrics = snapshot.metrics;

  elements.avgLatency.textContent = fmt(metrics.avg_latency);
  elements.throughput.textContent = fmt(metrics.throughput);
  elements.totalAccesses.textContent = fmt(metrics.total_accesses);
  elements.cacheAccesses.textContent = fmt(
    metrics.hits.cache + metrics.misses.cache
  );
  elements.hitRate.textContent = pct(calcHitRate(metrics));
  elements.cacheHitRate.textContent = pct(calcCacheHitRate(metrics));
  elements.totalLatency.textContent = fmt(metrics.total_latency);
  elements.ramAccesses.textContent = fmt(
    metrics.hits.ram + metrics.misses.ram
  );
  elements.storageAccesses.textContent = fmt(
    metrics.hits.storage + metrics.misses.storage
  );

  renderLevels(snapshot.levels);
  renderChart(metrics);
  updateReport(metrics);
}

function renderLevels(levels) {
  elements.levels.innerHTML = "";
  ["registers", "cache", "ram", "storage"].forEach((level) => {
    const data = levels[level];
    const div = document.createElement("div");
    div.className = "level";

    const header = document.createElement("div");
    header.className = "level-header";
    const nameSpan = document.createElement("span");
    nameSpan.textContent = level.toUpperCase();
    const capSpan = document.createElement("span");
    capSpan.className = "pill";
    capSpan.textContent = "cap " + data.capacity;
    header.appendChild(nameSpan);
    header.appendChild(capSpan);

    const usedDiv = document.createElement("div");
    usedDiv.textContent = "Usado: " + data.used;
    const policyDiv = document.createElement("div");
    policyDiv.textContent = "Política: " + (data.policy ?? "-");

    div.appendChild(header);
    div.appendChild(usedDiv);
    div.appendChild(policyDiv);
    elements.levels.appendChild(div);
  });
}

function renderChain(result) {
  if (!result) {
    elements.chain.innerHTML = "";
    const p = document.createElement("p");
    p.className = "hint";
    p.textContent = "Sin más pasos.";
    elements.chain.appendChild(p);
    return;
  }
  elements.chain.innerHTML = "";
  result.chain.forEach((item) => {
    const row = document.createElement("div");
    row.className = "chain-item " + (item.hit ? "hit" : "miss");
    const levelSpan = document.createElement("span");
    levelSpan.textContent = item.level;
    const infoSpan = document.createElement("span");
    infoSpan.textContent = (item.hit ? "hit" : "miss") + " | lat " + item.latency;
    row.appendChild(levelSpan);
    row.appendChild(infoSpan);
    elements.chain.appendChild(row);
  });
}

function renderCompare(results) {
  elements.compare.innerHTML = "";
  Object.entries(results).forEach(([name, payload]) => {
    const metrics = payload.metrics;
    const row = document.createElement("div");
    row.className = "compare-row";
    const title = document.createElement("strong");
    title.textContent = name.toUpperCase();
    const latSpan = document.createElement("span");
    latSpan.textContent = "Latencia promedio: " + fmt(metrics.avg_latency);
    const thSpan = document.createElement("span");
    thSpan.textContent = "Throughput: " + fmt(metrics.throughput);
    const accSpan = document.createElement("span");
    accSpan.textContent = "Accesos: " + fmt(metrics.total_accesses);
    row.appendChild(title);
    row.appendChild(latSpan);
    row.appendChild(thSpan);
    row.appendChild(accSpan);
    elements.compare.appendChild(row);
  });
}

function renderChart(metrics) {
  const ctx = elements.chart.getContext("2d");
  const width = elements.chart.width;
  const height = elements.chart.height;
  ctx.clearRect(0, 0, width, height);

  const bars = [
    { name: "reg", value: metrics.hits.registers + metrics.misses.registers },
    { name: "cache", value: metrics.hits.cache + metrics.misses.cache },
    { name: "ram", value: metrics.hits.ram + metrics.misses.ram },
    { name: "storage", value: metrics.hits.storage + metrics.misses.storage },
  ];

  const max = Math.max(1, ...bars.map((b) => b.value));
  const barWidth = width / bars.length - 20;

  bars.forEach((bar, i) => {
    const x = 20 + i * (barWidth + 20);
    const h = (bar.value / max) * (height - 40);
    ctx.fillStyle = "#1b4d89";
    ctx.fillRect(x, height - h - 20, barWidth, h);
    ctx.fillStyle = "#1f2a37";
    ctx.font = "12px JetBrains Mono";
    ctx.fillText(bar.name, x, height - 4);
  });
}

function updateReport(metrics) {
  const hitRate = calcHitRate(metrics);
  const cacheHitRate = calcCacheHitRate(metrics);
  const summaryLines = [
    "Resumen ejecutivo",
    `Accesos totales: ${fmt(metrics.total_accesses)}`,
    `Latencia promedio: ${fmt(metrics.avg_latency)}`,
    `Throughput: ${fmt(metrics.throughput)}`,
    `Hit rate global: ${pct(hitRate)}`,
    `Hit rate en cache: ${pct(cacheHitRate)}`,
    `Accesos a RAM: ${fmt(metrics.hits.ram + metrics.misses.ram)}`,
    `Accesos a almacenamiento: ${fmt(
      metrics.hits.storage + metrics.misses.storage
    )}`,
  ];
  state.reportText = summaryLines.join("\n");
}

function copyReport() {
  if (!state.reportText) return;
  navigator.clipboard.writeText(state.reportText);
  if (elements.btnReport) {
    elements.btnReport.textContent = "Resumen copiado";
    setTimeout(() => {
      elements.btnReport.textContent = "Generar resumen";
    }, 1500);
  }
}

async function init() {
  const status = await apiGet("/api/status");
  renderSnapshot(status);
}

async function applyConfig() {
  const payload = {
    registers: Number($("cfg-registers").value),
    cache: Number($("cfg-cache").value),
    ram: Number($("cfg-ram").value),
    storage: Number($("cfg-storage").value),
    cache_policy: $("cfg-policy").value,
  };
  const snapshot = await apiPost("/api/config", payload);
  renderSnapshot(snapshot);
}

async function applyDataset() {
  const payload = {
    pattern: $("ds-pattern").value,
    size: Number($("ds-size").value),
    address_space: Number($("ds-address-space").value),
    hotset_size: Number($("ds-hotset").value),
    matrix_rows: Number($("ds-rows").value),
    matrix_cols: Number($("ds-cols").value),
    tile: Number($("ds-tile").value),
  };
  const snapshot = await apiPost("/api/dataset", payload);
  renderSnapshot(snapshot);
}

async function step() {
  const payload = await apiGet("/api/step");
  state.lastAccess = payload.result;
  renderChain(payload.result);
  renderSnapshot(payload.snapshot);
}

async function run() {
  const steps = Number($("run-steps").value);
  const payload = await apiGet(`/api/run?steps=${steps}`);
  if (payload.results.length > 0) {
    const last = payload.results[payload.results.length - 1];
    state.lastAccess = last;
    renderChain(last);
  } else {
    renderChain(null);
  }
  renderSnapshot(payload.snapshot);
}

async function reset() {
  const snapshot = await apiGet("/api/reset");
  renderSnapshot(snapshot);
  renderChain(null);
}

async function compare() {
  const payload = await apiGet("/api/compare?policies=lru,fifo,random");
  renderCompare(payload.results);
}

function setPreset(preset) {
  $("ds-pattern").value = preset.pattern;
  $("ds-size").value = preset.size;
  $("ds-address-space").value = preset.addressSpace;
  $("ds-hotset").value = preset.hotset;
  $("ds-rows").value = preset.rows;
  $("ds-cols").value = preset.cols;
  $("ds-tile").value = preset.tile;
}

async function runDemo() {
  setPreset({
    pattern: "matrix",
    size: 512,
    addressSpace: 4096,
    hotset: 32,
    rows: 512,
    cols: 512,
    tile: 32,
  });
  await applyDataset();
  await run();
}

const presets = {
  ia: {
    pattern: "matrix",
    size: 1024,
    addressSpace: 8192,
    hotset: 64,
    rows: 1024,
    cols: 1024,
    tile: 64,
  },
  analitica: {
    pattern: "sequential",
    size: 2048,
    addressSpace: 4096,
    hotset: 32,
    rows: 512,
    cols: 512,
    tile: 32,
  },
  web: {
    pattern: "repeated",
    size: 512,
    addressSpace: 1024,
    hotset: 24,
    rows: 256,
    cols: 256,
    tile: 16,
  },
};

function bind(id, handler) {
  const el = $(id);
  if (el) {
    el.addEventListener("click", handler);
  }
}

document.addEventListener("DOMContentLoaded", () => {
  bind("btn-apply", applyConfig);
  bind("btn-dataset", applyDataset);
  bind("btn-step", step);
  bind("btn-run", run);
  bind("btn-reset", reset);
  bind("btn-compare", compare);
  bind("btn-demo", runDemo);
  bind("preset-ia", () => setPreset(presets.ia));
  bind("preset-analitica", () => setPreset(presets.analitica));
  bind("preset-web", () => setPreset(presets.web));
  bind("btn-report", copyReport);
});

init();
