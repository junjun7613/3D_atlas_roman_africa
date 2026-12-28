"""Build web/data/sites/<site>/site.json: the city detail maps (web/site.html).

For each site, a curated list of buildings (source.json and buildings/*/building.json in the site's folder): name,
kind, date and a short description written from the cited sources, an outline from OpenStreetMap where one is mapped, else the Wikidata point. The OSM ruins of
Uthina carry no names: an outline is given to a building when its Wikidata coordinates fall inside it (or
within OSM_MATCH_M of its centre), and the rest are shown as unidentified remains.

Inscriptions: LIRE v3.0 (dated inscriptions from EDCS/EDH) of the site, put on a building where the EDH findspot
names it (BUILDING["findspot"], a regex on findspot_clean), else listed for the city. Finds: Wikidata items whose
place of discovery (P189) is the site or a building, put on a building where a cited source says where in the
city they were found (BUILDING["finds"]).

Inputs: raw/sites/<site>/osm.json and wikidata.json (scripts/fetch_sites.py), raw/lire/LIRE_v3-0.parquet.
Run: uv run --with "pandas<3" --with pyarrow python scripts/build_sites.py [site …]
"""
import json
import math
import re
import struct
import sys
import zipfile
from pathlib import Path

import site_records

ROOT = Path(__file__).resolve().parent.parent
OSM_MATCH_M = 40

# A site is a folder, web/data/sites/<site>/: source.json (written by hand: what is said of the site, the order of its
# buildings, its old plans), site.json (built by this, read by the pages), maps/, and buildings/<id>/, each with a
# building.json (by hand: its entry, its files, its old plans, sources and licences) and its files beside it (model,
# maps, textures, photo), so that a folder can be given away whole (scripts/export_package.py puts the viewer to it).
DATA = ROOT / "web" / "data" / "sites"


def load_site(key):
    """source.json and the building.json of each building, as one: {…, buildings: […], overlays: […]}."""
    site = json.loads((DATA / key / "source.json").read_text())
    folders = [f"{key}/buildings/{i}" for i in site["buildings"]]
    entries = [json.loads((DATA / f / "building.json").read_text()) for f in folders]
    for i, e in zip(site["buildings"], entries):
        if not e["site"] == key or not e["id"] == e["building"]["id"] == i:
            raise SystemExit(f"{key}/buildings/{i}/building.json: its site or id is another's")
        for f in e["files"].values():
            if not (DATA / key / "buildings" / i / f).exists():
                raise SystemExit(f"{key}/buildings/{i}: no {f} (in the files of building.json)")
    # a structure shown in another building's model: said on both sides
    holds = {(i, h["id"]) for i, e in zip(site["buildings"], entries) for h in e.get("model_holds", []) if "id" in h}
    within = {(e["building"]["in_model"], i) for i, e in zip(site["buildings"], entries) if "in_model" in e["building"]}
    if holds != within or any(not e["building"].get("model") for i, e in zip(site["buildings"], entries) if e.get("model_holds")):
        raise SystemExit(f"{key}: model_holds and in_model do not agree, or no model: {sorted(holds ^ within)}")
    # a building whose place is not known: only {"id"} in the list of source.json, the rest in its folder (collect.py accept)
    for n, u in enumerate(site["unlocated"]):
        if "id" in u:
            b = json.loads((DATA / key / "buildings" / u["id"] / "building.json").read_text())["building"]
            if b["id"] != u["id"] or u["id"] in site["buildings"]:
                raise SystemExit(f"{key}/buildings/{u['id']}: its id is another's, or it is in both lists of source.json")
            site["unlocated"][n] = {k: b[k] for k in ("id", "name", "desc", "src", "findspot") if k in b}
    stray = {p.parent.name for p in (DATA / key / "buildings").glob("*/building.json")} - set(site["buildings"]) - {u.get("id") for u in site["unlocated"]}
    if stray:
        raise SystemExit(f"{key}/source.json: buildings not in its list: {sorted(stray)}")
    maps = [(key, o) for o in site.pop("maps")] + [(f, o) for f, e in zip(folders, entries) for o in e["maps"]]
    site["overlays"] = [{**o, "file": f"{f}/{o['file']}"} for f, o in maps]
    site["buildings"] = [{**e["building"], **({"folder": f"sites/{f}"} if e["files"] else {})} for f, e in zip(folders, entries)]
    return site


def write_world_file(o):
    """The place of a map for GIS programs (EPSG:4326), beside its picture: .pgw."""
    from PIL import Image
    p = DATA / o["file"]
    w, h = Image.open(p).size
    tl, tr, _, bl = o["corners"]
    ax, ay, bx, by = (tr[0] - tl[0]) / w, (tr[1] - tl[1]) / w, (bl[0] - tl[0]) / h, (bl[1] - tl[1]) / h
    c = [ax, ay, bx, by, tl[0] + (ax + bx) / 2, tl[1] + (ay + by) / 2]
    p.with_suffix(".pgw").write_text("".join(f"{v:.12f}\n" for v in c))


SITES = {p.parent.name: load_site(p.parent.name) for p in sorted(DATA.glob("*/source.json"))}

KIND_JA = {"temple": "神殿", "spectacle": "見世物の施設", "baths": "浴場", "house": "邸宅", "water": "水道・貯水",
           "bridge": "橋", "defense": "城壁・防衛", "ruin": "遺構", "public": "広場・公共建築", "church": "教会", "port": "港",
           "quarter": "街区", "necropolis": "墓地・聖域"}
INSCR_TYPE_JA = {
    "honorific inscription": "顕彰碑", "building/dedicatory inscription": "建築・奉献碑", "votive inscription": "奉納碑",
    "identification inscription": "名を記した銘", "owner/artist inscription": "所有者・製作者の銘",
    "mile-/leaguestone": "里程標", "epitaph": "墓碑",
}


def dist_m(a, b):
    kx = 111320 * math.cos(math.radians(b[1]))
    return math.hypot((a[0] - b[0]) * kx, (a[1] - b[1]) * 110950)


def inside(pt, ring):
    x, y, c = pt[0], pt[1], False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


def ring_of(geom):
    return [[round(p["lon"], 6), round(p["lat"], 6)] for p in geom]


def osm_shapes(osm):
    """OSM element key → {"outer": ring, "inner": [rings], "tags"}; ways and multipolygon relations."""
    out = {}
    for e in osm["elements"]:
        if e["type"] == "way" and e.get("geometry") and e["geometry"][0] == e["geometry"][-1]:
            out[f"way/{e['id']}"] = {"outer": ring_of(e["geometry"]), "inner": [], "tags": e.get("tags", {})}
        elif e["type"] == "way" and e.get("geometry"):   # open ways (aqueducts): drawn only when a building names them
            out[f"way/{e['id']}"] = {"line": ring_of(e["geometry"]), "tags": e.get("tags", {})}
        elif e["type"] == "relation":
            outer = [ring_of(m["geometry"]) for m in e.get("members", []) if m.get("role") == "outer" and m.get("geometry")]
            inner = [ring_of(m["geometry"]) for m in e.get("members", []) if m.get("role") == "inner" and m.get("geometry")]
            if outer:
                out[f"relation/{e['id']}"] = {"outer": outer[0], "inner": inner, "tags": e.get("tags", {})}
    # ways that are members of a relation are drawn with it
    for e in osm["elements"]:
        if e["type"] == "relation":
            for m in e.get("members", []):
                out.pop(f"way/{m['ref']}", None)
    return out


def centroid(ring):
    return [sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring)]


def commons_file(url):
    """Special:FilePath URL → file name (for thumbnails and the file page with its licence)."""
    return url.rsplit("/", 1)[-1] if url else None


def inscriptions(place):
    import pandas as pd
    df = pd.read_parquet(ROOT / "raw" / "lire" / "LIRE_v3-0.parquet",
                         columns=["EDCS-ID", "EDH-ID", "findspot_ancient_clean", "findspot_clean", "not_before",
                                  "not_after", "type_of_inscription_clean", "type_of_monument_clean", "inscription"])
    s = df[df.findspot_ancient_clean.fillna("") == place].sort_values(["not_before", "not_after"])
    out = []
    for _, r in s.iterrows():
        fs = r.findspot_clean if isinstance(r.findspot_clean, str) and r.findspot_clean != "NULL" else None
        t = r.type_of_inscription_clean if isinstance(r.type_of_inscription_clean, str) and r.type_of_inscription_clean != "NULL" else None
        out.append({"edh": r["EDH-ID"] or None, "edcs": r["EDCS-ID"] or None,
                    "nb": None if pd.isna(r.not_before) else int(r.not_before),
                    "na": None if pd.isna(r.not_after) else int(r.not_after),
                    "findspot": fs, "type": INSCR_TYPE_JA.get(t, t),
                    "text": (r.inscription or "").strip()})
    return out


def place_overlay(o):
    """Corners of the frame from a plan point put on a known spot, the plan's up bearing and its scale."""
    pl = o["place"]
    lon0, lat0 = pl["lonlat"]
    kx, ky = 111320 * math.cos(math.radians(lat0)), 110950
    th = math.radians(pl["up_bearing"])
    up, right = (math.sin(th), math.cos(th)), (math.sin(th + math.pi / 2), math.cos(th + math.pi / 2))

    def ll(x, y):
        dx, dy = (x - pl["at_px"][0]) / pl["px_per_m"], (pl["at_px"][1] - y) / pl["px_per_m"]
        e, n = dx * right[0] + dy * up[0], dx * right[1] + dy * up[1]
        return [round(lon0 + e / kx, 7), round(lat0 + n / ky, 7)]
    x0, y0, x1, y1 = o["frame"]
    return {"corners": [ll(x0, y0), ll(x1, y0), ll(x1, y1), ll(x0, y1)], "m_per_px": round(1 / pl["px_per_m"], 4)}


def overlay_image(key, o):
    """Cut the frame from the scan and make the paper transparent (ink in dark brown)."""
    from PIL import Image
    import numpy as np
    Image.MAX_IMAGE_PIXELS = None
    src = ROOT / "raw" / "sites" / key / "scans" / o["page_png"]
    dst = DATA / o["file"]
    if not src.exists():
        if not dst.exists():
            raise SystemExit(f"missing scan {src}")
        return
    im = Image.open(src).convert("L").crop(tuple(o["frame"]))
    if im.width > 2200:
        im = im.resize((im.width * 2 // 3, im.height * 2 // 3), Image.LANCZOS)
    a = np.asarray(im).astype(float)
    rgba = np.zeros(a.shape + (4,), np.uint8)
    rgba[..., :3] = (40, 26, 12)
    rgba[..., 3] = (np.clip((235 - a) / 150, 0, 1) * 255).astype(np.uint8)
    Image.fromarray(rgba).save(dst, optimize=True)


def fit_overlay(o):
    """Similarity fit page px → local metres around the first control point; corners of the frame in lon/lat."""
    import numpy as np
    lon0, lat0 = o["control"][0][2]
    kx, ky = 111320 * math.cos(math.radians(lat0)), 110950
    P = np.array([complex(px[0], -px[1]) for _, px, _ in o["control"]])
    Rr = np.array([complex((ll[0] - lon0) * kx, (ll[1] - lat0) * ky) for _, _, ll in o["control"]])
    (a, b), *_ = np.linalg.lstsq(np.vstack([P, np.ones(len(P))]).T, Rr, rcond=None)
    ll = lambda x, y: (lambda z: [round(lon0 + z.real / kx, 6), round(lat0 + z.imag / ky, 6)])(a * complex(x, -y) + b)
    x0, y0, x1, y1 = o["frame"]
    res = [round(abs(r)) for r in Rr - (a * P + b)]
    return {"corners": [ll(x0, y0), ll(x1, y0), ll(x1, y1), ll(x0, y1)], "m_per_px": round(abs(a), 3),
            "residual_m": {c[0]: r for c, r in zip(o["control"], res)}}


def plan_fit(site, shapes):
    """A plan read off in its pixels (scripts/data/<site["plan"]>): a similarity fit, plan px → lon/lat, on the
    centroids of the OSM outlines of its control buildings. Returns (px → [lon, lat], plan, residuals in m)."""
    import numpy as np
    plan = json.loads((ROOT / "scripts" / "data" / site["plan"]).read_text())
    lon0, lat0 = site["center"]
    kx, ky = 111320 * math.cos(math.radians(lat0)), 110950
    P = np.array([complex(x, -y) for _, _, (x, y) in plan["control"]])
    R = np.array([(lambda c: complex((c[0] - lon0) * kx, (c[1] - lat0) * ky))(centroid(shapes[k]["outer"])) for _, k, _ in plan["control"]])
    (a, b), *_ = np.linalg.lstsq(np.vstack([P, np.ones(len(P))]).T, R, rcond=None)
    ll = lambda x, y: (lambda z: [round(lon0 + z.real / kx, 6), round(lat0 + z.imag / ky, 6)])(a * complex(x, -y) + b)
    return ll, plan, {c[0]: round(abs(r)) for c, r in zip(plan["control"], R - (a * P + b))}


# --- Digital Roman Carthage (Chris Saladin, Rowan University): the layers of its Roman city map, as shapefiles
# (Web Mercator) in zips from DRUM, https://hdl.handle.net/11299/265201, put in raw/sites/carthago/drc by hand.
# Each structure says, century by century from the 2nd BCE to the 7th CE, whether it stood (yes / maybe / no);
# the text fields are cut at 254 characters by the shapefile format.
DRC_CITE = ("Saladin, Christopher. (2024). Digital Roman Carthage - Version I. Retrieved from the Data Repository "
            "for the University of Minnesota (DRUM), https://hdl.handle.net/11299/265201.")   # as DRUM gives it
DRC_C = ["-2", "-1", "1", "2", "3", "4", "5", "6", "7"]   # the centuries of the century code, in order
DRC_LAYERS = [
    # id, zip, shapefile, title, centuries' fields (in DRC_C order, None where the layer has none), fields
    ("insula", "DRC_V1_street_grid", "Street_Grid_-_Insulae", "推定の街区（インスラ）", None,
     {"src": "Source"}),
    ("wall", "DRC_V1_Theodosian_Wall", "Theodosian_Wall", "テオドシウスの城壁（425年ごろ）", None,
     {"ev": "evidence", "src": "source"}),
    ("infra", "DRC_V1_infrastructure", "Infrastructure", "港と基礎（インフラ）",
     ["second_cen", "first_cent", "first_ce_1", "second_CE", "third_CE", "fourth_CE", "fifth_CE", "sixth_CE", "seventh_CE"],
     {"name": "Name", "period": "Period", "desc": "Descriptio", "basis": "Dating_Bas", "src": "Source"}),
    ("water", "DRC_V1_waterworks", "Roman_Waterworks", "水道・貯水槽",
     [None, "first_cent", "first_ce_1", "second_cen", "third_cent", "fourth_cen", "fifth_cent", "sixth_cent", "seventh_ce"],
     {"name": "structure", "type": "type", "district": "district", "period": "period", "dates": "dates", "desc": "descriptio",
      "exc": "excavation", "src": "source", "notes": "notes", "basis": "basis_of_d", "att": "Attachment"}),
    ("bldg", "DRC_V1_excavated building schematics", "Roman_building_schematics", "発掘された建物の平面",
     ["second_cen", "first_cent", "first_ce_1", "second_c_1", "third_cent", "fourth_cen", "fifth_cent", "sixth_cent", "seventh_ce"],
     {"name": "building_n", "type": "type", "fn": "Function_", "district": "district", "dates": "dates", "period": "period",
      "desc": "descriptio", "src": "source", "exc": "excavation", "ev": "evidence_s", "notes": "notes", "att": "attachment"}),
    ("conj", "DRC_V1_Roman_structures_with_limited_evidence", "Conjectured_Structures", "証拠の乏しい建物（推定の位置）",
     ["second_BCE", None, "first_CE", "second_CE", "third_CE", "fourth_CE", "fifth_CE", "sixth_CE", "seventh_CE"],
     {"name": "Name", "fn": "Type", "district": "District", "period": "Period", "desc": "Descriptio", "basis": "Basis", "src": "Source"}),
]
# the kind of a building, from the first word of its function: the colours of site.html's KIND
DRC_FN = [("relig", "temple"), ("temple", "temple"), ("funer", "necropolis"), ("domestic", "house"), ("villa", "house"),
          ("commercial", "port"), ("monument", "public"), ("civic", "public"), ("forum", "public"), ("hyg", "baths"),
          ("entertain", "spectacle"), ("defens", "defense"), ("military", "defense"), ("infra", "water")]


def read_dbf(b):
    n, hl, rl = struct.unpack("<4xIHH", b[:12])
    fields, o = [], 32
    while b[o] != 0x0D:
        fields.append((b[o:o + 11].split(b"\0")[0].decode(), b[o + 16]))
        o += 32
    recs = []
    for i in range(n):
        r, o, d = b[hl + i * rl:hl + (i + 1) * rl], 1, {}
        for name, ln in fields:
            d[name] = r[o:o + ln].decode("utf-8", "replace").replace("\x08", "").strip()
            o += ln
        recs.append(d)
    return recs


def merc_ll(x, y):
    return [round(math.degrees(x / 6378137), 6), round(math.degrees(2 * math.atan(math.exp(y / 6378137)) - math.pi / 2), 6)]


def read_shp(b):
    """The shapes of a polyline or polygon shapefile: a list of parts (lon/lat rings) per record, None for a null shape."""
    o, out = 100, []
    while o < len(b):
        cl = struct.unpack(">i", b[o + 4:o + 8])[0]
        rec, o = b[o + 8:o + 8 + cl * 2], o + 8 + cl * 2
        if struct.unpack("<i", rec[:4])[0] == 0:
            out.append(None)
            continue
        nparts, npts = struct.unpack("<ii", rec[36:44])
        starts = list(struct.unpack(f"<{nparts}i", rec[44:44 + 4 * nparts])) + [npts]
        q = 44 + 4 * nparts
        pts = [merc_ll(*struct.unpack("<dd", rec[q + 16 * k:q + 16 * k + 16])) for k in range(npts)]
        parts = []
        for a, z in zip(starts, starts[1:]):
            p = [c for i, c in enumerate(pts[a:z]) if i == 0 or c != pts[a + i - 1]]
            if len(p) >= 2:
                parts.append(p)
        out.append(parts)
    return out


def ring_area(r):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1])) / 2


def drc_layers(site_raw):
    feats, counts = [], {}
    for lid, zname, shp, title, cfields, fields in DRC_LAYERS:
        with zipfile.ZipFile(site_raw / f"{zname}.zip") as z:
            recs = read_dbf(z.read(f"{shp}.dbf"))
            shapes = read_shp(z.read(f"{shp}.shp"))
        n = 0
        for rec, parts in zip(recs, shapes):
            if not parts:
                continue
            if lid == "insula":   # polygons: clockwise rings are outer, the others holes of the outer before them
                polys = []
                for p in parts:
                    if ring_area(p) < 0 or not polys:
                        polys.append([p])
                    else:
                        polys[-1].append(p)
                geom = {"type": "Polygon", "coordinates": polys[0]} if len(polys) == 1 else {"type": "MultiPolygon", "coordinates": polys}
            else:
                geom = {"type": "LineString", "coordinates": parts[0]} if len(parts) == 1 else {"type": "MultiLineString", "coordinates": parts}
            p = {"L": lid}
            for k, f in fields.items():
                v = rec.get(f, "")
                if v and v.upper() != "NA":
                    p[k] = v + ("…" if len(v) >= 254 else "")
            if cfields:
                code = {"yes": "y", "maybe": "m", "no": "n"}
                p["c"] = "".join(code.get(rec.get(f, "").lower(), "?") if f else "?" for f in cfields)
            elif lid == "wall":
                p["c"] = "nnnnnnyyy"   # built about 425 CE
            else:
                p["c"] = "nyyyyyyyy"   # the colony's grid, laid out under Augustus
            if lid == "insula" and rec.get("centuriati") == "no":
                p["off"] = 1   # off the regular grid (the blocks at its edges)
            fn = (p.get("fn") or p.get("type") or "").lower()
            if lid == "infra":   # the harbour works, and the substructures of the forum on Byrsa
                fn = "civic" if re.search(r"Byrsa|apse|pillar", p.get("name", ""), re.I) else "commercial"
            p["kind"] = {"wall": "defense", "water": "water"}.get(lid) or next(
                (k for w, k in DRC_FN if fn.startswith(w)), "unknown")
            feats.append({"type": "Feature", "id": len(feats), "geometry": geom, "properties": p})
            n += 1
        counts[lid] = n
    return {"type": "FeatureCollection", "features": feats}, counts


def build(key, site):
    raw = ROOT / "raw" / "sites" / key
    osm = json.loads((raw / "osm.json").read_text())
    wd = json.loads((raw / "wikidata.json").read_text())
    shapes = osm_shapes(osm)
    wdp = {p["item"].rsplit("/", 1)[1]: p for p in wd["places"]}
    used = set()
    feats, buildings = [], []
    if site.get("plan"):
        pll, plan, res = plan_fit(site, shapes)
        print(f"{key}: plan fitted to OSM, residuals (m) {res}")
        close = lambda r: [pll(*q) for q in r] + [pll(*r[0])]
        plan_geom = {"wall": {"type": "MultiLineString", "coordinates": [[pll(*q) for q in l] for l in plan["wall"]]},
                     "quarters": {"type": "MultiPolygon", "coordinates": [[close(r)] for r in plan["quarters"] + plan.get("manual", [])]}}
    for b in site["buildings"]:
        w = wdp.get(b.get("wikidata"), {})
        if b.get("plan_geom"):
            geom = plan_geom[b["plan_geom"]]
            pts = [c for part in geom["coordinates"] for c in (part if geom["type"] == "MultiLineString" else part[0])]
            label = min(pts, key=lambda c: dist_m(c, site["center"]))
            feats.append({"type": "Feature", "id": len(feats), "geometry": geom,
                          "properties": {"b": b["id"], "kind": b["kind"], "name": b["name"]}})
            buildings.append({**{k: v for k, v in b.items() if k not in ("findspot", "finds", "osm", "plan_geom")},
                              "kind_ja": KIND_JA[b["kind"]], "label": label, "outline": "プワンソの図からの書き起こし",
                              "img": None, "wd_label": None, "inscriptions": [], "finds": []})
            continue
        if b.get("outline"):   # given in building.json: {"ring": [[lon, lat], …], "by": where it comes from}
            ring = b["outline"]["ring"] + b["outline"]["ring"][:1]
            label = centroid(ring[:-1])
            feats.append({"type": "Feature", "id": len(feats), "geometry": {"type": "Polygon", "coordinates": [ring]},
                          "properties": {"b": b["id"], "kind": b["kind"], "name": b["name"]}})
            buildings.append({**{k: v for k, v in b.items() if k not in ("findspot", "finds")}, "kind_ja": KIND_JA[b["kind"]],
                              "label": [round(label[0], 6), round(label[1], 6)], "outline": b["outline"]["by"],
                              "img": commons_file(w.get("img")), "wd_label": w.get("frLabel") or w.get("itemLabel"), "inscriptions": [], "finds": []})
            continue
        pt = None
        if w.get("coord"):
            lon, lat = map(float, re.findall(r"[-\d.]+", w["coord"]))
            pt = [lon, lat]
        key_osm = b.get("osm")
        if not key_osm and pt and site.get("osm_match", True):
            for k, s in shapes.items():
                if k not in used and "outer" in s and (inside(pt, s["outer"]) or dist_m(centroid(s["outer"]), pt) < OSM_MATCH_M):
                    key_osm = k
                    break
        keys = [key_osm] if isinstance(key_osm, str) else (key_osm or [])
        parts = [shapes[k] for k in keys if k in shapes]
        if keys and len(parts) < len(keys):
            raise SystemExit(f"{key}/{b['id']}: OSM {set(keys) - set(shapes)} not in osm.json")
        shape = bool(parts)
        if parts:
            used.update(keys)
            polys = [[p["outer"]] + p["inner"] for p in parts if "outer" in p]
            lines = [p["line"] for p in parts if "line" in p]
            if polys and lines:   # a closed way among the lines (a loop of the aqueduct): draw it as a line too
                lines += [r[0] for r in polys]
                polys = []
            if polys:
                geom = {"type": "Polygon", "coordinates": polys[0]} if len(polys) == 1 else {"type": "MultiPolygon", "coordinates": polys}
                big = max(polys, key=lambda r: len(r[0]))
                label = pt if pt and any(inside(pt, r[0]) for r in polys) else centroid(big[0])
            else:
                geom = {"type": "MultiLineString", "coordinates": lines}
                allpts = [c for l in lines for c in l]
                label = min(allpts, key=lambda c: dist_m(c, site["center"]))
        elif pt:
            geom, label = {"type": "Point", "coordinates": pt}, pt
        else:
            raise SystemExit(f"{key}/{b['id']}: no outline and no Wikidata point")
        feats.append({"type": "Feature", "id": len(feats), "geometry": geom,
                      "properties": {"b": b["id"], "kind": b["kind"], "name": b["name"]}})
        buildings.append({**{k: v for k, v in b.items() if k not in ("findspot", "finds", "osm")},
                          "kind_ja": KIND_JA[b["kind"]], "label": [round(label[0], 6), round(label[1], 6)],
                          "outline": (("OSM " + "・".join(keys)) if len(keys) <= 3 else f"OSM の{len(keys)}本の線（{keys[0]} ほか）") if shape else None,
                          "img": commons_file(w.get("img")), "wd_label": w.get("frLabel") or w.get("itemLabel"),
                          "inscriptions": [], "finds": []})
    for k, s in shapes.items():
        if k in used or k in site.get("osm_skip", []) or "outer" not in s:
            continue
        feats.append({"type": "Feature", "id": len(feats), "geometry": {"type": "Polygon", "coordinates": [s["outer"]] + s["inner"]},
                      "properties": {"b": None, "kind": "unknown", "name": "", "osm": k}})

    # inscriptions: to the first building or unlocated group whose findspot rule matches
    groups = [(b, re.compile(r["findspot"])) for b, r in zip(buildings, site["buildings"]) if r.get("findspot")]
    unloc = [dict(u, inscriptions=[]) for u in site["unlocated"]]
    groups += [(u, re.compile(u.pop("findspot"))) for u in unloc if u.get("findspot")]
    city_inscr = []
    for i in inscriptions(site["lire_place"]):
        g = next((g for g, rx in groups if i["findspot"] and rx.search(i["findspot"])), None)
        (g["inscriptions"] if g else city_inscr).append(i)

    # finds: Wikidata, placed on a building where its building.json says so
    by_find = {q: (b, where) for b, r in zip(buildings, site["buildings"]) for q, where in r.get("finds", {}).items()}
    by_place = {b["wikidata"]: b for b in buildings if b.get("wikidata")}   # P189 is the building itself
    city_finds, seen = [], set()
    for f in wd["finds"]:
        q = f["item"].rsplit("/", 1)[1]
        if q in seen:
            continue
        seen.add(q)
        item = {"wikidata": q, "name": f.get("itemLabel"), "fr": f.get("frLabel"), "desc": f.get("itemDescription"),
                "type": f.get("typeLabel"), "collection": f.get("collLabel"), "inv": f.get("inv"),
                "date": f.get("inception", "")[:5].lstrip("+0") or None, "img": commons_file(f.get("img")),
                "where": "Wikidata P189: " + wdp.get(f["found"].rsplit("/", 1)[1], {}).get("itemLabel", f["found"].rsplit("/", 1)[1])}
        b, where = by_find.get(q, (None, None))
        fq = f["found"].rsplit("/", 1)[1]
        if not b and fq in by_place:
            b, where = by_place[fq], "Wikidata P189"
            item["where"] = "出土地：" + b["name"] + "（Wikidata P189）"
            b["finds"].append(item)
        elif b:
            item["where"] = f"{b['name']}の{where}"
            b["finds"].append(item)
        else:
            city_finds.append(item)

    out = {"key": key, "pleiades": site["pleiades"], "title": site["title"], "title_ja": site["title_ja"],
           "center": site["center"], "zoom": site["zoom"], "intro": site["intro"], "intro_src": site["intro_src"],
           "buildings": buildings, "unlocated": unloc, **({"survey": site["survey"]} if site.get("survey") else {}),
           "overlays": [{**{k: v for k, v in o.items() if k not in ("frame", "page_png", "place", "control")},
                         **({} if "corners" in o else place_overlay(o) if "place" in o else fit_overlay(o))} for o in site.get("overlays", [])], "inscriptions": city_inscr, "finds": city_finds,
           "features": {"type": "FeatureCollection", "features": feats},
           "sources": ["建物の輪郭：© OpenStreetMap contributors（ODbL）", "建物と出土物の記録：Wikidata（CC0）",
                       "碑文：LIRE v3.0（CC BY 4.0, doi:10.5281/zenodo.8431452）、本文は EDCS / EDH",
                       "説明：" + "、".join(site["intro_src"])]
                      + [f"古い平面図：{o['cite']}（スキャン：{o['scan']}）" for o in site.get("overlays", []) if "scan" in o]
                      + ([f"ローマ時代の都市図：{DRC_CITE}"] if site.get("drc") else [])
                      + ([f"周辺の遺跡：{site['survey']['cite']}"] if site.get("survey") else [])
                      + ([f"市壁と区域の位置：{site['plan_cite']} を OpenStreetMap に合わせて書き起こし（図そのものは載せていない）"] if site.get("plan") else [])}
    dst = DATA / key
    for o in site.get("overlays", []):
        if "scan" in o:
            overlay_image(key, o)
    for o in out["overlays"]:
        write_world_file(o)
    if site.get("drc"):   # in a file of its own, loaded with the page
        fc, counts = drc_layers(raw / site["drc"])
        # structures that belong to a building of the list: tied both ways; a building with no outline of its own
        # takes their plan as its shape
        matched = {}
        for bid, rx in site.get("drc_match", {}).items():
            b = next(x for x in buildings if x["id"] == bid)
            fs = [f for f in fc["features"] if f["properties"]["L"] in ("bldg", "conj", "water", "infra")
                  and re.search(rx, f["properties"].get("name", "")) and "b" not in f["properties"]]
            if not fs:
                raise SystemExit(f"{key}/{bid}: drc_match {rx!r} matches nothing")
            for f in fs:
                f["properties"]["b"] = bid
            b["drc"] = [f["id"] for f in fs]
            matched[bid] = len(fs)
            if not b["outline"]:
                lines = [l for f in fs for l in ([f["geometry"]["coordinates"]] if f["geometry"]["type"] == "LineString" else f["geometry"]["coordinates"])]
                feat = next(f for f in feats if f["properties"]["b"] == bid)
                feat["geometry"] = {"type": "MultiLineString", "coordinates": lines}
                b["outline"] = "Digital Roman Carthage の平面"
        print(f"{key}: Digital Roman Carthage structures tied to buildings {matched}")
        (dst / "maps").mkdir(exist_ok=True)
        (dst / "maps" / "drc.json").write_text(json.dumps(fc, ensure_ascii=False, separators=(",", ":")))
        out["drc"] = {"file": f"{key}/maps/drc.json", "cite": DRC_CITE, "centuries": DRC_C,
                      "layers": [{"id": l[0], "title": l[3], "n": counts[l[0]]} for l in DRC_LAYERS]}
        print(f"{key}: Digital Roman Carthage {counts}")
    site_records.fill(key, out)   # the photos taken on site, the literature
    (dst / "site.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    n_in = sum(len(b["inscriptions"]) for b in buildings) + sum(len(u["inscriptions"]) for u in unloc)
    print(f"{key}: {len(buildings)} buildings ({sum(1 for b in buildings if b['outline'])} with outlines), "
          f"{len(feats) - len(buildings)} unidentified remains; inscriptions {n_in} placed, {len(city_inscr)} city-wide; "
          f"finds {sum(len(b['finds']) for b in buildings)} placed, {len(city_finds)} city-wide")


def main():
    for key in sys.argv[1:] or SITES:
        build(key, SITES[key])


if __name__ == "__main__":
    main()
