"""The floors of the House of the Laberii (Uthina), one picture for the whole house seen straight down, one pixel a
tessera of 1 cm: web/data/sites/uthina/buildings/laberii/textures/floors.jpg, laid by web/model.html on the model's floor. Also the two
figured pavements of which whole photographs exist: the rural scenes of room 21 and the hunt on room 33's threshold.

What each room had comes from
- E. Sadoux's plan with all the mosaics drawn in, in Saglio's Dictionnaire des antiquités grecques et romaines III, 2
  (1904), p. 2113, fig. 5249 (public domain; raw/sites/uthina/scans/daremberg_saglio_fig5249.jpg);
- P. Gauckler, Inventaire des mosaïques de la Gaule et de l'Afrique II (1910), nos. 348-380, room by room.
The layout, the motifs and the kind of border are theirs. Assumed: the colours (those of the photographed mosaics of
the house), the fine drawing of each motif, the floors of rooms 10, 11, 13, 15, 16, 20 (not described).
The figures are not drawn anew: birds and beasts in the medallions are taken from photographs of mosaics of the same
family's baths (Orpheus) and of this house, fish and boats from the Baths of the Fishing Cupids at Uthina. The lost or
unpictured central panels (Europa, Selene, Ceres, the busts ...) are left as an empty framed field.
Photographs (raw/sites/uthina/art/): Orpheus, Carole Raddato, CC BY-SA 2.0; rural scenes, room 33 and the Fishing
Cupids, Tracey Hind, CC BY-SA 2.0; rural scenes (second), Ahmed Ben Yaghlene, CC BY-SA 3.0.
Run: uv run --with opencv-python-headless --with numpy --with skia-python python scripts/laberii_floors.py
"""
import json
import math
import random
from pathlib import Path

import cv2
import numpy as np
import skia

ROOT = Path(__file__).resolve().parent.parent
ART, OUT = ROOT / "raw/sites/uthina/art", ROOT / "web/data/sites/uthina/buildings/laberii/textures"
P = json.loads((ROOT / "scripts/data/laberii_plan.json").read_text())
RM = P["room_map"]; PPM = RM["px_per_m"]; S = 100 / PPM      # plan px → 1 cm
rows = []
for r in RM["rows"]:
    rows.append(np.repeat(np.uint8(r[0::2]), r[1::2]))
MAP = np.array(rows); HP, WP = MAP.shape
NAMES = [r["name"] for r in P["rooms"]]
W, H = round(WP * S), round(HP * S)
surf = skia.Surface(W, H); C = surf.getCanvas()
rnd = random.Random(5)

CREAM, INK, RED, OCHRE, OLIVE, BLUE, PINK, WHITE = ("#ddd2b8", "#3b3d45", "#8f4c3e", "#bb9860", "#75724a", "#6f7f88", "#bd9182", "#e9e1cc")


def paint(c, w=0.0):
    p = skia.Paint(AntiAlias=True, Color=skia.Color(*bytes.fromhex(c[1:])))
    if w:
        p.setStyle(skia.Paint.kStroke_Style); p.setStrokeWidth(w); p.setStrokeJoin(skia.Paint.kMiter_Join)
    return p


def poly(pts, c, w=0.0, close=True):
    b = skia.Path(); b.moveTo(*pts[0])
    for q in pts[1:]:
        b.lineTo(*q)
    if close:
        b.close()
    C.drawPath(b, paint(c, w))


rect = lambda x, y, w, h, c, s=0.0: C.drawRect(skia.Rect.MakeXYWH(x, y, w, h), paint(c, s))
disc = lambda x, y, r, c, s=0.0: C.drawCircle(x, y, r, paint(c, s))


# --- pieces taken from photographs: the ground taken out (divided by its own tone), so they can be multiplied onto ours
def photo(name):
    return cv2.cvtColor(cv2.imread(str(ART / name)), cv2.COLOR_BGR2RGB)


def piece(im, box, scale, thr=0.80):
    x0, y0, x1, y1 = [int(v * scale) for v in box]
    a = im[y0:y1, x0:x1].astype(np.float32) / 255
    h, w = a.shape[:2]; e = max(2, min(h, w) // 12)
    yy, xx = np.mgrid[0:h, 0:w]; rim = np.zeros((h, w), bool); rim[:e] = rim[-e:] = True; rim[:, :e] = rim[:, -e:] = True
    g = np.ones_like(a)
    for k in range(3):
        v = a[..., k]; m = rim & (v > np.percentile(v[rim], 45))
        A = np.stack([np.ones(m.sum()), xx[m] / w, yy[m] / h], 1); s, *_ = np.linalg.lstsq(A, v[m], rcond=None)
        g[..., k] = s[0] + s[1] * xx / w + s[2] * yy / h
    q = cv2.GaussianBlur(np.clip(a / np.maximum(g, .2), 0, 1.2), (0, 0), max(0.6, w / 260))
    lum = q.mean(2, keepdims=True); t = np.clip((thr + .12 - lum) / .14, 0, 1)      # 1 in the figure, 0 on the ground
    q = 1 - t * (1 - np.clip(q * 1.02, 0, 1))
    return q


def figure(img, cx, cy, w, h, flip=False, ang=0):
    """Multiply a piece onto the floor, fitted in w × h (cm) about cx, cy."""
    ih, iw = img.shape[:2]; k = min(w / iw, h / ih); a = cv2.resize(img, (max(2, round(iw * k * 2)), max(2, round(ih * k * 2))), interpolation=cv2.INTER_AREA)
    if flip:
        a = a[:, ::-1]
    u = np.dstack([np.uint8(np.clip(a, 0, 1) * 255), np.full(a.shape[:2], 255, np.uint8)]).copy()
    i = skia.Image.fromarray(u, colorType=skia.ColorType.kRGBA_8888_ColorType)
    C.save(); C.translate(cx, cy); C.rotate(ang)
    C.drawImageRect(i, skia.Rect.MakeXYWH(-iw * k / 2, -ih * k / 2, iw * k, ih * k), skia.SamplingOptions(skia.FilterMode.kLinear), skia.Paint(BlendMode=skia.BlendMode.kMultiply))
    C.restore()


ORP = photo("orpheus.jpg"); o = ORP.shape[1] / 1800
BEASTS = [piece(ORP, b, o) for b in [(1170, 420, 1600, 745), (1245, 815, 1620, 1072), (1205, 1072, 1605, 1395), (228, 1035, 565, 1238), (738, 1535, 1000, 1752)]]
RUR = photo("room21_rural.jpg"); r_ = RUR.shape[1] / 2212
PART = [piece(RUR, b, r_) for b in [(716, 876, 850, 985), (850, 985, 995, 1130), (716, 1000, 856, 1105)]]
BIRDS = [piece(ORP, b, o) for b in [(822, 1325, 945, 1462)]] + PART
CA, CB = photo("cupid_a.jpg"), photo("cupid_b.jpg"); ka, kb = CA.shape[1] / 613, CB.shape[1] / 613
FISH = [piece(CB, b, kb, .74) for b in [(425, 118, 516, 178), (198, 112, 290, 162), (40, 98, 192, 152), (50, 330, 215, 372)]] \
    + [piece(CA, b, ka, .74) for b in [(336, 186, 408, 208), (236, 164, 300, 202), (440, 256, 492, 284)]]
BOATS = [piece(CB, (95, 180, 540, 345), kb, .76), piece(CA, (58, 238, 345, 352), ka, .76)]


# --- motifs
TURN = 90      # the beasts of most rooms stand with the plan's right as their up, as Sadoux draws them


def rosette(x, y, r, k=0, n=8):
    cols = [(RED, OCHRE), (BLUE, WHITE), (OLIVE, OCHRE), (RED, PINK)][k % 4]
    kind = (k // 2) % 3
    if kind == 0:                                        # petals
        for i in range(n):
            a = i * 2 * math.pi / n; C.save(); C.translate(x, y); C.rotate(math.degrees(a))
            b = skia.Path(); b.moveTo(0, 0); b.quadTo(r * .55, -r * .42, r, 0); b.quadTo(r * .55, r * .42, 0, 0); b.close()
            C.drawPath(b, paint(cols[i % 2])); C.drawPath(b, paint(INK, 1.1)); C.restore()
    elif kind == 1:                                      # star of two squares
        for j, a0 in enumerate((0, math.pi / 4)):
            q = [(x + r * math.cos(a0 + i * math.pi / 2), y + r * math.sin(a0 + i * math.pi / 2)) for i in range(4)]
            poly(q, cols[j]); poly(q, INK, 1.2)
        disc(x, y, r * .42, WHITE); disc(x, y, r * .42, INK, 1.1)
    else:                                                # cross of four buds
        for i in range(4):
            C.save(); C.translate(x, y); C.rotate(45 * (k % 2) + i * 90)
            b = skia.Path(); b.moveTo(0, 0); b.cubicTo(r * .3, -r * .6, r * .8, -r * .45, r, 0); b.cubicTo(r * .8, r * .45, r * .3, r * .6, 0, 0); b.close()
            C.drawPath(b, paint(cols[0])); C.drawPath(b, paint(INK, 1.2)); poly([(r * .3, 0), (r * .8, 0)], cols[1], 1.6, False); C.restore()
    disc(x, y, r * .2, cols[1]); disc(x, y, r * .2, INK, 1)


def umbrella(x, y, r, n=16, k=0):
    """Rosettes "en ombrelle": n ribs, scalloped."""
    cols = [RED, WHITE, OCHRE, WHITE] if k % 2 else [BLUE, WHITE, OLIVE, WHITE]
    for i in range(n):
        a, b = i * 2 * math.pi / n, (i + 1) * 2 * math.pi / n; m = (a + b) / 2
        q = skia.Path(); q.moveTo(x, y); q.lineTo(x + r * .9 * math.cos(a), y + r * .9 * math.sin(a))
        q.quadTo(x + r * 1.12 * math.cos(m), y + r * 1.12 * math.sin(m), x + r * .9 * math.cos(b), y + r * .9 * math.sin(b)); q.close()
        C.drawPath(q, paint(cols[i % 4])); C.drawPath(q, paint(INK, 1.1))
    disc(x, y, r * .3, WHITE); disc(x, y, r * .3, INK, 1.2); disc(x, y, r * .14, RED)


def spindle(x0, y0, x1, y1, t, c=OLIVE):
    """A leaf (laurel, olive or vine sprays seen together) from point to point."""
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2; L = math.hypot(x1 - x0, y1 - y0); nx, ny = -(y1 - y0) / L * t, (x1 - x0) / L * t
    b = skia.Path(); b.moveTo(x0, y0); b.quadTo(mx + nx, my + ny, x1, y1); b.quadTo(mx - nx, my - ny, x0, y0); b.close()
    C.drawPath(b, paint(WHITE)); C.drawPath(b, paint(c, 2.6))
    n = max(3, int(L / 7))                               # the small leaves outside the sprays
    for i in range(1, n):
        s = i / n; w = 2 * s * (1 - s)
        for g in (1, -1):
            px, py = x0 + (x1 - x0) * s + nx * w * g, y0 + (y1 - y0) * s + ny * w * g
            poly([(px, py), (px + nx / t * 3.4 * g + (x1 - x0) / L * 2, py + ny / t * 3.4 * g + (y1 - y0) / L * 2)], INK if i % 3 == 0 else c, 1.5, False)
    poly([(x0 + (x1 - x0) * .25, y0 + (y1 - y0) * .25), (x0 + (x1 - x0) * .75, y0 + (y1 - y0) * .75)], RED, 1.5, False)


def lozenge(x, y, a, b, c, inner=True):
    q = [(x - a, y), (x, y - b), (x + a, y), (x, y + b)]; poly(q, c); poly(q, INK, 1.3)
    if inner:
        poly([(x - a * .5, y), (x, y - b * .5), (x + a * .5, y), (x, y + b * .5)], WHITE); disc(x, y, min(a, b) * .18, INK)


def sq(x, y, a, c, b=None):
    b = b or a; rect(x - a, y - b, 2 * a, 2 * b, c); rect(x - a, y - b, 2 * a, 2 * b, INK, 1.4)


def filling(x, y, r, i, kinds, tilt=0):
    k = kinds[i % len(kinds)]
    if k == "bird":
        figure(BIRDS[(i // len(kinds) + i) % len(BIRDS)], x, y, r * 1.7, r * 1.7, flip=i % 3 == 0, ang=TURN)
    elif k == "beast":
        figure(BEASTS[(i // len(kinds) + i) % len(BEASTS)], x, y, r * 1.9, r * 1.6, flip=i % 2 == 0, ang=TURN)
    else:
        rosette(x, y, r * .62, i)


# --- borders: each takes the rectangle and gives back what is left inside
def band(b, t, c):
    x, y, w, h = b; rect(x + t / 2, y + t / 2, w - t, h - t, c, t); return x + t, y + t, w - 2 * t, h - 2 * t


def along(b, t, draw):
    """draw(length) on each side of b, x along the side, y 0 (outer) to t (inner)."""
    x, y, w, h = b
    for L, (tx, ty, a) in ((w, (x, y, 0)), (h, (x + w, y, 90)), (w, (x + w, y + h, 180)), (h, (x, y + h, 270))):
        C.save(); C.translate(tx, ty); C.rotate(a); C.clipPath(skia.Path.Polygon([(0, 0), (L, 0), (L - t, t), (t, t)], True), True); draw(L); C.restore()
    return x + t, y + t, w - 2 * t, h - 2 * t


def braid(b, t=13):
    b = band(b, 2, INK); b = band(b, 1.5, WHITE)

    def d(L):
        rect(0, 0, L, t, INK); n = max(2, round(L / (t * .8))); p = L / n
        for i in range(-1, n + 1):
            for g in (0, 1):
                s = skia.Path(); up = (i + g) % 2 == 0; y0, y1 = (t * .2, t * .8) if up else (t * .8, t * .2)
                if not g and (i % 2): pass
                s.moveTo(i * p, y0); s.cubicTo((i + .45) * p, y0, (i + .55) * p, y1, (i + 1) * p, y1)
                C.drawPath(s, paint(INK, t * .40)); C.drawPath(s, paint([RED, BLUE, OCHRE, PINK][(i + 2 * g) % 4], t * .27)); C.drawPath(s, paint(WHITE, t * .09))
    b = along(b, t, d); b = band(b, 1.5, WHITE); return band(b, 2, INK)


def teeth(b, t=7, c=INK):
    def d(L):
        n = round(L / t); p = L / n
        for i in range(n):
            poly([(i * p, 0), ((i + 1) * p, 0), ((i + .5) * p, t)], c)
    b = band(b, 1.5, INK); rect(*b[:2], b[2], b[3], WHITE); b = along(b, t, d); return band(b, 1.5, INK)


def wave(b, t=13):
    def d(L):
        rect(0, 0, L, t, WHITE); n = round(L / (t * 1.5)); p = L / n
        for i in range(n):
            C.save(); C.translate(i * p, 0)
            s = skia.Path(); s.moveTo(0, t); s.cubicTo(p * .1, t * .2, p * .55, -t * .05, p * .82, t * .3); s.cubicTo(p * .95, t * .55, p * .6, t * .75, p * .55, t * .5)
            s.cubicTo(p * .5, t * .8, p * .8, t, p, t); s.close(); C.drawPath(s, paint(INK)); C.restore()
    b = band(b, 2, INK); b = along(b, t, d); return band(b, 2, INK)


def key(b, t=14, broken=False):
    """The Greek key, between two fillets."""
    def d(L):
        rect(0, 0, L, t, WHITE); n = round(L / (t * (1.5 if broken else 1.25))); p = L / n; u = t / 7
        for i in range(n):
            x = i * p; q = [(x, t - u), (x, u), (x + p * .78, u), (x + p * .78, t - 2.4 * u), (x + p * .36, t - 2.4 * u), (x + p * .36, t * .52)]
            poly(q, INK, u * 1.25, False)
            if not broken:
                poly([(x + p * .78, t - u), (x + p, t - u)], INK, u * 1.25, False); poly([(x, t - u), (x - p * .22, t - u)], INK, u * 1.25, False)
    b = band(b, 2, INK); b = band(b, 2, WHITE); b = along(b, t, d); b = band(b, 2, WHITE); return band(b, 2, INK)


def chevrons(b, t=12):
    """The cornice with its brackets seen."""
    def d(L):
        rect(0, 0, L, t, OCHRE); n = round(L / 15); p = L / n
        for i in range(n):
            rect(i * p + p * .2, t * .15, p * .5, t * .85, INK); rect(i * p + p * .28, t * .25, p * .34, t * .75, [PINK, WHITE][i % 2])
    b = band(b, 2, INK); b = along(b, t, d); return band(b, 2, INK)


def dots(b, t=6):
    def d(L):
        rect(0, 0, L, t, WHITE); n = round(L / (t * 2)); p = L / n
        for i in range(n):
            rect(i * p + p * .25, t * .2, p * .5, t * .8, INK)
    return along(band(b, 1.5, INK), t, d)


def garland(b, t=20):
    def d(L):
        rect(0, 0, L, t, WHITE); rr = random.Random(int(L))
        for i in range(int(L / 2.6)):
            x = i * 2.6; s = (x / 45) % 1; c = [OLIVE, "#59603a", OLIVE, BLUE][rr.randrange(4)]; a = rr.uniform(-.75, .75); y = t / 2 + rr.uniform(-.2, .2) * t
            poly([(x, y), (x + 4, y + 6 * a - 2), (x + 9 * math.cos(a), y + 8 * math.sin(a)), (x + 4, y + 6 * a + 2)], c)
        n = round(L / 45); p = L / n
        for i in range(n):
            disc((i + .5) * p, t / 2, t * .27, [RED, OCHRE, PINK][i % 3]); disc((i + .5) * p, t / 2, t * .27, INK, 1)
            poly([(i * p - 2, 1), (i * p + 5, t - 1)], RED, 2.4, False)
    b = band(b, 2, INK); b = along(b, t, d); return band(b, 2, INK)


# --- fields, in a rectangle (cm)
def clip(b):
    C.save(); C.clipRect(skia.Rect.MakeXYWH(*b), skia.ClipOp.kIntersect, True)


def leaves(b, nx, ny, kinds, t=.36):
    """Sprays crossing on a grid, each square between them a four-pointed star with its filling."""
    x, y, w, h = b; a, c = w / nx, h / ny; clip(b); i = 0
    for q in range(ny):
        for p in range(nx):
            filling(x + (p + .5) * a, y + (q + .5) * c, min(a, c) * .36, i := i + 1, kinds) if kinds else None
        i += nx % 2 == 0
    for q in range(ny + 1):
        for p in range(nx):
            spindle(x + p * a, y + q * c, x + (p + 1) * a, y + q * c, c * t)
    for q in range(ny):
        for p in range(nx + 1):
            spindle(x + p * a, y + q * c, x + p * a, y + (q + 1) * c, a * t)
    C.restore()


def circles(b, nx, ny, kinds, star=False, stagger=False):
    x, y, w, h = b; a, c = w / nx, h / ny; r = min(a, c) * .44; clip(b)
    for q in range(ny):
        for p in range(-1, nx + 1):
            X, Y, i = x + (p + .5 + (.5 if stagger and q % 2 else 0)) * a, y + (q + .5) * c, q * (nx + 1) + p + 1
            disc(X, Y, r, OLIVE, 3); disc(X, Y, r * .84, INK, 1.3)
            if star and i % 2:
                for m in range(16):
                    A = m * math.pi / 8; poly([(X + r * math.cos(A), Y + r * math.sin(A)), (X + r * 1.12 * math.cos(A + .2), Y + r * 1.12 * math.sin(A + .2))], RED, 1.4, False)
            filling(X, Y, r * .8, i, kinds)
            lozenge(X + a / 2, Y + c / 2, min(a, c) * .16, min(a, c) * .16, [RED, BLUE][i % 2], False) if not stagger else None
    C.restore()


def squares(b, nx, ny, kinds, ratio=.5):
    """Squares parted by lozenges, upright and lying by turns, small squares on the corner where they meet."""
    x, y, w, h = b; a, c = w / nx, h / ny; s = ratio / 2; clip(b)
    for q in range(ny):
        for p in range(nx):
            X, Y, i = x + (p + .5) * a, y + (q + .5) * c, q * nx + p + q % 2
            sq(X, Y, a * s, WHITE, c * s); sq(X, Y, a * s * .84, [CREAM, WHITE][i % 2], c * s * .84); filling(X, Y, min(a, c) * s * .95, i, kinds)
    for q in range(ny + 1):
        for p in range(nx + 1):
            X, Y = x + p * a, y + q * c
            lozenge(X, Y + c / 2, a * (.5 - s) * .8, c * .3, RED); lozenge(X + a / 2, Y, a * .3, c * (.5 - s) * .8, BLUE); lozenge(X, Y, a * .14, c * .14, OCHRE, False)
    C.restore()


def hexes(b, r=17):
    x, y, w, h = b; clip(b); dx, dy = r * 1.5, r * math.sqrt(3)
    for i in range(int(w / dx) + 2):
        for j in range(int(h / dy) + 2):
            X, Y = x + i * dx, y + j * dy + (dy / 2 if i % 2 else 0); H_ = lambda k: [(X + r * k * math.cos(m * math.pi / 3), Y + r * k * math.sin(m * math.pi / 3)) for m in range(6)]
            poly(H_(1), WHITE); poly(H_(.97), INK, 1.8); poly(H_(.72), [RED, BLUE, OCHRE][(i + 2 * j + i // 2) % 3], 2.6); disc(X, Y, 2.4, INK)
    C.restore()


def octagons(b, s=34):
    x, y, w, h = b; clip(b); k = s * .29
    for i in range(int(w / s) + 2):
        for j in range(int(h / s) + 2):
            X, Y = x + i * s, y + j * s; poly([(X, Y - k), (X + k, Y), (X, Y + k), (X - k, Y)], INK); poly([(X, Y - k * .5), (X + k * .5, Y), (X, Y + k * .5), (X - k * .5, Y)], CREAM)
            poly([(X + k, Y), (X + s - k, Y)], INK, 2, False); poly([(X, Y + k), (X, Y + s - k)], INK, 2, False)
    C.restore()


def scales(b, r=16):
    x, y, w, h = b; clip(b)
    for j in range(int(h / r) + 2, -1, -1):
        for i in range(-1, int(w / (2 * r)) + 2):
            X, Y = x + 2 * r * i + (r if j % 2 else 0), y + j * r
            disc(X, Y, r, [[RED, WHITE], [WHITE, BLUE], [OCHRE, WHITE], [WHITE, INK]][j % 4][(i + j // 2) % 2]); disc(X, Y, r, INK, 1.6); disc(X, Y, r * .45, INK, 1.2)
    C.restore()


def checks(b, s=4, cols=(INK, WHITE, RED, WHITE, OCHRE, WHITE)):
    x, y, w, h = b; clip(b)
    for i in range(int(w / s) + 1):
        for j in range(int(h / s) + 1):
            rect(x + i * s, y + j * s, s, s, cols[(i + 2 * j + (i * j) % 3) % len(cols)] if (i + j) % 2 else WHITE)
    C.restore()


def sea(b, things, turn=False):
    if turn:
        C.save(); C.translate(b[0] + b[2], b[1]); C.rotate(90); sea((0, 0, b[3], b[2]), things); C.restore(); return
    x, y, w, h = b; clip(b); rect(*b, WHITE); rr = random.Random(int(w * h))
    for _ in range(int(w * h / 900)):                    # the water: short broken strokes, as in the Fishing Cupids' baths
        X, Y, n = x + rr.random() * w, y + rr.random() * h, rr.randrange(5, 11)
        for m in range(n):
            rect(X + m * 2, Y + (m % 2), 2, 1.6, [BLUE, "#8b9895"][n % 2])
    for k, u, v, s, f, a in things:
        g = (BOATS if k < 0 else FISH)[-k - 1 if k < 0 else k]; clear = min(s, s * g.shape[0] / g.shape[1]) * .42
        C.save(); C.translate(x + u * w, y + v * h); C.rotate(a); C.drawOval(skia.Rect.MakeLTRB(-s * .46, -clear, s * .46, clear), paint(WHITE)); C.restore()
        figure(g, x + u * w, y + v * h, s, s, f, a)
    C.restore()


def shoal(n, w, h, boats=(), seed=1):
    rr = random.Random(seed); out, pts = [], [(u, v, s * .6) for _, u, v, s, *_ in boats]
    for _ in range(4000):
        s = rr.uniform(38, 62); u, v = rr.uniform(.04, .96), rr.uniform(.05, .95)
        if all(math.hypot((u - a) * w, (v - b) * h) > (s * .5 + c * .9) for a, b, c in pts):
            pts.append((u, v, s * .45)); out.append((rr.randrange(len(FISH)), u, v, s, rr.random() < .5, rr.uniform(-25, 25)))
        if len(out) >= n:
            break
    return list(boats) + out


def emblem(cx, cy, w, h, bd=True):
    """A central picture that no source at hand shows: its field left empty in its frame."""
    rect(cx - w / 2 - 5, cy - h / 2 - 5, w + 10, h + 10, WHITE); b = teeth((cx - w / 2 - 4, cy - h / 2 - 4, w + 8, h + 8), 4) if bd else band((cx - w / 2 - 3, cy - h / 2 - 3, w + 6, h + 6), 2, INK)
    rect(*b, "#cfc09c")


def chase(b, i, up=False):
    """The panels between the columns: beasts chasing each other."""
    x, y, w, h = b; rect(*b, WHITE); b = teeth(b, 4); x, y, w, h = b; C.save()
    if h > w:
        C.translate(x + w / 2, y + h / 2); C.rotate(90 if up else -90); w, h = h, w
    else:
        C.translate(x + w / 2, y + h / 2)
    rect(-w / 2, h / 2 - h * .12, w, h * .12, OLIVE)
    figure(BEASTS[i % 2], -w * .24, 0, w * .42, h * .92, True); figure(BEASTS[2 + i % 2], w * .24, 0, w * .42, h * .92, i % 2 == 0); C.restore()


def slabs(b, cols, sx=150, sy=75, seed=3, up=False):
    x, y, w, h = b; rr = random.Random(seed); clip(b); rect(*b, INK); L, M = (h, w) if up else (w, h); v = 0
    while v < M:
        t = sy * rr.uniform(.85, 1.15); u = -rr.random() * sx
        while u < L:
            l = sx * rr.uniform(.6, 1.2); q = (x + v, y + u, t - 1, l - 1) if up else (x + u, y + v, l - 1, t - 1); c = rr.choice(cols); rect(*q, c)
            C.save(); C.clipRect(skia.Rect.MakeXYWH(*q))
            for _ in range(5):                           # veins
                a, e = rr.uniform(-.2, 1) * q[2], rr.uniform(0, 1) * q[3]; s = skia.Path(); s.moveTo(q[0] + a, q[1] + e); s.cubicTo(q[0] + a + 30, q[1] + e + rr.uniform(-9, 9), q[0] + a + 60, q[1] + e + rr.uniform(-9, 9), q[0] + a + 110, q[1] + e + rr.uniform(-22, 22))
                p = paint(INK, rr.uniform(.8, 2.4)); p.setAlpha(34); C.drawPath(s, p)
            C.restore(); u += l
        v += t
    C.restore()


# --- the rooms: rectangle of each (cm) from the plan's room map
BOX = {}
for i, n in enumerate(NAMES, 1):
    m = MAP == i; ys, xs = np.where(m); cx, cy = m.sum(0), m.sum(1)
    X, Y = np.where(cx > cx.max() * .5)[0], np.where(cy > cy.max() * .5)[0]
    BOX[n] = (X[0] * S, Y[0] * S, (X[-1] + 1 - X[0]) * S, (Y[-1] + 1 - Y[0]) * S)
px = lambda x0, y0, x1, y1: (x0 * S, (y0 + 6) * S, (x1 - x0) * S, (y1 - y0) * S)      # read on maps/plan.png
ins = lambda b, d, e=None: (b[0] + d, b[1] + (e if e is not None else d), b[2] - 2 * d, b[3] - 2 * (e if e is not None else d))
fit = lambda b, s: (max(1, round(b[2] / s)), max(1, round(b[3] / s)))
MARBLE, LIME = ["#b9bcbc", "#cfc9bb", "#a9b0b4", "#d8cfbf"], ["#cdbf9f", "#c6b794", "#d4c8ab", "#bfb08d"]


def rows_(b, size, f, *a, **k):
    f(b, *fit(b, size), *a, **k)


def sea_piece(s):
    s = braid(s); sea(s, shoal(15, s[3], s[2], [(-1, .46, .5, 190, False, 0)], 4), True)


def build():
    C.clear(skia.Color(*bytes.fromhex(CREAM[1:])))
    # the portico (no. 349): honeycomb in a braid; the east part repaved late, octagons and squares in a plain fillet
    x0, y0, w, h = BOX["1"]; x1, y1 = x0 + w, y0 + h; cx0, cy0, cw, ch = px(312, 238, 575, 602)   # round the colonnade
    inner = (cx0, cy0, cw, ch); outer = ins(BOX["1"], 34); g = braid(outer); hexes(g); cut = (cx0 - 22, cy0 - 22, cw + 44, ch + 44)
    late = px(0, 530, 345, 700)
    for q in (late, px(560, 585, 700, 700), px(300, 598, 700, 700)):
        C.save(); C.clipRect(skia.Rect.MakeXYWH(*q)); rect(*outer, CREAM); octagons(band(ins(outer, 4), 3, INK)); C.restore()
    rect(*cut, WHITE); braid(cut); rect(*inner, CREAM)
    # before room 33's great bay (no. 374a): scrolls of acanthus in a bracketed cornice; its beasts are not shown
    b = px(281, 412, 321, 524); rect(*b, WHITE); b = key(chevrons(b), 9); rect(*b, WHITE); x, y, w, h = b; n = 5
    for i in range(n):
        for s in (-1, 1):
            X, Y, r = x + w / 2 + s * w * .23, y + (i + .5) * h / n, min(w * .2, h / n * .42); q = skia.Path()
            for m in range(60):
                a = m / 59 * 4.6 * math.pi * s * (1 if i % 2 else -1) + (0 if s > 0 else math.pi); R = r * (1 - m / 66); (q.lineTo if m else q.moveTo)(X + R * math.cos(a), Y + R * math.sin(a))
                if m % 3 == 0 and m < 45:
                    poly([(X + R * math.cos(a), Y + R * math.sin(a)), (X + (R + 8) * math.cos(a + .2), Y + (R + 8) * math.sin(a + .2)), (X + (R + 2) * math.cos(a + .34), Y + (R + 2) * math.sin(a + .34))], OLIVE)
            C.drawPath(q, paint(INK, 3.6)); C.drawPath(q, paint(OLIVE, 2.2)); rosette(X, Y, r * .3, i * 2 + (s > 0))
    # 2 (no. 350): starred medallions and round ones with birds; Europa in the middle (empty); white scrolls outside
    b = ins(BOX["2"], 46); rect(*b, WHITE); b = chevrons(b); rect(*b, WHITE); circles(b, 6, 6, ["bird", "ros", "ros"], star=True); emblem(b[0] + b[2] / 2, b[1] + b[3] / 2, 108, 120)
    # 3 (351), 4 (352), 5 (353), 6 (354)
    b = braid(ins(BOX["3"], 14)); rect(*b, WHITE); leaves(b, 2, 4, ["bird"])
    b = teeth(braid(teeth(ins(BOX["4"], 14))), 5); rect(*b, WHITE); circles(b, 3, 3, ["bird"])
    b = teeth(teeth(ins(BOX["5"], 22), 9), 5); rect(*b, WHITE); leaves(b, 3, 3, ["ros"])
    b = teeth(ins(BOX["6"], 20)); rect(*b, WHITE); squares(b, 2, 5, ["ros"])
    # 7 (355): squares and lozenges round; the sea within the columns, six panels of beasts between them
    b = dots(ins(BOX["7"], 10)); rect(*b, WHITE); rows_(b, 62, squares, ["ros"])
    q = px(639, 284, 720, 367); rect(*q, WHITE); band(q, 3, INK); s = px(655, 300, 718, 352); s = (s[0], s[1], x_end(BOX["7"]) - 8 - s[0], s[3])
    for i, p in enumerate([px(652, 287, 680, 297), px(692, 287, 714, 297), px(652, 355, 680, 365), px(692, 355, 714, 365), px(642, 298, 651, 321), px(642, 331, 651, 354)]):
        chase(p, i)
    sea_piece(s)
    # 8 (356): panels under arches of laurel, in scales; 9 (357): two stars of eight lozenges
    b = braid(ins(BOX["8"], 14)); rect(*b, WHITE); x, y, w, h = b; a, c = w / 3, h / 5; clip(b)
    for j in range(5, -1, -1):
        for i in range(-1, 4):
            X, Y = x + (i + .5 + (.5 if j % 2 else 0)) * a, y + (j + .62) * c; q = skia.Path(); q.moveTo(X - a * .5, Y + c * .5); q.cubicTo(X - a * .52, Y - c * .9, X + a * .52, Y - c * .9, X + a * .5, Y + c * .5)
            C.drawPath(q, paint(WHITE)); C.drawPath(q, paint(OLIVE, 6)); C.drawPath(q, paint(INK, 1.4)); sq(X, Y + c * .04, a * .28, CREAM, c * .28); rosette(X, Y + c * .04, c * .2, i + j * 3 + 3)
    C.restore()
    b = teeth(ins(BOX["9"], 18)); rect(*b, WHITE); x, y, w, h = b; clip(b); r = w * .27
    for j in range(2):
        X, Y = x + w / 2, y + h * (.26 + .48 * j)
        for i in range(8):
            a = i * math.pi / 4; e = math.pi / 8; R = r / (2 * math.cos(e)); A, B, T = [(X + q * math.cos(a + d), Y + q * math.sin(a + d)) for q, d in ((R, -e), (R, e), (r, 0))]
            poly([(X, Y), A, T, B], [RED, OCHRE, BLUE, PINK][i % 4]); poly([(X, Y), A, T, B], INK, 1.5); m = a + e; X2, Y2 = X + r * 1.28 * math.cos(m), Y + r * 1.28 * math.sin(m)
            C.save(); C.translate(X2, Y2); C.rotate(math.degrees(m)); sq(0, 0, r * .3, WHITE); rosette(0, 0, r * .2, i); C.restore()
    C.restore()
    # 12: large paving stones; 14 (358): marble slabs. 10, 11, 13, 15, 16 not described: white, a plain fillet. 20: mortar
    slabs(px(502, 44, 627, 196), LIME, 190, 95); slabs(px(372, 46, 425, 101), MARBLE, 90, 45, 8, True)
    for n in ("10", "11", "15", "16"):
        band(ins(BOX[n], 22), 4, INK)
    band(ins(px(431, 46, 500, 101), 18), 4, INK)
    b = BOX["20"]; b = ins(b, -10); rect(*b, "#c3a78c"); rr = random.Random(2)
    for _ in range(900):
        rect(b[0] + rr.random() * b[2], b[1] + rr.random() * b[3], 2, 2, rr.choice([RED, WHITE, INK, OCHRE]))
    # 17 (359): galleys on a sea full of fish; between the columns beasts; ten birds framed in vine along the wall
    global TURN
    TURN = 0; b = key(ins(BOX["17"], 8), 11); rect(*b, WHITE); x, y, w, h = b; hs = h * .42; a = w / 12; t = min(a, h * .3)
    for i in range(12):
        X, Y = x + (i + .5) * a, y + t / 2 + 2; r = t * .44; rect(X - r, Y - r, 2 * r, 2 * r, OLIVE, 2.4); rect(X - r + 4, Y - r + 4, 2 * r - 8, 2 * r - 8, INK, 1); filling(X, Y, r * .78, i, ["ros"] if i in (0, 11) else ["bird"])
    for i, (p, q) in enumerate([(362, 373), (385, 396), (408, 420)]):
        e = px(p - 2, 162, q + 2, 172); chase((e[0], y + t + 6, e[2], h - hs - t - 10), i)
    q = (x, y + h - hs, w, hs); rect(*q, INK, 2); sea(q, shoal(16, w, hs, [(-1, .27, .5, 150, False, 0), (-2, .72, .5, 150, True, 0)], 9))
    TURN = 90
    # 18, 19 (360-361) and the three rooms on atrium 21 (363-365): white, a Greek key, a small head in the middle (empty)
    for n, e in (("18", (48, 48)), ("19", (60, 68)), ("23", (44, 44)), ("24", (45, 45)), ("25", (45, 45))):
        b = ins(BOX[n], 16); rect(*b, WHITE); b = key(b); emblem(b[0] + b[2] / 2, b[1] + b[3] / 2, *e, bd=n == "19")
    # 22 (366): squares on their corner in squares, long hexagons between
    b = band(ins(band(ins(BOX["22"], 22), 5, INK), 6), 1.5, INK); rect(*b, WHITE); x, y, w, h = b; a, c = w / 2, h / 3; clip(b)
    for j in range(3):
        for i in range(2):
            X, Y, r = x + (i + .5) * a, y + (j + .5) * c, min(a, c) * .27; sq(X, Y, r, CREAM); poly([(X - r, Y), (X, Y - r), (X + r, Y), (X, Y + r)], OCHRE); poly([(X - r, Y), (X, Y - r), (X + r, Y), (X, Y + r)], INK, 1.5); sq(X, Y, r * .36, WHITE)
            for p in (-1, 1):
                for q in (-1, 1):
                    poly([(X + p * r, Y + q * r), (X + p * a / 2, Y + q * c / 2)], INK, 1.6, False)
    C.restore()
    # 21 (362): 56 medallions framed in light sprays, beasts and birds, on two rows round three sides; running waves
    x, y, w, h = BOX["21"]; b = wave((x + 4, y + 4, w - 8, h - 8), 13); rect(*b, WHITE); x, y, w, h = b
    p0 = px(184, 46, 306, 113); L, R, B = p0[0] - x, x + w - p0[0] - p0[2], y + h - p0[1] - p0[3]; a = 2
    leaves((x, y, L, h - B), 2, 5, ["beast", "bird"]); leaves((x + w - R, y, R, h - B), max(1, round(R / (L / 2))), 5, ["bird", "beast"]); leaves((x, y + h - B, w, B), max(8, round(w / (B / 2))), 2, ["beast", "bird", "beast"])
    q = (p0[0], y, p0[2], p0[1] + p0[3] - y); rect(*q, WHITE); wave(q, 9)
    for i, p in enumerate([px(214, 98, 237, 108), px(250, 98, 273, 108), px(202, 52, 212, 90), px(277, 52, 287, 90)]):
        chase(p, i)
    # 26 (368) with Ceres, 27 (369) with Selene and Endymion (both empty), 28 (371), 29 (372)
    b = braid(ins(BOX["26"], 14)); rect(*b, WHITE); leaves(b, 5, 4, ["beast", "bird"]); emblem(b[0] + b[2] * .6, b[1] + b[3] / 2, 65, 65)
    b = teeth(braid(dots(ins(BOX["27"], 16)))); rect(*b, WHITE); circles(b, 6, 6, ["ros"], star=True); emblem(b[0] + b[2] / 2, b[1] + b[3] / 2, 95, 95)
    b = braid(ins(BOX["28"], 26)); rect(*b, WHITE); leaves(b, 9, 5, ["bird", "ros"])
    b = braid(ins(BOX["29"], 18)); rect(*b, WHITE); rows_(b, 46, squares, ["ros"], ratio=.42)
    # 30 (370): squares in quatrefoils round; beasts between the columns; ten small pictures in the court
    b = braid(ins(BOX["30"], 10)); rect(*b, WHITE); rows_(b, 56, squares, ["ros"], ratio=.56)
    q = px(83, 238, 138, 366); q = (BOX["30"][0], q[1], q[0] + q[2] - BOX["30"][0], q[3]); rect(*q, WHITE); band(q, 3, INK)
    for i, p in enumerate([px(125, 249, 135, 277), px(125, 288, 135, 317), px(125, 328, 135, 354), px(90, 239, 120, 247), px(90, 357, 120, 365)]):
        chase(p, i, True)
    q = px(84, 250, 122, 354); q = (BOX["30"][0], q[1], q[0] + q[2] - BOX["30"][0], q[3]); b = dots(braid(q, 10)); rect(*b, WHITE); leaves(b, 2, 6, []); x, y, w, h = b
    for j in range(6):
        for i in range(2):
            X, Y = x + (i + .5) * w / 2, y + (j + .5) * h / 6; sq(X, Y, w * .13, WHITE, h * .05); filling(X, Y, h * .05, i + 2 * j, ["bird", "ros", "beast"])
    # 31 (373): the middle lost; frieze of small pictures round it, eight umbrella rosettes, a ribboned garland
    b = garland(braid(ins(BOX["31"], 24), 9), 17); rect(*b, WHITE); x, y, w, h = b; e = w * .15
    for j in range(4):
        for X in (x + e * .5, x + w - e * .5):
            umbrella(X, y + (j + .5) * h / 4, min(e, h / 4) * .44, 16, j)
    q = (x + e, y, w - 2 * e, h); rect(*q, INK, 1.5); x, y, w, h = ins(q, 6); f = min(w, h) * .2
    for i in range(3):
        for X, Y in ((x + f + (i + .5) * (w - 2 * f) / 3, y + f / 2), (x + f + (i + .5) * (w - 2 * f) / 3, y + h - f / 2), (x + f / 2, y + f + (i + .5) * (h - 2 * f) / 3), (x + w - f / 2, y + f + (i + .5) * (h - 2 * f) / 3)):
            sq(X, Y, f * .42, CREAM, f * .34); filling(X, Y, f * .33, i + int(X), ["bird", "ros"])
    for X in (x + f / 2, x + w - f / 2):
        for Y in (y + f / 2, y + h - f / 2):
            rosette(X, Y, f * .4, 4)
    q = key((x + f, y + f, w - 2 * f, h - 2 * f), 8); rect(*q, "#cfc09c")
    # 32 (377), 35 (378): round medallions; 38 (380): scales in a lozenge frame; 36, 37, 39 (379): white
    b = key(ins(BOX["32"], 14), 9); rect(*b, WHITE); circles(b, 4, 6, ["ros"])
    b = key(ins(BOX["35"], 12), 9, True); rect(*b, WHITE); circles(b, 4, 4, ["ros"], star=True)
    b = ins(BOX["38"], 8); rect(*b, WHITE); b = dots(b, 4); b = band(b, 7, WHITE); x, y, w, h = b
    b = along(b, 14, lambda L: [lozenge((i + .5) * L / round(L / 34), 7, 15, 6, [RED, BLUE, OCHRE][i % 3]) for i in range(round(L / 34))]); b = band(b, 2, INK); rect(*b, WHITE); scales(b)
    # 33 (376): eight-ribbed umbrella rosettes round the great panel, in a three-strand braid; its side near the doors
    # white; 375: rosettes on the side thresholds
    x, y, w, h = BOX["33"]; x2 = 252 * S; b = braid((x + 6, y + 6, x2 - x - 6, h - 12), 12); rect(*b, WHITE); x, y, w, h = b; n, m = fit(b, 62); a, c = w / n, h / m; clip(b)
    for j in range(m + 1):
        for i in range(n + 1):
            lozenge(x + i * a, y + j * c, a * .15, c * .15, [RED, OLIVE][(i + j) % 2], False)
            poly([(x + i * a, y + j * c), (x + (i + 1) * a, y + (j + 1) * c)], OLIVE, 1.5, False); poly([(x + i * a, y + j * c), (x + (i + 1) * a, y + (j - 1) * c)], OLIVE, 1.5, False)
    for j in range(m):
        for i in range(n):
            umbrella(x + (i + .5) * a, y + (j + .5) * c, min(a, c) * .39, 8, i + j)
    C.restore()


x_end = lambda b: b[0] + b[2]
build()
# Doorways: a sill of marble, as the pink one Gauckler saw between 3 and 5; a rosette where he names one (atrium 21's)
im = cv2.cvtColor(np.array(surf.makeImageSnapshot().convert(colorType=skia.kRGBA_8888_ColorType)), cv2.COLOR_RGBA2RGB).copy()
at, up, right = RM["at_px"], RM["up"], RM["right"]
to = lambda e, n: ((at[0] + (e * right[0] + n * right[1]) * PPM - RM["x0"]) * S, (at[1] - (e * up[0] + n * up[1]) * PPM - RM["y0"]) * S)
for d in P["doorways"]:
    (e, n), (ae, an), (ie, in_), w, t = d["c"], d["along"], d["in"], d["w"] / 2, d["t"] / 2 + .04
    q = np.int32([to(e + ae * w * i + ie * t * j, n + an * w * i + in_ * t * j) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    cv2.fillPoly(im, [q], (203, 188, 172)); cv2.polylines(im, [q], True, (120, 110, 100), 2)
# each stone a little off its neighbours; a faint wear over metres
g = np.random.default_rng(3); v = im.astype(np.float32)
v *= 1 + g.normal(0, .045, (H, W, 1)).astype(np.float32); v += g.normal(0, 2.2, (H, W, 3)).astype(np.float32)
n = cv2.resize(g.normal(0, 1, (H // 130, W // 130)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC); v *= 1 + .008 * n[..., None]
cv2.imwrite(str(OUT / "floors.jpg"), cv2.cvtColor(np.uint8(np.clip(v, 0, 255)), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 84])
print("floors", W, H)
# where there are no tesserae (paving stones, marble, mortar, sills), and where the picture lies: corners in metres (e, n)
stone = np.full((H, W), 255, np.uint8)
for b in (px(502, 44, 627, 196), px(372, 46, 425, 101), ins(BOX["20"], -10)):
    stone[int(b[1]):int(b[1] + b[3]), int(b[0]):int(b[0] + b[2])] = 0
stone[(im == (203, 188, 172)).all(2) | (im == (120, 110, 100)).all(2)] = 0
cv2.imwrite(str(OUT / "floors_stone.png"), cv2.resize(stone, (W // 4, H // 4), interpolation=cv2.INTER_NEAREST))


def en(x, y):                                            # raster px of the plan → metres
    a, b = (x + RM["x0"] - at[0]) / PPM, (at[1] - y - RM["y0"]) / PPM
    return [round(a * right[0] + b * up[0], 3), round(a * right[1] + b * up[1], 3)]


(OUT / "floors.json").write_text(json.dumps({"size": [W, H], "corners": [en(0, 0), en(WP, 0), en(0, HP)], "hunt": {"at": en(261.2, 477), "size": [2.3, 1.1]}}))


# --- the two pavements seen whole in photographs, set square
def line(p, q):
    return np.cross((*p, 1), (*q, 1))


def meet(a, b):
    x = np.cross(a, b); return x[:2] / x[2]


def stretch(a):
    """The ground brought to the cream of the other floors."""
    f = a.astype(np.float32); g = np.percentile(f.reshape(-1, 3), 88, axis=0); return np.clip(f / g * np.float32([228, 219, 198]), 0, 255)


# Room 21 (no. 362), the farm: its inner field from Hind's photograph (lines read on the edge of the dark fillet); the
# lower corners, out of that picture, from Ben Yaghlene's, laid on it by matching points. The braid round it redrawn.
k = RUR.shape[1] / 2212; T, L_, R_, B_ = line((371, 308), (1988, 248)), line((371, 308), (32, 913)), line((1988, 248), (2175, 550)), line((0, 1358), (2212, 1314))
Q = 4; FW, FH, BW = 371 * Q, 291 * Q, 17; IW, IH = FW - 2 * BW * Q, FH - 2 * BW * Q
src = np.float32([meet(T, L_), meet(T, R_), meet(B_, R_), meet(B_, L_)]) * k
Hm = cv2.getPerspectiveTransform(src, np.float32([(0, 0), (IW, 0), (IW, IH), (0, IH)]))
A = cv2.warpPerspective(RUR, Hm, (IW, IH), flags=cv2.INTER_AREA); hA = cv2.warpPerspective(np.full(RUR.shape[:2], 255, np.uint8), Hm, (IW, IH)) > 250
R2 = photo("room21_rural2.jpg"); sift, eq = cv2.SIFT_create(9000, contrastThreshold=.02), cv2.createCLAHE(3, (8, 8)); grey = lambda a: eq.apply(cv2.GaussianBlur(cv2.cvtColor(a, cv2.COLOR_RGB2GRAY), (0, 0), 1.6))
# the second photograph set roughly square first (its corners by eye), so that the two can be compared
e = R2.shape[1] / 1900; T2, L2, R2_, B2 = line((255, 22), (1447, 35)), line((255, 22), (0, 178)), line((1447, 35), (1885, 515)), line((900, 518), (1885, 515))
H0 = cv2.getPerspectiveTransform(np.float32([meet(T2, L2), meet(T2, R2_), meet(B2, R2_), meet(B2, L2)]) * e, np.float32([(0, 0), (IW, 0), (IW, IH), (0, IH)]))
B0 = cv2.warpPerspective(R2, H0, (IW, IH)); ka_, da = sift.detectAndCompute(grey(A), np.uint8(hA) * 255); kb_, db = sift.detectAndCompute(grey(B0), None)
good = [m for m, n in cv2.BFMatcher().knnMatch(db, da, k=2) if m.distance < .82 * n.distance and math.dist(kb_[m.queryIdx].pt, ka_[m.trainIdx].pt) < 160]
M2, ok = cv2.findHomography(np.float32([kb_[m.queryIdx].pt for m in good]), np.float32([ka_[m.trainIdx].pt for m in good]), cv2.USAC_MAGSAC, 6, maxIters=50000)
print("rural: points matched", int(ok.sum()), "of", len(good)); assert ok.sum() > 60
Hb = M2 @ H0; B1 = cv2.warpPerspective(R2, Hb, (IW, IH), flags=cv2.INTER_AREA); hB = cv2.warpPerspective(np.full(R2.shape[:2], 255, np.uint8), Hb, (IW, IH)) > 250
hA = cv2.erode(np.uint8(hA), np.ones((9, 9)), borderValue=1) > 0; hB = cv2.erode(np.uint8(hB), np.ones((9, 9)), borderValue=1) > 0
f = B1.astype(np.float32); lo = lambda a, m: cv2.GaussianBlur(a * m[..., None], (0, 0), 45) / np.maximum(cv2.GaussianBlur(np.float32(m), (0, 0), 45), 1e-3)[..., None]
both = np.float32(hA & hB); gain = lo(A.astype(np.float32), both) / np.maximum(lo(f, both), 8); far = cv2.GaussianBlur(both, (0, 0), 45) < .02
mid = np.median(gain[~far].reshape(-1, 3), 0); gain[far] = mid; gain = mid * np.clip((gain / mid).mean(2, keepdims=True), .75, 1.2); f = np.clip(f * gain, 0, 255)
wA = cv2.GaussianBlur(np.float32(cv2.erode(np.uint8(hA), np.ones((25, 25)), borderValue=1)), (0, 0), 6)[..., None] * hA[..., None]; wA[hA & ~hB] = 1
out = A * wA + f * (1 - wA); miss = ~(hA | hB); print("rural: not in either photograph", round(miss.mean() * 100, 1), "%")
out = stretch(out); out[miss] = (214, 203, 178)          # white ground, plain
surf = skia.Surface(FW, FH); C = surf.getCanvas(); C.clear(skia.ColorWHITE); C.scale(Q, Q); braid((0, 0, 371, 291), 10)
im = np.array(surf.makeImageSnapshot().convert(colorType=skia.kRGBA_8888_ColorType))[..., :3].copy(); yy, xx = np.mgrid[0:FH, 0:FW] // Q
im = im * (1 + .05 * g.normal(0, 1, (292, 372)))[yy, xx][..., None]; im[(np.mgrid[0:FH, 0:FW] % Q == 0).any(0)] *= .86
im[BW * Q:BW * Q + IH, BW * Q:BW * Q + IW] = out
cv2.imwrite(str(OUT / "rural.jpg"), cv2.cvtColor(np.uint8(np.clip(im, 0, 255)), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 86])

# Room 7 (no. 355), the sea: the piece drawn in build(), alone, finer and only to the wall's face, for the bottom of the basin (laberii_plan.py: POOL)
s = px(655, 300, 717, 352); FW, FH = round(s[2] * Q), round(s[3] * Q); surf = skia.Surface(FW, FH); C = surf.getCanvas(); C.scale(Q, Q); C.translate(-s[0], -s[1]); sea_piece(s)
im = np.array(surf.makeImageSnapshot().convert(colorType=skia.kRGBA_8888_ColorType))[..., :3].copy(); yy, xx = np.mgrid[0:FH, 0:FW] // Q
im = im * (1 + .05 * g.normal(0, 1, (FH // Q + 1, FW // Q + 1)))[yy, xx][..., None]; im[(np.mgrid[0:FH, 0:FW] % Q == 0).any(0)] *= .86
cv2.imwrite(str(OUT / "sea.jpg"), cv2.cvtColor(np.uint8(np.clip(im, 0, 255)), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 86])

# Room 33's great bay (no. 375): the hunt, 2.30 x 1.10 m, in its festoons
SITE = photo("room33_site.jpg"); z = 2193 / 1800
src = np.float32([(283, 66), (1474, 48), (1672, 392), (118, 411)]) * z + np.float32([939, 2035])
a = cv2.warpPerspective(SITE, cv2.getPerspectiveTransform(src, np.float32([(0, 0), (1380, 0), (1380, 660), (0, 660)])), (1380, 660), flags=cv2.INTER_CUBIC)
cv2.imwrite(str(OUT / "hunt.jpg"), cv2.cvtColor(np.uint8(stretch(a)), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 86])
