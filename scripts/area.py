"""The atlas's study area, shared by the data scripts: regions, each a box with what in it is left out.

africa    Roman North Africa from the Atlantic coast of Mauretania Tingitana to Arae Philaenorum: Mauretania
          Tingitana and Caesariensis, Numidia, Africa Proconsularis and Tripolitania, with a margin. Left out:
          Sicily, Malta and the Pelagie/Pantelleria islands; the Iberian peninsula (north of 36°N west of
          Greenwich; the African coast there stays below 35.95°N), and the sea towards the Balearics (north of
          37.2°N west of 8°E; the coast of Numidia reaches 37.1°N at Cap Bougaroun).
hispania  The Iberian peninsula and the Balearics (Baetica, Lusitania, Tarraconensis), up to the Pyrenees: Gaul
          north of the crest is left out, by a line from the mouth of the Bidasoa (Hendaye) to Cap Cerbère,
          through the crest near Andorra (approximate: a few km either side). Africa south of 36°N is africa's.

region_of(lon, lat) names the region of a point (None outside); the atlas splits some layers by region.
"""
WEST, SOUTH, EAST, NORTH = -10.0, 29.5, 19.5, 44.0  # the whole study area's box (the sea mask's, roughly)

# The Pyrenees, west to east: Hendaye, the crest at Somport, Andorra, north of the Cerdanya (Llívia, Iulia
# Libica, stays in), Coll d'Ares, Cap Cerbère.
PYRENEES = [(-1.79, 43.37), (-0.52, 42.80), (1.45, 42.65), (2.05, 42.52), (2.50, 42.36), (3.17, 42.43)]


def _pyrenees_lat(lon):
    for (x0, y0), (x1, y1) in zip(PYRENEES, PYRENEES[1:]):
        if x0 <= lon <= x1:
            return y0 + (y1 - y0) * (lon - x0) / (x1 - x0)
    return None


def in_africa(lon, lat):
    return (-10.0 <= lon <= 19.5 and 29.5 <= lat <= 37.7
            and not (lon > 11.3 and lat > 35.4) and not (lon < 0 and lat >= 36.0) and not (lon < 8 and lat > 37.2))


def in_hispania(lon, lat):
    if not (-10.0 <= lon <= 4.4 and 36.0 <= lat <= 44.0):
        return False
    p = _pyrenees_lat(lon)
    if p is not None and lat > p:
        return False
    return not (lon > 3.17 and lat > 42.2)  # the Gulf of Lion past Cap Cerbère


REGIONS = {"africa": in_africa, "hispania": in_hispania}


def region_of(lon, lat):
    return next((k for k, f in REGIONS.items() if f(lon, lat)), None)


def in_study(lon, lat):
    return region_of(lon, lat) is not None


# Kept for the scripts written for Africa alone.
def in_area(lon, lat):
    return WEST <= lon <= EAST and SOUTH <= lat <= NORTH


is_african = in_study


def in_study_df(df):
    """Rows of a pandas frame with Longitude / Latitude columns that fall in the study area."""
    ok = [in_study(x, y) for x, y in zip(df.Longitude, df.Latitude)]
    return df[ok]


in_africa_df = in_study_df


# ---- Layers split by region: web/data/by-region/<region>/<name> and by-region/index.json ----------------
# The atlas reads a region's roads, milestones and inscriptions only when the map shows the region or a trip
# starts or ends in it (the regions are not joined by land, so a land route needs one region's roads).
BOXES = {"africa": [-10.0, 29.5, 19.5, 37.7], "hispania": [-10.0, 36.0, 4.4, 44.0]}


def feature_region(f):
    """A point's region; a line's: that of its first vertex in the study area."""
    g = f["geometry"]
    pts = [g["coordinates"]] if g["type"] == "Point" else [p for line in (g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]) for p in line]
    return next((r for p in pts if (r := region_of(p[0], p[1]))), None)


def write_by_region(out_dir, name, fc):
    """Write fc's features to out_dir/by-region/<region>/<name> (same top-level keys); returns {region: n}."""
    import json
    from pathlib import Path
    groups = {k: [] for k in REGIONS}
    for f in fc["features"]:
        r = feature_region(f)
        if r: groups[r].append(f)
    base = Path(out_dir) / "by-region"
    for k, feats in groups.items():
        (base / k).mkdir(parents=True, exist_ok=True)
        (base / k / name).write_text(json.dumps({**fc, "features": feats}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (base / "index.json").write_text(json.dumps({"regions": {k: {"box": BOXES[k]} for k in REGIONS}}, separators=(",", ":")))
    return {k: len(v) for k, v in groups.items()}


def read_by_region(out_dir, name):
    """All regions' features of a layer, as one FeatureCollection."""
    import json
    from pathlib import Path
    feats = []
    for k in REGIONS:
        p = Path(out_dir) / "by-region" / k / name
        if p.exists(): feats += json.loads(p.read_text())["features"]
    return {"type": "FeatureCollection", "features": feats}
