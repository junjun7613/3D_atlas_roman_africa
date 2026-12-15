"""Modern dam lakes / basins (water=reservoir|basin, landuse=reservoir) in a box (default 27–38°N, 10°W–5°E:
Mauretania and western Numidia; the Iberian peninsula: S N W E = 36 44 -10 4.4), from the Overpass API, in the
format of allres_pbf.py: python allres_overpass.py out.json [S N W E]

Ways are closed rings; relations are assembled from their outer and inner members. Points outside Africa
are dropped as in scripts/area.py. Needs shapely.
"""
import json, sys, time, urllib.parse, urllib.request
from pathlib import Path
from shapely.geometry import Polygon, mapping
from shapely.ops import polygonize, unary_union
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from area import in_study  # noqa: E402

S, N, W, E = map(float, sys.argv[2:6]) if len(sys.argv) >= 6 else (27, 38, -10, 5)
URL = "https://overpass-api.de/api/interpreter"
Q = f"""[out:json][timeout:600];
(way["water"~"^(reservoir|basin)$"]({S},{W},{N},{E}); way["landuse"="reservoir"]({S},{W},{N},{E});
 relation["water"~"^(reservoir|basin)$"]({S},{W},{N},{E}); relation["landuse"="reservoir"]({S},{W},{N},{E}););
out geom;"""


def fetch():
    body = urllib.parse.urlencode({"data": Q}).encode()
    for k in range(4):
        try:
            req = urllib.request.Request(URL, data=body, headers={"User-Agent": "map-data-build/0.1"})
            return json.load(urllib.request.urlopen(req, timeout=900))["elements"]
        except Exception as e:
            print("retry", k + 1, e, file=sys.stderr); time.sleep(30 * (k + 1))
    raise SystemExit("Overpass did not answer")


def main():
    out = {}
    for el in fetch():
        if el["type"] == "way":
            pts = [(p["lon"], p["lat"]) for p in el.get("geometry", [])]
            if len(pts) < 4 or pts[0] != pts[-1]:
                continue
            g = Polygon(pts).buffer(0)
        else:
            rings = {"outer": [], "inner": []}
            for m in el.get("members", []):
                if m["type"] == "way" and m.get("geometry"):
                    rings["inner" if m.get("role") == "inner" else "outer"].append([(p["lon"], p["lat"]) for p in m["geometry"]])
            outer = unary_union(list(polygonize(rings["outer"])))
            inner = unary_union(list(polygonize(rings["inner"])))
            g = outer.difference(inner) if not inner.is_empty else outer
        if g.is_empty:
            continue
        c = g.representative_point()
        if not (W <= c.x <= E and S <= c.y <= N and in_study(c.x, c.y)):
            continue
        out[f"{el['type']}/{el['id']}"] = {"tags": el.get("tags", {}), "geom": mapping(g)}
    json.dump(out, open(sys.argv[1], "w"), ensure_ascii=False, default=list)
    print(len(out), "areas", file=sys.stderr)


if __name__ == "__main__":
    main()
