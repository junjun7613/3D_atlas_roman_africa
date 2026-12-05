"""Every modern dam lake / basin (water=reservoir|basin, landuse=reservoir) in the atlas's extent,
from Geofabrik extracts: python allres_pbf.py out.json extract.osm.pbf [...]

Writes {"way/ID" | "relation/ID": {"tags": {...}, "geom": GeoJSON}} for allout.py. Needs pyosmium, shapely.
"""
import json, sys
import osmium
from shapely import wkb
from shapely.geometry import mapping

S, N, W, E = 27, 38, 5, 21
out = {}
wkbf = osmium.geom.WKBFactory()

class H(osmium.SimpleHandler):
    def area(self, a):
        t = {k: v for k, v in a.tags}
        if not (t.get("water") in ("reservoir", "basin") or t.get("landuse") == "reservoir"):
            return
        try:
            g = wkb.loads(wkbf.create_multipolygon(a), hex=True)
        except Exception:
            return
        c = g.representative_point()
        if not (W <= c.x <= E and S <= c.y <= N):
            return
        key = f"{'way' if a.from_way() else 'relation'}/{a.orig_id()}"
        out[key] = {"tags": t, "geom": mapping(g)}

for f in sys.argv[2:]:
    H().apply_file(f, locations=True, idx="flex_mem")
    print(f, len(out), file=sys.stderr, flush=True)
json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False, default=list)
