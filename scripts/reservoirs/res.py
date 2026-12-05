import json, urllib.request, urllib.parse, time
from shapely.geometry import Point, Polygon, MultiPolygon, LineString, mapping
from shapely.ops import unary_union, polygonize, linemerge
c = json.load(open("crossings_tagged.json"))
pts = [x for x in c if x.get("osm") and any(t.get("water") in ("reservoir", "basin") or t.get("landuse") == "reservoir" or (t.get("name:fr") or t.get("name") or "").startswith("Lac El Houareb") for t in x["osm"])]
print(len(pts), "reservoir crossings")
q = "[out:json][timeout:180];(" + "".join(
    f'is_in({x["lat"]},{x["lon"]})->.a{i};way(pivot.a{i})[natural=water];relation(pivot.a{i})[natural=water];way(pivot.a{i})[landuse=reservoir];relation(pivot.a{i})[landuse=reservoir];'
    for i, x in enumerate(pts)) + ");out geom;"
req = urllib.request.Request("https://overpass-api.de/api/interpreter", data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": "map-data-check/0.1"})
import os
if os.path.exists("res_osm.json"): r = json.load(open("res_osm.json"))
else:
    for a in range(6):
        try: r = json.load(urllib.request.urlopen(req, timeout=300)); break
        except Exception as e: print("retry", e); time.sleep(30)
    json.dump(r, open("res_osm.json", "w"))
print(set(e["type"] for e in r["elements"]))
feats = []
for el in r["elements"]:
    t = el.get("tags", {})
    if el["type"] == "way":
        g = el["geometry"]; poly = Polygon([(p["lon"], p["lat"]) for p in g]) if len(g) > 3 else None
    elif "members" not in el: continue
    else:
        outers = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]]) for m in el["members"] if m.get("role") == "outer" and m.get("geometry")]
        inners = [LineString([(p["lon"], p["lat"]) for p in m["geometry"]]) for m in el["members"] if m.get("role") == "inner" and m.get("geometry")]
        po = unary_union(list(polygonize(linemerge(outers)))) if outers else None
        pi = unary_union(list(polygonize(linemerge(inners)))) if inners else None
        poly = po.difference(pi) if po is not None and pi is not None else po
    if poly is None or poly.is_empty: continue
    poly = poly.buffer(0)
    if not any(poly.contains(Point(x["lon"], x["lat"])) or poly.distance(Point(x["lon"], x["lat"])) < 0.0007 for x in pts): continue
    feats.append((f'{el["type"]}/{el["id"]}', t, poly))
print(len(feats), "polygons")
for fid, t, p in feats:
    print(fid, t.get("name:fr") or t.get("name"), t.get("water"), t.get("landuse"), t.get("start_date"), round(p.area * 111 * 100, 1), "km2~")
json.dump({"pts": pts, "feats": [{"id": fid, "tags": t, "geom": mapping(p)} for fid, t, p in feats]}, open("reservoirs_raw.json", "w"), ensure_ascii=False)
