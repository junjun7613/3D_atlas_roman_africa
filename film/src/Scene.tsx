import { useThree } from "@react-three/fiber";
import { useMemo } from "react";
import * as THREE from "three";
import { Sky } from "three/addons/objects/Sky.js";
import { DEFAULT_VIEW, EXAGGERATION, Scene as SceneData, View, cameraPose, localX, localZ, shipMotion, shipPose, voyageClock } from "./timeline";

export type Heightmap = { n: number; h: Float32Array; water: Uint8Array };
type Palaeo = { features: { geometry: any; properties: { kind: string } }[] };

const TERRAIN_SEG = 511;

function landColor(e: number, out: THREE.Color) {
  const stops: [number, string][] = [[0, "#cdb98c"], [40, "#c2aa78"], [150, "#a98f62"], [350, "#8a7350"], [600, "#6f5d45"]];
  let i = 1;
  while (i < stops.length - 1 && stops[i][0] < e) i++;
  const [e0, c0] = stops[i - 1], [e1, c1] = stops[i];
  const f = Math.min(1, Math.max(0, (e - e0) / (e1 - e0)));
  return out.set(c0).lerp(new THREE.Color(c1), f);
}

function Terrain({ data, hm }: { data: SceneData; hm: Heightmap }) {
  const geom = useMemo(() => {
    const { widthM, heightM } = data.grid;
    const g = new THREE.PlaneGeometry(widthM, heightM, TERRAIN_SEG, TERRAIN_SEG);
    g.rotateX(-Math.PI / 2); // plane now in x/z, +z = south, matching scene.json
    const pos = g.attributes.position as THREE.BufferAttribute;
    const colors = new Float32Array(pos.count * 3);
    const c = new THREE.Color();
    const sea = new THREE.Color("#3b6f86");
    for (let k = 0; k < pos.count; k++) {
      const i = Math.floor(k / (TERRAIN_SEG + 1)), j = k % (TERRAIN_SEG + 1);
      const gi = Math.round((i / TERRAIN_SEG) * (hm.n - 1)), gj = Math.round((j / TERRAIN_SEG) * (hm.n - 1));
      const e = hm.h[gi * hm.n + gj];
      const wet = hm.water[gi * hm.n + gj] > 0;
      pos.setY(k, wet ? Math.min(e, -2) * 2 : Math.max(e, 0) * EXAGGERATION + 3); // land kept 3 m above the water plane
      (wet ? sea : landColor(e, c)).toArray(colors, k * 3);
    }
    g.setAttribute("color", new THREE.BufferAttribute(colors, 3));
    g.computeVertexNormals();
    return g;
  }, [data, hm]);
  return (
    <mesh geometry={geom} receiveShadow>
      <meshStandardMaterial vertexColors roughness={0.95} metalness={0} />
    </mesh>
  );
}

/** Tileable ripple normal map built from a few sine waves (no external texture needed). */
function rippleNormals(size = 256) {
  const data = new Uint8Array(size * size * 4);
  const waves = [[3, 1, 1.0], [-2, 4, 0.7], [5, -3, 0.5], [7, 6, 0.3], [-9, 5, 0.25], [11, -10, 0.15]]; // integer wavenumbers keep it tileable
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    let gx = 0, gy = 0;
    for (const [kx, ky, a] of waves) {
      const ph = (2 * Math.PI * (kx * x + ky * y)) / size;
      const c = Math.cos(ph) * a;
      gx += c * kx; gy += c * ky;
    }
    const nx = -gx * 0.05, ny = -gy * 0.05, nz = 1;
    const l = Math.hypot(nx, ny, nz);
    const k = (y * size + x) * 4;
    data[k] = (nx / l * 0.5 + 0.5) * 255; data[k + 1] = (ny / l * 0.5 + 0.5) * 255; data[k + 2] = (nz / l * 0.5 + 0.5) * 255; data[k + 3] = 255;
  }
  const t = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true;
  t.anisotropy = 8;
  t.needsUpdate = true;
  return t;
}

function Water({ data, frame }: { data: SceneData; frame: number }) {
  const { mat, mat2 } = useMemo(() => {
    const n1 = rippleNormals(), n2 = rippleNormals();
    const span = data.grid.widthM * 3;
    n1.repeat.set(span / 37, span / 37); n2.repeat.set(span / 113, span / 113);
    const mk = (n: THREE.Texture, o: number) => new THREE.MeshPhongMaterial({
      color: "#2f6c8f", specular: "#e8f0f4", shininess: 90, normalMap: n, normalScale: new THREE.Vector2(0.6, 0.6),
      transparent: true, opacity: o, depthWrite: o === 0.9,
    });
    return { mat: mk(n1, 0.9), mat2: mk(n2, 0.35) };
  }, [data]);
  const t = frame / 30;
  (mat.normalMap as THREE.Texture).offset.set(t * 0.011, t * 0.017);
  (mat2.normalMap as THREE.Texture).offset.set(-t * 0.004, t * 0.006);
  return (
    <>
      <mesh rotation-x={-Math.PI / 2} material={mat}>
        <planeGeometry args={[data.grid.widthM * 3, data.grid.heightM * 3]} />
      </mesh>
      <mesh rotation-x={-Math.PI / 2} position-y={0.02} material={mat2}>
        <planeGeometry args={[data.grid.widthM * 3, data.grid.heightM * 3]} />
      </mesh>
    </>
  );
}

/**
 * A generic Roman round-hulled merchantman (~24 m), not a reconstruction of a specific wreck:
 * lofted elliptical sections, sheer rising to bow and stern, single square sail, two quarter rudders.
 */
const SHIP = { L: 24, B: 7, freeboard: 1.6, sheer: 1.1, draft: 1.8, deckDrop: 0.55, mastZ: 2, mastH: 15 };

export function deckHeight(u: number) { return SHIP.freeboard + SHIP.sheer * u * u - SHIP.deckDrop; }

function buildHull() {
  const N = 48, M = 12;
  const pos: number[] = [], idx: number[] = [];
  const deckPos: number[] = [], deckIdx: number[] = [];
  for (let i = 0; i <= N; i++) {
    const u = -1 + (2 * i) / N; // -1 stern, +1 bow
    const z = (u * SHIP.L) / 2;
    const e = u > 0 ? 1.8 : 2.4; // finer bow, fuller stern
    const b = (SHIP.B / 2) * Math.sqrt(Math.max(0, 1 - Math.abs(u) ** e));
    const top = SHIP.freeboard + SHIP.sheer * u * u;
    const keel = -SHIP.draft * (1 - 0.35 * u * u);
    for (let k = 0; k <= M; k++) {
      const th = (Math.PI * k) / M;
      pos.push(-b * Math.cos(th), top - (top - keel) * Math.sin(th), z);
    }
    const dy = top - SHIP.deckDrop;
    deckPos.push(-b * 0.96, dy, z, b * 0.96, dy, z);
    if (i < N) {
      for (let k = 0; k < M; k++) {
        const a = i * (M + 1) + k, c = a + M + 1;
        idx.push(a, c, a + 1, a + 1, c, c + 1);
      }
      const d = i * 2;
      deckIdx.push(d, d + 2, d + 1, d + 1, d + 2, d + 3);
    }
  }
  const hull = new THREE.BufferGeometry();
  hull.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  hull.setIndex(idx); hull.computeVertexNormals();
  const deck = new THREE.BufferGeometry();
  deck.setAttribute("position", new THREE.Float32BufferAttribute(deckPos, 3));
  deck.setIndex(deckIdx); deck.computeVertexNormals();
  // Billowed square sail, 11 m x 8 m.
  const sail = new THREE.PlaneGeometry(11, 8, 16, 8);
  const sp = sail.attributes.position as THREE.BufferAttribute;
  for (let k = 0; k < sp.count; k++) {
    const x = sp.getX(k) / 5.5, y = sp.getY(k) / 4;
    sp.setZ(k, 1.3 * (1 - x * x) * (0.6 + 0.4 * (1 - y * y)));
  }
  sail.computeVertexNormals();
  // Goose-neck sternpost: a quarter torus.
  const stern = new THREE.TorusGeometry(0.75, 0.16, 8, 16, Math.PI * 1.1);
  return { hull, deck, sail, stern };
}

function Ship({ data, frame }: { data: SceneData; frame: number }) {
  const { s } = voyageClock(data, frame);
  const p = shipPose(data.route, s);
  const heading = Math.atan2(p.dx, p.dz); // rotation about y so that +z of the model points along the course
  const { roll, pitch } = shipMotion(frame);
  const g = useMemo(buildHull, []);
  const wood = "#5b3a22", dark = "#3e2716";
  const sternZ = -SHIP.L / 2, sternTop = SHIP.freeboard + SHIP.sheer;
  return (
    <group position={[p.x, Math.sin(frame / 29) * 0.25, p.z]} rotation={[-pitch, heading, roll]} rotation-order="YXZ">
      <mesh geometry={g.hull}><meshStandardMaterial color={wood} roughness={0.85} side={THREE.DoubleSide} /></mesh>
      <mesh geometry={g.deck}><meshStandardMaterial color="#9b7a55" roughness={0.95} side={THREE.DoubleSide} /></mesh>
      {/* mast and yard */}
      <mesh position={[0, deckHeight(0) + SHIP.mastH / 2, SHIP.mastZ]}><cylinderGeometry args={[0.16, 0.22, SHIP.mastH, 10]} /><meshStandardMaterial color={dark} /></mesh>
      <mesh position={[0, deckHeight(0) + 12.6, SHIP.mastZ + 0.25]} rotation-z={Math.PI / 2}><cylinderGeometry args={[0.1, 0.1, 13, 8]} /><meshStandardMaterial color={dark} /></mesh>
      <mesh geometry={g.sail} position={[0, deckHeight(0) + 8.6, SHIP.mastZ + 0.35]}><meshStandardMaterial color="#efe3c8" side={THREE.DoubleSide} roughness={0.9} /></mesh>
      {/* artemon (small bow spar) */}
      <mesh position={[0, SHIP.freeboard + SHIP.sheer + 1.2, SHIP.L / 2 - 0.6]} rotation-x={0.9}><cylinderGeometry args={[0.1, 0.12, 6, 8]} /><meshStandardMaterial color={dark} /></mesh>
      {/* goose-neck sternpost */}
      <mesh geometry={g.stern} position={[0, sternTop + 0.1, sternZ + 0.3]} rotation-y={Math.PI / 2}><meshStandardMaterial color={dark} /></mesh>
      {/* quarter rudders */}
      {[-1, 1].map((side) => (
        <mesh key={side} position={[side * 2.2, 0.8, sternZ + 0.9]} rotation={[-0.45, 0, side * 0.1]}>
          <boxGeometry args={[0.2, 6.5, 0.7]} /><meshStandardMaterial color={dark} />
        </mesh>
      ))}
    </group>
  );
}

function RouteLine({ data, frame }: { data: SceneData; frame: number }) {
  const { s } = voyageClock(data, frame);
  const line = useMemo(() => {
    const g = new THREE.BufferGeometry().setFromPoints(data.route.map((r) => new THREE.Vector3(r.x, 0.4, r.z)));
    return new THREE.Line(g, new THREE.LineBasicMaterial({ color: "#fff3c4", transparent: true, opacity: 0.85 }));
  }, [data]);
  // Draw only the part already sailed.
  const n = Math.max(0, data.route.findIndex((r) => r.s > s));
  line.geometry.setDrawRange(0, n === 0 && s > 0 ? data.route.length : n);
  return <primitive object={line} />;
}

function PalaeoLines({ data, palaeo }: { data: SceneData; palaeo: Palaeo }) {
  const group = useMemo(() => {
    const g = new THREE.Group();
    for (const f of palaeo.features) {
      const k = f.properties.kind;
      if (k !== "extent" && k !== "shoreline") continue;
      const rings: number[][][] = f.geometry.type === "Polygon" ? f.geometry.coordinates
        : f.geometry.type === "LineString" ? [f.geometry.coordinates] : f.geometry.coordinates;
      for (const r of rings) {
        const geom = new THREE.BufferGeometry().setFromPoints(
          r.map(([lon, lat]) => new THREE.Vector3(localX(lon, data.grid), 0.4, localZ(lat, data.grid))));
        const mat = k === "extent"
          ? new THREE.LineDashedMaterial({ color: "#ffffff", dashSize: 120, gapSize: 120, transparent: true, opacity: 0.6 })
          : new THREE.LineBasicMaterial({ color: "#cfeeff", transparent: true, opacity: 0.7 });
        const line = new THREE.Line(geom, mat);
        if (k === "extent") line.computeLineDistances();
        g.add(line);
      }
    }
    return g;
  }, [data, palaeo]);
  return <primitive object={group} />;
}

function SkyAndLight({ data, frame }: { data: SceneData; frame: number }) {
  const { scene } = useThree();
  const { sun } = voyageClock(data, frame);
  const alt = (sun.altitude * Math.PI) / 180, az = (sun.azimuth * Math.PI) / 180;
  // three.js: x east, y up, z south. Azimuth measured from north clockwise.
  const dir = new THREE.Vector3(Math.cos(alt) * Math.sin(az), Math.sin(alt), -Math.cos(alt) * Math.cos(az));
  const sky = useMemo(() => {
    const s = new Sky();
    s.scale.setScalar(450000);
    const u = s.material.uniforms;
    u.turbidity.value = 4; u.rayleigh.value = 1.6; u.mieCoefficient.value = 0.004; u.mieDirectionalG.value = 0.8;
    return s;
  }, []);
  sky.material.uniforms.sunPosition.value.copy(dir);
  const day = Math.min(1, Math.max(0, (sun.altitude + 2) / 12));
  const fogColor = new THREE.Color("#c9b49a").lerp(new THREE.Color("#d9e4ea"), day);
  scene.fog = new THREE.Fog(fogColor, 9000, 60000);
  return (
    <>
      <primitive object={sky} />
      <directionalLight position={dir.clone().multiplyScalar(20000)} intensity={0.4 + 2.6 * day} color={new THREE.Color("#ffd2a0").lerp(new THREE.Color("#fff8ee"), day)} />
      <hemisphereLight args={["#bcd3e6", "#8a7458", 0.35 + 0.5 * day]} />
    </>
  );
}

export function CameraRig({ data, frame, view }: { data: SceneData; frame: number; view: View }) {
  const { camera } = useThree();
  applyCamera(camera as THREE.PerspectiveCamera, data, frame, view, (camera as THREE.PerspectiveCamera).aspect);
  return null;
}

export function applyCamera(cam: THREE.PerspectiveCamera, data: SceneData, frame: number, view: View, aspect: number) {
  const c = cameraPose(data, frame, view);
  cam.position.set(c.pos.x, c.pos.y, c.pos.z);
  cam.up.set(0, 1, 0);
  cam.lookAt(c.look.x, c.look.y, c.look.z);
  cam.rotateZ(c.roll);
  cam.fov = c.fov; cam.near = 0.3; cam.far = 500000; cam.aspect = aspect;
  cam.updateProjectionMatrix();
  cam.updateMatrixWorld();
}

export function World({ data, hm, palaeo, frame, view = DEFAULT_VIEW }: { data: SceneData; hm: Heightmap; palaeo: Palaeo; frame: number; view?: View }) {
  return (
    <>
      <CameraRig data={data} frame={frame} view={view} />
      <SkyAndLight data={data} frame={frame} />
      <Terrain data={data} hm={hm} />
      <Water data={data} frame={frame} />
      <PalaeoLines data={data} palaeo={palaeo} />
      <RouteLine data={data} frame={frame} />
      <Ship data={data} frame={frame} />
    </>
  );
}
