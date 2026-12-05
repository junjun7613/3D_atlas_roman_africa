// Introduction video of the atlas (web/), captured from the running page frame by frame.
//
// The page's clock is virtual: performance.now, Date.now and requestAnimationFrame are replaced before
// any script runs, and each video frame advances the clock by exactly 1/30 s. Before a frame is taken,
// the harness waits (in real time) until the map's tiles have arrived, so camera moves stay smooth
// however slowly the tiles load or the headless browser renders. Captions and title cards are DOM
// overlays added to the page.
//
//   cd film && npm run promo           # → out/promo.mp4 (frames go to a temporary folder)
//   SCENES=look,trip npm run promo     # only some scenes (for checking)
//   RESUME_FROM=trip npm run promo    # re-take from a scene on: the earlier scenes are played without
//                                      # taking frames, and their frames from the last run are kept
//   CHROME=/path/to/chrome npm run promo
//   PROMO_LANG=en npm run promo        # English captions and cards → out/promo_en.mp4 (the atlas's own
//                                      # panels stay Japanese); use its own FRAMES_DIR
import { chromium } from "playwright-core";
import { createServer } from "node:http";
import { readFile, mkdir, rm, readdir } from "node:fs/promises";
import { existsSync, readdirSync } from "node:fs";
import { join, extname, dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { tmpdir, homedir } from "node:os";
import { spawnSync } from "node:child_process";
import { SCENE_DUR, VOICE_CREDIT, LANG, SUFFIX } from "./timing.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const WEB = resolve(HERE, "../../web");
const OUT = resolve(HERE, `../out/promo${SUFFIX}.mp4`);
const T = (ja, en) => LANG === "en" ? en : ja; // text of the selected language
const FRAMES = process.env.FRAMES_DIR || join(tmpdir(), `atlas-promo-frames${SUFFIX}`);
const FPS = 30, W = 1920, H = 1080, DT = 1000 / FPS;
const ONLY = process.env.SCENES ? new Set(process.env.SCENES.split(",")) : null;
const RESUME = process.env.RESUME_FROM || null;

// --- Static server for web/ ---
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".json": "application/json",
  ".geojson": "application/json", ".png": "image/png", ".css": "text/css", ".svg": "image/svg+xml" };
const server = createServer(async (req, res) => {
  const path = decodeURIComponent(new URL(req.url, "http://x").pathname);
  const file = join(WEB, path.endsWith("/") ? path + "index.html" : path);
  if (!file.startsWith(WEB)) { res.writeHead(403).end(); return; }
  try { res.writeHead(200, { "content-type": TYPES[extname(file)] || "application/octet-stream" }).end(await readFile(file)); }
  catch { res.writeHead(404).end(); }
});
await new Promise(r => server.listen(0, "127.0.0.1", r));
const URL0 = `http://127.0.0.1:${server.address().port}/`;

function findChrome() {
  if (process.env.CHROME) return process.env.CHROME;
  const base = join(homedir(), "Library/Caches/ms-playwright");
  const dirs = existsSync(base) ? readdirSync(base).filter(d => /^chromium-\d+$/.test(d)).sort((a, b) => b.split("-")[1] - a.split("-")[1]) : [];
  for (const d of dirs) for (const app of ["chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing",
    "chrome-mac/Chromium.app/Contents/MacOS/Chromium", "chrome-linux/chrome"]) {
    const p = join(base, d, app); if (existsSync(p)) return p;
  }
  throw new Error("Chrome not found: set CHROME");
}

// --- Virtual clock, injected into every frame (the atlas and the voyage player's iframe) ---
const CLOCK = () => {
  let now = 0, id = 0;
  const q = new Map(), t0 = Date.now();
  Object.defineProperty(performance, "now", { value: () => now, configurable: true });
  Date.now = () => t0 + now;
  window.requestAnimationFrame = cb => { q.set(++id, cb); return id; };
  window.cancelAnimationFrame = i => { q.delete(i); };
  window.__tick = ms => {
    now += ms;
    const cbs = [...q.values()]; q.clear();
    for (const cb of cbs) { try { cb(now); } catch (e) { console.error(e); } }
  };
};

// --- Overlays ---
const OVERLAY_CSS = `
  #promo-cap { position: fixed; z-index: 50; bottom: 34px; max-width: 600px; padding: 14px 20px 15px;
    background: rgba(28, 22, 15, 0.86); border: 1px solid rgba(233, 201, 140, 0.35); border-left: 3px solid #e9c98c;
    border-radius: 6px; color: #f3e9d6; pointer-events: none; opacity: 0; box-shadow: 0 6px 24px rgba(0,0,0,.35); }
  #promo-cap b { display: block; font: 600 25px/1.35 "Hiragino Mincho ProN", "Palatino", serif; letter-spacing: .02em; }
  #promo-cap span { display: block; margin-top: 6px; font: 15.5px/1.55 "Hiragino Sans", sans-serif; color: #d8c9ad; }
  #promo-card { position: fixed; inset: 0; z-index: 60; display: flex; flex-direction: column; align-items: center;
    justify-content: center; text-align: center; color: #f3e9d6; opacity: 0; pointer-events: none;
    background: radial-gradient(ellipse at center, rgba(25, 19, 12, .72), rgba(12, 9, 6, .94)); }
  #promo-card h1 { margin: 0; font: 600 76px/1.1 "Palatino", "Georgia", serif; letter-spacing: .14em; color: #f0d79e; }
  #promo-card h2 { margin: 18px 0 0; font: 30px/1.4 "Hiragino Mincho ProN", serif; letter-spacing: .12em; }
  #promo-card p { margin: 26px 0 0; font: 17px/1.7 "Hiragino Sans", sans-serif; color: #cdbd9f; }
  #promo-card .cr { font: 15px/1.9 "Hiragino Sans", sans-serif; color: #e6d8bd; max-width: 1180px; }
  #promo-card .cr b { color: #f0d79e; font-weight: 600; }
  #promo-card .cr small { display: block; margin-top: 26px; color: #a89878; font-size: 13.5px; }`;

async function installOverlays(page) {
  await page.evaluate(css => {
    const st = document.createElement("style"); st.textContent = css; document.head.append(st);
    const cap = document.createElement("div"); cap.id = "promo-cap"; document.body.append(cap);
    const card = document.createElement("div"); card.id = "promo-card"; document.body.append(card);
    // CSS transitions run on the real clock; the overlays and panels should switch with the frames.
    const nt = document.createElement("style"); nt.textContent = "*, *::before, *::after { transition: none !important; }";
    document.head.append(nt);
  }, OVERLAY_CSS);
}

// --- Frame loop ---
// Run a function in the page and drop its result: MapLibre's camera methods return the map itself,
// and handing that back to Node (Playwright serialises return values) took seconds per frame.
const run = (page, fn, arg) => page.evaluate(([src, a]) => { (0, eval)(`(${src})`)(a); }, [fn.toString(), arg]);
let frameNo = 0;
async function settle(page, maxMs = 8000) {
  const t0 = Date.now();
  for (;;) {
    const ok = await page.evaluate(() => typeof map === "undefined" || !map.areTilesLoaded ? true : (map.areTilesLoaded() && (!map.terrain || map.terrain.tileManager.isLoaded?.() !== false)));
    if (ok || Date.now() - t0 > maxMs) return;
    await new Promise(r => setTimeout(r, 40));
    await tickAll(page, 0);
  }
}
async function tickAll(page, ms) {
  for (const f of page.frames()) await f.evaluate(ms => window.__tick?.(ms), ms).catch(() => {});
}
async function shoot(page) {
  await page.screenshot({ path: join(FRAMES, `f${String(frameNo++).padStart(5, "0")}.jpg`), type: "jpeg", quality: 93 });
}
const fade = (t, dur, a = 0.5) => Math.max(0, Math.min(1, t / a, (dur - t) / a));

async function runScene(page, sc, dry = false) {
  const n = Math.min(Math.round(sc.dur * FPS), +(process.env.MAXFRAMES || Infinity));
  const at = [...(sc.at || [])].sort((a, b) => a[0] - b[0]);
  await page.evaluate(([cap, card]) => {
    document.getElementById("promo-cap").innerHTML = cap ? `<b>${cap[0]}</b>${cap[1] ? `<span>${cap[1]}</span>` : ""}` : "";
    document.getElementById("promo-card").innerHTML = card || "";
  }, [sc.cap, sc.card]);
  for (let i = 0; i < n; i++) {
    const t = i / FPS;
    while (at.length && at[0][0] <= t + 1e-6) await at.shift()[1](page);
    if (dry) {
      // Play the scene on the virtual clock only, so the next scene starts from the same state.
      if (sc.each) await run(page, sc.each, { t, dur: sc.dur });
      await tickAll(page, DT); frameNo++;
      continue;
    }
    const t0 = Date.now();
    if (sc.each) await run(page, sc.each, { t, dur: sc.dur });
    const t1 = Date.now();
    await tickAll(page, DT);
    const t2 = Date.now();
    await settle(page);
    const t3 = Date.now();
    if (process.env.DEBUG && t3 - t0 > 300) console.log(`    frame ${frameNo}: each ${t1 - t0} tick ${t2 - t1} settle ${t3 - t2} ms`);
    const capA = sc.cap ? fade(t - (sc.capIn ?? 0.6), sc.dur - (sc.capIn ?? 0.6) - 0.3) : 0;
    const cardA = sc.card ? (sc.cardFade ? sc.cardFade(t, sc.dur) : fade(t, sc.dur, 0.8)) : 0;
    // Captions sit bottom left, clear of the sidebar; bottom right where the left corner is taken by
    // the voyage player's own captions; upper right in the sky during the trip, whose minimap and
    // wide control bar fill the bottom.
    await page.evaluate(([a, b, pos, lookW]) => {
      const c = document.getElementById("promo-cap");
      // Beside the lookbar (from x ≈ 480) the box must stay narrow; English lines run wider.
      c.style.maxWidth = pos === "look" ? lookW : "600px";
      c.style.opacity = a;
      const right = pos === "right" || pos === "upright";
      c.style.left = right ? "auto" : pos === "look" ? "28px" : "350px";
      c.style.right = right ? (pos === "upright" ? "40px" : "70px") : "auto";
      c.style.top = pos === "upright" ? "190px" : "auto";
      c.style.bottom = pos === "upright" ? "auto" : "34px";
      document.getElementById("promo-card").style.opacity = b;
    }, [capA, cardA, sc.capPos || (sc.looking ? "look" : "left"), T("600px", "390px")]);
    await shoot(page);
  }
  process.stdout.write(`  ${sc.id}: ${n} frames${dry ? " (played, not taken)" : ""}\n`);
}

// --- Scenes ---
const click = sel => async page => page.click(sel);
const js = (fn, arg) => async page => run(page, fn, arg);
const SCENES = [
  { id: "title", dur: SCENE_DUR.title,
    card: T(`<h1>AFRICA PROCONSULARIS</h1><h2>ローマ期北アフリカ 3Dアトラス</h2><p>古代地名・ローマ道路・碑文・古典文献を、地形の上で読む</p>`,
      `<h1>AFRICA PROCONSULARIS</h1><h2>A 3D Atlas of Roman North Africa</h2><p>Ancient places, Roman roads, inscriptions and classical texts, read on the terrain</p>`),
    cardFade: (t, d) => Math.max(0, Math.min(1, t / 0.6, (d - 1.2 - t) / 1.2)),
    at: [[0, js(() => map.jumpTo({ center: [10.2, 35.2], zoom: 6.2, pitch: 50, bearing: -25 }))]],
    each: ({ t }) => map.jumpTo({ bearing: -25 + t * 2.2, zoom: 6.2 + t * 0.03 }) },
  { id: "overview", dur: SCENE_DUR.overview,
    cap: T(["古代の地名とローマ道路を、地形の上に", "Pleiades の地点と Itiner-e の道路網を、標高データの3D地形に重ねています"],
      ["Ancient places and Roman roads, on the terrain", "Pleiades places and the Itiner-e road network, laid over 3D terrain from elevation data"]),
    // js() runs its function in the page: values from here go in as its argument.
    at: [[0, js(ms => map.flyTo({ center: [9.75, 36.45], zoom: 8.6, pitch: 58, bearing: -12, duration: ms, essential: true }),
      (SCENE_DUR.overview - 0.5) * 1000)]] },
  { id: "time", dur: SCENE_DUR.time,
    cap: T(["年代で絞り込む", "前146年（属州設置）から後533年（ビザンツ再征服）へ。道路は建設記録のある区間を年代で薄く表示"],
      ["Filter by date", "From 146 BC (the province created) to AD 533 (the Byzantine reconquest). Roads fade before their recorded construction"]),
    at: [[0, js(() => { const el = document.getElementById("t-time"); el.checked = true; el.dispatchEvent(new Event("change")); })],
      [0, js(() => document.querySelector("aside .scroll").scrollTop = document.getElementById("t-time").offsetTop - 120)]],
    each: ({ t, dur }) => {
      const k = Math.max(0, Math.min(1, (t - 0.8) / (dur - 1.8))), e = k < 0.5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2;
      const y = document.getElementById("year"); y.value = Math.round(-146 + (533 + 146) * e); y.dispatchEvent(new Event("input"));
      map.jumpTo({ bearing: -12 + t * 0.8 });
    } },
  { id: "place", dur: SCENE_DUR.place,
    cap: T(["地点の詳細と古典文献", "Pleiades の典拠に、プリニウス『博物誌』とストラボン『地理誌』の記述（要約と原文。Humanitext Reader と Perseus へのリンク付き）を添えて"],
      ["Place details and classical texts", "Pleiades references, with passages from Pliny's Natural History and Strabo's Geography (summary and original, linked to Humanitext Reader and Perseus)"]),
    at: [[0, js(() => { const el = document.getElementById("t-time"); el.checked = false; el.dispatchEvent(new Event("change"));
      document.querySelector("aside .scroll").scrollTop = 0; })],
      [0.2, js(() => { const f = places.find(f => f.properties.id == 314921); select(f.id, 12.6); })],
      [SCENE_DUR.place * 0.5, js(() => { const b = document.getElementById("detail-body"); const t = b.querySelector(".tx, details, h4"); if (t) document.getElementById("detail").scrollTop = t.offsetTop - 40; })],
      // The narration mentions the Humanitext / Perseus links ~14 s (English ~10.7 s) into its clip.
      [T(15, 11.5), js(() => { const l = document.querySelector("#detail-body .ms-l"), d = document.getElementById("detail");
        if (l) d.scrollTop = Math.max(0, l.offsetTop - d.clientHeight * 0.55); })]] },
  { id: "miles", dur: SCENE_DUR.miles,
    cap: T(["里程標", "LIRE の碑文データから、出土地点ごとに年代・マイル数・本文を表示（トゥッガ近郊、6基）"],
      ["Milestones", "From the LIRE epigraphic data: date, mile number and text for each find spot (near Thugga, six stones)"]),
    at: [[0, js(() => { select(null); map.flyTo({ center: [9.4169, 36.4769], zoom: 13.2, pitch: 55, bearing: 20, duration: 3500, essential: true }); })],
      [3.4, js(() => showMilestones(4))]] },
  { id: "utica", dur: SCENE_DUR.utica,
    cap: T(["ウティカ湾の古海岸", "Delile et al. 2015 の復元図を地理参照。ローマ期の湾は、現在の海岸より内陸まで入り込んでいた"],
      ["The ancient coast of the Bay of Utica", "Georeferenced from the reconstruction by Delile et al. 2015. The Roman bay reached far inland of today's shore"]),
    at: [[0, click("#go-utica")]],
    each: ({ t }) => { if (t > 3) map.jumpTo({ bearing: map.getBearing() + 0.08 }); } },
  { id: "look", dur: SCENE_DUR.look, looking: true,
    cap: T(["その場所から見渡す", "目の高さ 2〜300m。地名は地上の位置を指し、地形の陰で見えない地点は破線で示します（トゥッガ、30m）"],
      ["Look around", "Eye height 2–300 m. Labels point to positions on the ground; places hidden by the terrain are dashed (Thugga, 30 m)"]),
    capIn: 2.6,
    at: [[0, js(() => { select(null); const f = places.find(f => f.properties.id == 315223); enterLook(f.id); })],
      [3.0, js(() => startSpin())]] },
  { id: "trip", dur: SCENE_DUR.trip, looking: true, capPos: "upright",
    cap: T(["陸路の旅", "カルタゴからトゥッガへ、ローマ道路の最短経路を、選んだ目線の高さでたどる。1日30km、太陽の動きで空と陰影が変わる"],
      ["Overland journey", "From Carthage to Thugga, along the shortest Roman road route at the eye height you choose. 30 km a day; sky and shading follow the sun"]),
    capIn: 1.2,
    at: [[0, js(() => { stopSpin(); exitLook(); })],
      [1.6, js(() => document.querySelector('#trip-presets button[data-i="0"]').click())],
      [4.4, js(() => startTrip())],
      [4.6, js(() => document.querySelector('#lookbar [data-speed="1000"]').click())]] }, // 1 day = 30 s: stays in daylight
  { id: "voyage", dur: SCENE_DUR.voyage, capPos: "right",
    cap: T(["カルタゴ→ウティカの航海", "ローマ期の湾を、船上の視点で1日かけて渡る（three.js、日の出から日没まで）"],
      ["Voyage from Carthage to Utica", "Crossing the Roman bay over one day, seen from the ship (three.js, sunrise to sunset)"]),
    capIn: 1.5,
    at: [[0, js(() => { exitLook(); })],
      [0.8, click("#voyage-open")],
      [1.0, click("#voyage-max")],
      [1.2, async page => { const f = page.frames().find(f => f.url().includes("voyage/")); if (f) await f.selectOption("select", "4").catch(() => {}); }]] },
  { id: "credits", dur: SCENE_DUR.credits,
    card: T(`<h2 style="margin:0 0 26px;font-size:34px">AFRICA PROCONSULARIS · 3D Atlas</h2><div class="cr">
      <b>地点</b> Pleiades (CC BY 3.0) · <b>ローマ道路</b> Itiner-e static 2024, de Soto et al. 2025 (CC BY 4.0)<br>
      <b>里程標・碑文</b> LIRE v3.0, Kaše et al. (CC BY 4.0)。本文は EDCS（Epigraphik-Datenbank Clauss/Slaby）と EDH（Epigraphic Database Heidelberg）による<br>
      <b>古典文献</b> Perseus Digital Library (CC BY-SA 4.0) · <b>古海岸</b> Delile et al. 2015, <i>Geoarchaeology</i> 30, Fig. 7B より作成 · <b>属州境界</b> AWMC (ODbL)<br>
      <b>標高</b> AWS Terrain Tiles (SRTM, GMTED, ETOPO1) · <b>現代の水域</b> © OpenStreetMap contributors, OpenMapTiles, OpenFreeMap<br>
      <b>描画</b> MapLibre GL JS · three.js · <b>解説音声</b> ${VOICE_CREDIT}
      <small>試作版。地形・海岸線は現代のもの（ウティカ湾を除く）。古典文献の要約はアトラス用の下書きで、専門家の校閲を経ていません。</small></div>`,
    `<h2 style="margin:0 0 26px;font-size:34px">AFRICA PROCONSULARIS · 3D Atlas</h2><div class="cr" style="max-width:1320px">
      <b>Places</b> Pleiades (CC BY 3.0) · <b>Roman roads</b> Itiner-e static 2024, de Soto et al. 2025 (CC BY 4.0)<br>
      <b>Milestones, inscriptions</b> LIRE v3.0, Kaše et al. (CC BY 4.0); texts from EDCS (Epigraphik-Datenbank Clauss/Slaby) and EDH (Epigraphic Database Heidelberg)<br>
      <b>Classical texts</b> Perseus Digital Library (CC BY-SA 4.0) · <b>Ancient coast</b> after Delile et al. 2015, <i>Geoarchaeology</i> 30, Fig. 7B · <b>Province boundaries</b> AWMC (ODbL)<br>
      <b>Elevation</b> AWS Terrain Tiles (SRTM, GMTED, ETOPO1) · <b>Modern water</b> © OpenStreetMap contributors, OpenMapTiles, OpenFreeMap<br>
      <b>Rendering</b> MapLibre GL JS · three.js · <b>Narration</b> ${VOICE_CREDIT}
      <small>Trial version. Terrain and coastlines are modern (except the Bay of Utica). The summaries of classical texts are drafts written for the atlas, not reviewed by specialists.<br>The atlas's interface is in Japanese.</small></div>`),
    cardFade: t => Math.min(1, t / 1.0),
    at: [[0, click("#voyage-close")], [0, js(() => map.jumpTo({ center: [10.2, 35.6], zoom: 6.6, pitch: 50, bearing: -10 }))]],
    each: ({ t }) => map.jumpTo({ bearing: -10 + t * 1.5 }) },
];

// --- Run ---
if (RESUME && !SCENES.some(sc => sc.id === RESUME)) throw new Error(`no scene ${RESUME}`);
if (!RESUME) await rm(FRAMES, { recursive: true, force: true });
await mkdir(FRAMES, { recursive: true });
const browser = await chromium.launch({ executablePath: findChrome(), headless: true });
const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
page.on("pageerror", e => console.log("pageerror:", e.message));
await page.addInitScript(CLOCK);
await page.goto(URL0);
// Let the map load on the virtual clock.
for (let i = 0; i < 600; i++) {
  await tickAll(page, DT);
  if (await page.evaluate(() => typeof map !== "undefined" && map.loaded?.() && typeof places !== "undefined" && places.length > 0)) break;
  await new Promise(r => setTimeout(r, 50));
}
await installOverlays(page);
await settle(page, 20000);
console.log(`capturing to ${FRAMES}`);
let dry = !!RESUME;
for (const sc of SCENES) {
  if (sc.id === RESUME) {
    dry = false;
    for (const f of await readdir(FRAMES)) if (f.endsWith(".jpg") && +f.slice(1, 6) >= frameNo) await rm(join(FRAMES, f));
  }
  if (ONLY && !ONLY.has(sc.id)) continue;
  await runScene(page, sc, dry);
}
await browser.close();
server.close();

const n = (await readdir(FRAMES)).filter(f => f.endsWith(".jpg")).length;
const out = ONLY ? OUT.replace(/\.mp4$/, `_${[...ONLY].join("-")}.mp4`) : OUT;
await mkdir(dirname(out), { recursive: true });
const r = spawnSync("ffmpeg", ["-y", "-loglevel", "error", "-framerate", String(FPS), "-i", join(FRAMES, "f%05d.jpg"),
  "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], { stdio: "inherit" });
if (r.status !== 0) process.exit(r.status ?? 1);
console.log(`${n} frames → ${out} (${(n / FPS).toFixed(1)} s)`);
