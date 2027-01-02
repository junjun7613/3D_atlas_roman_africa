// The Antonine Itinerary beside the map (data/itinerary/antonine.json, scripts/build_itinerary.py): the list of its land
// routes, and the text of one of them, stop by stop with the distances it gives; the route, its stops and the line of the
// text pointed at are shown on the map, and a place of the atlas names the routes that pass through it.
// The distances of the text can be set against those along the roads (Itiner-e), leg by leg, with what the Tabula and the
// other routes give for the same leg.
// A leg (routes[].w) is [way, 1 where stops of unknown place lie between, first stop, last stop, km by road, km straight, the Tabula's figure].
// A stop is [name in the text, page and line, distance, unit, place | null, doubtful | [lon, lat] estimated, note].
const ITIN = (() => {
  const BLUE = "#4fb8d6", INK = "#0e2b36", RED = "#d5391f";
  const GROUPS = { africa: "アフリカ", hispania: "ヒスパニア", gaul: "ガリア・ゲルマニア", other: "イタリア・東方ほか", all: "すべて" };
  const el = id => document.getElementById(id), esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  const roman = n => [[1000, "M"], [900, "CM"], [500, "D"], [400, "CD"], [100, "C"], [90, "XC"], [50, "L"], [40, "XL"], [10, "X"], [9, "IX"], [5, "V"], [4, "IV"], [1, "I"]].reduce((s, [v, r]) => { while (n >= v) { s += r; n -= v; } return s; }, "");
  const UNIT = { 1: ["m. p.", "ローマ・マイル", 1.48], 2: ["leug.", "レウガ", 2.22], 3: ["", "マイルかレウガ", 0], 4: ["stad.", "スタディオン", 0.185] };
  let H = null, T = null, loading = null, open = false, asleep = false;
  let group = "africa", only = null, route = null, hot = null, chosen = null;     // only: {title, routes} (one place's, or one road's)
  const byPid = new Map(), byWay = new Map();

  // --- the distances compared. short, long: the text gives less, or more, than the road; 2 where it is far off. detour: the
  // roads known run a long way round where the text fits the straight line; none: nothing to compare
  const COL = { ok: BLUE, short1: "#ffc58f", short2: "#ff7a2e", long1: "#d6bdff", long2: "#a76bff", detour: "#93a5aa", none: "#93a5aa" };
  const SAY = { ok: "本文とほぼ合う", short1: "本文がやや短い", short2: "本文が大きく短い", long1: "本文がやや長い", long2: "本文が大きく長い", detour: "道路データに近道がなく、比べられない", none: "" };
  const legs = [], byPair = new Map(); let cmp = false;
  function weigh(r, [way, gap, a, b, road, crow, tab]) {
    const S = r.s.slice(a + 1, b + 1), q = { r, way, a, b, road, crow, tab, cls: "none", n: 0, unit: S[0][3] };
    if (!road || S.some(s => !s[2] || !(s[3] === 1 || s[3] === 2) || s[3] !== q.unit)) return q;
    q.n = S.reduce((n, s) => n + s[2], 0); q.km = q.n * UNIT[q.unit][2]; const x = road - q.km, d = x > 0 ? "short" : "long";
    q.cls = Math.abs(x) <= Math.max(0.15 * q.km, 2.5) ? "ok" : road > 1.7 * crow && q.km >= 0.95 * crow && x > 0 ? "detour" : d + (Math.abs(x) > Math.max(0.35 * q.km, 5) ? 2 : 1);
    return q;
  }
  const near = (n, q) => Math.abs(n * UNIT[q.unit][2] - q.road) <= Math.max(0.12 * q.road, 2);
  // What the Tabula and the other routes give for the same leg. (A numeral with one sign more, less or changed that would fit the
  // road is no clue: one is found for 75% of the legs far off, and for 68% of numerals set against the road
  // of any other leg; nor is a fit in leagues: 56% in Gaul, 53% where leagues were not used.)
  function clues(q) {
    const o = [], same = [...new Set((byPair.get(pair(q)) ?? []).filter(x => x !== q && x.unit === q.unit && x.n && x.n !== q.n).map(x => x.n))];
    if (q.tab) o.push(`ポイティンガー図では ${q.tab}${q.cls !== "ok" && q.tab !== q.n && near(q.tab, q) ? "（道の長さに合う）" : q.tab === q.n ? "（本文と同じ）" : ""}`);
    if (same.length) o.push(`旅程表の別の行程では ${same.map(n => n + (q.cls !== "ok" && near(n, q) ? "（道の長さに合う）" : "")).join("、")}`);
    return o;
  }
  const pair = q => [q.r.s[q.a][4], q.r.s[q.b][4]].sort((a, b) => a - b).join();
  const verdict = q => { const u = UNIT[q.unit];
    return q.n ? `<span class="dist"><i style="background:${COL[q.cls]}"></i>道沿い ${Math.round(q.road)} km${u ? `＝約 ${Math.round(q.road / u[2])} ${q.unit === 2 ? "レウガ" : "マイル"}` : ""} · ${q.b - q.a > 1 ? `本文は ${q.a + 1} 番から計 ${q.n} · ` : ""}${SAY[q.cls]}${q.cls.startsWith("short") && q.km < 0.95 * q.crow ? `（直線の ${Math.round(q.crow)} km にも足りない）` : ""}${clues(q).map(c => `<br>${c}`).join("")}</span>` : `<span class="dist"><i style="background:${COL.none}"></i>${q.road ? "本文に比べられる距離がない" : "道路データから離れていて、比べられない"}</span>`; };

  const load = () => loading ??= fetch("data/itinerary/antonine.json").then(r => r.json()).then(d => {
    for (const p of d.places) { const f = p.p && H.place(p.p); if (f) { p.f = f.id; p.ll = f.geometry.coordinates; p.t = f.properties.title; } }
    d.routes.forEach((r, i) => {
      r.i = i; r.in = {};
      r.s.forEach((s, k) => {
        const p = d.places[s[4]]; if (!p) return;
        const g = H.region(p.ll); const k2 = !g ? "other" : g.startsWith("gall") ? "gaul" : g; r.in[k2] = (r.in[k2] || 0) + 1;
        if (p.p) { if (!byPid.has(p.p)) byPid.set(p.p, []); byPid.get(p.p).push([i, k]); }
      });
      r.w.forEach(([w]) => { if (!byWay.has(w)) byWay.set(w, new Set()); byWay.get(w).add(i); });
    });
    T = d; const worst = new Map(), rank = { none: 0, detour: 1, ok: 2, short1: 3, long1: 3, short2: 4, long2: 4 };
    for (const r of d.routes) { r.q = r.w.map(w => weigh(r, w));
      for (const q of r.q) { legs.push(q); const k = pair(q); if (!byPair.has(k)) byPair.set(k, []); byPair.get(k).push(q); if (!worst.has(q.way) || rank[q.cls] > rank[worst.get(q.way)]) worst.set(q.way, q.cls); } }
    T.worst = worst;
  });
  const at = s => s[4] != null ? T.places[s[4]].ll : Array.isArray(s[5]) ? s[5] : null;
  const sums = r => { const n = {}; for (const s of r.s) if (s[2]) n[s[3]] = (n[s[3]] || 0) + s[2]; return Object.entries(n).map(([u, v]) => `${v.toLocaleString()} ${UNIT[u]?.[1] ?? ""}`).join(" ＋ "); };
  const ends = r => { const l = r.s.filter(s => s[4] != null).map(s => T.places[s[4]].n); return l.length ? `${l[0]} → ${l[l.length - 1]}` : ""; };

  // --- the map
  const LAYERS = ["itin-all", "itin-way-case", "itin-way", "itin-stops", "itin-num", "itin-hot"];
  const fc = f => ({ type: "FeatureCollection", features: f }), line = (c, p = {}, id) => ({ type: "Feature", id, properties: p, geometry: { type: "LineString", coordinates: c } });
  function layers() {
    const m = H.map; if (m.getSource("itin-all")) return;
    m.addSource("itin-all", { type: "geojson", data: fc(T.ways.map(([d, c], i) => line(c, { d, c: T.worst.get(i) ?? "none" }, i))) });
    m.addSource("itin-way", { type: "geojson", data: fc([]) }); m.addSource("itin-stops", { type: "geojson", data: fc([]) });
    const round = { "line-cap": "round", "line-join": "round" }, size = ["interpolate", ["linear"], ["zoom"], 4, 4, 8, 8, 12, 11];
    m.addLayer({ id: "itin-all", type: "line", source: "itin-all", layout: round, paint: { "line-color": BLUE, "line-opacity": 0.8, "line-width": ["interpolate", ["linear"], ["zoom"], 4, 1.2, 10, 3.5] } }, "places");
    m.addLayer({ id: "itin-way-case", type: "line", source: "itin-way", layout: round, paint: { "line-color": INK, "line-width": ["interpolate", ["linear"], ["zoom"], 4, 5, 10, 9], "line-opacity": 0.85 } }, "places");
    m.addLayer({ id: "itin-way", type: "line", source: "itin-way", layout: round, paint: { "line-color": BLUE, "line-width": ["interpolate", ["linear"], ["zoom"], 4, 2.5, 10, 5], "line-opacity": ["case", ["==", ["get", "d"], 1], 0.45, 1] } }, "places");
    m.addLayer({ id: "itin-stops", type: "circle", source: "itin-stops", paint: { "circle-radius": size, "circle-color": ["case", ["get", "est"], "rgba(14,43,54,.35)", INK], "circle-stroke-color": BLUE, "circle-stroke-width": ["case", ["get", "est"], 1, 2] } });
    m.addLayer({ id: "itin-num", type: "symbol", source: "itin-stops", minzoom: 5.5, layout: { "text-field": ["get", "no"], "text-font": H.font, "text-size": ["interpolate", ["linear"], ["zoom"], 6, 8, 10, 12], "text-allow-overlap": true, "text-ignore-placement": true }, paint: { "text-color": "#e8fbff" } });
    m.addLayer({ id: "itin-hot", type: "circle", source: "itin-stops", filter: ["==", ["get", "k"], -1], paint: { "circle-radius": ["interpolate", ["linear"], ["zoom"], 4, 8, 8, 14, 12, 19], "circle-opacity": 0, "circle-color": RED, "circle-stroke-color": RED, "circle-stroke-width": 3 } });
    for (const l of ["itin-stops", "itin-all"]) {
      m.on("mousemove", l, e => { m.getCanvas().style.cursor = "pointer"; if (l === "itin-stops") point(e.features[0].properties.k, true); });
      m.on("mouseleave", l, () => { m.getCanvas().style.cursor = ""; point(null); });
    }
  }
  function show() {
    const m = H.map, on = open && !asleep; if (!m.getLayer("itin-all")) return;
    LAYERS.forEach(l => m.setLayoutProperty(l, "visibility", on && (l === "itin-all") === (route === null) ? "visible" : "none"));
    if (!on) return;
    const tint = cmp ? ["match", ["get", "c"], ...Object.entries(COL).flat(), BLUE] : BLUE; m.setPaintProperty("itin-all", "line-color", tint); m.setPaintProperty("itin-way", "line-color", tint);
    m.setPaintProperty("itin-way", "line-opacity", ["case", ["==", ["get", "d"], 1], cmp ? 0.6 : 0.45, 1]);
    if (route === null) { const s = new Set(shown().flatMap(r => r.w.map(w => w[0]))); m.setFilter("itin-all", ["in", ["id"], ["literal", [...s]]]); return; }
    const r = T.routes[route], seen = new Map();
    m.getSource("itin-way").setData(fc(r.q.map((q, i) => line(T.ways[q.way][1], { d: T.ways[q.way][0] || r.w[i][1] ? 1 : 0, c: q.cls }))));
    r.s.forEach((s, k) => { const ll = at(s); if (!ll) return; const q = ll.join(); if (seen.has(q)) { const f = seen.get(q); f.properties.no += "·" + (k + 1); return; }
      seen.set(q, { type: "Feature", properties: { k, no: String(k + 1), est: s[4] == null }, geometry: { type: "Point", coordinates: ll } }); });
    m.getSource("itin-stops").setData(fc([...seen.values()])); mark();
  }
  // On the map a stop passed twice is one point, kept under its first line
  const spot = k => { if (k == null || route === null) return -1; const s = T.routes[route].s, q = at(s[k])?.join(); return q ? s.findIndex(x => at(x)?.join() === q) : -1; };
  const mark = () => H.map.getLayer("itin-hot") && H.map.setFilter("itin-hot", ["==", ["get", "k"], spot(hot ?? chosen)]);
  function frame(r) {
    const l = r.s.map(at).filter(Boolean); if (!l.length) return;
    const x = l.map(p => p[0]), y = l.map(p => p[1]);
    H.map.fitBounds([[Math.min(...x), Math.min(...y)], [Math.max(...x), Math.max(...y)]], { padding: H.pad(), maxZoom: 10, pitch: Math.min(45, H.map.getPitch()), bearing: 0, duration: 1800, essential: true });
  }

  function stretch(q) {      // one leg, in the middle of the map
    if (!q) return; const [a, b] = [q.a, q.b].map(k => at(q.r.s[k])), x = [a[0], b[0]].sort((a, b) => a - b), y = [a[1], b[1]].sort((a, b) => a - b), e = 0.06;
    H.map.fitBounds([[x[0] - e, y[0] - e], [x[1] + e, y[1] + e]], { padding: H.pad(), maxZoom: 10.5, pitch: Math.min(45, H.map.getPitch()), bearing: 0, duration: 1800, essential: true });
  }

  // --- the list and the text
  const shown = () => {
    const q = el("itin-q").value.trim().toLowerCase(), k = s => s.toLowerCase();
    return T.routes.filter(r => only ? only.routes.has(r.i) : q.length > 1 || group === "all" || (r.in[group] || 0) >= 2 || (group === "other" && !Object.keys(r.in).length))
      .filter(r => q.length < 2 || k(r.h).includes(q) || r.s.some(s => k(s[0]).includes(q) || (s[4] != null && (k(T.places[s[4]].n).includes(q) || k(T.places[s[4]].m).includes(q) || k(T.places[s[4]].t || "").includes(q)))));
  };
  function list() {
    const l = shown();
    el("itin-groups").hidden = !!only; el("itin-groups").innerHTML = Object.entries(GROUPS).map(([k, ja]) => `<button data-g="${k}" class="${k === group ? "on" : ""}" aria-pressed="${k === group}">${ja}</button>`).join("");
    el("itin-body").innerHTML = (only ? `<p class="itin-only">${esc(only.title)} <button data-all>一覧に戻る</button></p>` : "") +
      `<p class="hint">${l.length} 行程。地図の${cmp ? "色" : "水色"}の線がその道筋で、線をクリックするとそこを通る行程が出ます。</p>` + (cmp ? survey(l) : "") +
      `<ol class="itin-list">${l.map(r => `<li><button data-r="${r.i}"><i>${esc(r.h)}</i><span>${esc(ends(r))} · ${r.s.length} 地点 · ${sums(r)}</span></button></li>`).join("")}</ol>`;
  }
  const KEY = `<p class="itin-key">${[["ok", "ほぼ合う"], ["short1", "本文がやや短い"], ["short2", "大きく短い"], ["long1", "本文がやや長い"], ["long2", "大きく長い"], ["none", "比べられない"]].map(([k, t]) => `<span><i style="background:${COL[k]}"></i>${t}</span>`).join("")}</p>`;
  const KEYNOTE = `<p class="hint">道沿いの長さは、Itiner-e の道路で2地点を結ぶ最短の道です。差が15%（または2.5 km）以内を「ほぼ合う」、35%（または5 km）を超えるものを「大きく」としています。食い違いの原因は、写本の数字の誤り、宿駅の比定の誤り、今の道路データと違う道などが考えられ、どれかはここからは決まりません。宿駅の位置や道筋が旅程表の距離をもとに推定された所もあるので、合うことは比定の証明にはなりません。</p>`;
  // Of the routes listed: how many legs agree, and those that are far off, the worst first (a leg given alike in several routes once)
  function survey(l) {
    const seen = new Set(), q = l.flatMap(r => r.q).filter(q => { const g = H.region(T.places[q.r.s[q.b][4]].ll), k = pair(q) + "/" + q.n; if (!q.n || q.cls === "detour" || seen.has(k) || (!only && group in { africa: 1, hispania: 1, gaul: 1 } && el("itin-q").value.trim().length < 2 && (g?.startsWith("gall") ? "gaul" : g) !== group)) return false; seen.add(k); return true; });
    const far = q.filter(x => /2$/.test(x.cls)).sort((a, b) => Math.abs(Math.log(b.road / b.km)) - Math.abs(Math.log(a.road / a.km))), ok = q.filter(x => x.cls === "ok").length;
    return KEY + `<p class="hint">比べられる ${q.length} 区間のうち、ほぼ合う ${ok}、やや違う ${q.length - ok - far.length}、大きく違う ${far.length}。</p>
      <details class="itin-far"><summary>大きく食い違う ${far.length} 区間（差の大きい順）</summary><ol class="itin-list">${far.map(x => `<li><button data-r="${x.r.i}" data-at="${x.b}"><b>${esc(x.r.s[x.a][0])} – ${esc(x.r.s[x.b][0])}</b><span><i style="background:${COL[x.cls]}"></i>本文 ${x.n}、道沿い約 ${Math.round(x.road / UNIT[x.unit][2])} ${UNIT[x.unit][1]} · <em>${esc(x.r.h)}</em></span></button></li>`).join("")}</ol></details>` + KEYNOTE + "<h4>行程</h4>";
  }
  function text() {
    const r = T.routes[route];
    el("itin-body").innerHTML = `<p class="itin-only"><button data-back>← 行程の一覧</button> <button data-fit>全体を地図に</button></p><p class="itin-go"><button data-trip="0">▶ この行程を旅する</button><button data-trip="here" hidden></button></p><p class="hint">旅の道筋は、宿駅から宿駅までをこのアトラスの道路で最短に結んだものです（本文に道筋の記述はありません）。本文が航海とする区間と、道路では大きく遠回りになる沿岸の区間（推定）は海路で進みます。位置不明の宿駅は通りません。</p><p class="hint" id="itin-msg" role="status" hidden></p><h3>${esc(r.h)}</h3>
      <p class="hint">${esc(ends(r))}<br>${sums(r)}（各区間の合計）</p>${cmp ? KEY : ""}
      <ol class="itin-text">${r.s.map((s, k) => {
        const p = T.places[s[4]], u = UNIT[s[3]], est = Array.isArray(s[5]);
        const who = p ? `${p.t && p.t !== s[0] ? esc(p.t) : p.n !== s[0] ? esc(p.n) : ""}${p.m ? `${p.t || p.n !== s[0] ? "、" : ""}${esc(p.m)}` : ""}${s[5] ? "（比定に疑問）" : ""}` : est ? "位置不明（前後から推定した点）" : "位置不明";
        return `<li data-k="${k}" tabindex="0" class="${at(s) ? "" : "lost"}"><b class="no">${k + 1}</b><span class="nm">${esc(s[0])}</span><span class="mp"${s[2] && u ? ` title="${s[2]} ${u[1]}${u[2] ? `（約${Math.round(s[2] * u[2])} km）` : ""}"` : ""}>${s[2] ? `${u?.[0] ?? ""} ${roman(s[2])} <small>${s[2]}</small>` : ""}</span><span class="who">${who.replace(/^、/, "")}${s[6] ? ` · ${esc(s[6])}` : ""}</span>${cmp ? r.q.filter(q => q.b === k).map(verdict).join("") : ""}</li>`;
      }).join("")}</ol>
      ${cmp ? KEYNOTE : ""}<p class="hint">名前の右は、前の地点からの距離です（m. p. ＝ローマ・マイル、leug. ＝レウガ）。本文は Parthey・Pinder 校訂本（1848年）によります。位置の比定は研究者の推定で、確定したものではありません。道筋は Itiner-e の道路に当てはめたもので、薄い線は道筋がわからず直線で結んだ区間です。</p>`;
    lines();
  }
  const lines = scroll => { trail(); el("itin-body").querySelectorAll(".itin-text li").forEach(li => {
    const k = +li.dataset.k; li.classList.toggle("hot", k === hot); li.classList.toggle("on", k === chosen);
    if (scroll && k === (hot ?? chosen)) li.scrollIntoView({ block: scroll === "mid" ? "center" : "nearest" });
  }); };
  // The trip along the route (index.html, itinTrip): from its start, or from the line chosen
  // SAIL: the lines sailed to, as the text says (no. 4: "A Tingi litoribus navigatur usque ad Portus Divinos", its line 29)
  const SAIL = { 4: 28 };
  const spots = r => { const o = []; let lost = [];
    r.s.forEach((s, k) => { const p = T.places[s[4]]; if (!p) { lost.push(s); return; }
      const d = [...lost, s], u = UNIT[s[3]], whole = d.every(x => x[2] && x[3] === s[3]), n = whole ? d.reduce((n, x) => n + x[2], 0) : 0;
      o.push({ n: s[0], t: p.t ?? p.n, m: p.m, ll: p.ll, f: p.f ?? null, k, d: n, u: u?.[1], um: u?.[2] ? u[2] * 1000 : 0, mp: n ? `${u[0]} ${roman(n)}` : null, lost: lost.map(x => x[0]), doubt: !!s[5], sail: k > 0 && k <= (SAIL[r.no] ?? -1) }); lost = []; });
    return o; };
  function trail() {
    const b = el("itin-body").querySelector('[data-trip="here"]'); if (!b) return;
    const s = chosen != null && T.routes[route].s[chosen], on = s && s[4] != null && chosen > 0 && chosen < T.routes[route].s.length - 1;
    b.hidden = !on; if (on) b.textContent = `▶ ${chosen + 1} ${s[0]} から`;
  }
  async function travel(from) {
    const r = T.routes[route], l = spots(r), i = Math.max(0, l.findIndex(x => x.k >= from)), b = [...el("itin-body").querySelectorAll("[data-trip]")], msg = el("itin-msg");
    b.forEach(x => x.disabled = true); msg.hidden = false; msg.textContent = "道路のデータを読み、道筋をたどっています…"; await new Promise(f => setTimeout(f, 30));
    let ok = null; try { ok = await H.travel(r.h, l, i); } catch (e) { console.error(e); }
    b.forEach(x => x.disabled = false); msg.hidden = !!ok; if (!ok) msg.textContent = "ここから先には、旅に使える道路データがありません（旅ができるのは、アフリカ、ヒスパニア、ガリア・ゲルマニアの道路のある区間です）。";
    else if (ok.stops[0].k !== l[i].k || ok.more) { msg.hidden = false; msg.textContent = `道路データのある ${ok.stops[0].k + 1} ${ok.stops[0].n} から ${ok.stops[ok.stops.length - 1].k + 1} ${ok.stops[ok.stops.length - 1].n} までの旅でした。`; }
  }
  // A stop that is no place of the atlas, chosen on the way
  const card = t => { H.pause(); H.panel(`<h3>${esc(t.t || t.n)}</h3><div style="font-size:12px;color:var(--muted)">アントニヌス旅程表の宿駅（このアトラスの地点一覧にはありません）</div><dl><dt>本文の表記</dt><dd>${esc(t.n)}</dd><dt>現代の地名</dt><dd>${esc(t.m)}</dd><dt>位置</dt><dd>${t.doubt ? "比定に疑問" : "研究者による比定"}</dd></dl>`); };
  function point(k, scroll) { if (k === hot) return; hot = k; mark(); lines(scroll); }
  function render() { el("itin-top").hidden = route !== null; route === null ? list() : text(); show(); }
  async function openRoute(i, k = null, fit = true) {
    if (!open) await set(true);
    if (k == null && H.chosen()) H.select(null);       // (the panel of a place of the route before)
    route = i; hot = null; chosen = k; render(); el("itin-body").scrollTop = 0; lines(k != null && "mid");
    if (fit) frame(T.routes[i]);
  }
  function choose(k) {
    const s = T.routes[route].s[k], p = T.places[s[4]], ll = at(s); hot = null; chosen = k;
    if (p?.f != null) { H.select(p.f, Math.max(H.map.getZoom(), 8.5)); chosen = k; }
    else if (ll) {
      H.select(null); chosen = k;
      if (p) H.panel(`<h3>${esc(p.n || s[0])}</h3><div style="font-size:12px;color:var(--muted)">アントニヌス旅程表の地点（このアトラスの地点一覧にはありません）</div><dl><dt>本文の表記</dt><dd>${esc(s[0])}</dd><dt>現代の地名</dt><dd>${esc(p.m)}</dd><dt>位置</dt><dd>${s[5] ? "比定に疑問" : "研究者による比定"}</dd></dl>${through(through.of(p))}`);
      H.map.flyTo({ center: ll, zoom: Math.max(H.map.getZoom(), 8.5), duration: 1600, essential: true });
    }
    mark(); lines();
  }
  // select() of the page, whoever called it
  function selected(f) {
    if (!T || !open) return; hot = null; chosen = null;
    const l = f && byPid.get(String(f.properties.id));
    if (route !== null) { const h = l?.find(([r]) => r === route); chosen = h ? h[1] : null; mark(); lines(true); }
    else if (l) { only = { title: `${f.properties.title} を通る行程`, routes: new Set(l.map(a => a[0])) }; el("itin-q").value = ""; render(); }
  }
  function road(w) { const i = [...(byWay.get(w) ?? [])]; if (i.length === 1) openRoute(i[0]); else if (i.length) { only = { title: "この道を通る行程", routes: new Set(i) }; el("itin-q").value = ""; render(); } }

  // --- in the panel of a place: the routes through it, each with the stops before and after
  function through(l) {
    if (!l?.length) return "";
    const one = ([i, k]) => { const r = T.routes[i], a = r.s[k - 1], b = r.s[k + 1], n = s => s[2] ? ` ${s[2]}` : "";
      return `<li><a href="#" data-itin="${i},${k}"><i>${esc(r.h)}</i></a><div>${a ? `前 ${esc(a[0])}${n(r.s[k])}` : "起点"} · ${b ? `次 ${esc(b[0])}${n(b)}` : "終点"}</div></li>`; };
    return `<h4 class="tx">アントニヌス旅程表（${l.length} 行程）</h4><ol class="itin-thru">${l.slice(0, 5).map(one).join("")}</ol>${l.length > 5 ? `<details><summary>ほか ${l.length - 5} 行程</summary><ol class="itin-thru">${l.slice(5).map(one).join("")}</ol></details>` : ""}<p class="hint">数字は本文に記された隣の地点との距離（ローマ・マイル、ガリアの一部はレウガ）。</p>`;
  }
  through.of = p => { const j = T.places.indexOf(p); return T.routes.flatMap(r => r.s.flatMap((s, k) => s[4] === j ? [[r.i, k]] : [])); };
  const section = f => T ? through(byPid.get(String(f.properties.id))) : "";

  async function set(on) {
    if (on) { await load(); layers(); }
    open = on; document.documentElement.classList.toggle("itin", on && !asleep);
    const b = el("itin-open"); b.classList.toggle("on", on); b.setAttribute("aria-pressed", on);
    if (on) { only = null; const f = H.chosen(); render(); if (f) selected(f); } else { hot = chosen = route = null; show(); }
  }
  return {
    get open() { return open; }, get ready() { return !!T; }, load, set, selected, section, road, openRoute,
    hit: k => choose(k), card,
    init(h) {
      H = h; el("itin-open").onclick = () => set(!open); el("itin-x").onclick = () => set(false);
      el("itin-cmp").onclick = e => { cmp = !cmp; e.currentTarget.classList.toggle("on", cmp); e.currentTarget.setAttribute("aria-pressed", cmp); const y = el("itin-body").scrollTop, c = chosen; render(); if (route !== null && c != null) lines("mid"); else el("itin-body").scrollTop = route === null ? 0 : y; };
      el("itin-q").addEventListener("input", () => { only = null; render(); });
      el("itin-groups").addEventListener("click", e => { const b = e.target.closest("[data-g]"); if (b) { group = b.dataset.g; el("itin-q").value = ""; render(); el("itin-body").scrollTop = 0; } });
      const body = el("itin-body"), row = e => e.target.closest(".itin-text li");
      body.addEventListener("click", e => {
        const r = e.target.closest("[data-r]"), li = row(e);
        if (r) openRoute(+r.dataset.r, r.dataset.at ? +r.dataset.at : null, !r.dataset.at).then(() => r.dataset.at && stretch(T.routes[route].q.find(q => q.b === +r.dataset.at))); else if (li) choose(+li.dataset.k);
        else if (e.target.closest("[data-back]")) { route = hot = chosen = null; render(); } else if (e.target.closest("[data-all]")) { only = null; render(); }
        else if (e.target.closest("[data-trip]")) travel(e.target.closest("[data-trip]").dataset.trip === "here" ? chosen : 0);
        else if (e.target.closest("[data-fit]")) frame(T.routes[route]);
      });
      body.addEventListener("keydown", e => { const li = row(e); if (li && e.key === "Enter") choose(+li.dataset.k); });
      body.addEventListener("pointerover", e => { if (e.pointerType === "mouse") { const li = row(e); point(li ? +li.dataset.k : null); } });
      body.addEventListener("pointerleave", () => point(null));
      el("detail").addEventListener("click", e => { const a = e.target.closest("[data-itin]"); if (!a) return; e.preventDefault(); const [i, k] = a.dataset.itin.split(",").map(Number); openRoute(i, k); });
    },
    // At eye level (look, trip) the panel makes way
    sleep(on) { asleep = on; document.documentElement.classList.toggle("itin", open && !on); show(); },
    _trip: i => H.travel(T.routes[i].h, spots(T.routes[i]), 0),
    _state: () => ({ route, hot, chosen, only: only?.title, T, legs, cmp, clues, pair }),
  };
})();
