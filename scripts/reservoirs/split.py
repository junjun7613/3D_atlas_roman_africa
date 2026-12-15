"""Split scripts/data/modern_reservoirs.geojson (allout.py) for the atlas, which reads only what the map shows:

  web/data/reservoirs/<level>-<region>.geojson  by region (scripts/area.py) and LEVELS (far, low), large lakes, outlines simplified 0.003° (~300 m, half a pixel at zoom 8)
                                      and widened as much, so they still hold the water: the base map's
                                      tiles below zoom 9 (whose water has no smaller lakes)
  web/data/reservoirs/<x>_<y>.geojson full outlines, by CELL° square of the outline's centre (x, y: its
                                      south-west corner in degrees): tiles from zoom 9
  web/data/reservoirs/index.json      {"cell", "levels": [{"name", "maxz", "boxes": {"<region>": [w, s, e, n]}}],
                                       "cells": {"<x>_<y>": [w, s, e, n] of its outlines}}

Needs shapely. Run: uv run --with shapely python scripts/reservoirs/split.py
"""
import json, math, shutil, sys
from pathlib import Path
from shapely.geometry import shape, mapping
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from area import region_of  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "scripts" / "data" / "modern_reservoirs.geojson"
OUT = ROOT / "web" / "data" / "reservoirs"
CELL = 1
# Levels for the base map's tiles below zoom 9: (name, used below this zoom, lakes of km² or more, simplified °,
# decimals). A tile takes the first level its zoom is below.
LEVELS = [("far", 7, 5, 0.01, 3), ("low", 9, 0.5, 0.003, 4)]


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
    cells, boxes, low = {}, {}, {lv[0]: {} for lv in LEVELS}
    for f in fc["features"]:
        g = shape(f["geometry"])
        w, s, e, n = g.bounds
        k = f"{math.floor((w + e) / 2 / CELL) * CELL}_{math.floor((s + n) / 2 / CELL) * CELL}"
        cells.setdefault(k, []).append(f)
        b = boxes.get(k)
        boxes[k] = [min(b[0], w), min(b[1], s), max(b[2], e), max(b[3], n)] if b else [w, s, e, n]
        r = region_of(*g.representative_point().coords[0])
        for name, _, km2, tol, dec in LEVELS:
            if f["properties"]["km2"] >= km2 and r:
                low[name].setdefault(r, []).append({**f, "geometry": rnd(json.loads(json.dumps(mapping(g.simplify(tol).buffer(tol, join_style=2)), default=list)), dec)})
    note = fc.get("source", "")
    size = {k: dump(OUT / f"{k}.geojson", v, note) for k, v in cells.items()}
    levels, report = [], {}
    for name, maxz, km2, tol, _ in LEVELS:
        boxes_r = {}
        for r, feats in low[name].items():
            n = dump(OUT / f"{name}-{r}.geojson", feats, note + f" Lakes of {km2} km² or more, simplified {tol}°.")
            bs = [shape(f["geometry"]).bounds for f in feats]
            boxes_r[r] = rnd([min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)])
            report[f"{name}-{r}"] = f"{len(feats)} lakes, {n // 1024} KB"
        levels.append({"name": name, "maxz": maxz, "boxes": boxes_r})
    (OUT / "index.json").write_text(json.dumps({"cell": CELL, "levels": levels,
        "cells": {k: rnd(boxes[k]) for k in sorted(cells)}}, separators=(",", ":")))
    print(f"{len(fc['features'])} lakes in {len(cells)} cells (largest {max(size.values()) // 1024} KB);", report)


if __name__ == "__main__":
    main()
