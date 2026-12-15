"""Sea masks for the atlas's sea voyages, one per sea area: web/data/sea_mask.png (+ .json georeference).

python build_sea_mask.py [area]. Areas (AREAS): med, the default, 10°W–21°E, 30–44°N (Atlantic coast of
Mauretania to Cyrenaica, and the Iberian coasts) → sea_mask.png; atlantic, 10°W–8°E, 42.5–52.5°N
(Galicia, the Bay of Biscay, the Channel and the North Sea to the mouths of the Rhine) →
sea_mask_atlantic.png. The two overlap off Galicia and Cantabria, where a voyage passes from one to the
other. One pixel per 0.005° (about 500 m); 255 = navigable water, 0 = land.
Water = OpenStreetMap water polygons (OpenMapTiles "water" layer via OpenFreeMap, z10), kept only where
connected to the open sea (so inland lakes, sebkhas and dam lakes drop out; lagoons joined to the sea
stay). Inside the Utica reconstruction (Delile et al. 2015) the Roman-period bay replaces the modern
coast. Tiles are cached in scripts/sea/tiles/.

Needs: numpy, pillow, scipy, mapbox-vector-tile.
"""
import gzip, json, math, sys, time, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
import mapbox_vector_tile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CACHE = HERE / "tiles"; CACHE.mkdir(exist_ok=True)
AREAS = {"med": ((-10.0, 21.0, 30.0, 44.0), "sea_mask"), "atlantic": ((-10.0, 8.0, 42.5, 52.5), "sea_mask_atlantic")}
AREA = sys.argv[1] if len(sys.argv) > 1 else "med"
(W, E, S, N), OUT = AREAS[AREA]
RES = 0.005
NX, NY = round((E - W) / RES), round((N - S) / RES)
SUB = 4  # drawn at RES/4; a cell is navigable only if all 16 of its sub-cells are water (no moles, causeways, thin capes)
Z = 10
ZF = 12  # along the coast the z10 shapes (generalised by a few hundred metres) are redrawn from z12
UA = {"User-Agent": "map-data-build/0.1", "Accept-Encoding": "identity"}

def tile_xy(lon, lat, z):
    n = 2 ** z
    return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)

def tile_bounds(tx, ty, z):
    n = 2 ** z
    lon = lambda u: u / n * 360 - 180
    lat = lambda v: math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * v / n))))
    return lon(tx), lat(ty + 1), lon(tx + 1), lat(ty)

def draw_tile(tpl, draw, px, z, tx, ty):
    """Water polygons of one tile, drawn as 255 (holes 0) on top of what is there."""
    n = 2 ** z
    f = CACHE / f"{z}_{tx}_{ty}.pbf"
    for attempt in range(5):
        if f.exists(): break
        try:
            f.write_bytes(urllib.request.urlopen(urllib.request.Request(tpl.format(z=z, x=tx, y=ty), headers=UA), timeout=60).read())
        except Exception as e:  # dropped connections now and then: wait and try again
            if attempt == 4: raise
            print("retry", z, tx, ty, e, flush=True); time.sleep(5 * (attempt + 1))
    data = f.read_bytes()
    if data[:2] == b"\x1f\x8b": data = gzip.decompress(data)
    layer = mapbox_vector_tile.decode(data, default_options={"y_coord_down": True}).get("water")
    if not layer: return
    ext = layer.get("extent", 4096)
    for feat in layer["features"]:
        if feat["properties"].get("brunnel") == "tunnel": continue
        g = feat["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"] if g["type"] == "MultiPolygon" else []
        for poly in polys:
            for k, ring in enumerate(poly):
                pts = []
                for u, v in ring:
                    lon = (tx + u / ext) / n * 360 - 180
                    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (ty + v / ext) / n))))
                    pts.append(px(lon, lat))
                if len(pts) > 2: draw.polygon(pts, fill=255 if k == 0 else 0)

def main():
    tpl = json.loads(urllib.request.urlopen(urllib.request.Request("https://tiles.openfreemap.org/planet", headers=UA), timeout=60).read())["tiles"][0]
    (x0, y0), (x1, y1) = tile_xy(W, N, Z), tile_xy(E - 1e-9, S + 1e-9, Z)
    img = Image.new("L", (NX * SUB, NY * SUB), 0)
    draw = ImageDraw.Draw(img)
    px = lambda lon, lat: ((lon - W) / RES * SUB, (N - lat) / RES * SUB)
    for tx in range(x0, x1 + 1):
        for ty in range(y0, y1 + 1):
            draw_tile(tpl, draw, px, Z, tx, ty)
    # Coast: z12 tiles holding both water and land cells are cleared and drawn again from z12.
    w10 = np.asarray(img) > 127
    edge = w10 ^ ndimage.binary_erosion(w10) | (~w10 & ndimage.binary_dilation(w10))
    ys, xs = np.nonzero(edge)
    fine = {tile_xy(W + (x + 0.5) * RES / SUB, N - (y + 0.5) * RES / SUB, ZF) for y, x in zip(ys[::SUB], xs[::SUB])}
    print(len(fine), "coastal z12 tiles", flush=True)
    for k, (tx, ty) in enumerate(sorted(fine)):
        w_, s_, e_, n_ = tile_bounds(tx, ty, ZF)
        draw.rectangle([px(w_, n_), px(e_, s_)], fill=0)
        draw_tile(tpl, draw, px, ZF, tx, ty)
        if k % 200 == 0: print(k, flush=True)
    # Roman-period Utica bay: inside the reconstruction's extent, its sea replaces the modern coast.
    pal = json.load(open(ROOT / "web/data/palaeo_utica.geojson"))["features"]
    def polys_of(kind):
        out = []
        for f in pal:
            if f["properties"].get("kind") != kind: continue
            g = f["geometry"]; out += [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"] if g["type"] == "MultiPolygon" else []
        return out
    for poly in polys_of("extent"): draw.polygon([px(*p) for p in poly[0]], fill=0)
    for poly in polys_of("sea"):
        for k, ring in enumerate(poly): draw.polygon([px(*p) for p in ring], fill=255 if k == 0 else 0)
    # The El Kantara causeway between Djerba and the mainland, of ancient origin: closed to ships, as in
    # antiquity (the modern road bridge leaves a gap in the OSM water).
    draw.line([px(10.950, 33.658), px(11.015, 33.708)], fill=0, width=SUB * 2)
    water = (np.asarray(img) > 127).reshape(NY, SUB, NX, SUB).all(axis=(1, 3))
    lab, _ = ndimage.label(water)
    sizes = np.bincount(lab.ravel()); sizes[0] = 0
    sea = lab == sizes.argmax()   # the Mediterranean (with the Atlantic); in atlantic, the Atlantic
    Image.fromarray((sea * 255).astype(np.uint8)).save(ROOT / f"web/data/{OUT}.png", optimize=True)
    json.dump({"area": AREA, "west": W, "east": E, "south": S, "north": N, "res": RES, "w": NX, "h": NY,
               "source": "OpenStreetMap water (OpenFreeMap z10), connected to the open sea" + ("; Utica bay after Delile et al. 2015" if AREA == "med" else "")},
              open(ROOT / f"web/data/{OUT}.json", "w"))
    print(NX, NY, "sea cells", int(sea.sum()))

if __name__ == "__main__":
    main()
