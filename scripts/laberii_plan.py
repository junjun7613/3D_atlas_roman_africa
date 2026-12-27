"""Walls and columns of the House of the Laberii at Uthina, traced from Gauckler's plan (1896, fig. 1, p. 185; public
domain scan raw/sites/uthina/scans/hathi_p185.png), for the 3D model (scripts/blender/laberii_house.py).

Walls: the plan's solid black, opened with a 5-px square (drops lettering and thin lines), and from a 3-px opening
the long thin pieces (partitions and apses drawn in outline). Columns and piers: compact round or square blobs of
7–20 px. The south colonnade of the court is drawn with three columns only (its east part lies in the hatched
area, later alterations): the missing three are added on the spacing of the north row, marked as conjecture.
Read by hand: the two columns of room 21 drawn as open circles and the three small piers of room 38 (too small for
the blob rule); which columns stand together (the court's colonnade; the small colonnaded courts of rooms 21, 33 and
7; the rows of rooms 17, 30 and 38; the rest single piers, most of them on a wall's line or at a doorway); the roofs'
areas: the four wings round the court's portico, flat, the rooms of the small courts left out (they get a lower roof
round their open middle, at the column line). The roofs are conjecture.
Positions in metres east and north of the plan point placed on the site (build_sites.py, overlay "laberii": west at
the top of the plan, 16.16 px to the metre from the west side's 40.50 m).

Doorways (gaps in the wall lines, see "Doorways" below) get walling above the door height in the model.
Writes scripts/data/laberii_plan.json.
Run: uv run --with numpy --with pillow --with scipy --with shapely python scripts/laberii_plan.py
Rooms 7, 17 and 30 are open to the sky in their middle (OPEN, OPENABLE below). Another choice, to be looked at beside the
model: --open 30 (or --open none) --out FILE; laberii_house.py --plan FILE --out GLB makes the model of it.
"""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from shapely.geometry import MultiPolygon, box
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
_a = argparse.ArgumentParser()
OPEN = "7,17,30"   # taken into the model on 2026-12-28: 30 as recorded, 7 and 17 as inferred (knowledge.json, roof-…-open)
_a.add_argument("--open", default=OPEN, help="rooms of OPENABLE, as 7,17,30, or none")
_a.add_argument("--out", type=Path, default=ROOT / "scripts" / "data" / "laberii_plan.json")
ARGS = _a.parse_args()
OPENED = [k for k in ARGS.open.split(",") if k and k != "none"]
if ARGS.open != OPEN and ARGS.out.resolve() == (ROOT / "scripts" / "data" / "laberii_plan.json").resolve():
    raise SystemExit("another --open is a proposal: give it an --out of its own")
PLACE = {"at_px": [776.4, 897.5], "lonlat": [10.1721111, 36.6089025], "up_bearing": 287.2, "px_per_m": 16.16}
X0, Y0, X1, Y1 = 280, 470, 1045, 1145          # the plan on the page (its legend line below left out)

im = np.asarray(Image.open(ROOT / "raw" / "sites" / "uthina" / "scans" / "hathi_p185.png").convert("L")).astype(float)
D = im[Y0:Y1, X0:X1] < 110
o5 = ndi.binary_opening(D, structure=np.ones((5, 5)))
o3 = ndi.binary_opening(D, structure=np.ones((3, 3)))

cols, wall = [], np.zeros_like(D)
lab, _ = ndi.label(o5)
for i, sl in enumerate(ndi.find_objects(lab), 1):
    h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
    a = (lab[sl] == i).sum()
    if max(h, w) <= 20 and min(h, w) >= 7 and a / (h * w) > 0.55:
        cy, cx = ndi.center_of_mass(lab == i)
        cols.append([cx + X0, cy + Y0, math.sqrt(a) / PLACE["px_per_m"]])
    elif max(h, w) > 20:
        wall |= lab == i
lab3, _ = ndi.label(o3)
for i, sl in enumerate(ndi.find_objects(lab3), 1):
    h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
    if max(h, w) >= 40 and (lab3[sl] == i).sum() > max(h, w) * 3:
        wall |= lab3 == i

# Columns the rule misses (page px, centre of the ink): room 21's open circles, room 38's piers (smaller).
for x, y, s in [(486.0, 547.6, 0.6), (561.0, 547.0, 0.6), (479.0, 1087.5, 0.4), (499.3, 1087.8, 0.4), (519.6, 1088.0, 0.4)]:
    cols.append([x, y, s])

# The court's colonnade: the north row (plan's right... the row at the plan's top, y ≈ 724) sets the spacing; the
# south row (y ≈ 1065) is completed where the plan has no column.
row = lambda y: sorted(c for c in cols if abs(c[1] - y) < 8 and 590 < c[0] < 860)
top, bottom = row(724), row(1065)
conj = []
for c in top:
    if not any(abs(b[0] - c[0]) < 12 for b in bottom):
        conj.append([c[0], bottom[0][1], c[2]])


# Doorways: gaps of up to 4.5 m in a wall line, with the wall going on along the same line at both ends and floor
# on both sides; across the wall's thickness (5–16 px). They get walling above the door height (lintels), so that a
# doorway is not open up to the roof. The piers stand in the wall lines.
PIERS = [(c[0], c[1]) for c in cols if not (590 < c[0] < 860 and 700 < c[1] < 1090)
         and not any(b[0] <= c[0] <= b[2] and b[1] <= c[1] <= b[3] for b in [(470, 535, 575, 590), (430, 885, 530, 1008),
                     (918, 760, 972, 842), (625, 632, 715, 652), (360, 710, 420, 842), (470, 1080, 530, 1096)])]
WM = wall.copy()
_yy, _xx = np.mgrid[0:WM.shape[0], 0:WM.shape[1]]
for x, y in PIERS:
    WM |= (_xx - (x - X0)) ** 2 + (_yy - (y - Y0)) ** 2 <= 36


def bridges(M, K, horiz, run=10):
    A = M if horiz else M.T
    out = np.zeros_like(A)
    for y in range(A.shape[0]):
        row = A[y]
        r = np.flatnonzero(np.diff(np.r_[1, row.astype(np.int8), 1]))
        for a, b in zip(r[::2], r[1::2]):
            if a >= run and b + run <= len(row) and b - a <= K and row[a - run:a].all() and row[b:b + run].all():
                out[y, a:b] = True
    return out if horiz else out.T


def is_door(M, sl, comp, horiz):
    y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
    H, W = M.shape
    thick, length = (y1 - y0, x1 - x0) if horiz else (x1 - x0, y1 - y0)
    if not (5 <= thick <= 16 and length >= 8 and comp.sum() / length >= 5):
        return False
    if horiz:
        sides = [M[max(0, y0 - 5), x0:x1].mean(), M[min(H - 1, y1 + 4), x0:x1].mean()]
    else:
        sides = [M[y0:y1, max(0, x0 - 5)].mean(), M[y0:y1, min(W - 1, x1 + 4)].mean()]
    return max(sides) < 0.55


doors = np.zeros_like(WM)
for horiz in (True, False):
    lab, _ = ndi.label(bridges(WM, 72, horiz))
    for i, sl in enumerate(ndi.find_objects(lab), 1):
        if is_door(WM, sl, lab[sl] == i, horiz):
            doors[sl] |= lab[sl] == i
if "17" in OPENED:   # no wall crosses room 17 on the plan: the rule above took the space between two walls' ends for a doorway
    doors[626 - Y0:667 - Y0, 612 - X0:726 - X0] = False


# The outer wall at the plan's foot west of the portico (rooms 36–40) is drawn broken (ragged ink with gaps): its
# gaps of up to 4 m bridged along the wall, as conjecture.
band = np.zeros_like(WM)
band[1108 - Y0:1142 - Y0, 352 - X0:575 - X0] = True
foot = ndi.binary_closing(np.pad(WM & band, 40), structure=np.ones((1, 64)))[40:-40, 40:-40] & band & ~WM


def runs(mask):
    """The mask as a union of row runs (pixel boxes), simplified."""
    boxes = []
    for y in range(mask.shape[0]):
        r = np.flatnonzero(np.diff(np.r_[0, mask[y].astype(np.int8), 0]))
        for a, b in zip(r[::2], r[1::2]):
            boxes.append(box(a + X0, y + Y0, b + X0, y + 1 + Y0))
    return unary_union(boxes).simplify(1.4)


th = math.radians(PLACE["up_bearing"])
UP, RIGHT = (math.sin(th), math.cos(th)), (math.sin(th + math.pi / 2), math.cos(th + math.pi / 2))


def en(x, y):
    dx, dy = (x - PLACE["at_px"][0]) / PLACE["px_per_m"], (PLACE["at_px"][1] - y) / PLACE["px_per_m"]
    return [round(dx * RIGHT[0] + dy * UP[0], 3), round(dx * RIGHT[1] + dy * UP[1], 3)]


def polys(g):
    out = []
    for p in (g.geoms if isinstance(g, MultiPolygon) else [g]):
        if p.area < 30:          # px²: specks
            continue
        out.append([[en(x, y) for x, y in p.exterior.coords[:-1]]] + [[en(x, y) for x, y in r.coords[:-1]] for r in p.interiors])
    return out


walls = runs(wall)
# The house's outline (the floor): the hull of the walls within the outer west wall (the apse outside it left out).
floor = unary_union([walls.intersection(box(350, Y0, X1, Y1)).convex_hull, box(546, 481, 609, 520)]).buffer(-0.4, join_style=2)   # 2.5 cm inside the outer walls' faces

# The court, the colonnade and the portico, in plan pixels read off the scan: the colonnade from the column centres,
# the portico's back walls from the wall lines round it, the basin (47) from its outline.
cx = [c[0] for c in cols if 590 < c[0] < 860 and 700 < c[1] < 1090]
colon = [min(cx), top[0][1], max(cx), bottom[0][1]]
portico = [566, 686, 879, 1104]
basin = [733, 853, 760, 891]
rect = lambda r: [en(r[0], r[1]), en(r[2], r[1]), en(r[2], r[3]), en(r[0], r[3])]
# Page px, read off the plan. Wings: between the outer walls and the portico's back walls. Small courts: the room
# (its walls) and the box its columns stand in. Rows: the box of each row of columns.
WINGS = [[356, 518, 1003, 686], [356, 686, 566, 1135], [879, 686, 1003, 1135], [545, 482, 612, 518]]   # the last: room 46
# The outer wall east of the court's portico (the plan's foot): drawn as a thin double line only (not preserved, or
# its footing alone), between the solid walls on either side; the house opened to the street by its door alone
# (Gauckler p. 185). Built on that line, as conjecture.
WALL_CONJ = [[560, 1104, 848, 1104, 848, 1112, 560, 1112],
             [358, 1123, 402, 1123, 402, 1132, 358, 1132],   # the foot of room 40, drawn open
             # Room 46, out from the north-west wall: its walls drawn in outline, hatched in part (the legend: « les
             # hachures indiquent les remaniements », later alterations), not solid black as all the others; on
             # those lines, 0.5 m thick, into the house's wall
             [546, 481, 554, 481, 554, 517, 546, 517], [546, 481, 609, 481, 609, 489, 546, 489],
             [601, 481, 609, 481, 609, 517, 601, 517]]
RINGS = {"21": ([452, 522, 573, 600], [470, 535, 575, 590]), "33": ([413, 870, 545, 1025], [430, 885, 530, 1008]),
         "7": ([899, 748, 996, 855], [918, 760, 972, 842])}
# Room 21's mosaic panel: the near-square drawn between its columns, reaching back to the room's far (north-west)
# wall. Sunk as a basin under the open roof (conjecture); the opening reaches that wall too, over the whole panel.
# Room 7's sea piece, with its braid (scripts/laberii_floors.py draws it to this measure), sunk in the same way under the
# opening there (conjecture).
POOL = {"21": [494, 527, 554, 574], "7": [935, 776, 997, 828]}
OPEN_TO = {"21": 524}   # the opening's far side: the wall's face
ROWS = {"17": [625, 632, 715, 652], "30": [360, 710, 420, 842], "38": [470, 1080, 530, 1096]}
# Open to the sky: the catalogue of 1910 calls these rooms atria, a colonnade parting an impluvium from a
# covered gallery; of 30 it says outright "cette cour à ciel ouvert" (no. 370), of 7 and 17 not (nos. 355, 359: inferred). The
# room (its walls' faces) and the opening: to the columns' axes, and where the plan draws the picture of the impluvium up
# to a wall, 5 px into that wall (the roof's edge comes back as much): 7 to the outer wall, its columns a horseshoe with
# six gaps; 30 to the outer wall, the gallery round three sides; 17 the long half with the galleys, the birds' covered.
OPENABLE = {"7": ([899, 748, 996, 855], [None, None, 1001, None]), "17": ([609, 622, 728, 668], [604, None, 733, 673]),
            "30": ([362, 686, 443, 862], [357, None, None, None])}
if set(OPENED) - set(OPENABLE):
    raise SystemExit(f"--open: only {', '.join(OPENABLE)}")
for k in OPENED:
    RINGS[k] = (OPENABLE[k][0], RINGS[k][1] if k in RINGS else ROWS.pop(k))
inside = lambda c, b: b[0] <= c[0] <= b[2] and b[1] <= c[1] <= b[3]


def kind(c):
    if 590 < c[0] < 860 and 700 < c[1] < 1090:
        return "court", "court"
    for k, (_, b) in RINGS.items():
        if inside(c, b):
            return "ring", k
    for k, b in ROWS.items():
        if inside(c, b):
            return "row", k
    return "pier", None


def chain(pts):
    """Columns of a row in order: from the one farthest from the rest, each to its nearest left."""
    pts = list(pts)
    cur = max(pts, key=lambda p: sum(math.hypot(p[0] - q[0], p[1] - q[1]) for q in pts))
    out = [cur]; pts.remove(cur)
    while pts:
        cur = min(pts, key=lambda p: math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]))
        out.append(cur); pts.remove(cur)
    return out


rings, opened_at = [], {}
for k, (room, b) in RINGS.items():
    cs = [c for c in cols if inside(c, b)]
    hole = [min(c[0] for c in cs), min(c[1] for c in cs), max(c[0] for c in cs), max(c[1] for c in cs)]
    if k in OPEN_TO:
        hole[1] = OPEN_TO[k]
    if k in OPENED:
        hole = [h if o is None else o for h, o in zip(hole, OPENABLE[k][1])]
        opened_at[k] = hole
    rings.append({"room": k, "rect": rect(room), "hole": rect(hole), **({"pool": rect(POOL[k])} if k in POOL else {}), **({"open": True} if k in OPENED else {})})
rows = [{"room": k, "line": [en(c[0], c[1]) for c in chain([c for c in cols if inside(c, b)])]} for k, b in ROWS.items()]
roof = unary_union([box(*w) for w in WINGS]).buffer(0.25 * PLACE["px_per_m"], join_style=2)
roof = roof.difference(unary_union([box(*r[0]) for r in RINGS.values()]))

# Lamps for the night view (conjecture, an illustration: where lamps stood is not known). The rooms: the floor
# between the walls, the doorways and the conjectured walls, apart from the court's open middle and room 21's basin;
# in each room of 4 m² or more a lampstand, one for each 45 m² (k-means over the room), each moved to the nearest
# spot at least 0.6 m from a wall (or as far as the room allows).
ppm = PLACE["px_per_m"]
fl = Image.new("1", (X1 - X0, Y1 - Y0), 0)
ImageDraw.Draw(fl).polygon([(x - X0, y - Y0) for x, y in floor.exterior.coords], fill=1)
sep = Image.new("1", fl.size, 0)
for w in WALL_CONJ:
    ImageDraw.Draw(sep).polygon([(w[i] - X0, w[i + 1] - Y0) for i in range(0, len(w), 2)], fill=1)
for b in [[595, 705, 855, 1085], RINGS["21"][1][:1] + [OPEN_TO["21"]] + RINGS["21"][1][2:]]:
    ImageDraw.Draw(sep).rectangle([b[0] - X0, b[1] - Y0, b[2] - X0, b[3] - Y0], fill=1)
free_ = np.array(fl, bool) & ~(WM | doors | foot | np.array(sep, bool))
lab, nlab = ndi.label(free_)
dt = ndi.distance_transform_edt(free_)
lamps = []
rng = np.random.default_rng(1)
for k in range(1, nlab + 1):
    ys, xs = np.nonzero(lab == k)
    area = len(xs) / ppm ** 2
    if area < 4:
        continue
    n = max(1, round(area / 45))
    P_ = np.c_[xs, ys].astype(float)
    cen = P_[rng.choice(len(P_), n, replace=False)]
    for _ in range(25):
        a = np.argmin(((P_[:, None] - cen[None]) ** 2).sum(-1), 1)
        cen = np.array([P_[a == j].mean(0) if (a == j).any() else cen[j] for j in range(n)])
    want = min(0.6 * ppm, dt[ys, xs].max() * 0.8)
    ok = dt[ys, xs] >= want
    for c in cen:
        d = ((P_[ok] - c) ** 2).sum(1)
        x, y = P_[ok][np.argmin(d)]
        lamps.append(en(x + X0, y + Y0))
# (a lamp under an opening, under the beam round it or against a column goes to the nearest place under the roof clear
# of them: the viewer looks for the floor from above, and would set it on the beam or on the column's head)
near = [[a - 6, b - 6, c + 6, d + 6] for a, b, c, d in opened_at.values()]
clear = lambda q: not any(inside(q, h) for h in near) and all(math.dist(q, c[:2]) > 0.5 * ppm for c in cols)
for i, (e, n) in enumerate(lamps):
    x, y = min(((x, y) for y in range(Y0, Y1) for x in range(X0, X1)), key=lambda q: math.dist(en(*q), (e, n)))
    if not clear((x, y)):
        ys, xs = np.nonzero((lab == lab[y - Y0, x - X0]) & (dt >= 0.35 * ppm))
        lamps[i] = en(*min((q for q in zip(xs + X0, ys + Y0) if clear(q)), key=lambda q: math.dist(q, (x, y))))
# by hand: round room 21's basin (in its portico), and the court's portico on the side the rule left dark
lamps += [en(x, y) for x, y in [(464, 565), (542, 592), (722, 697)]]

# The rooms, for the walls' decoration (scripts/blender/laberii_house.py marks each wall face with the room it looks
# into): the floor between walls, doorways and conjectured walls, as a raster of room indices over the plan's pixels.
# 0 outside, 1… the rooms below, DOOR the doorways' reveals. Named by the plan's own numbers, each read off the plan
# at a point of the room (page px); rooms the plan leaves open to each other are one.
ROOM_AT = {"1": [(720, 690)], "2": [(938, 1046)], "3": [(914, 962), (914, 988)], "4": [(966, 962), (966, 987)],
           "5": [(924, 890)], "6": [(978, 892)], "7": [(960, 797)], "8": [(970, 706)], "9": [(914, 722), (914, 690)],
           "10": [(950, 628)], "11": [(950, 555)], "12": [(840, 595)], "15": [(752, 600)], "16": [(755, 643)],
           "17": [(690, 650), (628, 650)], "18": [(627, 600)], "19": [(690, 600)], "20": [(586, 643)], "21": [(500, 600)],
           "22": [(628, 545)], "23": [(465, 633)], "24": [(503, 633)], "25": [(543, 633)], "26": [(395, 550)],
           "27": [(395, 610), (395, 655)], "28": [(495, 702)], "29": [(495, 760)], "30": [(420, 800), (400, 702)],
           "31": [(495, 825)], "32": [(383, 890)], "33": [(480, 1015)], "34": [(370, 940)], "35": [(383, 1005)],
           "37": [(470, 1043)], "38": [(505, 1072)], "39": [(430, 1080)], "46": [(577, 500)]}
# Openings the doorway rule leaves out (too short a wall on one side, a pier), read off the plan: page px boxes.
PASSAGES = [(888, 684, 896, 704), (903, 738, 923, 746), (568, 515, 589, 524), (599, 543, 608, 561), (780, 643, 789, 672),
            (762, 668, 791, 677), (960, 925, 983, 933), (931, 948, 940, 966), (549, 1068, 558, 1104),
            (483, 620, 488, 672), (520, 620, 526, 672), (553, 1104, 563, 1112), (846, 1104, 870, 1112)]
DOOR = 255
sep2 = Image.new("1", fl.size, 0)
for w in WALL_CONJ:
    ImageDraw.Draw(sep2).polygon([(w[i] - X0, w[i + 1] - Y0) for i in range(0, len(w), 2)], fill=1)
built = WM | foot | np.array(sep2, bool)
_ps = Image.new("1", fl.size, 0)
for x0, y0, x1, y1 in PASSAGES:
    ImageDraw.Draw(_ps).rectangle([x0 - X0, y0 - Y0, x1 - X0, y1 - Y0], fill=1)
doors2 = (doors | np.array(_ps, bool)) & ~built
rl, nrl = ndi.label(np.array(fl, bool) & ~(built | doors2))
room_map = np.zeros(rl.shape, np.uint8)
rooms = []
for name, pts in ROOM_AT.items():
    m = np.zeros(rl.shape, bool)
    for x, y in pts:
        l = rl[y - Y0, x - X0]
        if l == 0 or room_map[y - Y0, x - X0]:
            raise SystemExit(f"room {name}: its point {x, y} is not on the floor, or in another room")
        m |= rl == l
    rooms.append({"name": name, "at": en(*pts[0]), "m2": round(int(m.sum()) / ppm ** 2, 1)})
    room_map[m] = len(rooms)
left = [(round(float(n) / ppm ** 2, 1), [int(v) + o for v, o in zip(ndi.center_of_mass(rl == k)[::-1], (X0, Y0))])
        for k in range(1, nrl + 1) if (n := ((rl == k) & (room_map == 0)).sum()) > 2 * ppm ** 2]
print("rooms:", [(r["name"], r["m2"]) for r in rooms], "\nunnamed floor:", left)
reveal = ndi.binary_opening(doors2, structure=np.ones((4, 4)))   # (without the slivers along the walls' faces)
room_map[reveal] = DOOR
# (the strip of floor beyond the conjectured foot wall, the one large piece unnamed, is outside: 0)
# walls and specks: the nearest room, doorway or outside, so that a look-up just off a traced face never falls on ink
size_ = np.bincount(rl.ravel())
void = built | (doors2 & ~reveal) | ((rl > 0) & (room_map == 0) & (size_[rl] <= 2 * ppm ** 2))
iy, ix = ndi.distance_transform_edt(void, return_distances=False, return_indices=True)
room_map = room_map[iy, ix]
if "17" in OPENED:   # the wall's edge under the false doorway stays as it was, or room 18 would grow by a sliver
    for y, x in [(619, 654), (620, 650), (620, 651), (620, 652), (620, 656), (620, 657), (620, 658)]:
        room_map[y - Y0, x - X0] = DOOR
rle = []
for r in room_map:
    e = np.flatnonzero(np.diff(np.r_[-1, r.astype(int)]))
    rle.append([v for a, b in zip(e, np.r_[e[1:], len(r)]) for v in (int(r[a]), int(b - a))])

# The doorways and what closes them (conjecture): every opening between two rooms, its middle, the direction along
# it, its width and the wall's thickness, from its box in page px (without the slivers along the walls' faces). Up
# to NARROW m wide a wooden door, opening into the smaller room (two leaves over 1.1 m); wider a curtain, on the
# smaller room's side. The street door (between the two half-columns of the outer wall by room 12) and the small
# door beside it open inwards. Pieces of walling over an opening within one room, and the broken stretches of the
# outer walls, get nothing.
NARROW = 1.6
STREET = [(849.5, 518.5), (893, 518.5)]
size = {i + 1: r["m2"] for i, r in enumerate(rooms)}
opened = ndi.binary_opening(doors, structure=np.ones((4, 4)))
# the openings read by hand: walling over them too, as over the others (not the closures within a wall)
extra = np.zeros_like(doors)
lab, n_ = ndi.label(np.array(_ps, bool) & reveal & ~doors)
for k in range(1, n_ + 1):
    if (lab == k).sum() >= 100:
        extra |= lab == k
openings = []
for mask in (opened, extra):
    lab, _ = ndi.label(mask)
    openings += [(sl[1].start + X0, sl[0].start + Y0, sl[1].stop + X0, sl[0].stop + Y0) for sl in ndi.find_objects(lab)]
doorways = []
for x0, y0, x1, y1 in openings:
    x, y = (x0 + x1) / 2, (y0 + y1) / 2
    def sides(horiz):
        o = ((y1 - y0) if horiz else (x1 - x0)) / 2 + 0.3 * ppm
        pts = [(x, y - o), (x, y + o)] if horiz else [(x - o, y), (x + o, y)]
        return [(int(room_map[int(q) - Y0, int(p) - X0]), (p, q)) for p, q in pts]
    horiz = next((h for h in (x1 - x0 >= y1 - y0, x1 - x0 < y1 - y0)
                  if all(r != DOOR for r, _ in sides(h)) and sides(h)[0][0] != sides(h)[1][0]), None)
    if horiz is None:
        continue
    (ra, pa), (rb, pb) = sides(horiz)
    street = any(math.hypot(x - p, y - q) < 8 for p, q in STREET)
    if 0 in (ra, rb) and not street:
        continue
    w, t = ((x1 - x0, y1 - y0) if horiz else (y1 - y0, x1 - x0))
    w, t = w / ppm, t / ppm
    small, big = ((pa, pb) if size.get(ra, 0) < size.get(rb, 0) else (pb, pa))
    kind_ = "curtain" if w > NARROW and not street else "door2" if w > 1.1 and not (street and w < NARROW) else "door1"
    to = big if kind_ == "curtain" or street else small      # "in": a curtain hangs on the side away from it
    c, a_, n_ = en(x, y), en(*((x + ppm, y) if horiz else (x, y + ppm))), en(*to)
    ln = math.hypot(n_[0] - c[0], n_[1] - c[1])
    doorways.append({"kind": kind_, "street": street, "rooms": sorted(rooms[r - 1]["name"] for r in (ra, rb) if r), "c": c,
                     "along": [round(a_[0] - c[0], 4), round(a_[1] - c[1], 4)],
                     "in": [round((n_[0] - c[0]) / ln, 4), round((n_[1] - c[1]) / ln, 4)], "w": round(w, 2), "t": round(t, 2)})
for d in doorways:
    print(d["kind"], "/".join(d["rooms"]), "street" if d["street"] else "", d["w"])

out = {
    "source": "P. Gauckler, « Le domaine des Laberii à Uthina », Monuments Piot 3, 1896, fig. 1 (p. 185)",
    "origin_lonlat": PLACE["lonlat"],
    "axes": "metres east (e) and north (n) of origin_lonlat",
    "walls": polys(walls),
    "lintels": polys(runs(doors)) + polys(runs(extra)),
    "walls_conjectured": [[[en(w[i], w[i + 1]) for i in range(0, len(w), 2)]] for w in WALL_CONJ] + polys(runs(foot)),
    "floor": [[en(x, y) for x, y in floor.exterior.coords[:-1]]],
    # [e, n, size m, kind (court / ring / row / pier), group]
    "columns": [en(x, y) + [round(s, 2), *kind([x, y])] for x, y, s in cols],
    "columns_conjectured": [en(x, y) + [round(s, 2), "court", "court"] for x, y, s in conj],
    "colonnade": rect(colon),
    "portico": rect(portico),
    "basin": rect(basin),
    "roof": polys(roof),
    "rings": rings,
    "rows": rows,
    "lamps": lamps,
    "doorways": doorways,
    # Room 33's mosaic (Dionysos giving the vine to Ikarios): the panel drawn between its columns (page px 443–531,
    # 908–986), as the picture's corners top left, top right, foot right, foot left. Its foot towards the wide doorway
    # on the court, to be seen the right way up on coming in (conjecture: the plan does not show which way it looks).
    "mosaic33": [en(443, 986.5), en(443, 908.2), en(531, 908.2), en(531, 986.5)],
    "rooms": rooms,
    # rows of (index, run length); page px of its corner; page axes' and scale's inverse: en() above
    "room_map": {"rows": rle, "x0": X0, "y0": Y0, "at_px": PLACE["at_px"], "px_per_m": ppm, "up": UP, "right": RIGHT, "door": DOOR},
}
if ARGS.open != OPEN:
    out["proposal"] = f"--open {ARGS.open}"
p = ARGS.out
p.write_text(json.dumps(out, separators=(",", ":")))
print(f"{len(out['walls'])} wall pieces, {len(cols)} columns and piers, {len(conj)} conjectured; "
      f"{len(lamps)} lamps; walls {walls.area / PLACE['px_per_m'] ** 2:.0f} m², floor {floor.area / PLACE['px_per_m'] ** 2:.0f} m² → {p.name}")
