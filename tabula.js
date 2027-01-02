// The map in the manner of the Tabula Peutingeriana (a trial): parchment ground, sea-green water, vermilion roads,
// ink lettering. Only the manner is borrowed: positions, distances and the relief stay those of the atlas.
// The ground is a raster layer painted here, tile by tile, from the same elevations as the terrain it lies on
// (protocol "tabula"): flat washes by height, shade in two tones, pen strokes down the slopes, and at small scales
// rows of hills drawn over the mountains. The other layers only change their colours, and get them back when the mode
// is left. In look mode and on trips the three.js layers (near ground, far sea, plants, site models, ship) share one
// switch (uTab): the ground in the same washes and strokes, the water flat with pen waves, the models in flat tones
// with ink outlines, and a pair of towers (the Tabula's sign of a place) for the settlements and road stations.
// Uses demEnsure, flatSea, map, look, highlightRegion of index.html (only once the map is there).
const TABULA = (() => {
  const INK = "#4a2f1c", RED = "#b5301c", PARCH = "#ecdcb2", SEA = "#5f8f7c", SEA_EDGE = "#2f5547";
  const FONT = ["Almendra"];

  // --- The ground ---
  const PAD = 32, N = 256, K = 2;                     // tile pixels, a margin from the neighbours, pixels painted per tile pixel
  const W = N + 2 * PAD;
  const hash = (x, y, s = 0) => {                      // 0–1, from whole numbers: the same in every tile
    let h = Math.imul(x | 0, 374761393) ^ Math.imul(y | 0, 668265263) ^ Math.imul(s + 1, 1274126177);
    h = Math.imul(h ^ (h >>> 13), 1103515245); return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
  };
  const noise = (x, y, s) => {
    const i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v);
    return (hash(i, j, s) * (1 - a) + hash(i + 1, j, s) * a) * (1 - b) + (hash(i, j + 1, s) * (1 - a) + hash(i + 1, j + 1, s) * a) * b;
  };
  const step = (a, b, v) => { const t = Math.min(1, Math.max(0, (v - a) / (b - a))); return t * t * (3 - 2 * t); };
  const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
  const WASH = [[0, PARCH], [300, "#e4cb93"], [800, "#d8b077"], [1500, "#c99767"]].map(([m, c]) => [m, rgb(c)]);
  const SEA_RGB = rgb(SEA), SHADE = rgb("#9a5f3c"), LIGHT = rgb("#f8eecd");

  async function heights(z, x, y) {                    // the tile with a margin from its eight neighbours
    const n = 2 ** z, e = new Float32Array(W * W);
    const get = async (X, Y) => flatSea(z, X, Y, await demEnsure(z, X, Y).pr, "inland");
    const own = await get(x, y), near = [];
    for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) near.push(!dx && !dy ? own
      : y + dy < 0 || y + dy >= n ? null : get((x + dx + n) % n, y + dy).catch(() => null));
    const T = await Promise.all(near);
    for (let j = 0; j < W; j++) for (let i = 0; i < W; i++) {
      let u = i - PAD, v = j - PAD, t = T[(v < 0 ? 0 : v < N ? 1 : 2) * 3 + (u < 0 ? 0 : u < N ? 1 : 2)];
      if (t) { u = (u + N) % N; v = (v + N) % N; } else { t = own; u = Math.min(N - 1, Math.max(0, u)); v = Math.min(N - 1, Math.max(0, v)); }
      const o = 4 * (v * N + u);
      e[j * W + i] = t.px[o] * 256 + t.px[o + 1] + t.px[o + 2] / 256 - 32768;
    }
    return e;
  }

  async function paint(z, x, y) {
    const e = await heights(z, x, y), X0 = x * N, Y0 = y * N;
    const lat = Math.atan(Math.sinh(Math.PI * (1 - 2 * (y + 0.5) / 2 ** z)));
    const mpp = 156543 * Math.cos(lat) / 2 ** z, k = 2.1 * 2 ** (Math.max(0, 13 - z) * 0.42) / mpp;   // small scales flatten the slopes: steepened
    const gx = new Float32Array(W * W), gy = new Float32Array(W * W), sh = new Float32Array(W * W);
    for (let j = 1; j < W - 1; j++) for (let i = 1; i < W - 1; i++) {
      const o = j * W + i, a = (Math.max(0, e[o + 1]) - Math.max(0, e[o - 1])) / 2 * k, b = (Math.max(0, e[o + W]) - Math.max(0, e[o - W])) / 2 * k;
      gx[o] = a; gy[o] = b;
      sh[o] = (a * 0.707 + b * 0.707) / Math.sqrt(1 + a * a + b * b);   // light from the north-west: + lit, − in shade
    }
    const M = N * K, cv = new OffscreenCanvas(M, M), c = cv.getContext("2d"), im = c.createImageData(M, M), px = im.data;
    for (let j = 0; j < M; j++) for (let i = 0; i < M; i++) {
      const fx = PAD + (i + 0.5) / K - 0.5, fy = PAD + (j + 0.5) / K - 0.5, i0 = fx | 0, j0 = fy | 0, u = fx - i0, v = fy - j0, o = j0 * W + i0;
      const mix = A => (A[o] * (1 - u) + A[o + 1] * u) * (1 - v) + (A[o + W] * (1 - u) + A[o + W + 1] * u) * v;
      const wx = X0 + i / K, wy = Y0 + j / K;
      const blot = noise(wx / 90, wy / 90, 1) * 0.6 + noise(wx / 23, wy / 23, 2) * 0.4, grain = hash(wx * K, wy * K, 3);
      const h = mix(e) + (blot - 0.5) * 120, s = mix(sh);   // (the edge of a wash wanders a little)
      let col = WASH[0][1];
      for (let q = 1; q < WASH.length; q++) { const t = step(WASH[q][0] - 35, WASH[q][0] + 35, h); if (t) col = col.map((a, d) => a + (WASH[q][1][d] - a) * t); }
      const dark = 0.30 * step(0.12, 0.19, -s) + 0.26 * step(0.36, 0.44, -s), lit = 0.45 * step(0.16, 0.24, s);
      const tone = 1 + (blot - 0.5) * 0.13 + (grain - 0.5) * 0.045;
      const p = 4 * (j * M + i), deep = step(-0.5, -2, e[o]);   // (the sea floor: where the map's own water is hidden, hideMapWater)
      for (let d = 0; d < 3; d++) { let a = col[d]; a += (LIGHT[d] - a) * lit; a += (SHADE[d] - a) * dark; a *= tone; px[p + d] = a + (SEA_RGB[d] - a) * deep; }
      px[p + 3] = 255;
    }
    c.putImageData(im, 0, 0);
    c.scale(K, K); c.translate(-PAD, -PAD); c.lineCap = "round"; c.lineJoin = "round"; c.strokeStyle = INK;
    // Pen strokes down the slope, closer and heavier in the shade
    const cells = (size, seed, f) => {
      const a0 = Math.floor((X0 - 20) / size), a1 = Math.ceil((X0 + N + 20) / size), b0 = Math.floor((Y0 - 20) / size), b1 = Math.ceil((Y0 + N + 20) / size);
      for (let b = b0; b <= b1; b++) for (let a = a0; a <= a1; a++) {
        const i = (a + 0.15 + 0.7 * hash(a, b, seed)) * size - X0 + PAD, j = (b + 0.15 + 0.7 * hash(a, b, seed + 1)) * size - Y0 + PAD;
        if (i > PAD - 20 && j > PAD - 20 && i < PAD + N + 20 && j < PAD + N + 20) f(i, j, a, b);
      }
    };
    cells(5, 10, (i, j, a, b) => {
      const o = Math.round(j) * W + Math.round(i), g = Math.hypot(gx[o], gy[o]), s = sh[o];
      if (e[o] <= 1 || g < 0.24 || s > 0.1 && hash(a, b, 12) < 0.72) return;
      const l = 2.6 + 4 * Math.min(1, g), dx = -gx[o] / g, dy = -gy[o] / g, bend = (hash(a, b, 13) - 0.5) * 1.6;
      c.globalAlpha = s < 0 ? 0.28 + 0.4 * Math.min(1, -s * 1.5) : 0.26; c.lineWidth = s < -0.2 ? 0.75 : 0.5;
      c.beginPath(); c.moveTo(i, j); c.quadraticCurveTo(i + dx * l / 2 - dy * bend, j + dy * l / 2 + dx * bend, i + dx * l, j + dy * l); c.stroke();
    });
    // Rows of hills, as the Tabula draws its mountains, where the land rises enough within the hill's own width
    if (z <= 9) cells(15, 20, (i, j, a, b) => {
      let lo = Infinity, hi = -Infinity; const ci = Math.round(i), cj = Math.round(j);
      for (let v = -8; v <= 8; v += 4) for (let u = -8; u <= 8; u += 4) { const h = Math.max(0, e[(cj + v) * W + ci + u]); lo = Math.min(lo, h); hi = Math.max(hi, h); }
      const rise = (hi - lo) / (22 * mpp ** 0.45), top = e[cj * W + ci];
      if (rise < 0.42 || top < 150 || top < lo + 0.42 * (hi - lo)) return;
      const r = 4 + 3.2 * Math.min(1, rise), h = r * (0.9 + 0.35 * hash(a, b, 22)), lean = (hash(a, b, 23) - 0.5) * r * 0.5;
      c.globalAlpha = 0.92; c.fillStyle = ["#c08a58", "#b5744c", "#cda066"][Math.floor(hash(a, b, 24) * 3)];
      const hump = () => { c.beginPath(); c.moveTo(i - r, j); c.bezierCurveTo(i - r * 0.8, j - h * 0.9, i - r * 0.35 + lean, j - h * 1.15, i + lean, j - h); c.bezierCurveTo(i + r * 0.5 + lean, j - h * 0.95, i + r * 0.8, j - h * 0.5, i + r, j); };
      hump(); c.fill();
      c.globalAlpha = 0.35; c.fillStyle = "#6f3d26"; c.beginPath(); c.moveTo(i + lean, j - h); c.bezierCurveTo(i + r * 0.5 + lean, j - h * 0.95, i + r * 0.8, j - h * 0.5, i + r, j); c.quadraticCurveTo(i + r * 0.35, j - h * 0.25, i + lean, j - h); c.fill();
      c.globalAlpha = 0.85; c.lineWidth = 0.7; hump(); c.stroke();
    });
    return createImageBitmap(cv);
  }
  maplibregl.addProtocol("tabula", async (params, abort) => {
    const [z, x, y] = params.url.match(/(\d+)\/(\d+)\/(\d+)$/).slice(1).map(Number);
    const data = await paint(z, x, y);
    if (abort.signal.aborted) throw new DOMException("aborted", "AbortError");
    return { data };
  });

  // --- The lettering: MapLibre takes its glyphs as distance fields from a font server; those of the font kept here
  // (fonts/almendra, OFL) are made in the browser, in the same format (24 px, a margin of 3, 256 to a file) ---
  const face = new FontFace("Almendra", "url(fonts/almendra/Almendra-Regular.ttf)");
  let faceReady = null;
  const loadFace = () => face.load().then(f => document.fonts.add(f)).catch(e => console.warn("Almendra not loaded", e));
  function edt(f, w, h) {                               // squared distance to the nearest 0 of f, rows then columns
    const line = (o, d, n) => {
      const g = new Float64Array(n), v = new Int32Array(n), t = new Float64Array(n + 1); for (let q = 0; q < n; q++) g[q] = f[o + q * d];
      let q0 = 0; v[0] = 0; t[0] = -1e20; t[1] = 1e20;
      for (let q = 1; q < n; q++) { let s; do { const r = v[q0]; s = (g[q] - g[r] + q * q - r * r) / (q - r) / 2; } while (s <= t[q0] && --q0 > -1); q0++; v[q0] = q; t[q0] = s; t[q0 + 1] = 1e20; }
      for (let q = 0, r = 0; q < n; q++) { while (t[r + 1] < q) r++; f[o + q * d] = g[v[r]] + (q - v[r]) ** 2; }
    };
    for (let i = 0; i < w; i++) line(i, w, h);
    for (let j = 0; j < h; j++) line(j * w, 1, w);
  }
  function glyphFile(range) {
    const [from, to] = range.split("-").map(Number), B = 3, cv = new OffscreenCanvas(64, 64), c = cv.getContext("2d", { willReadFrequently: true });
    c.font = "24px Almendra, Georgia, serif"; c.textBaseline = "alphabetic";
    const varint = (o, n) => { n >>>= 0; while (n > 127) { o.push(n & 127 | 128); n >>>= 7; } o.push(n); };
    const num = (o, f, n) => { varint(o, f << 3); varint(o, n); }, bytes = (o, f, b) => { varint(o, f << 3 | 2); varint(o, b.length); for (const q of b) o.push(q); };
    const zz = n => n << 1 ^ n >> 31, str = s => [...new TextEncoder().encode(s)], stack = [];
    bytes(stack, 1, str("Almendra")); bytes(stack, 2, str(range));
    for (let id = from; id <= to; id++) {
      if (id < 32 || id >= 127 && id < 160) continue;
      const ch = String.fromCharCode(id), m = c.measureText(ch), g = [], adv = Math.round(m.width);
      const top = Math.ceil(m.actualBoundingBoxAscent), left = Math.floor(-m.actualBoundingBoxLeft);
      const w = Math.min(58, Math.max(0, Math.ceil(m.actualBoundingBoxRight) - left)), h = Math.min(58, Math.max(0, top + Math.ceil(m.actualBoundingBoxDescent)));
      num(g, 1, id);
      if (w && h) {
        const w2 = w + 2 * B, h2 = h + 2 * B, out = new Float64Array(w2 * h2), inn = new Float64Array(w2 * h2), sdf = new Uint8Array(w2 * h2);
        c.clearRect(0, 0, 64, 64); c.fillText(ch, B - left, B + top);
        const d = c.getImageData(0, 0, w2, h2).data;
        for (let q = 0; q < w2 * h2; q++) { const a = d[4 * q + 3] / 255, s = 0.5 - a; out[q] = a === 1 ? 0 : a === 0 ? 1e20 : Math.max(0, s) ** 2; inn[q] = a === 1 ? 1e20 : a === 0 ? 0 : Math.max(0, -s) ** 2; }
        edt(out, w2, h2); edt(inn, w2, h2);
        for (let q = 0; q < sdf.length; q++) sdf[q] = Math.max(0, Math.min(255, Math.round(255 - 255 * ((Math.sqrt(out[q]) - Math.sqrt(inn[q])) / 8 + 0.25))));
        bytes(g, 2, sdf);
      }
      num(g, 3, w); num(g, 4, h); num(g, 5, zz(left)); num(g, 6, zz(top - 27)); num(g, 7, adv);
      bytes(stack, 3, g);
    }
    const file = []; bytes(file, 1, stack); return new Uint8Array(file).buffer;
  }
  maplibregl.addProtocol("tabglyph", async params => {
    await (faceReady ??= loadFace());
    return { data: glyphFile(params.url.match(/(\d+-\d+)/)[1]) };
  });
  // For the map's transformRequest: only this font's glyphs are taken from here.
  const request = (url, type) => type === "Glyphs" && url.includes("/Almendra/") ? { url: "tabglyph://" + url.match(/(\d+-\d+)\.pbf/)[1] } : undefined;

  // --- The other layers: layer → its properties in this mode ---
  const SKY = { "sky-color": "#dccb9d", "horizon-color": "#f4e9c9", "fog-color": "#efe1ba", "sky-horizon-blend": 0.7, "horizon-fog-blend": 0.6, "fog-ground-blend": 0.55, "atmosphere-blend": 0 };
  const CAT = { settlement: "#d9a441", military: "#b5452f", station: "#8a5f8f", religious: "#4f7391", monument: "#c9793a", villa: "#8f9a52", natural: "#5f8f7c", other: "#b9a98a" };
  const MAJOR = ["get", "major"], CHOSEN = ["boolean", ["feature-state", "selected"], false];
  const isMain = ["==", ["get", "type"], "Main Road"], halo = (w = 1.6) => ({ "text-halo-color": "#f3e7c4", "text-halo-width": w, "text-halo-blur": 0.4 });
  const LAYERS = {
    bg: { "background-color": SEA },
    "relief-sea": { visibility: "none" }, relief: { visibility: "none" }, hillshade: { visibility: "none" },
    water: { "fill-color": SEA, "fill-opacity": 1 },
    "water-edge": { "line-color": SEA_EDGE, "line-width": 1.4, "line-opacity": 0.9 },
    waterway: { "line-color": SEA }, "waterway-intermittent": { "line-color": SEA },
    "reservoirs-outline": { "line-color": "#8a6a48" },
    "palaeo-sea": { "fill-color": "#7fae97", "fill-opacity": 0.75 }, "palaeo-shore": { "line-color": SEA_EDGE }, "palaeo-prev": { "line-color": "#a8741c" }, "palaeo-extent": { "line-color": INK },
    bounds: { "line-color": "#6b4a86" },
    "roads-casing": { "line-color": "#f3e7c4" },
    roads: { "line-color": RED, "line-width": ["interpolate", ["linear"], ["zoom"], 5, ["case", isMain, 1.5, 0.8], 10, ["case", isMain, 3.2, 1.9]] },
    "roads-hyp": { "line-color": RED },
    miles: { "circle-color": "#f3e7c4", "circle-stroke-color": RED },
    // (small dots, under the signs; the chosen place has a ring)
    places: { "circle-color": ["match", ["get", "category"], ...Object.entries(CAT).flat(), "#b9a98a"],
      "circle-stroke-color": ["case", CHOSEN, RED, INK], "circle-stroke-width": ["case", CHOSEN, 3.5, 0.8],
      "circle-radius": ["interpolate", ["linear"], ["zoom"], 5, ["case", CHOSEN, 7, MAJOR, 1.8, 0.9], 8, ["case", CHOSEN, 8, 1.8], 12, ["case", CHOSEN, 10, 3], 14, ["case", CHOSEN, 12, 4]] },
    rus: { "circle-color": "#c9ae7c", "circle-stroke-color": INK, "circle-radius": ["interpolate", ["linear"], ["zoom"], 9, 1.2, 14, 4.5] },
    labels: { "text-field": ["case", MAJOR, "", ["get", "title"]], "text-font": FONT, "text-size": 14, "text-color": INK,   // (the principal cities: with their signs)
      ...halo() },
    "regions-label": { "text-font": FONT, ...halo(1.8) }, "text-anchors-label": halo(),
    "regions-fill": { "fill-color": "#9a4a5c" },
    "trip-casing": { "line-color": "#f3e7c4" }, "trip-line": { "line-color": "#27506e" }, "trip-later": { "line-color": "#27506e" },
  };
  // Look mode and trips: what lies on the terrain beyond the near ground
  const LOOK_LAYERS = {
    bg: { "background-color": PARCH },
    "relief-sea": { visibility: "none" }, relief: { visibility: "none" }, hillshade: { visibility: "none" },
    water: { "fill-color": SEA, "fill-opacity": 1 }, "water-edge": { "line-color": SEA_EDGE, "line-opacity": 0.9 },
    waterway: { "line-color": SEA }, "waterway-intermittent": { "line-color": SEA }, "reservoirs-outline": { "line-color": "#8a6a48" },
    "palaeo-sea": { "fill-color": SEA }, "palaeo-shore": { "line-color": SEA_EDGE }, bounds: { "line-color": "#6b4a86" },
    roads: { "line-color": RED }, "roads-hyp": { "line-color": RED },
  };
  const LOOK_SKY_TAB = { "sky-color": "#dac895", "horizon-color": "#f6ecce", "fog-color": "#efe1ba", "sky-horizon-blend": 0.8, "horizon-fog-blend": 0.7, "fog-ground-blend": 0.4, "atmosphere-blend": 0 };
  // On trips the page is tinted by the hour (#dusk: the last of skyAt's four colours, white by day), this sky with it;
  // it only leans towards the real sky's colours as the sun goes down.
  const byHour = ([sky, horizon, fog, tint]) => {
    const k = 0.6 * (1 - Math.min(...rgb(tint)) / 255), m = (p, c) => mixHex(LOOK_SKY_TAB[p], c, k);
    return [m("sky-color", sky), m("horizon-color", horizon), m("fog-color", fog), tint];
  };

  // --- three.js: the shared switch, the materials, the shaders' parts ---
  const u = { value: 0 };
  const MODEL = { wall: "#ead298", wall2: "#dfbd7c", roof: "#b9412a", roof2: "#5d8090", stone: "#dcc08a", dark: "#8f683e", marble: "#f3e6c0", ground: "#dcc48c",
    green: "#86a582", sand: "#ecd9a4", pave: "#e8d3a0", stele: "#cdae74", void: "#4a2f1c", wood: "#7c4c2c" };
  // A MeshStandardMaterial that turns to flat tones of colour c; with lines, the edges of its faces (their uv from 0
  // to 1) are drawn in ink, a pen's width on the screen. The normals are the frame's own (x east, y up, z south).
  function material(m, c, lines = true) {
    m.defines = { ...m.defines, USE_UV: "", ...(lines ? { TAB_LINES: "" } : {}) };
    const col = { value: null };
    m.onBeforeCompile = s => {
      s.uniforms.uTab = u; s.uniforms.uTabCol = col; col.value = new THREE.Color(c);
      s.fragmentShader = ("uniform float uTab; uniform vec3 uTabCol;\n" + s.fragmentShader)
        .replace("vec4 diffuseColor = vec4( diffuse, opacity );", "vec4 diffuseColor = vec4( mix( diffuse, uTabCol, uTab ), opacity );")
        .replace("#include <opaque_fragment>", `
          if (uTab > 0.5) {
            float d = dot(normalize(vNormal), normalize(vec3(-0.6, 0.65, 0.45)));
            outgoingLight = diffuseColor.rgb * (0.5 + 0.28 * smoothstep(-0.05, 0.02, d) + 0.24 * smoothstep(0.5, 0.57, d));
            #ifdef TAB_LINES
              vec2 w = fwidth(vUv) + 1e-6, q = min(vUv, 1.0 - vUv);
              if (q.x > -0.01 && q.y > -0.01) {
                float l = 1.0 - smoothstep(0.8, 1.9, min(q.x / w.x, q.y / w.y));
                outgoingLight = mix(outgoingLight, vec3(0.045, 0.02, 0.008), l * 0.9 * (1.0 - smoothstep(0.06, 0.3, max(w.x, w.y))));
              }
            #endif
          }
          #include <opaque_fragment>`);
    };
    return m;
  }
  const v3 = h => `vec3(${rgb(h).map(v => (v / 255).toFixed(4)).join(", ")})`;
  // Needs vnoise and nhash (NEAR_GLSL). Colours here are as on the screen; tabOut makes them linear for three.js.
  const GLSL = `
    uniform float uTab;
    vec3 tabOut(vec3 c) { return pow(c, vec3(2.2)); }
    // Pen waves: broken wavy lines in rows, drifting slowly; they fade where they would be finer than a pixel.
    vec3 tabWater(vec2 p, float t) {
      vec3 c = ${v3(SEA)} * (0.97 + 0.06 * vnoise(p, 64.0));
      float fp = length(fwidth(p));
      for (int i = 0; i < 2; i++) {
        float S = i == 0 ? 4.0 : 32.0; vec2 q = (i == 0 ? p : p + 7.0) / S;
        float y = q.y + 0.16 * sin(q.x * 3.0 + t * 0.5), r = floor(y), d = abs(y - r - 0.5) * S;
        float dash = smoothstep(0.52, 0.6, vnoise(vec2(p.x + t * 0.3, r * S + 3.0), S * 2.0));
        float wd = S * 0.014;
        c = mix(c, ${v3(SEA_EDGE)}, 0.6 * dash * (1.0 - smoothstep(wd, wd + fp + 0.01, d)) * (1.0 - smoothstep(S * 0.06, S * 0.25, fp)) * (i == 0 ? 1.0 : smoothstep(0.08, 0.4, fp)));
      }
      return c;
    }
    // The ground: the washes and the two tones of the painted tiles (paint), which it meets at its edge, with finer strokes.
    vec3 tabGround(vec2 p, float h, vec2 grad) {
      float blot = 0.6 * vnoise(p, 512.0) + 0.4 * vnoise(p, 128.0), hh = h + (blot - 0.5) * 120.0;
      vec3 c = ${v3(PARCH)};
      c = mix(c, ${v3("#e4cb93")}, smoothstep(265.0, 335.0, hh)); c = mix(c, ${v3("#d8b077")}, smoothstep(765.0, 835.0, hh)); c = mix(c, ${v3("#c99767")}, smoothstep(1465.0, 1535.0, hh));
      vec2 g = grad * 2.1; float gl = length(g), s = (g.x + g.y) * 0.707 / sqrt(1.0 + gl * gl);
      c = mix(c, ${v3("#f8eecd")}, 0.45 * smoothstep(0.16, 0.24, s));
      c = mix(c, ${v3("#9a5f3c")}, 0.30 * smoothstep(0.12, 0.19, -s) + 0.26 * smoothstep(0.36, 0.44, -s));
      c *= 1.0 + (blot - 0.5) * 0.13 + (vnoise(p, 2.0) - 0.5) * 0.05 + (vnoise(p, 16.0) - 0.5) * 0.05;
      // strokes down the slope, in two sizes
      float fp = length(fwidth(p));
      if (gl > 0.12) {
        vec2 dir = g / gl;
        for (int k = 0; k < 2; k++) {
          float S = k == 0 ? 8.0 : 32.0, ink = 0.0; vec2 q = p / S, c0 = floor(q);
          for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
            vec2 cc = c0 + vec2(float(i), float(j)), hc = mod(cc, PER / S);
            float r = nhash(hc + 31.0); if (r > (s < 0.05 ? 0.9 : 0.25) * smoothstep(0.12, 0.45, gl)) continue;
            vec2 o = q - cc - vec2(0.2 + 0.6 * nhash(hc), 0.2 + 0.6 * nhash(hc + 9.0));
            float L = 0.28 + 0.25 * r, a = dot(o, dir), e = abs(o.x * dir.y - o.y * dir.x + 0.05 * sin(a * 7.0)) + max(0.0, abs(a) - L);
            ink = max(ink, 1.0 - smoothstep(0.009, 0.011 + fp / S, e));
          }
          c = mix(c, ${v3(INK)}, ink * (s < 0.0 ? 0.6 : 0.35) * (1.0 - smoothstep(S * 0.05, S * 0.2, fp)) * (k == 0 ? 1.0 : smoothstep(0.1, 0.35, fp)));   // (the long ones only from afar)
        }
      }
      return c;
    }`;
  // The Tabula's commonest sign: two towers with pointed roofs, and a lower house with its gate between them.
  function towers(g, s = 1) {
    for (const z of [-9, 9]) {
      part(g, "box", "wall", [9 * s, 17 * s, 9 * s], [0, 0, z * s]);
      part(g, "pyramid", "roof", [10.5 * s, 8 * s, 10.5 * s], [0, 17 * s, z * s]);
      for (const y of [5, 11]) for (const x of [-4.55, 4.55]) part(g, "box", "void", [0.15 * s, 2.6 * s, 1.5 * s], [x * s, y * s, z * s]);
    }
    part(g, "box", "wall2", [7 * s, 9 * s, 9 * s], [0, 0, 0]);
    part(g, "roof", "roof2", [9.2 * s, 4 * s, 8 * s], [0, 9 * s, 0], Math.PI / 2);
    for (const x of [-3.55, 3.55]) part(g, "box", "void", [0.15 * s, 5 * s, 3 * s], [x * s, 0, 0]);
    return 25 * s;
  }
  const BUILD = {
    village(g, rnd) {
      const t = new THREE.Group(); t.userData.own = true; g.add(t); const h = towers(t, 1.1);
      for (let k = 0, n = 5 + Math.floor(rnd() * 4); k < n; k++) { const a = (k + 0.3 * rnd()) / n * Math.PI * 2, r = 34 + 20 * rnd(), w = 8 + 5 * rnd(); house(g, r * Math.cos(a), r * Math.sin(a), w, w * 0.7, 4 + 2 * rnd(), rnd() * 3, rnd() < 0.3 ? "wall2" : "wall", true); }
      return { h, r: 0 };
    },
    station(g) { return { h: towers(g), r: 16 }; },
  };

  // --- The signs of the map: a small drawing for each kind of place, standing on its point ---
  // The pair of towers, the walled town and the square baths follow the Tabula's own signs; the other kinds have none
  // there and are drawn in the same hand. Kinds as the site models' (modelKind), whatever the precision of the place.
  const C = { wall: "#ecd59c", shade: "#cda468", red: "#b9412a", blue: "#5d8090", ink: INK, green: "#86a582", sea: SEA };
  const sign = p => {
    const t = p.types || "", by = list => list.find(([re]) => re.test(t))?.[1];
    switch (p.category) {
      case "settlement": return p.major ? "city" : "town";
      case "military": return "fort";
      case "station": case "villa": return p.category;
      case "religious": return by(RELIGIOUS_KINDS) ?? "";
      case "monument": return by(MONUMENT_KINDS) ?? "";
      case "natural": return /mountain/.test(t) ? "mountain" : /spring/.test(t) ? "spring" : "";
    }
    return "";
  };
  const SW = 40, SH = 34, SB = SH - 2;                   // a drawing's size (px at icon-size 1); its foot line
  function pen(c) {
    const P = {
      poly(f, ...q) { c.beginPath(); for (let i = 0; i < q.length; i += 2) c.lineTo(q[i], q[i + 1]); c.closePath(); if (f) { c.fillStyle = f; c.fill(); } c.stroke(); },
      box(x, y, w, h, f = C.wall) { P.poly(f, x, y, x + w, y, x + w, y - h, x, y - h); },            // y: its foot
      door(x, y, w, h) { c.fillStyle = C.ink; c.beginPath(); c.moveTo(x - w / 2, y); c.lineTo(x - w / 2, y - h + w / 2); c.arc(x, y - h + w / 2, w / 2, Math.PI, 0); c.lineTo(x + w / 2, y); c.fill(); },
      tower(x, y, w, h, roof = C.red) { P.box(x - w / 2, y, w, h); c.fillStyle = C.shade; c.fillRect(x + w * 0.16, y - h + 0.5, w * 0.34 - 0.5, h - 1); P.poly(roof, x - w / 2 - 1.2, y - h, x + w / 2 + 1.2, y - h, x, y - h - w * 0.95); c.fillStyle = C.ink; c.fillRect(x - w * 0.16, y - h * 0.72, w * 0.22, h * 0.2); },
      house(x, y, w, h, roof = C.red) {                                                                // gable to the left, long side to the right
        const g = w * 0.36, r = h * 0.62; P.poly(C.wall, x, y, x, y - h, x + g / 2, y - h - r, x + g, y - h, x + g, y); P.poly(C.shade, x + g, y, x + g, y - h, x + w, y - h, x + w, y);
        P.poly(roof, x + g / 2, y - h - r, x + g + 0.8, y - h + 0.6, x + w + 1, y - h + 0.6, x + w - g / 2, y - h - r);
      },
      oval(x, y, a, b, f) { c.beginPath(); c.ellipse(x, y, a, b, 0, 0, 7); if (f) { c.fillStyle = f; c.fill(); } c.stroke(); },
      arches(x, y, w, h, n) { P.box(x, y, w, h); for (let i = 0; i < n; i++) P.door(x + w * (i + 0.5) / n, y, w / n * 0.6, h * 0.72); },
    };
    return P;
  }
  const m = SW / 2;
  const DRAW = {
    city(P, c) {                                          // a ring of walls with its towers, roofs within
      P.oval(m, SB - 11, 17, 8, "#e6cf98");
      P.tower(m - 7, SB - 14, 5, 6, C.blue); P.tower(m + 7, SB - 14, 5, 6, C.blue); P.house(m - 8, SB - 8, 16, 5);
      c.beginPath(); c.moveTo(m - 17, SB - 12); c.lineTo(m - 17, SB - 6); c.quadraticCurveTo(m, SB + 5, m + 17, SB - 6); c.lineTo(m + 17, SB - 12); c.quadraticCurveTo(m, SB - 2, m - 17, SB - 12); c.fillStyle = C.wall; c.fill(); c.stroke();
      P.door(m, SB - 0.6, 4, 5); for (const [x, y] of [[-16, -5], [-7.5, -1], [7.5, -1], [16, -5]]) P.tower(m + x, SB + y, 5, 9);
    },
    town(P) { P.box(m - 5, SB, 10, 8, C.shade); P.poly(C.blue, m - 5, SB - 8, m + 5, SB - 8, m + 3, SB - 12, m - 3, SB - 12); P.door(m, SB, 3.4, 5); P.tower(m - 8, SB, 8, 15); P.tower(m + 8, SB, 8, 15); },
    fort(P) { P.box(m - 13, SB, 26, 9); for (let i = 0; i < 5; i++) P.box(m - 8.5 + i * 4, SB - 9, 2, 2.4); P.door(m, SB, 4.4, 6.5); for (const s of [-1, 1]) { P.box(m + s * 12 - 3.5, SB, 7, 14, C.shade); for (const q of [-2.5, 0, 2.5]) P.box(m + s * 12 + q - 0.9, SB - 14, 1.8, 2.4); } },
    station(P) { P.house(m - 11, SB, 22, 8); P.door(m - 7, SB, 3, 5); },
    villa(P) { P.house(m - 13, SB, 19, 7); P.tower(m + 9, SB, 7, 12, C.blue); },
    temple(P, c) { P.box(m - 13, SB, 26, 3, C.shade); P.box(m - 11, SB - 3, 22, 10, C.wall); c.fillStyle = C.ink; for (let i = 0; i < 4; i++) c.fillRect(m - 7.6 + i * 4.4, SB - 12.4, 2, 9); P.poly(C.red, m - 13.5, SB - 13, m + 13.5, SB - 13, m, SB - 21); },
    church(P, c) { P.house(m - 11, SB, 23, 9); P.door(m - 7, SB, 3, 5); c.beginPath(); c.moveTo(m - 6.9, SB - 15); c.lineTo(m - 6.9, SB - 22); c.moveTo(m - 9.4, SB - 19.5); c.lineTo(m - 4.4, SB - 19.5); c.stroke(); },
    tomb(P) { P.box(m - 7, SB, 14, 3, C.shade); P.box(m - 5, SB - 3, 10, 10); P.door(m, SB - 3, 3.4, 6); P.poly(C.blue, m - 6.5, SB - 13, m + 6.5, SB - 13, m, SB - 24); },
    cemetery(P) { for (const [x, h] of [[-9, 9], [0, 12], [9, 8]]) { P.box(m + x - 3, SB, 6, h); P.poly(C.shade, m + x - 3.6, SB - h, m + x + 3.6, SB - h, m + x, SB - h - 3.4); } },
    amphitheatre(P) { P.arches(m - 15, SB, 30, 11, 6); P.oval(m, SB - 12, 15, 5.5, C.shade); P.oval(m, SB - 11.6, 8, 2.6, "#f3e6c0"); },
    theatre(P, c) { c.beginPath(); c.arc(m, SB - 3, 14, Math.PI, 0); c.closePath(); c.fillStyle = C.wall; c.fill(); c.stroke(); for (const r of [10, 6]) { c.beginPath(); c.arc(m, SB - 3, r, Math.PI, 0); c.stroke(); } P.box(m - 15, SB, 30, 4, C.red); },
    circus(P) { P.arches(m - 17, SB, 34, 7, 8); P.oval(m, SB - 8, 17, 4.6, C.shade); P.oval(m, SB - 7.8, 12, 2.3, "#f3e6c0"); },
    arch(P) { P.box(m - 9, SB, 18, 17); P.door(m, SB, 7.6, 12); P.box(m - 10.5, SB - 17, 21, 3.6, C.red); },
    bridge(P, c) { c.fillStyle = C.sea; c.fillRect(m - 17, SB - 3, 34, 3); P.poly(C.wall, m - 18, SB, m - 18, SB - 7, m, SB - 13, m + 18, SB - 7, m + 18, SB); c.fillStyle = C.sea; for (const [x, w] of [[-10.5, 7], [0, 9], [10.5, 7]]) { c.beginPath(); c.arc(m + x, SB, w / 2 + 0.6, Math.PI, 0); c.closePath(); c.fill(); c.stroke(); } },
    aqueduct(P) { P.arches(m - 17, SB, 34, 10, 4); P.arches(m - 17, SB - 10, 34, 6, 8); P.box(m - 18, SB - 16, 36, 2, C.sea); },
    forum(P, c) { P.poly("#f3e6c0", m - 15, SB, m - 9, SB - 9, m + 15, SB - 9, m + 9, SB); P.house(m - 8, SB - 9, 20, 6); c.fillStyle = C.ink; for (let i = 0; i < 5; i++) c.fillRect(m - 12 + i * 5, SB - 5, 1.3, 4); },
    bath(P) {                                             // the square building round its basin
      P.poly(C.wall, m - 16, SB, m - 16, SB - 8, m + 16, SB - 8, m + 16, SB); P.poly(C.red, m - 17, SB - 8, m - 11, SB - 18, m + 11, SB - 18, m + 17, SB - 8); P.poly(C.sea, m - 9, SB - 10.5, m - 6, SB - 15.5, m + 6, SB - 15.5, m + 9, SB - 10.5);
      for (const x of [-10, 0, 10]) P.door(m + x, SB, 3.6, 5.4);
    },
    mountain(P, c) { for (const [x, w, h, f] of [[-8, 9, 13, "#c08a58"], [8, 9, 11, "#cda066"], [0, 10, 18, "#b5744c"]]) { c.beginPath(); c.moveTo(m + x - w, SB); c.bezierCurveTo(m + x - w * 0.7, SB - h, m + x - w * 0.2, SB - h * 1.25, m + x + w * 0.2, SB - h); c.quadraticCurveTo(m + x + w * 0.8, SB - h * 0.7, m + x + w, SB); c.closePath(); c.fillStyle = f; c.fill(); c.stroke(); } },
    spring(P, c) { P.oval(m, SB - 4, 11, 4, C.sea); c.strokeStyle = SEA_EDGE; c.beginPath(); for (const x of [-4, 0, 4]) { c.moveTo(m + x, SB - 4); c.quadraticCurveTo(m + x * 2.2, SB - 18 + Math.abs(x), m + x * 2.6, SB - 9); } c.stroke(); },
  };
  DRAW.cistern = DRAW.bath;
  function signImage(k, R = 3) {
    const cv = new OffscreenCanvas(SW * R, SH * R), c = cv.getContext("2d", { willReadFrequently: true });
    c.scale(R, R); c.lineWidth = 1.1; c.lineJoin = c.lineCap = "round"; c.strokeStyle = INK;
    DRAW[k](pen(c), c);
    return c.getImageData(0, 0, SW * R, SH * R);
  }
  // Signs over the points; where there is no room for one, its point stays as a small dot (the "places" circles).
  let filter = null;
  function signs(on) {
    if (!on) { if (map.getLayer("tab-signs")) map.setLayoutProperty("tab-signs", "visibility", "none"); return; }
    if (!map.getLayer("tab-signs")) {
      for (const k of Object.keys(DRAW)) map.addImage("tab-" + k, signImage(k), { pixelRatio: 3 });
      const big = (a, b) => ["case", MAJOR, a, b];
      map.addLayer({ id: "tab-signs", type: "symbol", source: "places",
        layout: { "icon-image": ["concat", "tab-", ["get", "sign"]], "icon-anchor": "bottom", "icon-offset": [0, 3], "icon-padding": 0,
          "icon-size": ["interpolate", ["linear"], ["zoom"], 5, big(0.55, 0.3), 8, big(0.8, 0.42), 11, big(1.15, 0.75), 14, big(1.5, 1.05)],
          "symbol-sort-key": ["case", MAJOR, 0, ["==", ["get", "category"], "settlement"], 1, 2],
          // The principal cities' names go with their signs, before the lesser places take the room (the "labels" layer names the rest)
          "text-field": ["case", MAJOR, ["get", "title"], ""], "text-font": FONT, "text-size": ["interpolate", ["linear"], ["zoom"], 5, 15, 9, 18], "text-max-width": 10,
          "text-variable-anchor": ["top", "left", "right"], "text-radial-offset": 0.8, "text-optional": true, "icon-optional": false },
        paint: { "text-color": RED, ...halo() } }, "text-anchors-label");
    }
    map.setLayoutProperty("tab-signs", "visibility", "visible"); setFilter(filter);
  }
  const setFilter = f => { filter = f; if (f && map.getLayer("tab-signs")) map.setFilter("tab-signs", ["all", f, ["!=", ["coalesce", ["get", "sign"], ""], ""], ["any", MAJOR, [">=", ["zoom"], 7]]]); };

  // A kind's drawing for the legend (a data URL), by category
  const LEGEND = { settlement: "town", military: "fort", station: "station", religious: "temple", monument: "amphitheatre", villa: "villa", natural: "mountain" }, drawn = {};
  const legend = k => LEGEND[k] && (drawn[k] ??= (() => { const im = signImage(LEGEND[k]), cv = document.createElement("canvas"); cv.width = im.width; cv.height = im.height; cv.getContext("2d").putImageData(im, 0, 0); return cv.toDataURL(); })());

  const LAYOUT = new Set(["visibility", "text-field", "text-font", "text-size"]);
  let wanted = false, kept = null;
  const put = (l, p, v) => LAYOUT.has(p) ? map.setLayoutProperty(l, p, v) : map.setPaintProperty(l, p, v);
  const css = document.createElement("style"); document.head.append(css);
  css.textContent = `body.tabula #tags .tag { color: ${INK}; background: rgba(246,236,206,.9); border-color: rgba(74,47,28,.55); font-family: Almendra, Georgia, serif; font-size: 14px; line-height: 15px; }
    body.tabula #tags .tag.major { color: ${RED}; font-size: 16px; } body.tabula #tags .tag.far { font-size: 12.5px; } body.tabula #tags .tag small { color: #80603f; font: 10.5px system-ui, sans-serif; }
    body.tabula #tags .tag .more { background: rgba(74,47,28,.14); color: ${RED}; } body.tabula #tags line { stroke: rgba(74,47,28,.8); } body.tabula #tags line.hid { stroke: rgba(74,47,28,.45); } body.tabula #tags circle { stroke: ${INK}; }`;
  function apply(layers = LAYERS, sky = SKY) {
    if (kept) return;
    if (!map.getSource("tabula")) {
      map.addSource("tabula", { type: "raster", tiles: ["tabula://{z}/{x}/{y}"], tileSize: 256, maxzoom: 14 });
      map.addLayer({ id: "tabula", type: "raster", source: "tabula", paint: { "raster-fade-duration": 0 } }, "water");
    }
    map.setLayoutProperty("tabula", "visibility", "visible");
    kept = { sky: map.getStyle().sky, props: [] };
    for (const [l, ps] of Object.entries(layers)) if (map.getLayer(l)) for (const [p, v] of Object.entries(ps)) {
      kept.props.push([l, p, LAYOUT.has(p) ? map.getLayoutProperty(l, p) : map.getPaintProperty(l, p)]); put(l, p, v);
    }
    map.setSky(sky); map.setLayerZoomRange("water-edge", 4, 24);
    signs(layers === LAYERS);
    highlightRegion(regionSel);
  }
  // The inset map of look mode, in the same colours while the mode is on
  const MINI = { bg: ["background-color", "#cdb487", PARCH], water: ["fill-color", "#3f7895", SEA], "palaeo-sea": ["fill-color", "#3f7895", SEA], roads: ["line-color", "#7a5c3f", RED], route: ["line-color", "#ff8a4c", "#27506e"] };
  const inset = m => { for (const [l, [p, a, b]] of Object.entries(MINI)) if (m?.getLayer(l)) m.setPaintProperty(l, p, u.value ? b : a); };
  function restore() {
    if (!kept) return;
    const { sky, props } = kept; kept = null; signs(false);
    for (const [l, p, v] of props) put(l, p, v ?? undefined);
    map.setSky(sky); map.setLayerZoomRange("water-edge", 10, 24);
    map.setLayoutProperty("tabula", "visibility", "none");
    highlightRegion(regionSel);
  }
  return {
    request,
    get active() { return !!kept; },
    categories: CAT,                                   // the colours of the kinds of places, for the legend
    regionColors: ["#b5301c", "#6a3b52"],             // the chosen region's name, the others
    set(on) { wanted = on; if (look) on ? this.lookOn() : this.lookOff(); else on ? apply() : restore(); },
    suspend: restore,                                  // look mode begins: the map as it was, then
    lookOn() {
      if (!wanted) return;
      apply(LOOK_LAYERS, LOOK_SKY_TAB); u.value = 1; inset(minimap); document.body.classList.add("tabula");
      faceReady ??= loadFace();
    },
    lookOff() { if (u.value) { u.value = 0; inset(minimap); document.body.classList.remove("tabula"); restore(); } },
    resume() { if (wanted) apply(); },                 // … and is over
    inset, sign, setFilter, signImage, legend, signKinds: Object.keys(DRAW),
    get look() { return !!u.value; },
    lookSky: LOOK_SKY_TAB, byHour, u, hex: v3, GLSL, material, models: MODEL, build: BUILD,
  };
})();
