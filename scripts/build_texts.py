"""Build web/data/texts.json: passages of Pliny and Strabo about Roman Africa, linked to atlas places.

Inputs:
  scripts/data/classical_passages.json   curated passages: reference, places (Pleiades IDs) or a region anchor,
                                          theme, Japanese title and summary (written for the atlas, not a translation)
  raw/perseus/phi0978.phi001.perseus-lat2.xml   Pliny, Naturalis Historia (Perseus, CC BY-SA)
  raw/perseus/tlg0099.tlg001.perseus-grc2.xml   Strabo, Geographica (Perseus, CC BY-SA)

For each passage the original text is cut from the Perseus edition, and two links are made:
  Humanitext Reader (original with Japanese/English AI translation). Pliny is cited by book.section, but
  Humanitext and Perseus address it by book.chapter, so the chapter is looked up from the section
  milestones in the Perseus XML (NH 5.24 is in chapter 5.4). Strabo is addressed by book.chapter.section.
  Scaife Viewer (Perseus), same addressing.

Humanitext splits long chapters into parts (5.4 is one page, 16.40 is 16.40#1 and 16.40#2) and a bare
chapter opens part 1, so a passage in a later part names it with "humanitext": "16.40#2" in the source data.
`--check` fetches every Humanitext link and reports passages whose text is not on the page.

Run: python3 scripts/build_texts.py [--check]   (fetches the two XML files into raw/perseus/ if missing)
"""
import html
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "raw" / "perseus"
GH = "https://raw.githubusercontent.com/PerseusDL/{repo}/master/data/{path}"

AUTHORS = {
    "pliny": {
        "name": "プリニウス『博物誌』", "cite": "Plin. NH",
        "file": "phi0978.phi001.perseus-lat2.xml", "repo": "canonical-latinLit", "path": "phi0978/phi001",
        "humanitext": "https://reader.humanitext.ai/read/urn:cts:latinLit:phi0978.phi001.humanitext-lat2:{c}",
        "scaife": "https://scaife.perseus.org/reader/urn:cts:latinLit:phi0978.phi001.perseus-lat2:{c}/",
    },
    "strabo": {
        "name": "ストラボン『地理誌』", "cite": "Strab.",
        "file": "tlg0099.tlg001.perseus-grc2.xml", "repo": "canonical-greekLit", "path": "tlg0099/tlg001",
        "humanitext": "https://reader.humanitext.ai/read/urn:cts:greekLit:tlg0099.tlg001.humanitext-grc2:{c}",
        "scaife": "https://scaife.perseus.org/reader/urn:cts:greekLit:tlg0099.tlg001.perseus-grc2:{c}/",
    },
}


def fetch(a):
    f = RAW / a["file"]
    if not f.exists():
        RAW.mkdir(parents=True, exist_ok=True)
        url = GH.format(repo=a["repo"], path=f"{a['path']}/{a['file']}")
        f.write_bytes(urllib.request.urlopen(url, timeout=120).read())
    return f.read_text(encoding="utf-8")


def clean(x):
    x = re.sub(r"<note[^>]*>.*?</note>", "", x, flags=re.S)
    x = re.sub(r"<del[^>]*>.*?</del>", "", x, flags=re.S)
    x = html.unescape(re.sub(r"<[^>]+>", "", x))
    x = re.sub(r"\s+", " ", x).strip()
    x = re.sub(r"([a-z])- (?:\d+ )?([a-z])", r"\1\2", x)  # words broken across lines, with a margin number ("vo- 23 cetur")
    # A capital with rough breathing is encoded as a bare combining mark before a lower-case vowel.
    caps = {"α": "Ἁ", "ε": "Ἑ", "η": "Ἡ", "ι": "Ἱ", "ο": "Ὁ", "υ": "Ὑ", "ω": "Ὡ"}
    return re.sub("\u0314([αεηιουω])", lambda m: caps[m.group(1)], x)


def pliny_index(xml):
    """Section text and the chapter that contains it, keyed by 'book.section'."""
    text, chapter = {}, {}
    book = chap = None
    toks = list(re.finditer(r'<div[^>]*subtype="(book|chapter)"[^>]*n="([^"]+)"|<milestone[^>]*unit="section"[^>]*n="([^"]+)"[^>]*/>|</body>', xml))
    for a, b in zip(toks, toks[1:]):
        if a.group(1) == "book":
            book = a.group(2)
        elif a.group(1) == "chapter":
            chap = a.group(2)
        elif a.group(3):
            key = f"{book}.{a.group(3)}"
            # Text runs to the next milestone or div; a chapter div inside a section is skipped over.
            body = xml[a.end():]
            nxt = re.search(r'<milestone[^>]*unit="section"|<div[^>]*subtype="book"|</body>', body)
            text[key] = clean(body[:nxt.start()])
            # A section milestone can sit just before a chapter break; the text then belongs to the new chapter.
            head = re.sub(r"<note[^>]*>.*?</note>", "", body[:3000], flags=re.S)
            lead = re.match(r'(?:\s|<(?!div)[^>]*>|</div>)*<div[^>]*subtype="chapter"[^>]*n="([^"]+)"', head)
            chapter[key] = f"{book}.{lead.group(1) if lead else chap}"
    return text, chapter


def strabo_index(xml):
    text = {}
    for bm in re.finditer(r'<div type="textpart" subtype="book" n="(\d+)">(.*?)(?=<div type="textpart" subtype="book"|</body>)', xml, re.S):
        for cm in re.finditer(r'<div type="textpart" subtype="chapter" n="(\d+)">(.*?)(?=<div type="textpart" subtype="chapter"|$)', bm.group(2), re.S):
            for sm in re.finditer(r'<div type="textpart" subtype="section" n="(\d+)">(.*?)(?=<div type="textpart" subtype="section"|$)', cm.group(2), re.S):
                text[f"{bm.group(1)}.{cm.group(1)}.{sm.group(1)}"] = clean(sm.group(2))
    return text


def cut(t, start, end):
    i = t.find(start) if start else 0
    j = t.find(end) if end else len(t)
    if i < 0 or j < 0:
        raise ValueError(f"cut marker not found: {start!r} / {end!r}")
    return ("… " if i > 0 else "") + t[i:j].strip() + (" …" if j < len(t) else "")


def main():
    src = json.loads((ROOT / "scripts" / "data" / "classical_passages.json").read_text())
    places = {f["properties"]["id"] for f in json.loads((ROOT / "web" / "data" / "places.geojson").read_text())["features"]}
    ptext, pchap = pliny_index(fetch(AUTHORS["pliny"]))
    stext = strabo_index(fetch(AUTHORS["strabo"]))

    out = []
    for p in src["passages"]:
        a = AUTHORS[p["author"]]
        secs = p.get("sections", [p["ref"]])
        if p["author"] == "pliny":
            original = " ".join(ptext[s] for s in secs)
            chap = pchap[secs[0]]
        else:
            original = " ".join(stext[s] for s in secs)
            chap = secs[0]
        if p.get("cut"):
            original = cut(original, *p["cut"])
        missing = [i for i in p.get("places", []) if i not in places]
        if missing:
            raise ValueError(f"{p['id']}: places not in atlas: {missing}")
        if not p.get("places") and p.get("anchor") not in src["anchors"]:
            raise ValueError(f"{p['id']}: needs places or a known anchor")
        ref = p["ref"] if len(secs) == 1 else f"{secs[0]}–{secs[-1].split('.')[-1]}"
        out.append({
            "id": p["id"], "author": p["author"], "cite": f"{a['cite']} {ref}", "work": a["name"],
            "theme": p["theme"], "title": p["title"], "summary": p["summary"], "note": p.get("note", ""),
            "places": p.get("places", []), "anchor": p.get("anchor"),
            "original": original,
            "humanitext": a["humanitext"].format(c=urllib.parse.quote(p.get("humanitext", chap), safe=".-")),
            "scaife": a["scaife"].format(c=chap),
            "chapter": chap,
        })
    data = {
        "source": "原文: Perseus Digital Library（CC BY-SA 4.0）。要約: アトラス用に作成（翻訳ではない）。",
        "anchors": {k: {"label": a["label"], "ll": a["ll"], "basis": a.get("basis", "")} for k, a in src["anchors"].items()},
        "passages": out,
    }
    (ROOT / "web" / "data" / "texts.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    if "--check" in sys.argv:
        check_links(out)
    n_places = len({i for p in out for i in p["places"]})
    print(f"texts: {len(out)} passages ({sum(p['author'] == 'pliny' for p in out)} Pliny, "
          f"{sum(p['author'] == 'strabo' for p in out)} Strabo), {n_places} places, "
          f"{sum(1 for p in out if p['anchor'])} on region anchors")


def check_links(passages):
    pages = {}
    for p in passages:
        u = p["humanitext"]
        if u not in pages:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            pages[u] = html.unescape(urllib.request.urlopen(req, timeout=60).read().decode("utf-8", "replace"))
        words = sorted(re.findall(r"[^\W\d_]{6,}", p["original"])[:25], key=len, reverse=True)[:3]
        found = [w for w in words if w in pages[u]]
        print(("ok   " if found else "MISS ") + p["id"], u)


if __name__ == "__main__":
    main()
