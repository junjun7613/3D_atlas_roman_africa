"""Georeference Delile et al. 2015 Fig. 7 panel B by matching spot heights to DEM peaks."""
import math, sys, glob, os
from PIL import Image
import numpy as np

S = sys.argv[1]
Z = 13
tiles = {}
for f in glob.glob(os.path.join(S, "dem", "*_*.png")):
    x, y = map(int, os.path.basename(f)[:-4].split("_"))
    a = np.asarray(Image.open(f).convert("RGB"), dtype=float)
    tiles[(x, y)] = a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768

def elev(lon, lat):
    n = 2 ** Z
    fx = (lon + 180) / 360 * n
    fy = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    t = tiles.get((int(fx), int(fy)))
    if t is None: return np.nan
    return t[int((fy % 1) * 256), int((fx % 1) * 256)]

# Spot heights in panel B pixel coords (crop panelB_full.png) with label values.
SPOTS = [((796.1, 49.4), 136), ((590.3, 57.2), 175), ((180.1, 119.4), 36), ((453.0, 154.6), 100),
         ((253.4, 238.3), 160), ((343.2, 288.6), 20), ((99.5, 384.5), 330), ((657.2, 537.6), 20),
         ((595.3, 594.1), 30), ((99.4, 620.5), 218), ((379.4, 634.0), 90), ((307.5, 672.2), 160),
         ((536.9, 685.7), 15)]
UTICA_PX = (438.1, 590.0)
UTICA_LL = (10.06001, 37.05588)   # Pleiades 315248
PX_PER_KM = 149 / 2.0
KM_LON = 111.32 * math.cos(math.radians(UTICA_LL[1])); KM_LAT = 110.95

def initial(px, py):
    return (UTICA_LL[0] + (px - UTICA_PX[0]) / PX_PER_KM / KM_LON,
            UTICA_LL[1] - (py - UTICA_PX[1]) / PX_PER_KM / KM_LAT)

def search(lon0, lat0, target, radius_km=1.2, step_km=0.04):
    """Highest DEM point within radius; report it and how close its height is to the label."""
    best = None
    r = int(radius_km / step_km)
    for i in range(-r, r + 1):
        for j in range(-r, r + 1):
            if i * i + j * j > r * r: continue
            lon = lon0 + i * step_km / KM_LON; lat = lat0 + j * step_km / KM_LAT
            e = elev(lon, lat)
            if np.isnan(e): continue
            if best is None or e > best[0]: best = (e, lon, lat)
    return best

rows = []
for (px, py), h in SPOTS:
    lon0, lat0 = initial(px, py)
    e, lon, lat = search(lon0, lat0, h)
    rows.append((px, py, h, lon, lat, e, lon0, lat0))
    print(f"label {h:>4} m  px=({px:6.1f},{py:6.1f})  initial=({lon0:.4f},{lat0:.4f}) e0={elev(lon0,lat0):6.1f}  peak=({lon:.4f},{lat:.4f}) e={e:6.1f}")
np.save(os.path.join(S, "gcp_rows.npy"), np.array(rows))
