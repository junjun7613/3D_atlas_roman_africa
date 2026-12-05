import json, urllib.request, urllib.parse, time
c = json.load(open("crossings.json"))
pts = [(i, x) for i, x in enumerate(c) if x["len_m"] >= 100 and x["class"] != "ocean"]
res = {}
for k in range(0, len(pts), 30):
    chunk = pts[k:k+30]
    q = "[out:json][timeout:180];" + "".join(
        f'make m i={i};out;is_in({x["lat"]},{x["lon"]})->.a;area.a[~"^(natural|water|landuse|wetland|salt)$"~"water|reservoir|basin|wetland|salt_pond|lagoon|lake|yes|saltmarsh|salt_pan|pond"];out tags;'
        for i, x in chunk)
    req = urllib.request.Request("https://overpass-api.de/api/interpreter", data=urllib.parse.urlencode({"data": q}).encode(), headers={"User-Agent": "map-data-check/0.1"})
    for attempt in range(4):
        try: r = json.load(urllib.request.urlopen(req, timeout=240)); break
        except Exception as e: print("retry", e); time.sleep(30)
    cur = None
    for el in r["elements"]:
        if el["type"] == "m": cur = int(el["tags"]["i"]); res[cur] = []; continue
        res[cur].append(el.get("tags", {}))
    time.sleep(5)
for i, x in pts:
    x["osm"] = res.get(i, [])
json.dump(c, open("crossings_tagged.json", "w"), ensure_ascii=False, indent=1)
print("done", len(res))
