// Photos taken on site (photo.js, edit.js) in a 3D model (model.html, monument.html): a marker where each was taken,
// at eye height, a short line the way it looks, faint behind walls; a click shows it, and "この向きから見る" stands
// there facing the same way. Editors add one from the phone, and set where it was taken by a click on the model.
// A photo placed on this model keeps the model's point (set.xyz, set.model) besides its lon/lat; one placed on the
// map stands on the model's floor under its lon/lat.
//   photoLayer({ scene, camera, renderer, el, key, model, origin, reach, kept (PHOTO.kept), floorAt(x, z), standAt(x, z, yaw, y),
//                hitAt(clientX, clientY) → Vector3 | null, occluders(), toView(), say(text) })
//   → { group, tick(), handle(clientX, clientY) → true if the click was the photos', refresh() }
import * as THREE from "three";

const EYE_H = 1.5, TEAL = "#1d6f8c";
function pinTexture(hot, pending) {
  const c = document.createElement("canvas"); c.width = c.height = 128; const g = c.getContext("2d");
  g.beginPath(); g.arc(64, 64, 46, 0, 7); g.fillStyle = hot ? "#e2401c" : pending ? "#c99a2e" : TEAL; g.fill(); g.lineWidth = 9; g.strokeStyle = "#fff"; g.stroke();
  g.fillStyle = "#fff"; g.beginPath(); g.roundRect(36, 50, 56, 36, 6); g.fill(); g.fillRect(52, 42, 22, 10);          // a camera
  g.beginPath(); g.arc(64, 68, 12, 0, 7); g.fillStyle = hot ? "#e2401c" : pending ? "#c99a2e" : TEAL; g.fill();
  g.beginPath(); g.arc(64, 68, 6, 0, 7); g.fillStyle = "#fff"; g.fill();
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}

export function photoLayer({ scene, camera, renderer, el, key, model, origin, reach = 300, kept = [], floorAt, standAt, hitAt, occluders, toView = () => {}, say = () => {} }) {
  const group = new THREE.Group(); group.name = "site_photos"; scene.add(group);
  const [lon0, lat0] = origin, kx = 111320 * Math.cos(lat0 * Math.PI / 180), ky = 110950;
  const toXZ = ([lon, lat]) => [(lon - lon0) * kx, -(lat - lat0) * ky], toLL = (x, z) => [lon0 + x / kx, lat0 - z / ky];
  const tex = { off: pinTexture(false, false), wait: pinTexture(false, true), on: pinTexture(true, false) };
  const file = `site-${key}`, ray = new THREE.Raycaster();
  let items = [], current = null, picking = null, frame = 0, photos = [];
  el.innerHTML = `<h2>現地の写真</h2><div class="edit-login" data-login></div><div data-marks></div><div data-list></div><div data-detail></div>`;
  const list = el.querySelector("[data-list]"), detail = el.querySelector("[data-detail]");
  group.visible = PHOTO.marks;
  el.addEventListener("change", e => { if (e.target.matches("[data-photo-marks]")) { PHOTO.marks = group.visible = e.target.checked; if (!group.visible) select(null); } });

  function place(p) {
    let x, y, z;
    if (p.xyz && p.model === model) [x, y, z] = p.xyz;
    else { [x, z] = toXZ(p.at); if (Math.hypot(x, z) > reach) return null; y = floorAt(x, z); }
    return new THREE.Vector3(x, (y ?? 0) + EYE_H, z);
  }
  function build() {
    for (const it of items) { it.pin.material.dispose(); it.line?.geometry.dispose(); }
    group.clear(); items = [];
    for (const p of photos) {
      const at = place(p); if (!at) continue;
      const pending = p.edits.some(o => EDIT.pending.has(o.id));
      const pin = new THREE.Sprite(new THREE.SpriteMaterial({ map: pending ? tex.wait : tex.off, depthTest: false, transparent: true, sizeAttenuation: false }));
      pin.scale.setScalar(0.04); pin.position.copy(at); pin.renderOrder = 11; group.add(pin);
      let line = null;
      if (p.heading != null) {
        const r = p.heading * Math.PI / 180, to = at.clone().add(new THREE.Vector3(Math.sin(r) * 2.2, 0, -Math.cos(r) * 2.2));
        line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([at, to]), new THREE.LineBasicMaterial({ color: TEAL, depthTest: false, transparent: true }));
        line.renderOrder = 11; group.add(line);
      }
      items.push({ p, at, pin, line, pending });
    }
    list.innerHTML = (items.length ? `<div class="photo-thumbs">${items.map((it, i) => `<button data-i="${i}" title="${esc(it.p.caption || "")}"><img src="${PHOTO.url(it.p, true)}" alt="" loading="lazy"></button>`).join("")}</div>`
      : `<div class="note">${EDIT.api ? "この建物で撮られた写真はまだない。" : ""}</div>`)
      + (EDIT.editor ? `${PHOTO.button("data-add")}<div data-wait></div>` : "");
    PHOTO.waitHtml().then(h => { const s = list.querySelector("[data-wait]"); if (s) s.innerHTML = h; });
    el.querySelector("[data-marks]").innerHTML = items.length ? PHOTO.marksToggle(items.length) : "";
    if (current) select(items.find(it => it.p.id === current.p.id) || null, false, false);
    el.hidden = !items.length && !(EDIT.api && EDIT.me);   // (signed in on the detail map: the session is the same here)
  }
  function select(it, turn = true, scroll = true) {
    current = it;
    for (const x of items) x.pin.material.map = x === it ? tex.on : x.pending ? tex.wait : tex.off;
    for (const b of list.querySelectorAll("[data-i]")) b.classList.toggle("on", items[+b.dataset.i] === it);
    if (!it) { detail.innerHTML = ""; return; }
    detail.innerHTML = PHOTO.card(it.p, { actions: `<div><button class="edit-btn" data-look>この向きから見る</button>${EDIT.editor ? `<button class="edit-btn" data-fix>✎ 位置・説明を直す</button><button class="edit-btn" data-del>写真を消す</button>` : ""}</div>` });
    if (scroll) detail.scrollIntoView({ block: "nearest", behavior: "smooth" });
    if (turn) look(it);
  }
  function look(it) {
    const h = it.p.heading, yaw = h == null ? undefined : -h * Math.PI / 180;
    standAt(it.at.x, it.at.z, yaw, it.at.y - EYE_H); toView();
  }
  async function refresh() {
    photos = PHOTO.collect(await EDIT.ops(file), kept); build();
  }
  // The next click on the model: where the photo was taken (the floor there), or the way it looks
  const where = {
    label: "モデルの上で指定", model,
    pick(cb) { picking = h => cb({ at: toLL(h.x, h.z), xyz: [h.x, h.y, h.z] }); say("写した場所の床をクリック（タップ）"); toView(); },
    pickDir(at, cb) {
      const [x, z] = toXZ(at);
      picking = h => cb((Math.atan2(h.x - x, -(h.z - z)) * 180 / Math.PI + 360) % 360); say("写した先（見ていた方）をクリック（タップ）"); toView();
    },
  };
  function form(prep, p) {
    current = null;
    PHOTO.form(detail, { prep, p, where, onCancel: () => select(null),
      onSubmit: async o => {
        let r; try { r = prep ? await PHOTO.send(file, o, prep) : await EDIT.propose(file, { kind: "photo.set", photo: p.id, ...o }); }
        finally { if (!prep || r) await refresh(); else PHOTO.waitHtml().then(h => { const s = list.querySelector("[data-wait]"); if (s) s.innerHTML = h; }); } setTimeout(() => select(p?.id ? items.find(it => it.p.id === p.id) || null : null, false), 1200); return r;
      } });
    detail.scrollIntoView({ block: "nearest" });
  }
  el.addEventListener("click", e => {
    const t = e.target.closest("button"); if (!t) return;
    if (t.dataset.i != null) select(items[+t.dataset.i]);
    else if (t.hasAttribute("data-look") && current) look(current);
    else if (t.hasAttribute("data-fix") && current) form(null, { ...current.p, xyz: current.p.model === model ? current.p.xyz : null });
    else if (t.hasAttribute("data-del") && current) PHOTO.remove(file, current.p).then(ok => { if (ok) { current = null; return refresh(); } }).catch(err => alert(`消せませんでした：${err.message}`));
  });
  el.addEventListener("photo-file", async e => { try { form(await PHOTO.prepare(e.detail.file), {}); } catch (err) { alert(err.message); } });
  // A click on the model: first a point asked for, then a marker (within 18 px)
  function handle(cx, cy) {
    if (picking) { const h = hitAt(cx, cy); if (!h) return true; const f = picking; picking = null; say(""); f(h); return true; }
    if (!group.visible) return false;
    const r = renderer.domElement.getBoundingClientRect(), v = new THREE.Vector3();
    let best = null, bd = 18;
    for (const it of items) {
      v.copy(it.at).project(camera); if (v.z > 1) continue;
      const d = Math.hypot((v.x + 1) / 2 * r.width + r.left - cx, (1 - v.y) / 2 * r.height + r.top - cy);
      if (d < bd) { bd = d; best = it; }
    }
    if (best) { select(best, current === best); return true; }
    return false;
  }
  // (a marker behind a wall faint: one ray a frame, in turn)
  function tick() {
    if (!group.visible || !items.length) return;
    const it = items[frame++ % items.length], d = camera.position.distanceTo(it.at);
    ray.set(camera.position, it.at.clone().sub(camera.position).normalize()); ray.far = Math.max(0, d - 0.1);
    const o = ray.intersectObjects(occluders(), false).length ? 0.3 : 1; it.pin.material.opacity = o; if (it.line) it.line.material.opacity = o;
  }
  (async () => {
    if (!EDIT.api && !EDIT._ready) await EDIT.init();
    EDIT.widget(el.querySelector("[data-login]"));
    await refresh();
    if (EDIT.editor) {
      setInterval(() => { if (document.visibilityState === "visible" && !el.querySelector("form")) refresh(); }, 60000);
      PHOTO.flush().then(refresh); addEventListener("photos-sent", refresh);
    }
  })();
  return { group, tick, handle, refresh, get items() { return items; } };
}
