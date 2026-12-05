# Where do the atlas's roads run over the water layer of its base map (OpenFreeMap / OpenMapTiles)?
import json, math, gzip, urllib.request, sys
from pathlib import Path
import mapbox_vector_tile
from shapely.geometry import shape, Point, Polygon, MultiPolygon
from shapely.prepared import prep
ROOT = Path("/Users/junogawa/Dropbox/PC/Projects/digital_roman_africa")
CACHE = Path(__file__).parent / "tiles"; CACHE.mkdir(exist_ok=True)
Z = 11; N = 2 ** Z
UA = {"User-Agent": "map-data-check/0.1", "Accept-Encoding": "identity"}
tpl = json.loads(urllib.request.urlopen(urllib.request.Request("https://tiles.openfreemap.org/planet", headers=UA), timeout=60).read())["tiles"][0]
def tile(lon, lat):
    return int((lon + 180) / 360 * N), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * N)
def to_ll(tx, ty, u, v, ext):
    lon = (tx + u / ext) / N * 360 - 180
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (ty + v / ext) / N))))
    return lon, lat
roads = json.load(open(ROOT / "web/data/roads.geojson"))["features"]
def dist(a, b):
    kx = 111320 * math.cos(math.radians((a[1] + b[1]) / 2)); return math.hypot((b[0]-a[0])*kx, (b[1]-a[1])*110950)
# sample each road every ~50 m
samples = []  # (road index, along m, lon, lat)
for ri, f in enumerate(roads):
    g = f["geometry"]; lines = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
    s = 0
    for line in lines:
        for a, b in zip(line, line[1:]):
            d = dist(a, b); n = max(1, int(d // 50))
            for k in range(n):
                t = k / n; samples.append((ri, s + d * t, a[0] + (b[0]-a[0]) * t, a[1] + (b[1]-a[1]) * t))
            s += d
tiles = sorted({tile(x, y) for _, _, x, y in samples})
print(len(samples), "samples,", len(tiles), "tiles", file=sys.stderr)
water = {}
for i, (tx, ty) in enumerate(tiles):
    f = CACHE / f"{Z}_{tx}_{ty}.pbf"
    if not f.exists():
        f.write_bytes(urllib.request.urlopen(urllib.request.Request(tpl.format(z=Z, x=tx, y=ty), headers=UA), timeout=60).read())
    data = f.read_bytes()
    if data[:2] == b"\x1f\x8b": data = gzip.decompress(data)
    L = mapbox_vector_tile.decode(data, default_options={"y_coord_down": True}).get("water")
    polys = []
    if L:
        ext = L.get("extent", 4096)
        for feat in L["features"]:
            p = feat["properties"]
            if p.get("brunnel") == "tunnel": continue
            g = feat["geometry"]
            gp = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"] if g["type"] == "MultiPolygon" else []
            for poly in gp:
                rings = [[to_ll(tx, ty, u, v, ext) for u, v in r] for r in poly]
                if len(rings[0]) > 2:
                    pg = Polygon(rings[0], rings[1:]).buffer(0)
                    polys.append((prep(pg), pg, p.get("class"), p.get("intermittent")))
    water[(tx, ty)] = polys
# runs of consecutive in-water samples on the same road
runs, cur = [], None
for ri, s, x, y in samples:
    hit = None
    for pp, pg, cls, inter in water[tile(x, y)]:
        if pp.contains(Point(x, y)): hit = (cls, inter); break
    if hit and cur and cur["road"] == ri and s - cur["s1"] <= 60 and cur["cls"] == hit[0]:
        cur["s1"] = s; cur["pts"].append((x, y))
    elif hit:
        cur = {"road": ri, "s0": s, "s1": s, "cls": hit[0], "intermittent": hit[1], "pts": [(x, y)]}; runs.append(cur)
    else:
        cur = None
out = []
for r in runs:
    p = roads[r["road"]]["properties"]; mid = r["pts"][len(r["pts"]) // 2]
    out.append({"road": r["road"], "name": p.get("name"), "type": p.get("type"), "len_m": round(r["s1"] - r["s0"] + 50),
                "class": r["cls"], "intermittent": r["intermittent"], "lon": round(mid[0], 5), "lat": round(mid[1], 5)})
json.dump(out, open(Path(__file__).parent / "crossings.json", "w"), ensure_ascii=False, indent=1)
print(len(out), "runs")
