# scripts/data/modern_reservoirs.geojson (split for the atlas by split.py) from allres_raw.json: every dam lake / basin of 0.01 km² or more.
# python allout.py [--add] raw.json [...]: several raw files (allres_pbf.py, allres_overpass.py) are merged;
# with --add the features already in the output file are kept (those of the same OSM id are replaced).
import json, math
from pathlib import Path
from shapely.geometry import shape, mapping
import sys
OUT = Path(__file__).resolve().parents[1] / "data" / "modern_reservoirs.geojson"  # then run split.py
args = sys.argv[1:]
add = "--add" in args
args = [a for a in args if a != "--add"] or ["allres_raw.json"]
d = {}
for a in args: d.update(json.load(open(a)))
def km2(g):
    c = g.centroid; return g.area * 111.32 * 110.95 * math.cos(math.radians(c.y))
def rnd(o):
    if isinstance(o, (list, tuple)): return [rnd(v) for v in o]
    return round(o, 4) if isinstance(o, float) else o
feats, total = [], 0
for k, v in d.items():
    g = shape(v["geom"])
    a = km2(g)
    if a < 0.01: continue
    t = v["tags"]
    nm = " ".join(str(t.get(k, "")) for k in ("name", "name:fr", "name:en", "name:ar")).lower()
    if any(w in nm for w in ("sebkh", "sabkh", "sebkha", "chott", "garaet", "شط", "سبخ", "قرعة")):
        continue  # natural salt lakes mistagged as reservoirs (e.g. Sebkhet El Kourzia)
    g = g.simplify(0.0002).buffer(0.0008, join_style=2).simplify(0.0002)
    total += a
    feats.append({"type": "Feature", "properties": {"osm": k, "name": t.get("name:fr") or t.get("name:en") or t.get("name") or "", "km2": round(a, 2)},
                  "geometry": rnd(json.loads(json.dumps(mapping(g), default=list)))})
feats.sort(key=lambda f: -f["properties"]["km2"])
# Lac El Houareb is a dam lake (1989) tagged as a lake: keep it from the earlier, road-based list.
old = json.load(open(OUT))
if add:
    feats += [f for f in old["features"] if f["properties"]["osm"] not in d]
    feats.sort(key=lambda f: -f["properties"]["km2"])
for f in old["features"]:
    if f["properties"]["name"].startswith("Lac El Houareb") and not any(x["properties"]["osm"] == f["properties"]["osm"] for x in feats):
        feats.append({"type": "Feature", "properties": {"osm": f["properties"]["osm"], "name": f["properties"]["name"], "km2": 4.5}, "geometry": f["geometry"]})
fc = {"type": "FeatureCollection", "source": "OpenStreetMap (ODbL): water=reservoir / basin and landuse=reservoir of 0.01 km² or more in 27–38°N, 10°W–21°E (west of 5°E from Overpass, Iberia excluded), plus Lac El Houareb (a dam lake tagged as a lake); outlines buffered 80 m. Modern dam lakes, land in antiquity.", "features": feats}
s = json.dumps(fc, ensure_ascii=False, separators=(",", ":"))
OUT.write_text(s)
print(len(feats), "features,", round(total, 1), "km2,", round(len(s) / 1024), "KB")
for f in feats[:15]: print(" ", f["properties"]["km2"], f["properties"]["name"] or f["properties"]["osm"])
