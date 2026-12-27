// Run inside web/model.html by scripts/laberii_full.mjs: what the viewer shows by day (roofs on, curtains drawn
// aside, doors shut unless --doors open), made into plain glTF. The walls' painting is the viewer's own shader drawn
// into pictures; the floors get texture coordinates; the garden's instanced leaves become ordinary meshes; room 21's
// water and the fountain's, shaders, become plain transparent sheets. Left out: lamps (the night's), sky, ground, wind, the jet.
import * as THREE from "three";
import { GLTFExporter } from "three/addons/exporters/GLTFExporter.js";
import { mergeGeometries, mergeVertices } from "three/addons/utils/BufferGeometryUtils.js";

const { scene, renderer, root, parts, extras: X, leaves, fileOf } = window.viewer, { doors, px: PX, glow, versions } = window.FULL, FLOOR = X.assumed.floor;
scene.updateMatrixWorld(true);
const full = new THREE.Scene(); full.name = "House of the Laberii, Uthina";
full.userData = { origin_lonlat: X.origin_lonlat, axes: "metres; x east, y up, z south", source: X.source, assumed: X.assumed };
// (extras: how far each part is known, and which leaf or curtain it is; the viewer's own notes left out)
const notes = o => Object.fromEntries(["basis", "door", "curtain"].filter(k => o.userData[k] != null).map(k => [k, o.userData[k]]));
const std = (o, name) => Object.assign(new THREE.MeshStandardMaterial(o), { name });
const jpeg = t => { t.userData.mimeType = "image/jpeg"; return t; };

// 1. The walls. Each flat stretch of wall gets its own rectangle on a sheet, PX pixels to the metre (less where
// nothing fine is painted); the viewer's wall shader then draws each at that place.
const SHEET = 4096, GAP = 4, WALLS = ["walls", "walls_conjectured", "lintels", "piers", "row_walls", "step_walls"];
const wallMeshes = []; for (const k of WALLS) parts[k]?.traverse(o => { if (o.isMesh && o.geometry.attributes.aRun) wallMeshes.push([k, o]); });
const charts = [];
for (const [part, m] of wallMeshes) {
  const g = m.geometry.toNonIndexed().applyMatrix4(m.matrixWorld), P = g.attributes.position, R = g.attributes.aRun, Q = g.attributes.aRoom, n = P.count / 3;
  const v = [0, 1, 2].map(() => new THREE.Vector3()), up = [], of = new Map(), find = i => { while (up[i] !== i) i = up[i] = up[up[i]]; return i; }, N = [];
  for (let t = 0; t < n; t++) {
    up[t] = t; v.forEach((a, k) => a.fromBufferAttribute(P, 3 * t + k));
    const nn = v[1].clone().sub(v[0]).cross(v[2].clone().sub(v[0])); N[t] = nn.lengthSq() < 1e-12 ? null : nn.normalize();
    if (!N[t]) continue;
    const face = [...N[t].toArray().map(a => Math.round(a * 50)), Math.round(N[t].dot(v[0]) * 200), Math.round(Q.getX(3 * t)), Math.round(Q.getY(3 * t)) & 8].join();
    for (const a of v) { const key = face + "|" + a.toArray().map(b => Math.round(b * 500)).join(); if (of.has(key)) up[find(t)] = find(of.get(key)); else of.set(key, t); }
  }
  const groups = new Map(); for (let t = 0; t < n; t++) if (N[t]) { const r = find(t); groups.has(r) ? groups.get(r).push(t) : groups.set(r, [t]); }
  for (const T of groups.values()) {
    const nn = N[T[0]], level = Math.abs(nn.y) > 0.7, U = level ? new THREE.Vector3(1, 0, 0) : new THREE.Vector3(nn.z, 0, -nn.x).normalize(), W = level ? new THREE.Vector3(0, 0, 1) : new THREE.Vector3(0, 1, 0);
    const pt = new THREE.Vector3(), uv = T.flatMap(t => [0, 1, 2].map(k => { pt.fromBufferAttribute(P, 3 * t + k); return [pt.dot(U), pt.dot(W)]; }));
    const lo = [0, 1].map(k => Math.min(...uv.map(a => a[k]))), hi = [0, 1].map(k => Math.max(...uv.map(a => a[k])));
    const room = Math.round(Q.getX(3 * T[0])), plain = Math.round(Q.getY(3 * T[0])) & 8;
    const px = Math.min((SHEET - 2 * GAP - 2) / (hi[0] - lo[0]), plain || level ? 8 : room === 0 || room === 255 ? PX / 2 : PX);
    charts.push({ part, g, T, uv, lo, px, w: Math.ceil((hi[0] - lo[0]) * px) + 1 + 2 * GAP, h: Math.ceil((hi[1] - lo[1]) * px) + 1 + 2 * GAP });
  }
}
charts.sort((a, b) => b.h - a.h || b.w - a.w);
const sheets = [];
for (const c of charts) {
  let put = null;
  for (const s of sheets) {
    put = s.rows.find(r => r.h >= c.h && r.x + c.w <= SHEET);
    if (!put && s.y + c.h <= SHEET) { put = { x: 0, y: s.y, h: c.h }; s.y += c.h; s.rows.push(put); }
    if (put) { c.s = s; break; }
  }
  if (!put) { put = { x: 0, y: 0, h: c.h }; c.s = { y: c.h, rows: [put], charts: [] }; sheets.push(c.s); }
  c.x = put.x; c.y = put.y; put.x += c.w; c.s.charts.push(c);
}
const wallMat = wallMeshes[0][1].userData.mat, bake = new THREE.MeshBasicMaterial({ color: wallMat.color, side: THREE.DoubleSide, fog: false, toneMapped: false });
bake.onBeforeCompile = sh => {
  wallMat.onBeforeCompile(sh);
  sh.vertexShader = sh.vertexShader.replace("#include <common>", "#include <common>\nattribute vec2 aAt;").replace("#include <project_vertex>", "#include <project_vertex>\ngl_Position = vec4(aAt * 2.0 - 1.0, 0.0, 1.0);");
  sh.fragmentShader = sh.fragmentShader.replace("#include <colorspace_fragment>", "gl_FragColor = vec4(sRGBTransferOETF(vec4(clamp(gl_FragColor.rgb, 0.0, 1.0), 1.0)).rgb, 1.0);");
};
const cam = new THREE.OrthographicCamera(), clear = renderer.getClearColor(new THREE.Color()).clone(), clearA = renderer.getClearAlpha();
const wallParts = {};
sheets.forEach((s, si) => {
  const H = Math.min(SHEET, Math.ceil(s.y / 256) * 256), all = [];
  for (const c of s.charts) {
    const n = c.T.length * 3, o = { position: new Float32Array(n * 3), normal: new Float32Array(n * 3), aRun: new Float32Array(n * 2), aRoom: new Float32Array(n * 2), uv: new Float32Array(n * 2) };
    c.T.forEach((t, i) => { for (let k = 0; k < 3; k++) {
      const a = 3 * t + k, b = 3 * i + k;
      for (const [f, w] of [["position", 3], ["normal", 3], ["aRun", 2], ["aRoom", 2]]) for (let q = 0; q < w; q++) o[f][w * b + q] = c.g.attributes[f].array[w * a + q];
      o.uv[2 * b] = (c.x + GAP + 0.5 + (c.uv[b][0] - c.lo[0]) * c.px) / SHEET; o.uv[2 * b + 1] = (c.y + GAP + 0.5 + (c.uv[b][1] - c.lo[1]) * c.px) / H;
    } });
    const g = new THREE.BufferGeometry(); for (const f in o) g.setAttribute(f, new THREE.BufferAttribute(o[f], o[f].length / n));
    all.push(g); ((wallParts[c.part] ??= [])[si] ??= []).push(g);
  }
  const geo = mergeGeometries(all); geo.setAttribute("aAt", geo.attributes.uv);
  const mesh = new THREE.Mesh(geo, bake), tmp = new THREE.Scene(); mesh.frustumCulled = false; tmp.add(mesh);
  const rt = new THREE.WebGLRenderTarget(SHEET, H, { depthBuffer: false });
  renderer.setRenderTarget(rt); renderer.setClearColor(0, 0); renderer.clear(); renderer.render(tmp, cam);
  const buf = new Uint8Array(SHEET * H * 4); renderer.readRenderTargetPixels(rt, 0, 0, SHEET, H, buf); renderer.setRenderTarget(null); rt.dispose();
  // the colours carried out over the gaps, so that no seam shows
  const px = new Uint32Array(buf.buffer);
  for (let pass = 0; pass < GAP + 1; pass++) {
    const was = px.slice();
    for (let i = SHEET + 1; i < px.length - SHEET - 1; i++) if (!was[i]) px[i] = was[i - 1] || was[i + 1] || was[i - SHEET] || was[i + SHEET] || was[i - SHEET - 1] || was[i + SHEET + 1] || was[i - SHEET + 1] || was[i + SHEET - 1];
  }
  for (let i = 0; i < px.length; i++) if (!px[i]) px[i] = 0xffb2ccde;
  const c = document.createElement("canvas"); c.width = SHEET; c.height = H; c.getContext("2d").putImageData(new ImageData(new Uint8ClampedArray(buf.buffer), SHEET, H), 0, 0);
  const t = jpeg(new THREE.CanvasTexture(c)); t.flipY = false; t.colorSpace = THREE.SRGBColorSpace;
  s.mat = std({ map: t, roughness: wallMat.roughness, side: THREE.DoubleSide }, "wall_painting_" + (si + 1));
});
renderer.setClearColor(clear, clearA);
for (const k in wallParts) {
  const at = new THREE.Group(); at.name = k; at.userData = notes(parts[k]); full.add(at);
  wallParts[k].forEach((gs, si) => {
    let g = mergeGeometries(gs); g.deleteAttribute("aRun"); g.deleteAttribute("aRoom"); g = mergeVertices(g, 1e-5);
    const m = new THREE.Mesh(g, sheets[si].mat); m.name = `${k}_${si + 1}`; at.add(m);
  });
}
console.log(`walls: ${charts.length} faces on ${sheets.length} sheets`);

// 2. Everything else of the building, as it stands.
let strip = null;
const columnStrip = g => {   // white stucco, the shaft's lower third red: a strip of colour by height
  g.computeBoundingBox(); const { min, max } = g.boundingBox, h = max.y - min.y;
  if (!strip) {
    const c = document.createElement("canvas"); c.width = 8; c.height = 2048; const q = c.getContext("2d");
    for (let i = 0; i < 2048; i++) { const y = min.y + (i + 0.5) / 2048 * h - FLOOR; q.fillStyle = y > 0.208 && y < 1.3 ? "rgb(178,72,60)" : "rgb(240,236,226)"; q.fillRect(0, i, 8, 1); }
    const t = new THREE.CanvasTexture(c); t.flipY = false; t.colorSpace = THREE.SRGBColorSpace; strip = std({ map: t, roughness: 0.85, side: THREE.DoubleSide }, "column_stucco");
  }
  const P = g.attributes.position, uv = new Float32Array(P.count * 2); for (let i = 0; i < P.count; i++) { uv[2 * i] = 0.5; uv[2 * i + 1] = (P.getY(i) - min.y) / h; }
  const o = new THREE.BufferGeometry(); o.setIndex(g.index); for (const k of ["position", "normal"]) o.setAttribute(k, g.attributes[k]); o.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
  return o;
};
const F = await (await fetch(fileOf("floors_place"))).json();
const floorMap = jpeg(await new THREE.TextureLoader().loadAsync(fileOf("floors"))); floorMap.flipY = false; floorMap.colorSpace = THREE.SRGBColorSpace;
const floorMat = std({ map: floorMap, roughness: 0.75, side: THREE.DoubleSide }, "floor_mosaics"), edgeMat = std({ color: 0xb9ab92, roughness: 0.85, side: THREE.DoubleSide }, "floor_edge");
function floorMeshes(m) {   // its upper face takes the picture of all the floors, by place
  const g = m.geometry.toNonIndexed().applyMatrix4(m.matrixWorld), P = g.attributes.position, [o, r, d] = F.corners.map(([e, n]) => new THREE.Vector2(e, -n)); r.sub(o); d.sub(o);
  const top = [], rest = []; for (let i = 0; i < P.count; i += 3) ([0, 1, 2].every(k => P.getY(i + k) > FLOOR - 0.01) ? top : rest).push(i, i + 1, i + 2);
  return [[top, floorMat, "floor"], [rest, edgeMat, "floor_edge"]].filter(a => a[0].length).map(([I, mat, name]) => {
    const pos = new Float32Array(I.flatMap(i => [P.getX(i), P.getY(i), P.getZ(i)])), nor = new Float32Array(I.flatMap(i => [0, 1, 2].map(k => g.attributes.normal.array[3 * i + k]))), q = new THREE.Vector2();
    let b = new THREE.BufferGeometry(); b.setAttribute("position", new THREE.BufferAttribute(pos, 3)); b.setAttribute("normal", new THREE.BufferAttribute(nor, 3));
    if (mat.map) b.setAttribute("uv", new THREE.Float32BufferAttribute(I.flatMap(i => { q.set(P.getX(i), P.getZ(i)).sub(o); return [q.dot(r) / r.lengthSq(), q.dot(d) / d.lengthSq()]; }), 2));
    b = mergeVertices(b, 1e-5); const out = new THREE.Mesh(b, mat); out.name = name; out.userData = { basis: "plan-position" }; return out;
  });
}
const mats = new Map(), geos = new Map();
function plainMat(m) {   // the viewer's materials without their shaders
  if (!mats.has(m)) {
    if (m.map && !m.alphaTest) jpeg(m.map);
    if (m.normalMap) jpeg(m.normalMap);
    mats.set(m, std({ color: m.color, map: m.map, normalMap: m.normalMap, vertexColors: m.vertexColors, roughness: m.roughness, metalness: m.metalness, side: m.side, transparent: m.transparent, opacity: m.opacity, alphaTest: m.alphaTest }, m.name || (m.map?.image?.src || "").split("/").pop().replace(/\.\w+$/, "")));
  }
  return mats.get(m);
}
function plainGeo(g) {   // only what glTF knows
  if (!geos.has(g)) { const o = new THREE.BufferGeometry(); o.setIndex(g.index); for (const k of ["position", "normal", "uv", "color"]) if (g.attributes[k]) o.setAttribute(k, g.attributes[k]); geos.set(g, o); }
  return geos.get(g);
}
const colGeo = new Map();
function copy(o, name = o.name) {
  if (!o.visible || o.isPoints || o.isSprite || o.isLight) return null;
  let c;
  if (o.isInstancedMesh) c = spread(o);
  else if (o.isMesh) {
    const mat = o.userData.mat || o.material;
    if (mat.customProgramCacheKey?.() === "deco-column") {   // (as the viewer paints them)
      if (!colGeo.has(o.geometry)) colGeo.set(o.geometry, columnStrip(o.geometry)); c = new THREE.Mesh(colGeo.get(o.geometry), strip); }
    else { const pm = plainMat(mat), g = plainGeo(o.geometry); if (!pm.map && g.attributes.uv) g.deleteAttribute("uv"); c = new THREE.Mesh(g, pm); }
  } else c = new THREE.Group();
  c.name = name; c.userData = notes(o);
  if (!o.matrixAutoUpdate) o.matrix.decompose(c.position, c.quaternion, c.scale); else { c.position.copy(o.position); c.quaternion.copy(o.quaternion); c.scale.copy(o.scale); }
  for (const k of o.children) { const q = copy(k); if (q) c.add(q); }
  return c.isGroup && !c.children.length ? null : c;
}
// Instances written out: each leaf its own four points, its brightness in the points' colour.
function spread(m) {
  let g0 = m.geometry;
  if (!m.material.map) { g0 = new THREE.IcosahedronGeometry(1, 0); g0.deleteAttribute("uv"); g0 = mergeVertices(g0); }   // (the flowers: fewer faces)
  const n = g0.attributes.position.count, N = m.count, I = g0.index, pos = new Float32Array(n * N * 3), nor = new Float32Array(n * N * 3), uv = g0.attributes.uv && new Float32Array(n * N * 2), col = new Uint8Array(n * N * 4), idx = new Uint32Array(I.count * N);
  const M = new THREE.Matrix4(), NM = new THREE.Matrix3(), v = new THREE.Vector3(), c = new THREE.Color();
  for (let i = 0; i < N; i++) {
    m.getMatrixAt(i, M); NM.getNormalMatrix(M); m.getColorAt(i, c);
    for (let k = 0; k < n; k++) {
      const a = i * n + k; v.fromBufferAttribute(g0.attributes.position, k).applyMatrix4(M).toArray(pos, 3 * a); v.fromBufferAttribute(g0.attributes.normal, k).applyMatrix3(NM).normalize().toArray(nor, 3 * a);
      if (uv) { uv[2 * a] = g0.attributes.uv.getX(k); uv[2 * a + 1] = g0.attributes.uv.getY(k); }
      col.set([c.r, c.g, c.b, 1].map(x => Math.round(Math.min(1, x / 1.2) * 255)), 4 * a); col[4 * a + 3] = 255;
    }
    for (let k = 0; k < I.count; k++) idx[i * I.count + k] = I.getX(k) + i * n;
  }
  const g = new THREE.BufferGeometry(); g.setIndex(new THREE.BufferAttribute(idx, 1)); g.setAttribute("position", new THREE.BufferAttribute(pos, 3)); g.setAttribute("normal", new THREE.BufferAttribute(nor, 3));
  if (uv) g.setAttribute("uv", new THREE.BufferAttribute(uv, 2)); g.setAttribute("color", new THREE.BufferAttribute(col, 4, true));
  const mat = plainMat(m.material); mat.vertexColors = true; return new THREE.Mesh(g, mat);
}
for (const o of root.children) {
  if (WALLS.includes(o.name)) continue;
  if (o.name === "floor") { o.traverse(m => { if (m.isMesh) full.add(...floorMeshes(m)); }); continue; }
  const c = copy(o); if (c) full.add(c);
}
if (doors === "open") for (const l of leaves) full.getObjectByName(l.o.name)?.quaternion.copy(l.q).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), l.s * Math.PI / 2));
if (parts.statue && !full.getObjectByName("statue")) full.add(copy(parts.statue, "statue"));
const NAMES = { garden: ["gravel"], floor_mosaics: ["room33_border", "room33_ground", "room33_ikarios", "room33_hunt"] };
for (const k of ["garden", "floor_mosaics", "room21_mosaic", "room7_mosaic", "basin_floor"]) {
  const c = copy(scene.getObjectByName(k)); c.userData.basis = k === "garden" || k === "basin_floor" || k === "room7_mosaic" ? "conjecture" : "find"; c.children.forEach((m, i) => { m.name ||= NAMES[k]?.[i] || `${k}_${i + 1}`; }); full.add(c);
}
{
  const clear = std({ color: 0x9fc0bf, transparent: true, opacity: 0.18, roughness: 0.05 }, "water_clear"), deep = std({ color: 0x6f9c98, transparent: true, opacity: 0.38, roughness: 0.04 }, "water_deep");
  for (const [k, name, mat] of [["room21_water", "room21_water", clear], ["room7_water", "room7_water", clear], ["basin_water_live", "basin_water", deep]]) {
    const w = scene.getObjectByName(k), g = plainGeo(w.geometry).clone(), m = new THREE.Mesh(g, mat);
    g.deleteAttribute("uv"); g.applyMatrix4(w.matrixWorld); m.name = name; m.userData = { basis: "conjecture" }; full.add(m);
  }
}
let tris = 0; full.traverse(o => { if (o.isMesh) tris += (o.geometry.index?.count ?? o.geometry.attributes.position.count) / 3; });
console.log(`${Math.round(tris / 1000)} thousand triangles; writing`);
// For exhibitions: each surface's own light, its colour or picture times the glow.
if (glow) for (const m of new Set((() => { const a = []; full.traverse(o => { if (o.isMesh) a.push(o.material); }); return a; })())) {
  if (m.map) { m.emissiveMap = m.map; m.emissive.setScalar(glow).multiply(m.color); } else m.emissive.copy(m.color).multiplyScalar(glow);
}
for (const v of versions) {
  if (v === "noroof") for (const k of ["roofs", "portico_roof"]) full.getObjectByName(k).removeFromParent();
  const glb = await new GLTFExporter().parseAsync(full, { binary: true, onlyVisible: true });
  await fetch("/__save/" + v, { method: "POST", body: glb });
}
