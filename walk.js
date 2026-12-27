// Looking and walking in the 3D viewers (model.html, monument.html): the mouse, fingers, keys and the stick (#stick);
// #hint, #up and #cross. Where one may walk is the page's affair (walk, land). After sheet.js (SHEET).
import * as THREE from "three";

export const EYE = 1.6;   // the eye above the floor, metres

// Two ways of looking: "orbit" round a point (from above), and "stand": the eye stays where it stands and turns
// about itself — drag to look round (the scene follows the pointer), or, as in a game, a click and the mouse alone
// (pointer lock); the wheel to zoom (field of view); the arrow keys or W A S D to walk, Shift to go faster. The
// keys also start the walk from "orbit", at the point it turns about.
// host: the box the picture fills. draw(): the marker on the page's map, to be drawn anew. land(yaw): from above, to
// stand near controls.target. walk(dx, dz): moves the camera as far as it can go, returns the floor's height there.
// hints: { orbit: [mouse, touch], stand: [mouse, touch], locked }, what is said below. orbitFov: the view's angle from above.
// pace: metres a second, { walk, fast (Shift), stick: [a, b] (a: pushed to its reach; b: more in its last fifth) };
// ease: how fast the eye follows a step up or down.
// Returns { look, locked, say, stand(x, y, z, yaw, pitch), orbit(position, target), tick(dt) (each frame) }.
export function walker({ host, camera, controls, renderer, draw, land, walk, hints, orbitFov, pace, ease }) {
  const hint = document.getElementById("hint");
  function resize() {
    const w = host.clientWidth, h = host.clientHeight;
    renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
  }
  new ResizeObserver(resize).observe(host); resize();

  const look = { mode: "orbit", yaw: 0, pitch: 0, drag: null, keys: new Set(), ready: false, moved: false, floor: 0, stick: [0, 0] };
  const locked = () => document.pointerLockElement === renderer.domElement;
  // (on a touch screen the hint goes after a while)
  let hintT; const say = t => { hint.textContent = t; hint.classList.remove("old"); clearTimeout(hintT); if (SHEET.touch) hintT = setTimeout(() => hint.classList.add("old"), 7000); };
  function standHint() { say(SHEET.touch ? hints.stand[1] : locked() ? hints.locked : hints.stand[0]); }
  function stand(x, y, z, yaw = look.yaw, pitch = 0) {
    look.mode = "stand"; controls.enabled = false; document.getElementById("up").hidden = false;
    look.yaw = yaw; look.pitch = pitch; look.floor = y; camera.position.set(x, y + EYE, z);
    camera.fov = 65; camera.updateProjectionMatrix(); standHint(); draw();
  }
  function orbit(p, t) {
    look.mode = "orbit"; controls.enabled = true; document.getElementById("up").hidden = true;
    if (locked()) document.exitPointerLock();
    camera.fov = orbitFov; camera.updateProjectionMatrix();
    camera.position.set(...p); controls.target.set(...t); controls.update();
    say(hints.orbit[SHEET.touch ? 1 : 0]); draw();
  }
  const cv = renderer.domElement;
  // (one finger or the mouse turns the view, two fingers narrow or widen it)
  const fingers = new Map();
  function grab() {
    const P = [...fingers.values()];
    look.drag = P.length === 1 ? [...P[0], look.yaw, look.pitch] : null;
    look.pinch = P.length === 2 ? [Math.hypot(P[0][0] - P[1][0], P[0][1] - P[1][1]), camera.fov] : null;
  }
  cv.addEventListener("pointerdown", e => { if (look.mode !== "stand" || locked()) return; fingers.set(e.pointerId, [e.clientX, e.clientY]); grab(); cv.setPointerCapture(e.pointerId); });
  cv.addEventListener("pointermove", e => {
    if (look.mode !== "stand") return;
    const k = (camera.fov * Math.PI / 180) / cv.clientHeight;   // a pixel's angle
    if (locked()) {
      look.yaw -= e.movementX * k * 1.5; look.pitch = Math.max(-1.3, Math.min(1.3, look.pitch - e.movementY * k * 1.5));
      look.moved = true; return;
    }
    if (!fingers.has(e.pointerId)) return;
    fingers.set(e.pointerId, [e.clientX, e.clientY]);
    if (look.pinch) {
      const [a, b] = [...fingers.values()];
      camera.fov = Math.max(25, Math.min(90, look.pinch[1] * look.pinch[0] / Math.max(20, Math.hypot(a[0] - b[0], a[1] - b[1])))); camera.updateProjectionMatrix(); return;
    }
    if (!look.drag) return;
    look.yaw = look.drag[2] + (e.clientX - look.drag[0]) * k;
    look.pitch = Math.max(-1.3, Math.min(1.3, look.drag[3] + (e.clientY - look.drag[1]) * k));
  });
  for (const t of ["pointerup", "pointercancel"]) cv.addEventListener(t, e => { fingers.delete(e.pointerId); grab(); draw(); });
  cv.addEventListener("wheel", e => {
    if (look.mode !== "stand") return;
    e.preventDefault();
    camera.fov = Math.max(25, Math.min(90, camera.fov * Math.exp(e.deltaY * 0.001))); camera.updateProjectionMatrix();
  }, { passive: false });
  document.addEventListener("pointerlockchange", () => {
    document.getElementById("cross").hidden = !locked(); look.drag = null;
    if (look.mode === "stand") standHint();
  });
  // (by the key's place, so that they work with a Japanese input method on and on other layouts)
  const WALK = { KeyW: "f", ArrowUp: "f", KeyS: "b", ArrowDown: "b", KeyA: "l", ArrowLeft: "l", KeyD: "r", ArrowRight: "r" };
  addEventListener("keydown", e => {
    const k = WALK[e.code];
    if (!k || e.metaKey || e.ctrlKey || e.altKey || !look.ready) return;
    // (the sliders keep the arrow keys)
    if (e.code.startsWith("Arrow") && e.target.closest?.("input[type=range], select")) return;
    e.preventDefault(); look.keys.add(k); toFeet();
  });
  // From above to one's feet, near the point the view turns about, the same way round
  function toFeet() {
    if (look.mode !== "orbit") return;
    const d = new THREE.Vector3(); camera.getWorldDirection(d);
    const up = new THREE.Vector3(0, 1, 0).applyQuaternion(camera.quaternion), h = Math.hypot(d.x, d.z) > 0.1 ? d : up;   // (looking straight down: the page's top)
    land(Math.atan2(-h.x, -h.z));
  }
  // The stick: pushed from its middle, the way and the pace (its full reach a quick step).
  {
    const st = document.getElementById("stick"), knob = st.firstElementChild; let id = null;
    const move = e => {
      const r = st.getBoundingClientRect(), R = r.width / 2 - 12; let x = (e.clientX - r.left - r.width / 2) / R, y = (e.clientY - r.top - r.height / 2) / R;
      const l = Math.hypot(x, y); if (l > 1) { x /= l; y /= l; }
      knob.style.transform = `translate(${x * R}px, ${y * R}px)`; look.stick = l < 0.12 ? [0, 0] : [x, -y];
    };
    const stop = e => { if (e && e.pointerId !== id) return; id = null; look.stick = [0, 0]; knob.style.transform = ""; };
    st.addEventListener("pointerdown", e => { if (id !== null || !look.ready) return; id = e.pointerId; st.setPointerCapture(id); e.preventDefault(); toFeet(); move(e); });
    st.addEventListener("pointermove", e => { if (e.pointerId === id) move(e); });
    for (const t of ["pointerup", "pointercancel", "lostpointercapture"]) st.addEventListener(t, stop);
    st.addEventListener("contextmenu", e => e.preventDefault());
    addEventListener("blur", () => stop());
  }
  addEventListener("keyup", e => { look.keys.delete(WALK[e.code]); });
  for (const ev of ["keydown", "keyup"]) addEventListener(ev, e => { look.fast = e.shiftKey; });
  addEventListener("blur", () => look.keys.clear());

  function tick(dt) {
    if (look.mode !== "stand") return;
    const K = look.keys, f = K.has("f") - K.has("b") + look.stick[1], r = K.has("r") - K.has("l") + look.stick[0];
    if (f || r) {
      const l = Math.hypot(...look.stick), [a, b] = pace.stick;
      const v = (look.fast ? pace.fast : l ? a * l + b * Math.max(0, l - 0.8) / 0.2 : pace.walk) * dt / Math.hypot(f, r), sy = Math.sin(look.yaw), cy = Math.cos(look.yaw);
      look.floor = walk((-sy * f + cy * r) * v, (-cy * f - sy * r) * v); look.moved = true;
    }
    // (the eye rises and sinks smoothly at a step)
    const dy = look.floor + EYE - camera.position.y;
    camera.position.y = Math.abs(dy) < 1e-3 ? look.floor + EYE : camera.position.y + dy * (1 - Math.exp(-ease * dt));
    camera.rotation.set(look.pitch, look.yaw, 0);
    if (look.moved) { look.moved = false; camera.updateMatrixWorld(); draw(); }
  }
  return { look, locked, say, stand, orbit, tick };
}
