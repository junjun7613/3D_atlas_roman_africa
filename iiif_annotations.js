// Annotations from IIIF manifests (as the IIIF Semantic Editor, projects/three_sample, writes them) shown on a model.
// The editor puts the model's glTF scene in its own scene as it is, so the selectors' coordinates are the model's:
// PointSelector {x, y, z} and WktSelector "POLYGON Z ((x y z, …))" (the ring closed). The manifests are IIIF
// Presentation 4 (the model on a Scene, several bodies in an Independents); the editor's earlier 3.0 form
// (PolygonZSelector "POLYGONZ((…))", the bodies an array) is read as well. Annotations with no
// selector (on the whole object) are left out. Annotations of one region (the same target.id) share one marker.
import * as THREE from "three";

const asList = v => v == null ? [] : Array.isArray(v) ? v : [v];
// (4.0 puts several bodies in one Independents, List or Composite)
const bodiesOf = v => asList(v).flatMap(b => b && ["Independents", "List", "Composite"].includes(b.type) ? bodiesOf(b.items) : b ? [b] : []);
const SELECTORS = ["PointSelector", "WktSelector", "PolygonZSelector"];
const text = m => typeof m === "string" ? m : m && typeof m === "object" ? (Object.values(m).flat()[0] ?? "") : "";

// A manifest → [{ key, points: [Vector3], kind: "point"|"polygon", notes: [{ id, title, html, tags, links }] }]
export async function readManifest(url) {
  const r = await fetch(url, { cache: "no-cache" });
  if (!r.ok) throw new Error(`${r.status} ${r.statusText}`.trim());
  const m = await r.json(), regions = new Map();
  for (const canvas of asList(m.items)) for (let page of asList(canvas.annotations)) {
    if (!page.items && page.id) page = await fetch(page.id).then(r => r.json()).catch(() => ({}));
    for (const a of asList(page.items)) {
      if (asList(a.motivation).some(x => x === "painting" || x === "georeferencing")) continue;
      const t = asList(a.target)[0];
      if (!t || typeof t !== "object") continue;
      const sel = asList(t.selector).find(s => SELECTORS.includes(s?.type));
      if (!sel) continue;
      let points;
      if (sel.type === "PointSelector") points = [[sel.x, sel.y, sel.z]];
      else {
        const ring = /\(\(([^()]*)\)\)/.exec(sel.value || "")?.[1] || "";
        points = ring.split(",").map(p => p.trim().split(/\s+/).map(Number)).filter(p => p.length === 3);
        if (points.length > 1 && points[0].every((v, k) => v === points.at(-1)[k])) points.pop();
      }
      points = points.filter(p => p.every(Number.isFinite)).map(p => new THREE.Vector3(...p));
      if (!points.length) continue;
      const bodies = bodiesOf(a.body);
      const note = {
        id: a.id,
        title: text(a.label) || bodies.find(b => b.type === "TextualBody" && !b.purpose && b.format === "text/plain")?.value || "",
        html: bodies.filter(b => b.type === "TextualBody" && b.format === "text/html").map(b => b.value).join(""),
        tags: bodies.filter(b => b.purpose === "tagging").map(b => ({ key: text(b.label), value: b.value })),
        links: asList(a.seeAlso).map(s => ({ label: text(s.label) || s.id, href: s.source || s.id }))
          .filter(l => /^https?:/.test(l.href || "")),
      };
      const key = t.id || JSON.stringify(sel);
      if (!regions.has(key)) regions.set(key, { key, points, kind: sel.type === "PointSelector" ? "point" : "polygon", notes: [] });
      regions.get(key).notes.push(note);
    }
  }
  return { label: text(m.label), regions: [...regions.values()] };
}

// The bodies are HTML written in the editor: only plain text markup and links are kept.
const TAGS = new Set(["P", "BR", "STRONG", "EM", "B", "I", "U", "S", "A", "UL", "OL", "LI", "BLOCKQUOTE", "CODE", "PRE",
  "H1", "H2", "H3", "H4", "H5", "H6", "SPAN", "SUP", "SUB", "HR", "DIV", "TABLE", "THEAD", "TBODY", "TR", "TH", "TD"]);
export function clean(html) {
  const doc = new DOMParser().parseFromString(`<body>${html || ""}</body>`, "text/html");
  const walk = el => {
    for (const c of [...el.children]) {
      if (!TAGS.has(c.tagName)) { if (/^(SCRIPT|STYLE|IFRAME|OBJECT|EMBED|svg|math)$/i.test(c.tagName)) c.remove(); else { walk(c); c.replaceWith(...c.childNodes); } continue; }
      const href = c.tagName === "A" ? c.getAttribute("href") : null;
      for (const at of [...c.attributes]) c.removeAttribute(at.name);
      if (href && /^(https?:|mailto:)/i.test(href.trim())) { c.setAttribute("href", href.trim()); c.setAttribute("target", "_blank"); c.setAttribute("rel", "noopener"); }
      walk(c);
    }
  };
  walk(doc.body);
  return doc.body.innerHTML;
}

// A numbered pin, the same size on the screen at any distance; a region with more than one annotation carries
// their number in a badge at its upper right.
function pinTexture(n, hot, count = 1) {
  const s = 128, c = document.createElement("canvas"); c.width = c.height = s;
  const g = c.getContext("2d"), R = 45, cx = 58, cy = 70;
  g.beginPath(); g.arc(cx, cy, R, 0, Math.PI * 2);
  g.fillStyle = hot ? "#d9a441" : "rgba(32,27,21,.92)"; g.fill();
  g.lineWidth = 6; g.strokeStyle = hot ? "#3a2a10" : "#d9a441"; g.stroke();
  g.fillStyle = hot ? "#1b1712" : "#efe6d6"; g.font = `600 ${n > 99 ? 34 : 44}px system-ui, sans-serif`;
  g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(String(n), cx, cy + 2);
  if (count > 1) {
    g.beginPath(); g.arc(s - 26, 26, 22, 0, Math.PI * 2); g.fillStyle = "#efe6d6"; g.fill();
    g.lineWidth = 4; g.strokeStyle = "#3a2a10"; g.stroke();
    g.fillStyle = "#1b1712"; g.font = "700 28px system-ui, sans-serif"; g.fillText(String(count), s - 26, 28);
  }
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

// (only its outline until it is chosen, then a faint fill: a fill veils what it marks, as the mosaic under room 21's water)
// A polygon filled on the plane that best fits it (its points are clicked on the surface, nearly in one plane),
// lifted a little off it, with its outline.
function polygonMesh(points) {
  const c = points.reduce((a, p) => a.add(p), new THREE.Vector3()).divideScalar(points.length);
  const n = new THREE.Vector3();   // Newell's normal
  points.forEach((p, i) => { const q = points[(i + 1) % points.length]; n.x += (p.y - q.y) * (p.z + q.z); n.y += (p.z - q.z) * (p.x + q.x); n.z += (p.x - q.x) * (p.y + q.y); });
  if (n.lengthSq() < 1e-12) n.set(0, 1, 0);
  n.normalize(); if (n.y < 0) n.negate();
  const u = new THREE.Vector3().crossVectors(Math.abs(n.y) < 0.9 ? new THREE.Vector3(0, 1, 0) : new THREE.Vector3(1, 0, 0), n).normalize(), v = new THREE.Vector3().crossVectors(n, u);
  const lift = n.clone().multiplyScalar(0.02);
  const flat = points.map(p => { const d = p.clone().sub(c); return new THREE.Vector2(d.dot(u), d.dot(v)); });
  const on = flat.map(f => c.clone().addScaledVector(u, f.x).addScaledVector(v, f.y).add(lift));
  const tris = THREE.ShapeUtils.triangulateShape(flat, []);
  const g = new THREE.BufferGeometry().setFromPoints(on); g.setIndex(tris.flat());
  const fill = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: 0xd9a441, transparent: true, opacity: 0, side: THREE.DoubleSide, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -4 }));
  const line = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(on), new THREE.LineBasicMaterial({ color: 0xd9a441, transparent: true, opacity: 0.95 }));
  const grp = new THREE.Group(); grp.add(fill, line); grp.renderOrder = 3; fill.renderOrder = line.renderOrder = 3;
  return { grp, fill, line, centre: c.clone().add(lift), radius: Math.max(...on.map(p => p.distanceTo(c))) };
}

// The markers in the scene. occluders(): the meshes that can hide a marker (the visible ones).
export function annotationLayer({ scene, camera, renderer, occluders }) {
  const group = new THREE.Group(); group.name = "annotations"; scene.add(group);
  const items = [], ray = new THREE.Raycaster();
  let current = null, frame = 0;
  function add(regions) {
    for (const r of regions) {
      const n = items.length + 1, poly = r.kind === "polygon" && r.points.length >= 3 ? polygonMesh(r.points) : null;
      const at = poly ? poly.centre : r.points[0];
      const k = r.notes.length, tex = [pinTexture(n, false, k), pinTexture(n, true, k)];
      const pin = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex[0], depthTest: false, transparent: true, sizeAttenuation: false }));
      pin.scale.setScalar(0.045); pin.position.copy(at); pin.renderOrder = 10;
      const it = { n, region: r, at, radius: poly ? poly.radius : 0, pin, poly, tex, seen: true };
      group.add(pin); if (poly) group.add(poly.grp);
      items.push(it);
    }
  }
  function select(it) {
    if (current) current.pin.material.map = current.tex[0];
    current = it;
    if (it) it.pin.material.map = it.tex[1];
    for (const x of items) {
      x.pin.material.needsUpdate = true;
      if (x.poly) { x.poly.fill.material.opacity = x === it ? 0.16 : 0; x.poly.line.material.color.set(x === it ? 0xffe2a0 : 0xd9a441); }
    }
  }
  // (a marker behind a wall is shown faint: one ray a frame, in turn)
  function tick() {
    if (!group.visible || !items.length) return;
    const it = items[frame++ % items.length], d = camera.position.distanceTo(it.at);
    ray.set(camera.position, it.at.clone().sub(camera.position).normalize()); ray.far = d - 0.08;
    const hidden = ray.intersectObjects(occluders(), false).length > 0;
    it.seen = !hidden;
    it.pin.material.opacity = hidden ? 0.3 : 1;
    if (it.poly) it.poly.grp.visible = !hidden || it === current;
  }
  // The marker under a click (within 16 px of its centre), seen ones first.
  function pickAt(x, y) {
    const r = renderer.domElement.getBoundingClientRect(), v = new THREE.Vector3();
    let best = null, bd = 16;
    for (const it of items) {
      v.copy(it.at).project(camera); if (v.z > 1) continue;
      const d = Math.hypot((v.x + 1) / 2 * r.width + r.left - x, (1 - v.y) / 2 * r.height + r.top - y) - (it.seen ? 4 : 0);
      if (d < bd) { bd = d; best = it; }
    }
    return group.visible ? best : null;
  }
  // How much of a marker's place an eye at e sees: its centre and, for a region, its corners (0…1).
  function seen(e, it) {
    const ps = [it.at, ...(it.poly ? it.region.points : [])], obs = occluders();
    return ps.filter(p => { const d = e.distanceTo(p); ray.set(e, p.clone().sub(e).normalize()); ray.far = d - 0.08; return !ray.intersectObjects(obs, false).length; }).length / ps.length;
  }
  return { group, items, add, select, tick, pickAt, seen, get current() { return current; } };
}
