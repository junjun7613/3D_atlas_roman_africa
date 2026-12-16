"""The scanned materials, plants and skies of the photographic models, from Poly Haven (all CC0): raw/photo/.
Run: python3 scripts/photo_assets.py"""
import concurrent.futures
import json
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "raw/photo"
TEX = {"worn_rock_natural_01": "2k", "sandstone_cracks": "2k", "marble_rock_02": "2k", "marble_cliff_01": "2k", "seaworn_sandstone_brick": "2k", "rock_surface": "2k", "white_plaster_rough_01": "2k", "white_rough_plaster": "2k",
       "rough_plaster_broken": "2k", "red_plaster_weathered": "2k", "plastered_stone_wall": "2k", "clay_roof_tiles_02": "2k", "brown_mud_dry": "2k", "rocky_trail": "2k", "dry_ground_rocks": "2k", "grass_path_2": "2k", "gravel_floor_02": "2k",
       "old_planks_02": "2k", "marble_01": "2k", "concrete_wall_006": "2k", "aerial_grass_rock": "2k", "old_sandstone_02": "2k"}
MODELS = {"grass_medium_01": "1k", "grass_bermuda_01": "1k", "shrub_01": "1k", "shrub_03": "1k", "searsia_lucida": "1k", "dandelion_01": "1k", "weed_plant_02": "1k", "island_tree_02": "1k", "tree_small_02": "1k", 
          "namaqualand_stones_01": "1k", "sand_rocks_small_01": "1k", "marble_bust_01": "4k", "periwinkle_plant": "1k", "wicker_basket_01": "1k", "planter_pot_clay": "1k", "food_pomegranate_01": "1k", "wicker_basket_02": "1k", "shrub_02": "1k", "shrub_04": "1k", "wild_rooibos_bush": "1k", "flower_gazania": "1k", "pachira_aquatica_01": "1k", "brass_pot_01": "1k", "dry_branches_medium_01": "1k", "brass_vase_03": "1k", "ceramic_vase_04": "1k"}
HDRIS = {"kloofendal_48d_partly_cloudy_puresky": "4k", "qwantani_late_afternoon_puresky": "4k"}


def get(u):
    return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=120).read()


def save(u, f):
    if not f.exists(): f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(get(u))


def one(job):
    kind, n, res = job
    try:
        d = json.loads(get(f"https://api.polyhaven.com/files/{n}"))
        if kind == "tex":
            for a, b in (("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough"), ("Displacement", "disp")):
                if a in d: q = d[a][res]; k = "jpg" if "jpg" in q else "png"; save(q[k]["url"], OUT / "tex" / f"{n}_{b}.{k}")
        elif kind == "hdri": save(d["hdri"][res]["hdr"]["url"], OUT / "hdri" / f"{n}.hdr")
        else:
            q = d["blend"][res]["blend"]; save(q["url"], OUT / "model" / n / f"{n}.blend")
            for p, f in q.get("include", {}).items(): save(f["url"], OUT / "model" / n / p)
        return n, "ok"
    except Exception as e: return n, f"{type(e).__name__} {e}"


jobs = [("tex", *x) for x in TEX.items()] + [("model", *x) for x in MODELS.items()] + [("hdri", *x) for x in HDRIS.items()]
with concurrent.futures.ThreadPoolExecutor(4) as ex:
    for r in ex.map(one, jobs): print(*r)
