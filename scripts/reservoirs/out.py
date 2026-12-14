import json
from shapely.geometry import shape, mapping
d = json.load(open("reservoirs_raw.json"))
feats = []
for f in d["feats"]:
    t = f["tags"]
    if not (t.get("water") in ("reservoir", "basin") or (t.get("name:fr") or t.get("name") or "").startswith("Lac El Houareb")): continue
    g = shape(f["geom"]).simplify(0.0002).buffer(0.0008, join_style=2).simplify(0.0002)
    roads = sorted({x["name"] for x in d["pts"] if shape(f["geom"]).buffer(0.0008).contains(__import__("shapely").geometry.Point(x["lon"], x["lat"]))})
    feats.append({"type": "Feature", "properties": {"osm": f["id"], "name": t.get("name:fr") or t.get("name:en") or t.get("name") or "", "name_ar": t.get("name:ar") or "", "roads": roads},
                  "geometry": json.loads(json.dumps(mapping(g), default=list))})
def rnd(o):
    if isinstance(o, (list, tuple)): return [rnd(v) for v in o]
    return round(o, 5) if isinstance(o, float) else o
for f in feats: f["geometry"]["coordinates"] = rnd(f["geometry"]["coordinates"])
fc = {"type": "FeatureCollection", "source": "OpenStreetMap (ODbL): water=reservoir / basin crossed by Itiner-e roads; outline buffered 80 m. Modern dam lakes, land in antiquity.", "features": feats}
json.dump(fc, open("/Users/junogawa/Dropbox/PC/Projects/digital_roman_africa/scripts/data/modern_reservoirs.geojson", "w"), ensure_ascii=False, separators=(",", ":"))
for f in feats: print(f["properties"]["name"] or f["properties"]["osm"], "|", ", ".join(f["properties"]["roads"])[:70])
