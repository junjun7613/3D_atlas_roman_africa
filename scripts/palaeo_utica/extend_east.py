"""Carry the Roman sea of the reconstruction out to the modern coast, east of its frame.

Delile et al. 2015 Fig. 7B ends at its frame (the "extent" polygon); its sea reaches the frame's east
edge, but outside the frame the modern land (the Mejerda delta front and beach, built after antiquity)
was left standing, a strip of land between the Roman bay and the open sea. Here, along the stretches of
the east edge that the reconstructed sea touches, the land between the edge and the modern shoreline
(OpenStreetMap water, OpenFreeMap z12) becomes sea too, as an inferred extension (certainty "Inferred",
extension: true). Re-running replaces the previous extension.

  python extend_east.py web/data/palaeo_utica.geojson        (needs shapely, mapbox-vector-tile)
"""
import gzip, json, math, sys, urllib.request
from pathlib import Path
import mapbox_vector_tile
from shapely.geometry import LineString, Point, Polygon, mapping, shape
from shapely.ops import unary_union

Z = 12
CACHE = Path(__file__).resolve().parents[1] / "sea" / "tiles"; CACHE.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "map-data-build/0.1", "Accept-Encoding": "identity"}
WIDTH = 0.06  # how far east of the edge to look for modern land (~5 km)

def water(bbox):
    tpl = json.loads(urllib.request.urlopen(urllib.request.Request("https://tiles.openfreemap.org/planet", headers=UA), timeout=60).read())["tiles"][0]
    n = 2 ** Z
    txy = lambda lon, lat: (int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n))
    (x0, y0), (x1, y1) = txy(bbox[0], bbox[3]), txy(bbox[2], bbox[1])
    polys = []
    for tx in range(x0, x1 + 1):
        for ty in range(y0, y1 + 1):
            f = CACHE / f"{Z}_{tx}_{ty}.pbf"
            if not f.exists():
                f.write_bytes(urllib.request.urlopen(urllib.request.Request(tpl.format(z=Z, x=tx, y=ty), headers=UA), timeout=60).read())
            d = f.read_bytes()
            if d[:2] == b"\x1f\x8b": d = gzip.decompress(d)
            L = mapbox_vector_tile.decode(d, default_options={"y_coord_down": True}).get("water")
            if not L: continue
            ext = L.get("extent", 4096)
            for ft in L["features"]:
                g = ft["geometry"]
                P = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"] if g["type"] == "MultiPolygon" else []
                for poly in P:
                    rings = [[((tx + u / ext) / n * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (ty + v / ext) / n))))) for u, v in r] for r in poly]
                    polys.append(Polygon(rings[0], rings[1:]).buffer(0))
    return unary_union(polys)

def main(path):
    fc = json.load(open(path))
    fc["features"] = [f for f in fc["features"] if not f["properties"].get("extension")]
    sea_f = next(f for f in fc["features"] if f["properties"]["kind"] == "sea")
    sea, frame = shape(sea_f["geometry"]), shape(next(f for f in fc["features"] if f["properties"]["kind"] == "extent")["geometry"])
    # East edge: the frame side with the largest mean longitude.
    ring = list(frame.exterior.coords)
    a, b = max(zip(ring, ring[1:]), key=lambda s: s[0][0] + s[1][0])
    edge = LineString([a, b])
    near = sea.buffer(0.0006)  # ~50 m: the traced outline stops a hair short of the frame
    steps = int(edge.length / 0.0004)
    pts = [edge.interpolate(k / steps, normalized=True) for k in range(steps + 1)]
    runs, cur = [], None
    for p in pts:
        if near.contains(p):
            if cur is None: cur = [p, p]; runs.append(cur)
            cur[1] = p
        else: cur = None
    quads = [Polygon([(p.x, p.y), (q.x, q.y), (q.x + WIDTH, q.y), (p.x + WIDTH, p.y)]) for p, q in runs if p.distance(q) > 0.002]
    if not quads: print("the sea does not reach the east edge"); return
    area = unary_union(quads)
    land = area.difference(water(area.bounds)).difference(frame)
    # keep only the pieces that touch the frame (land joined to the bay), not islands of land further east
    parts = [g for g in getattr(land, "geoms", [land]) if g.distance(edge) < 1e-6 and g.area > 1e-7]
    ext = unary_union(parts).buffer(0.0003).buffer(-0.0003).difference(frame)  # close slivers along the shore
    props = {**sea_f["properties"], "certainty": "Inferred", "extension": True,
             "method": "Outside the frame of Fig. 7B: the land between the frame's east edge (where the reconstructed sea reaches it) and the modern shoreline (OSM, z12), taken as sea.",
             "label": "ローマ期の海域（復元図の枠の外。図の海域を現代の海岸線まで延ばした推定）"}
    fc["features"].append({"type": "Feature", "properties": props,
                           "geometry": json.loads(json.dumps(mapping(ext.simplify(0.00005)), default=list))})
    json.dump(fc, open(path, "w"), ensure_ascii=False)
    km2 = ext.area * 111.32 * 110.95 * math.cos(math.radians(37.1))
    print(f"{len(runs)} stretch(es) of the edge reached by the sea; extension {km2:.1f} km²")

if __name__ == "__main__":
    main(sys.argv[1])
