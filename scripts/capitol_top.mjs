// The Capitol's two restorations from straight above (web/data/sites/uthina_capitolium_{view,plan}.jpg): the map in
// web/monument.html, 300 m across, north up; and cut out, as an overlay of the detailed map (uthina_capitolium_top.png:
// the temple of the plan, the forum, without the invented houses and ground). Run with web/ served:
//   (cd web && python3 -m http.server 8791) & node scripts/capitol_top.mjs [http://localhost:8791] [amphitheatre]
// With "amphitheatre": the amphitheatre's map only (uthina_amphitheatre_view.jpg).
import { spawn } from "child_process"; import fs from "fs"; import os from "os"; import path from "path"; import { fileURLToPath } from "url";
const OUT = path.join(path.dirname(fileURLToPath(import.meta.url)), "../web/data/sites/"), B = process.argv[2] || "http://localhost:8791", AM = process.argv[3] === "amphitheatre";
const prof = fs.mkdtempSync(path.join(os.tmpdir(), "top-")), zz = ms => new Promise(r => setTimeout(r, ms));
const c = spawn(process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", ["--headless=new", "--remote-debugging-port=9379", "--user-data-dir=" + prof, "--window-size=1200,900", "--enable-unsafe-swiftshader", "--use-angle=metal", "about:blank"], { stdio: "ignore" });
let t; for (let i = 0; i < 40 && !t; i++) { await zz(300); try { t = (await (await fetch("http://127.0.0.1:9379/json")).json()).find(x => x.type === "page"); } catch { /* not up yet */ } }
const ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r); let id = 0; const P = {};
ws.onmessage = m => { const d = JSON.parse(m.data); P[d.id]?.(d); };
const ev = e => new Promise(r => { P[++id] = d => { if (d.result?.exceptionDetails) console.log(JSON.stringify(d.result.exceptionDetails).slice(0, 500)); r(d.result?.result?.value); }; ws.send(JSON.stringify({ id, method: "Runtime.evaluate", params: { expression: e, awaitPromise: true, returnByValue: true } })); });
await ev(`location.href=${JSON.stringify(B + "/monument.html?site=uthina&b=" + (AM ? "amphitheatre" : "capitolium"))}`);
for (let i = 0; i < 200 && !(await ev(AM ? "!!(window.viewer && viewer.look.ready)" : "!!(window.viewer && viewer.statues.children.length)")); i++) await zz(300);
const shot = (variant, W, bare, type) => ev(`(async () => {
  const THREE = await import("three"), v = viewer, R = v.renderer, cam = new THREE.OrthographicCamera(-150, 150, 150, -150, 1, 600);
  v.show("${variant}"); v.VIEWS[0][1](); v.setTime(105, 10); v.shade();
  cam.position.set(0, 300, 0); cam.up.set(0, 0, -1); cam.lookAt(0, 0, 0);
  const hide = []; v.scene.traverse(o => { if (o.isMesh && o.geometry.type === "SphereGeometry" || o.isPoints) hide.push(o); }); if (${bare}) hide.push(v.groups.town, v.groups.ground);
  const was = hide.map(o => o.visible), bg = v.scene.background, fog = v.scene.fog; hide.forEach(o => o.visible = false); v.scene.fog = null; v.scene.background = ${bare} ? null : bg;
  const r2 = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true }); r2.setSize(${W}, ${W}, false); r2.setClearColor(0, 0); r2.shadowMap.enabled = true; r2.shadowMap.type = THREE.PCFSoftShadowMap;
  r2.toneMapping = THREE.ACESFilmicToneMapping; r2.toneMappingExposure = 1.05; cam.layers.set(0); r2.render(v.scene, cam); const u = r2.domElement.toDataURL("${type}", 0.85); r2.dispose();
  hide.forEach((o, i) => o.visible = was[i]); v.scene.background = bg; v.scene.fog = fog; return u; })()`);
for (const [n, a] of AM ? [["view.jpg", ["view", 1000, false, "image/jpeg"]]] : [["view.jpg", ["view", 1000, false, "image/jpeg"]], ["plan.jpg", ["plan", 1000, false, "image/jpeg"]], ["top.png", ["plan", 1500, true, "image/png"]]]) {
  const u = await shot(...a); const F = OUT + (AM ? "uthina_amphitheatre_" : "uthina_capitolium_") + n; fs.writeFileSync(F, Buffer.from(u.split(",")[1], "base64")); console.log(F, fs.statSync(F).size);
}
ws.close(); c.kill(); await zz(800); fs.rmSync(prof, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); process.exit(0);
