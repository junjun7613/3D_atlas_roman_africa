import { julianDayJulianCalendar, sunPosition, sunriseUT } from "./astro";

export type RoutePt = { lon: number; lat: number; x: number; z: number; s: number };
export type Scene = {
  grid: { n: number; west: number; east: number; south: number; north: number; widthM: number; heightM: number; lon0: number; lat0: number };
  route: RoutePt[];
  routeLengthM: number;
  places: { id: string; title: string; x: number; z: number; y: number; major: boolean }[];
};

export const FPS = 30;
export const DURATION_S = 150;
export const HOLD_START = 5;      // seconds in harbour before sailing
export const HOLD_END = 9;        // seconds at Utica after arrival
export const EXAGGERATION = 1.6;  // vertical exaggeration of land

// Assumptions shown on screen.
export const SPEED_KN = 4.5;      // average merchant-ship speed with fair wind (Casson 1951)
// Hypothetical day of the voyage, by season. The sun is computed for AD 150 (Julian calendar), whose
// solstices and equinoxes fall on these dates; the year itself is not part of the assumption (the bay is
// the Roman-period reconstruction, 4th c. BC – 6th c. AD).
export const SEASONS = {
  summer: { ja: "夏至", month: 6, day: 24 },
  equinox: { ja: "春分・秋分", month: 3, day: 22 },
  winter: { ja: "冬至", month: 12, day: 22 },
} as const;
export type Season = keyof typeof SEASONS;
export const DATE = { year: 150, month: 6, day: 24, season: "summer" as Season };
export function setSeason(k: Season) {
  if (!SEASONS[k]) return;
  DATE.season = k; DATE.month = SEASONS[k].month; DATE.day = SEASONS[k].day;
}
export const DEPART_AFTER_SUNRISE_H = 0.5;

const KN = 1852 / 3600;

export function localX(lon: number, g: Scene["grid"]) { return (lon - g.lon0) * 111320 * Math.cos(g.lat0 * Math.PI / 180); }
export function localZ(lat: number, g: Scene["grid"]) { return -(lat - g.lat0) * 110950; }

/** Ship progress along the route (0..1): accelerate and decelerate gently instead of a velocity step. */
const RAMP_S = 4;
function easedProgress(t: number) {
  const T = DURATION_S - HOLD_START - HOLD_END;
  const u = Math.min(T, Math.max(0, t - HOLD_START));
  const vmax = 1 / (T - RAMP_S); // trapezoidal velocity profile, area 1
  if (u < RAMP_S) return 0.5 * vmax * u * u / RAMP_S;
  if (u > T - RAMP_S) { const r = T - u; return 1 - 0.5 * vmax * r * r / RAMP_S; }
  return vmax * (u - RAMP_S / 2);
}

export function voyageClock(scene: Scene, frame: number) {
  const t = frame / FPS;
  const p = easedProgress(t);
  const voyageSeconds = scene.routeLengthM / (SPEED_KN * KN);
  const g = scene.grid;
  const jd0 = julianDayJulianCalendar(DATE.year, DATE.month, DATE.day);
  const sunrise = sunriseUT(jd0, g.lat0, g.lon0);
  const departUT = sunrise + DEPART_AFTER_SUNRISE_H;
  const ut = departUT + (p * voyageSeconds) / 3600;
  const sun = sunPosition(jd0 + ut / 24, g.lat0, g.lon0);
  const solarHours = (ut + g.lon0 / 15 + 24) % 24; // local mean solar time
  return { t, p, s: p * scene.routeLengthM, voyageSeconds, ut, sun, solarHours, sunriseSolar: (sunrise + g.lon0 / 15 + 24) % 24 };
}

export function routeAt(route: RoutePt[], s: number) {
  // binary search: route is sorted by s
  let lo = 0, hi = route.length - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (route[m].s < s) lo = m; else hi = m; }
  const a = route[lo], b = route[hi];
  const f = b.s === a.s ? 0 : Math.min(1, Math.max(0, (s - a.s) / (b.s - a.s)));
  return { x: a.x + (b.x - a.x) * f, z: a.z + (b.z - a.z) * f };
}

/**
 * The least-cost route comes off an ~80 m raster grid and zig-zags; using it raw makes the
 * heading jump 0.5-0.9 deg per frame, which a camera far from the ship amplifies into a
 * visible shake. Resample to 10 m and Gaussian-smooth the positions (sigma 120 m) once.
 */
export function smoothRoute(scene: Scene): Scene {
  if ((scene as any)._smoothed) return scene;
  const r = scene.route, len = r[r.length - 1].s, step = 10;
  const pts: { x: number; z: number }[] = [];
  for (let s = 0; s <= len; s += step) pts.push(routeAt(r, s));
  pts.push(routeAt(r, len));
  const sigma = 12, k = 3 * sigma; // in samples (120 m)
  const w = Array.from({ length: 2 * k + 1 }, (_, i) => Math.exp(-((i - k) ** 2) / (2 * sigma * sigma)));
  const sm = pts.map((_, i) => {
    let x = 0, z = 0, ws = 0;
    for (let j = -k; j <= k; j++) {
      const q = pts[Math.min(pts.length - 1, Math.max(0, i + j))];
      x += q.x * w[j + k]; z += q.z * w[j + k]; ws += w[j + k];
    }
    return { x: x / ws, z: z / ws };
  });
  sm[0] = pts[0]; sm[sm.length - 1] = pts[pts.length - 1];
  let s = 0;
  const g = scene.grid;
  const route: RoutePt[] = sm.map((p, i) => {
    if (i > 0) s += Math.hypot(p.x - sm[i - 1].x, p.z - sm[i - 1].z);
    return { ...toLonLat(p.x, p.z, g), x: p.x, z: p.z, s };
  });
  return { ...scene, route, routeLengthM: s, _smoothed: true } as Scene;
}

export function toLonLat(x: number, z: number, g: Scene["grid"]) {
  return { lon: g.lon0 + x / (111320 * Math.cos(g.lat0 * Math.PI / 180)), lat: g.lat0 - z / 110950 };
}

export function shipPose(route: RoutePt[], s: number) {
  const len = route[route.length - 1].s;
  const p = routeAt(route, Math.min(s, len));
  const back = routeAt(route, Math.max(0, s - 60));
  const ahead = routeAt(route, Math.min(len, s + 60));
  let dx = ahead.x - back.x, dz = ahead.z - back.z;
  const n = Math.hypot(dx, dz) || 1;
  dx /= n; dz /= n;
  return { x: p.x, z: p.z, dx, dz };
}

/** Gentle swell motion of the ship (radians); the deck camera rides with it. */
export function shipMotion(frame: number) {
  return { roll: Math.sin(frame / 41) * 0.025 + Math.sin(frame / 17) * 0.006, pitch: Math.sin(frame / 29) * 0.012 };
}

/** Where the viewer looks, relative to the bow: yaw (rad, + = to starboard/right), pitch (rad, + = up), fov (deg). */
export type View = { yaw: number; pitch: number; fov: number };
export const DEFAULT_VIEW: View = { yaw: 0, pitch: -0.04, fov: 60 };

// Eye position on the ship, in metres in the ship frame (+z = bow). The model is ~30 m long after scaling.
export const DECK_EYE = { back: 8, up: 3.6, side: 1.4 }; // ~1.9 m above the after deck, a little to starboard of the mast line

/** A fixed viewpoint on the deck near the stern, as in Eostrata; the viewer can look around 360 deg. */
export function cameraPose(scene: Scene, frame: number, view: View = DEFAULT_VIEW) {
  const { s } = voyageClock(scene, frame);
  const ship = shipPose(scene.route, s);
  const { roll, pitch: shipPitch } = shipMotion(frame);
  // starboard (right) unit vector is (-dz, dx)
  const pos = { x: ship.x - ship.dx * DECK_EYE.back - ship.dz * DECK_EYE.side, y: DECK_EYE.up + Math.sin(frame / 29) * 0.25,
    z: ship.z - ship.dz * DECK_EYE.back + ship.dx * DECK_EYE.side };
  const heading = Math.atan2(ship.dx, ship.dz);
  // three.js: x east, z south; heading measured so that (sin h, cos h) = (dx, dz). Turning right = clockwise seen from above.
  const yaw = heading - view.yaw;
  const pitch = view.pitch + shipPitch;
  const dir = { x: Math.sin(yaw) * Math.cos(pitch), y: Math.sin(pitch), z: Math.cos(yaw) * Math.cos(pitch) };
  const look = { x: pos.x + dir.x * 1000, y: pos.y + dir.y * 1000, z: pos.z + dir.z * 1000 };
  // Roll tilts the camera's up vector around the view axis (approximation: full roll when looking forward).
  const rollView = roll * Math.cos(view.yaw);
  return { pos, look, fov: view.fov, roll: rollView, heading };
}

export function formatSolar(h: number) {
  const hh = Math.floor(h), mm = Math.floor((h - hh) * 60);
  return `${String(hh).padStart(2, "0")}:${String(mm).padStart(2, "0")}`;
}
