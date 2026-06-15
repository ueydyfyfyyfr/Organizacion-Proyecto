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

function showError(message) {
  const container = $("error-banner");
  if (container) {
    container.textContent = message;
    container.hidden = false;
    setTimeout(() => {
      container.hidden = true;
    }, 5000);
  } else {
    console.error(message);
  }
}

async function apiGet(path) {
  let res;
  try {
    res = await fetch(path);
  } catch (err) {
    throw new Error(`network error fetching ${path}: ${err.message}`);
  }
  const body = await res.json();
  if (!res.ok) {
    throw new Error(body.error || `request failed with status ${res.status}`);
  }
  return body;
}

async function apiPost(path, data) {
  let res;
  try {
    res = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(data),
    });
  } catch (err) {
    throw new Error(`network error posting ${path}: ${err.message}`);
  }
  const body = await res.json();
  if (!res.ok) {
    throw new Error(body.error || `request failed with status ${res.status}`);
  }
  return body;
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
    div.innerHTML = `
      <div class="level-header">
        <span>${level.toUpperCase()}</span>
        <span class="pill">cap ${data.capacity}</span>
      </div>
      <div>Usado: ${data.used}</div>
      <div>Política: ${data.policy ?? "-"}</div>
    `;
    elements.levels.appendChild(div);
  });
}

function renderChain(result) {
  if (!result) {
    elements.chain.innerHTML = "<p class='hint'>Sin más pasos.</p>";
    return;
  }
  elements.chain.innerHTML = "";
  result.chain.forEach((item) => {
    const row = document.createElement("div");
    row.className = `chain-item ${item.hit ? "hit" : "miss"}`;
    row.innerHTML = `
      <span>${item.level}</span>
      <span>${item.hit ? "hit" : "miss"} | lat ${item.latency}</span>
    `;
    elements.chain.appendChild(row);
  });
}

function renderCompare(results) {
  elements.compare.innerHTML = "";
  Object.entries(results).forEach(([name, payload]) => {
    const metrics = payload.metrics;
    const row = document.createElement("div");
    row.className = "compare-row";
    row.innerHTML = `
      <strong>${name.toUpperCase()}</strong>
      <span>Latencia promedio: ${fmt(metrics.avg_latency)}</span>
      <span>Throughput: ${fmt(metrics.throughput)}</span>
      <span>Accesos: ${fmt(metrics.total_accesses)}</span>
    `;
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

async function copyReport() {
  if (!state.reportText) return;
  try {
    await navigator.clipboard.writeText(state.reportText);
  } catch (err) {
    showError("No se pudo copiar al portapapeles");
    return;
  }
  if (elements.btnReport) {
    elements.btnReport.textContent = "Resumen copiado";
    setTimeout(() => {
      elements.btnReport.textContent = "Generar resumen";
    }, 1500);
  }
}

async function init() {
  try {
    const status = await apiGet("/api/status");
    renderSnapshot(status);
  } catch (err) {
    showError("Error al cargar el estado inicial: " + err.message);
  }
}

async function applyConfig() {
  try {
    const payload = {
      registers: Number($("cfg-registers").value),
      cache: Number($("cfg-cache").value),
      ram: Number($("cfg-ram").value),
      storage: Number($("cfg-storage").value),
      cache_policy: $("cfg-policy").value,
    };
    const snapshot = await apiPost("/api/config", payload);
    renderSnapshot(snapshot);
  } catch (err) {
    showError("Error al aplicar configuración: " + err.message);
  }
}

async function applyDataset() {
  try {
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
  } catch (err) {
    showError("Error al cargar dataset: " + err.message);
  }
}

async function step() {
  try {
    const payload = await apiGet("/api/step");
    state.lastAccess = payload.result;
    renderChain(payload.result);
    renderSnapshot(payload.snapshot);
  } catch (err) {
    showError("Error en paso: " + err.message);
  }
}

async function run() {
  try {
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
  } catch (err) {
    showError("Error al ejecutar: " + err.message);
  }
}

async function reset() {
  try {
    const snapshot = await apiGet("/api/reset");
    renderSnapshot(snapshot);
    renderChain(null);
  } catch (err) {
    showError("Error al reiniciar: " + err.message);
  }
}

async function compare() {
  try {
    const payload = await apiGet("/api/compare?policies=lru,fifo,random");
    renderCompare(payload.results);
  } catch (err) {
    showError("Error al comparar políticas: " + err.message);
  }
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
  try {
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
  } catch (err) {
    showError("Error en demo: " + err.message);
  }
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
