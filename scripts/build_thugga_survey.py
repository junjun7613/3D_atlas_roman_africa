"""The Thugga Survey of Rus Africum (University of Trento and the Institut National du Patrimoine, Tunisia; dir.
M. de Vos Raaijmakers, R. Attoui; https://rusafricum.org/en/thuggasurvey/, CC BY-SA 4.0): the 643 sites of its
survey of the countryside round Dougga, with their dating by period and the finds and structures recorded at each,
into web/data/thugga_survey.geojson (CC BY-SA 4.0, as its source).

The site has no download yet: the layers of its webgis are read once from its GeoServer (WFS, GeoJSON, lon/lat)
into raw/thugga_survey/ and used from there (--fetch to read them again).
  webgis_siti_datati   sites: type, toponym, levels of evidence by period (0 none, 1 many dated sherds,
                       2 few or uncertain sherds, 3 inferred from structures or inscriptions; 4 and 6, a few,
                       are not explained and are read as 3)
  webgis_siti_en       sites: class, part of Thugga's aqueduct
  webgis_reperti_en    finds (2,950), each with its site
  webgis_strutture_en  structures (825), each with its site (in its id)
Periods (the survey's chronology page): prehistoric (1st millennium BCE), Libyan/Punic (8th c. – 146 BCE), late
Republican (146 BCE – Augustus), Roman I (Augustus – Decius, 250), Roman II (250–430), Vandal (430–533),
Byzantine (550 – 650/690), Islamic (8th–13th c.).
Run: python3 scripts/build_thugga_survey.py [--fetch]
"""
import json
import math
import sys
import urllib.request
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw" / "thugga_survey"
WFS = "https://rusafricum.org/geoserver/tun/wfs?service=WFS&version=1.0.0&request=GetFeature&typeName=tun:{}&outputFormat=application/json&srsName=EPSG:4326"
LAYERS = ["webgis_siti_datati", "webgis_siti_en", "webgis_reperti_en", "webgis_strutture_en"]
PERIODS = ["preistorico", "lib_punico", "tardo_rep", "rom_1", "rom_2", "vandalo", "bizantino", "islamico"]
THUGGA = (9.2188, 36.4232)
CITE = ("Rus Africum – Thugga Survey（トレント大学・チュニジア国立遺産研究所、監修 M. de Vos Raaijmakers・R. Attoui）, "
        "https://rusafricum.org/en/thuggasurvey/, CC BY-SA 4.0")

CLASS = {"Productive": "prod", "Hydraulic structure": "water", "Artefacts' concentration": "scatter", "Nid": "nid",
         "Funerary": "tomb", "Village": "village", "Road": "road", "Defensive": "defense", "City": "city",
         "Religious, cult": "cult", "Cadastral": "cadastre", "Recreational": "spectacle"}
TYPE_JA = {
    "Farm": "農場", "Inspection shaft": "水道の点検口", "Cistern": "貯水槽", "Ashlar scatter": "切石の散布",
    "Pottery concentration / pottery scatter": "土器の散布", "Structure": "構造物", "Village": "村", "Aqueduct": "水道",
    "Wall": "壁", "City": "都市", "Quarry": "石切場", "Epitaph/s": "墓碑", "Mausoleum": "霊廟", "Bridge (aqueduct)": "水道橋",
    "Road": "道", "Marabout": "マラブー（聖者廟）", "Fort": "砦", "Dolmen": "ドルメン", "Tower": "塔", "Villa": "ヴィラ",
    "Milestone": "里程標", "Terminus": "境界石", "Temple": "神殿", "Modern house": "近代の家", "Haouanet": "ハウアネット（岩窟墓）",
    "Fortress": "要塞", "Bridge (road)": "橋", "Tank": "水槽", "Prehistoric materials": "先史時代の遺物", "Riprap": "石積み",
    "Lapidarium": "石材の集積", "Well": "井戸", "Amphora burial": "アンフォラ墓", "Bazina": "バジナ（墳墓）", "Nid": "不明",
    "Tumulus, cairn": "塚・ケルン", "Dam": "堰", "Spring tank, water intake": "泉の取水槽", "Nymphaeum": "ニンファエウム",
    "Castellum divisorium": "分水槽", "Circus": "戦車競技場", "Fortification": "防壁"}
FIND_JA = {"Presses": "圧搾機の部材", "Architectural el.": "建築部材", "Inscriptions": "碑文", "Valuable Items": "装飾部材など",
           "Hydraulic finds": "水利の部材", "Milestones": "里程標", "Containers and vessels": "容器", "Molae": "石臼（下臼）",
           "Catilli": "石臼（上臼）", "Funerary finds": "墓の遺物", "Metae": "石臼（メタ）", "Mortars": "石鉢",
           "Gremia": "グレミウム（臼の台）", "Kneading Machines": "こね機"}
STRUCT_JA = {"Cistern": "貯水槽", "Inspection shaft": "水道の点検口", "Dolmen": "ドルメン", "Press": "圧搾所", "Marabout": "マラブー",
             "Quarry": "石切場", "Aqueduct": "水道", "Hanout": "ハヌート（岩窟墓）", "Fortification": "防壁", "Mausoleum": "霊廟",
             "Church": "教会", "Road": "道", "Bridge (aqueduct)": "水道橋", "Temple": "神殿", "Tower": "塔", "Fortress": "要塞",
             "Well": "井戸", "Tomb": "墓", "Arch": "アーチ", "Baths": "浴場", "Bazina": "バジナ", "Modern tomb": "近代の墓",
             "Kiln": "窯", "Defensive/surrounding wall": "囲壁", "Road's retaining wall": "道の擁壁", "Boundary": "境界",
             "Receiving tank / header tank": "受水槽", "Spring tank, intake": "泉の取水槽", "Bridge": "橋", "Riprap": "石積み",
             "Amphora burial": "アンフォラ墓", "Cist grave": "石棺墓", "Dam": "堰", "Buttress (aqueduct)": "水道の控え壁",
             "Castellum divisorium": "分水槽", "Nymphaeum": "ニンファエウム", "Apse": "アプス", "Triconch": "三葉形の建物",
             "Grave, burial": "墓", "Tumulus": "塚", "Rock-cut niche": "岩の壁龕"}


def load(name, fetch):
    p = RAW / f"{name}.json"
    if fetch or not p.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(WFS.format(name), headers={"User-Agent": "atlas-build/1.0"})
        p.write_bytes(urllib.request.urlopen(req, timeout=120).read())
    return json.loads(p.read_text())["features"]


def main():
    fetch = "--fetch" in sys.argv
    dated, en, finds, structs = (load(n, fetch) for n in LAYERS)
    cls = {f["properties"]["site_id"]: f["properties"] for f in en}
    fc = Counter((f["properties"]["site_id"], f["properties"]["category"]) for f in finds)
    sc = Counter((f["properties"]["id_st"][:5], f["properties"]["typology"]) for f in structs)
    kx = 111320 * math.cos(math.radians(THUGGA[1]))
    out, missing = [], Counter()
    for f in dated:
        p, sid = f["properties"], f["properties"]["site_id"]
        lon, lat = f["geometry"]["coordinates"]
        e = cls.get(sid, {})
        for t in [p["tipologia_en"]]:
            missing.update([t] if t not in TYPE_JA else [])
        fs = {FIND_JA.get(c, c): n for (s, c), n in fc.items() if s == sid}
        ss = {STRUCT_JA.get(t, t): n for (s, t), n in sc.items() if s == sid}
        missing.update([c for (s, c) in fc if s == sid and c not in FIND_JA] + [t for (s, t) in sc if s == sid and t not in STRUCT_JA])
        out.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon, 6), round(lat, 6)]},
                    "properties": {"id": sid, "name": p.get("toponimo") or "", "type": TYPE_JA.get(p["tipologia_en"], p["tipologia_en"]),
                                   "en": p["tipologia_en"], "cl": CLASS.get(e.get("class"), "nid"),
                                   "p": "".join(str(min(3, p[k] or 0)) for k in PERIODS),
                                   "aq": e.get("acq_thugga") == "yes", "finds": fs, "structs": ss,
                                   "d": round(math.hypot((lon - THUGGA[0]) * kx, (lat - THUGGA[1]) * 110950))}})
    if missing:
        print("no Japanese for", dict(missing))
    out.sort(key=lambda f: f["properties"]["id"])
    dst = ROOT / "web" / "data" / "thugga_survey.geojson"
    dst.write_text(json.dumps({"type": "FeatureCollection", "license": "CC BY-SA 4.0", "source": CITE, "features": out},
                              ensure_ascii=False, separators=(",", ":")))
    print(f"{len(out)} sites, {sum(fc.values())} finds, {sum(sc.values())} structures → {dst.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
