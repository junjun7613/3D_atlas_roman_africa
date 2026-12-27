"""Photos taken on site into the folders (site-photos/ of a building or a site; see site_records.py).

  python3 scripts/site_photos.py sync [site …]
      The photos sent from the pages and approved (photo.add, photo.set in web/data/edits/site-<site>.json, as merged
      into this branch; pull first): fetched from the edit service, each into the folder of its building (as told, or by
      the model it was placed on), else of the site. Corrections are applied; a photo taken away is deleted here too (it
      stays in git's history). What such a photo's record says comes from the edits: correct it on the page.
  python3 scripts/site_photos.py add <site>[/<building>] <picture> --credit NAME --license "CC BY 4.0" --caption TEXT
                                 [--at LAT,LON] [--heading DEG] [--taken YYYY-MM-DD]
      A photo of one's own. Position, heading and date from the camera's record where not given; a smaller copy (2000 px)
      without that record goes into the folder; the picture itself is left as it is.
Needs Pillow for add. Ends by putting the records into site.json.
"""
import argparse
import json
import secrets
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import site_records as R

EDITS = R.ROOT / "web" / "data" / "edits"


def save(folder, photos):
    d = folder / "site-photos"
    if photos:
        d.mkdir(exist_ok=True)
        (d / "photos.json").write_text(json.dumps({"photos": photos}, ensure_ascii=False, indent=1) + "\n")
    elif (d / "photos.json").exists():
        (d / "photos.json").unlink()
        if not any(d.iterdir()):
            d.rmdir()


def fetch(api, name):
    q = urllib.request.Request(f"{api}/photo/{name}", headers={"User-Agent": "Mozilla/5.0 (compatible; atlas-scripts)"})
    try:
        with urllib.request.urlopen(q, timeout=30) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise SystemExit(f"{name}: the edit service answered {e.code}; nothing changed")
    except OSError as e:
        raise SystemExit(f"{name}: {e}; nothing changed")
    if data[:2] != b"\xff\xd8":
        raise SystemExit(f"{name}: not a JPEG; nothing changed")
    return data


def sync(site):
    api = json.loads((EDITS / "config.json").read_text()).get("api", "").rstrip("/")
    p = EDITS / f"site-{site}.json"
    ops = json.loads(p.read_text())["ops"] if p.exists() else []
    dirs = dict(R.folders(site))
    model = {}
    for b, d in dirs.items():
        m = b and json.loads((d / "building.json").read_text())["building"].get("model")
        if m:
            model[m] = b
    now, at = {}, {}
    for b, d in dirs.items():
        for x in R.read(d, "photos"):
            now[x["id"]], at[x["id"]] = x, b
    want = {i: dict(x) for i, x in now.items()}
    for o in ops:   # (as PHOTO.collect in web/photo.js)
        i = o.get("photo")
        if o["kind"] == "photo.add":
            want[i] = {"id": i, "by": o["by"], "on": o["at"], "src": o.get("src", ""), **o["set"]}
        elif o["kind"] == "photo.set" and i in want:
            want[i].update(o["set"])
    gone = [i for i, x in want.items() if x.get("removed")]
    lists, files, moved, new = {b: [] for b in dirs}, {}, 0, 0
    for i, x in want.items():
        if i in gone:
            continue
        # (a photo of one's own stays in the folder it was put in, unless a correction names a building)
        b = x.get("b") or model.get(x.get("model")) or at.get(i)
        b = b if b in dirs else None
        names = [f"{i}.jpg", f"{i}_t.jpg"]
        old = dirs[at[i]] / "site-photos" if i in at else None
        if old and all((old / n).exists() for n in names):
            if at[i] != b:
                files.update({dirs[b] / "site-photos" / n: (old / n).read_bytes() for n in names})
                moved += 1
        else:
            got = [fetch(api, n) for n in names] if api else [None]
            if None in got:
                print(f"  {i}: its file is no longer at the edit service; left out")
                continue
            files.update({dirs[b] / "site-photos" / n: g for n, g in zip(names, got)})
            new += 1
        lists[b].append(x)
    # all is at hand: written, then what is no longer wanted deleted
    for f, data in files.items():
        f.parent.mkdir(exist_ok=True)
        f.write_bytes(data)
    for i, b in at.items():
        if i not in [x["id"] for x in lists[b]]:
            for n in (f"{i}.jpg", f"{i}_t.jpg"):
                (dirs[b] / "site-photos" / n).unlink(missing_ok=True)
    for b, l in lists.items():
        save(dirs[b], l)
    print(f"{site}: {new} fetched, {moved} moved to another folder, {len([i for i in gone if i in at])} deleted")
    R.refresh(site)


def camera(im):
    """Position [lon, lat], heading and date from the camera's record."""
    ex, out = im.getexif(), {}
    gps, sub = ex.get_ifd(0x8825), ex.get_ifd(0x8769)
    try:
        deg = lambda v: float(v[0]) + float(v[1]) / 60 + float(v[2]) / 3600
        lat, lon = deg(gps[2]) * (-1 if gps.get(1) == "S" else 1), deg(gps[4]) * (-1 if gps.get(3) == "W" else 1)
        if lat or lon:
            out["at"] = [round(lon, 7), round(lat, 7)]
    except (KeyError, IndexError, TypeError, ZeroDivisionError, ValueError):
        pass
    try:
        out["heading"] = round(float(gps[17])) % 360
    except (KeyError, TypeError, ZeroDivisionError, ValueError):
        pass
    if isinstance(sub.get(36867), str) and len(sub[36867]) >= 19:
        out["taken"] = sub[36867][:10].replace(":", "-") + "T" + sub[36867][11:19]
    return out


def add(a):
    from PIL import Image, ImageOps
    site, _, bid = a.where.partition("/")
    if not (R.DATA / site / "site.json").exists() or (bid or None) not in dict(R.folders(site)):
        raise SystemExit(f"no such site or building: {a.where}")
    R.check(site)
    folder, src = dict(R.folders(site))[bid or None], Path(a.picture)
    with tempfile.TemporaryDirectory() as t:
        if src.suffix.lower() in (".heic", ".heif"):   # (iPhone's; by macOS's own converter)
            jpg = Path(t) / "photo.jpg"
            try:
                subprocess.run(["sips", "-s", "format", "jpeg", str(src), "--out", str(jpg)], check=True, capture_output=True)
            except (OSError, subprocess.CalledProcessError):
                raise SystemExit("HEIC could not be read: export it as JPEG first")
            src = jpg
        im = Image.open(src)
        rec = camera(im)
        im = ImageOps.exif_transpose(im).convert("RGB")
    if a.at:
        try:
            lat, lon = (float(v) for v in a.at.split(","))
        except ValueError:
            raise SystemExit("--at LAT,LON, as 36.6089,10.1721")
        rec["at"] = [lon, lat]
    if "at" not in rec:
        raise SystemExit("the picture has no position: give --at LAT,LON")
    if a.heading is not None:
        rec["heading"] = a.heading % 360
    if a.taken:
        rec["taken"] = a.taken
    clat, clon = json.loads((R.DATA / site / "source.json").read_text())["center"][::-1]
    if abs(rec["at"][1] - clat) > 0.2 or abs(rec["at"][0] - clon) > 0.2:
        raise SystemExit(f"its position (lat {rec['at'][1]}, lon {rec['at'][0]}) is far from {site}: give --at LAT,LON")
    n, s = int(time.time() * 1000), ""
    while n:
        n, r = divmod(n, 36)
        s = "0123456789abcdefghijklmnopqrstuvwxyz"[r] + s
    i = f"{s}-{secrets.token_hex(4)}"
    d = folder / "site-photos"
    d.mkdir(exist_ok=True)
    for name, size, q in ((f"{i}.jpg", 2000, 85), (f"{i}_t.jpg", 480, 80)):
        c = im.copy()
        c.thumbnail((size, size))
        c.info.clear()
        c.save(d / name, "JPEG", quality=q)
    save(folder, R.read(folder, "photos") + [{"id": i, "place": "pick" if a.at else "exif", **rec, "caption": a.caption, "credit": a.credit, "license": a.license, "src": "現地での撮影"}])
    print(f"{d.relative_to(R.ROOT)}/{i}.jpg  {rec}")
    R.refresh(site)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    y = s.add_parser("sync")
    y.add_argument("sites", nargs="*")
    n = s.add_parser("add")
    n.add_argument("where")
    n.add_argument("picture")
    n.add_argument("--credit", required=True)
    n.add_argument("--license", required=True, choices=R.LICENSES)
    n.add_argument("--caption", default="")
    n.add_argument("--at")
    n.add_argument("--heading", type=float)
    n.add_argument("--taken")
    a = p.parse_args()
    if a.cmd == "add":
        return add(a)
    for site in a.sites or sorted(p.parent.name for p in R.DATA.glob("*/source.json")):
        sync(site)


if __name__ == "__main__":
    main()
