"""Split scripts/data/modern_reservoirs.geojson (allout.py) for the atlas, which reads only what the map shows:

  web/data/reservoirs/low.geojson     lakes of LOW_KM2 or more, outlines simplified 0.003° (~300 m, half a pixel at zoom 8)
                                      and widened as much, so they still hold the water: the base map's
                                      tiles below zoom 9 (whose water has no smaller lakes)
  web/data/reservoirs/<x>_<y>.geojson full outlines, by CELL° square of the outline's centre (x, y: its
                                      south-west corner in degrees): tiles from zoom 9
  web/data/reservoirs/index.json      {"cell", "low_km2", "cells": {"<x>_<y>": [w, s, e, n] of its outlines}}

Needs shapely. Run: uv run --with shapely python scripts/reservoirs/split.py
"""
import json, math, shutil
from pathlib import Path
from shapely.geometry import shape, mapping

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "scripts" / "data" / "modern_reservoirs.geojson"
OUT = ROOT / "web" / "data" / "reservoirs"
CELL, LOW_KM2, LOW_TOL = 1, 0.5, 0.003


def rnd(o, d=4):
    if isinstance(o, (list, tuple)): return [rnd(v, d) for v in o]
    return round(o, d) if isinstance(o, float) else o


def dump(path, feats, note):
    s = json.dumps({"type": "FeatureCollection", "source": note, "features": feats}, ensure_ascii=False, separators=(",", ":"))
    path.write_text(s)
    return len(s)


def main():
    fc = json.loads(SRC.read_text())
    shutil.rmtree(OUT, ignore_errors=True); OUT.mkdir(parents=True)
    cells, boxes, low = {}, {}, []
    for f in fc["features"]:
        g = shape(f["geometry"])
        w, s, e, n = g.bounds
        k = f"{math.floor((w + e) / 2 / CELL) * CELL}_{math.floor((s + n) / 2 / CELL) * CELL}"
        cells.setdefault(k, []).append(f)
        b = boxes.get(k)
        boxes[k] = [min(b[0], w), min(b[1], s), max(b[2], e), max(b[3], n)] if b else [w, s, e, n]
        if f["properties"]["km2"] >= LOW_KM2:
            low.append({**f, "geometry": rnd(json.loads(json.dumps(mapping(g.simplify(LOW_TOL).buffer(LOW_TOL, join_style=2)), default=list)))})
    note = fc.get("source", "")
    size = {k: dump(OUT / f"{k}.geojson", v, note) for k, v in cells.items()}
    lo = dump(OUT / "low.geojson", low, note + f" Lakes of {LOW_KM2} km² or more, simplified {LOW_TOL}°.")
    (OUT / "index.json").write_text(json.dumps({"cell": CELL, "low_km2": LOW_KM2,
        "cells": {k: rnd(boxes[k]) for k in sorted(cells)}}, separators=(",", ":")))
    print(f"{len(fc['features'])} lakes in {len(cells)} cells (largest {max(size.values()) // 1024} KB); low: {len(low)} lakes, {lo // 1024} KB")


if __name__ == "__main__":
    main()
