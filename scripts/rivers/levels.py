"""Water levels of the navigable rivers: adds "z" (metres, one per vertex) to web/data/rivers.geojson.

The terrain (terrarium tiles, the atlas's DEM) is uneven along a river: banks, bridges, quays and the noise of
the radar fill the bed, so a boat following the terrain rose and fell, and the water polygons lay over the foot
of the slopes. The atlas sets the terrain along each river to this level instead (a flat water surface) and
puts the boat on it.

Each vertex takes the lowest elevation within ~R_M of it (zoom 12, ~25–35 m pixels), then a running median
over MED points removes pits and spikes, and a running minimum from upstream makes the surface never rise
downstream; never below 0 m. Run it again after build_rivers.py, which writes the rivers without levels.

python levels.py   (tiles are cached in scripts/rivers/cache/dem/; needs pillow)
"""
import io, json, math, urllib.request
from pathlib import Path
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEM = HERE / "cache" / "dem"; DEM.mkdir(parents=True, exist_ok=True)
Z, R_M, MED = 12, 80, 9
tiles = {}


def tile(x, y):
    if (x, y) not in tiles:
        f = DEM / f"{Z}_{x}_{y}.png"
        if not f.exists():
            url = f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x}/{y}.png"
            f.write_bytes(urllib.request.urlopen(url, timeout=60).read())
        tiles[(x, y)] = Image.open(io.BytesIO(f.read_bytes())).convert("RGB").load()
    return tiles[(x, y)]


def elev(px, py):
    """Elevation at global pixel (px, py) of zoom Z."""
    p = tile(px // 256, py // 256)[px % 256, py % 256]
    return p[0] * 256 + p[1] + p[2] / 256 - 32768


def lowest(lon, lat):
    n = 2 ** Z * 256
    gx = (lon + 180) / 360 * n
    gy = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    m = 40075016 * math.cos(math.radians(lat)) / n     # metres per pixel
    r = max(1, round(R_M / m))
    return min(elev(int(gx) + dx, int(gy) + dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1) if dx * dx + dy * dy <= r * r)


def main():
    p = ROOT / "web/data/rivers.geojson"
    fc = json.load(open(p))
    for f in fc["features"]:
        cs = f["geometry"]["coordinates"]
        raw = [lowest(*c) for c in cs]
        h = MED // 2
        med = [sorted(raw[max(0, i - h):i + h + 1])[len(raw[max(0, i - h):i + h + 1]) // 2] for i in range(len(raw))]
        z, lo = [], 1e9
        for v in med: lo = min(lo, v); z.append(lo)
        f["properties"]["z"] = [round(max(v, 0.0), 1) for v in z]
        print(f["properties"]["key"], f"{z[0]:.0f} → {z[-1]:.0f} m, {len(cs)} points")
    json.dump(fc, open(p, "w"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
