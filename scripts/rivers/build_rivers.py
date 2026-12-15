"""Navigable rivers for the atlas's land-and-water trips: web/data/rivers.geojson.

Each river is the stretch boats are known to have used in Roman times (mainly after Strabo 4 and Pliny NH 3–4;
the limits are the towns in WAYPOINTS, approximate), drawn from upstream to downstream. Its course is the
shortest way along OpenStreetMap waterways of its names (Overpass API) through the waypoints: this picks the
branch meant in deltas (the Rhine by the Oude Rijn to Katwijk, its Roman mouth; the Maas by the Merwede and
the Nieuwe Maas). Simplified to ~50 m. Tributaries (Saône, Moselle) end at their confluence, which the atlas
joins to the main river; mouth: true where the river ends at the sea (the atlas's voyages start there).

python build_rivers.py [key ...]   (fetches are cached in scripts/rivers/cache/; needs shapely)
"""
import heapq, json, math, sys, time, urllib.parse, urllib.request
from pathlib import Path
from shapely.geometry import LineString

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = HERE / "cache"; CACHE.mkdir(exist_ok=True)
URLS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.private.coffee/api/interpreter"]  # tried in turn: the main server often answers 502

# key: (Japanese name, OSM names (regex), box S W N E, waypoints upstream → downstream, ends at the sea[, gap m])
# The gap: the longest break in the named ways bridged (GAP_M unless given: the Loire at Angers and through
# Nantes, the Rhine through Utrecht between the Kromme and the Leidse Rijn, the Maas by the straight Nieuwe
# Waterweg, missing from the named ways, to the sea).
RIVERS = {
    "rhone": ("ローヌ川（ロダヌス）", "^((Le )?(Grand |Vieux )?Rh[oô]ne|Canal de Miribel|Canal de Jonage)$", (43.2, 4.3, 46.4, 6.3),
              [(6.150, 46.205), (5.83, 45.96), (4.835, 45.745), (4.87, 45.52), (4.63, 43.68), (4.845, 43.335)], True),
    "saone": ("ソーヌ川（アラル）", "^(La )?Sa[oô]ne$", (45.6, 4.6, 46.9, 5.1),
              [(4.857, 46.782), (4.818, 45.727)], False),
    "seine": ("セーヌ川（セクアナ）", "^(La )?Seine$", (48.7, 0.0, 49.6, 2.6),
              [(2.350, 48.855), (1.095, 49.433), (0.20, 49.445)], True),
    "loire": ("ロワール川（リゲル）", "^(La )?Loire$", (47.0, -2.3, 48.0, 2.1),
              [(1.910, 47.900), (0.690, 47.397), (-1.553, 47.210), (-2.16, 47.275)], True, 6000),
    "garonne": ("ガロンヌ川（ガルンナ）", "^(La )?Garonne$", (43.4, -0.7, 45.1, 1.6),
                [(1.437, 43.600), (0.620, 44.200), (-0.560, 44.845), (-0.555, 45.030)], True),
    "rhine": ("ライン川（レヌス）", ("(Rhein|Rhin|Rijn|Pannerden|Doorslag)", "Rhein-(Herne|Main)|Rijnkanaal|Rijn-|Lippe|Wesel-Datteln|Marne au Rhin|Rh[oô]ne au Rhin"),
              (47.4, 4.3, 52.3, 8.6),
              [(7.590, 47.560), (7.800, 48.580), (8.275, 50.005), (7.605, 50.365), (6.970, 50.940), (6.470, 51.680),
               (6.110, 51.860), (5.900, 51.975), (5.340, 51.970), (5.125, 52.085), (4.490, 52.160), (4.395, 52.208)], True, 3000),
    "mosel": ("モーゼル川（モセッラ）", "^(Mosel|Moselle)$", (49.6, 6.3, 50.4, 7.7),
              [(6.630, 49.757), (7.605, 50.364)], False),
    "maas": ("マース川（モサ）", "^(Maas|Meuse|Grensmaas|Afgedamde Maas|Boven-Merwede|Beneden-Merwede|Noord|Nieuwe Maas|Nieuwe Waterweg|Oude Maas|Bergsche Maas|Merwede|Lek)$",
             (50.7, 4.0, 52.0, 6.2), [(5.690, 50.850), (6.170, 51.370), (5.300, 51.760), (4.480, 51.900), (4.12, 51.98)], True, 13000),
    "baetis": ("バエティス川（グアダルキビル川）", "^(R[ií]o )?Guadalquivir$", (36.7, -6.5, 38.0, -4.6),
               [(-4.780, 37.875), (-5.995, 37.385), (-6.36, 36.80)], True),
    "iberus": ("イベルス川（エブロ川）", "(^|[ '])Ebr[eo]$", (40.6, -1.0, 41.8, 0.95),
               [(-0.880, 41.660), (0.865, 40.720)], True),
    "tagus": ("タグス川（テージョ川）", "^(Rio |R[ií]o )?(Tejo|Tajo)$", (38.8, -9.1, 39.4, -8.5),
              [(-8.683, 39.235), (-8.99, 38.89)], True),
}


def fetch(key, names, box):
    """names: a regex of the names, or (regex, regex of names to leave out)."""
    f = CACHE / f"{key}.json"
    if f.exists(): return json.loads(f.read_text())["elements"]
    S, W, N, E = box
    inc, exc = names if isinstance(names, tuple) else (names, None)
    q = (f'[out:json][timeout:300];way["waterway"~"^(river|canal|stream|tidal_channel)$"]["name"~"{inc}",i]'
         + (f'["name"!~"{exc}",i]' if exc else "") + f'({S},{W},{N},{E});out geom;')
    for k in range(6):
        try:
            req = urllib.request.Request(URLS[k % len(URLS)], data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": "map-data-build/0.1"})
            data = urllib.request.urlopen(req, timeout=400).read()
            els = json.loads(data)["elements"]   # an error page is not cached
            f.write_bytes(data)
            return els
        except Exception as e:
            print("retry", key, k + 1, URLS[k % len(URLS)].split("/")[2], e, file=sys.stderr); time.sleep(10 * (k + 1))
    raise SystemExit(f"Overpass did not answer for {key}")


def dist(a, b):
    kx = 111320 * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot((b[0] - a[0]) * kx, (b[1] - a[1]) * 110950)


def course(ways, pts, gap=None):
    index, xy, adj = {}, [], []
    def node(p):
        k = (round(p[0], 6), round(p[1], 6))
        if k not in index: index[k] = len(xy); xy.append(k); adj.append([])
        return index[k]
    for w in ways:
        g = [(p["lon"], p["lat"]) for p in w.get("geometry", [])]
        for a, b in zip(g, g[1:]):
            i, j = node(a), node(b); d = dist(a, b)
            adj[i].append((j, d)); adj[j].append((i, d))
    # Gaps where the named ways do not meet (dams, locks, a stretch under another name): each point joins
    # the nearest point of each other connected piece within GAP_M (the gap counted three times its length, so
    # that it is crossed only where the pieces do not meet, not as a short cut).
    GAP_M = gap or 2500; cell = max(0.06, GAP_M / 50000)
    comp = [-1] * len(xy)
    for s0 in range(len(xy)):
        if comp[s0] >= 0: continue
        comp[s0] = s0; st = [s0]
        while st:
            u = st.pop()
            for v, _ in adj[u]:
                if comp[v] < 0: comp[v] = s0; st.append(v)
    grid = {}
    for i, (x, y) in enumerate(xy): grid.setdefault((int(x / cell), int(y / cell)), []).append(i)
    for a, (x, y) in enumerate(xy):
        cx, cy, best = int(x / cell), int(y / cell), {}
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in grid.get((cx + dx, cy + dy), ()):
                    if comp[j] == comp[a]: continue
                    d = dist(xy[a], xy[j])
                    if d < GAP_M and (comp[j] not in best or d < best[comp[j]][1]): best[comp[j]] = (j, d)
        for j, d in best.values(): adj[a].append((j, 3 * d)); adj[j].append((a, 3 * d))
    def nearest(p):
        i = min(range(len(xy)), key=lambda k: dist(p, xy[k]))
        return i, dist(p, xy[i])
    out = []
    for p, q in zip(pts, pts[1:]):
        (s, ds), (t, dt) = nearest(p), nearest(q)
        if max(ds, dt) > 3000: print(f"  waypoint {p if ds > dt else q} is {max(ds, dt) / 1000:.1f} km from the waterways", file=sys.stderr)
        D, prev, h = {s: 0}, {}, [(0, s)]
        while h:
            d, u = heapq.heappop(h)
            if u == t: break
            if d > D[u]: continue
            for v, w in adj[u]:
                if d + w < D.get(v, 1e18): D[v] = d + w; prev[v] = u; heapq.heappush(h, (d + w, v))
        if t not in D: raise SystemExit(f"  no waterway path {p} → {q}")
        path = [t]
        while path[-1] != s: path.append(prev[path[-1]])
        seg = [xy[i] for i in reversed(path)]
        out += seg if not out else seg[1:]
    return out


def main():
    keys = sys.argv[1:] or list(RIVERS)
    old = {f["properties"]["key"]: f for f in json.load(open(ROOT / "web/data/rivers.geojson"))["features"]} if (ROOT / "web/data/rivers.geojson").exists() else {}
    for key in keys:
        ja, names, box, pts, mouth, *gap = RIVERS[key]
        ways = fetch(key, names, box)
        line = course(ways, pts, *gap)
        simple = list(LineString(line).simplify(0.0005).coords)
        L = sum(dist(a, b) for a, b in zip(line, line[1:]))
        print(f"{key}: {len(ways)} ways, {L / 1000:.0f} km, {len(simple)} points", file=sys.stderr)
        old[key] = {"type": "Feature", "properties": {"key": key, "ja": ja, "mouth": mouth, "km": round(L / 1000)},
                    "geometry": {"type": "LineString", "coordinates": [[round(x, 5), round(y, 5)] for x, y in simple]}}
    feats = [old[k] for k in RIVERS if k in old]
    json.dump({"type": "FeatureCollection", "source": "OpenStreetMap waterways (Overpass API), ODbL; navigable stretches after Strabo and Pliny (approximate)",
               "features": feats}, open(ROOT / "web/data/rivers.geojson", "w"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
