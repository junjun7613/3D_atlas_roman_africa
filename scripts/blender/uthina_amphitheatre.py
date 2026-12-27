"""The amphitheatre of Uthina, as a 3D model after its remains. Writes web/data/sites/uthina/buildings/amphitheatre/model/amphitheatre.glb.

No section or elevation of it is to hand. Where it stands and which way it lies: the outlines on OpenStreetMap
(relation 1399868: the outer wall and the arena, fitted with ellipses: the middle between their centres, the long axis
30 deg north of east). Its size: the Institut national du patrimoine's figures (112.5 x 89 m over all, the cavea
27 m deep) and the arena's (58 x 35 m, fr.wikipedia). Its form: photographs of the remains on Wikimedia Commons
(Category:Amphitheatre of Uthina; the ones relied on are named in web/monument.html): the arena's wall, about 3.6 m
high with a cornice, small square doors along its foot and an arched gate at each end of the long axis with a box
over it; the trench down the arena's long axis and the small openings in its floor; the lower tier of seats
(13 rows), the walkway round its top with the wall behind it, the upper tier, the stairs between the wedges of seats,
the vomitoria; the outer wall, blind below with the axial entrances and a storey of arches above, between
pilasters, under a cornice and an attic; the vaulted passages on the long axis, level under the lower tier and then
climbing in stairs to the entrance. The lower half lies in the hill: outside, the ground is taken 10 m above the
arena's floor (the height of the blind wall in the photographs).

What each part rests on (extras "basis"): "photo", seen in the photographs (its measures from the figures above and
from the photographs' proportions); "extended", the form seen there carried on round where it has fallen (the upper
tier, the outer wall and its arches, standing over a part of the circuit only); "conjecture" (the parapet over the
arena's wall, the walkway behind the arches, the number of the arches, the ground made level round it); "terrain".
Meshes: "<group>_<material>", or "<group>-<basis>_<material>" for those not on their group's own basis.

Local axes: u along the long axis (to the east-north-east), v along the short one (to the north-north-west), z up,
0 the arena's floor; origin at the arena's middle. A ring is drawn by a distance d out from the arena's edge: the oval
(A + d) cos t, (B + d) sin t.
Run: /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python scripts/blender/uthina_amphitheatre.py
"""
import json
import math
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "web/data/sites/uthina/buildings/amphitheatre/model/amphitheatre.glb"
ORIGIN, BEARING = [10.1692278, 36.6086147], -30.0
KX, KY = 111320 * math.cos(math.radians(ORIGIN[1])), 110950

A, B = 29.0, 17.5                # the arena's half axes (58 x 35 m)
DEPTH = 27.25                    # the cavea, from the arena's edge to the outer face (112.5 x 89 m)
POD, RISER, TREAD = 3.65, 0.42, 0.75
Z_OUT = 10.0                     # the ground outside
W_T = 3.2                        # the axial passages' width

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
COL = {"ashlar": (.83, .74, .58), "stone": (.86, .80, .68), "step": (.9, .87, .8), "dark": (.10, .08, .07), "sand": (.85, .76, .6),
       "earth": (.64, .55, .40), "land": (.64, .55, .40), "terrace": (.78, .72, .63), "marble": (.93, .91, .86)}
MAT = {}
for k, c in COL.items():
    m = bpy.data.materials.new(k); m.use_nodes = True; bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (*[x ** 2.2 for x in c], 1); bs.inputs["Roughness"].default_value = .85; MAT[k] = m

BUF = {}                         # (group, material, smooth, basis) -> verts, faces
BASIS = {"amphi": "photo", "ground": "terrain", "far1": "terrain", "far2": "terrain"}
G, Bs = "amphi", None


def add(mat, V, F, smooth=False, flip=False):
    vs, fs = BUF.setdefault((G, mat, smooth, Bs or BASIS[G]), ([], []))
    n = len(vs); vs.extend(V); fs.extend([tuple(n + i for i in (reversed(f) if flip else f)) for f in F])


def at(d, t):
    return ((A + d) * math.cos(t), (B + d) * math.sin(t))


def gaps(d, w):
    """The arcs of the ring at d left by an opening w wide across the long axis at each end."""
    dt = (w / 2) / (B + d)
    return [(dt, math.pi - dt), (math.pi + dt, 2 * math.pi - dt)]


def ring(mat, d0, d1, z0, z1, t0=0.0, t1=2 * math.pi, top=None, faces="tioeb", step=1.2):
    """A solid ring sector between d0 and d1 (out from the arena's edge), from z0 to z1. faces: t(op), i(nner), o(uter),
    e(nds), b(ottom)."""
    full = abs(t1 - t0 - 2 * math.pi) < 1e-9
    n = max(2, math.ceil((t1 - t0) * (A + B + 2 * d1) / 2 / step))
    T = [t0 + (t1 - t0) * i / n for i in range(n + 1)]
    V = [(*at(d, t), z) for t in T for d, z in ((d0, z0), (d1, z0), (d1, z1), (d0, z1))]
    q = lambda i, k: 4 * i + k
    F = {"b": [], "o": [], "t": [], "i": []}
    for i in range(n):
        F["b"].append((q(i, 0), q(i + 1, 0), q(i + 1, 1), q(i, 1)))
        F["o"].append((q(i, 1), q(i + 1, 1), q(i + 1, 2), q(i, 2)))
        F["t"].append((q(i, 2), q(i + 1, 2), q(i + 1, 3), q(i, 3)))
        F["i"].append((q(i, 3), q(i + 1, 3), q(i + 1, 0), q(i, 0)))
    E = [] if full else [(q(0, 0), q(0, 1), q(0, 2), q(0, 3)), (q(n, 3), q(n, 2), q(n, 1), q(n, 0))]
    side = [f for k in "iob" if k in faces for f in F[k]] + (E if "e" in faces else [])
    add(mat, V, side)
    if "t" in faces: add(top or mat, V, F["t"])


def rings(mat, d0, d1, z0, z1, cut=None, **k):
    """A ring, all round or (cut: an opening's width) open on the long axis."""
    for t0, t1 in (gaps(d1, cut) if cut else [(0, 2 * math.pi)]):
        ring(mat, d0, d1, z0, z1, t0, t1, **k)


def box(mat, u0, u1, v0, v1, z0, z1, top=None):
    u0, u1 = sorted((u0, u1)); v0, v1 = sorted((v0, v1))
    V = [(u0, v0, z0), (u1, v0, z0), (u1, v1, z0), (u0, v1, z0), (u0, v0, z1), (u1, v0, z1), (u1, v1, z1), (u0, v1, z1)]
    add(mat, V, [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    add(top or mat, V, [(4, 5, 6, 7)])


def face(d, t, w, z0, z1, mat="dark", out=-.03):
    """A flat opening drawn on the curved face at d (a door, a window), w wide: dark, a little off the wall."""
    n = 4; dt = (w / 2) / (B + d); T = [t - dt + 2 * dt * i / n for i in range(n + 1)]
    V = [(*at(d + out, x), z) for x in T for z in (z0, z1)]
    add(mat, V, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)], flip=out < 0)


# Equal lengths along the outer face (for the arches): t at a fraction of the way round
L = [0.0]
for i in range(4000):
    a, b = at(DEPTH, 2 * math.pi * i / 4000), at(DEPTH, 2 * math.pi * (i + 1) / 4000); L.append(L[-1] + math.dist(a, b))
def t_of(f):
    s = f % 1 * L[-1]; i = next(k for k in range(len(L) - 1) if L[k + 1] >= s); return 2 * math.pi * (i + (s - L[i]) / (L[i + 1] - L[i])) / 4000


# The axial passages: level under the lower tier, then a stair up to the entrance; their vault's top, above the floor
FLAT = 10.0
floor_at = lambda d: 0.0 if d <= FLAT else (d - FLAT) / (DEPTH - FLAT) * Z_OUT
WH = 1.9                         # their walls' height, under the half round of the vault (inner top at WH + W_T / 2)
roof_at = lambda d: floor_at(d) + WH + W_T / 2 + .6

# ---------------------------------------------------------------------------------------------------------------
# The arena: its floor of sand, the trench down the long axis, small openings
TR = 1.0; TL = 26.0              # the trench: half its width, its half length
for s in (1, -1):
    P = [at(0, t) for t in [i * math.pi / 60 for i in range(61)]]
    P = [(x, s * max(TR, y)) for x, y in P]
    add("sand", [(x, y, 0) for x, y in P], [tuple(range(len(P)))], flip=s < 0)
for s in (1, -1):
    box("sand", s * TL, s * (A + .2), -TR, TR, -.2, 0)
box("ashlar", -TL, TL, -TR - .5, -TR, -3.0, 0); box("ashlar", -TL, TL, TR, TR + .5, -3.0, 0)
for s in (1, -1): box("ashlar", s * TL, s * (TL + .5), -TR, TR, -3.0, 0)
box("stone", -TL, TL, -TR, TR, -3.1, -3.0)
for u in (-9.0, 9.0):
    for v in (-5.5, 5.5): add("dark", [(u - .6, v - .6, .01), (u + .6, v - .6, .01), (u + .6, v + .6, .01), (u - .6, v + .6, .01)], [(0, 1, 2, 3)])

# The arena's wall (podium) with its cornice, doors along its foot, the gates and the boxes over them
rings("ashlar", -.0, 1.8, -.5, POD - .25, cut=W_T, faces="tioe")
rings("stone", -.25, .35, POD - .25, POD, cut=W_T)
for k in range(14):                              # (14 doors, evenly round, none on the axes)
    t = 2 * math.pi * (k + .5) / 14
    if min(abs(math.sin(t)), 1) < .12: continue
    face(0, t, 1.1, 0, 2.0)
for s in (1, -1):
    u = s * A
    box("ashlar", u - s * .3, u + s * 1.2, -W_T / 2 - .2, W_T / 2 + .2, 3.35, POD)                     # the lintel
    box("stone", u - s * .7, u + s * 1.6, -2.3, 2.3, POD, POD + .25)
    for v in (-2.3, 1.75): box("ashlar", u - s * .55, u + s * 1.6, v, v + .55, POD + .25, POD + 1.6)   # the box's sides
    box("stone", u - s * .7, u + s * 1.6, -2.4, 2.4, POD + 1.6, POD + 1.85)
    add("dark", [(u - s * .5, -1.75, POD + .9), (u - s * .5, 1.75, POD + .9), (u - s * .5, 1.75, POD + .25), (u - s * .5, -1.75, POD + .25)], [(0, 1, 2, 3)], flip=s < 0)

# The parapet over it (where the front seats' holders had their names cut)
Bs = "conjecture"
rings("stone", 0, .35, POD, POD + 1.0, cut=W_T + 1.2)
Bs = None
# The walkway behind it, and the lower tier: 13 rows
rings("stone", .35, 1.8, POD - .3, POD, cut=W_T + 1.2)


def rows(n, d0, z0, cut):
    """n rows of seats from d0, the first one's top at z0 + RISER: each solid down to below the arena's floor (the cavea
    is a mass of fill and masonry: where the passages cut through it, their sides show no hollow), and over the passages
    solid down to the vault."""
    for i in range(n):
        d, z = d0 + i * TREAD, z0 + (i + 1) * RISER
        rings("ashlar", d, d + TREAD, -.5, z, cut=cut, top="stone", faces="tioe")
        r = roof_at(d + TREAD)
        if r < z - .05:
            for s in (0, math.pi):
                dt = (W_T / 2 + .9) / (B + d + TREAD); ring("ashlar", d, d + TREAD, r, z, s - dt, s + dt, top="stone", faces="tioe")
    return d0 + n * TREAD, z0 + n * RISER


d_ima, z_ima = rows(13, 1.8, POD, W_T + 1.8)
for k in range(16):                              # the stairs between the wedges: half steps on the rows
    t = 2 * math.pi * (k + .5) / 16
    for i in range(13):
        d, z = 1.8 + i * TREAD, POD + (i + 1) * RISER; dt = .6 / (B + d)
        ring("step", d, d + TREAD / 2, z, z + RISER / 2, t - dt, t + dt)
for k in range(8):                               # the vomitoria: doorways in the tier, under a lintel
    t = 2 * math.pi * (k + 1) / 8 + math.pi / 8
    i = 7; d, z = 1.8 + i * TREAD, POD + i * RISER
    face(d, t, 1.4, z, z + 2.0, out=-.01); dt = 1.0 / (B + d); ring("stone", d - .15, d + .5, z + 2.0, z + 2.4, t - dt, t + dt)
# the walkway round the top of the lower tier, and the wall behind it
rings("stone", d_ima, d_ima + 1.6, z_ima - .3, z_ima, cut=W_T + 1.8)
BAL = 1.3
rings("ashlar", d_ima + 1.6, d_ima + 2.0, z_ima - .3, z_ima + BAL - .15, cut=W_T + 1.8, top="stone")
rings("stone", d_ima + 1.55, d_ima + 2.05, z_ima + BAL - .15, z_ima + BAL, cut=W_T + 1.8)
for k in range(16):
    t = 2 * math.pi * (k + .5) / 16
    if k % 2 == 0: face(d_ima + 1.6, t, 1.2, z_ima, z_ima + BAL - .25, out=-.01)

# The upper tier, carried round from what stands
Bs = "extended"
d_sum, z_sum = rows(14, d_ima + 2.0, z_ima + BAL - RISER, W_T + 1.8)
for k in range(16):
    t = 2 * math.pi * k / 16 + math.pi / 32
    for i in range(14):
        d, z = d_ima + 2.0 + i * TREAD, z_ima + BAL + i * RISER; dt = .6 / (B + d)
        ring("step", d, d + TREAD / 2, z, z + RISER / 2, t - dt, t + dt)
Bs = None

# The outer wall: blind below, with the entrances on the long axis
Bs = "extended"
OW0 = DEPTH - 1.2
rings("ashlar", OW0, DEPTH, Z_OUT - 2.5, z_sum, cut=W_T + 1.6, faces="oie")
for s in (0, math.pi):
    dt = (W_T / 2 + .8) / (B + DEPTH)
    ring("ashlar", OW0, DEPTH, Z_OUT + 4.3, z_sum, s - dt, s + dt, faces="oieb")
rings("stone", DEPTH, DEPTH + .2, z_sum - .3, z_sum)
# its storey of arches: 80 bays, each a pier with a pilaster and an arch; a cornice and an attic over them
NB, OPEN = 80, 1.9
SILL, IMP = z_sum + .5, z_sum + .5 + 2.8
ENT = IMP + OPEN / 2 + .5
rings("ashlar", OW0, DEPTH, z_sum - .3, SILL, top="stone")
Bs = "conjecture"
rings("stone", d_sum, OW0, z_sum - .3, z_sum)               # the walkway behind the arches
Bs = "extended"
for k in range(NB):
    t = t_of((k + .5) / NB)
    dt = (OPEN / 2) / ((A + B) / 2 + DEPTH)
    tn = t_of((k + 1.5) / NB); tn = tn if tn > t else tn + 2 * math.pi
    ring("ashlar", OW0, DEPTH, SILL, ENT, t + dt, tn - dt, faces="tioe")          # the pier
    tm = (t + tn) / 2; dp = .35 / ((A + B) / 2 + DEPTH)
    ring("stone", DEPTH, DEPTH + .15, SILL, ENT, tm - dp, tm + dp)                 # its pilaster
    for j in range(8):                                                             # the arch over the opening
        x0, x1 = -OPEN / 2 + OPEN * j / 8, -OPEN / 2 + OPEN * (j + 1) / 8; xm = (x0 + x1) / 2
        z0 = IMP + math.sqrt(max(0, (OPEN / 2) ** 2 - xm ** 2))
        ring("ashlar", OW0, DEPTH, z0, ENT, t + x0 / ((A + B) / 2 + DEPTH), t + x1 / ((A + B) / 2 + DEPTH), faces="oib")
rings("stone", OW0 - .1, DEPTH + .3, ENT, ENT + .4)
rings("ashlar", OW0 + .1, DEPTH, ENT + .4, ENT + 1.6, top="stone")
Bs = None

# The axial passages (photo), and their entrances. Level under the lower tier, then a stair whose walls and vault rise
# with it in one slope; at each end the face round the arch is closed.
def sbox(mat, ua, ub, v0, v1, zb, za, zb_):
    """A box from ua to ub along u, v0 to v1, its bottom at zb, its top at za over ua and zb_ over ub"""
    if ua > ub: ua, ub, za, zb_ = ub, ua, zb_, za
    V = [(ua, v0, zb), (ub, v0, zb), (ub, v1, zb), (ua, v1, zb), (ua, v0, za), (ub, v0, zb_), (ub, v1, zb_), (ua, v1, za)]
    add(mat, V, [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)])


def arch_face(mat, u, zc, R, half, top):
    """The face in the plane u between a half round (radius R, its middle at v 0, height zc) and the rectangle round it,
    half wide, up to top: seen from both sides"""
    corner = math.atan2(top - zc, half)
    A_ = sorted({*[math.pi * k / 16 for k in range(17)], corner, math.pi - corner})
    on = lambda a: min(half / abs(math.cos(a)) if abs(math.cos(a)) > 1e-9 else 1e9, (top - zc) / math.sin(a) if math.sin(a) > 1e-9 else 1e9)
    V, F = [], []
    for k, a in enumerate(A_):
        V += [(u, R * math.cos(a), zc + R * math.sin(a)), (u, on(a) * math.cos(a), zc + on(a) * math.sin(a))]
        if k: F.append((2 * k - 2, 2 * k, 2 * k + 1, 2 * k - 1))
    add(mat, V, F); add(mat, V, F, flip=True)


R_ = W_T / 2
for s in (1, -1):
    run = lambda d: s * (A + d)
    d = 0.0
    while d < DEPTH + .2:
        d1 = min(DEPTH + .2, d + (2.0 if d < FLAT else .5)); f = floor_at(d1 if d >= FLAT else 0)
        box("step" if d >= FLAT else "stone", run(d), run(d1), -W_T / 2, W_T / 2, f - .4, f)
        za, zb = floor_at(d) + WH, floor_at(d1) + WH                   # (the slope through the steps' noses)
        for v in (-W_T / 2 - .8, W_T / 2): sbox("ashlar", run(d), run(d1), v, v + .8, floor_at(d) - .45, za, zb)
        for j in range(8):                                             # the vault: a half round in 8 staves
            a0, a1 = math.pi * j / 8, math.pi * (j + 1) / 8
            pt = lambda r, a, z: (r * math.cos(a), z + r * math.sin(a))
            V = []
            for r in (R_, R_ + .6):
                (p0, q0), (p1, q1), (p2, q2), (p3, q3) = pt(r, a0, za), pt(r, a0, zb), pt(r, a1, zb), pt(r, a1, za)
                V += [(run(d), p0, q0), (run(d1), p1, q1), (run(d1), p2, q2), (run(d), p3, q3)]
            add("ashlar", V, [(0, 1, 2, 3), (4, 7, 6, 5)], flip=s < 0)
        d = d1
    arch_face("ashlar", s * A, WH, R_, W_T / 2, 3.35)                          # at the arena, under the gate's lintel
    arch_face("ashlar", s * (A + DEPTH), Z_OUT + WH, R_, W_T / 2 + .8, Z_OUT + 4.3)  # in the blind outer wall
    box("stone", s * (A + DEPTH), s * (A + DEPTH + .25), -W_T / 2 - .5, W_T / 2 + .5, Z_OUT + 4.0, Z_OUT + 4.3)

# ---------------------------------------------------------------------------------------------------------------
# The ground: level round the building at Z_OUT, then the land as the atlas has it (scripts/capitol_terrain.py
# amphitheatre), the one passing into the other over some 40 m
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(min(1, max(0, (x - a) / (b - a))))
LAND = json.loads((ROOT / "scripts/blender/uthina_amphitheatre_terrain.json").read_text())


def land(u, v):
    q = LAND["step"]; n = len(LAND["near"]); x, y = (min(n - 1.001, max(0, (k + LAND["half"]) / q)) for k in (u, v)); i, j = int(x), int(y); x -= i; y -= j; N = LAND["near"]
    return (N[j][i] * (1 - x) + N[j][i + 1] * x) * (1 - y) + (N[j + 1][i] * (1 - x) + N[j + 1][i + 1] * x) * y


def out_of(u, v):
    """d: how far out of the arena's edge, along the family of ovals"""
    lo, hi = -min(A, B) + .01, 2000.0
    for _ in range(50):
        m = (lo + hi) / 2
        if (u / (A + m)) ** 2 + (v / (B + m)) ** 2 > 1: lo = m
        else: hi = m
    return lo


D_ = sorted(land(u, v) - Z_OUT for u in range(-100, 101, 5) for v in range(-90, 91, 5) if 30 < out_of(u, v) < 50)
SEA = round(D_[len(D_) // 2], 1)
print("arena at", SEA, "m above the sea")


def ground(u, v):
    k = smooth(DEPTH + 6, DEPTH + 46, out_of(u, v)); return Z_OUT * (1 - k) + (land(u, v) - SEA) * k


G = "ground"
xs = sorted({*range(-420, -120, 12), *[-120 + 2 * i for i in range(121)], *range(132, 421, 12)}); ys = sorted({*range(-420, -100, 12), *[-100 + 2 * i for i in range(101)], *range(112, 421, 12)})
nx = len(xs); GV = [(x, y, ground(x, y)) for y in ys for x in xs]; inside = [out_of(x, y) < DEPTH + .4 for y in ys for x in xs]
GF = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(len(ys) - 1) for i in range(nx - 1)
      if not any(inside[k] for k in (j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i))]
add("earth", GV, GF, True)
Bs = "conjecture"                                # (the level apron along the foot of the outer wall)
rings("earth", DEPTH, DEPTH + 4.0, Z_OUT - 1.0, Z_OUT, faces="t")
Bs = None
RG = LAND["rings"]; NA = len(LAND["far"][0]); cut = next(i for i, r in enumerate(RG) if r > 2600)
for G, a, b in (("far1", 0, cut), ("far2", cut, len(RG) - 1)):
    V = [(RG[i] * math.sin(t), RG[i] * math.cos(t), max(0, LAND["far"][i][j]) - SEA - RG[i] ** 2 * .87 / 12742000) for i in range(a, b + 1) for j in range(NA) for t in [math.radians(j * 360 / NA - BEARING)]]
    add("land", V, [(i * NA + (j + 1) % NA, i * NA + j, (i + 1) * NA + j, (i + 1) * NA + (j + 1) % NA) for i in range(b - a) for j in range(NA)], True, flip=True)

# ---------------------------------------------------------------------------------------------------------------
root = bpy.data.objects.new("root", None); bpy.context.collection.objects.link(root); root.rotation_euler = (0, 0, -math.radians(BEARING))
EMP = {}
tri = 0
for (g, mat, sm, bs), (V, F) in BUF.items():
    if g not in EMP: EMP[g] = bpy.data.objects.new(g, None); bpy.context.collection.objects.link(EMP[g]); EMP[g].parent = root
    me = bpy.data.meshes.new(f"{g}{'' if bs == BASIS[g] else '-' + bs}_{mat}" + ("_s" if sm else "")); me.from_pydata(V, [], F); me.materials.append(MAT[mat]); me.polygons.foreach_set("use_smooth", [sm] * len(me.polygons))
    me.validate(); me.update()
    uv = me.uv_layers.new(name="UVMap").data               # in metres on each face: along it level, and up (or down) its slope
    for p in me.polygons:
        n = p.normal
        if abs(n.z) > .97: a, b = (1, 0, 0), (0, 1, 0)
        else:
            l = math.hypot(n.x, n.y); a = (-n.y / l, n.x / l, 0); b = (n.y * a[2] - n.z * a[1], n.z * a[0] - n.x * a[2], n.x * a[1] - n.y * a[0])
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co; uv[li].uv = (c.x * a[0] + c.y * a[1], c.x * b[0] + c.y * b[1] + c.z * b[2])
    o = bpy.data.objects.new(me.name, me); bpy.context.collection.objects.link(o); o.parent = EMP[g]; o["basis"] = bs; me.calc_loop_triangles(); tri += len(me.loop_triangles)
osm = json.loads((ROOT / "raw/sites/uthina/osm.json").read_text()); nodes = {e["id"]: (e["lon"], e["lat"]) for e in osm["elements"] if e["type"] == "node"}; lines = []
for e in osm["elements"]:
    if not (e.get("tags") or {}): continue
    parts = [m["geometry"] for m in e.get("members", []) if "geometry" in m] if e["type"] == "relation" else [e["geometry"]] if "geometry" in e else [[{"lon": nodes[k][0], "lat": nodes[k][1]} for k in e.get("nodes", []) if k in nodes]]
    for gm in parts:
        P = [(round((p["lon"] - ORIGIN[0]) * KX, 2), round((p["lat"] - ORIGIN[1]) * KY, 2)) for p in gm]
        if not P or min(math.hypot(*p) for p in P) > 130: continue
        Q = P[:1]                                    # laid on the ground (on the arena's floor within it), a point at least every 8 m
        for p, q in zip(P, P[1:]): n = max(1, math.ceil(math.dist(p, q) / 8)); Q += [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(1, n + 1)]
        c, n = math.cos(math.radians(BEARING)), math.sin(math.radians(BEARING))
        lines.append({"way": e["id"], "xyz": [round(k, 2) for x, y in Q if math.hypot(x, y) < 420 for u, v in [(x * c - y * n, x * n + y * c)] for k in (x, y, ground(u, v) if out_of(u, v) > DEPTH else 0.05)]})
sc = bpy.context.scene
sc["origin_lonlat"] = ORIGIN; sc["bearing"] = BEARING; sc["temple_floor"] = 0.0; sc["sea"] = SEA; sc["statues"] = []
sc["arena"] = [A, B, DEPTH, POD, Z_OUT, z_ima, z_sum]
sc["osm"] = json.dumps(lines)
bpy.ops.export_scene.gltf(filepath=str(OUT), export_format="GLB", export_yup=True, export_materials="EXPORT", export_normals=True, export_texcoords=True, export_extras=True,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                          export_draco_position_quantization=16, export_draco_normal_quantization=10, export_draco_texcoord_quantization=16)
print("wrote", OUT, OUT.stat().st_size, "bytes,", tri, "triangles", ORIGIN, "top of seats", round(z_sum, 2), "top", round(ENT + 1.6, 2))
