import { Canvas } from "@react-three/fiber";
import { useCallback, useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { Loaded, loadAll } from "../load";
import { Overlay } from "../Overlay";
import { World } from "../Scene";
import { DATE, DEFAULT_VIEW, DURATION_S, FPS, SEASONS, Season, View, setSeason, shipPose, toLonLat, voyageClock } from "../timeline";

// The atlas opens the player with ?season=summer|equinox|winter (the season chosen for its overland trip).
setSeason((new URLSearchParams(location.search).get("season") as Season) || "summer");

const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));
const wrap = (a: number) => Math.atan2(Math.sin(a), Math.cos(a));
const mmss = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

function sideName(yaw: number) {
  const d = ((yaw * 180) / Math.PI + 360) % 360;
  if (d < 22.5 || d >= 337.5) return "前方（船首）";
  if (d < 67.5) return "右前方";
  if (d < 112.5) return "右舷";
  if (d < 157.5) return "右後方";
  if (d < 202.5) return "後方（船尾）";
  if (d < 247.5) return "左後方";
  if (d < 292.5) return "左舷";
  return "左前方";
}

function Compass({ yaw, heading }: { yaw: number; heading: number }) {
  // Dial shows the ship (fixed, bow up) and the viewing direction; N arrow rotates with the course.
  const bearing = (heading * 180) / Math.PI; // course, degrees clockwise from north
  return (
    <div style={{ position: "absolute", left: 18, top: 18, display: "flex", alignItems: "center", gap: 10, pointerEvents: "none",
      color: "#fff8e6", textShadow: "0 1px 3px rgba(0,0,0,.8)", fontSize: 13 }}>
      <svg width="64" height="64" viewBox="-32 -32 64 64" style={{ filter: "drop-shadow(0 1px 2px rgba(0,0,0,.6))" }}>
        <circle r="30" fill="rgba(24,19,13,.55)" stroke="rgba(255,248,230,.5)" />
        <path d="M0,-14 C5,-8 5,8 3,13 L-3,13 C-5,8 -5,-8 0,-14Z" fill="#c9a26a" />
        <g transform={`rotate(${(yaw * 180) / Math.PI})`}>
          <path d="M0,0 L-11,-26 A28,28 0 0 1 11,-26 Z" fill="rgba(255,243,196,.35)" />
        </g>
        <g transform={`rotate(${-bearing})`}>
          <text y="-20" textAnchor="middle" fontSize="10" fill="#e06a4e" fontWeight="700">N</text>
        </g>
      </svg>
      <div>
        <div style={{ fontWeight: 600 }}>{sideName(yaw)}を見ている</div>
        <div style={{ opacity: 0.85 }}>針路 {Math.round((bearing + 360) % 360)}°</div>
      </div>
    </div>
  );
}

function App() {
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [t, setT] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [rate, setRate] = useState(1);
  const [season, setSeasonState] = useState<Season>(DATE.season);
  const chooseSeason = (k: Season) => { setSeason(k); setSeasonState(k); };
  const [view, setView] = useState<View>(DEFAULT_VIEW);
  const [size, setSize] = useState({ w: 1280, h: 720 });
  const stage = useRef<HTMLDivElement>(null);
  const drag = useRef<{ x: number; y: number } | null>(null);
  const lastPost = useRef(0);

  useEffect(() => {
    loadAll((n) => `data/${n}`).then((l) => { setLoaded(l); setPlaying(true); }).catch((e) => setErr(String(e)));
  }, []);

  useEffect(() => {
    const el = stage.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // Playback clock.
  useEffect(() => {
    if (!playing) return;
    let raf = 0, prev = performance.now();
    const tick = (now: number) => {
      const dt = (now - prev) / 1000; prev = now;
      setT((v) => {
        const n = v + dt * rate;
        if (n >= DURATION_S) { setPlaying(false); return DURATION_S; }
        return n;
      });
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing, rate]);

  // Tell the atlas (parent window) where the ship is, ~5 times a second.
  useEffect(() => {
    if (!loaded || window.parent === window) return;
    const now = performance.now();
    if (now - lastPost.current < 200 && playing) return;
    lastPost.current = now;
    const { s } = voyageClock(loaded.data, t * FPS);
    const p = shipPose(loaded.data.route, s);
    const ll = toLonLat(p.x, p.z, loaded.data.grid);
    const course = (Math.atan2(p.dx, -p.dz) * 180) / Math.PI;
    window.parent.postMessage({ source: "voyage-player", lon: ll.lon, lat: ll.lat, course,
      look: course + (view.yaw * 180) / Math.PI, t }, "*");
  }, [t, loaded, view.yaw, playing]);

  const look = useCallback((dyaw: number, dpitch: number) =>
    setView((v) => ({ ...v, yaw: wrap(v.yaw + dyaw), pitch: clamp(v.pitch + dpitch, -1.2, 1.2) })), []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.code === "Space") { e.preventDefault(); setPlaying((p) => !p); }
      else if (e.key === "ArrowLeft") look(-0.12, 0);
      else if (e.key === "ArrowRight") look(0.12, 0);
      else if (e.key === "ArrowUp") look(0, 0.08);
      else if (e.key === "ArrowDown") look(0, -0.08);
      else if (e.key === "f") setView(DEFAULT_VIEW);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [look]);

  const onDown = (e: React.PointerEvent) => { drag.current = { x: e.clientX, y: e.clientY }; (e.target as Element).setPointerCapture(e.pointerId); };
  const onMove = (e: React.PointerEvent) => {
    if (!drag.current) return;
    const k = ((view.fov * Math.PI) / 180) / size.h; // one screen height = one vertical fov
    look(-(e.clientX - drag.current.x) * k, (e.clientY - drag.current.y) * k); // grab-and-drag the scenery
    drag.current = { x: e.clientX, y: e.clientY };
  };
  const onUp = () => { drag.current = null; };
  const onWheel = (e: React.WheelEvent) => setView((v) => ({ ...v, fov: clamp(v.fov * Math.exp(e.deltaY * 0.001), 15, 85) }));

  const frame = t * FPS;
  const heading = loaded ? (() => { const { s } = voyageClock(loaded.data, frame); const p = shipPose(loaded.data.route, s); return Math.atan2(p.dx, -p.dz); })() : 0;

  return (
    <div style={{ position: "fixed", inset: 0, display: "flex", flexDirection: "column", background: "#1b1712" }}>
      <div ref={stage} style={{ position: "relative", flex: 1, cursor: drag.current ? "grabbing" : "grab", touchAction: "none" }}
        onPointerDown={onDown} onPointerMove={onMove} onPointerUp={onUp} onPointerCancel={onUp} onWheel={onWheel}
        onDoubleClick={() => setView(DEFAULT_VIEW)}>
        {loaded && (
          <>
            <Canvas gl={{ antialias: true, logarithmicDepthBuffer: true }} dpr={[1, 2]} camera={{ fov: 60, near: 0.3, far: 500000 }}>
              <World data={loaded.data} hm={loaded.hm} palaeo={loaded.palaeo} frame={frame} view={view} />
            </Canvas>
            <Overlay data={loaded.data} frame={frame} width={size.w} height={size.h} view={view} interactive />
            <Compass yaw={view.yaw} heading={heading} />
          </>
        )}
        {!loaded && <div className="msg">{err ? `読み込みに失敗しました: ${err}` : "地形と航路を読み込んでいます…"}</div>}
      </div>
      <div className="bar">
        <button onClick={() => { if (t >= DURATION_S) setT(0); setPlaying(!playing); }} title="再生／一時停止（スペース）">{playing ? "❚❚" : "▶"}</button>
        <input type="range" min={0} max={DURATION_S} step={0.05} value={t} onChange={(e) => setT(+e.target.value)} />
        <span className="time">{mmss(t)} / {mmss(DURATION_S)}</span>
        <select value={rate} onChange={(e) => setRate(+e.target.value)} title="再生速度">
          {[0.5, 1, 2, 4].map((r) => <option key={r} value={r}>{r}×</option>)}
        </select>
        <select value={season} onChange={(e) => chooseSeason(e.target.value as Season)} title="季節（日の出の時刻と太陽の高さが変わる）">
          {(Object.keys(SEASONS) as Season[]).map((k) => <option key={k} value={k}>{SEASONS[k].ja}</option>)}
        </select>
        <button onClick={() => setView(DEFAULT_VIEW)} title="前を向く（F／ダブルクリック）">前を向く</button>
        <span className="hint">ドラッグで360°見回す · ホイールでズーム · ←→↑↓でも操作可</span>
      </div>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
