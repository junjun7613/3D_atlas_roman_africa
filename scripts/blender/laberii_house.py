"""The House of the Laberii at Uthina as a 3D model, from the walls and columns traced off Gauckler's plan
(scripts/data/laberii_plan.json, made by scripts/laberii_plan.py). Writes web/data/sites/uthina/buildings/laberii/model/laberii.glb.

What comes from the plan: the walls' lines and thickness, the doorways, the columns and piers, the court's
colonnade, the basin (47). What is assumed (no elevation survives; values usual for houses of Roman Africa):
WALL_H, the columns' order and height, the architrave, the roofs (flat terraces: over the wings on the walls, lower over the porticoes on the beams the columns carry; the
small colonnaded courts open in the middle), the beams on the inner rows of columns with walling above them up to
the roof, the single piers built up to the roof, the floor and court levels, and the two south columns of the
colonnade the plan leaves out (scripts/laberii_plan.py).

Axes: Blender x east, y north, z up (glTF x east, y up, z south). Origin: the plan point placed on the site
(origin_lonlat); walls and floor reach BASE m below it, for the slope of the ground.
Run: /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python scripts/blender/laberii_house.py
A proposal beside it: … laberii_house.py -- --plan FILE --out GLB (scripts/laberii_plan.py --open)
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy

ROOT = Path(__file__).resolve().parent.parent.parent
_a = argparse.ArgumentParser()
_a.add_argument("--plan", type=Path, default=ROOT / "scripts" / "data" / "laberii_plan.json")
_a.add_argument("--out", type=Path, default=ROOT / "web/data/sites/uthina/buildings/laberii/model/laberii.glb")
_args = _a.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
P, OUT = json.loads(_args.plan.read_text()), _args.out
if "proposal" in P and _args.out == _a.get_default("out"):
    raise SystemExit("this plan is a proposal: give it an --out of its own")

WALL_H = 4.8        # walls above the floor (one storey)
FLOOR = 0.1         # floor of the rooms and porticoes
COURT = -0.25       # the open court, below the stylobate
BASE = 3.0          # walls and floor reach down this far below the origin
COL = {"plinth": (0.62, 0.2), "base": 0.12, "shaft": 3.0, "r0": 0.22, "r1": 0.19, "echinus": 0.18, "abacus": (0.6, 0.12)}
ARCH = (0.45, 0.42)  # architrave depth, height
ROOF_T = 0.3        # the wings' terrace roofs on the walls (beams, boards, mortar and an opus signinum skin)
LOW_T = 0.26        # the porticoes' roofs, on the beams over the columns
PORTICO_OVER = 0.35
DOOR_H = 2.8         # doorways: walling above this (the lintel and the wall over it)
SINK = 0.03          # parts that meet another reach this far into it: no two faces share a plane (they flicker)
WALL_TOP = WALL_H + SINK   # walls reach into the roof slab that rests on them
STEP_T = 0.35        # the wall rising from the porticoes' roofs to the wings' roofs, all round the lower roofs
TUCK = 0.3           # the lower roofs reach this far under the wings' roofs  # the portico roof's edge beyond the architrave's axis, over the court

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)


def material(name, rgb, rough=0.85):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*[c ** 2.2 for c in rgb], 1)
    b.inputs["Roughness"].default_value = rough
    return m


M = {
    "wall": material("wall", (0.86, 0.80, 0.70)),        # lime plaster over rubble
    "stone": material("stone", (0.90, 0.87, 0.80), 0.6),  # columns, architrave
    "floor": material("floor", (0.83, 0.76, 0.64)),       # stands for the mosaics (not drawn yet)
    "court": material("court", (0.62, 0.55, 0.42)),
    "roof": material("roof", (0.76, 0.64, 0.55)),          # opus signinum terrace
    "basin_stone": material("basin_stone", (0.83, 0.77, 0.66), 0.8),   # the fountain's kerb: limestone
    "signinum": material("signinum", (0.72, 0.54, 0.45), 0.8),         # its lining: mortar with crushed brick
    "water": material("water", (0.30, 0.47, 0.55), 0.15),
    "wood": material("wood", (0.66, 0.53, 0.40)),          # the roofs' underside: rafters and boards
    "door": material("door", (0.45, 0.30, 0.18), 0.7),      # the street door's leaves
    "bronze": material("bronze", (0.55, 0.38, 0.20), 0.4),
    "linen": material("linen", (0.62, 0.12, 0.11), 0.95),   # curtains (vela): plain red
    "band": material("band", (0.58, 0.14, 0.12), 0.95),
}
for k in ("linen", "band"):
    M[k].use_backface_culling = False


def prism(name, rings, z0, z1, mat):
    """A solid from polygon rings (the first outer, the rest holes) between z0 and z1, via a filled 2D curve."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "2D"
    cu.fill_mode = "BOTH"
    cu.extrude = (z1 - z0) / 2
    for r in rings:
        sp = cu.splines.new("POLY")
        sp.points.add(len(r) - 1)
        for p, (x, y) in zip(sp.points, r):
            p.co = (x, y, 0, 1)
        sp.use_cyclic_u = True
    ob = bpy.data.objects.new(name, cu)
    ob.location.z = (z0 + z1) / 2
    bpy.context.collection.objects.link(ob)
    cu.materials.append(mat)
    return ob


def to_mesh(obs, name):
    """Curves to meshes, joined into one object."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.convert(target="MESH")
    if len(obs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data)
    bm.free()
    return o


def inset(rect, d):
    """A rectangle (4 corners) moved inwards by d along both of its axes."""
    a, b, c, dd = rect
    ux, uy = (b[0] - a[0], b[1] - a[1]); lu = math.hypot(ux, uy); ux, uy = ux / lu, uy / lu
    vx, vy = (dd[0] - a[0], dd[1] - a[1]); lv = math.hypot(vx, vy); vx, vy = vx / lv, vy / lv
    return [(a[0] + (ux + vx) * d, a[1] + (uy + vy) * d), (b[0] + (-ux + vx) * d, b[1] + (-uy + vy) * d),
            (c[0] + (-ux - vx) * d, c[1] + (-uy - vy) * d), (dd[0] + (ux - vx) * d, dd[1] + (uy - vy) * d)]


def under_wood(o):
    """A roof slab: faces looking down are the wooden ceiling, the rest the terrace."""
    o.data.materials.append(M["wood"])
    for f in o.data.polygons:
        if f.normal.z < -0.5:
            f.material_index = 1


def beams(bm, line, z0, h, d, ext=0.0):
    """Boxes d wide and h high from z0 along a polyline (closed when its first point is repeated at the end). No two
    boxes overlap (coplanar faces in one place flicker): at each joint the box before reaches over the joint by d/2,
    the box after starts d/2 short of it; the open ends reach out by ext."""
    closed = line[0] == line[-1]
    segs = list(zip(line, line[1:]))
    for i, (a, b) in enumerate(segs):
        e0 = -d / 2 if (i > 0 or closed) else ext
        e1 = d / 2 if (i < len(segs) - 1 or closed) else ext
        L0 = math.hypot(b[0] - a[0], b[1] - a[1])
        ux, uy = (b[0] - a[0]) / L0, (b[1] - a[1]) / L0
        s0, s1 = -e0, L0 + e1                      # along the segment from a
        cx, cy, L = a[0] + ux * (s0 + s1) / 2, a[1] + uy * (s0 + s1) / 2, s1 - s0
        ang = math.atan2(uy, ux)
        for v in bmesh.ops.create_cube(bm, size=1)["verts"]:
            x, y, z = v.co.x * L, v.co.y * d, v.co.z * h + z0 + h / 2
            v.co = (cx + x * math.cos(ang) - y * math.sin(ang), cy + x * math.sin(ang) + y * math.cos(ang), z)


def mesh_obj(name, bm, mat, basis):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    o = bpy.data.objects.new(name, me); o["basis"] = basis
    bpy.context.collection.objects.link(o)
    return o


def ccw(r):
    s = sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r)))
    return r if s > 0 else r[::-1]


# The walls' faces marked for the decoration the viewer paints on them (web/model.html): which room each looks into
# (room_map of the plan script), and where along its stretch of wall it lies. A stretch ("run") is a wall as seen from
# one room, from corner to corner or to an opening: the panels are laid out over it. Two texture coordinate sets:
#   uv0 = (metres along the run, the run's length), uv1 = (room index, flags);
# flags: 1 the run starts at an opening, 2 ends at one, 4 walling over a doorway. Room 0 outside, DOOR a reveal.
RM = P["room_map"]
DOOR = RM["door"]
RGRID = [[k for k, n in zip(r[::2], r[1::2]) for _ in range(n)] for r in RM["rows"]]


def room_at(e, n):
    s = RM["px_per_m"]
    x = RM["at_px"][0] + (e * RM["right"][0] + n * RM["right"][1]) * s - RM["x0"]
    y = RM["at_px"][1] - (e * RM["up"][0] + n * RM["up"][1]) * s - RM["y0"]
    i, j = int(math.floor(y)), int(math.floor(x))
    return RGRID[i][j] if 0 <= i < len(RGRID) and 0 <= j < len(RGRID[0]) else 0


OFF = 0.16           # how far off a face its room is looked up (the traced faces waver by up to 9 cm)
FACES = {}           # (the middle of a face on the ground, the way it looks) → (s0, s1, length, room, flags) on its edge


def outward(a, b):
    L = math.hypot(b[0] - a[0], b[1] - a[1])
    return (b[1] - a[1]) / L, -(b[0] - a[0]) / L     # right of the edge: outside a ring that goes round to the left


def split_rooms(ring):
    """The ring with points put in where the room its edges look into changes (a wall passing several rooms)."""
    out = []
    for a, b in zip(ring, ring[1:] + ring[:1]):
        out.append(a)
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        if L < 0.5:
            continue
        nx, ny = outward(a, b)
        at = lambda t: room_at(a[0] + (b[0] - a[0]) * t + nx * OFF, a[1] + (b[1] - a[1]) * t + ny * OFF)
        N = int(L / 0.1)
        ks = [at((i + 0.5) / N) for i in range(N)]
        last = 0
        for i in range(1, N):
            if ks[i] != ks[i - 1] and i - last >= 3 and N - i >= 3:
                t = i / N
                out.append([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]); last = i
    return out


def mark_runs(rings, flag=0):
    """The rings (first outer, then holes) split at the rooms' limits; their runs written to FACES."""
    done = []
    for k, r in enumerate(rings):
        r = ccw([list(p) for p in r])
        if k:
            r = r[::-1]                              # a hole goes round the other way: its outside is the hole
        r = split_rooms(r)
        done.append(r)
        n = len(r)
        E = []
        for i in range(n):
            a, b = r[i], r[(i + 1) % n]
            L = math.hypot(b[0] - a[0], b[1] - a[1]); nx, ny = outward(a, b)
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            votes = [room_at(a[0] + (b[0] - a[0]) * t + nx * OFF, a[1] + (b[1] - a[1]) * t + ny * OFF) for t in (0.2, 0.35, 0.5, 0.65, 0.8)]
            E.append({"m": (mx, my), "n": (nx, ny), "L": L, "room": max(set(votes), key=votes.count), "ang": math.atan2(b[1] - a[1], b[0] - a[0])})
        turn = lambda p, q: abs((p["ang"] - q["ang"] + math.pi) % (2 * math.pi) - math.pi)
        # runs: edges of one room with no corner between them; the small steps of the tracing (under 0.2 m) are
        # passed over when the wall goes on the same way behind them
        runs_, cur = [], [0]
        for i in range(1, n):
            ref = next((E[j] for j in reversed(cur) if E[j]["L"] >= 0.2), E[cur[-1]])
            nxt = next((E[j] for j in range(i, n) if E[j]["L"] >= 0.2), E[i])
            e = E[i]
            same = e["room"] == ref["room"] or e["L"] < 0.2 and nxt["room"] == ref["room"]
            if same and turn(ref, nxt if e["L"] < 0.2 else e) < math.radians(38):
                cur.append(i)
            else:
                runs_.append(cur); cur = [i]
        runs_.append(cur)
        if len(runs_) > 1:                           # the last run may go on into the first
            p, q = E[runs_[-1][-1]], E[runs_[0][0]]
            if p["room"] == q["room"] and turn(p, q) < math.radians(38):
                runs_[0] = runs_.pop() + runs_[0]
        for j, run in enumerate(runs_):
            big = max((E[i] for i in run), key=lambda e: e["L"])
            before, after = E[runs_[j - 1][-1]]["room"], E[runs_[(j + 1) % len(runs_)][0]]["room"]
            f = flag | (1 if before == DOOR else 0) | (2 if after == DOOR else 0)
            s, total = 0.0, sum(E[i]["L"] for i in run)
            for i in run:
                FACES.setdefault((round(E[i]["m"][0], 1), round(E[i]["m"][1], 1)), []).append(
                    (*E[i]["m"], *E[i]["n"], s, s + E[i]["L"], total, big["room"], f))
                s += E[i]["L"]
    return done


def paint_uv(o, flag=0):
    """uv0 and uv1 for the object's upright faces: from FACES, or (a box, a pier) each face a run of its own."""
    me = o.data
    while me.uv_layers:
        me.uv_layers.remove(me.uv_layers[0])
    u0, u1 = me.uv_layers.new(name="run").data, me.uv_layers.new(name="room").data
    miss = 0
    for p in me.polygons:
        nx, ny = p.normal.x, p.normal.y
        h = math.hypot(nx, ny)
        vs = [me.vertices[i].co for i in p.vertices]
        rec = None
        if h > 0.7:
            nx, ny = nx / h, ny / h
            tx, ty = -ny, nx                          # along the face, its outside to the right
            t = [v.x * tx + v.y * ty for v in vs]
            lo, hi = min(t), max(t)
            c = p.center; d = c.x * nx + c.y * ny
            mx, my = tx * (lo + hi) / 2 + nx * d, ty * (lo + hi) / 2 + ny * d
            for gx in (-0.1, 0, 0.1):
                for gy in (-0.1, 0, 0.1):
                    for q in FACES.get((round(round(mx, 1) + gx, 1), round(round(my, 1) + gy, 1)), []):
                        if math.hypot(q[0] - mx, q[1] - my) < 0.02 and q[2] * nx + q[3] * ny > 0.95:
                            rec = q
            if rec is None:
                miss += 1
                rec = (mx, my, nx, ny, 0.0, hi - lo, hi - lo, room_at(mx + nx * OFF, my + ny * OFF), 0)
        for li, v in zip(p.loop_indices, vs):
            if rec is None:
                u0[li].uv = (0, 0); u1[li].uv = (0, 8)     # looking up or down: 8, no decoration
            else:
                k = (v.x * tx + v.y * ty - lo) / max(1e-6, hi - lo)
                u0[li].uv = (rec[4] + (rec[5] - rec[4]) * k, rec[6]); u1[li].uv = (rec[7], rec[8] | flag)
    o["decor"] = 1
    print(f"{o.name}: {len(me.polygons)} faces, {miss} upright ones outside the runs")


P["walls"] = [mark_runs(r) for r in P["walls"]]
P["walls_conjectured"] = [mark_runs(r) for r in P["walls_conjectured"]]
P["lintels"] = [mark_runs(r, 4) for r in P["lintels"]]

# Walls
walls = to_mesh([prism(f"wall{i}", rings, -BASE, WALL_TOP, M["wall"]) for i, rings in enumerate(P["walls"])], "walls")
walls_conj = to_mesh([prism(f"wallc{i}", rings, -BASE, WALL_TOP, M["wall"]) for i, rings in enumerate(P["walls_conjectured"])], "walls_conjectured")
walls_conj["basis"] = "conjecture"
lintels = to_mesh([prism(f"lintel{i}", rings, DOOR_H, WALL_TOP, M["wall"]) for i, rings in enumerate(P["lintels"])], "lintels")
lintels["basis"] = "conjecture"

# Floor, with the court cut out within the stylobate (0.9 m inside the colonnade's axis), and the court below.
court = inset(P["colonnade"], 0.9)
# Room 21: its mosaic panel (the near-square between the columns, back to the wall) sunk as a shallow basin under
# the open roof, catching the rain (as an impluvium), and room 7's sea piece in the same way: POOL_D deep, its water POOL_W below the floor. Conjecture.
POOL_D, POOL_W = 0.035, 0.01   # 3.5 cm sunk, water 2.5 cm deep over the mosaic
pools = [r["pool"] for r in P["rings"] if "pool" in r]
floor = to_mesh([prism("floor", [P["floor"][0], court] + pools, -BASE, FLOOR, M["floor"])], "floor")
pool = to_mesh([prism(f"pool{i}", [r], -BASE, FLOOR - POOL_D, M["stone"]) for i, r in enumerate(pools)], "pools")
# its water a separate object: the viewer puts its own in place (moving, with the mosaic seen through it)
poolw = to_mesh([prism(f"poolw{i}", [r], FLOOR - POOL_D - 0.05, FLOOR - POOL_W, M["water"]) for i, r in enumerate(pools)], "pool_water")
pool["basis"] = poolw["basis"] = "conjecture"
# (the fountain: its kerb's breadth and top, its floor, its water; below)
KERB, RIM, BASIN_FLOOR, BASIN_WATER = 0.25, COURT + 0.45, COURT - 0.10, COURT + 0.36
courtm = to_mesh([prism("court", [court, inset(P["basin"], KERB / 2)], -BASE, COURT, M["court"])], "court")


def kerb(rect):
    """The fountain's kerb in squared stones (conjecture but for its outline): a plinth, two courses with their joints
    broken, a coping of longer slabs with rounded edges. Every stone a block of its own, its edges worn round, a
    little off its neighbours; behind the open joints a core of mortar. Colour: each stone's own shade. Texture
    coordinates in metres on each face, shifted from stone to stone, for the stone picture the viewer lays on."""
    a, b, _, d = rect
    lu, lv = math.hypot(b[0] - a[0], b[1] - a[1]), math.hypot(d[0] - a[0], d[1] - a[1])
    u, v = [(b[i] - a[i]) / lu for i in (0, 1)], [(d[i] - a[i]) / lv for i in (0, 1)]
    rnd = random.Random(47)
    out = bmesh.new()
    uv, shade = out.loops.layers.uv.new("UVMap"), out.loops.layers.float_color.new("Color")

    def block(x0, x1, y0, y1, z0, z1, round_, tone=None):
        bm = bmesh.new()
        sx, sy, sz = x1 - x0, y1 - y0, z1 - z0
        for w in bmesh.ops.create_cube(bm, size=1)["verts"]:
            w.co = (w.co.x * sx, w.co.y * sy, w.co.z * sz)
        if round_:
            bmesh.ops.bevel(bm, geom=list(bm.edges), offset=round_, segments=3 if round_ > 0.01 else 2, profile=0.5, affect="EDGES", clamp_overlap=True)
        bm.normal_update()
        ou, ov, turn = rnd.random(), rnd.random(), rnd.random() < 0.5
        t = tone or rnd.uniform(0.80, 1.0); warm = 0 if tone else rnd.uniform(-0.035, 0.035)
        cx, cy, cz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
        new = {}
        for w in bm.verts:
            x, y = cx + w.co.x, cy + w.co.y
            new[w] = out.verts.new((a[0] + u[0] * x + v[0] * y, a[1] + u[1] * x + v[1] * y, cz + w.co.z))
        for f in bm.faces:
            g, n = out.faces.new([new[w] for w in f.verts]), f.normal
            k = max(range(3), key=lambda i: abs(n[i]))
            for l0, l1 in zip(f.loops, g.loops):
                p = l0.vert.co
                q = [(p.y, p.z), (p.x, p.z), (p.x, p.y)][k]
                if turn and k == 2:
                    q = (q[1], q[0])
                l1[uv].uv = (q[0] + ou, q[1] + ov)
                # damp at the foot and at the water's edge: darker, a little green
                x, y, z = cx + p.x, cy + p.y, cz + p.z
                wet = 0.0 if tone else max(0.0, min(1.0, (COURT + 0.10 - z) / 0.12)) * 0.30 + (0.22 if min(x, lu - x, y, lv - y) > KERB - 0.012 else 0)
                m = t * (1 - wet)
                l1[shade] = (*[max(0.0, min(1.0, q)) for q in (m + warm - wet * 0.05, m, m - warm - wet * 0.08)], 1)
        bm.free()

    def course(z0, z1, o, i, size, through, round_, wander):
        """Four rows of stones from o outside the outline to i inside it; the rows along one axis run through the
        corners, those along the other stand between them."""
        J = 0.003
        for along_u in (True, False):
            L, W = (lu, lv) if along_u else (lv, lu)
            s0, s1 = (-o, L + o) if along_u == through else (i, L - i)
            n = max(1, round((s1 - s0) / size))
            cuts = [s0 + (s1 - s0) * k / n + (rnd.uniform(-0.12, 0.12) * size if 0 < k < n else 0) for k in range(n + 1)]
            for lo, hi in ((-o, i), (W - i, W + o)):
                for c0, c1 in zip(cuts, cuts[1:]):
                    e = [rnd.uniform(-wander, wander) for _ in range(3)]
                    s, w, z = (c0 + J, c1 - J), (lo + e[0], hi + e[1]), (z0 + J / 2, z1 - J / 2 + e[2] * 0.4)
                    block(*(s + w if along_u else w + s), *z, round_)

    course(COURT - 0.06, COURT + 0.07, 0.05, KERB / 2, 0.62, True, 0.010, 0.003)
    course(COURT + 0.07, COURT + 0.215, 0.0, KERB - 0.03, 0.40, False, 0.008, 0.004)
    course(COURT + 0.215, COURT + 0.36, 0.0, KERB - 0.03, 0.40, True, 0.008, 0.004)
    course(COURT + 0.36, RIM, 0.035, KERB, 0.72, False, 0.020, 0.002)
    c0, c1, z0, z1 = 0.014, KERB - 0.044, COURT - 0.06, COURT + 0.37      # the core, seen only as mortar in the joints
    for box in ((c0, lu - c0, c0, c1), (c0, lu - c0, lv - c1, lv - c0), (c0, c1, c1, lv - c1), (lu - c1, lu - c0, c1, lv - c1)):
        block(*box, z0, z1, 0, 0.62)
    if u[0] * v[1] - u[1] * v[0] < 0:                             # (the outline goes round clockwise: mirrored)
        bmesh.ops.reverse_faces(out, faces=out.faces)
    me = bpy.data.meshes.new("basin"); out.to_mesh(me); out.free(); me.materials.append(M["basin_stone"])
    me.color_attributes.active_color_index = me.color_attributes.render_color_index = 0      # (else not exported)
    ob = bpy.data.objects.new("basin", me); ob["decor"] = 1      # (keeps its texture coordinates)
    bpy.context.collection.objects.link(ob)
    return ob


# The court's fountain (47 on the plan: its outline alone): sunk a little below the court and lined with waterproof
# mortar, 46 cm of water within the kerb. The water a separate object: the viewer puts its own in its place.
basin = kerb(P["basin"])
bin_ = inset(P["basin"], KERB - 0.015)
lining = to_mesh([prism("lining_side", [inset(P["basin"], KERB - 0.05), bin_], BASIN_FLOOR - 0.1, RIM - 0.08, M["signinum"]),
                  prism("lining_floor", [inset(P["basin"], KERB - 0.03)], BASIN_FLOOR - 0.1, BASIN_FLOOR, M["signinum"])], "basin_lining")
basinw = to_mesh([prism("basin_water", [bin_], BASIN_WATER - 0.02, BASIN_WATER, M["water"])], "basin_water")
lining["basis"] = basinw["basis"] = "conjecture"

# A column (Tuscan): plinth, torus, tapering shaft, echinus, abacus; one mesh shared by every column.
def column_mesh():
    bm = bmesh.new()
    pw, ph = COL["plinth"]
    z = FLOOR
    for v in bmesh.ops.create_cube(bm, size=1)["verts"]:   # the plinth, sunk 3 cm into the floor
        v.co.x *= pw; v.co.y *= pw; v.co.z = v.co.z * (ph + 0.03) + z - 0.03 + (ph + 0.03) / 2
    z += ph
    def frustum(r0, r1, h, z0, seg=20):
        res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=h)
        for v in res["verts"]:
            v.co.z += z0 + h / 2
    frustum(COL["r0"] + 0.06, COL["r0"] + 0.03, COL["base"], z); z += COL["base"]
    frustum(COL["r0"], COL["r1"], COL["shaft"], z); z += COL["shaft"]
    frustum(COL["r1"], COL["abacus"][0] / 2 - 0.02, COL["echinus"], z); z += COL["echinus"]
    aw, ah = COL["abacus"]
    res = bmesh.ops.create_cube(bm, size=1)
    for v in res["verts"]:
        v.co.x *= aw; v.co.y *= aw; v.co.z = v.co.z * ah + z + ah / 2
    me = bpy.data.meshes.new("column")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(M["stone"])
    for f in me.polygons:
        f.use_smooth = False
    return me, z + ah


cm, COL_TOP = column_mesh()
d, h = ARCH
TOP = COL_TOP + h                     # beams' top: the porticoes' roofs rest on it
nplan = len(P["columns"])
# The house's axis (its walls run along the plan's page axes, the plan turned on the ground): square plinths, abaci
# and piers turned to it, not to north.
_c = P["colonnade"]
AXIS = math.atan2(_c[1][1] - _c[0][1], _c[1][0] - _c[0][0])
ca, sa = math.cos(AXIS), math.sin(AXIS)
piers = bmesh.new()
for i, (x, y, s, kind, group) in enumerate(P["columns"] + P["columns_conjectured"]):
    if kind == "pier":                # a single pier: masonry up to the roof, its size from the plan's dot
        w = max(0.5, s)
        for v in bmesh.ops.create_cube(piers, size=1)["verts"]:
            px, py = v.co.x * w, v.co.y * w
            v.co.x = px * ca - py * sa + x; v.co.y = px * sa + py * ca + y; v.co.z = v.co.z * (WALL_TOP + BASE) + (WALL_TOP - BASE) / 2
        continue
    o = bpy.data.objects.new(f"col{i}" if i < nplan else f"col_conj{i - nplan}", cm)
    o["basis"] = "plan-position" if i < nplan else "conjecture"
    o.location = (x, y, 0)
    o.rotation_euler = (0, 0, AXIS)
    k = min(1.0, max(0.75, s / 0.72))      # the plan's smaller dots: slenderer columns
    o.scale = (k, k, 1)
    bpy.context.collection.objects.link(o)
mesh_obj("piers", piers, M["wall"], "plan-position")

# Beams on the columns (all at the same height, the columns being alike): round the court's colonnade, round each
# small court, along each row; over a row, walling up to the roof on the beam.
col = P["colonnade"]
bm = bmesh.new()
B0, BH = COL_TOP - SINK, h + 2 * SINK     # beams: from inside the abaci up into the roof slab
beams(bm, col + col[:1], B0, BH, d)
for r in P["rings"]:
    beams(bm, r["hole"] + r["hole"][:1], B0, BH, d * 0.85)
for r in P["rows"]:
    beams(bm, r["line"], B0, BH, d * 0.85, 0.3)
mesh_obj("architrave", bm, M["stone"], "conjecture")
bm = bmesh.new()
for r in P["rows"]:
    beams(bm, r["line"], TOP, WALL_TOP - TOP, 0.4, 0.28)
mesh_obj("row_walls", bm, M["wall"], "conjecture")

# Roofs, flat: the wings' terrace on the walls (its edge 0.25 m beyond them); the court's portico and the small
# courts' porticoes lower, on the beams, from the walls to just beyond the beams over the open middle.
roofs = to_mesh([prism(f"roof{i}", rings, WALL_H, WALL_H + ROOF_T, M["roof"]) for i, rings in enumerate(P["roof"])], "roofs")
low = [prism("portico_roof", [inset(P["portico"], -TUCK), inset(col, PORTICO_OVER)], TOP, TOP + LOW_T, M["roof"])]
# Room 21 open to the sky over its basin, and rooms 7, 17 and 30 (laberii_plan.py: OPENABLE); room 33 roofed over (its
# columns carry the roof).
low += [prism(f"ring_roof{i}", [inset(r["rect"], -TUCK)] + ([inset(r["hole"], 0.3)] if "pool" in r or r.get("open") else []),
              TOP, TOP + LOW_T, M["roof"]) for i, r in enumerate(P["rings"])]
# the step between the two roofs: walling on the lower roofs' edge (the portico's back walls, the small courts' room
# walls), so that nothing is open between them whatever the plan's walls do there
bm = bmesh.new()
for r in [P["portico"]] + [x["rect"] for x in P["rings"]]:
    beams(bm, r + r[:1], TOP + LOW_T - SINK, WALL_TOP + 0.01 - (TOP + LOW_T - SINK), STEP_T)   # 1 cm over the walls' tops
mesh_obj("step_walls", bm, M["wall"], "conjecture")
low = to_mesh(low, "portico_roof")
for o in (roofs, low):
    under_wood(o); o["basis"] = "conjecture"

# What each part rests on, for the viewer (web/model.html): the plan (position; heights assumed) or conjecture.
walls["basis"] = floor["basis"] = courtm["basis"] = basin["basis"] = "plan-position"
# The street door and the curtains (conjecture: the doorways from the plan, the fittings as usual in Roman houses).
# The street door: wooden leaves with raised panels and a bronze knob, hung on the jambs at the wall's inner face,
# each its own object with its origin on the hinge (the viewer swings them open: extras door_open, the sign of the
# turn that takes it inwards). Curtains: on a bronze rod over the room side of each doorway, in two halves drawn
# aside and tied to the jambs, in folds, plain red. Narrow doorways have doors like the street's, wide ones curtains
# (scripts/laberii_plan.py: doorways).
def box(bm, x0, x1, y0, y1, z0, z1, mi=0):
    vs = [bm.verts.new((x, y, z)) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    for q in [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]:
        f = bm.faces.new([vs[i] for i in q]); f.material_index = mi


def leaf(name, hinge, dx, n, width, t_wall):
    rot = math.atan2(dx[1], dx[0])
    ly = (-dx[1], dx[0])
    sgn = 1 if n[0] * ly[0] + n[1] * ly[1] > 0 else -1
    bm = bmesh.new()
    T, P_, Z0, Z1 = 0.07, 0.016, FLOOR, DOOR_H - 0.02
    box(bm, 0.015, width - 0.005, -T / 2, T / 2, Z0, Z1)
    for za, zb in [(0.4, 1.35), (1.6, Z1 - 0.25)]:
        for y0, y1 in [(T / 2, T / 2 + P_), (-T / 2 - P_, -T / 2)]:
            box(bm, 0.13, width - 0.12, y0, y1, za, zb)
    ky = -sgn * (T / 2 + 0.05)                      # the knob on the street side
    box(bm, width - 0.2, width - 0.14, min(ky, -sgn * T / 2), max(ky, -sgn * T / 2), 1.08, 1.14, 1)
    me = bpy.data.meshes.new(name); bm.normal_update(); bm.to_mesh(me); bm.free()
    me.materials.append(M["door"]); me.materials.append(M["bronze"])
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    o.location = (hinge[0], hinge[1], 0); o.rotation_euler = (0, 0, rot)
    o["basis"] = "conjecture"; o["door_open"] = sgn
    return o


nd = nc = ndoor = 0
cgroup = bpy.data.objects.new("curtains", None); cgroup["basis"] = "conjecture"; bpy.context.collection.objects.link(cgroup)
for d in P["doorways"]:
    (cx, cy), a, n, w, t = d["c"], d["along"], d["in"], d["w"], d["t"]
    if d["kind"].startswith("door"):
        k = 2 if d["kind"] == "door2" else 1
        face = (cx + n[0] * (t / 2 - 0.05), cy + n[1] * (t / 2 - 0.05))
        for side in ([-1, 1] if k == 2 else [-1]):
            hinge = (face[0] + side * a[0] * w / 2, face[1] + side * a[1] * w / 2)
            lf = leaf(f"door_{nd}", hinge, (-side * a[0], -side * a[1]), n, w / k, t); nd += 1
            lf["door"] = ndoor; lf["street"] = int(d["street"]); lf["mid"] = [cx, cy]
        ndoor += 1
        continue
    # A single curtain on rings from a rod set across the doorway between the jambs, near the room-side face of
    # the reveal (iron rods from pillar to pillar at Herculaneum; curtains in doorways instead of doors, Seneca Ep.
    # 81). Open: run along the rod to one jamb and gathered into a large knot about 1.3 m up, as curtains drawn
    # aside are shown (or held with a brooch, a fibula); closed: let down across the doorway, in folds from the
    # rings. Plain red cloth.
    off = -(t / 2 - 0.1)
    ox, oy = cx + n[0] * off, cy + n[1] * off
    ztop = DOOR_H - 0.12
    L = w / 2                                         # from the middle to a jamb
    side = -1 if nc % 2 == 0 else 1                   # the jamb it is drawn to
    KZ, ZB_OPEN, ZB = 1.3, 0.38, FLOOR + 0.02
    NV = 20
    for state in ("open", "closed"):
        cur = bmesh.new()
        NU = max(20, round(w * 11))
        ring_x = []
        grid = []
        for j in range(NV + 1):
            v = j / NV
            if state == "closed":
                z = ztop - v * (ztop - ZB)
                c0, width = 0.0, 2 * L - 0.02          # centred, jamb to jamb
                amp, folds = 0.045 + 0.02 * v, max(4, round(w * 2.6))
            else:
                z = ztop - v * (ztop - ZB_OPEN)
                vk = (ztop - KZ) / (ztop - ZB_OPEN)
                if v <= vk:
                    q = v / vk
                    width = 0.1 + (0.42 * w - 0.1) * (1 - q) ** 1.4
                else:
                    width = 0.1 + 0.1 * ((v - vk) / (1 - vk)) ** 0.8
                c0 = side * (L - 0.05 - width / 2)
                amp, folds = 0.02 + 0.07 * (1 - width / (0.42 * w)), max(5, round(w * 2.6))
            row = []
            for i in range(NU + 1):
                u = i / NU
                x = c0 + (u - 0.5) * width
                fo = amp * math.sin(2 * math.pi * folds * u)
                zz = z - (0.035 * abs(math.sin(math.pi * folds * u)) if j == 0 else 0)   # scallops between rings
                row.append(cur.verts.new((ox + a[0] * x + n[0] * fo, oy + a[1] * x + n[1] * fo, zz)))
                if j == 0 and i % 2 == 0 and abs(math.sin(math.pi * folds * u)) < 0.3:
                    ring_x.append(x)
            grid.append(row)
        uvl = cur.loops.layers.uv.new("UVMap")         # the cloth's own coordinates: its pattern follows the folds
        for j in range(NV):
            for i in range(NU):
                f = cur.faces.new([grid[j][i], grid[j][i + 1], grid[j + 1][i + 1], grid[j + 1][i]])
                f.smooth = True
                for lp, (ii, jj) in zip(f.loops, [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]):
                    lp[uvl].uv = (ii / NU, 1 - jj / NV)
        if state == "open":                           # the knot: a lumpy ball where the curtain is gathered
            kx = side * (L - 0.05 - 0.1)
            r = bmesh.ops.create_icosphere(cur, subdivisions=2, radius=0.1)
            for vv in r["verts"]:
                p_ = vv.co.copy(); lump = 1 + 0.18 * math.sin(5 * p_.x * 10) * math.sin(4 * p_.z * 10 + 1)
                vv.co = (ox + a[0] * kx + (p_.x * a[0] + p_.y * n[0]) * lump * 1.1, oy + a[1] * kx + (p_.x * a[1] + p_.y * n[1]) * lump * 1.1,
                         KZ + p_.z * lump * 0.85)
            for f in cur.faces:
                f.smooth = True
                if not f.loops[0][uvl].uv.length:          # the knot: plain linen between the roundels
                    for lp in f.loops:
                        lp[uvl].uv = (0.5 + lp.vert.co.x * 0.3, 0.52 + lp.vert.co.z * 0.3)
        me = bpy.data.meshes.new(f"curtain_{nc}_{state}"); cur.normal_update(); cur.to_mesh(me); cur.free()
        me.materials.append(M["linen"])
        o = bpy.data.objects.new(f"curtain_{nc}_{state}", me); o.parent = cgroup; bpy.context.collection.objects.link(o)
        o["basis"] = "conjecture"; o["curtain"] = nc; o["state"] = state
        o["frame"] = [ox, oy, a[0], a[1], n[0], n[1], ztop, ZB_OPEN if state == "open" else ZB, KZ, w]   # for the viewer's wind
        rg = bmesh.new()                              # its rings on the rod
        for x in (sorted(set(round(x, 3) for x in ring_x))):
            beams(rg, [[ox + a[0] * (x - 0.012), oy + a[1] * (x - 0.012)], [ox + a[0] * (x + 0.012), oy + a[1] * (x + 0.012)]], ztop - 0.02, 0.07, 0.05)
        ro = mesh_obj(f"curtain_{nc}_{state}_rings", rg, M["bronze"], "conjecture")
        ro.parent = o
    nc += 1
    d["rod"] = [ox, oy, ztop, L]
rb = bmesh.new()
for d in P["doorways"]:
    if "rod" not in d:
        continue
    ox, oy, ztop, L = d["rod"]; a = d["along"]
    beams(rb, [[ox - a[0] * (L + 0.06), oy - a[1] * (L + 0.06)], [ox + a[0] * (L + 0.06), oy + a[1] * (L + 0.06)]], ztop + 0.03, 0.025, 0.025)
mesh_obj("curtain_rods", rb, M["bronze"], "conjecture")

# The pedestal of a statue at the basin's head, looking over the water (conjecture). The statue itself is a model of
# its own (scripts/blender/doryphoros.py), set on it by the viewer: extras "statue" = its place, height, facing.
_b = P["basin"]
_f = [(_c[2][i] - _c[1][i]) / math.hypot(_c[2][0] - _c[1][0], _c[2][1] - _c[1][1]) for i in (0, 1)]   # along the court
_m = [sum(p[i] for p in _b) / 4 for i in (0, 1)]
_at, _top = [_m[i] - _f[i] * 1.66 for i in (0, 1)], COURT + 0.62
pb = bmesh.new()
for w_, z0, z1 in [(0.78, COURT - 0.05, COURT + 0.1), (0.62, COURT + 0.08, COURT + 0.54), (0.72, COURT + 0.52, _top)]:
    beams(pb, [[_at[i] - _f[i] * w_ / 2 for i in (0, 1)], [_at[i] + _f[i] * w_ / 2 for i in (0, 1)]], z0, z1 - z0, w_)
mesh_obj("statue_base", pb, M["stone"], "conjecture")

sc = bpy.context.scene
sc["origin_lonlat"] = P["origin_lonlat"]
sc["source"] = P["source"]
sc["colonnade"] = [c for xy in P["colonnade"] for c in xy]   # for the viewer's viewpoints (e, n flattened)
sc["portico"] = [c for xy in P["portico"] for c in xy]
sc["pool_rooms"] = [r["room"] for r in P["rings"] if "pool" in r]
sc["pools"] = [[c for xy in r for c in xy] for r in pools]   # corners (e, n flattened), for the viewer's water
sc["basin"] = [c for xy in bin_ for c in xy]   # the fountain's inside, corners (e, n flattened), for its water
sc["lamps"] = [c for xy in P["lamps"] for c in xy]   # lampstands for the night view (e, n flattened; conjecture)
sc["rooms"] = [{"name": r["name"], "m2": r["m2"], "at": r["at"]} for r in P["rooms"]]   # for the decoration; indices from 1
sc["door_h"] = DOOR_H
sc["mosaic33"] = [c for xy in P["mosaic33"] for c in xy]   # room 33's mosaic: corners (e, n flattened), for the viewer
sc["statue"] = [*_at, _top, *_f]   # e, n, z; facing e, n
sc["assumed"] = {"roof": "flat", "wall_h": WALL_H, "beam_top": round(TOP, 2), "floor": FLOOR, "court": COURT, "column_top": round(COL_TOP, 2), "base": BASE,
                  "pool_floor": round(FLOOR - POOL_D, 3), "pool_water": round(FLOOR - POOL_W, 3),
                  "basin_floor": round(BASIN_FLOOR, 3), "basin_water": round(BASIN_WATER, 3), "basin_rim": round(RIM, 3)}

# Flat shading everywhere: the curves' sides come smooth, and smooth normals bend round the corners of a box (a
# short piece of walling over a doorway turned out darker than the wall beside it, long walls streaked).
for name in ["walls", "walls_conjectured", "lintels", "step_walls", "row_walls", "piers"]:
    paint_uv(bpy.data.objects[name])
for o in bpy.data.objects:
    if o.type == "MESH" and o.get("state") is None:   # (the curtains keep their smooth folds)
        if o.get("decor"):
            for f in o.data.polygons:
                f.use_smooth = False
            continue
        while o.data.uv_layers:                     # (and alone their texture coordinates)
            o.data.uv_layers.remove(o.data.uv_layers[0])
        for f in o.data.polygons:
            f.use_smooth = False

OUT.parent.mkdir(parents=True, exist_ok=True)
bpy.ops.export_scene.gltf(filepath=str(OUT), export_format="GLB", export_apply=True, export_yup=True,
                          export_materials="EXPORT", export_normals=True, export_texcoords=True, export_extras=True)
print("wrote", OUT, OUT.stat().st_size, "bytes; column top", round(COL_TOP, 2))
