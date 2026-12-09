"""Build web/data/sites/<site>.json: the city detail maps (web/site.html).

For each site, a curated list of buildings (SITES below): name, kind, date and a short description written from
the cited sources, an outline from OpenStreetMap where one is mapped, else the Wikidata point. The OSM ruins of
Uthina carry no names: an outline is given to a building when its Wikidata coordinates fall inside it (or
within OSM_MATCH_M of its centre), and the rest are shown as unidentified remains.

Inscriptions: LIRE v3.0 (dated inscriptions from EDCS/EDH) of the site, put on a building where the EDH findspot
names it (BUILDING["findspot"], a regex on findspot_clean), else listed for the city. Finds: Wikidata items whose
place of discovery (P189) is the site or a building, put on a building where a cited source says where in the
city they were found (BUILDING["finds"]).

Inputs: raw/sites/<site>/osm.json and wikidata.json (scripts/fetch_sites.py), raw/lire/LIRE_v3-0.parquet.
Run: uv run --with pandas --with pyarrow python scripts/build_sites.py
"""
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OSM_MATCH_M = 40

FR_WIKI = "fr.wikipedia « Oudna » (2025)"
EN_WIKI = "en.wikipedia “Uthina”"

SITES = {
    "uthina": {
        "pleiades": "315247",
        "title": "Uthina",
        "title_ja": "ウティナ（オウドナ）",
        "center": [10.1735, 36.6060], "zoom": 16.2,
        "box": [36.598, 10.162, 36.613, 10.182],   # south, west, north, east (Overpass)
        "radius_km": 1.2,
        "wikidata": ["Q269424"],
        "lire_place": "Uthina",
        "intro": ("チュニスの南約30km、ミリアーヌ川の左岸の丘の上に広がるローマ都市。"
                  "アウグストゥスの時代に第13軍団ゲミナの退役兵の植民市（Colonia Iulia Pietas Tertiadecimanorum Uthina）となり、"
                  "アントニヌス朝・セウェルス朝に最盛期を迎えた。238年、ゴルディアヌス1世の反乱の後にカペリアヌスの兵に荒らされた。"
                  "19世紀末に一部が発掘され（ラベリイ家の邸宅のモザイクなど）、1993年に発掘が再開、1999年から遺跡公園として公開されている。"),
        "intro_src": [FR_WIKI, EN_WIKI],
        "buildings": [
            {"id": "capitolium", "name": "カピトリウム", "la": "Capitolium", "kind": "temple",
             "wikidata": "Q42600815",
             "desc": ("ユピテル・ユノ・ミネルウァを祀る3つの神殿からなる。中央のユピテルの神殿は43×27mで、町を見下ろす非常に高い基壇の上に建ち、"
                      "途中に踊り場のある2段の大階段で上る。各段の下には大きなヴォールト天井の部屋がある。ローマ領アフリカで最大級の神殿の一つ。"
                      "神殿そのものは残らず、中央神殿の正面の柱が残り、コリント式の柱頭が一つ元の位置に戻されている。"),
             "src": [FR_WIKI], "findspot": r"Kapitol"},
            {"id": "amphitheatre", "name": "円形闘技場", "la": "Amphitheatrum", "kind": "spectacle",
             "wikidata": "Q13429354", "osm": "relation/1399868", "date": "ハドリアヌス帝の時代（117–138年）",
             "desc": ("町の北にある楕円形の闘技場。外形110（または113）×90m、闘技場の床（アレナ）は58×35m。"
                      "観客席の下半分は地面を掘り込み、隣の丘の斜面にもたせかけて造られ、地上に出ているのはアーチのある上部だけ。"
                      "長軸に沿う地下通路がアレナの下の部屋に通じる。収容は約1万5千〜1万6千人で、チュニジアではエル・ジェム、カルタゴに次ぐ規模。"
                      "1993年からの発掘で修復された。最前列の欄干（ポディウム）には、座席の持ち主と思われる町の有力者の名が刻まれている（下の碑文）。"),
             "src": [FR_WIKI, EN_WIKI], "findspot": r"Amphitheater"},
            {"id": "thermae", "name": "大浴場", "la": "Thermae", "kind": "baths",
             "wikidata": "Q42600606", "date": "トラヤヌス帝の時代（98–117年）",
             "desc": ("約6,500m²の公共浴場。残るのは下層の貯水槽とサービス用の部屋で、上層は左右対称の配置だった。"
                      "温浴室は小さなレンガの柱で床を持ち上げた床下暖房（ヒュポカウストゥム）、冷浴室はヴォールト天井で浴槽があった。"
                      "後の時代、冷浴室の跡にオリーブ油の搾り場が設けられ、搾り台とモザイク敷きの部屋が見つかっている。"),
             "src": [FR_WIKI]},
            {"id": "laberii", "name": "ラベリイ家の邸宅", "la": "Domus Laberiorum", "kind": "house",
             "wikidata": "Q42600410",
             "desc": ("約2,300m²に30ほどの部屋が、四方を柱廊で囲んだ中庭のまわりに並ぶ邸宅。ほぼすべての部屋にモザイクが敷かれていた。"
                      "19世紀末の発掘で見つかり、元のモザイクはバルド博物館にあり、現地にあるのは複製。"
                      "セレネとエンデュミオン、農村の暮らし（羊と山羊の群れ、はねつるべの井戸、牛で耕す農夫、狩り）、"
                      "応接間の「ディオニュソスがイカリオスにブドウの木を授ける」などがある。"),
             "src": [FR_WIKI], "finds": {"Q137787246": "応接間（" + FR_WIKI + "）"}},
            {"id": "laberii-baths", "name": "ラベリイ家の浴場", "la": "Thermae Laberiorum", "kind": "baths",
             "wikidata": "Q42600313",
             "desc": "ラベリイ家の邸宅の南にある浴場（Wikidata の登録名による）。",
             "src": ["Wikidata Q42600313"]},
            {"id": "theatre", "name": "劇場", "la": "Theatrum", "kind": "spectacle",
             "wikidata": "Q42600765",
             "desc": "町の東の劇場。輪郭の記録がないため、Wikidata に登録された位置を点で示す。",
             "src": ["Wikidata Q42600765"]},
            {"id": "aqueduct", "name": "水道", "la": "Aquaeductus", "kind": "water",
             "wikidata": "Q42600271",
             "desc": ("周辺の泉の水を集める、2本に分かれた数kmの水道。町の南の大貯水槽や、広場とこの大浴場に水を送る広場の大貯水槽に注いでいた。"
                      "ここに示すのは Wikidata に登録された水道の遺構の位置。"),
             "src": [FR_WIKI, "Wikidata Q42600271"]},
            {"id": "bridge", "name": "三連アーチの橋", "kind": "bridge",
             "wikidata": "Q42600694",
             "desc": "ミリアーヌ川の支流に架かる3つのアーチの橋（Wikidata の登録名による）。",
             "src": ["Wikidata Q42600694"]},
            {"id": "west-of-temple", "name": "神殿の西の遺構", "kind": "ruin",
             "wikidata": "Q42600851",
             "desc": "カピトリウムの南西にある遺構。チュニジアの登録文化財の名称（Site situé à l'ouest du temple）のみが知られる。",
             "src": ["Wikidata Q42600851"]},
        ],
        # Old plans to lay over the map. The image (web/data/sites/<file>) is cut from the scanned page kept in
        # raw/sites/<site>/scans/<page_png> (frame, in page pixels) with the paper made transparent. Its corners
        # come either from control points (similarity fit: shift, turn, scale, to monuments whose places are known)
        # or from "place": a point of the plan put on a known spot, with the plan's up direction and its scale.
        "overlays": [{
            "id": "driant", "file": "uthina_driant.png",
            "title": "ウドナ遺跡平面図（大尉ドリアン実測）",
            "cite": ("Plan des ruines d'Oudna, relevé de M. le capitaine Driant. Atlas archéologique de la Tunisie au 1/50 000, "
                     "feuille XXVIII « Oudna », planche annexe (E. Babelon, R. Cagnat, S. Reinach éd., Paris, 1892–1913)"),
            "scan": "Wikimedia Commons « Atlas archéologique de la Tunisie (v1).pdf » p. 84（パブリックドメイン）。テキストの巻は Digimom – Maison de l'Orient et de la Méditerranée, Lyon のスキャン",
            "page_png": "atlas_v1_p084.png", "frame": [512, 540, 3720, 2608],
            "how": ("図の A（カピトリウム）・B（円形闘技場）・C（劇場）・O（橋）を Wikidata の位置に合わせた（回転・拡大縮小・平行移動の最小二乗）。"
                    "19世紀末の略測図なので、建物の位置は数十m ずれることがある。"),
            "control": [  # page px → lon, lat
                ["A カピトリウム（図では「城塞」）", [2181, 1459], [10.172482, 36.604672]],
                ["B 円形闘技場", [2736, 1374], [10.169219, 36.608603]],
                ["C 劇場", [2319, 2143], [10.177304, 36.608496]],
                ["O 橋", [2629, 1129], [10.167823, 36.606379]],
            ],
            "scale_bar_m_per_px": 1000 / 1155,
            "legend": [
                ["A", "城塞（52×27m、台の下に大広間が2層）。いまのカピトリウムの基壇"], ["B", "円形闘技場（96×81m）"],
                ["C", "劇場（直径40m）"], ["D", "公共貯水槽（細長い槽が7つ並ぶ。サドゥー実測）"], ["E", "大貯水槽の付属施設"],
                ["E'", "貯水槽"], ["F", "ローマの井戸"], ["G", "水道の橋脚"], ["H", "小貯水槽（65×23m）"],
                ["I", "3つのアプスのある建物（バシリカ）"], ["J", "用途不明の建物（門とアプス）"], ["K", "円形の地下室のあるバシリカ"],
                ["L", "凱旋門の脚柱"], ["M", "モザイクのあるヴィッラ"], ["M'", "別のヴィッラ（ラベリイ家の邸宅の位置に当たる）"],
                ["M''", "別のヴィッラ"], ["N", "バシリカ？"], ["O", "橋"], ["P", "ドルメン？"], ["Q", "バシリカ"],
                ["R", "よく残る小さな建物"], ["S", "浴場？"], ["T", "個人の貯水槽"], ["V", "個人の浴場？"], ["X", "井戸と貯水槽"],
            ],
        }, {
            "id": "laberii", "file": "uthina_laberii_house.png", "building": "laberii",
            "title": "ラベリイ家の邸宅の平面図（ゴークレール 1896）",
            "cite": ("P. Gauckler, « Le domaine des Laberii à Uthina », Monuments et mémoires de la Fondation Eugène Piot 3, 1896, "
                     "p. 177–229, fig. 1 (p. 185). doi:10.3406/piot.1896.1756"),
            "scan": ("HathiTrust（オハイオ州立大学所蔵本、Google によるデジタル化、パブリックドメイン）"
                     "https://hdl.handle.net/2027/osu.32435058394818"),
            "page_png": "hathi_p185.png", "frame": [280, 476, 1045, 1128],
            # The plan's compass (in the court) puts west at the top. Scale from the text: the west side measures
            # 40.50 m (p. 183), 654 px on this scan. Placed with the court on the open court seen on the site today.
            "place": {"at_px": [776.4, 897.5], "lonlat": [10.1721111, 36.6089025], "up_bearing": 287.2, "px_per_m": 16.16},
            "how": ("図の方位（中庭の十字：上が西）と、本文の寸法（西辺40.50m）による縮尺で、中庭を現在の遺跡の中庭に合わせた。"
                    "外周の壁の向き（北北東・東南東）は OpenStreetMap の輪郭と合う。数字は図の部屋番号（本文の説明の番号）。"),
            "legend": [["1", "中庭と列柱廊（ペリステュリウム）"], ["47", "中庭の泉水"]],
        }, {
            "id": "laberii-baths", "file": "uthina_laberii_baths.png", "building": "laberii-baths",
            "title": "ラベリイ家の浴場の平面図（サドゥー作図、ゴークレール 1896）",
            "cite": ("Thermes des Laberii à Uthina, dessin de M. E. Sadoux. P. Gauckler, « Le domaine des Laberii à Uthina », "
                     "Monuments et mémoires de la Fondation Eugène Piot 3, 1896, fig. 11 (p. 216). doi:10.3406/piot.1896.1756"),
            "scan": ("HathiTrust（ヴァージニア大学所蔵本、Google によるデジタル化、パブリックドメイン）"
                     "https://hdl.handle.net/2027/uva.x002130217"),
            "page_png": "hathi_p216.png", "frame": [344, 213, 1047, 1381],
            # Scale bar: 10 m = 279 px. The plan's north arrow points 36.6° right of the page's top; with the magnetic
            # declination of about 12° W in 1896 the top points to 313°, the long walls of the OSM outline.
            "place": {"at_px": [733.3, 803.8], "lonlat": [10.1726942, 36.6076689], "up_bearing": 312.9, "px_per_m": 27.92},
            "how": ("図の縮尺（10m の目盛り）と方位記号（当時の磁北。偏角約12°西として補正）で、建物の中心を OpenStreetMap の浴場の輪郭の中心に合わせた。"
                    "補正した向きは輪郭の長辺の向き（313°）と一致する。"),
            "legend": [],
        }],
        # Known from the sources but without a recorded position: listed, not mapped.
        "unlocated": [
            {"name": "広場（フォルム）", "desc": "カピトリウムの正面に開いていた。広場の大貯水槽が広場と大浴場に水を送っていた。",
             "src": [FR_WIKI], "findspot": r"Forum"},
            {"name": "インドゥストリウスの家", "desc": "約700m²。「インドゥストリウス」の銘のある、二人のニンフに挟まれたウェヌス・アナデュオメネのモザイク（バルド博物館）が出た。",
             "src": [FR_WIKI]},
            {"name": "漁をするクピドたちの浴場", "desc": "発掘中。冷浴室の中央の浴槽に、小舟と網で漁をするクピドたちを描いたナイル風景のモザイクがある。",
             "src": [FR_WIKI]},
            {"name": "凱旋門・教会・貯水槽・円形闘技場の北の家", "desc": "チュニジアの登録文化財（Wikidata）にあるが、座標の記録がない。",
             "src": ["Wikidata Q42600240, Q42600738, Q42600655, Q42600209"]},
        ],
    },
}

KIND_JA = {"temple": "神殿", "spectacle": "見世物の施設", "baths": "浴場", "house": "邸宅", "water": "水道・貯水",
           "bridge": "橋", "ruin": "遺構"}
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
    dst = ROOT / "web" / "data" / "sites" / o["file"]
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


def build(key, site):
    raw = ROOT / "raw" / "sites" / key
    osm = json.loads((raw / "osm.json").read_text())
    wd = json.loads((raw / "wikidata.json").read_text())
    shapes = osm_shapes(osm)
    wdp = {p["item"].rsplit("/", 1)[1]: p for p in wd["places"]}
    used = set()
    feats, buildings = [], []
    for b in site["buildings"]:
        w = wdp.get(b.get("wikidata"), {})
        pt = None
        if w.get("coord"):
            lon, lat = map(float, re.findall(r"[-\d.]+", w["coord"]))
            pt = [lon, lat]
        key_osm = b.get("osm")
        if not key_osm and pt:
            for k, s in shapes.items():
                if k not in used and (inside(pt, s["outer"]) or dist_m(centroid(s["outer"]), pt) < OSM_MATCH_M):
                    key_osm = k
                    break
        shape = shapes.get(key_osm)
        if shape:
            used.add(key_osm)
            geom = {"type": "Polygon", "coordinates": [shape["outer"]] + shape["inner"]}
            label = centroid(shape["outer"])
        elif pt:
            geom, label = {"type": "Point", "coordinates": pt}, pt
        else:
            raise SystemExit(f"{key}/{b['id']}: no outline and no Wikidata point")
        feats.append({"type": "Feature", "id": len(feats), "geometry": geom,
                      "properties": {"b": b["id"], "kind": b["kind"], "name": b["name"]}})
        buildings.append({**{k: v for k, v in b.items() if k not in ("findspot", "finds", "osm")},
                          "kind_ja": KIND_JA[b["kind"]], "label": [round(label[0], 6), round(label[1], 6)],
                          "outline": ("OSM " + key_osm) if shape else None,
                          "img": commons_file(w.get("img")), "wd_label": w.get("frLabel") or w.get("itemLabel"),
                          "inscriptions": [], "finds": []})
    for k, s in shapes.items():
        if k in used:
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

    # finds: Wikidata, placed on a building where SITES says so
    by_find = {q: (b, where) for b, r in zip(buildings, site["buildings"]) for q, where in r.get("finds", {}).items()}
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
        if b:
            item["where"] = f"{b['name']}の{where}"
            b["finds"].append(item)
        else:
            city_finds.append(item)

    out = {"key": key, "pleiades": site["pleiades"], "title": site["title"], "title_ja": site["title_ja"],
           "center": site["center"], "zoom": site["zoom"], "intro": site["intro"], "intro_src": site["intro_src"],
           "buildings": buildings, "unlocated": unloc,
           "overlays": [{**{k: v for k, v in o.items() if k not in ("frame", "page_png", "place", "control")},
                         **(place_overlay(o) if "place" in o else fit_overlay(o))} for o in site.get("overlays", [])], "inscriptions": city_inscr, "finds": city_finds,
           "features": {"type": "FeatureCollection", "features": feats},
           "sources": ["建物の輪郭：© OpenStreetMap contributors（ODbL）", "建物と出土物の記録：Wikidata（CC0）",
                       "碑文：LIRE v3.0（CC BY 4.0, doi:10.5281/zenodo.8431452）、本文は EDCS / EDH",
                       "説明：" + "、".join(site["intro_src"])]
                      + [f"古い平面図：{o['cite']}（スキャン：{o['scan']}）" for o in site.get("overlays", [])]}
    dst = ROOT / "web" / "data" / "sites"
    dst.mkdir(parents=True, exist_ok=True)
    for o in site.get("overlays", []):
        overlay_image(key, o)
    (dst / f"{key}.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    n_in = sum(len(b["inscriptions"]) for b in buildings) + sum(len(u["inscriptions"]) for u in unloc)
    print(f"{key}: {len(buildings)} buildings ({sum(1 for b in buildings if b['outline'])} with OSM outlines), "
          f"{len(feats) - len(buildings)} unidentified remains; inscriptions {n_in} placed, {len(city_inscr)} city-wide; "
          f"finds {sum(len(b['finds']) for b in buildings)} placed, {len(city_finds)} city-wide")


def main():
    for key, site in SITES.items():
        build(key, site)


if __name__ == "__main__":
    main()
