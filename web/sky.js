// The sky of the 3D viewers (model.html, monument.html): the sun by date and hour, daylight, dusk and night, the stars,
// and the panel's controls of the time (#day, #hour, #play, [data-t] and their labels).
import * as THREE from "three";

// 0 below a, 1 above b, smoothly between
export const sm = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

// The sun from the date and the time of day (local solar time, as a sundial at Uthina shows it): its declination
// with the obliquity of about AD 200 (23.7°), its hour angle, at the site's latitude. Dates by our calendar, for
// the season.
const RAD = Math.PI / 180;
function solar(day, hour, lat) {
  const dec = 23.7 * RAD * Math.sin(2 * Math.PI * (284 + day) / 365), H = 15 * (hour - 12) * RAD, phi = lat * RAD;
  const el = Math.asin(Math.sin(phi) * Math.sin(dec) + Math.cos(phi) * Math.cos(dec) * Math.cos(H));
  const az = Math.atan2(-Math.sin(H) * Math.cos(dec), Math.sin(dec) * Math.cos(phi) - Math.cos(dec) * Math.sin(phi) * Math.cos(H));
  const h0 = Math.acos(Math.max(-1, Math.min(1, -Math.tan(phi) * Math.tan(dec)))) / RAD / 15;
  return { el: el / RAD, az: (az / RAD + 360) % 360, rise: 12 - h0, set: 12 + h0 };
}
const MONTHS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31];
const dateOf = day => { let m = 0; while (day > MONTHS[m]) day -= MONTHS[m++]; return `${m + 1}月${day}日`; };
const hm = h => `${String(Math.floor(h) % 24).padStart(2, "0")}:${String(Math.round(h % 1 * 60) % 60).padStart(2, "0")}`;
// The Roman hours: the daylight in twelve hours from sunrise, the night in four watches (vigiliae) from sunset.
function romanHour(h, rise, set) {
  if (h >= rise && h < set) return `昼の第${Math.floor((h - rise) / ((set - rise) / 12)) + 1}時`;
  const n = (h - set + 24) % 24, len = 24 - (set - rise);
  return `夜の第${Math.min(4, Math.floor(n / (len / 4)) + 1)}夜警時（vigilia）`;
}

// sun: the page's own light (its shadows are the page's affair). place(dir): puts it, dir the unit vector towards the sun.
// nightNote: said after the hour at night. layer: the sky and stars on a layer of their own, for a camera that sees far.
// Returns { lat (to be set to the site's), sunAt, setTime(day, hour), lightState (colours for shaders, lamps 0…1),
// lampHooks (called when the light changes), tick(dt) (each frame) }.
export function sky({ scene, camera, renderer, sun, place, nightNote = "", layer = 0 }) {
  const sunAt = { az: 180, el: 45, day: 105, hour: 14, rise: 6, set: 18 };
  // Day, dusk and night: the sky, the daylight from it, the sun's colour low down, a faint moonlight (a constant
  // light, without the moon's phases), the lamps lit from dusk; stars.
  const hemi = new THREE.HemisphereLight(0xe8eef2, 0xb09878, 1.25), amb = new THREE.AmbientLight(0xfff4e6, 0.45);
  const moon = new THREE.DirectionalLight(0x9fb4d8, 0); moon.position.set(-40, 70, 30);
  scene.add(hemi, amb, moon);
  const COL = { day: new THREE.Color(0xd0dbe2), dusk: new THREE.Color(0xe2a17a), night: new THREE.Color(0x0f1a2e) };
  const stars = (() => {
    const g = new THREE.BufferGeometry(), p = [];
    let seed = 3; const r = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    for (let i = 0; i < 1400; i++) {
      const u = r() * 2 * Math.PI, v = Math.asin(0.05 + 0.95 * r()), R = 900;
      p.push(Math.cos(v) * Math.cos(u) * R, Math.sin(v) * R, Math.cos(v) * Math.sin(u) * R);
    }
    g.setAttribute("position", new THREE.Float32BufferAttribute(p, 3));
    const m = new THREE.Points(g, new THREE.PointsMaterial({ color: 0xffffff, size: 1.6, sizeAttenuation: false, transparent: true, fog: false, depthWrite: false }));
    m.visible = false; scene.add(m); return m;
  })();
  // the sky: a dome, from the colour at the horizon to that at the zenith
  const SKY = { day: [0x86a9c6, 0xd0dbe2], dusk: [0x34426a, 0xe2a17a], night: [0x040814, 0x0f1a2e] };
  const dome = new THREE.Mesh(new THREE.SphereGeometry(950, 32, 16), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { uZen: { value: new THREE.Color() }, uHor: { value: new THREE.Color() } },
    vertexShader: `varying vec3 vP; void main() { vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: `uniform vec3 uZen, uHor; varying vec3 vP; void main() { float h = clamp(normalize(vP).y, 0.0, 1.0);
      gl_FragColor = vec4(mix(uHor, uZen, pow(h, 0.55)), 1.0);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }`,
  }));
  dome.renderOrder = -1; scene.add(dome);
  if (layer) { for (const o of [dome, stars]) o.layers.set(layer); for (const o of [sun, hemi, amb, moon]) o.layers.enable(layer); }
  const lightState = { amb: new THREE.Color(), ceil: new THREE.Color(), sky: new THREE.Color(), sun: new THREE.Color(), lamps: 0 };
  const lampHooks = [];
  function setLight(el) {
    const d = sm(-6, 10, el), s = sm(-1, 6, el), night = 1 - sm(-8, 1, el);
    sun.intensity = 2.6 * s;
    sun.color.set(0xff8a48).lerp(new THREE.Color(0xfff0d8), sm(2, 30, el));
    hemi.intensity = 0.06 + 1.19 * d;
    hemi.color.set(0x44557d).lerp(new THREE.Color(0xe8eef2), d);
    hemi.groundColor.set(0x17140f).lerp(new THREE.Color(0xb09878), d);
    amb.intensity = 0.025 + 0.425 * d;
    moon.intensity = 0.22 * night;
    const bg = COL.night.clone().lerp(COL.dusk, sm(-12, -2, el)).lerp(COL.day, sm(0, 14, el));
    scene.background.copy(bg); scene.fog.color.copy(bg);
    const mixC = i => new THREE.Color(SKY.night[i]).lerp(new THREE.Color(SKY.dusk[i]), sm(-12, -2, el)).lerp(new THREE.Color(SKY.day[i]), sm(0, 14, el));
    dome.material.uniforms.uZen.value.copy(mixC(0)); dome.material.uniforms.uHor.value.copy(mixC(1));
    dome.position.copy(camera.position);
    stars.visible = el < -3; stars.material.opacity = 1 - sm(-12, -3, el);
    renderer.toneMappingExposure = 1.05 + 0.45 * (1 - d);
    lightState.lamps = 1 - sm(-4, 4, el);
    // for the water's own shading
    lightState.amb.setRGB(0.46, 0.5, 0.53).multiplyScalar(0.06 + 0.94 * d).add(new THREE.Color(0.13, 0.07, 0.03).multiplyScalar(lightState.lamps));
    lightState.ceil.setRGB(0.34, 0.29, 0.23).multiplyScalar(0.05 + 0.95 * d).add(new THREE.Color(0.10, 0.055, 0.025).multiplyScalar(lightState.lamps));
    lightState.sky.copy(bg);
    lightState.sun.copy(sun.color).multiplyScalar(s);
    for (const f of lampHooks) f();
  }
  function setTime(day = sunAt.day, hour = sunAt.hour) {
    const S_ = solar(day, hour, state.lat);
    Object.assign(sunAt, { day, hour }, S_);
    const a = S_.az * RAD, e = Math.max(S_.el, -10) * RAD;
    place(new THREE.Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), -Math.cos(a) * Math.cos(e)));
    setLight(S_.el);
    document.getElementById("day").value = day; document.getElementById("hour").value = hour;
    document.getElementById("day-l").textContent = dateOf(day);
    document.getElementById("hour-l").textContent = hm(hour);
    document.getElementById("sun-l").textContent = S_.el > -0.8
      ? `太陽の高さ ${S_.el.toFixed(0)}°、方位 ${S_.az.toFixed(0)}°（北から時計回り）。${romanHour(hour, S_.rise, S_.set)}。日の出 ${hm(S_.rise)}、日の入り ${hm(S_.set)}`
      : `夜（太陽は地平線の下 ${(-S_.el).toFixed(0)}°）。${romanHour(hour, S_.rise, S_.set)}${nightNote}`;
  }
  document.getElementById("day").oninput = e => setTime(+e.target.value, undefined);
  document.getElementById("hour").oninput = e => setTime(undefined, +e.target.value);
  const playing = { on: false };
  document.getElementById("play").onclick = e => { playing.on = !playing.on; e.target.textContent = playing.on ? "■ 止める" : "▶ 時間を進める"; };
  document.querySelectorAll("[data-t]").forEach(b => b.onclick = () => {
    const t = b.dataset.t; setTime(undefined, t === "dusk" ? sunAt.set + 0.35 : +t);
  });
  function tick(dt) {
    if (playing.on) setTime(undefined, (sunAt.hour + dt * 0.25) % 24);   // an hour in 4 seconds
    dome.position.copy(camera.position); stars.position.copy(camera.position);
  }
  const state = { lat: 36.61, sunAt, setTime, lightState, lampHooks, tick };
  return state;
}
