"""Prepare terrain, water mask, route and places for the Carthago -> Utica voyage film.

Outputs (film/public/):
  terrain.png   heightmap: R*256+G = (elevation_m + 100) * 10, B = 255 where water
  scene.json    grid georeference, route (lon/lat + local metres), places, provenance

Water = modern water bodies from OpenStreetMap (OpenFreeMap vector tiles) outside the Utica reconstruction,
and the Roman-period sea of Delile et al. 2015 Fig. 7B inside its extent (web/data/palaeo_utica.geojson).

Run: uv run --with numpy --with pillow --with scipy --with scikit-image --with shapely python film/data/prepare.py
"""
import io
import json
import math
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage
from shapely.geometry import Point, shape
from shapely.prepared import prep
from skimage.graph import route_through_array

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "film" / "data" / "dem_cache"
OUT = ROOT / "film" / "public"

WEST, EAST, SOUTH, NORTH = 9.95, 10.45, 36.78, 37.22
LON0, LAT0 = (WEST + EAST) / 2, (SOUTH + NORTH) / 2
MX = 111320 * math.cos(math.radians(LAT0))   # metres per degree of longitude
MY = 110950                                  # metres per degree of latitude
N = 1024                                     # grid size (cells) in both directions
Z = 12

START = (10.336, 36.842)   # just outside the entrance channel of the harbours of Carthage
END = (10.052, 37.064)     # north-west side of the Utica promontory (Delile et al. 2015: probable harbour side)


def tile_xy(lon, lat):
    n = 2 ** Z
    return (lon + 180) / 360 * n, (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * n


def get_tile(x, y):
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"{Z}_{x}_{y}.png"
    if not f.exists():
        url = f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x}/{y}.png"
        f.write_bytes(urllib.request.urlopen(url, timeout=60).read())
    a = np.asarray(Image.open(f).convert("RGB"), dtype=np.float64)
    return a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768


def build_dem():
    lons = np.linspace(WEST, EAST, N)
    lats = np.linspace(NORTH, SOUTH, N)
    LON, LAT = np.meshgrid(lons, lats)
    fx, fy = tile_xy(LON, LAT)
    dem = np.zeros((N, N))
    for tx in range(int(fx.min()), int(fx.max()) + 1):
        for ty in range(int(fy.min()), int(fy.max()) + 1):
            sel = (fx.astype(int) == tx) & (fy.astype(int) == ty)
            if not sel.any():
                continue
            t = get_tile(tx, ty)
            px = np.clip(((fx[sel] % 1) * 256).astype(int), 0, 255)
            py = np.clip(((fy[sel] % 1) * 256).astype(int), 0, 255)
            dem[sel] = t[py, px]
    return LON, LAT, dem


def osm_water_mask():
    """Rasterise OpenStreetMap water polygons (OpenMapTiles 'water' layer via OpenFreeMap, z12) onto the grid."""
    import mapbox_vector_tile
    from PIL import ImageDraw
    ua = {"User-Agent": "roman-africa-atlas-prep/0.1"}
    tj = json.loads(urllib.request.urlopen(urllib.request.Request("https://tiles.openfreemap.org/planet", headers=ua), timeout=60).read())
    tpl = tj["tiles"][0]
    zt = 12
    n = 2 ** zt
    (x0, y0), (x1, y1) = tile_xy(np.array(WEST), np.array(NORTH)), tile_xy(np.array(EAST), np.array(SOUTH))
    mask = Image.new("L", (N, N), 0)
    draw = ImageDraw.Draw(mask)

    def grid_px(tx, ty, u, v, ext):
        lon = (tx + u / ext) / n * 360 - 180
        lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (ty + v / ext) / n))))
        return ((lon - WEST) / (EAST - WEST) * (N - 1), (NORTH - lat) / (NORTH - SOUTH) * (N - 1))

    for tx in range(int(x0), int(x1) + 1):
        for ty in range(int(y0), int(y1) + 1):
            f = CACHE / f"osm_{zt}_{tx}_{ty}.pbf"
            if not f.exists():
                req = urllib.request.Request(tpl.format(z=zt, x=tx, y=ty), headers={**ua, "Accept-Encoding": "identity"})
                f.write_bytes(urllib.request.urlopen(req, timeout=60).read())
            data = f.read_bytes()
            if data[:2] == b"\x1f\x8b":
                import gzip
                data = gzip.decompress(data)
            layers = mapbox_vector_tile.decode(data, default_options={"y_coord_down": True})
            water = layers.get("water")
            if not water:
                continue
            ext = water.get("extent", 4096)
            for feat in water["features"]:
                if feat["properties"].get("brunnel") == "tunnel":
                    continue
                g = feat["geometry"]
                polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"] if g["type"] == "MultiPolygon" else []
                for poly in polys:
                    for k, ring in enumerate(poly):
                        pts = [grid_px(tx, ty, u, v, ext) for u, v in ring]
                        if len(pts) > 2:
                            draw.polygon(pts, fill=255 if k == 0 else 0)
    return np.asarray(mask) > 0


def to_local(lon, lat):
    return (lon - LON0) * MX, -(lat - LAT0) * MY   # x east, z south (three.js convention)


def cell(lon, lat):
    return int(round((NORTH - lat) / (NORTH - SOUTH) * (N - 1))), int(round((lon - WEST) / (EAST - WEST) * (N - 1)))


def main():
    LON, LAT, dem = build_dem()
    dem = ndimage.median_filter(dem, size=3)

    palaeo = json.loads((ROOT / "web" / "data" / "palaeo_utica.geojson").read_text())
    sea_poly = prep(shape(next(f for f in palaeo["features"] if f["properties"]["kind"] == "sea")["geometry"]))
    extent = prep(shape(next(f for f in palaeo["features"] if f["properties"]["kind"] == "extent")["geometry"]))

    water = osm_water_mask()
    # Drop small water bodies (salt pans, ponds, reservoirs): they read as noise at film scale.
    lab, nlab = ndimage.label(water)
    sizes = ndimage.sum(water, lab, range(1, nlab + 1))
    water = np.isin(lab, 1 + np.nonzero(sizes >= 300)[0])
    in_extent = np.zeros_like(water)
    in_sea = np.zeros_like(water)
    for i in range(0, N):
        for j in range(0, N):
            p = Point(LON[i, j], LAT[i, j])
            if extent.contains(p):
                in_extent[i, j] = True
                in_sea[i, j] = sea_poly.contains(p)
    water = np.where(in_extent, in_sea, water)
    # Inside the reconstructed bay the modern delta surface is replaced by a sea floor.
    dem = np.where(in_extent & in_sea, -4.0, dem)
    dem = np.where(water & (dem > -1), -1.0, dem)
    dem = np.where(~water & (dem < 0.5), 0.5, dem)   # low land (SRTM noise, sabkhas) stays above the water plane

    # Route: cheapest path through water, kept away from the shore.
    dist = ndimage.distance_transform_edt(water)
    cost = np.where(water, 1 + 4 / (dist + 1), 1e6)
    path, _ = route_through_array(cost, cell(*START), cell(*END), fully_connected=True, geometric=True)
    path = np.array(path, dtype=float)
    # Simplify then smooth (Chaikin) for a sailing line.
    keep = [0]
    for k in range(1, len(path) - 1):
        if k - keep[-1] >= 12:
            keep.append(k)
    keep.append(len(path) - 1)
    pts = path[keep]
    for _ in range(3):
        q = [pts[0]]
        for a, b in zip(pts[:-1], pts[1:]):
            q += [0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b]
        q.append(pts[-1])
        pts = np.array(q)
    route = []
    total = 0.0
    prev = None
    for r, c in pts:
        lon = WEST + c / (N - 1) * (EAST - WEST)
        lat = NORTH - r / (N - 1) * (NORTH - SOUTH)
        x, z = to_local(lon, lat)
        if prev is not None:
            total += math.hypot(x - prev[0], z - prev[1])
        prev = (x, z)
        route.append({"lon": round(lon, 5), "lat": round(lat, 5), "x": round(x, 1), "z": round(z, 1), "s": round(total, 1)})
    print(f"route: {len(route)} points, {total / 1000:.1f} km ({total / 1852:.1f} nm)")

    # Places shown as labels (Pleiades, precise, named).
    places = []
    for f in json.loads((ROOT / "web" / "data" / "places.geojson").read_text())["features"]:
        lon, lat = f["geometry"]["coordinates"]
        q = f["properties"]
        if not (WEST <= lon <= EAST and SOUTH <= lat <= NORTH):
            continue
        if q["precision"] != "precise" or q["title"].startswith(("Untitled", "Unnamed")):
            continue
        if q["category"] not in ("settlement", "natural", "military"):
            continue
        x, z = to_local(lon, lat)
        i, j = cell(lon, lat)
        places.append({"id": q["id"], "title": q["title"], "x": round(x, 1), "z": round(z, 1),
                       "y": round(float(max(dem[i, j], 0)), 1), "major": q["major"]})
    print(f"places: {len(places)}")

    # Encode heightmap.
    enc = np.clip((dem + 100) * 10, 0, 65535).astype(np.uint32)
    img = np.zeros((N, N, 3), dtype=np.uint8)
    img[..., 0] = enc >> 8
    img[..., 1] = enc & 255
    img[..., 2] = np.where(water, 255, 0)
    OUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(OUT / "terrain.png")

    scene = {
        "grid": {"n": N, "west": WEST, "east": EAST, "south": SOUTH, "north": NORTH,
                 "widthM": round((EAST - WEST) * MX, 1), "heightM": round((NORTH - SOUTH) * MY, 1),
                 "lon0": LON0, "lat0": LAT0},
        "route": route,
        "routeLengthM": round(total, 1),
        "places": places,
        "provenance": {
            "dem": "AWS Terrain Tiles (terrarium, z12): SRTM/GMTED/ETOPO1",
            "water": "modern: OpenStreetMap water polygons (OpenFreeMap/OpenMapTiles, ODbL); Utica bay: Delile et al. 2015, Geoarchaeology 30, Fig. 7B (palaeo_utica.geojson)",
            "places": "Pleiades (CC BY 3.0)",
            "route": "least-cost path through water (not an attested ancient sailing route)",
        },
    }
    (OUT / "scene.json").write_text(json.dumps(scene, ensure_ascii=False))
    print("wrote", OUT / "terrain.png", OUT / "scene.json")


if __name__ == "__main__":
    main()
