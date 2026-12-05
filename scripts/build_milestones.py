"""Build web/data/milestones.geojson: Roman milestones in the atlas area, grouped by findspot.

Input:
  raw/lire/LIRE_v3-0.parquet   LIRE v3.0 (Kaše, Heřmánková, Sobotková et al.), Zenodo 10.5281/zenodo.8431452 (CC BY 4.0).
                               Latin inscriptions from EDCS and EDH that have both a location and a date.
  web/data/roads.geojson       for the distance from each findspot to the nearest Itiner-e road

A milestone is an inscription that EDCS classes as "miliaria" or EDH as a milestone. Stones at the same
coordinates (often several emperors' stones at one mile) become one feature. The mile number is read
automatically from the text: after "mil(ia)" / "m(ilia) p(assuum)", or else a bare numeral on the last line.
The caput viae is recorded where the text names it ("a Karthagine", "a Tacapas").

Run: uv run --with pandas --with pyarrow --with numpy python scripts/build_milestones.py
"""
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
WEST, SOUTH, EAST, NORTH = 7.0, 29.5, 19.5, 37.7

COLS = ["EDCS-ID", "EDH-ID", "Longitude", "Latitude", "place", "status", "type_of_inscription_clean",
        "type_of_monument_clean", "inscription", "not_before", "not_after", "findspot_ancient_clean"]

ROMAN = r"\[?([IVXLC][IVXLC\[\]]*)\]?"


def roman(s):
    s = s.replace("[", "").replace("]", "")
    v = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}
    return sum(-v[a] if b in v and v[b] > v[a] else v[a] for a, b in zip(s, s[1:] + " "))


def mile(text):
    t = (text or "").strip()
    m = re.search(r"\b(?:m\(ilia\)|mil\(ia\)|mil\.|mp)\s*(?:p\(assuum\)\s*)?" + ROMAN + r"\s*(?:/|$)", t)
    if m:
        return roman(m.group(1)), "mil"
    m = re.search(r"/\s*" + ROMAN + r"\s*$", t)
    if m:
        return roman(m.group(1)), "last"
    return None, None


def caput(text):
    t = text or ""
    if re.search(r"\b[aA]b?\s+\[?[KC]arthag", t):
        return "Carthago"
    if re.search(r"\b[aA]b?\s+\[?Tacap", t):
        return "Tacapae"
    return None


def road_distance(roads):
    segs = []
    for f in roads["features"]:
        g = f["geometry"]
        for line in [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]:
            segs += [(*a, *b) for a, b in zip(line[:-1], line[1:])]
    S = np.array(segs)

    def dist(lon, lat):
        kx, ky = 111320 * math.cos(math.radians(lat)), 110950
        ax, ay = (S[:, 0] - lon) * kx, (S[:, 1] - lat) * ky
        dx, dy = (S[:, 2] - lon) * kx - ax, (S[:, 3] - lat) * ky - ay
        t = np.clip(-(ax * dx + ay * dy) / (dx * dx + dy * dy + 1e-9), 0, 1)
        return float(np.min(np.hypot(ax + t * dx, ay + t * dy)))
    return dist


def main():
    df = pd.read_parquet(ROOT / "raw" / "lire" / "LIRE_v3-0.parquet", columns=COLS)
    df = df[df.Longitude.between(WEST, EAST) & df.Latitude.between(SOUTH, NORTH)]
    df = df[~((df.Longitude > 11.3) & (df.Latitude > 35.4))]  # Sicily, Malta, Pantelleria (as in build_data.py)
    is_ms = (df.status.fillna("").str.contains("miliaria", case=False)
             | df.type_of_inscription_clean.fillna("").str.contains("mile", case=False)
             | df.type_of_monument_clean.fillna("").str.contains("mile", case=False))
    ms = df[is_ms].copy()
    dist = road_distance(json.loads((ROOT / "web" / "data" / "roads.geojson").read_text()))

    feats = []
    for (lon, lat), g in ms.groupby([ms.Longitude.round(5), ms.Latitude.round(5)]):
        items = []
        for _, r in g.sort_values(["not_before", "not_after"]).iterrows():
            n, how = mile(r.inscription)
            items.append({
                "edcs": r["EDCS-ID"] or None, "edh": r["EDH-ID"] or None,
                "nb": None if pd.isna(r.not_before) else int(r.not_before),
                "na": None if pd.isna(r.not_after) else int(r.not_after),
                "mile": n, "mileHow": how, "caput": caput(r.inscription),
                "text": (r.inscription or "").strip(),
            })
        places = [p for p in g.place.dropna().unique()]
        ancient = [p for p in g.findspot_ancient_clean.dropna().unique() if p]
        nbs = [i["nb"] for i in items if i["nb"] is not None]
        nas = [i["na"] for i in items if i["na"] is not None]
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [float(lon), float(lat)]},
                      "properties": {
                          "n": len(items),
                          "place": " / ".join(places[0].split(" / ")[:3]) if places else "",
                          "ancient": ancient[0] if ancient else "",
                          "nb": min(nbs) if nbs else None, "na": max(nas) if nas else None,
                          "road": round(dist(float(lon), float(lat))),
                          "items": items}})
    feats.sort(key=lambda f: -f["properties"]["n"])
    out = {"type": "FeatureCollection",
           "source": "LIRE v3.0 (CC BY 4.0), doi:10.5281/zenodo.8431452; texts from EDCS / EDH",
           "features": feats}
    (ROOT / "web" / "data" / "milestones.geojson").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    n = sum(f["properties"]["n"] for f in feats)
    print(f"milestones: {n} stones at {len(feats)} findspots; "
          f"mile read: {sum(i['mile'] is not None for f in feats for i in f['properties']['items'])}; "
          f"within 1 km of a road: {sum(f['properties']['n'] for f in feats if f['properties']['road'] <= 1000)}")


if __name__ == "__main__":
    main()
