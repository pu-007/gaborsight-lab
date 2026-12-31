import { loadReference, runBackend } from "./engine.js";

const byId = id => document.getElementById(id);
const labels = { js: "JS", wasm: "Wasm", "wasm-gc": "Wasm GC" };
const backends = Object.keys(labels);
const controls = {
  orientationDeg: byId("orientation"),
  frequencyCpd: byId("frequency"),
  contrast: byId("contrast"),
};
const statusText = { loading: "计算中", error: "计算失败", unsupported: "不支持" };
const scienceSha256 = "d6a63f908ab72ed85bbd9bf7fa32321c81e66c66c8a26d11174b011db6d270ed";
let reference;
let selected = "js";
let current;

function validParams(p) {
  return p && Number.isFinite(p.orientationDeg) && Number.isFinite(p.phaseDeg) &&
    Number.isFinite(p.frequencyCpd) && p.frequencyCpd > 0 &&
    Number.isFinite(p.ppd) && p.ppd > 0 &&
    Number.isFinite(p.contrast) && p.contrast >= 0 && p.contrast <= 1;
}

function validateReference(data) {
  if (data?.schema !== 1 || data.scienceVersion !== "0.6.1" ||
      data.scienceSha256 !== scienceSha256 || typeof data.command !== "string" ||
      !data.command.trim() || !Array.isArray(data.cases) || !data.cases.length) {
    throw new Error("参考文件的来源、版本、命令或样本列表无效。");
  }
  const ids = new Set();
  for (const { id, width, height, params, pixels } of data.cases) {
    if (typeof id !== "string" || !id.trim() || ids.has(id) || !validParams(params)) {
      throw new Error("参考样本的标识或参数无效。");
    }
    ids.add(id);
    if (!Number.isSafeInteger(width) || width < 1 || !Number.isSafeInteger(height) || height < 1 ||
        !Array.isArray(pixels) || pixels.length !== width * height) {
      throw new Error("参考图尺寸与像素数不符。");
    }
    for (const gray of pixels) {
      if (!Number.isInteger(gray) || gray < 0 || gray > 255) {
        throw new Error("参考图含有无效的 8 位灰度值。");
      }
    }
  }
}

function compare(expected, output) {
  const { pixels, elapsedMs } = output;
  if (!(pixels instanceof Uint8Array) || pixels.length !== expected.length) {
    return { status: "error", reason: "灰度字节类型或长度不符" };
  }
  if (!Number.isFinite(elapsedMs) || elapsedMs < 0) {
    return { status: "error", reason: "运行耗时无效" };
  }
  // Copy before another call can reuse a backend's memory.
  const actual = new Uint8Array(pixels);
  let differentPixels = 0;
  let maxError = 0;
  let sumSquares = 0;
  for (let i = 0; i < expected.length; i++) {
    const difference = Math.abs(actual[i] - expected[i]);
    if (difference) differentPixels++;
    maxError = Math.max(maxError, difference);
    sumSquares += difference * difference;
  }
  const rmse = Math.sqrt(sumSquares / expected.length);
  return { status: "ok", pixels: actual, elapsedMs, differentPixels, maxError, rmse };
}

function draw(canvas, pixels, expected) {
  const { width, height } = current.sample;
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d");
  const image = context.createImageData(width, height);
  for (let i = 0; i < pixels.length; i++) {
    // Only the display copy is amplified and clamped by ImageData.
    const gray = expected ? Math.abs(pixels[i] - expected[i]) * 32 : pixels[i];
    const offset = i * 4;
    image.data[offset] = gray;
    image.data[offset + 1] = gray;
    image.data[offset + 2] = gray;
    image.data[offset + 3] = 255;
  }
  context.putImageData(image, 0, 0);
  canvas.hidden = false;
}

function placeholder(id, message) {
  const canvas = byId(id);
  canvas.hidden = true;
  canvas.width = 0;
  canvas.nextElementSibling.textContent = message;
}

function decimal(value) {
  if (value > 0 && value < 0.001) return "<0.001";
  return Number(value.toFixed(3)).toString();
}

function renderTable() {
  const rows = backends.map(backend => {
    const result = current.results[backend];
    const row = document.createElement("tr");
    row.dataset.backend = backend;
    row.dataset.status = result.status;
    row.setAttribute("aria-current", String(backend === selected));
    const header = document.createElement("th");
    header.scope = "row";
    header.textContent = labels[backend];
    const status = document.createElement("span");
    status.className = "status";
    status.textContent = statusText[result.status];
    header.append(status);
    row.append(header);
    let cells = ["—", "—", "—", "—"];
    if (result.status === "ok") {
      row.dataset.different = String(result.differentPixels > 0);
      status.textContent = result.differentPixels ? "有差异" : "一致";
      cells = [result.differentPixels, result.maxError, decimal(result.rmse), decimal(result.elapsedMs)];
    }
    for (const value of cells) row.insertCell().textContent = value;
    return row;
  });
  byId("results").replaceChildren(...rows);
}

function renderSelected() {
  const { sample, results } = current;
  const result = results[selected];
  byId("backend-label").textContent = labels[selected];
  const summary = byId("summary");
  summary.dataset.status = result.status;
  delete summary.dataset.different;
  if (result.status !== "ok") {
    const text = statusText[result.status];
    placeholder("actual", text);
    placeholder("diff", "暂无差异图");
    summary.textContent = labels[selected] + " · " + (result.reason || text);
    return;
  }
  draw(byId("actual"), result.pixels);
  draw(byId("diff"), result.pixels, sample.pixels);
  summary.dataset.different = String(result.differentPixels > 0);
  const count = sample.pixels.length.toLocaleString("zh-CN");
  const verdict = result.differentPixels
    ? result.differentPixels + " / " + count + " 像素不同"
    : count + " 个像素全部一致";
  summary.textContent = verdict + " · 最大误差 " + result.maxError + " 灰阶";
}

async function calculate(run, backend) {
  let result;
  try {
    const output = await runBackend(backend, run.sample.id);
    if (current !== run) return;
    result = compare(run.sample.pixels, output);
  } catch (error) {
    result = error?.code === "UNSUPPORTED"
      ? { status: "unsupported", reason: "当前浏览器不支持此后端" }
      : { status: "error", reason: "计算失败，请重新计算或刷新页面" };
  }
  if (current !== run) return;
  run.results[backend] = result;
  renderTable();
  if (backend === selected) renderSelected();
}

function start(sample) {
  const results = Object.fromEntries(backends.map(key => [key, { status: "loading" }]));
  current = { sample, results };
  const { width, height, params } = sample;
  for (const [key, control] of Object.entries(controls)) control.value = params[key];
  byId("case-id").textContent = sample.id;
  byId("input").textContent = JSON.stringify({ id: sample.id, width, height, params });
  byId("parameters").textContent = width + " × " + height + " px · 相位 " + params.phaseDeg +
    "° · 每度 " + params.ppd + " 像素";
  document.querySelector(".images").style.setProperty("--ratio", width + " / " + height);
  draw(byId("native"), sample.pixels);
  renderTable();
  renderSelected();
  for (const backend of backends) calculate(current, backend);
}

function choose(key) {
  // Prefer the exact combination, preserving compatible settings for sparse presets.
  const value = Number(controls[key].value);
  let candidates = reference.cases.filter(sample => sample.params[key] === value);
  for (const other of Object.keys(controls)) {
    const matches = candidates.filter(sample => sample.params[other] === current.sample.params[other]);
    if (matches.length) candidates = matches;
  }
  start(candidates[0]);
}

function download() {
  const { schema, scienceVersion, scienceSha256, command } = reference;
  const { pixels, ...input } = current.sample;
  const results = {};
  for (const [key, result] of Object.entries(current.results)) {
    results[key] = result.status === "ok" ? { ...result, pixels: Array.from(result.pixels) } : result;
  }
  const report = {
    schema, scienceVersion, scienceSha256, command,
    pixelFormat: "gray8", pixelOrder: "row-major", selectedBackend: selected,
    input, reference: { backend: "native", pixels }, results,
  };
  const blob = new Blob([JSON.stringify(report)], { type: "application/json" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "gaborsight-repro-" + input.id + ".json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

async function init() {
  reference = await loadReference();
  validateReference(reference);
  byId("command").textContent = reference.command;
  byId("source").textContent = "Mooncakes · pu-007/gaborsight-science@" + reference.scienceVersion +
    " · ZIP SHA-256 " + reference.scienceSha256;
  for (const [key, control] of Object.entries(controls)) {
    const values = new Set(reference.cases.map(sample => sample.params[key]));
    for (const value of [...values].sort((a, b) => a - b)) {
      const text = key === "orientationDeg" ? value + "°" : String(value);
      control.add(new Option(text, value));
    }
    control.addEventListener("change", () => choose(key));
    control.disabled = false;
  }
  byId("backends").addEventListener("change", event => {
    selected = event.target.value;
    renderTable();
    renderSelected();
  });
  byId("download").addEventListener("click", download);
  byId("rerun").addEventListener("click", () => start(current.sample));
  start(reference.cases[0]);
  byId("backends").disabled = false;
  byId("download").disabled = false;
  byId("rerun").disabled = false;
}

init().catch(error => {
  const failure = byId("failure");
  failure.hidden = false;
  failure.textContent = "无法加载 Native 参考，请刷新重试。" + (reference ? error.message : "");
  for (const id of ["native", "actual", "diff"]) placeholder(id, "不可用");
  byId("summary").textContent = "参考不可用，无法比较";
  byId("summary").dataset.status = "error";
  byId("input").textContent = "样本不可用";
  byId("command").textContent = "命令不可用";
});
