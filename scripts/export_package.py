"""One building, or a whole site, with its viewer, as a zip to give away: exports/<site>_<id>.zip, exports/<site>.zip
(not in git: made again by this).

In it: the folder (web/data/sites/<site>/, or buildings/<id>/ in it with the site's data cut down to this building), the
shared files its building.json names, the pages that show it, and a README with the sources and licences. It opens from
any web server (python3 -m http.server in the unzipped folder); three.js, the map's background and fonts and the IIIF
annotations come from the net. A building without a model gets no page, only its files. Nothing of raw/ or refs/
(copyrighted papers, downloads) goes in, nor the experts' edits and the address of the edit service.
Run: python3 scripts/export_package.py uthina/laberii | uthina
"""
import json
import re
import sys
import zipfile
from pathlib import Path

import site_records

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
DATA = WEB / "data/sites"


def page_files(name, seen):
    """A page or script and every local script it loads."""
    if name in seen:
        return
    text = seen[name] = (WEB / name).read_text()
    for js in re.findall(r'(?:<script src="|from "\./)([\w-]+\.js)', text):
        page_files(js, seen)


def main():
    m = re.fullmatch(r"([\w-]+)(?:/([\w-]+))?", sys.argv[1]) if len(sys.argv) == 2 else None
    if not m:
        raise SystemExit("usage: export_package.py <site>[/<building>]")
    site, bid = m.groups()
    if not (DATA / site / "site.json").exists():
        raise SystemExit(f"no site {site}: {', '.join(sorted(p.parent.name for p in DATA.glob('*/site.json')))}")
    S = json.loads((DATA / site / "site.json").read_text())
    site_records.fill(site, S)   # (stops where a file has no right to be given away)
    if bid and bid not in [b["id"] for b in S["buildings"]]:
        raise SystemExit(f"no building {bid} in {site}: {', '.join(b['id'] for b in S['buildings'])}")
    if bid:
        S = {**{k: S[k] for k in ("key", "pleiades", "title", "title_ja", "center", "zoom", "sources")},
             "buildings": [b for b in S["buildings"] if b["id"] == bid], "overlays": [o for o in S["overlays"] if o.get("building") == bid],
             "features": {"type": "FeatureCollection", "features": [f for f in S["features"]["features"] if f["properties"]["b"] == bid]}}
        for b in S["buildings"]:
            b.pop("drc", None)   # (its structures on the map of the whole city)

    dirs = {b["id"]: DATA / site / "buildings" / b["id"] for b in S["buildings"]}
    B = {i: json.loads((d / "building.json").read_text()) for i, d in dirs.items()}
    shared = sorted({f for bd in B.values() for f in bd["shared"]})
    missing = [str(p.relative_to(WEB)) for p in [dirs[i] / f for i, bd in B.items() for f in [*bd["files"].values(), *(o["file"] for o in bd["maps"])]]
               + [WEB / "data/shared" / f for f in shared] if not p.exists()]
    if missing:
        raise SystemExit(f"named in building.json but not there: {missing}")

    pages, start = {}, None
    if not bid:
        start = f"site.html?site={site}"
        page_files("site.html", pages)
    for b in S["buildings"]:
        if b.get("model"):
            page = b.get("model_page") or "model.html"
            start = start or f"{page}?site={site}&b={b['id']}"
            page_files(page, pages)
        if b.get("photo"):
            page_files("photo.html", pages)

    one = S["buildings"][0]
    title = f"{one['name']}（{S['title_ja']}）" if bid else S["title_ja"]
    lines = [f"{one['name']} / {one.get('la', '')} — {S['title_ja']}" if bid else f"{S['title_ja']} / {S['title']}", "Roman West 3D Atlas", "", one["desc"] if bid else S["intro"], ""]
    if start:
        lines += ["開き方：このフォルダで python3 -m http.server 8000 を実行し、http://localhost:8000/ を開く（ファイルを直接開いても動かない）。",
                  "three.js、地図の背景と文字、写真（Wikimedia Commons）、IIIF のアノテーションはインターネットから読み込む。"]
    else:
        lines.append(f"この建物は {one['in_model']} の3Dモデルに含まれる（data/sites/{site}/buildings/{one['in_model']}/）。このZIPにモデルと閲覧画面は入っていない。" if one.get("in_model") else "この建物には公開中の3Dモデルがないため、閲覧画面は入っていない。")
    lines += [f"ファイル：data/sites/{site}/{f'buildings/{bid}/' if bid else ''}（建物ごとの一覧は building.json）。" + ("共有の素材：data/shared/。" if shared else ""),
              "古い平面図の位置（GIS 用）：画像と同じ名前の .pgw（座標系は EPSG:4326）。", "", "出典と権利"]
    unstated = []
    for i, bd in B.items():
        for l in bd["licences"]:
            files = ", ".join(l["files"])
            lines.append(f"- {'' if bid else bd['building']['name'] + '：'}{files}：{l['licence'] or '利用条件は未指定（作成者に確認）'} — {l['source']}")
            if not l["licence"]:
                unstated.append(f"{i}: {files}")
    held = [*([] if bid else [S]), *S["buildings"], *([] if bid else S["unlocated"])]
    for p in (p for x in held for p in x.get("site_photos", [])):
        lines.append(f"- {Path(p['file']).relative_to('sites/' + site)}：{p['license']} — 現地の写真、撮影 {p.get('credit') or p['by']}")
    for i in (i for x in held for i in x.get("literature", []) if i.get("file")):
        lines.append(f"- {Path(i['file']).relative_to('sites/' + site)}：{i['rights']}（{i['rights_note']}） — {i['cite']}")
    lit = list(dict.fromkeys(i["cite"] + (f". doi:{i['doi']}" if i.get("doi") else "") for x in held for i in x.get("literature", [])))
    lines += ["", "関連文献"] + [f"- {c}" for c in lit] if lit else []
    lines += ["", "データの出典"] + [f"- {s}" for s in dict.fromkeys([*(one["src"] if bid else []), *S["sources"]])]

    out = ROOT / "exports" / f"{site}{'_' + bid if bid else ''}.zip"
    out.parent.mkdir(exist_ok=True)
    top = out.stem + "/"
    flag = f"<script>window.PACKAGE = \"{'building' if bid else 'site'}\";</script>\n"
    folder = dirs[bid] if bid else DATA / site
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(top + "README.txt", "\n".join(lines) + "\n")
        if start:
            z.writestr(top + "index.html", f'<!doctype html><meta charset="utf-8"><title>{title}</title><meta http-equiv="refresh" content="0; url={start.replace("&", "&amp;")}">\n')
            z.writestr(top + "data/edits/config.json", "{}")
            z.writestr(top + f"data/edits/site-{site}.json", '{"ops": []}')
        for name, text in pages.items():
            if name.endswith(".html"):
                if "<head>\n" not in text:
                    raise SystemExit(f"{name}: no <head> line to mark")
                text = text.replace("<head>\n", "<head>\n" + flag, 1)
            z.writestr(top + name, text)
        for f in sorted(folder.rglob("*")):
            if f.is_file() and not f.name.startswith(".") and "proposals" not in f.relative_to(folder).parts:   # (not judged yet: scripts/knowledge.py)
                z.write(f, top + str(f.relative_to(WEB)))
        if bid:
            z.writestr(top + f"data/sites/{site}/site.json", json.dumps(S, ensure_ascii=False))
        elif S.get("survey"):
            z.write(WEB / "data" / S["survey"]["file"], top + "data/" + S["survey"]["file"])
        for f in shared:
            z.write(WEB / "data/shared" / f, top + "data/shared/" + f)
    print(f"{out.relative_to(ROOT)}  {out.stat().st_size / 1e6:.1f} MB" + ("" if start else "  (no model: files only)"))
    for u in unstated:
        print("  licence not stated:", u)


if __name__ == "__main__":
    main()
