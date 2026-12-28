"""The photos taken on site and the literature kept in the folders, checked, and put into site.json for the pages.

A site (web/data/sites/<site>/) and each building in it (buildings/<id>/) may have
  site-photos/photos.json          { "photos": [{ id, at: [lon, lat], heading?, caption, credit, license, taken?, … }] }
              <id>.jpg, <id>_t.jpg  the photo and its thumbnail (scripts/site_photos.py puts them there)
  literature/literature.json       { "items": [{ id, cite, pages?, about?, doi?, url?, rights?, rights_note?, file? }] }
             <file>                only what may be published: rights is one of OPEN, rights_note says how one knows
Everything under web/ is public. A paper under copyright is listed without a file; its PDF stays in refs/ (not in git).
build_sites.py and export_package.py stop on anything here that has no right to be there.
Run: python3 scripts/site_records.py [site …]   (after a change to these folders; the rest of site.json is left as it is)
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "web" / "data" / "sites"
LICENSES = ("CC BY 4.0", "CC BY-SA 4.0", "CC0 1.0")   # of photos (as web/photo.js and worker/)
OPEN = ("Public domain", "CC0 1.0", "CC BY 4.0", "CC BY-SA 4.0", "Permission")   # Permission: given by the holder, rights_note says when and by whom
PHOTO_ID = re.compile(r"[a-z0-9]{6,12}-[0-9a-f]{8}")   # as worker/src/index.js


def folders(site):
    """(building id or None, folder) of the site and its buildings, those of unknown place that have a folder too."""
    s = json.loads((DATA / site / "source.json").read_text())
    ids = s["buildings"] + [u["id"] for u in s.get("unlocated", []) if "id" in u]
    return [(None, DATA / site)] + [(i, DATA / site / "buildings" / i) for i in ids]


def read(folder, kind):
    name, key = {"photos": ("site-photos/photos.json", "photos"), "literature": ("literature/literature.json", "items")}[kind]
    p = folder / name
    return json.loads(p.read_text())[key] if p.exists() else []


def strays(d, named):
    return sorted(str(p.relative_to(d)) for p in d.rglob("*") if p.is_file() and p.name != ".DS_Store" and str(p.relative_to(d)) not in named) if d.exists() else []


def problems(folder):
    out, where = [], folder.relative_to(DATA)
    photos, lit = read(folder, "photos"), read(folder, "literature")
    named = {"photos.json"}
    for p in photos:
        w = f"{where}/site-photos: {p.get('id')}"
        if not PHOTO_ID.fullmatch(str(p.get("id", ""))):
            out.append(f"{w}: not a photo id")
            continue
        named |= {f"{p['id']}.jpg", f"{p['id']}_t.jpg"}
        out += [f"{w}: no {f}" for f in (f"{p['id']}.jpg", f"{p['id']}_t.jpg") if not (folder / "site-photos" / f).exists()]
        if p.get("license") not in LICENSES:
            out.append(f"{w}: license {p.get('license')!r} is none of {LICENSES}")
        if not (p.get("credit") or p.get("by")):
            out.append(f"{w}: no photographer (credit)")
        at = p.get("at")
        if not (isinstance(at, list) and len(at) == 2 and -180 <= at[0] <= 180 and -90 <= at[1] <= 90):
            out.append(f"{w}: at is not [lon, lat]")
    out += [f"{where}/site-photos/{f}: not in photos.json" for f in strays(folder / "site-photos", named)]
    named = {"literature.json"}
    for i in lit:
        w = f"{where}/literature: {i.get('id')}"
        if not i.get("id") or not i.get("cite"):
            out.append(f"{w}: id and cite are required")
        if i.get("url") and not i["url"].startswith(("https://", "http://")):
            out.append(f"{w}: url is not a web address")
        if i.get("file"):
            named.add(i["file"])
            if "/" in i["file"] or not (folder / "literature" / i["file"]).is_file():
                out.append(f"{w}: no file {i['file']} in the folder")
            if i.get("rights") not in OPEN or not i.get("rights_note"):
                out.append(f"{w}: {i['file']} may not be published: rights must be one of {OPEN}, with rights_note; else keep it in refs/")
    out += [f"{where}/literature/{f}: not in literature.json (a paper that may not be published belongs in refs/)" for f in strays(folder / "literature", named)]
    for kind, l in (("site-photos", photos), ("literature", lit)):
        ids = [x.get("id") for x in l]
        out += [f"{where}/{kind}: {i} twice" for i in sorted({i for i in ids if i and ids.count(i) > 1})]
    return out


def check(site):
    bad = [x for _, f in folders(site) for x in problems(f)]
    if bad:
        raise SystemExit("\n".join(bad))


def fill(site, out):
    """Puts the records into the site's data (site.json's), each with the path of its files under web/data/."""
    check(site)
    by = {b["id"]: b for b in [*out["buildings"], *out.get("unlocated", [])] if "id" in b}
    for bid, folder in folders(site):
        to, base = by[bid] if bid else out, f"sites/{folder.relative_to(DATA)}"
        photos = [{**p, **({"b": bid} if bid else {}), "file": f"{base}/site-photos/{p['id']}.jpg"} for p in read(folder, "photos")]
        lit = [{**i, **({"file": f"{base}/literature/{i['file']}"} if i.get("file") else {})} for i in read(folder, "literature")]
        for k, l in (("site_photos", photos), ("literature", lit)):
            to.pop(k, None)
            if l:
                to[k] = l
        for i in lit:
            p = ROOT / "web" / "data" / i["file"] if i.get("file") else None
            if p and subprocess.run(["git", "check-ignore", "-q", str(p)], cwd=ROOT, capture_output=True).returncode == 0:
                print(f"  not in git yet: git add -f '{p.relative_to(ROOT)}'")


def refresh(site):
    p = DATA / site / "site.json"
    out = json.loads(p.read_text())
    fill(site, out)
    p.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    n = lambda k: sum(len(x.get(k, [])) for x in [out, *out["buildings"], *out.get("unlocated", [])])
    print(f"{site}: {n('site_photos')} photos taken on site, {n('literature')} entries of literature")


if __name__ == "__main__":
    for s in sys.argv[1:] or sorted(p.parent.name for p in DATA.glob("*/site.json")):
        refresh(s)
