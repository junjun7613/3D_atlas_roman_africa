"""Build web/data/regions.geojson: soft-edged areas and spaced labels for regions named in the classical texts.

Regions (the "anchors" in scripts/data/classical_passages.json) have no ancient boundary, so each is drawn as
nested rings (level 0 = outer, faintest edge) that together read as a blurred area, plus a label line:

  kind "hull"   the convex hull of the Barrington Atlas label lines for the region (Pleiades "BAtlas Map Label
                Location": pleiades_line or pleiades_lines) and the towns the texts assign to it, buffered by
                each of buffers_km. The label is set along the Barrington label line, or where Pleiades has
                only a map grid square for the region (Turdetania, Celtiberia, Belgica), the hull is the towns'
                alone and the label runs along a line given in the data. lat0: the latitude for measuring the
                buffers (35°N unless given; the regions of Gaul and northern Hispania give their own).
  kind "cells"  peoples that Pleiades locates only by a Barrington Atlas map grid square: an ellipse inscribed
                in the square, at several scales; the label runs across its middle.

Areas are clipped to land with OpenStreetMap water polygons (OpenFreeMap vector tiles, z8). One ring per region
is marked trigger=true: the trip shows the region's card while the traveller is inside it.

Run: uv run --with shapely --with mapbox-vector-tile python scripts/build_regions.py
"""
import gzip
import json
import math
import urllib.request
from pathlib import Path

import mapbox_vector_tile
import numpy as np
import shapely
from shapely.geometry import LineString, MultiLineString, MultiPoint, Point, Polygon, mapping, shape
from shapely.ops import unary_union
from shapely import affinity

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "raw" / "regions_cache"
UA = {"User-Agent": "roman-africa-atlas-build/0.1"}
LAT0 = 35.0   # the latitude of the flat metric approximation, unless a region gives its own ("lat0")
K = {"lat": LAT0}
kxy = lambda: np.array([111320 * math.cos(math.radians(K["lat"])), 110950])   # local metres per degree

to_m = lambda g: shapely.transform(g, lambda c: c * kxy())
to_deg = lambda g: shapely.transform(g, lambda c: c / kxy())


def get(url, name):
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / name
    if not f.exists():
        f.write_bytes(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read())
    return f.read_bytes()


def pleiades(pid):
    return json.loads(get(f"https://pleiades.stoa.org/places/{pid}/json", f"pleiades_{pid}.json"))


def label_line(pid):
    for loc in pleiades(pid).get("locations", []):
        g = loc.get("geometry") or {}
        if "Label" in (loc.get("title") or "") and g.get("type") in ("LineString", "MultiLineString"):
            return shape(g)
    raise ValueError(f"Pleiades {pid}: no Barrington label line")


def cell(pid):
    for loc in pleiades(pid).get("locations", []):
        g = loc.get("geometry") or {}
        if g.get("type") == "Polygon":
            return shape(g)
    raise ValueError(f"Pleiades {pid}: no grid polygon")


def water(bounds, z=8):
    """OSM water polygons (OpenMapTiles 'water' layer) covering bounds, in degrees."""
    tj = json.loads(get("https://tiles.openfreemap.org/planet", "openfreemap_planet.json"))
    tpl, n = tj["tiles"][0], 2 ** z
    tx = lambda lon: int((lon + 180) / 360 * n)
    ty = lambda lat: int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    w, s, e, nn = bounds
    polys = []
    for x in range(tx(w), tx(e) + 1):
        for y in range(ty(nn), ty(s) + 1):
            data = get(tpl.format(z=z, x=x, y=y), f"osm_{z}_{x}_{y}.pbf")
            if data[:2] == b"\x1f\x8b":
                data = gzip.decompress(data)
            layer = mapbox_vector_tile.decode(data, default_options={"y_coord_down": True}).get("water")
            if not layer:
                continue
            ext = layer.get("extent", 4096)

            def deg(u, v):
                lon = (x + u / ext) / n * 360 - 180
                lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (y + v / ext) / n))))
                return lon, lat
            for feat in layer["features"]:
                g = feat["geometry"]
                for poly in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"] if g["type"] == "MultiPolygon" else []):
                    rings = [[deg(u, v) for u, v in ring] for ring in poly]
                    if len(rings[0]) > 3:
                        polys.append(Polygon(rings[0], rings[1:]).buffer(0))
    # Keep the sea and large lagoons (pieces joined across tile edges first); salt pans and ponds stay land.
    merged = unary_union(polys) if polys else Polygon()
    parts = getattr(merged, "geoms", [merged])
    return unary_union([p for p in parts if p.area > 0.02])


def main():
    src = json.loads((ROOT / "scripts" / "data" / "classical_passages.json").read_text())
    places = {f["properties"]["id"]: f["geometry"]["coordinates"] for f in json.loads((ROOT / "web" / "data" / "places.geojson").read_text())["features"]}
    feats = []
    for key, a in src["anchors"].items():
        r = a["region"]
        rings, labels = [], []
        K["lat"] = r.get("lat0", LAT0)
        if r["kind"] == "hull":
            # The Barrington label lines of the region (one or several), or none (only the towns).
            lines = r.get("pleiades_lines") or ([r["pleiades_line"]] if r.get("pleiades_line") else [])
            pts = [c for pid in lines for l in (lambda g: g.geoms if isinstance(g, MultiLineString) else [g])(label_line(pid)) for c in l.coords]
            pts += [places[t] for t in r["towns"]]
            core = to_m(MultiPoint(pts).convex_hull)
            for km in r["buffers_km"]:
                rings.append((km, to_deg(core.buffer(km * 1000, quad_segs=16)), km == r["trigger_km"]))
            for lb in r["labels"]:
                # A label along its Barrington line, or (where Pleiades has none) along the line given ("line").
                labels.append((lb["text"], label_line(lb["pleiades"]) if lb.get("pleiades") else LineString(lb["line"])))
        else:
            for c in r["cells"]:
                box = cell(c["pleiades"])
                (w, s, e, n), cx, cy = box.bounds, box.centroid.x, box.centroid.y
                circle = Point(cx, cy).buffer(1, quad_segs=32)
                for sc in (1.0, 0.75, 0.5):
                    ell = affinity.scale(circle, (e - w) / 2 * 0.92 * sc, (n - s) / 2 * 0.92 * sc)
                    rings.append((sc, ell, sc == r["trigger_scale"]))
                labels.append((c["text"], LineString([(cx - (e - w) * 0.3, cy), (cx + (e - w) * 0.3, cy)])))
            # Merge the per-cell ellipses level by level so each level is one feature.
            merged = {}
            for sc, g, trig in rings:
                merged.setdefault(sc, [[], trig])[0].append(g)
            rings = [(sc, unary_union(gs), trig) for sc, (gs, trig) in merged.items()]
        rings.sort(key=lambda t: -t[1].area)  # outer first
        sea = water(rings[0][1].bounds)
        for level, (_, g, trig) in enumerate(rings):
            land = g.difference(sea).simplify(0.002, preserve_topology=True)
            land = unary_union([q for q in getattr(land, "geoms", [land]) if q.area > 1e-4])  # drop slivers along the coast
            feats.append({"type": "Feature", "properties": {"k": key, "kind": "area", "level": level, "trigger": trig},
                          "geometry": mapping(shapely.set_precision(land, 0.001))})
        for text, line in labels:
            feats.append({"type": "Feature", "properties": {"k": key, "kind": "label", "text": text},
                          "geometry": json.loads(json.dumps(mapping(line)))})
        print(f"{key}: {len(rings)} rings, outer {to_m(rings[0][1]).area / 1e6:,.0f} km² before clipping")
    out = json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":"))
    (ROOT / "web" / "data" / "regions.geojson").write_text(out)
    print(f"regions.geojson: {len(out) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
