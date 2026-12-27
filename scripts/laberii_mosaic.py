"""The mosaic of Dionysos giving the vine to Ikarios (Uthina, House of the Laberii; now in the Bardo), whole and seen
straight on, for the floor of room 33 in the 3D model: web/data/sites/uthina/buildings/laberii/textures/ikarios.jpg. Two sources laid together:
- A. Merlin, Guide du musée Alaoui, pl. III (public domain), the whole mosaic in black and white:
  https://commons.wikimedia.org/wiki/File:Guide_du_musée_Alaoui_par_Alfred_Merlin_7.jpg
- Pascal Radigue's colour photograph (CC BY-SA 4.0), the middle without the top and the foot:
  https://commons.wikimedia.org/wiki/File:Mosaique_de_Dionysos_faisant_don_de_la_vigne_à_Ikarios.jpg
The colour photograph is laid on the plate by matching points (SIFT, about 1,100 of them); where it does not reach, the
plate is tinted with the colours the photograph has at the same darkness. The losses are left as they are. The result,
made from the colour photograph, is under CC BY-SA 4.0 too. Sources kept in raw/sites/uthina/art/.
Run: uv run --with opencv-python-headless --with numpy python scripts/laberii_mosaic.py
"""
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "raw" / "sites" / "uthina" / "art", ROOT / "web/data/sites/uthina/buildings/laberii/textures/ikarios.jpg"
plate, photo = cv2.imread(str(SRC / "ikarios_merlin.jpg"), 0), cv2.imread(str(SRC / "ikarios.jpg"))
W, H = 1500, 1960
# the frame round the vines (outer edge; plate px: top left, top right, foot right, foot left) to a true rectangle
FRAME = np.float32([(3519, 874), (5155, 883), (5114, 3025), (3508, 3013)])
IN = np.float32([(146, 160), (1354, 160), (1354, 1752), (146, 1752)])
M = cv2.getPerspectiveTransform(FRAME, IN)
grey = cv2.GaussianBlur(cv2.warpPerspective(plate, M, (W, H), flags=cv2.INTER_AREA), (0, 0), 1.0)

eq, sift = cv2.createCLAHE(3, (8, 8)), cv2.SIFT_create(12000, contrastThreshold=0.015)
ka, da = sift.detectAndCompute(eq.apply(cv2.GaussianBlur(grey, (0, 0), 1.8)), None)
kb, db = sift.detectAndCompute(eq.apply(cv2.GaussianBlur(cv2.cvtColor(photo, cv2.COLOR_BGR2GRAY), (0, 0), 1.5)), None)
good = [m for m, n in cv2.BFMatcher().knnMatch(db, da, k=2) if m.distance < 0.8 * n.distance]
hom, ok = cv2.findHomography(np.float32([kb[m.queryIdx].pt for m in good]), np.float32([ka[m.trainIdx].pt for m in good]), cv2.USAC_MAGSAC, 5, maxIters=50000)
print("points matched:", int(ok.sum()), "of", len(good))
assert ok.sum() > 300
col = cv2.warpPerspective(photo, hom, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
have = cv2.warpPerspective(np.full(photo.shape[:2], 255, np.uint8), hom, (W, H)) > 250
have = cv2.erode(have.astype(np.uint8), np.ones((9, 9)), borderValue=1) > 0

# The photograph's light evened out: its white ground, read in tiles over the vines, fitted by a smooth surface and
# brought to one cream.
lab = cv2.cvtColor(np.float32(col) / 255, cv2.COLOR_BGR2LAB)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); xx = xx / W - 0.5; yy = yy / H - 0.5
basis = lambda x, y: np.stack([np.ones_like(x), x, y, x * x, x * y, y * y], -1)
pts, val = [], []
for y in range(200, 1700, 60):
    for x in range(180, 1320, 60):
        t = (slice(y, y + 60), slice(x, x + 60))
        if have[t].all():
            v = lab[t].reshape(-1, 3); v = v[v[:, 0] >= np.percentile(v[:, 0], 65)]
            pts.append((xx[y + 30, x + 30], yy[y + 30, x + 30])); val.append(np.median(v, 0))
pts, val = np.float32(pts), np.float32(val)
CREAM = np.float32([86, 1.0, 11])
for k in range(3):
    c, *_ = np.linalg.lstsq(basis(pts[:, 0], pts[:, 1]), val[:, k], rcond=None)
    g = np.clip(basis(xx, yy) @ c, val[:, k].min(), val[:, k].max())
    lab[..., k] = lab[..., k] * CREAM[0] / g if k == 0 else lab[..., k] - g + CREAM[k]

# The plate in the photograph's tones: darkness matched by rank, colour by darkness, for the vines and for the
# border (the garland) apart.
ground = cv2.GaussianBlur(cv2.dilate(grey, np.ones((41, 41))), (0, 0), 60).astype(np.float32)
g = np.clip(grey / ground, 0, 1)
field = np.zeros((H, W), bool); field[160:1752, 146:1354] = True
tint = np.zeros_like(lab)
for zone in (field, ~field):
    s = zone & have
    q = np.linspace(0, 100, 101)
    L = np.interp(g, np.percentile(g[s], q), np.percentile(lab[..., 0][s], q))
    bins = np.clip((lab[..., 0][s] / 5).astype(int), 0, 19); ab = np.zeros((20, 2))
    for b in range(20):
        m = bins == b
        ab[b] = np.median(lab[..., 1:][s][m], 0) if m.sum() > 50 else ab[b - 1]
    if ab[0].sum() == 0:
        ab[0] = ab[1]
    L = np.minimum(L, CREAM[0] + 2)
    tint[..., 0][zone] = L[zone]
    for k in (0, 1):
        tint[..., k + 1][zone] = np.interp(L[zone], np.arange(20) * 5 + 2.5, ab[:, k])
# the garland's leaves: the photograph's middle value over leaves, fruit and shade comes out grey; a little greener
leaf = np.clip((60 - tint[..., 0]) / 25, 0, 1) * ~field
tint[..., 1] -= 5 * leaf; tint[..., 2] += 7 * leaf
w = np.clip(cv2.distanceTransform(cv2.copyMakeBorder(have.astype(np.uint8), 0, 0, 1, 1, cv2.BORDER_REPLICATE), cv2.DIST_L2, 5)[:, 1:-1] / 40, 0, 1)[..., None]
out = cv2.cvtColor(np.float32(lab * w + tint * (1 - w)), cv2.COLOR_LAB2BGR)
out = out[32:1925, 28:1470]          # to the outer braid; beyond it the museum's other mosaics
cv2.imwrite(str(OUT), np.uint8(np.clip(out, 0, 1) * 255), [cv2.IMWRITE_JPEG_QUALITY, 86])
print("wrote", OUT, OUT.stat().st_size, "bytes")
