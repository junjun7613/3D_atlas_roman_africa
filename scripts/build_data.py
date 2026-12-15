"""Build web/data/*.geojson for the Africa Proconsularis 3D atlas.

Inputs (in raw/, fetched by scripts/fetch_data.sh):
  pleiades-places-latest.csv.gz   Pleiades places dump (CC BY 3.0)
  itinere_roads.gpkg              Itiner-e static version 2024, Zenodo 10.5281/zenodo.17122148 (CC BY 4.0)
  awmc_provinces_200.geojson      AWMC provincial boundary lines, AD 200 (ODbL)

Outputs (in web/data/):
  places.geojson      Pleiades places attested in the Roman or Late Antique period
  by-region/<region>/roads.geojson  Itiner-e road segments touching the study area (WGS84), by region
  boundaries.geojson  AWMC province boundary lines (AD 200) in the study area
"""

import csv
import gzip
import json
import math
import sqlite3
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw"
OUT = ROOT / "web" / "data"

sys.path.insert(0, str(Path(__file__).resolve().parent))
from area import in_area, is_african, write_by_region  # noqa: E402  (study area: scripts/area.py)

PERIODS = {"roman", "late-antique"}

# Pleiades feature types grouped into the categories shown in the atlas legend.
CATEGORY = {
    "settlement": "settlement", "settlement-modern": "settlement", "port": "settlement",
    "urban": "settlement", "village": "settlement", "station": "station",
    "villa": "villa", "farm": "villa", "estate": "villa",
    "fort": "military", "fort-2": "military", "fortified-settlement": "military",
    "military-base": "military", "military-installation-or-camp-temporary": "military",
    "tower-defensive": "military", "wall-2": "military", "fossatum": "military",
    "temple": "religious", "temple-2": "religious", "sanctuary": "religious",
    "church": "religious", "church-2": "religious", "basilica": "religious",
    "monastery": "religious", "cemetery": "religious", "tomb": "religious",
    "theatre": "monument", "amphitheatre": "monument", "circus": "monument",
    "bath": "monument", "monument": "monument", "arch": "monument",
    "forum": "monument", "aqueduct": "monument", "bridge": "monument",
    "cistern": "monument", "dam": "monument",
    "river": "natural", "mountain": "natural", "cape": "natural", "island": "natural",
    "spring": "natural", "lake": "natural", "bay": "natural", "salt-marsh": "natural",
    "oasis": "natural", "plain": "natural", "hill": "natural", "lagoon": "natural",
}
# Principal cities labelled at low zoom (Pleiades IDs).
MAJOR = {
    "314921", "315248", "315038", "315223", "314912", "315152", "315220", "315267", "324774",
    "324816", "324835", "324716", "324767", "324827", "324653", "324825", "344380", "344456",
    "344448", "344282", "344496", "324831", "324665", "324684", "315093", "314892", "315247",
    "315174", "344439", "305090", "315253", "344377", "324828", "324694", "324817", "315085",
    # Numidia west of 7°E and the Mauretanias
    "305064", "334636", "334570", "305068", "305153", "305142", "295279", "295363", "295276", "295221",
    "285503", "285501", "285521", "285512", "275736", "275740", "275666", "275696", "275599",
    # Hispania
    "246349", "265849", "256155", "256128", "256210", "256231", "256177", "246344", "266021", "266090",
    "266066", "266036", "246345", "236352", "236377", "236525", "256338", "236443", "246343", "246382",
    "265963", "266004", "246523", "236512", "256151", "265855", "246431", "246279", "246247", "256358",
    # Gallia Narbonensis
    "246347", "148142", "148217", "148127", "157836", "148054", "167719", "246694", "148056", "148053",
    "148228", "167718", "157812", "148004", "246294", "177528", "246348", "148093", "147985", "167734",
    "148036", "147993", "148027", "167629", "148121", "148107",
    # The Three Gauls and the two Germanies
    "167717", "138248", "109126", "108894", "108751", "109169", "108945", "177460", "138207", "138458",
    "138422", "138203", "138202", "109008", "109321", "108927", "108754", "177494", "177495", "177661",
    "98921", "108896", "108818", "109215", "69491", "138298", "109287", "138281", "108729", "138206",
    "177657", "177441", "246477", "138329", "138579", "138255", "138400", "138323", "99003", "108788",
    "109194", "108772", "108844", "109398", "138650", "109224", "108820", "108903", "109069", "108867",
    "246461", "246380", "138169", "108746", "69511", "108774", "108775", "109396", "177496", "99046",
    "108809", "177434",
}

CATEGORY_ORDER = ["settlement", "military", "station", "religious", "monument", "villa", "natural", "other"]



def categorize(types):
    cats = {CATEGORY.get(t, "other") for t in types} or {"other"}
    return min(cats, key=CATEGORY_ORDER.index)


def build_places():
    csv.field_size_limit(sys.maxsize)
    feats = []
    with gzip.open(RAW / "pleiades-places-latest.csv.gz", "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            if not r["reprLat"]:
                continue
            lon, lat = float(r["reprLong"]), float(r["reprLat"])
            if not (in_area(lon, lat) and is_african(lon, lat)):
                continue
            periods = [p.strip() for p in r["timePeriodsKeys"].split(",") if p.strip()]
            if not PERIODS & set(periods):
                continue
            types = [t.strip() for t in r["featureTypes"].split(",") if t.strip() and t.strip() != "unlabeled"]
            if {"label", "people", "road", "unlocated", "region", "province-2"} & set(types):
                continue  # labels, peoples, regions and road-as-place records are not point sites
            feats.append({
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [round(lon, 5), round(lat, 5)]},
                "properties": {
                    "id": r["id"],
                    "title": r["title"],
                    "description": r["description"],
                    "types": ", ".join(types),
                    "category": categorize(types),
                    "periods": ", ".join(periods),
                    "minDate": int(r["minDate"]) if r["minDate"] else None,
                    "maxDate": int(r["maxDate"]) if r["maxDate"] else None,
                    "precision": r["locationPrecision"],
                    "major": r["id"] in MAJOR,
                    "authors": r["authors"],
                },
            })
    return feats


def clip_lines(path, keep_props):
    """Keep line parts with at least one vertex inside the study area (no geometric clipping)."""
    data = json.loads((RAW / path).read_text(encoding="utf-8"))
    feats = []
    for f in data["features"]:
        g = f.get("geometry")
        if not g:
            continue
        parts = g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]
        parts = [[[round(x, 5), round(y, 5)] for x, y, *_ in p] for p in parts if p]
        parts = [p for p in parts if len(p) > 1 and any(in_area(x, y) and is_african(x, y) for x, y in p)]
        if not parts:
            continue
        props = {k: f["properties"].get(k) for k in keep_props}
        feats.append({"type": "Feature", "geometry": {"type": "MultiLineString", "coordinates": parts}, "properties": props})
    return feats


# --- Itiner-e (GeoPackage, EPSG:3395 World Mercator) ---------------------------------

WGS84_A = 6378137.0
WGS84_E = math.sqrt(2 / 298.257223563 - (1 / 298.257223563) ** 2)


def mercator3395_to_lonlat(x, y):
    lon = math.degrees(x / WGS84_A)
    t = math.exp(-y / WGS84_A)
    lat = math.pi / 2 - 2 * math.atan(t)
    for _ in range(10):
        es = WGS84_E * math.sin(lat)
        nxt = math.pi / 2 - 2 * math.atan(t * ((1 - es) / (1 + es)) ** (WGS84_E / 2))
        if abs(nxt - lat) < 1e-12:
            break
        lat = nxt
    return lon, math.degrees(lat)


def gpkg_lines(blob):
    """Decode a GeoPackage geometry blob holding a (Multi)LineString into lists of (x, y)."""
    flags = blob[3]
    env_len = {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(flags >> 1) & 7]
    wkb = memoryview(blob)[8 + env_len:]
    lines, pos = [], 0

    def read_geom():
        nonlocal pos
        bo = "<" if wkb[pos] == 1 else ">"
        gtype = struct.unpack_from(bo + "I", wkb, pos + 1)[0]
        pos += 5
        dims = 3 if (gtype // 1000 in (1, 2) or gtype & 0x80000000) else 2
        dims += 1 if gtype // 1000 == 3 else 0
        base = (gtype & 0xFFFF) % 1000
        if base == 2:
            n = struct.unpack_from(bo + "I", wkb, pos)[0]; pos += 4
            pts = [struct.unpack_from(bo + "2d", wkb, pos + i * 8 * dims) for i in range(n)]
            pos += n * 8 * dims
            lines.append(pts)
        elif base == 5:
            n = struct.unpack_from(bo + "I", wkb, pos)[0]; pos += 4
            for _ in range(n):
                read_geom()
        else:
            raise ValueError(f"unexpected WKB type {gtype}")

    read_geom()
    return lines


def construction_year(text):
    """'Hadrian (123 CE)' -> 123, 'Gnaeus Egnatius (146 BCE)' -> -146; earliest year of a range."""
    import re
    m = re.search(r"\((\d+)(?:\s*-\s*\d+)?\s*(BCE|CE)\)", text or "")
    if not m:
        return None
    y = int(m.group(1))
    return -y if m.group(2) == "BCE" else y


def nz(v):
    return None if v in (None, "", 9999, 9999.0) else v


def build_itinere_roads():
    con = sqlite3.connect(RAW / "itinere_roads.gpkg")
    rows = con.execute(
        "SELECT fid, geom, Name, Type, Segment_s, Cons_per_e, Itinerary, Bibliograp, Citation, "
        "Lower_Date, Upper_Date, Descriptio FROM itinere_roads_simplify")
    feats = []
    for fid, geom, name, rtype, cert, cons, itin, bib, cit, lo, up, desc in rows:
        if not geom:
            continue
        parts = []
        for line in gpkg_lines(geom):
            pts = []
            for x, y in line:
                lon, lat = mercator3395_to_lonlat(x, y)
                pt = [round(lon, 5), round(lat, 5)]
                if not pts or pts[-1] != pt:
                    pts.append(pt)
            if len(pts) > 1 and any(in_area(*pt) and is_african(*pt) for pt in pts):
                parts.append(pts)
        if not parts:
            continue
        feats.append({
            "type": "Feature",
            "geometry": {"type": "MultiLineString", "coordinates": parts},
            "properties": {
                "fid": fid, "name": nz(name), "type": nz(rtype), "certainty": nz(cert),
                "construction": nz(cons), "itinerary": nz(itin), "bibliography": nz(bib),
                "compiler": nz(cit), "constructionYear": construction_year(cons), "lowerDate": nz(lo), "upperDate": nz(up), "description": nz(desc),
            },
        })
    return feats


def write(name, feats):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{name}: {len(feats)} features")


if __name__ == "__main__":
    places = build_places()
    write("places.geojson", places)
    from collections import Counter
    print("  categories:", dict(Counter(f["properties"]["category"] for f in places).most_common()))
    roads = build_itinere_roads()
    print("roads.geojson by region:", write_by_region(OUT, "roads.geojson", {"type": "FeatureCollection", "features": roads}))
    print("  roads:", dict(Counter((f["properties"]["type"], f["properties"]["certainty"]) for f in roads)))
    write("boundaries.geojson", clip_lines("awmc_provinces_200.geojson", ["OBJECTID"]))
