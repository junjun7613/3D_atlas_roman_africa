import * as THREE from "three";
import { AbsoluteFill, interpolate } from "remotion";
import { applyCamera } from "./Scene";
import { DATE, SEASONS, DEFAULT_VIEW, DURATION_S, EXAGGERATION, FPS, SPEED_KN, Scene, View, formatSolar, voyageClock } from "./timeline";

const FONT = `"Hiragino Sans", "Hiragino Kaku Gothic ProN", "Noto Sans JP", sans-serif`;
const SERIF = `"Palatino", "Hiragino Mincho ProN", serif`;

// On-screen placards: [start s, end s, heading, body, source]
type Placard = [number, number, string, string | (() => string), string];
const PLACARDS: Placard[] = [
  [9, 22, "カルタゴの港を出る",
    "円形の軍港と長方形の商港の形は、現在の地形（OpenStreetMap）にも残っている。",
    "Pleiades 836358555（軍港）、458685459（商港）"],
  [24, 38, "仮定：日付・時刻・船速",
    () => `日付は仮定（${SEASONS[DATE.season].ja}のころ。湾はローマ期の復元で、特定の年ではない）。日の出の30分後に出航し、平均${SPEED_KN}ノットで進む。航路は水上の最短に近い経路で、史料にもとづく航路ではない。`,
    "船速: Casson 1951, TAPA 82（順風時の商船）／太陽位置: Meeus, Astronomical Algorithms"],
  [47, 60, "アポロンの岬",
    "湾の北の入口を示すのがアポロンの岬（現在のファリナ岬）。ここからウティカ湾に入る。",
    "Pleiades 315120 Pulchri/Apollinis Pr."],
  [86, 100, "ここから先の海は、いまは陸地",
    "メジェルダ川（古代のバグラダス川）の土砂が湾を埋め、海岸線は3千年で約10km前進した。ローマ期の湾の範囲は模式図からの復元で、位置の誤差は約500m。",
    "Delile et al. 2015, Geoarchaeology 30, 図7B／Pleuger et al. 2019, QSR 220"],
  [101, 112, "白い点線：復元範囲の境界",
    "この外側は復元していない（現代の海岸線のまま）。境界が直線なのは、元の図の枠によるもの。",
    "palaeo_utica.geojson（本プロジェクト作成）"],
  [116, 132, "海の回廊",
    "港はウティカ岬の北西にあり、デルタ北部の西側を通る細い海の回廊で外海とつながっていた可能性が高い。回廊はローマ期に狭まり、後5世紀前半〜6世紀半ばに消えた。",
    "Delile et al. 2015; Pleuger et al. 2019, Quat. Int. 511"],
  [141, 150, "ウティカ",
    "いま、この岬の先端は海岸から約10km内陸にある。",
    "Pleiades 315248; Pleuger et al. 2019, QSR 220"],
];

function project(cam: THREE.PerspectiveCamera, x: number, y: number, z: number, w: number, h: number) {
  const v = new THREE.Vector3(x, y, z).project(cam);
  if (v.z > 1 || v.z < -1) return null;
  return { x: (v.x * 0.5 + 0.5) * w, y: (-v.y * 0.5 + 0.5) * h };
}

export function Overlay({ data, frame, width, height, view = DEFAULT_VIEW, interactive = false }:
  { data: Scene; frame: number; width: number; height: number; view?: View; interactive?: boolean }) {
  const t = frame / FPS;
  const clock = voyageClock(data, frame);
  const cam = new THREE.PerspectiveCamera();
  applyCamera(cam, data, frame, view, width / height);
  const c = { pos: cam.position };

  const placed: { x: number; y: number }[] = [];
  const ordered = [...data.places].sort((a, b) => Number(b.major) - Number(a.major));
  const labels = ordered.map((p) => {
    const d = Math.hypot(p.x - c.pos.x, p.z - c.pos.z);
    const landmark = p.major || p.id === "315120"; // Apollinis Pr. is a landmark seen from far
    const maxD = landmark ? 40000 : 14000;
    if (d > maxD) return null;
    const s = project(cam, p.x, p.y * EXAGGERATION + 30, p.z, width, height);
    if (!s || s.x < 0 || s.x > width || s.y < 0 || s.y > height) return null;
    if (placed.some((q) => Math.abs(q.x - s.x) < 150 && Math.abs(q.y - s.y) < 34)) return null; // avoid overlaps
    placed.push(s);
    const op = Math.min(1, (maxD - d) / 3000);
    return (
      <div key={p.id} style={{ position: "absolute", left: s.x, top: s.y, transform: "translate(-50%, -100%)", opacity: op, textAlign: "center" }}>
        <div style={{ font: `${p.major ? 600 : 500} ${p.major ? 22 : 16}px ${SERIF}`, color: "#fff8e6", textShadow: "0 1px 3px rgba(0,0,0,.85)", whiteSpace: "nowrap" }}>{p.title}</div>
        <div style={{ width: 1, height: 18, background: "rgba(255,248,230,.7)", margin: "2px auto 0" }} />
      </div>
    );
  });

  const placard = PLACARDS.find(([a, b]) => t >= a && t < b);
  const pOpacity = placard ? interpolate(t, [placard[0], placard[0] + 0.8, placard[1] - 0.8, placard[1]], [0, 1, 1, 0]) : 0;

  const titleOpacity = interpolate(t, [0.5, 1.5, 7, 8.5], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const endOpacity = interpolate(t, [DURATION_S - 3.5, DURATION_S - 2.5], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const remainingKm = Math.max(0, (data.routeLengthM - clock.s) / 1000);

  return (
    <AbsoluteFill style={{ fontFamily: FONT, color: "#fff8e6", pointerEvents: "none", overflow: "hidden" }}>
      {labels}

      {/* Title */}
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", opacity: titleOpacity, background: `rgba(10,8,5,${0.35 * titleOpacity})` }}>
        <div style={{ font: `600 54px ${SERIF}`, letterSpacing: "0.04em", textShadow: "0 2px 8px rgba(0,0,0,.6)" }}>CARTHAGO → UTICA</div>
        <div style={{ fontSize: 24, marginTop: 10, textShadow: "0 1px 4px rgba(0,0,0,.7)" }}>ローマ期アフリカの一日の航海（試作版）</div>
      </AbsoluteFill>

      {/* HUD */}
      <div style={{ position: "absolute", right: 36, top: 30, textAlign: "right", textShadow: "0 1px 3px rgba(0,0,0,.8)" }}>
        <div style={{ font: `600 40px ${SERIF}`, fontVariantNumeric: "tabular-nums" }}>{formatSolar(clock.solarHours)}</div>
        <div style={{ fontSize: 15, opacity: 0.9 }}>地方平均太陽時 · 太陽高度 {clock.sun.altitude.toFixed(1)}°</div>
        <div style={{ fontSize: 15, opacity: 0.9, marginTop: 4 }}>ウティカまで {remainingKm.toFixed(1)} km</div>
      </div>

      {/* Placard */}
      {placard && (
        <div style={{ position: "absolute", left: 40, bottom: 44, width: 640, opacity: pOpacity,
          background: "rgba(24,19,13,.78)", borderLeft: "4px solid #d9a441", padding: "16px 20px", borderRadius: 4 }}>
          <div style={{ fontSize: 26, fontWeight: 600, marginBottom: 6 }}>{placard[2]}</div>
          <div style={{ fontSize: 19, lineHeight: 1.6 }}>{typeof placard[3] === "function" ? placard[3]() : placard[3]}</div>
          <div style={{ fontSize: 14, color: "#cdbb98", marginTop: 8 }}>典拠: {placard[4]}</div>
        </div>
      )}

      {/* Credits */}
      <AbsoluteFill style={{ justifyContent: "center", alignItems: "center", opacity: endOpacity, background: `rgba(10,8,5,${0.85 * endOpacity})` }}>
        <div style={{ width: 900, fontSize: 17, lineHeight: 1.8, color: "#e9dcc2" }}>
          <div style={{ font: `600 30px ${SERIF}`, color: "#fff8e6", marginBottom: 12 }}>データと典拠</div>
          地形: AWS Terrain Tiles（SRTM ほか）· 現代の水域: OpenStreetMap contributors（ODbL, OpenFreeMap / OpenMapTiles）<br />
          地名: Pleiades（CC BY 3.0）· ローマ期のウティカ湾: Delile et al. 2015, Geoarchaeology 30: 291–306, 図7B から作成<br />
          太陽位置: Meeus, Astronomical Algorithms · 船速: Casson 1951, TAPA 82 · 日付と航路は仮定
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
}
