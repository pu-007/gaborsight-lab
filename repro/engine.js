// DOM-free adapter for the MoonBit exports in engine/cmd/gabor.
// All paths are relative to this module, including under the Pages prefix.
const engines = new Map();
const side = 96;
const presetCount = 12;
const scienceSha256 = "d6a63f908ab72ed85bbd9bf7fa32321c81e66c66c8a26d11174b011db6d270ed";

async function fetchAsset(name) {
  const response = await fetch(new URL(name, import.meta.url));
  if (!response.ok) throw new Error(name + " HTTP " + response.status);
  return response;
}

export async function loadReference() {
  const data = await (await fetchAsset("native.json")).json();
  if (data?.schema !== 1 || data.scienceVersion !== "0.6.1" ||
      data.scienceSha256 !== scienceSha256 || data.command !== "moonx repro/engine/build.mbtx" ||
      !Array.isArray(data.cases) || data.cases.length !== presetCount) {
    throw new Error("Invalid Native reference");
  }
  for (const [index, item] of data.cases.entries()) {
    if (item?.id !== "gabor-" + index || item.width !== side || item.height !== side ||
        !["frequencyCpd", "orientationDeg", "contrast", "phaseDeg", "ppd"]
          .every(key => Number.isFinite(item.params?.[key])) ||
        !Array.isArray(item.pixels) || item.pixels.length !== item.width * item.height ||
        !item.pixels.every(value => Number.isInteger(value) && value >= 0 && value <= 255)) {
      throw new Error("Invalid Native case " + index);
    }
  }
  return data;
}

async function loadEngine(backend) {
  if (backend === "js") return import("./gabor.js");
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
  const index = typeof id === "string" ? Number(id.slice(6)) : NaN;
  if (!Number.isInteger(index) || index < 0 || index >= presetCount || id !== "gabor-" + index) {
    throw new Error("Unknown preset");
  }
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
