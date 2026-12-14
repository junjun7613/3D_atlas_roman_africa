"""Fetch raw/himiko_benefactions.json: the benefaction statements of the inscriptions in the building and
dedication layer (build_inscriptions.py), from the epigraphic SPARQL endpoint of the roman_atlas project.

Endpoint: https://roman-atlas.vercel.app/api/sparql (POST {"query", "dataset": "network"}), dataset
himiko_epigraphy, vocabulary http://epigraphic-careers.org/ontology#. Benefaction statements were extracted from
the inscriptions with an LLM (Claude Sonnet) and their objects classified by rules; they are not reviewed. Each
statement is versioned (".../mk/<EDCS id>/benefaction/<n>_v<k>"); only the latest version of each is kept. Path
(since autumn 2026): inscription phys:bears text; a reading (text version …/v/<hash>) phys:isReadingOf the text and
phys:mentions the statements (only their latest versions).

Kept per statement: benefactionType (construction, repair, donation, games, feast, other), objectSubtype
(structure.temple, distribution.banquet, ...; also the subtypes of its BenefactionObjectStatements), objectText,
fundingType and its evidence, cost (number, unit, original text), recurrence.

The build reads only this file, so the atlas does not depend on the endpoint being up.

Run: uv run --with pandas --with pyarrow python scripts/fetch_benefactions.py
"""
import json
import re
import sys
import time
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_inscriptions import ROOT, select  # noqa: E402

URL = "https://roman-atlas.vercel.app/api/sparql"
PREFIX = """PREFIX epig: <http://epigraphic-careers.org/ontology#>
PREFIX phys: <urn:himiko:ontology:physical:>
"""
BATCH = 40
FIELDS = ["bt", "sub", "otext", "fund", "fundEv", "cost", "unit", "costText", "rec"]


def query(q):
    body = json.dumps({"query": PREFIX + q, "dataset": "network"}).encode()
    for attempt in range(4):
        try:
            req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
            r = json.load(urllib.request.urlopen(req, timeout=170))
            return [{k: v["value"] for k, v in b.items()} for b in r["results"]["bindings"]]
        except Exception as e:  # the endpoint answers 504 now and then
            print(f"  retry {attempt + 1}: {e}", file=sys.stderr)
            time.sleep(5 * (attempt + 1))
    raise SystemExit("the endpoint did not answer")


def main():
    ids = sorted(i for i in select()["EDCS-ID"].dropna().unique() if i)
    found, stmts = set(), {}
    for k in range(0, len(ids), BATCH):
        vals = " ".join(f'"{i}"' for i in ids[k:k + BATCH])
        for r in query(f'SELECT ?id WHERE {{ VALUES ?id {{ {vals} }} GRAPH ?g {{ ?ins epig:edcsId ?id }} }}'):
            found.add(r["id"])
        rows = query(f"""SELECT ?id ?b ?bt ?sub ?otext ?fund ?fundEv ?cost ?unit ?costText ?rec ?osub WHERE {{
          VALUES ?id {{ {vals} }}
          GRAPH ?g0 {{ ?ins epig:edcsId ?id ; phys:bears ?t }}
          GRAPH ?g1 {{ ?tv phys:isReadingOf ?t ; phys:mentions ?b }}
          GRAPH ?g {{ ?b a epig:BenefactionStatement ; epig:benefactionType ?bt .
            OPTIONAL {{ ?b epig:objectSubtype ?sub }} OPTIONAL {{ ?b epig:objectText ?otext }}
            OPTIONAL {{ ?b epig:fundingType ?fund }} OPTIONAL {{ ?b epig:fundingEvidence ?fundEv }}
            OPTIONAL {{ ?b epig:costNumeric ?cost }} OPTIONAL {{ ?b epig:costUnit ?unit }}
            OPTIONAL {{ ?b epig:costOriginalText ?costText }} OPTIONAL {{ ?b epig:recurrence ?rec }}
            OPTIONAL {{ ?b epig:hasObjectStatement ?o . ?o epig:objectSubtype ?osub }} }} }}""")
        for r in rows:
            n, ver = re.search(r"/benefaction/(\d+)_v(\d+)$", r["b"]).groups()
            key = (r["id"], int(n))
            cur = stmts.get(key)
            if cur and cur["ver"] > int(ver):
                continue
            if not cur or cur["ver"] < int(ver):
                cur = stmts[key] = {"ver": int(ver), **{f: None for f in FIELDS}, "subs": []}
            for f in FIELDS:
                if r.get(f) is not None:
                    cur[f] = r[f].rsplit("/", 1)[-1] if f in ("sub", "fund") else r[f]
            for s in (r.get("sub"), r.get("osub")):
                if s and s.rsplit("/", 1)[-1] not in cur["subs"]:
                    cur["subs"].append(s.rsplit("/", 1)[-1])
        print(f"{min(k + BATCH, len(ids))}/{len(ids)} inscriptions, {len(stmts)} statements", file=sys.stderr)

    out = {}
    for (i, n), s in sorted(stmts.items()):
        s.pop("ver")
        s["cost"] = float(s["cost"]) if s["cost"] else None
        out.setdefault(i, []).append(s)
    doc = {"source": f"{URL} (dataset network / himiko_epigraphy), fetched {date.today().isoformat()}",
           "note": "LLM-extracted benefaction statements (Claude Sonnet), objects classified by rules; not reviewed.",
           "asked": len(ids), "found": sorted(found), "benefactions": out}
    (ROOT / "raw" / "himiko_benefactions.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    print(f"asked {len(ids)}, in the endpoint {len(found)}, with benefactions {len(out)}, statements {len(stmts)}")


if __name__ == "__main__":
    main()
