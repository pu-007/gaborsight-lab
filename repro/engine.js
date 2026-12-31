// DOM-free adapter for the MoonBit exports in engine/cmd/gabor.
// All paths are relative to this module, including under the Pages prefix.
const engines = new Map();
const side = 96;
const scienceSha256 = "d6a63f908ab72ed85bbd9bf7fa32321c81e66c66c8a26d11174b011db6d270ed";

// build.mbtx checks these labels against the actual MoonBit presets before
// writing assets. Validate even when any or all backend files are offline.
const command = `# Linux/WSL · moon 0.1.20261218 / moonc v1.0.0-rc3 · C compiler, sha256sum, unzip, diff
export MOON_WORK=off
moon update
moonx repro/engine/build.mbtx`;

// ID, orientation (deg), frequency (cpd), contrast, phase (deg), ppd
const labels = [
  ["gabor-0", 0, 2, 0.4, 0, 32],
  ["gabor-1", 0, 2, 0.8, 0, 32],
  ["gabor-2", 0, 4, 0.4, 0, 32],
  ["gabor-3", 0, 4, 0.8, 0, 32],
  ["gabor-4", 45, 2, 0.4, 0, 32],
  ["gabor-5", 45, 2, 0.8, 0, 32],
  ["gabor-6", 45, 4, 0.4, 0, 32],
  ["gabor-7", 45, 4, 0.8, 0, 32],
  ["gabor-8", 90, 2, 0.4, 0, 32],
  ["gabor-9", 90, 2, 0.8, 0, 32],
  ["gabor-10", 90, 4, 0.4, 0, 32],
  ["gabor-11", 90, 4, 0.8, 0, 32]
];

function mismatch(message) {
  const error = new Error(message);
  error.code = "REFERENCE_MISMATCH";
  throw error;
}

// Relative URLs discard a module's query. Forward the site's build identifier
// to each child, keeping the standalone adapter usable without a site stamp.
function assetURL(name) {
  const url = new URL(name, import.meta.url);
  url.search = new URL(import.meta.url).search;
  return url;
}

async function fetchAsset(name, options) {
  const response = await fetch(assetURL(name), options);
  if (!response.ok) throw new Error(name + " HTTP " + response.status);
  return response;
}

export async function loadReference(expectedSha256) {
  const response = await fetchAsset("native.json", {cache: "no-cache"});
  const bytes = await response.arrayBuffer();
  if (expectedSha256 !== undefined || new URL(import.meta.url).searchParams.has("v")) {
    const digest = await crypto.subtle.digest("SHA-256", bytes);
    const actual = Array.from(new Uint8Array(digest), byte => byte.toString(16).padStart(2, "0")).join("");
    if (actual !== expectedSha256) mismatch("Native 参考文件与构建摘要不符。");
  }
  const data = JSON.parse(new TextDecoder("utf-8", {fatal: true}).decode(bytes));
  if (data?.schema !== 1 || data.scienceVersion !== "0.6.1" ||
      data.scienceSha256 !== scienceSha256 || data.command !== command ||
      !Array.isArray(data.cases) || data.cases.length !== labels.length) {
    mismatch("Native 参考的来源、版本、命令或样本数量不符。");
  }
  for (const [index, item] of data.cases.entries()) {
    const [id, orientation, frequency, contrast, phase, ppd] = labels[index];
    const params = item?.params;
    if (item?.id !== id || item.width !== side || item.height !== side ||
        !params || Object.keys(params).length !== 5 || params.orientationDeg !== orientation ||
        params.frequencyCpd !== frequency || params.contrast !== contrast ||
        params.phaseDeg !== phase || params.ppd !== ppd) {
      mismatch("Native 参考与预设 " + id + " 的标识、尺寸或参数不符。");
    }
    if (!Array.isArray(item.pixels) || item.pixels.length !== item.width * item.height ||
        !item.pixels.every(value => Number.isInteger(value) && value >= 0 && value <= 255)) {
      mismatch("Native 参考 " + id + " 的灰度数据无效。");
    }
  }
  return data;
}

async function loadEngine(backend) {
  if (backend === "js") return import(assetURL("gabor.js"));
  if (backend !== "wasm" && backend !== "wasm-gc") throw new Error("Unknown backend");

  // Probe the runtime independently of the downloaded binary. A malformed
  // asset, failed fetch or instantiation error must surface as a load error.
  const wasm = globalThis.WebAssembly;
  const gc = backend === "wasm-gc";
  // Empty module with one empty struct type (GC proposal).
  const struct = Uint8Array.of(0, 97, 115, 109, 1, 0, 0, 0, 1, 3, 1, 95, 0);
  if (!wasm?.instantiate || (gc && !wasm.validate?.(struct))) {
    const error = new Error(backend + " unavailable");
    error.code = "UNSUPPORTED";
    throw error;
  }
  const response = await fetchAsset(gc ? "gabor-gc.wasm" : "gabor.wasm");
  const { instance } = await wasm.instantiate(await response.arrayBuffer());
  return instance.exports;
}

function ready(backend) {
  if (!engines.has(backend)) {
    const loading = loadEngine(backend).then(engine => {
      // Warm up the module before timing the first request.
      if (engine.render(0) !== side * side || engine.pixel(0) < 0) {
        throw new Error("Invalid engine output");
      }
      return engine;
    }).catch(error => {
      engines.delete(backend);
      throw error;
    });
    engines.set(backend, loading);
  }
  return engines.get(backend);
}

export async function runBackend(backend, id) {
  const index = labels.findIndex(([label]) => id === label);
  if (index < 0) throw new Error("Unknown preset");
  const engine = await ready(backend);
  // Synchronous render and copy: another request cannot replace the active
  // frame mid-read. Timing excludes loading, warmup, comparison and display.
  const start = performance.now();
  const count = engine.render(index);
  if (count !== side * side) throw new Error("Unexpected frame size");
  const pixels = new Uint8Array(count);
  for (let i = 0; i < count; i++) {
    const value = engine.pixel(i);
    if (!Number.isInteger(value) || value < 0 || value > 255) {
      throw new Error("Invalid gray8 value at " + i);
    }
    pixels[i] = value;
  }
  return { pixels, elapsedMs: performance.now() - start };
}
