// The House of the Laberii with its decoration in one file, to publish or to open in other programs:
//   node scripts/laberii_full.mjs [--doors open] [--px 128]   → web/data/sites/uthina/buildings/laberii/model/laberii_full.glb
// For exhibitions, bright in its closed rooms whatever the lights (every surface gives off --glow of its own colour),
// with the roofs and without:
//   node scripts/laberii_full.mjs --display [--glow 0.42] [--doors open] [--px 128]
//     → exports/uthina_laberii_display.glb, exports/uthina_laberii_display_noroof.glb (not in git: made again by this)
// The viewer (web/model.html) keeps the building (model/laberii.glb) and its decoration apart and stays as it is:
// this opens it in a headless Chrome and lets scripts/laberii_full_page.js gather what it shows. Run it again after
// any change to the model or to the viewer's decoration. CHROME=… for a Chrome elsewhere.
import { spawn } from "node:child_process";
import fs from "node:fs"; import http from "node:http"; import os from "node:os"; import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url)), web = path.join(here, "../web");
const arg = (k, d) => { const i = process.argv.indexOf("--" + k); return i < 0 ? d : process.argv[i + 1]; };
const display = process.argv.includes("--display"), opts = { doors: arg("doors", "closed"), px: +arg("px", 128), glow: display ? +arg("glow", 0.42) : 0, versions: display ? ["roofs", "noroof"] : ["roofs"] };
if (!(opts.px > 0) || !(opts.glow >= 0 && opts.glow <= 1)) { console.error("--px: above 0; --glow: 0 to 1"); process.exit(1); }
const outOf = v => display ? path.join(here, "../exports", `uthina_laberii_display${v === "noroof" ? "_noroof" : ""}.glb`) : path.join(web, "data/sites/uthina/buildings/laberii/model/laberii_full.glb");
const CREDITS = `House of the Laberii (Domus Laberiorum), Uthina (Oudna, Tunisia): a trial reconstruction, Roman West 3D Atlas. CC BY-SA 4.0.
Walls, columns, doorways: after P. Gauckler, "Le domaine des Laberii à Uthina", Monuments Piot 3, 1896, fig. 1 (public domain).
Floors: layout and kinds of pattern after E. Sadoux's plan (Daremberg-Saglio, Dictionnaire des antiquités III-2, 1904, fig. 5249) and Gauckler, Inventaire des mosaïques II, 1910, nos. 348-380 (public domain).
Photographs of mosaics, cut out, set square and recoloured: Pascal Radigue (Ikarios, CC BY-SA 4.0); Tracey Hind (farm, hunt, fishing; CC BY-SA 2.0); Ahmed Ben Yaghlene (farm; CC BY-SA 3.0); Carole Raddato (Orpheus; CC BY-SA 2.0), all from Wikimedia Commons; A. Merlin, Guide du musée Alaoui, pl. III (public domain).
Small landscapes on the portico walls: Boscotrecase and Pompeii, photographs by Gary Todd (public domain); not from this house.
Statue: Doryphoros, scan of plaster cast KAS11, Statens Museum for Kunst (CC0); not from this house.
Conjecture: heights, roofs, column forms, painting of walls and columns, colours and fine drawing of most floors, doors, curtains, the court's garden and statue.`;

const TYPES = { ".html": "text/html", ".js": "text/javascript", ".json": "application/json", ".jpg": "image/jpeg", ".png": "image/png", ".glb": "model/gltf-binary" };
let saved; const files = {}, done = new Promise(r => { saved = r; });
const server = http.createServer((q, r) => {
  const u = decodeURIComponent(new URL(q.url, "http://x").pathname);
  if (q.method === "POST" && u.startsWith("/__save/")) { const b = []; q.on("data", c => b.push(c)); q.on("end", () => { files[u.slice(8)] = Buffer.concat(b); r.end(); if (opts.versions.every(v => files[v])) saved(); }); return; }
  const f = u === "/__page.js" ? path.join(here, "laberii_full_page.js") : path.join(web, path.normalize(u));
  fs.readFile(f, (e, d) => { r.writeHead(e ? 404 : 200, { "content-type": TYPES[path.extname(f)] || "application/octet-stream" }); r.end(d); });
});
await new Promise(r => server.listen(0, "127.0.0.1", r));
const base = `http://127.0.0.1:${server.address().port}`, profile = fs.mkdtempSync(path.join(os.tmpdir(), "laberii-"));
const chrome = spawn(process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
  ["--headless=new", "--remote-debugging-port=0", `--user-data-dir=${profile}`, "--window-size=800,600", "--enable-unsafe-swiftshader", ...(process.platform === "darwin" ? ["--use-angle=metal"] : []), "about:blank"],
  { stdio: ["ignore", "ignore", "pipe"] });
const quit = async code => { const gone = new Promise(r => chrome.once("exit", r)); chrome.kill(); await gone; server.close(); fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); process.exit(code); };
const port = await new Promise(r => { let s = ""; chrome.stderr.on("data", d => { s += d; const m = s.match(/127\.0\.0\.1:(\d+)\/devtools/); if (m) r(m[1]); }); });
const page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(x => x.type === "page");
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => { ws.onopen = r; });
let id = 0; const wait = {};
const send = (method, params = {}) => new Promise(r => { wait[++id] = r; ws.send(JSON.stringify({ id, method, params })); });
ws.onmessage = m => {
  const d = JSON.parse(m.data);
  if (d.id) return wait[d.id]?.(d);
  if (d.method === "Runtime.consoleAPICalled") console.log(...d.params.args.map(a => a.value ?? a.description));
  if (d.method === "Runtime.exceptionThrown") { console.error(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text); quit(1); }
};
await send("Runtime.enable"); await send("Page.enable");
const ev = async e => (await send("Runtime.evaluate", { expression: e, returnByValue: true })).result.result.value;
await send("Page.navigate", { url: `${base}/model.html?site=uthina&b=laberii` });
for (let i = 0; !(await ev("!!window.viewer")); i++) { if (i > 240) { console.error("the viewer did not open"); await quit(1); } await new Promise(r => setTimeout(r, 250)); }
await ev(`window.FULL = ${JSON.stringify(opts)}; { const s = document.createElement("script"); s.type = "module"; s.src = "/__page.js"; document.head.append(s); }`);
await done;

// the credits into the file itself (asset.copyright), then written
for (const v of opts.versions) {
  const glb = files[v], out = outOf(v);
  const n = glb.readUInt32LE(12), j = JSON.parse(glb.subarray(20, 20 + n)), rest = glb.subarray(20 + n);
  j.asset.copyright = CREDITS;
  let s = Buffer.from(JSON.stringify(j)); s = Buffer.concat([s, Buffer.alloc((4 - s.length % 4) % 4, 0x20)]);
  const h = Buffer.alloc(20); glb.copy(h, 0, 0, 20); h.writeUInt32LE(20 + s.length + rest.length, 8); h.writeUInt32LE(s.length, 12);
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(out, Buffer.concat([h, s, rest]));
  console.log(`${path.relative(process.cwd(), out)}  ${((20 + s.length + rest.length) / 1e6).toFixed(1)} MB, ${j.meshes.length} meshes, ${j.images.length} pictures`);
}
await quit(0);
