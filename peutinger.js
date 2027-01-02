// The Tabula Peutingeriana itself beside the map (data/peutinger/, scripts/build_peutinger.py): Konrad Miller's facsimile
// in a panel under the map, its places tied to where they lie. What is pointed at or chosen on one is shown on the other,
// with a line between the two; the stretch in sight on the map is marked on the roll, which can follow the map.
const PEUT = (() => {
  const DIR = "data/peutinger/", STRIP = 2048, RED = "#d5391f", GOLD = "#ffcf4a";
  const SIGN = { A: "双塔", B: "神殿風の建物", C: "中庭のある四角い建物", D: "並んだ倉庫", E: "城壁の都市", F: "人物像（都市の擬人像）", G: "港・灯台など" };
  const el = id => document.getElementById(id), esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  let H = null, T = null, loading = null;      // the page's hooks; the table's data
  let open = false, asleep = false, hot = null, chosen = null, seen = new Set(), follow = true;
  let v = { x: 9000, y: 930, s: 0.5 }, cv, cx, W = 0, Hh = 0, queued = false, anim = 0;
  const len = p => p.len ??= p.n.normalize("NFD").replace(/\p{M}/gu, "").length;      // (the letters, without the strokes above them)
  const byPid = new Map(), links = [], strips = new Map();
  const over = new Image(); over.onload = () => redraw();

  // --- data
  const load = () => loading ??= fetch(DIR + "table.json").then(r => r.json()).then(d => {
    d.places.forEach((p, i) => {
      p.i = i; links[i] = [];
      const f = p.p && H.place(p.p);
      if (f) { p.f = f.id; p.ll = f.geometry.coordinates; }       // (the atlas's own position, expert edits included)
      if (p.p) { if (!byPid.has(p.p)) byPid.set(p.p, []); byPid.get(p.p).push(p); }
    });
    d.roads.forEach(([a, b, n]) => { links[a].push([b, n]); links[b].push([a, n]); });
    T = d;
  });
  const strip = i => {
    let im = strips.get(i);
    if (im) { strips.delete(i); strips.set(i, im); return im; }   // (the last used at the end)
    im = new Image(); im.onload = () => { redraw(); im.waiting?.forEach(f => f()); im.waiting = null; }; im.waiting = [];
    im.src = `${DIR}strip_${String(i).padStart(2, "0")}.jpg`; strips.set(i, im);
    if (strips.size > 7) strips.delete(strips.keys().next().value);
    return im;
  };

  // --- the roll
  const minS = () => Hh / (T.ys[1] - T.ys[0]), sx = x => (x - v.x) * v.s + W / 2, sy = y => (y - v.y) * v.s + Hh / 2;
  function clamp() {
    v.s = Math.min(2, Math.max(minS(), v.s));
    const w = W / 2 / v.s, h = Hh / 2 / v.s;
    v.x = T.width < 2 * w ? T.width / 2 : Math.min(T.width - w, Math.max(w, v.x));
    v.y = Math.min(T.ys[1] - h, Math.max(T.ys[0] + h, v.y));
  }
  const redraw = () => { if (open && !asleep && !queued) { queued = true; requestAnimationFrame(() => { queued = false; draw(); }); } };
  function draw() {
    if (!T || !open || asleep) return;
    const r = Math.min(devicePixelRatio || 1, 2), w = cv.clientWidth, h = cv.clientHeight;
    if (!w || !h) return;
    if (cv.width !== Math.round(w * r) || cv.height !== Math.round(h * r)) { cv.width = Math.round(w * r); cv.height = Math.round(h * r); }
    W = w; Hh = h; clamp();
    cx.setTransform(r, 0, 0, r, 0, 0); cx.fillStyle = "#d9c7a3"; cx.fillRect(0, 0, w, h);
    if (over.complete && over.naturalWidth) cx.drawImage(over, sx(0), sy(T.ys[0]), T.width * v.s, (T.ys[1] - T.ys[0]) * v.s);
    if (v.s * r > 0.27) {
      const a = Math.max(0, Math.floor((v.x - w / 2 / v.s) / STRIP)), b = Math.min(T.strips - 1, Math.floor((v.x + w / 2 / v.s) / STRIP));
      for (let i = a; i <= b; i++) { const im = strip(i); if (im.complete && im.naturalWidth) cx.drawImage(im, sx(i * STRIP), sy(0), im.naturalWidth * v.s + 0.5, im.naturalHeight * v.s); }
    }
    // A name is marked as with a highlighter, so that it stays legible; far off, where names are too small, a dot
    const box = (p, m) => [sx(p.x - 7 - m), sy(p.y - 14 - m), (len(p) * 11.5 + 12 + 2 * m) * v.s, (28 + 2 * m) * v.s];
    const glow = p => {
      if (v.s < 0.33) { cx.beginPath(); cx.arc(sx(p.x), sy(p.y), 3, 0, 7); cx.fillStyle = GOLD; cx.fill(); cx.lineWidth = 1; cx.strokeStyle = "#3a2410"; cx.stroke(); return; }
      cx.globalCompositeOperation = "multiply"; cx.fillStyle = "#ffe27a"; cx.fillRect(...box(p, 0)); cx.globalCompositeOperation = "source-over";
    };
    const ring = p => { const b = v.s < 0.33 ? [sx(p.x) - 8, sy(p.y) - 8, 16, 16] : box(p, 4); cx.beginPath(); cx.roundRect(...b, 5); cx.lineWidth = 5; cx.strokeStyle = "rgba(255,248,225,.85)"; cx.stroke(); cx.lineWidth = 2.5; cx.strokeStyle = RED; cx.stroke(); };
    const inView = p => { const x = sx(p.x), y = sy(p.y); return x > -20 && x < w + 20 && y > -20 && y < h + 20; };
    for (const p of T.places) if (seen.has(p.i) && inView(p)) glow(p);
    const at = hot ?? chosen;
    if (at) {     // its roads to the next places
      cx.strokeStyle = RED; cx.lineWidth = 2; cx.setLineDash([5, 4]);
      for (const [j] of links[at.i]) { const q = T.places[j]; cx.beginPath(); cx.moveTo(sx(at.x), sy(at.y)); cx.lineTo(sx(q.x), sy(q.y)); cx.stroke(); }
      cx.setLineDash([]);
    }
    for (const p of new Set([chosen, hot])) if (p) ring(p);
    bar(); leader();
  }
  function bar() {     // the whole roll: what is in sight above, and where the map's places are
    const c = el("peut-bar"), r = Math.min(devicePixelRatio || 1, 2), w = c.clientWidth, h = c.clientHeight, g = c.getContext("2d");
    if (c.width !== Math.round(w * r)) { c.width = Math.round(w * r); c.height = Math.round(h * r); }
    g.setTransform(r, 0, 0, r, 0, 0); g.fillStyle = "#8d7f63"; g.fillRect(0, 0, w, h);
    if (over.complete && over.naturalWidth) g.drawImage(over, 0, 0, w, h);
    const k = w / T.width, ky = h / (T.ys[1] - T.ys[0]);
    g.fillStyle = GOLD; g.strokeStyle = "#3a2410"; g.lineWidth = 0.6;
    for (const i of seen) { const p = T.places[i]; g.beginPath(); g.arc(p.x * k, (p.y - T.ys[0]) * ky, 2, 0, 7); g.fill(); g.stroke(); }
    g.strokeStyle = RED; g.lineWidth = 2; g.strokeRect((v.x - W / 2 / v.s) * k, 1, W / v.s * k, h - 2);
  }
  // The line between the place on the map and its name on the roll
  function leader() {
    const line = el("peut-line"), p = hot ?? chosen;
    line.style.display = "none";
    if (!p?.ll || asleep) return;
    const m = H.map.getContainer().getBoundingClientRect(), c = cv.getBoundingClientRect(), q = H.map.project(p.ll);
    const x = sx(p.x), y = sy(p.y);
    if (q.x < 0 || q.x > m.width || q.y < 0 || q.y > m.height || x < 0 || x > c.width || y < 0 || y > c.height) return;
    const [x1, y1, x2, y2] = [m.left + q.x, m.top + q.y, c.left + x, c.top + y], my = (y1 + y2) / 2;
    for (const e of line.querySelectorAll("path")) e.setAttribute("d", `M${x1} ${y1}C${x1} ${my} ${x2} ${my} ${x2} ${y2}`);
    line.style.display = "block";
  }
  function goTo(x, y, s = v.s) {
    cancelAnimationFrame(anim);
    const a = { ...v }, t0 = performance.now(), ms = matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 700;
    const step = t => { const k = ms ? Math.min(1, Math.max(0, (t - t0) / ms)) : 1, e = k * k * (3 - 2 * k); v = { x: a.x + (x - a.x) * e, y: a.y + (y - a.y) * e, s: a.s + (s - a.s) * e }; draw(); if (k < 1) anim = requestAnimationFrame(step); };
    anim = requestAnimationFrame(step);
  }
  const zoom = (k, px = W / 2, py = Hh / 2) => {
    cancelAnimationFrame(anim);
    const x = (px - W / 2) / v.s + v.x, y = (py - Hh / 2) / v.s + v.y;
    v.s = Math.min(2, Math.max(minS(), v.s * k)); v.x = x - (px - W / 2) / v.s; v.y = y - (py - Hh / 2) / v.s; redraw();
  };
  // The place whose name (it runs right from its point) or sign (under the name) lies at a point of the canvas
  function hit(px, py, slack = 0) {
    const x = (px - W / 2) / v.s + v.x, y = (py - Hh / 2) / v.s + v.y, e = slack / v.s; let best = null, far = Infinity;
    for (const p of T.places) {
      const dx = Math.max(p.x - 14 - x, x - (p.x + 11.5 * len(p) + 8), 0), dy = Math.abs(y - p.y), under = p.k && y > p.y && y < p.y + 55 && x > p.x - 10 && x < p.x + 110;
      if (dx > e || (dy > 16 + e && !under)) continue;
      const d = dx + dy; if (d < far) { far = d; best = p; }
    }
    return best;
  }

  // --- the map
  const pts = () => ({ type: "FeatureCollection", features: T.places.filter(p => p.ll).map(p => ({ type: "Feature", id: p.i, geometry: { type: "Point", coordinates: p.ll }, properties: { n: p.n, own: p.f != null } })) });
  const ways = () => ({ type: "FeatureCollection", features: T.roads.map(([a, b]) => [T.places[a], T.places[b]]).filter(([a, b]) => a.ll && b.ll).map(([a, b]) => ({ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [a.ll, b.ll] } })) });
  const LAYERS = ["peut-ways", "peut-pts", "peut-hot"];
  function layers() {
    const m = H.map; if (m.getSource("peut-pts")) return;
    m.addSource("peut-ways", { type: "geojson", data: ways() }); m.addSource("peut-pts", { type: "geojson", data: pts() });
    const size = k => ["interpolate", ["linear"], ["zoom"], 4, 2.5 * k, 8, 5 * k, 12, 9 * k];
    m.addLayer({ id: "peut-ways", type: "line", source: "peut-ways", paint: { "line-color": RED, "line-width": ["interpolate", ["linear"], ["zoom"], 4, 0.8, 10, 2.2], "line-opacity": 0.75, "line-dasharray": [3, 2] } }, "places");
    m.addLayer({ id: "peut-pts", type: "circle", source: "peut-pts", paint: { "circle-radius": size(1.45), "circle-color": GOLD, "circle-opacity": ["case", ["get", "own"], 0.15, 0.55], "circle-stroke-color": GOLD, "circle-stroke-width": 1.6 } }, "places");
    m.addLayer({ id: "peut-hot", type: "circle", source: "peut-pts", filter: ["==", ["id"], -1], paint: { "circle-radius": size(2), "circle-opacity": 0, "circle-color": RED, "circle-stroke-color": RED, "circle-stroke-width": 3 } });
    for (const l of ["peut-pts", "places", "tab-signs"]) {
      m.on("mousemove", l, e => { if (!open || asleep) return; const f = e.features[0], p = l === "peut-pts" ? T.places[f.id] : byPid.get(String(f.properties.id))?.[0]; if (p) m.getCanvas().style.cursor = "pointer"; point(p ?? null); });
      m.on("mouseleave", l, () => { if (open && !asleep) { m.getCanvas().style.cursor = ""; point(null); } });
    }
  }
  const mapHot = () => H.map.getLayer("peut-hot") && H.map.setFilter("peut-hot", ["in", ["id"], ["literal", [hot, chosen].filter(Boolean).map(p => p.i)]]);
  const showLayers = on => LAYERS.forEach(l => H.map.getLayer(l) && H.map.setLayoutProperty(l, "visibility", on ? "visible" : "none"));
  function look() {      // which of the roll's places the map shows now; the nearest to its middle
    const m = H.map, c = m.getContainer(), w = c.clientWidth, h = c.clientHeight, b = m.getBounds(); seen = new Set(); const near = [];
    for (const p of T.places) { if (!p.ll || !b.contains(p.ll)) continue; const q = m.project(p.ll); if (q.x < 0 || q.x > w || q.y < 0 || q.y > h) continue; seen.add(p.i); near.push([Math.hypot(q.x - w / 2, q.y - h / 2), p]); }
    return near.sort((a, b) => a[0] - b[0]).slice(0, 9).map(a => a[1]);
  }
  function moved() {
    if (!open || asleep || !T) return;
    if (follow && hot) { hot = null; mapHot(); }      // (the roll moves away from under the pointer)
    const near = look(), mid = k => near.map(p => p[k]).sort((a, b) => a - b)[near.length >> 1];
    if (follow && near.length) chosen && seen.has(chosen.i) ? goTo(chosen.x + 60, chosen.y) : goTo(mid("x"), mid("y")); else redraw();
    say();
  }

  // --- what is pointed at, what is chosen
  const name = p => `<b>${esc(p.n)}</b>${p.t ? ` ＝ ${esc(p.t)}` : ""}${p.m ? `（${esc(p.m)}）` : ""}`;
  function say(text) {
    const p = hot ?? chosen;
    el("peut-say").innerHTML = text ?? (p ? name(p) + (p.ll ? "" : " · 現代の位置は不明") : chosenOff ?? (seen.size ? `地図に見えている地点のうち ${seen.size} か所が図にあります（図では黄色、地図では金色の輪）` : "この範囲の地点は、現存する図に見当たりません"));
  }
  let chosenOff = null;
  function point(p) { if (p === hot) return; hot = p; if (cv) cv.style.cursor = p ? "pointer" : "grab"; mapHot(); say(); redraw(); }
  function choose(i) {
    const p = T.places[i]; hot = null;
    if (p.f != null) { chosen = p; H.select(p.f); chosen = p; }
    else {
      H.select(null); chosen = p; chosenOff = null;
      H.panel(`<h3>${esc(p.t || p.n)}</h3><div style="font-size:12px;color:var(--muted)">ポイティンガー図の地点（このアトラスの地点一覧にはありません）</div>${html(p)}${p.p ? `<a class="pl" href="https://pleiades.stoa.org/places/${esc(p.p)}" target="_blank" rel="noopener">Pleiades ${esc(p.p)} ↗</a>` : ""}`);
      if (p.ll) H.map.flyTo({ center: p.ll, zoom: Math.max(H.map.getZoom(), 9), duration: 2000, essential: true });
    }
    mapHot(); say(); goTo(p.x + 60, p.y, Math.max(v.s, 0.45));
  }
  // select() of the page, whoever called it
  function selected(f) {
    if (!T) return;
    const p = f && byPid.get(String(f.properties.id)); chosen = p?.includes(chosen) ? chosen : p?.[0] ?? null;
    chosenOff = f && !chosen ? `${esc(f.properties.title)} は、現存する図に見当たりません${H.region(f) === "hispania" ? "（図の西端は失われています）" : ""}` : null;
    if (!open || asleep) return;
    hot = null; mapHot(); say(); if (chosen) goTo(chosen.x + 60, chosen.y, Math.max(v.s, 0.45)); else redraw();
  }

  // --- in the panel of a place
  function html(p) {
    const next = links[p.i].map(([j, n]) => `<a href="#" data-peut-go="${j}">${esc(T.places[j].n)}</a>${n ? ` ${n}` : ""}`).join("、");
    return `<div class="peut-item"><canvas width="576" height="260" data-peut="${p.i}" title="クリックで図を開く"></canvas>
      <dl><dt>図の表記</dt><dd>${esc(p.n)}</dd><dt>記号</dt><dd>${p.k ? SIGN[p.k] : "なし（名前のみ）"}</dd>${p.m ? `<dt>現代の地名</dt><dd>${esc(p.m)}</dd>` : ""}${next ? `<dt>道の隣</dt><dd>${next}</dd>` : ""}</dl>
      <p class="hint">${p.far ? `位置の比定は資料によって約${p.far}km異なります。` : ""}${p.ll ? "" : "現代の位置はわかっていません。"}数字は図に記された距離（多くはローマ・マイル、ガリアでは多くがレウガ）。図: K. ミラーの模写（1887年）。データ: OmnesViae。</p></div>`;
  }
  const section = f => { const l = T && byPid.get(String(f.properties.id)); return l ? `<h4 class="tx">ポイティンガー図</h4>` + l.map(html).join("") : ""; };
  function paint(root) {
    root.querySelectorAll("canvas[data-peut]").forEach(c => {
      const p = T.places[c.dataset.peut], g = c.getContext("2d"), k = 1.7, w = c.width / k, h = c.height / k, x0 = p.x - 70, y0 = p.y - h * 0.42;
      g.fillStyle = "#d9c7a3"; g.fillRect(0, 0, c.width, c.height);
      const put = i => { const im = strip(i), f = () => { g.drawImage(im, (i * STRIP - x0) * k, -y0 * k, im.naturalWidth * k, im.naturalHeight * k); g.beginPath(); g.arc((p.x - x0) * k, (p.y - y0) * k, 9, 0, 7); g.strokeStyle = RED; g.lineWidth = 3; g.stroke(); }; if (im.complete && im.naturalWidth) f(); else im.waiting?.push(f); };
      for (let i = Math.max(0, Math.floor(x0 / STRIP)); i <= Math.min(T.strips - 1, Math.floor((x0 + w) / STRIP)); i++) put(i);
    });
  }

  // --- the panel
  function wire() {
    cv = el("peut-cv"); cx = cv.getContext("2d"); over.src = DIR + "overview.jpg";
    const at = e => { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }, down = new Map(); let slip = 0, gap = 0;
    cv.addEventListener("pointerdown", e => { cancelAnimationFrame(anim); cv.setPointerCapture(e.pointerId); down.set(e.pointerId, at(e)); slip = down.size > 1 ? 99 : 0; gap = 0; });
    cv.addEventListener("pointermove", e => {
      const [x, y] = at(e), d = down.get(e.pointerId);
      if (!d) { if (e.pointerType === "mouse") point(hit(x, y)); return; }
      slip += Math.hypot(x - d[0], y - d[1]);
      if (down.size === 1) { if (slip > 4) { v.x -= (x - d[0]) / v.s; v.y -= (y - d[1]) / v.s; cv.style.cursor = "grabbing"; redraw(); } }
      down.set(e.pointerId, [x, y]);
      if (down.size === 2) { const [a, b] = [...down.values()], g = Math.hypot(a[0] - b[0], a[1] - b[1]); if (gap) zoom(g / gap, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); gap = g; }
    });
    const up = e => { const was = down.delete(e.pointerId); gap = 0; if (!down.size) cv.style.cursor = "grab"; if (e.type === "pointerup" && was && !down.size && slip <= 8) { const p = hit(...at(e), e.pointerType === "mouse" ? 0 : 12); if (p) choose(p.i); } };
    cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
    cv.addEventListener("pointerleave", () => { if (!down.size) point(null); });
    cv.addEventListener("wheel", e => { e.preventDefault(); if (!e.ctrlKey && Math.abs(e.deltaX) > Math.abs(e.deltaY)) { cancelAnimationFrame(anim); v.x += e.deltaX / v.s; redraw(); } else zoom(Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : e.ctrlKey ? 0.01 : 0.002)), ...at(e)); }, { passive: false });
    cv.addEventListener("keydown", e => { const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key]; if (d) { v.x += d[0] * 80 / v.s; v.y += d[1] * 60 / v.s; redraw(); } else if (e.key === "+" || e.key === "-") zoom(e.key === "+" ? 1.3 : 1 / 1.3); else return; e.preventDefault(); });
    const b = el("peut-bar"), jump = e => { cancelAnimationFrame(anim); v.x = (e.clientX - b.getBoundingClientRect().left) / b.clientWidth * T.width; redraw(); };
    b.addEventListener("pointerdown", e => { b.setPointerCapture(e.pointerId); jump(e); }); b.addEventListener("pointermove", e => { if (e.buttons) jump(e); });
    const g = el("peut-grip"); g.addEventListener("pointerdown", e => { g.setPointerCapture(e.pointerId); e.preventDefault(); });
    g.addEventListener("pointermove", e => { if (!e.buttons) return; const top = SHEET.on, h = top ? e.clientY : innerHeight - e.clientY; document.documentElement.style.setProperty("--peut", Math.round(Math.max(180, Math.min(innerHeight * 0.72, h))) + "px"); });
    el("peut-in").onclick = () => zoom(1.4); el("peut-out").onclick = () => zoom(1 / 1.4); el("peut-x").onclick = () => set(false);
    el("peut-follow").onchange = e => { follow = e.target.checked; if (follow) moved(); };
    el("peut-show").onclick = () => {     // the places in sight on the roll, framed on the map
      const w = W / 2 / v.s, h = Hh / 2 / v.s, l = T.places.filter(p => p.ll && Math.abs(p.x - v.x) < w && Math.abs(p.y - v.y) < h); if (!l.length) return;
      const q = (k, t) => { const a = l.map(p => p.ll[k]).sort((a, b) => a - b); return a[Math.round((a.length - 1) * t)]; }, was = follow; follow = false;
      H.map.once("moveend", () => setTimeout(() => { follow = was; }));
      H.map.fitBounds([[q(0, 0.02), q(1, 0.02)], [q(0, 0.98), q(1, 0.98)]], { padding: H.pad(), pitch: 0, bearing: 0, duration: 1800, maxZoom: 11, essential: true });
    };
    new ResizeObserver(redraw).observe(cv);
    H.map.on("moveend", moved); H.map.on("move", () => { if (open && !asleep && (hot ?? chosen)) leader(); });
  }
  async function set(on) {
    if (on) { await load(); if (!cv) wire(); layers(); }
    open = on; document.documentElement.classList.toggle("peut", on && !asleep); showLayers(on && !asleep);
    const b = el("peut-open"); b.classList.toggle("on", on); b.setAttribute("aria-pressed", on);
    if (!on) { hot = null; el("peut-line").style.display = "none"; return; }
    const f = H.chosen(); if (f) selected(f);
    mapHot(); requestAnimationFrame(() => { draw(); moved(); });
  }
  return {
    get open() { return open; }, set, choose, selected, section, paint, load,
    get ready() { return !!T; },
    init(h) {
      H = h; el("peut-open").onclick = () => set(!open);
      el("detail").addEventListener("click", e => {
        const a = e.target.closest("[data-peut-go]"), c = e.target.closest("canvas[data-peut]"); if (!a && !c) return;
        e.preventDefault(); const i = +(a ? a.dataset.peutGo : c.dataset.peut); if (a) choose(i); else { chosen = T.places[i]; set(true).then(() => goTo(chosen.x + 60, chosen.y, Math.max(v.s, 0.6))); }
      });
    },
    // At eye level (look, trip) the panel makes way
    sleep(on) { asleep = on; document.documentElement.classList.toggle("peut", open && !on); showLayers(open && !on); el("peut-line").style.display = "none"; if (!on && open) requestAnimationFrame(moved); },
    _state: () => ({ v: { ...v }, seen: seen.size, hot: hot?.n, chosen: chosen?.n, T, sx, sy }),
  };
})();
