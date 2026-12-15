"""The atlas's study area, shared by the data scripts: regions, each a box with what in it is left out.

africa    Roman North Africa from the Atlantic coast of Mauretania Tingitana to Arae Philaenorum: Mauretania
          Tingitana and Caesariensis, Numidia, Africa Proconsularis and Tripolitania, with a margin. Left out:
          Sicily, Malta and the Pelagie/Pantelleria islands; the Iberian peninsula (north of 36°N west of
          Greenwich; the African coast there stays below 35.95°N), and the sea towards the Balearics (north of
          37.2°N west of 8°E; the coast of Numidia reaches 37.1°N at Cap Bougaroun).
hispania  The Iberian peninsula and the Balearics (Baetica, Lusitania, Tarraconensis), up to the Pyrenees: Gaul
          north of the crest is left out, by a line from the mouth of the Bidasoa (Hendaye) to Cap Cerbère,
          through the crest near Andorra (approximate: a few km either side). Africa south of 36°N is africa's.
gallia    Gallia Narbonensis, north of the Pyrenees: an outline drawn through the known towns of its border
          (NARBONENSIS; approximate, some 10 km either side): Tolosa and the Ruteni provinciales (Albi) in,
          the Cadurci, Ruteni (Rodez), Gabali and Vellavi of Aquitania out; along the Cévennes to the Rhône,
          Vienna in and Lugdunum out; up the Rhône to Genava and the south shore of Lake Geneva; down the Alps
          west of the Alpine provinces (Cularo, Vapincum, Reii in; Dinia, Eburodunum out) to the Varus, Antipolis
          in and Nicaea out. Joined to hispania by land: land routes may cross the Pyrenees.
galliae   The Three Gauls (Aquitania, Lugdunensis, Belgica) and the two Germanies west of the Rhine: north of
          the Pyrenees and Narbonensis; east to the Alps (the Valais and Raetia out: the border with Raetia at
          Ad Fines, Pfyn) and the left bank of the Rhine, from Lake Constance to Basel and down to its old
          mouth at Katwijk (the forts on the river in); at sea, through the Channel and the Strait of Dover
          (Britain out). The Agri Decumates beyond the Rhine are left out. Joined to gallia and hispania by land.

region_of(lon, lat) names the region of a point (None outside); the atlas splits some layers by region.
"""
WEST, SOUTH, EAST, NORTH = -10.0, 29.5, 19.5, 52.5  # the whole study area's box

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


NARBONENSIS = [(1.30, 42.20), (1.30, 42.85), (1.05, 43.25), (1.10, 43.75), (1.55, 43.95), (2.05, 44.05), (2.45, 44.10),
               (3.05, 44.20), (3.55, 44.35), (3.95, 44.75), (4.30, 45.10), (4.55, 45.40), (4.85, 45.65), (5.25, 45.82),
               (5.60, 45.95), (5.90, 46.15), (6.15, 46.30), (6.80, 46.42), (6.75, 46.05), (6.45, 45.75), (6.25, 45.40),
               (6.05, 45.05), (6.20, 44.75), (6.20, 44.35), (6.05, 44.10), (6.35, 43.85), (6.75, 43.80), (7.00, 43.70),
               (7.20, 43.66), (7.20, 42.90), (3.40, 42.20)]


def in_polygon(lon, lat, poly):
    inside = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > lat) != (y1 > lat) and lon < x0 + (lat - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


def in_gallia(lon, lat):
    if not (1.0 <= lon <= 7.3 and 42.2 <= lat <= 46.5) or in_hispania(lon, lat):
        return False
    p = _pyrenees_lat(lon)
    return (p is None or lat > p) and in_polygon(lon, lat, NARBONENSIS)


# Gaul and the Germanies west of the Rhine, with Narbonensis inside (tested first): the Pyrenees from Cap
# Cerbère west to Hendaye; at sea up the Atlantic, the Channel and the Strait of Dover to the old mouth of the
# Rhine; the Rhine, a little east of the river (Katwijk, Utrecht, Arnhem, Xanten, Neuss, Köln, Bonn,
# Koblenz, Bingen, Mainz, Worms, Speyer, Strasbourg, Breisach, Basel; east along it to Ad Fines/Pfyn); the
# border with Raetia and the Alps to the east end of Lake Geneva; Narbonensis's eastern border to the sea.
GALLIAE = [(3.17, 42.43), (2.50, 42.36), (2.05, 42.52), (1.45, 42.65), (-0.52, 42.80), (-1.79, 43.37),
           (-2.6, 43.6), (-6.0, 46.5), (-6.0, 48.9), (-5.0, 49.4), (-3.0, 49.9), (-1.5, 50.15), (0.5, 50.6),
           (1.55, 51.02), (2.6, 51.5), (4.1, 52.25), (4.45, 52.25), (5.12, 52.13), (5.40, 52.01), (5.95, 52.02),
           (6.18, 51.88), (6.50, 51.68), (6.80, 51.44), (6.75, 51.22), (7.01, 50.95), (7.15, 50.74),
           (7.28, 50.58), (7.45, 50.45), (7.63, 50.37), (7.63, 50.22), (7.93, 49.99), (8.30, 50.02),
           (8.40, 49.63), (8.47, 49.32), (8.32, 49.05), (7.83, 48.58), (7.62, 48.03), (7.62, 47.58),
           (8.30, 47.62), (8.66, 47.72), (8.95, 47.62), (8.90, 47.20), (8.60, 46.80), (8.10, 46.60),
           (7.50, 46.40), (6.85, 46.36), (6.80, 46.42), (6.75, 46.05), (6.45, 45.75), (6.25, 45.40),
           (6.05, 45.05), (6.20, 44.75), (6.20, 44.35), (6.05, 44.10), (6.35, 43.85), (6.75, 43.80),
           (7.00, 43.70), (7.20, 43.66), (7.20, 42.90), (3.40, 42.20)]


def in_galliae(lon, lat):
    if not (-6.0 <= lon <= 9.0 and 42.2 <= lat <= 52.3) or in_hispania(lon, lat) or in_gallia(lon, lat):
        return False
    p = _pyrenees_lat(lon)
    return (p is None or lat > p) and in_polygon(lon, lat, GALLIAE)


REGIONS = {"africa": in_africa, "hispania": in_hispania, "gallia": in_gallia, "galliae": in_galliae}
# Regions joined by land: a land route may run from one to the other (their roads read together).
LAND_GROUPS = [{"africa"}, {"hispania", "gallia", "galliae"}]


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
# starts or ends in it (a land route needs the roads of the regions joined by land to its ends: LAND_GROUPS).
BOXES = {"africa": [-10.0, 29.5, 19.5, 37.7], "hispania": [-10.0, 36.0, 4.4, 44.0], "gallia": [1.0, 42.2, 7.3, 46.5], "galliae": [-6.0, 42.5, 9.0, 52.3]}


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
