"""Find the hatched areas of the plan of Dougga (Camps 1995, after Poinssot) and write them, in plan pixels, into
scripts/data/thugga_plan.json ("quarters"); the rest of that file (control points, the wall, the manual area) is
read off the plan by hand. The plan itself (raw/sites/Dougga/img-5.png) is not published.

Hatching: dark pixels whose transitions across the hatch lines ("\\" strokes) far outnumber those along them, at a
moderate density, over a 17-px window; closed, opened, small or thin pieces dropped, then traced and simplified.
Run: uv run --with numpy --with pillow --with scipy --with scikit-image python scripts/thugga_plan.py
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage import measure

ROOT = Path(__file__).resolve().parent.parent
im = np.asarray(Image.open(ROOT / "raw" / "sites" / "Dougga" / "img-5.png").convert("L")).astype(float)
D = im < 140


def trans(dx, dy):
    return (D != np.roll(np.roll(D, -dy, 0), -dx, 1)).astype(float)


k = 17
score = ndi.uniform_filter(trans(1, -1), k) - ndi.uniform_filter(trans(1, 1), k)
dens = ndi.uniform_filter(D.astype(float), k)
m = (score > 0.12) & (dens > 0.12) & (dens < 0.7)
m = ndi.binary_opening(ndi.binary_closing(m, iterations=4), iterations=3)
lab, n = ndi.label(m)
sizes = ndi.sum(m, lab, range(1, n + 1))
keep = ndi.binary_fill_holes(np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s > 600]))
core = ndi.binary_opening(keep, iterations=5)        # thin strips (the cliff, edges of walls) go
lab, n = ndi.label(core)
rings = []
for i in range(1, n + 1):
    reg = ndi.binary_dilation(lab == i, iterations=5) & keep
    if reg.sum() < 1300:
        continue
    c = measure.approximate_polygon(max(measure.find_contours(np.pad(reg, 1).astype(float), 0.5), key=len), 2.5)
    rings.append([[round(float(x) - 1, 1), round(float(y) - 1, 1)] for y, x in c])
p = ROOT / "scripts" / "data" / "thugga_plan.json"
plan = json.loads(p.read_text())
plan["quarters"] = rings
p.write_text(json.dumps(plan, ensure_ascii=False, indent=1))
print(f"{len(rings)} hatched areas")
