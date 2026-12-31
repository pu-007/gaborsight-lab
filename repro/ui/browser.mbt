///|
/// Browser module and JSON transport. Keep paths relative to the deployed module.
extern "js" fn fetch_inputs(
  done : (String, String, String, String, Bool) -> Unit,
  failed : (String) -> Unit,
) -> Unit =
  #| async (done, failed) => {
  #|   let resource = "version.json";
  #|   try {
  #|     const stamp = document.querySelector('meta[name="lab-commit"]');
  #|     const query = new URL(import.meta.url).search;
  #|     if (query !== "?v=" + stamp.content) throw new Error();
  #|     const assets = JSON.parse(stamp.dataset.assets);
  #|     const [version, entry] = await Promise.all(["../version.json", "./index.html"].map(
  #|       name => fetch(new URL(name, import.meta.url), {cache: "no-cache"})
  #|     ));
  #|     if (!version.ok || !entry.ok) throw new Error();
  #|     const digest = await crypto.subtle.digest("SHA-256", await entry.arrayBuffer());
  #|     assets["repro/index.html"] = Array.from(new Uint8Array(digest), n => n.toString(16).padStart(2,"0")).join("");
  #|     const manifest = await version.text();
  #|     resource = "engine.js";
  #|     const {loadReference} = await import("./engine.js" + query);
  #|     resource = "native.json";
  #|     const reference = await loadReference(assets["repro/native.json"]);
  #|     const local = ["localhost", "127.0.0.1", "[::1]"].includes(location.hostname);
  #|     done(JSON.stringify(reference), manifest, stamp.content, JSON.stringify(assets), local);
  #|   } catch { failed(resource); }
  #| }

///|
/// Snapshot the typed array before the backend can reuse its frame buffer.
extern "js" fn compute_frame(
  commit : String,
  backend : String,
  id : String,
  done : (Bytes, Double) -> Unit,
  failed : (String, String) -> Unit,
) -> Unit =
  #| async (commit, backend, id, done, failed) => {
  #|   try {
  #|     const {runBackend} = await import("./engine.js?v=" + commit);
  #|     const {pixels, elapsedMs} = await runBackend(backend, id);
  #|     if (!(pixels instanceof Uint8Array)) return failed("INVALID_OUTPUT", "");
  #|     done(pixels.slice(), typeof elapsedMs === "number" ? elapsedMs : NaN);
  #|   } catch (error) { failed(String(error?.code || ""), String(error?.message || "")); }
  #| }

///|
/// Expand gray8 to opaque RGBA only at the Canvas boundary.
extern "js" fn draw_gray(
  id : String,
  width : Int32,
  height : Int32,
  bytes : Bytes,
) -> Unit =
  #| (id, width, height, bytes) => {
  #|   const canvas = document.getElementById(id);
  #|   canvas.width = width;
  #|   canvas.height = height;
  #|   const context = canvas.getContext("2d");
  #|   const image = context.createImageData(width, height);
  #|   for (let i = 0; i < bytes.length; i++) {
  #|     const p = i * 4;
  #|     image.data[p] = image.data[p+1] = image.data[p+2] = bytes[i];
  #|     image.data[p+3] = 255;
  #|   }
  #|   context.putImageData(image, 0, 0);
  #| }

///|
extern "js" fn save_report(name : String, content : String) -> Unit =
  #| (name, content) => {
  #|   const link = document.createElement("a");
  #|   link.href = URL.createObjectURL(new Blob([content], {type:"application/json"}));
  #|   link.download = name;
  #|   link.click();
  #|   setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  #| }
