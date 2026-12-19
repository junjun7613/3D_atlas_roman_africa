"""The land round a monument of Uthina, for its Blender script: the Capitol (scripts/blender/uthina_capitol.py,
scripts/blender/uthina_terrain.json) or, with "amphitheatre", the amphitheatre (scripts/blender/uthina_amphitheatre.py,
scripts/blender/uthina_amphitheatre_terrain.json).

The same elevations as the atlas's (Mapzen terrain tiles, here SRTM of about 30 m), treated as web/index.html treats
them: z13 tiles through a 3x3 median, then a cubic B-spline. Beyond 5 km the z10 tiles do. Metres above the sea.
 near: a grid on the model's axes (u to the temple's right, v to its back), STEP m apart, rows of v
 far:  rings round the origin, at ANGLES bearings from north, clockwise
Run: uv run --with numpy --with pillow python scripts/capitol_terrain.py [amphitheatre]
"""
import io
import json
import math
import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "raw/sites/uthina/dem"
SITE = {"capitol": ("uthina_terrain.json", 10.1725755, 36.6046241, -33.0),              # (uthina_capitol.py)
        "amphitheatre": ("uthina_amphitheatre_terrain.json", 10.1692278, 36.6086147, -30.0)}[sys.argv[1] if len(sys.argv) > 1 else "capitol"]   # (uthina_amphitheatre.py)
OUT, (LON0, LAT0, BEARING) = ROOT / "scripts/blender" / SITE[0], SITE[1:]
STEP, HALF, ANGLES, R = 10, 440, 360, 6371000.0
RINGS = [round(300 * 1.0455 ** i, 1) for i in range(109)]
CACHE.mkdir(parents=True, exist_ok=True)


def tile(z, x, y):
    f = CACHE / f"{z}_{x}_{y}.png"
    if not f.exists():
        q = urllib.request.Request(f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png", headers={"User-Agent": "Mozilla/5.0"})
        f.write_bytes(urllib.request.urlopen(q).read())
    a = np.asarray(Image.open(io.BytesIO(f.read_bytes())).convert("RGB")).astype(float)
    return a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768


def mercator(lon, lat, z):
    n = 256 * 2 ** z
    return (lon + 180) / 360 * n, (.5 - np.arcsinh(np.tan(np.radians(lat))) / (2 * math.pi)) * n


class Dem:
    def __init__(self, z, reach):
        x, y = mercator(LON0, LAT0, z); k = math.ceil(reach / (40075017 * math.cos(math.radians(LAT0)) / 2 ** z)); tx, ty = int(x // 256), int(y // 256)
        a = np.block([[tile(z, tx + i, ty + j) for i in range(-k, k + 1)] for j in range(-k, k + 1)]); p = np.pad(a, 1, mode="edge"); h, w = a.shape
        self.a = np.median(np.stack([p[1 + j:1 + j + h, 1 + i:1 + i + w] for i in (-1, 0, 1) for j in (-1, 0, 1)]), 0)
        self.z, self.x0, self.y0 = z, (tx - k) * 256 + .5, (ty - k) * 256 + .5

    def __call__(self, lon, lat):
        X, Y = mercator(lon, lat, self.z); X = X - self.x0; Y = Y - self.y0; x, y = np.floor(X).astype(int), np.floor(Y).astype(int)
        w = lambda t: [(1 - t) ** 3 / 6, (3 * t ** 3 - 6 * t * t + 4) / 6, (-3 * t ** 3 + 3 * t * t + 3 * t + 1) / 6, t ** 3 / 6]
        wx, wy = w(X - x), w(Y - y)
        return sum(wy[j] * wx[i] * self.a[y + j - 1, x + i - 1] for j in range(4) for i in range(4))


def there(d, b):                                             # the place d metres off at the bearing b (radians)
    p, s = math.radians(LAT0), d / R
    la = np.arcsin(math.sin(p) * np.cos(s) + math.cos(p) * np.sin(s) * np.cos(b))
    return LON0 + np.degrees(np.arctan2(np.sin(b) * np.sin(s) * math.cos(p), np.cos(s) - math.sin(p) * np.sin(la))), np.degrees(la)


fine, wide = Dem(13, 6500), Dem(10, 38000)
t = np.arange(-HALF, HALF + 1, STEP); U, V = np.meshgrid(t, t); B = math.radians(BEARING)
near = fine(*there(np.hypot(U, V), B + np.arctan2(U, V)))
D, A = np.meshgrid(RINGS, np.radians(np.arange(ANGLES) * 360 / ANGLES), indexing="ij"); lon, lat = there(D, A)
k = np.clip((D - 4000) / 1500, 0, 1); far = wide(lon, lat) * k
m = D < 5600; far[m] += (fine(lon[m], lat[m]) * (1 - k[m]))
OUT.write_text(json.dumps({"source": "Mapzen Terrain Tiles (AWS Open Data), SRTM", "origin": [LON0, LAT0], "bearing": BEARING, "step": STEP, "half": HALF, "near": np.round(near, 2).tolist(),
                           "rings": RINGS, "far": np.round(far, 2).tolist()}, separators=(",", ":")))
i = np.unravel_index(far.argmax(), far.shape)
print("near", near.min().round(1), near.max().round(1), "far", far.min().round(1), far.max().round(1), "highest at", RINGS[i[0]], "m, bearing", i[1], OUT.stat().st_size, "bytes", "reach", RINGS[-1])
