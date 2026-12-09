"""Fetch the sources of the city detail maps (build_sites.py) into raw/sites/<site>/.

  osm.json       OpenStreetMap ruins and archaeological features in the site's box (Overpass API), with geometry.
                 ODbL: © OpenStreetMap contributors.
  wikidata.json  Wikidata items with coordinates within the site's radius (monuments, many of them from the
                 Tunisian heritage list of Wiki Loves Monuments), and items whose place of discovery (P189) is
                 the site or one of those monuments (finds: mosaics, statues ...). CC0.

The build reads only these files, so the detail maps do not depend on the services being up.

Run: python3 scripts/fetch_sites.py [site ...] [--keep-osm]
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_sites import ROOT, SITES  # noqa: E402

UA = "digital-roman-africa-atlas/0.1 (research prototype)"


def get(url, data=None, headers=None):
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, **(headers or {})})
            return json.load(urllib.request.urlopen(req, timeout=120))
        except Exception as e:  # Overpass and WDQS answer 429/504 now and then
            print(f"  retry {attempt + 1}: {e}", file=sys.stderr)
            time.sleep(65 if "429" in str(e) else 10 * (attempt + 1))   # WDQS may allow 1 request a minute
    raise SystemExit(f"no answer from {url[:60]}")


def overpass(box):
    s, w, n, e = box
    q = f"""[out:json][timeout:90];
      (nwr["historic"]({s},{w},{n},{e}); nwr["archaeological_site"]({s},{w},{n},{e}););
      out body geom;"""
    return get("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": q}).encode())


def wdqs(q):
    url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": q})
    r = get(url, headers={"Accept": "application/sparql-results+json"})
    return [{k: v["value"] for k, v in b.items()} for b in r["results"]["bindings"]]


def wikidata(site):
    lon, lat = site["center"]
    places = wdqs(f"""SELECT ?item ?itemLabel ?itemDescription ?coord ?typeLabel ?img ?frLabel WHERE {{
      SERVICE wikibase:around {{ ?item wdt:P625 ?coord . bd:serviceParam wikibase:center "Point({lon} {lat})"^^geo:wktLiteral .
        bd:serviceParam wikibase:radius "{site['radius_km']}" . }}
      OPTIONAL {{ ?item wdt:P31 ?type }} OPTIONAL {{ ?item wdt:P18 ?img }}
      OPTIONAL {{ ?item rdfs:label ?frLabel FILTER(LANG(?frLabel) = "fr") }}
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en,fr". }} }}""")
    time.sleep(65)
    qids = {p["item"].rsplit("/", 1)[1] for p in places} | set(site["wikidata"])
    vals = " ".join(f"wd:{q}" for q in sorted(qids))
    finds = wdqs(f"""SELECT ?item ?itemLabel ?itemDescription ?found ?typeLabel ?collLabel ?inv ?img ?inception ?frLabel WHERE {{
      VALUES ?found {{ {vals} }} ?item wdt:P189 ?found .
      OPTIONAL {{ ?item wdt:P31 ?type }} OPTIONAL {{ ?item wdt:P195 ?coll }} OPTIONAL {{ ?item wdt:P217 ?inv }}
      OPTIONAL {{ ?item wdt:P18 ?img }} OPTIONAL {{ ?item wdt:P571 ?inception }}
      OPTIONAL {{ ?item rdfs:label ?frLabel FILTER(LANG(?frLabel) = "fr") }}
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en,fr". }} }}""")
    return {"places": places, "finds": finds}


def main():
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    for key in [a for a in sys.argv[1:] if not a.startswith("--")] or SITES:
        site = SITES[key]
        out = ROOT / "raw" / "sites" / key
        out.mkdir(parents=True, exist_ok=True)
        if "--keep-osm" in flags and (out / "osm.json").exists():   # e.g. when only Wikidata failed
            osm = json.loads((out / "osm.json").read_text())
        else:
            osm = overpass(site["box"])
            (out / "osm.json").write_text(json.dumps(osm, ensure_ascii=False))
        wd = wikidata(site)
        (out / "wikidata.json").write_text(json.dumps(wd, ensure_ascii=False, indent=1))
        print(f"{key}: OSM {len(osm['elements'])} elements, Wikidata {len(wd['places'])} places, {len(wd['finds'])} finds")


if __name__ == "__main__":
    main()
