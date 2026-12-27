"""One building with its viewer, as a zip to give away: exports/<site>_<id>.zip (not in git: made again by this).

In it: the building's folder (web/data/sites/<site>/buildings/<id>/), the shared files its building.json names, the
site's data cut down to this building, the pages that show it, and a README with the sources and licences. It opens
from any web server (python3 -m http.server in the unzipped folder); three.js and the IIIF annotations come from the
net. Nothing of raw/ or refs/ (copyrighted papers, downloads) goes in, and no address of the edit service.
Run: python3 scripts/export_package.py uthina/laberii
"""
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
FLAG = "<script>window.PACKAGE = true;</script>\n"


def page_files(name, seen):
    """A page or script and every local script it loads."""
    if name in seen:
        return
    text = seen[name] = (WEB / name).read_text()
    for js in re.findall(r'(?:<script src="|from "\./)([\w-]+\.js)', text):
        page_files(js, seen)


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r"[\w-]+/[\w-]+", sys.argv[1]):
        raise SystemExit("usage: export_package.py <site>/<building>")
    site, bid = sys.argv[1].split("/")
    folder = WEB / "data/sites" / site / "buildings" / bid
    if not (folder / "building.json").exists():
        raise SystemExit(f"no {folder.relative_to(ROOT)}/building.json")
    bd = json.loads((folder / "building.json").read_text())
    named = list(bd["files"].values()) + [m["file"] for m in bd["maps"]]
    missing = [f for f in named if not (folder / f).exists()] + [f for f in bd["shared"] if not (WEB / "data/shared" / f).exists()]
    if missing:
        raise SystemExit(f"building.json names files that are not there: {missing}")

    S = json.loads((WEB / f"data/sites/{site}.json").read_text())
    b = next(x for x in S["buildings"] if x["id"] == bid)
    maps = [o for o in S["overlays"] if o.get("building") == bid]
    cut = {**{k: S[k] for k in ("key", "pleiades", "title", "title_ja", "center", "zoom")}, "buildings": [b], "overlays": maps, "sources": S["sources"],
           "features": {"type": "FeatureCollection", "features": [f for f in S["features"]["features"] if f["properties"]["b"] == bid]}}

    start = f"{b.get('model_page') or 'model.html'}?site={site}&b={bid}"
    pages = {}
    page_files(start.split("?")[0], pages)
    if "photo" in bd["files"]:
        page_files("photo.html", pages)

    lines = [f"{b['name']} / {b.get('la', '')} — {S['title_ja']}", "Roman West 3D Atlas", "", b["desc"], "",
             "開き方：このフォルダで python3 -m http.server 8000 を実行し、http://localhost:8000/ を開く（ファイルを直接開いても動かない）。",
             "three.js と IIIF のアノテーションはインターネットから読み込む。",
             f"3Dモデル、地図、画像：data/sites/{site}/buildings/{bid}/（一覧は building.json）。共有の素材：data/shared/。",
             "地図の位置（GIS 用）：画像と同じ名前の .pgw（座標系は EPSG:4326）。", "", "出典と権利"]
    for l in bd["licences"]:
        lines.append(f"- {', '.join(l['files'])}：{l['licence'] or '利用条件は未指定（作成者に確認）'} — {l['source']}")
    lines += ["", "建物の情報の出典"] + [f"- {s}" for s in b["src"]] + ["- 建物の輪郭：© OpenStreetMap contributors（ODbL）"]

    out = ROOT / "exports" / f"{site}_{bid}.zip"
    out.parent.mkdir(exist_ok=True)
    top = f"{site}_{bid}/"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(top + "README.txt", "\n".join(lines) + "\n")
        z.writestr(top + "index.html", f'<!doctype html><meta charset="utf-8"><title>{b["name"]}</title><meta http-equiv="refresh" content="0; url={start.replace("&", "&amp;")}">\n')
        for name, text in pages.items():
            z.writestr(top + name, text.replace("<head>\n", "<head>\n" + FLAG, 1) if name.endswith(".html") else text)
        z.writestr(top + f"data/sites/{site}.json", json.dumps(cut, ensure_ascii=False))
        z.writestr(top + "data/edits/config.json", "{}")
        z.writestr(top + f"data/edits/site-{site}.json", '{"ops": []}')
        for f in sorted(folder.rglob("*")):
            if f.is_file() and not f.name.startswith("."):
                z.write(f, top + str(f.relative_to(WEB)))
        for f in bd["shared"]:
            z.write(WEB / "data/shared" / f, top + "data/shared/" + f)
    print(f"{out.relative_to(ROOT)}  {out.stat().st_size / 1e6:.1f} MB")
    for l in bd["licences"]:
        if not l["licence"]:
            print("licence not stated:", ", ".join(l["files"]))


if __name__ == "__main__":
    main()
