"""The Capitol of Uthina, its forum and the buildings round it, as a 3D model after J.-C. Golvin.
Writes web/data/sites/uthina/buildings/capitolium/model/capitolium.glb.

Three drawings by Golvin, which do not agree on the temple:
 - the bird's-eye view (data/oudhna_plan_golvin.jpg; reference only, not in the repository): a smaller temple with an
   apse at the back of a colonnaded precinct on the podium. Group "view".
 - the scaled plans of the cella and of the podium's two levels, and the scaled east elevation, in its third state
   (published on the page of the Institut national du patrimoine on Oudhna): Jupiter's temple, hexastyle, with a
   smaller temple on each side, no precinct. Group "plan". Lengths below are read off them (17.4 px a metre on the
   cella plan at twice its size; the elevation, 21.7 px a metre at 1900 px, its heights).
The forum ("forum") is in the bird's-eye view only. It was measured there by solving the view for the podium's and
the cistern's corners, with errors of several metres, and fitted to what is fixed on the ground: the podium and the
cistern closing the forum on the east (OSM way 97379923). "town": houses to stand for those of the view, invented.

What each part rests on (extras "basis" of each mesh, shown by the viewer's colouring): "drawing", the scaled plans
and elevation (the podium, the stairs, the temples of "plan"); "view", the bird's-eye view, measured with errors of
metres ("view", "forum"); "map-outline", an outline on today's map with its height assumed (the cistern);
"conjecture" (the temples' insides, the bases put for the inscriptions, the town); "terrain", the elevation data.
A group's meshes are "<group>_<material>"; those resting on other than the group's own basis are
"<group>-<basis>_<material>".

Local axes: u to the right of the temple's front as the plan is drawn (north-east), v to its back (north-west),
z up, 0 the forum's paving; origin under the middle of the front columns. The root turns them to east and north.
Run: /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python scripts/blender/uthina_capitol.py
"""
import json
import math
import random
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parent.parent.parent
OUT = ROOT / "web/data/sites/uthina/buildings/capitolium/model/capitolium.glb"
# Where the plan lies: laid over the aerial view, the apse's inner curve, the podium's rooms and the pillars to the
# north-east falling on their remains (to about 2 m).
LAT0, LON0, E0, N0, BEARING = 36.60478, 10.17258, -0.4, -17.3, -33.0
KX, KY = 111320 * math.cos(math.radians(LAT0)), 110950
ORIGIN = [round(LON0 + E0 / KX, 7), round(LAT0 + N0 / KY, 7)]

T = 8.7            # the temple's floor above the forum (elevation)
LOW = -5.0         # the ground behind the temple (elevation: 13.7 m below the temple's floor)
BAND = T - 8.6     # the cornice between the podium's two storeys

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
COL = {"stone": (.86, .80, .68), "ashlar": (.83, .74, .58), "plaster": (.90, .86, .77), "marble": (.93, .91, .86), "tile": (.70, .33, .22),
       "paving": (.80, .76, .68), "wood": (.40, .27, .17), "dark": (.10, .08, .07), "floor": (.82, .79, .74), "earth": (.64, .55, .40), "land": (.64, .55, .40),
       "bronze": (.42, .31, .17), "dressed": (.90, .86, .78), "mortar": (.55, .48, .38), "base": (.93, .91, .87), "podium": (.90, .86, .77), "dado": (.90, .86, .77), "dadot": (.90, .86, .77), **{f"block{i}": (.86, .80, .68) for i in range(4)}, "house": (.87, .81, .70), "housetile": (.74, .45, .33), "terrace": (.78, .72, .63), "water": (.2, .3, .35), "step": (.9, .87, .8), "riser": (.8, .74, .62)}
MAT = {}
for k, c in COL.items():
    m = bpy.data.materials.new(k); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*[x ** 2.2 for x in c], 1); b.inputs["Roughness"].default_value = .85; MAT[k] = m

BUF = {}           # (group, material, smooth, basis) -> verts, faces
G = "forum"
BASIS = {"plan": "drawing", "view": "view", "forum": "view", "town": "conjecture", "ground": "terrain", "far1": "terrain", "far2": "terrain"}
B = None           # what the parts being made rest on, if not their group's own basis


def add(mat, V, F, smooth=False, flip=False):
    vs, fs = BUF.setdefault((G, mat, smooth, B or BASIS[G]), ([], []))
    n = len(vs); vs.extend(V); fs.extend([tuple(n + i for i in (reversed(f) if flip else f)) for f in F])


def area(p):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1])) / 2


def prism(mat, poly, z0, z1, top=None, bottom=None):
    """A solid over a simple polygon; its upper and lower faces may have another material."""
    p = list(poly) if area(poly) > 0 else list(reversed(poly)); n = len(p)
    V = [(*a, z0) for a in p] + [(*a, z1) for a in p]
    add(mat, V, [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)])
    add(top or mat, V[n:], [tuple(range(n))]); add(bottom or mat, V[:n], [tuple(reversed(range(n)))])


def rect(u0, u1, v0, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def box(mat, u0, u1, v0, v1, z0, z1, **k):
    prism(mat, rect(*sorted((u0, u1)), *sorted((v0, v1))), z0, z1, **k)


def offset(poly, d):
    """The polygon grown by d, with mitred corners."""
    p = list(poly) if area(poly) > 0 else list(reversed(poly)); out = []
    for i in range(len(p)):
        a, b, c = p[i - 1], p[i], p[(i + 1) % len(p)]
        e1 = (b[0] - a[0], b[1] - a[1]); e2 = (c[0] - b[0], c[1] - b[1]); l1, l2 = math.hypot(*e1), math.hypot(*e2)
        n1, n2 = (e1[1] / l1, -e1[0] / l1), (e2[1] / l2, -e2[0] / l2); k = max(.3, 1 + n1[0] * n2[0] + n1[1] * n2[1])
        out.append((b[0] + d * (n1[0] + n2[0]) / k, b[1] + d * (n1[1] + n2[1]) / k))
    return out


def cornice(poly, z, h=.5, out=.35, mat="marble", **k):
    """A moulding round a solid: three courses, each further out."""
    for i in range(3):
        prism(mat, offset(poly, out * (i + 1) / 3), z + h * i / 3, z + h * (i + 1) / 3 + (0 if i == 2 else .01), **k)


def wall(mat, a, b, t, z0, z1, holes=()):
    """A straight wall from a to b, t thick (centred), with openings from its foot: (middle along it, width, height, arched)."""
    L = math.dist(a, b); d = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); n = (-d[1], d[0])
    P = [(0, z0)]
    for s, w, h, arch in sorted(holes):
        P.append((s - w / 2, z0))
        if arch:
            c = z0 + h - w / 2; P += [(s - w / 2 * math.cos(math.pi * i / 12), c + w / 2 * math.sin(math.pi * i / 12)) for i in range(13)]
        else:
            P += [(s - w / 2, z0 + h), (s + w / 2, z0 + h)]
        P.append((s + w / 2, z0))
    P += [(L, z0), (L, z1), (0, z1)]
    k = len(P); V = [(a[0] + d[0] * s + n[0] * o, a[1] + d[1] * s + n[1] * o, z) for o in (-t / 2, t / 2) for s, z in P]
    add(mat, V, [tuple(range(k)), tuple(reversed(range(k, 2 * k)))] + [(i, k + i, k + (i + 1) % k, (i + 1) % k) for i in range(k)])


def skin(mat, a, b, t, z0, z1, holes=(), side=1):
    """The painted plaster on one face (side 1: to the left of a -> b) of a wall such as the one above."""
    L = math.dist(a, b); n = (-(b[1] - a[1]) / L * side, (b[0] - a[0]) / L * side); o = t / 2
    wall(mat, *[(p[0] + n[0] * o, p[1] + n[1] * o) for p in (a, b)], .05, z0, z1, holes)


def lathe(mat, u, v, prof, seg=20, smooth=True, flutes=0, dz=0):
    """A turned solid: (radius, height) from the foot up; flutes: hollows cut into the rings marked so."""
    n = flutes * 4 if flutes else seg; V, F = [], []
    for r, z, *fl in prof:
        for i in range(n):
            q = r * (1 - (.0 if not (flutes and fl) else (.10 if i % 4 == 2 else .06 if i % 4 in (1, 3) else 0)))
            a = 2 * math.pi * i / n; V.append((u + q * math.cos(a), v + q * math.sin(a), z + dz))
    m = len(prof)
    for j in range(m - 1):
        F += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for i in range(n)]
    add(mat, V, F, smooth); add(mat, V[-n:], [tuple(range(n))]); add(mat, V[:n], [tuple(reversed(range(n)))])


def capital(mat, u, v, z, h, r, seg=16):
    """A Corinthian capital: the bell, two rings of leaves, volutes at the corners, the hollow-sided slab."""
    lathe(mat, u, v, [(r * .96, z), (r * .98, z + h * .5), (r * 1.22, z + h * .86)], seg)
    for ring, (z1, n, off, w) in enumerate(((.42, 8, 0, .40), (.70, 8, .5, .38))):
        for i in range(n):
            a = 2 * math.pi * (i + off) / n; c, s = math.cos(a), math.sin(a); V = []
            for k, (f, out) in enumerate(((0, 1.0), (.55, 1.12), (.88, 1.30), (1, 1.46), (.9, 1.54))):
                ww = r * w * (1, 1.05, .9, .6, .3)[k]; rr = r * out; zz = z + h * z1 * f
                V += [(u + rr * c - ww * s, v + rr * s + ww * c, zz), (u + rr * 1.06 * c, v + rr * 1.06 * s, zz), (u + rr * c + ww * s, v + rr * s - ww * c, zz)]
            F = [f for k in range(4) for f in ((3 * k + 1, 3 * k, 3 * k + 3, 3 * k + 4), (3 * k + 2, 3 * k + 1, 3 * k + 4, 3 * k + 5))]
            add(mat, V, F, True); add(mat, V, F, True, flip=True)
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2; c, s = math.cos(a), math.sin(a); V = []
        for rr, zz in ((1.1, .62), (1.5, .78), (1.86, .80), (1.86, .90), (1.2, .90)):
            for w in (-.13, .13):
                V.append((u + r * rr * c - r * w * s, v + r * rr * s + r * w * c, z + h * zz))
        add(mat, V, [(0, 2, 4, 6, 8), (9, 7, 5, 3, 1)] + [(2 * k + 1, 2 * ((k + 1) % 5) + 1, 2 * ((k + 1) % 5), 2 * k) for k in range(5)])
    P = []
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2; R = r * 2.0
        P += [(u + R * math.cos(a - .07), v + R * math.sin(a - .07)), (u + R * math.cos(a + .07), v + R * math.sin(a + .07)),
              (u + r * 1.24 * math.cos(a + math.pi / 4), v + r * 1.24 * math.sin(a + math.pi / 4))]
    prism(mat, P, z + h * .89, z + h)


def column(u, v, z, H, r, mat="marble", flutes=0, seg=16, order="corinthian", plinth=True):
    """Attic base, tapering shaft, capital: H in all."""
    b = r * (1.0 if order == "corinthian" else .8); c = r * (2.2 if order == "corinthian" else .8); p = r * .35 if plinth else 0
    if plinth: box(mat, u - r * 1.4, u + r * 1.4, v - r * 1.4, v + r * 1.4, z, z + p)
    lathe(mat, u, v, [(r * 1.36, z + p), (r * 1.40, z + p + b * .18), (r * 1.34, z + p + b * .34), (r * 1.14, z + p + b * .42), (r * 1.12, z + p + b * .55),
                      (r * 1.22, z + p + b * .66), (r * 1.2, z + p + b * .8), (r * 1.06, z + p + b)], seg)
    z0, z1 = z + p + b, z + H - c
    S = [(r, z0, 1), (r * .985, z0 + (z1 - z0) * .33, 1), (r * .93, z0 + (z1 - z0) * .7, 1), (r * .86, z1, 1)]
    lathe(mat, u, v, S, seg, smooth=not flutes, flutes=flutes)
    if order == "corinthian":
        lathe(mat, u, v, [(r * .95, z1 - r * .1), (r * .95, z1 + r * .06)], seg); capital(mat, u, v, z1, c, r * .86, seg)
    else:
        lathe(mat, u, v, [(r * .9, z1), (r * 1.2, z1 + c * .5)], seg); box(mat, u - r * 1.25, u + r * 1.25, v - r * 1.25, v + r * 1.25, z1 + c * .5, z + H)


def slab(mat, P, t, under="wood"):
    """A roof's slope: a quadrangle with its upper face given (anticlockwise from above), t thick downwards."""
    V = list(P) + [(x, y, z - t) for x, y, z in P]; n = len(P)
    add(mat, V[:n], [tuple(range(n))]); add(under, V[n:], [tuple(reversed(range(n)))])
    add("stone" if mat == "tile" else mat, V, [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)])


def gable(u0, u1, v0, v1, z, rise, along="v", over=.5, t=.22, mat="tile", face="marble", ends=(True, True), rake=True):
    """A roof of two slopes over a rectangle, the walls of its ends filled, with raking cornices on them."""
    sw = along == "u"
    if sw: u0, u1, v0, v1 = v0, v1, u0, u1                    # (worked out with the ridge along v, then turned)
    f = (lambda x, y, zz: (y, x, zz)) if sw else (lambda x, y, zz: (x, y, zz))
    m = (u0 + u1) / 2; k = rise / ((u1 - u0) / 2); zo = z - over * k + t * .9; zr = z + rise + t * .9
    fix = (lambda P: list(reversed(P))) if sw else (lambda P: P)
    slab(mat, fix([f(u0 - over, v0 - over, zo), f(m, v0 - over, zr), f(m, v1 + over, zr), f(u0 - over, v1 + over, zo)]), t)
    slab(mat, fix([f(m, v0 - over, zr), f(u1 + over, v0 - over, zo), f(u1 + over, v1 + over, zo), f(m, v1 + over, zr)]), t)
    r = t * .8                                               # the ridge's row of cover tiles
    add(mat, [f(m - r, y, zr - r * .2) for y in (v0 - over, v1 + over)] + [f(m, y, zr + r) for y in (v0 - over, v1 + over)] + [f(m + r, y, zr - r * .2) for y in (v0 - over, v1 + over)],
        [fix([0, 2, 3, 1]), fix([2, 4, 5, 3]), fix([0, 4, 2]), fix([1, 3, 5])])
    for e, (y, s) in zip(ends, ((v0, 1), (v1, -1))):
        if not e: continue
        a, b = y, y + s * .5; V = [f(u0, a, z), f(u1, a, z), f(m, a, z + rise), f(u0, b, z), f(u1, b, z), f(m, b, z + rise)]
        F = [(0, 1, 2), (5, 4, 3), (1, 0, 3, 4), (2, 1, 4, 5), (0, 2, 5, 3)]
        add(face, V, F, flip=(s < 0) != sw)
        if rake:                                             # the mouldings up the gable
            a = y - s * over * .95; b = y + s * .05; h = t * 1.6
            for x0, x1 in ((u0 - over, m), (u1 + over, m)):
                V = [f(x0, a, zo - h), f(x1, a, zr - h), f(x1, a, zr + .04), f(x0, a, zo + .04), f(x0, b, zo - h), f(x1, b, zr - h), f(x1, b, zr + .04), f(x0, b, zo + .04)]
                F = [(0, 1, 2, 3), (7, 6, 5, 4), (4, 5, 1, 0), (3, 2, 6, 7), (4, 0, 3, 7), (1, 5, 6, 2)]
                add(face, V, F, flip=((s < 0) != sw) != (x0 > m))


def entablature(u0, u1, v0, v1, z, h, mat="marble", ceiling="wood", out=.55):
    """Architrave, frieze and cornice as one block over a rectangle; its underside is the ceiling below."""
    box(mat, u0, u1, v0, v1, z, z + h * .34, bottom=ceiling); box(mat, u0 - .06, u1 + .06, v0 - .06, v1 + .06, z + h * .30, z + h * .36)
    box(mat, u0 + .04, u1 - .04, v0 + .04, v1 - .04, z + h * .34, z + h * .68)
    n = max(4, int((v1 - v0) / (h * .16))); w = h * .07                # dentils
    for i in range(n + 1):
        y = v0 + (v1 - v0) * i / n
        for x, s in ((u0, -1), (u1, 1)): box(mat, x, x + s * h * .09, y - w / 2, y + w / 2, z + h * .68, z + h * .76)
    n = max(4, int((u1 - u0) / (h * .16)))
    for i in range(n + 1):
        x = u0 + (u1 - u0) * i / n
        for y, s in ((v0, -1), (v1, 1)): box(mat, x - w / 2, x + w / 2, y, y + s * h * .09, z + h * .68, z + h * .76)
    box(mat, u0 - h * .03, u1 + h * .03, v0 - h * .03, v1 + h * .03, z + h * .67, z + h * .77)
    cornice(rect(u0, u1, v0, v1), z + h * .76, h * .24, out, mat)


def arc(c, r, a0, a1, n):
    return [(c[0] + r * math.sin(a0 + (a1 - a0) * i / n), c[1] + r * math.cos(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def steps(poly_at, n, z0, z1, mat="riser"):
    """A flight: step i covers poly_at(i) (growing smaller) up to its own height."""
    for i in range(n): prism(mat, poly_at(i), z0 - .3, z0 + (z1 - z0) * (i + 1) / n, top="step")


STONES = random.Random(5)


def stone(u0, u1, v0, v1, z0, z1, e=.014):
    """One squared stone with its edges worn off; of four materials, which are the viewer's four shades."""
    X, Y, Z = (u0, u1), (v0, v1), (z0, z1); V, at = [], {}
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                for ax in range(3):              # (a corner is three points, each on one of its faces)
                    d = [e * (1 - 2 * c) for c in (i, j, k)]; d[ax] = 0; at[i, j, k, ax] = len(V); V.append((X[i] + d[0], Y[j] + d[1], Z[k] + d[2]))
    F = []
    for ax in range(3):
        a, b = (ax + 1) % 3, (ax + 2) % 3
        def c(**q): return at[tuple(q[n] for n in "xyz") + (q["f"],)]
        key = lambda p, f: c(**{"xyz"[ax]: p[0], "xyz"[a]: p[1], "xyz"[b]: p[2], "f": f})
        for s in (0, 1):
            f = [key((s, p, q), ax) for p, q in ((0, 0), (1, 0), (1, 1), (0, 1))]; F.append(f if s else f[::-1])
        for p in (0, 1):                         # the edges along ax
            for q in (0, 1):
                f = [key((0, p, q), a), key((1, p, q), a), key((1, p, q), b), key((0, p, q), b)]; F.append(f if p != q else f[::-1])
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1): f = [at[i, j, k, n] for n in range(3)]; F.append(f if (i + j + k) % 2 else f[::-1])
    add(f"block{STONES.randrange(4)}", V, F)


def course(u0, u1, v0, v1, z0, z1, size=.7, e=.014):
    """A course of such stones filling a rectangle, a core of mortar behind their joints."""
    box("mortar", u0 + .02, u1 - .02, v0 + .02, v1 - .02, z0, z1 - .016); J = .002; R = STONES
    def cuts(a, b): n = max(1, round((b - a) / size)); return [a + (b - a) * (i + (R.uniform(-.14, .14) if 0 < i < n else 0)) / n for i in range(n + 1)]
    long = (u1 - u0 >= v1 - v0) != (R.random() < .3); A = cuts(v0, v1) if long else cuts(u0, u1)
    for a, b in zip(A, A[1:]):
        B = cuts(u0, u1) if long else cuts(v0, v1)
        for c, d in zip(B, B[1:]):
            q = (c + J, d - J, a + J, b - J) if long else (a + J, b - J, c + J, d - J); o = [R.uniform(-.003, .003) for _ in range(4)]
            stone(*(x + y for x, y in zip(q, o)), z0 + J / 2, z1 - J / 2, e)


def pedestal(u, v, w, d, z, h, n=3, size=.7):
    """A base of squared stones: a plinth, n courses, a moulding and a coping with rounded edges."""
    course(u - w / 2 - .16, u + w / 2 + .16, v - d / 2 - .16, v + d / 2 + .16, z, z + .26, size * 1.5, .02)
    for i in range(n): course(u - w / 2, u + w / 2, v - d / 2, v + d / 2, z + .26 + (h - .54) * i / n, z + .26 + (h - .54) * (i + 1) / n, size)
    course(u - w / 2 - .06, u + w / 2 + .06, v - d / 2 - .06, v + d / 2 + .06, z + h - .28, z + h - .18, size * 2, .03)
    course(u - w / 2 - .14, u + w / 2 + .14, v - d / 2 - .14, v + d / 2 + .14, z + h - .18, z + h, size * 2, .025)


def statue_base(u, v, w, d, h, z=0, field=False):
    """A statue's base cut from one block of marble, as those of Thugga, Thuburbo Maius and Gigthis: a plinth and
    mouldings (.40 m), the die, a crown of mouldings (.22 m); on its front a field in a moulded frame, .10 m in."""
    wave = lambda a, b, z0, z1, n=7: [(a + (b - a) * (.5 - .5 * math.cos(math.pi * i / n)), z0 + (z1 - z0) * i / n) for i in range(n + 1)]
    R = [(.13, 0), (.13, .20), (.115, .215), (.115, .24)] + wave(.10, .03, .25, .36) + [(.03, .375), (0, .40), (0, h - .22), (.018, h - .205), (.018, h - .19)] + wave(.03, .10, h - .18, h - .09) + [(.12, h - .08), (.12, h - .015), (.11, h)]
    P = [offset(rect(u - w / 2, u + w / 2, v - d / 2, v + d / 2), o) if o else rect(u - w / 2, u + w / 2, v - d / 2, v + d / 2) for o, _ in R]
    V = [(*q, z + k) for p, (_, k) in zip(P, R) for q in p]
    add("base", V, [(4 * i + j, 4 * i + (j + 1) % 4, 4 * i + 4 + (j + 1) % 4, 4 * i + 4 + j) for i in range(len(R) - 1) for j in range(4)] + [tuple(4 * (len(R) - 1) + j for j in range(4))])
    if field:
        y = v - d / 2; F = [(.05, 0), (.053, .012), (.062, .015), (.068, .012)] + [(.07 + .018 * i / 5, .011 - .007 * (.5 - .5 * math.cos(math.pi * i / 5))) for i in range(6)] + [(.092, .007), (.097, .006), (.10, 0)]
        V = [(a, y - o, b) for m, o in F for a, b in ((u - w / 2 + m, z + .40 + m), (u + w / 2 - m, z + .40 + m), (u + w / 2 - m, z + h - .22 - m), (u - w / 2 + m, z + h - .22 - m))]
        add("base", V, [(4 * i + j, 4 * i + (j + 1) % 4, 4 * i + 4 + (j + 1) % 4, 4 * i + 4 + j) for i in range(len(F) - 1) for j in range(4)])


def bollard_statue(u, v, z, h=2.1, base=1.9, w=1.1):
    """A base with its mouldings; the viewer sets the figure on it."""
    statue_base(u, v, w * .9, w * .9, base, z, True)
    STAT.append([u, v, z + base, h])


STAT = []          # statues for the viewer: u, v, z of the foot, height

# ---------------------------------------------------------------------------------------------------------------
# The podium, as the plans have it
BACK, HALF = 48.0, 19.6
CEN = (0, 37.1); REX = 16.1; half = math.asin(12.0 / REX)
EXEDRA = arc(CEN, REX, half, -half, 24)          # from the right (u > 0) to the left
WING_L, WING_R, WING_V, FRONT = -28.8, 31.2, 18.0, -1.3


def podium(poly, gallery=True):
    prism("ashlar", poly, BAND, T, top="paving"); cornice(poly, T - 1.25, .45, .4, "stone"); cornice(poly, BAND - .25, .45, .35, "stone")
    prism("stone", offset(poly, .08), T - .8, T - .02)


ARCHES = [19.6, 23.2, 27.3, 31.4, 35.6, 39.7, 44.1]      # middles of the arches of the lower storey (elevation)


def slit(u, v, du, dv, z0=T - 5.5, z1=T - 4.0, w=.3):
    """A narrow window: a dark face just proud of the wall, which looks towards (du, dv)."""
    a, b = (-dv * w, du * w), (du * .03, dv * .03)
    V = [(u + a[0] + b[0], v + a[1] + b[1], z0), (u - a[0] + b[0], v - a[1] + b[1], z0), (u - a[0] + b[0], v - a[1] + b[1], z1), (u + a[0] + b[0], v + a[1] + b[1], z1)]
    add("dark", V, [(0, 1, 2, 3)], flip=True)


G = "plan"
back = [(HALF, WING_V), (HALF, BACK)] + EXEDRA + [(-HALF, BACK), (-HALF, WING_V)]
podium(back + [(WING_L, WING_V), (WING_L, FRONT), (WING_R, FRONT), (WING_R, WING_V)])
prism("ashlar", rect(WING_L, WING_R, FRONT, WING_V), LOW - 1, BAND)
prism("ashlar", [(HALF - 3.6, WING_V - .5), (HALF - 3.6, BACK - 3.6)] + arc(CEN, REX - 3.6, half * .93, -half * .93, 16) + [(3.6 - HALF, BACK - 3.6), (3.6 - HALF, WING_V - .5)], LOW - 1, BAND)
for s in (1, -1):                                # the arcade of the third state, with the gallery behind it
    wall("ashlar", (s * (HALF - .6), WING_V), (s * (HALF - .6), BACK), 1.2, LOW, BAND, [(v - WING_V, 1.1 if i == 0 else 2.1, 3.5 if i == 0 else 3.85, True) for i, v in enumerate(ARCHES)])
    wall("ashlar", (s * HALF, BACK - .6), (s * 12.0, BACK - .6), 1.2, LOW, BAND, [(3.8, 2.1, 3.85, True)])
    box("stone", s * HALF, s * (HALF + .12), WING_V, ARCHES[0] - .6, LOW + 2.5, LOW + 2.75)
    for a, b in zip(ARCHES, ARCHES[1:] + [BACK + 1.06]): box("stone", s * HALF, s * (HALF + .12), a + 1.06, b - 1.06, LOW + 2.5, LOW + 2.75)
    for v in ARCHES: slit(s * HALF, v, s, 0)
    box("ashlar", s * (HALF - 3.8), s * (HALF - .1), WING_V + .1, WING_V + .5, LOW - 1, BAND)
    slit(s * 15.8, BACK, 0, 1)
A = [half - 2 * half * i / 7 for i in range(8)]
for a, b in zip(A, A[1:]):
    P = [(CEN[0] + (REX - .6) * math.sin(x), CEN[1] + (REX - .6) * math.cos(x)) for x in (a, b)]; m = (a + b) / 2
    wall("ashlar", P[0], P[1], 1.2, LOW, BAND, [(math.dist(*P) / 2, 2.1, 3.85, True)])
    slit(CEN[0] + (REX - .02) * math.sin(m), CEN[1] + (REX - .02) * math.cos(m), math.sin(m), math.cos(m))
for s, e in ((1, WING_R), (-1, WING_L)):         # the wings' sides: low vaulted rooms open outwards
    for v in (3.6, 8.4, 13.2):
        V = [(e + s * .03, v - 1.2, .02), (e + s * .03, v + 1.2, .02)] + [(e + s * .03, v + 1.2 * math.cos(math.pi * i / 10), 2.6 + 1.2 * math.sin(math.pi * i / 10)) for i in range(11)]
        add("dark", V, [tuple(range(len(V)))], flip=s < 0)

# The great stairs: two flights with a landing, the lower one bowed back in the middle round a paved half-moon
CH0, CH1 = 11.3, 13.95
B = "drawing"
for grp in ("plan", "view"):
    G = grp
    for s in (1, -1):
        box("ashlar", s * CH0, s * CH1, -14.0, FRONT, 0, T); cornice(rect(*sorted((s * CH0, s * CH1)), -14.0, FRONT - .42), T - 1.25, .45, .3, "stone")
        box("ashlar", s * CH0, s * CH1, -21.4, -14.0, 0, T - 3.8); cornice(rect(*sorted((s * CH0, s * CH1)), -21.4, -14.45), T - 4.1, .4, .3, "stone")
        for v, w, h in ((-9.2, 1.3, 3.2), (-14.9 - .9, .75, 2.5)):           # the doors in their sides
            V = [(s * (CH1 + .03), v - w, .02), (s * (CH1 + .03), v + w, .02)] + [(s * (CH1 + .03), v + w * math.cos(math.pi * i / 10), h + w * math.sin(math.pi * i / 10)) for i in range(11)]
            add("dark", V, [tuple(range(len(V)))], flip=s < 0)
    Z1 = 4.35; N1, N2 = 15, 15
    bow = lambda u: max(0.0, 1 - (u / 7.6) ** 2)
    us = [-CH0] + [-7.6 + 15.2 * i / 24 for i in range(25)] + [CH0]
    front = lambda i: (lambda u: (-21.3 + 3.1 * bow(u)) * (1 - i / N2) + (-15.3 + 2.3 * bow(u)) * (i / N2))
    steps(lambda i: [(u, front(i)(u)) for u in us] + [(CH0, -9.0), (-CH0, -9.0)], N2, 0, Z1)
    steps(lambda i: rect(-CH0, CH0, -9.9 + 6.3 * i / N1, FRONT + .01), N1, Z1, T)
B = None
box_altar = (-1.8, 1.8, -28.4, -25.9)

# ---------------------------------------------------------------------------------------------------------------
# The temples of the plan and the elevation
G = "plan"
H = 16.7                                         # the columns with base and capital (elevation)
CU = [-12.3, -7.6, -2.85, 2.85, 7.6, 12.3]
for u in CU:
    box("stone", u - 1.15, u + 1.15, -1.15, 1.15, T, T + .55); column(u, 0, T + .55, H - .55, .80, flutes=24, seg=32)
AP = (0, 36.7); RA = 10.7; ha = math.asin(9.05 / RA)
left = [(-11.1, 37.9), (-5.9, 37.9), (-5.4, 39.8), (-7.2, 41.7), (-5.2, 43.8), (-3.4, 41.8), (-1.85, 42.5), (-1.85, 45.4)]
PIERS = [(14.3, 17.6), (19.7, 23.1), (25.3, 28.6), (30.9, 34.2)]
inL = [(-1.9, 12.1), (-12.4, 12.1)]
for a, b in PIERS: inL += [(-12.4, a), (-11.1, a), (-11.1, b), (-12.4, b)]
inL += [(-12.4, 36.6), (-11.1, 36.6)] + left
mir = lambda P: [(-u, v) for u, v in reversed(P)]
outR = [(1.9, 9.4), (11.7, 9.4), (11.7, 4.2), (13.9, 4.2), (13.9, 42.3), (9.05, 42.3)]
prism("dressed", outR + arc(AP, RA, ha, -ha, 24)[1:-1] + mir(outR) + inL + mir(inL), T, T + 13.4)
SQ = outR[:-1]
prism("dressed", SQ + [(5.95, 42.3), (5.95, 37.9), (11.1, 37.9), (11.1, 36.6), (12.4, 36.6), (12.4, 12.1), (1.9, 12.1)], T + 13.4, T + H)
prism("dressed", mir(SQ + [(5.95, 42.3), (5.95, 37.9), (11.1, 37.9), (11.1, 36.6), (12.4, 36.6), (12.4, 12.1), (1.9, 12.1)]), T + 13.4, T + H)
box("dressed", -1.95, 1.95, 9.4, 12.1, T + 7.6, T + H); box("dressed", -6, 6, 37.9, 42.3, T + 12.0, T + H)
B = "conjecture"; prism("marble", arc((0, 37.9), 5.8, math.pi / 2, -math.pi / 2, 16), T + 12.6, T + 13.4); B = None
for s in (1, -1):                                # the great door's frame and leaves (open), the cella's engaged columns
    box("stone", s * 1.9, s * 2.5, 9.1, 9.42, T, T + 8.1)
    B = "conjecture"                             # (the cella's inside)
    box("wood", s * 1.8, s * 1.93, 12.0, 13.8, T + .02, T + 7.5)
    for a, b in PIERS:
        for v in (a + .7, b - .7): column(s * 11.0, v, T, 9.5, .32, flutes=0, seg=12)
        box("marble", s * 10.4, s * 11.3, a - .1, b + .1, T + 9.5, T + 10.5)
    B = None
    for v in (41.7, 37.1, 33.1, 28.8, 24.9, 21.0):   # the buttresses of the third state
        box("dressed", s * 13.85, s * 17.35, v - .5, v + .5, T, T + 14.2)
        V = [(s * 13.85, v - .5, T + 14.2), (s * 17.35, v - .5, T + 14.2), (s * 13.85, v - .5, T + 16.2), (s * 13.85, v + .5, T + 14.2), (s * 17.35, v + .5, T + 14.2), (s * 13.85, v + .5, T + 16.2)]
        add("marble", V, [(0, 1, 2), (5, 4, 3), (1, 4, 5, 2), (0, 2, 5, 3)], flip=s < 0)
    box("dressed", s * 12.9, s * 13.9, 42.2, 44.7, T, T + 14.2)
    for d in (8.4, 27.4, 48):
        a = math.radians(d) * s; c, n = math.cos(a), math.sin(a); P = [(AP[0] + r * n + w * c, AP[1] + r * c - w * n) for r, w in ((RA - .2, -.5), (12.9, -.5), (12.9, .5), (RA - .2, .5))]
        if area(P) < 0: P = P[::-1]
        prism("dressed", P, T, T + 11.6); z = [(x, y, T + 11.59) for x, y in P]; R = [(AP[0] + (RA - .2) * n + w * c, AP[1] + (RA - .2) * c - w * n, T + 13.0) for w in (-.5, .5)]
        O = [(AP[0] + 12.9 * n + w * c, AP[1] + 12.9 * c - w * n, T + 11.59) for w in (-.5, .5)]; I = [(x, y, T + 11.59) for x, y, _ in R]
        add("marble", [O[0], O[1], R[1], R[0], I[0], I[1]], [(0, 1, 2, 3), (0, 3, 4), (1, 5, 2)]); add("marble", [O[0], O[1], R[1], R[0], I[0], I[1]], [(0, 1, 2, 3), (0, 3, 4), (1, 5, 2)], flip=True)
box("stone", -2.8, 2.8, 8.95, 9.45, T + 8.1, T + 8.8)
B = "conjecture"
pedestal(0, 44.1, 2.9, 1.9, T, 1.6, 2, .8)             # Jupiter's base in the middle niche
prism("floor", rect(-12.3, 12.3, 9.5, 37.9), T, T + .04); prism("floor", arc((0, 37.8), 5.6, math.pi / 2, -math.pi / 2, 16), T, T + .04)
B = None
prism("marble", offset(arc(AP, RA, ha, -ha, 24) + [(-9.05, 40), (9.05, 40)], .35), T + 13.0, T + 13.5)
AA = arc(AP, RA + .6, ha * 1.0, -ha * 1.0, 24); apex = (0, 42.2, T + 16.5)
add("tile", [(x, y, T + 13.6) for x, y in AA] + [apex], [(i + 1, i, len(AA)) for i in range(len(AA) - 1)], flip=True)
entablature(-13.6, 13.6, -.75, 42.3, T + H, 3.9, out=.9)
gable(-14.2, 14.2, -1.2, 42.8, T + H + 3.9, 5.2, over=.5, t=.3)
for v in (-1.4, 43.0):
    for u, z in ((0, 5.9), (-14.2, .3), (14.2, .3)): lathe("marble", u, v + (.3 if v < 0 else -.3), [(.5, T + 20.6 + z - .3), (.35, T + 20.9 + z), (.7, T + 21.6 + z), (.2, T + 22.3 + z)], 10)

for s in (1, -1):                                # Juno's and Minerva's (which is which is not known): gables outwards, as the elevation has the eastern one
    a, b = (13.85, 26.3) if s > 0 else (14.0, 26.7); v0, v1 = 5.0, 17.4; h = 10.3; um = 19.8
    wall("dressed", (s * (a + .0), v0 + .5), (s * b, v0 + .5), 1.0, T, T + h, [(um - a, 2.9, 5.4, False)])
    wall("dressed", (s * a, v1 - .5), (s * b, v1 - .5), 1.0, T, T + h); wall("dressed", (s * (b - .5), v0 + .9), (s * (b - .5), v1 - .9), 1.0, T, T + h)
    for v in (5.6, 9.4, 13.2, 17.0): column(s * (b + .02), v, T, h, .52, flutes=20, seg=20)
    for u in (a + 2.2, b - 2.2): box("marble", s * (u - .45), s * (u + .45), v0 - .25, v0 + .05, T, T + h)
    box("stone", s * (um - 1.9), s * (um + 1.9), v0 - .15, v0 + .1, T + 5.4, T + 5.9); [box("stone", s * (um + k * 1.45), s * (um + k * 1.85), v0 - .12, v0 + .1, T, T + 5.4) for k in (1, -1)]
    B = "conjecture"; box("floor", s * a, s * (b - .9), v0 + .6, v1 - .9, T, T + .04); pedestal(s * um, v1 - 1.8, 2.1, 1.3, T, 1.4, 2, .7); B = None
    entablature(*sorted((s * a, s * (b + .5))), v0 - .1, v1 + .1, T + h, 2.3, out=.45)
    gable(*sorted((s * a, s * (b + .7))), v0 - .3, v1 + .3, T + h + 2.3, 2.9, along="u", over=.35, ends=(s < 0, s > 0))
# the vaulted halls north-east of the podium, as pillars of one storey with a terrace (podium's upper level)
for u in (36.2, 40.6, 45.0):
    for v in (.6, 5.4, 10.2): box("ashlar", u - .65, u + .65, v - .65, v + .65, -1, 4.6)
for v in (.6, 5.4, 10.2): wall("ashlar", (31.2, v), (45.6, v), 1.0, -.2, 5.6, [(2.8, 3.0, 4.4, True), (7.2, 3.0, 4.4, True), (11.6, 3.0, 4.4, True)])
box("ashlar", 31.2, 46.0, -.3, 11.0, 5.4, 6.0, top="terrace")

# ---------------------------------------------------------------------------------------------------------------
# The temple of the bird's-eye view
G = "view"
R = rect(-HALF, HALF, FRONT, BACK)
prism("podium", R, LOW - 1, T, top="paving"); cornice(R, T - 5.4, .4, .3, "stone"); cornice(R, T - .45, .4, .25, "stone")
PW = 6.5; WT = .9                                # the precinct's wall above the temple's floor
for s in (1, -1):
    wall("podium", (s * (HALF - WT / 2), FRONT), (s * (HALF - WT / 2), BACK), WT, T, T + PW); skin("dadot", (s * (HALF - WT / 2), 5.8), (s * (HALF - WT / 2), BACK - WT), WT, T, T + PW - .05, side=s)
    wall("podium", (s * HALF, BACK - WT / 2), (s * 9.9, BACK - WT / 2), WT, T, T + PW); skin("dadot", (s * (HALF - WT), BACK - WT / 2), (s * 10.2, BACK - WT / 2), WT, T, T + PW - .05, side=s)
    # the narrow tiled roof along the wall, on columns towards the court
    for i in range(11): column(s * 15.6, 8.6 + 3.65 * i, T, 4.7, .26, "marble", seg=12)
    box("marble", s * 15.3, s * 15.9, 6, BACK - WT, T + 4.7, T + 5.4, bottom="wood")
    z0, z1 = T + 5.5, T + PW + .1; P = [(s * 15.0, 4.5, z0), (s * (HALF + .25), 4.5, z1), (s * (HALF + .25), BACK + .2, z1), (s * 15.0, BACK + .2, z0)]
    slab("tile", P if s > 0 else P[::-1], .2)
    # the front: two wings of portico, columns to the forum and to the court, and the gate's porch between them
    for u in [5.6 + 2.35 * i for i in range(6)]:
        column(s * u, -.6, T, 6.2, .34, seg=14); column(s * u, 5.4, T, 6.2, .34, seg=14)
    box("plaster", s * 18.7, s * HALF, FRONT, 5.8, T, T + 6.2)
    entablature(*sorted((s * 4.62, s * HALF)), FRONT + .25, 5.85, T + 6.2, 1.3, out=.3)
    gable(*sorted((s * 4.62, s * HALF)), FRONT + .1, 6.0, T + 7.5, 1.9, along="u", over=.3, face="marble")
    wall("dadot", (s * 4.2, 2.6), (s * 18.8, 2.6), .6, T, T + 6.2, [(7.3, 1.7, 3.4, False)])
for u in (-4.1, -1.5, 1.5, 4.1): column(u, -.7, T, 7.6, .45, flutes=0, seg=18); column(u, 5.6, T, 7.6, .45, seg=18)
for s in (1, -1): box("dadot", s * 1.9, s * 4.6, 2.2, 3.0, T, T + 7.6)
box("plaster", -1.95, 1.95, 2.2, 3.0, T + 5.4, T + 7.6)
entablature(-4.7, 4.7, -1.25, 6.15, T + 7.6, 1.6, out=.35); gable(-5.0, 5.0, -1.5, 6.4, T + 9.2, 2.2, over=.3)
# the temple: its back wall in line with the precinct's, columns on the front and the sides, an apse behind
TU, TV, TH = 10.2, 24.5, 10.0
box("stone", -TU - .6, TU + .6, TV - .9, BACK - .2, T, T + .9, top="floor"); steps(lambda i: rect(-TU - .6, TU + .6, TV - 2.9 + .4 * i, TV - .85), 5, T, T + .9, "stone")
for u in (-9.4, -5.64, -1.88, 1.88, 5.64, 9.4): column(u, TV, T + .9, TH - .9, .52, flutes=20, seg=20)
for s in (1, -1):
    for i in range(1, 7): column(s * 9.4, TV + 3.45 * i, T + .9, TH - .9, .52, flutes=20, seg=20)
    wall("dressed", (s * 7.0, 31.4), (s * 7.0, BACK), .9, T + .8, T + TH); box("dressed", s * 2, s * 7.2, 31, 31.9, T + .8, T + TH)
    box("dressed", s * 6.5, s * 10.2, BACK - 1, BACK + .02, T, T + TH)
box("dressed", -2.05, 2.05, 31, 31.9, T + 6.4, T + TH); box("dressed", -7, 7, BACK - 1, BACK + .01, T + 4.9, T + TH)
entablature(-9.95, 9.95, TV - .55, BACK + .02, T + TH, 2.2, out=.5); gable(-10.3, 10.3, TV - .9, BACK + .35, T + TH + 2.2, 4.1, over=.4)
RC = 9.4; CC = (0, 47.2); hh = math.asin(min(1, 9.35 / RC))
cyl = arc(CC, RC, math.pi / 2, -math.pi / 2, 28)
prism("podium", cyl + arc(CC, 6.4, -math.pi / 2, math.pi / 2, 20), T + .9, T + 5.2); prism("podium", cyl, LOW - 1, T + .9, top="floor")
prism("podium", cyl, T + 4.9, T + 5.2, bottom="wood")
cornice(cyl, T + 5.1, .7, .45, "marble"); cornice(cyl, T - 5.4, .4, .3, "stone")
CY = arc(CC, RC + .55, math.pi / 2, -math.pi / 2, 28)
add("tile", [(x, y, T + 5.85) for x, y in CY] + [(0, BACK - .1, T + 10.0)], [(i + 1, i, len(CY)) for i in range(len(CY) - 1)], flip=True)
for d in (-72, -26, 26, 72):
    a = math.radians(d); c, n = math.cos(a), math.sin(a)
    for r, z, w in ((11.4, T - 4.6, .95), (10.5, T + 3.4, .75)):
        P = [(CC[0] + q * n + x * c, CC[1] + q * c - x * n) for q, x in ((RC - .3, -w), (r, -w), (r, w), (RC - .3, w))]; prism("podium", P, LOW - 1, z); prism("stone", offset(P, .12), z, z + .3)
pedestal(0, 15.7, 2.5, 1.9, T, 1.3, 2, .8)              # an altar in the court, and the bench the view draws at its side
prism("stone", arc((-11.6, 12.5), 2.4, math.pi, 2 * math.pi, 14) + arc((-11.6, 12.5), 1.8, 2 * math.pi, math.pi, 14), T, T + .8)
V = [(-HALF - .03, 4.2, .02), (-HALF - .03, 6.2, .02)] + [(-HALF - .03, 5.2 + math.cos(math.pi * i / 10), 2.8 + math.sin(math.pi * i / 10)) for i in range(11)]
add("dark", V, [tuple(range(len(V)))], flip=True)

# The court with arches on the temple's north-east
CF = -3.2; C0, C1, D0, D1 = HALF, 57.0, -5.3, BACK; CT = 4.4; W = 6.5
for a, b, hs in (((C1 - .5, D0), (C1 - .5, D1), []), ((C0, D1 - .5), (C1, D1 - .5), [(26.5, 1.8, 3.2, True)])): wall("plaster", a, b, 1.0, CF, CT, hs)
box("plaster", C0, C1, D1 - 1, D1, LOW - 1, CF); box("plaster", C1 - 1, C1, D0, D1, LOW - 1, CF); box("plaster", C0, C1, D0, D0 + .8, LOW - 1, CT)
iu0, iu1, iv0, iv1 = C0 + W, C1 - W - 1, D0 + W, D1 - W - 1
for a, b in (((iu0, iv0), (iu1, iv0)), ((iu1, iv0), (iu1, iv1)), ((iu1, iv1), (iu0, iv1)), ((iu0, iv1), (iu0, iv0))):
    L = math.dist(a, b); n = int(L // 4.6); wall("plaster", a, b, .9, CF, CT, [(L * (i + .5) / n, 2.3, 4.6, True) for i in range(n)])
for r in (rect(C0, C1, D0, iv0 + .45), rect(C0, C1, iv1 - .45, D1), rect(C0, iu0 + .45, iv0, iv1), rect(iu1 - .45, C1, iv0, iv1)): prism("stone", r, CT - .5, CT, top="terrace", bottom="wood")
for r in (rect(C0, C1, D1 - .4, D1), rect(C1 - .4, C1, D0, D1)): prism("plaster", r, CT, CT + .9)
box("paving", C0, C1, D0, D1, CF - .4, CF)
for i in range(9): box("stone", 29.1, 31.9, D1 - .02, D1 + .4 * (9 - i), LOW - .5, LOW + (CF - LOW) * (i + 1) / 9)
# The peristyle against the podium's south-west side
p0, p1, r0, r1 = -51.0, -HALF, 18.5, BACK; Z = LOW; ph = 5.4
for a, b in (((p0 + .3, r0), (p0 + .3, r1)), ((p0, r1 - .3), (p1, r1 - .3)), ((p0, r0 + .3), (p1, r0 + .3))): wall("plaster", a, b, .6, Z - 1, Z + ph)
q0, q1, s0, s1 = p0 + 6, p1 - 6, r0 + 6, r1 - 6
for a, b in (((q0, s0), (q1, s0)), ((q1, s0), (q1, s1)), ((q1, s1), (q0, s1)), ((q0, s1), (q0, s0))):
    L = math.dist(a, b); n = int(L // 2.6); wall("plaster", a, b, .5, Z, Z + ph, [(L * (i + .5) / n, 1.7, 3.6, True) for i in range(n)])
m = 3.0; e = .45; zt = Z + ph + 1.5; ze = Z + ph + .05
O = [(p0 - e, r0 - e), (p1, r0 - e), (p1, r1 + e), (p0 - e, r1 + e)]; M = [(p0 + m, r0 + m), (p1 - m, r0 + m), (p1 - m, r1 - m), (p0 + m, r1 - m)]; I = [(q0 + e, s0 + e), (q1 - e, s0 + e), (q1 - e, s1 - e), (q0 + e, s1 - e)]
for i in range(4):
    j = (i + 1) % 4; slab("tile", [(*O[i], ze), (*O[j], ze), (*M[j], zt), (*M[i], zt)], .18); slab("tile", [(*M[i], zt), (*M[j], zt), (*I[j], ze), (*I[i], ze)], .18)
box("paving", q0, q1, s0, s1, Z - .3, Z + .05); box("stone", q0 + 4, q1 - 4, s0 + 4, s1 - 4, Z, Z + .5, top="water")

# ---------------------------------------------------------------------------------------------------------------
# The forum
G = "forum"
F0, F1, B0, B1 = -45.0, 53.0, -62.0, -12.0; D = 7.0; CH = 5.4; EN = .9; EAVE = CH + EN; RISE = 2.0
prism("paving", rect(F0 - D, F1 + D, B0 - D, -1.0), -.6, 0)


def row(u0, v0, u1, v1, n, skip=None):
    for i in range(n + 1):
        u, v = u0 + (u1 - u0) * i / n, v0 + (v1 - v0) * i / n
        if not (skip and skip(u, v)): column(u, v, .0, CH, .33, "marble", seg=14)


def anta(u, v, w=.8):
    """The end of a wall in line with the columns: a square pier with a base and a capital of mouldings."""
    q = lambda d: rect(u - w / 2 - d, u + w / 2 + d, v - w / 2 - d, v + w / 2 + d)
    prism("marble", q(0), 0, CH)
    for d, a, b in ((.10, 0, .14), (.06, .14, .26), (.03, .26, .33), (.03, CH - .56, CH - .50), (.04, CH - .30, CH - .2), (.08, CH - .2, CH - .1), (.12, CH - .1, CH)): prism("marble", q(d), a, b)


row(F0, B0, F0, B1, 17); row(F1, B0, F1, B1, 17, lambda u, v: v < B0 + .1)         # the two ends
row(F0 + 2.95, B1, -20.6, B1, 7, lambda u, v: u > -20.7); row(20.6, B1, F1 - 2.95, B1, 10, lambda u, v: u < 20.7)      # beside the temple
row(F0 + 2.95, B0, -12.1, B0, 10)                                               # the far side's open part
for u, v in ((-20.5, B1), (20.5, B1), (F1, B0), (-9.1, B0)): anta(u, v)
for x0, x1, y0, y1, al in ((F0 - D, F0 + .35, B0 - D, -5.6, "v"), (F1 - .35, F1 + D, B0 - D, -5.6, "v"), (F0 - D, -20.2, B1 - .35, -5.6, "u"), (20.2, F1 + D, B1 - .35, -5.6, "u"), (F0 - D, F1 + D, B0 - D, B0 + .35, "u")):
    gable(x0, x1, y0, y1, EAVE, RISE, along=al, over=.45, face="plaster", t=.2)
beam = lambda a, b, c, d: (box("marble", a, b, c, d, CH, EAVE, bottom="wood"), box("marble", a - .12, b + .12, c - .12, d + .12, EAVE - .22, EAVE))
beam(F0 - .35, F0 + .35, B0 - .3, B1 + .3); beam(F1 - .35, F1 + .35, B0 - .3, B1 + .3); beam(F0, -20.2, B1 - .35, B1 + .35); beam(20.2, F1, B1 - .35, B1 + .35); beam(F0, F1, B0 - .35, B0 + .35)
for a, b, hs in (((F0 - D + .35, B0 - D), (F0 - D + .35, -5.6), [(12, 2.4, 3.8, False)]), ((F1 + D - .35, B0 - D), (F1 + D - .35, -5.6), []), ((F0 - D, -5.95), (-20.2, -5.95), [(8, 2.4, 3.8, False)]),
                 ((20.2, -5.95), (F1 + D, -5.95), []), ((F0 - D, B0 - D + .35), (F1 + D, B0 - D + .35), [])):
    wall("plaster", a, b, .7, -2, EAVE, [(s, w, h + 2, k) for s, w, h, k in hs]); mu, mv = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    skin("dado", a, b, .7, 0, EAVE - .02, hs, 1 if (b[0] - a[0]) * ((B0 + B1) / 2 - mv) - (b[1] - a[1]) * ((F0 + F1) / 2 - mu) > 0 else -1)
for s in (1, -1): wall("plaster", (s * 20.5, B1 - .3), (s * 20.5, -5.7), .6, 0, EAVE); skin("dado", (s * 20.5, B1 - .3), (s * 20.5, -6.3), .6, 0, EAVE - .02, side=-s)
for u in [24 + 4.2 * i for i in range(8)]: slit(u, -5.6, 0, 1, 4.6, 5.4, .22)
# the far side's closed part: three gates with gables, small windows between them, two steps along it
GATES = [45.5, 20.0, -5.5]
GH = [(g + 9.0, 2.6, 4.2, False) for g in GATES]; wall("plaster", (-9.0, B0), (F1, B0), .7, 0, CH, GH); skin("dado", (-9.0, B0), (F1, B0), .7, 0, CH - .02, GH)
for g in GATES:
    for s in (1, -1): column(g + s * 1.9, B0 + 1.2, 0, 5.4, .3, seg=14); box("marble", g + s * 1.6, g + s * 2.2, B0 + .3, B0 + .5, 0, 5.4)
    entablature(g - 2.4, g + 2.4, B0 + .3, B0 + 1.6, 5.4, .95, out=.25); gable(g - 2.6, g + 2.6, B0 - 3.4, B0 + 1.75, 6.35, 1.3, over=.2, ends=(False, True), t=.16)
for a, b in zip(GATES[1:], GATES[:-1]):
    for i in range(1, 6): slit(a + (b - a) * i / 6, B0 + .38, 0, 1, 3.4, 4.2, .25)
for i in range(2): box("stone", F0 + .7, F1 - .7, B0 + 2.2 - .5 * i, B0 - .35, -.05, .16 * (i + 1))
prism("floor", rect(F0 - D, F1 + D, B0 - D, B0 + .3), -.1, .32)
# the basilica behind it: a nave raised on its windows, aisles round it
bu0, bu1, bv0, bv1 = -5.0, 45.0, -93.0, -69.3
wall("dado", (bu0, bv0 + .4), (bu1, bv0 + .4), .8, -2, 7.2); wall("dado", (bu0 + .4, bv0), (bu0 + .4, bv1), .8, -2, 7.2); wall("dado", (bu1 - .4, bv0), (bu1 - .4, bv1), .8, -2, 7.2)
n0, n1, w0, w1 = bu0 + 5.5, bu1 - 5.5, bv0 + 5.5, bv1 - 4.5
box("plaster", n0, n1, w0, w1, 0, 12.6)
for P in ([(bu0 - .4, bv0 - .4, 7.1), (bu1 + .4, bv0 - .4, 7.1), (n1, w0, 9.0), (n0, w0, 9.0)], [(bu1 + .4, bv0 - .4, 7.1), (bu1 + .4, bv1 + .2, 7.1), (n1, w1, 9.0), (n1, w0, 9.0)],
          [(bu1 + .4, bv1 + .2, 7.1), (bu0 - .4, bv1 + .2, 7.1), (n0, w1, 9.0), (n1, w1, 9.0)], [(bu0 - .4, bv1 + .2, 7.1), (bu0 - .4, bv0 - .4, 7.1), (n0, w0, 9.0), (n0, w1, 9.0)]): slab("tile", P, .2)
for i in range(13):
    u = n0 + (n1 - n0) * (i + .5) / 13; slit(u, w1, 0, 1, 10.0, 11.6, .4); slit(u, w0, 0, -1, 10.0, 11.6, .4)
cornice(rect(n0, n1, w0, w1), 12.2, .45, .35, "stone"); gable(n0, n1, w0, w1, 12.6, 4.2, along="u", over=.6, face="plaster", t=.25)
# the cistern closing the forum on the east: its outline is OSM's (way 97379923), its height assumed
CIS = [(63.4, -19.5), (68.4, -70.9), (74.9, -70.3), (75.7, -79.2), (92.3, -77.6), (86.4, -17.3)]
B = "map-outline"
prism("ashlar", CIS, -5, 4.6, top="terrace"); cornice(CIS, 4.2, .4, .25, "stone")
inner = offset(CIS, -.7)
for a, b in zip(offset(CIS, -.35), offset(CIS, -.35)[1:] + offset(CIS, -.35)[:1]): wall("ashlar", a, b, .7, 4.5, 5.6)
for i in range(1, 6):                                                        # the vaults' joints on its roof, as the view draws them
    t = i / 6; a, b = [(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t) for p, q in (((64.4, -20.5), (68.9, -70)), ((85.4, -18.4), (90.6, -72)))]
    wall("stone", a, b, .35, 4.55, 4.75)
B = None
# monuments: the altar before the stairs, statues, the bases of the two equestrian statues, the half-round bench
pedestal(0, -27.15, 3.6, 2.5, 0, 1.65, 2, .95)
B = "conjecture"                                  # (the inscriptions' places are supposed)
for p in json.loads((ROOT / "web/data/sites/uthina/buildings/capitolium/inscriptions.json").read_text())["panels"]: statue_base(*p["base"], field="slab" not in p)      # (their statues lost)
B = None
for u, v in ((31, -55.5), (24.5, -55.5), (-37, -54)): bollard_statue(u, v, 0, 2.0, 2.4)
for u, v, w in ((43, -52, 1), (-33, -22, 1)): pedestal(u, v, 4.0, 1.9, 0, 2.15, 3, .95)
X0 = (-28, -56.5)
for k in range(3): prism("marble", arc(X0, 4.2 - .45 * k, -math.pi / 2, math.pi / 2, 18) + arc(X0, 2.4 + .1 * k if k < 2 else 3.0, math.pi / 2, -math.pi / 2, 18), 0, (.3, .55, 1.3)[k])

# ---------------------------------------------------------------------------------------------------------------
# The ground. Round the buildings as they ask for it: level at the forum, lower behind the temple (elevation). Beyond,
# the land as the atlas has it (scripts/capitol_terrain.py), the one passing into the other over some 40 m. The forum's
# height above the sea, SEA, is the one that leaves the least between the two.
smooth = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(min(1, max(0, (x - a) / (b - a))))
LAND = json.loads((ROOT / "scripts/blender/uthina_terrain.json").read_text())
busy = [(-57, 100, -100, 3), (-56, 62, -16, 56), (-34, 34, 40, 64)]


def land(u, v):
    q = LAND["step"]; n = len(LAND["near"]); x, y = (min(n - 1.001, max(0, (k + LAND["half"]) / q)) for k in (u, v)); i, j = int(x), int(y); x -= i; y -= j; N = LAND["near"]
    return (N[j][i] * (1 - x) + N[j][i + 1] * x) * (1 - y) + (N[j + 1][i] * (1 - x) + N[j + 1][i + 1] * x) * y


def made(u, v):                                      # (a bank behind the forum, easing out to the sides)
    return -.12 + (LOW + .12) * smooth(9, 19 + 1.1 * max(0, abs(u - 6) - 52), v)


off = lambda u, v: min(math.hypot(max(a - u, 0, u - b), max(c - v, 0, v - d)) for a, b, c, d in busy)
D_ = sorted(land(u, v) - made(u, v) for u in range(-57, 101, 4) for v in range(-100, 65, 4) if off(u, v) == 0)
SEA = round(D_[len(D_) // 2], 1)
print("forum at", SEA, "m above the sea; land less made ground, on the site:", [round(D_[int(len(D_) * k)] - SEA, 1) for k in (0, .1, .25, .75, .9, .999)])


def ground(u, v):
    k = smooth(2, 42, off(u, v)); return made(u, v) * (1 - k) + (land(u, v) - SEA) * k


G = "ground"
xs = sorted({*range(-420, -108, 12), *[-108 + 3 * i for i in range(82)], *range(138, 421, 12), C0 + .3, C1 - .3}); ys = sorted({*range(-420, -144, 12), *[-144 + 3 * i for i in range(89)], *range(123, 421, 12), D0 + .3, D1 - .3})
hid = lambda u, v: (F0 - D + 3 < u < F1 + D - 3 and B0 - D + 3 < v < -4)
GV = [(x, y, ground(x, y) - (1.2 if hid(x, y) else 0)) for y in ys for x in xs]; nx = len(xs); GF = {"ground": [], "plan": []}
for j in range(len(ys) - 1):
    for i in range(nx - 1):                      # (within the view's court the ground belongs to the other restoration)
        GF["plan" if C0 < xs[i] and xs[i + 1] < C1 and D0 < ys[j] and ys[j + 1] < D1 else "ground"].append((j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i))
B = "terrain"
for G, F in GF.items(): add("earth", GV, F, True)
B = None
# The land to the horizon, in two parts (positions are stored in 16 bits a part), sunk by the earth's curve less the
# air's refraction. The viewer draws it first, behind everything, so that it may run on under the near ground.
RG = LAND["rings"]; NA = len(LAND["far"][0]); cut = next(i for i, r in enumerate(RG) if r > 2600)
for G, a, b in (("far1", 0, cut), ("far2", cut, len(RG) - 1)):
    V = [(RG[i] * math.sin(t), RG[i] * math.cos(t), max(0, LAND["far"][i][j]) - SEA - RG[i] ** 2 * .87 / 12742000) for i in range(a, b + 1) for j in range(NA) for t in [math.radians(j * 360 / NA - BEARING)]]
    add("land", V, [(i * NA + (j + 1) % NA, i * NA + j, (i + 1) * NA + j, (i + 1) * NA + (j + 1) % NA) for i in range(b - a) for j in range(NA)], True, flip=True)

# Houses round about: none of these is known; blocks of the kind the view fills the town with
G = "town"; rnd = random.Random(7)


def house(u, v, w, d):
    z = min(ground(u, v), ground(u + w, v), ground(u, v + d), ground(u + w, v + d)); top = max(ground(u, v), ground(u + w, v + d)) + rnd.uniform(3.2, 6.2); k = rnd.random()
    if k < .5 or min(w, d) < 9:
        box("house", u, u + w, v, v + d, z - .5, top); gable(u, u + w, v, v + d, top, min(w, d) * .16, along="u" if w > d else "v", over=.3, t=.14, mat="housetile", face="house", rake=False)
    elif k < .62:
        box("house", u, u + w, v, v + d, z - .5, top, top="terrace"); r = offset(rect(u, u + w, v, v + d), -.15)
        for a, b in zip(r, r[1:] + r[:1]): wall("house", a, b, .3, top, top + .7)
    else:                                            # four wings round a small court
        t = min(w, d) * .31; box("terrace", u + t, u + w - t, v + t, v + d - t, z - .5, max(z, top - 4.2))
        for a, b, c, e, al in ((u, u + w, v, v + t, "u"), (u, u + w, v + d - t, v + d, "u"), (u, u + t, v, v + d, "v"), (u + w - t, u + w, v, v + d, "v")):
            h = top - (0 if al == "u" else .5); box("house", a, b, c, e, z - .5, h); gable(a, b, c, e, h, t * .17, along=al, over=.25, t=.14, mat="housetile", face="house", rake=False)
    for s in range(rnd.randint(1, 4)):
        slit(u + w * rnd.uniform(.15, .85), v + d, 0, 1, top - 1.6, top - .9, .22); slit(u + w * rnd.uniform(.15, .85), v, 0, -1, top - 1.6, top - .9, .22)


v = -150
while v < 112:
    d = rnd.uniform(10, 16); u = -128
    while u < 152:
        w = rnd.uniform(9, 18)
        if not any(u < b + 2 and u + w > a - 2 and v < e + 2 and v + d > c - 2 for a, b, c, e in busy) and math.hypot(u + w / 2 - 12, (v + d / 2 + 18) * 1.05) < 138 and rnd.random() < .95: house(u, v, w, d)
        u += w + rnd.choice((.6, 1.2, 4.5))
    v += d + rnd.choice((2.2, 4.5, 5))

# ---------------------------------------------------------------------------------------------------------------
root = bpy.data.objects.new("root", None); bpy.context.collection.objects.link(root); root.rotation_euler = (0, 0, -math.radians(BEARING))
EMP = {}
tri = 0
for (g, mat, sm, bs), (V, F) in BUF.items():
    if g not in EMP: EMP[g] = bpy.data.objects.new(g, None); bpy.context.collection.objects.link(EMP[g]); EMP[g].parent = root
    me = bpy.data.meshes.new(f"{g}{'' if bs == BASIS[g] else '-' + bs}_{mat}" + ("_s" if sm else "")); me.from_pydata(V, [], F); me.materials.append(MAT[mat]); me.polygons.foreach_set("use_smooth", [sm] * len(me.polygons))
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
    if e["type"] != "way" or not (e.get("tags") or {}): continue
    g = [(p["lon"], p["lat"]) for p in e["geometry"]] if "geometry" in e else [nodes[k] for k in e["nodes"] if k in nodes]
    P = [(round((a - ORIGIN[0]) * KX, 2), round((b - ORIGIN[1]) * KY, 2)) for a, b in g]
    if min(math.hypot(*p) for p in P) > 130: continue
    Q = P[:1]                                        # laid on the ground, a point at least every 8 m
    for p, q in zip(P, P[1:]): n = max(1, math.ceil(math.dist(p, q) / 8)); Q += [(p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n) for i in range(1, n + 1)]
    c, n = math.cos(math.radians(BEARING)), math.sin(math.radians(BEARING))
    lines.append({"way": e["id"], "xyz": [round(k, 2) for x, y in Q if math.hypot(x, y) < 420 for k in (x, y, ground(x * c - y * n, x * n + y * c))]})
sc = bpy.context.scene
sc["origin_lonlat"] = ORIGIN; sc["bearing"] = BEARING; sc["temple_floor"] = T; sc["sea"] = SEA; sc["statues"] = [c for s in STAT for c in s]
sc["osm"] = json.dumps(lines)
bpy.ops.export_scene.gltf(filepath=str(OUT), export_format="GLB", export_yup=True, export_materials="EXPORT", export_normals=True, export_texcoords=True, export_extras=True,
                          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                          export_draco_position_quantization=16, export_draco_normal_quantization=10, export_draco_texcoord_quantization=16)
print("wrote", OUT, OUT.stat().st_size, "bytes,", tri, "triangles", ORIGIN)
