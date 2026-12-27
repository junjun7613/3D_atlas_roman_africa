"""The photographic versions of the Capitol and of the House of the Laberii: the models of web/data/sites taken as they
are, given scanned materials (raw/photo, scripts/photo_assets.py; all CC0), wear, dirt, plants and furnishings, and
rendered with Cycles. The models themselves are not changed.

Run: …/Blender -b --factory-startup --python scripts/blender/photo.py -- SITE [--view NAME,…] [--flat] [--width N]
     [--spp N] [--out DIR] [--blend FILE]
SITE: capitolium (after the bird's-eye view) | capitolium_plan (after the plans and the elevation) | laberii. Without --flat a view is a whole sphere (equirectangular), else a photograph.
"""
import argparse
import json
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parent.parent.parent
SITES, RAW = ROOT / "web/data/sites", ROOT / "raw/photo"
ap = argparse.ArgumentParser()
ap.add_argument("site"); ap.add_argument("--view", default=""); ap.add_argument("--flat", action="store_true"); ap.add_argument("--width", type=int, default=1200)
ap.add_argument("--spp", type=int, default=64); ap.add_argument("--out", default=str(ROOT / "raw/photo/render")); ap.add_argument("--blend", default="")
A = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
CAP = A.site.startswith("capitolium")
R = random.Random(7)
TURN = 0 if CAP else -.2965            # the house's walls are turned by this against the axes

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene


# ---------------------------------------------------------------------------------------------------------------
# Shaders: a thin layer over the nodes. An S is a socket; arithmetic on it makes Math nodes.
class S:
    def __init__(s, t, k, vec=False): s.t, s.k, s.vec = t, k, vec
    def op(s, o, *b, clamp=False):
        n = s.t.nodes.new("ShaderNodeMath"); n.operation = o; n.use_clamp = clamp
        for i, x in enumerate((s, *b)): put(s.t, n.inputs[i], x)
        return S(s.t, n.outputs[0])
    def __add__(s, b): return s.op("ADD", b)
    def __sub__(s, b): return s.op("SUBTRACT", b)
    def __rsub__(s, b): return (s * -1) + b
    def __mul__(s, b): return s.op("MULTIPLY", b)
    def __truediv__(s, b): return s.op("DIVIDE", b)
    def __gt__(s, b): return s.op("GREATER_THAN", b)
    def __lt__(s, b): return s.op("LESS_THAN", b)
    __radd__, __rmul__ = __add__, __mul__
    def abs(s): return s.op("ABSOLUTE")
    def min(s, b): return s.op("MINIMUM", b)
    def max(s, b): return s.op("MAXIMUM", b)
    def frac(s): return s.op("FRACT")
    def floor(s): return s.op("FLOOR")
    def pow(s, b): return s.op("POWER", b)


def put(t, sock, x):
    if isinstance(x, S): t.links.new(x.k, sock)
    elif hasattr(sock, "default_value"):
        try: sock.default_value = x
        except (TypeError, ValueError): sock.default_value = (*x, 1) if hasattr(x, "__len__") else [x] * len(sock.default_value)


class Mat:
    """One material being built: the coordinates every part of it uses, and the parts."""
    def __init__(m, name, mat=None):
        m.mat = mat or bpy.data.materials.new(name); m.mat.use_nodes = True; m.t = m.mat.node_tree
        if not mat: m.t.nodes.clear()
        g = m.node("ShaderNodeNewGeometry"); m.N = S(m.t, g.outputs["True Normal"])
        tc = m.node("ShaderNodeTexCoord"); m.P = S(m.t, tc.outputs["Object"]); m.uv = S(m.t, tc.outputs["UV"])
        n = m.node("ShaderNodeVectorTransform", {"Vector": m.N}, vector_type="NORMAL", convert_from="WORLD", convert_to="OBJECT"); no = S(m.t, n.outputs[0])
        if TURN:
            m.P, no = (S(m.t, m.node("ShaderNodeMapping", {"Vector": q, "Rotation": (0, 0, -TURN)}).outputs[0]) for q in (m.P, no))
        m.x, m.y, m.z = m.split(m.P); m.nx, m.ny, m.nz = m.split(no)
        m.side = m.nx.abs() > m.ny.abs(); m.up = m.nz.abs() > .7
        m.U = m.side * m.y + (1 - m.side) * m.x                     # along the wall
        m.a = m.up * m.x + (1 - m.up) * m.U; m.b = m.up * m.y + (1 - m.up) * m.z   # in the face's plane
    def node(m, ty, ins={}, **kw):
        n = m.t.nodes.new(ty)
        for k, v in kw.items(): setattr(n, k, v)
        for k, v in ins.items(): put(m.t, n.inputs[k], v)
        return n
    def split(m, v): n = m.node("ShaderNodeSeparateXYZ", {0: v}); return [S(m.t, o) for o in n.outputs]
    def vec(m, x, y, z=0.): return S(m.t, m.node("ShaderNodeCombineXYZ", {0: x, 1: y, 2: z}).outputs[0])
    def noise(m, scale, detail=6, rough=.6, v=None, dist=0.): return S(m.t, m.node("ShaderNodeTexNoise", {"Vector": v or m.P, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": dist}).outputs["Fac"])
    def ramp(m, x, a, b): n = m.node("ShaderNodeMapRange", {"Value": x, "From Min": a, "From Max": b}, interpolation_type="SMOOTHSTEP"); return S(m.t, n.outputs[0])
    def mix(m, f, a, b, mode="MIX"): n = m.node("ShaderNodeMixRGB", {0: f, 1: a, 2: b}, blend_type=mode); return S(m.t, n.outputs[0])
    def grey(m, x): return S(m.t, m.node("ShaderNodeCombineColor", {0: x, 1: x, 2: x}).outputs[0])
    def scan(m, name, size, shift=None, tint=None, flat=None, uv=None):
        """A scanned surface `size` m across, thrown on from three sides. tint: the mean colour it is brought to."""
        v = uv or m.P; sh = shift if shift is not None else 0.
        q = m.node("ShaderNodeVectorMath", {0: v, 1: (1 / size,) * 3}, operation="MULTIPLY"); v = S(m.t, q.outputs[0])
        if shift is not None: v = S(m.t, m.node("ShaderNodeVectorMath", {0: v, 1: m.vec(sh * 7.3, sh * 3.1, sh * 5.7)}, operation="ADD").outputs[0])
        out = []
        for k in ("diff", "rough", "disp"):
            im = picture(RAW / "tex" / f"{name}_{k}.jpg", k != "diff")
            n = m.node("ShaderNodeTexImage", {0: v}, image=im, projection="FLAT" if uv else "BOX", projection_blend=.25); out.append(S(m.t, n.outputs[0]))
        if tint: mean = MEAN[im_key(RAW / "tex" / f"{name}_diff.jpg")]; out[0] = m.mix(1., out[0], (*[min(2.6, c / max(e, .02)) for c, e in zip(tint, mean)], 1), "MULTIPLY")
        return out
    def blocks(m, w, h, joint=.008, a=None, b=None, off=.5):
        """Courses of blocks in the face's plane: how much a point is joint, and each block's own number 0–1."""
        wob = m.noise(5., 3) * .012 - .006
        n = m.node("ShaderNodeTexBrick", {"Vector": m.vec((a or m.a) + wob, (b or m.b) + wob), "Color1": (0, 0, 0, 1), "Color2": (1, 1, 1, 1), "Mortar": (.5, .5, .5, 1), "Scale": 1., "Mortar Size": joint, "Mortar Smooth": .35, "Bias": 0., "Brick Width": w, "Row Height": h}, offset=off)
        return S(m.t, n.outputs["Fac"]), S(m.t, n.outputs["Color"])
    def edges(m, r=.02):
        """The bevelled normal, and where an edge is near (worn and chipped there)."""
        n = S(m.t, m.node("ShaderNodeBevel", {"Radius": r}, samples=4).outputs[0])
        d = S(m.t, m.node("ShaderNodeVectorMath", {0: n, 1: m.N}, operation="DOT_PRODUCT").outputs["Value"])
        return n, m.ramp(d, .995, .85)
    def ao(m, dist): return S(m.t, m.node("ShaderNodeAmbientOcclusion", {"Distance": dist}, samples=4).outputs["AO"])
    def weather(m, col, floor=(), dirt=.5, streak=.5, foot=.6, edge=None, occl=.5):
        """Age: broad stains, streaks of rain on upright faces, dust in corners, earth splashed at the foot."""
        big = m.ramp(m.noise(.45, 9, .65), .40, .66)
        col = m.mix(big * dirt * .55, col, (.36, .30, .22, 1), "MULTIPLY") if dirt else col
        if streak:
            s = m.ramp(m.noise(1., 7, .6, m.vec(m.U * 3.2, m.z * .16, m.side * 9.)), .52, .74) * (1 - m.up) * m.ramp(m.noise(.3, 3), .35, .65)
            col = m.mix(s * streak, col, (.30, .27, .22, 1), "MULTIPLY")
        if occl: col = m.mix(m.ramp(m.ao(.35), .75, .25) * occl, col, (.34, .27, .18, 1), "MULTIPLY")
        for z in floor:
            h = m.z - z; f = m.ramp(h + m.noise(2.2, 8) * .7 - .35, .55, 0.) * (h > -.15) * (1 - m.up)
            col = m.mix(f * foot, col, (.42, .31, .19, 1), "MULTIPLY")
        return col
    def done(m, col, rough=.8, height=None, depth=.01, normal=None, spec=.35, sub=0., metal=0.):
        b = m.node("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": rough, "Specular IOR Level": spec, "Metallic": metal})
        if sub: b.inputs["Subsurface Weight"].default_value = sub; b.inputs["Subsurface Radius"].default_value = (.02, .015, .01); b.inputs["Subsurface Scale"].default_value = 1
        if height is not None:
            bu = m.node("ShaderNodeBump", {"Height": height, "Distance": depth, "Strength": 1.})
            if normal: put(m.t, bu.inputs["Normal"], normal)
            put(m.t, b.inputs["Normal"], S(m.t, bu.outputs[0]))
        elif normal: put(m.t, b.inputs["Normal"], normal)
        o = m.node("ShaderNodeOutputMaterial"); m.t.links.new(b.outputs[0], o.inputs[0]); m.bsdf = b; return m.mat


MEAN = {}
def im_key(p): return Path(p).name
def picture(p, data):
    im = bpy.data.images.get(im_key(p))
    if not im:
        im = bpy.data.images.load(str(p)); im.name = im_key(p)
        if data: im.colorspace_settings.name = "Non-Color"
        else:
            c = im.copy(); c.scale(32, 32); q = np.array(c.pixels[:]).reshape(-1, 4)[:, :3].mean(0); bpy.data.images.remove(c)
            MEAN[im.name] = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in q]
    return im


LEVELS = (0., 8.7) if CAP else (.1, -.25)
WARM, PALE, WHITE = (.50, .40, .27), (.58, .50, .37), (.66, .61, .52)


def masonry(name, w, h, tint, rock="worn_rock_natural_01", size=1.6, joint=.007, relief=.035, dirt=.6, streak=.55, polish=0., foot=.6, even=.35):
    """Squared blocks, each cut from another part of the scanned rock, a little proud or sunk, with worn arrises."""
    m = Mat(name); j, r = m.blocks(w, h, joint); c, ro, d = m.scan(rock, size, r, tint); c2, _, d2 = m.scan("sandstone_cracks", 1.1, r + .3, tint)
    k = m.ramp(m.noise(.8, 5), .45, .6); c = m.mix(even, m.mix(k * .6, c, c2), (*tint, 1)); d = d * (1 - k * .6) + d2 * (k * .6)
    c = m.mix(1., c, m.mix(max(0., (even - .35) * 1.6), m.mix(r, (.74, .72, .70, 1), (1.18, 1.12, 1.02, 1)), (.96, .94, .90, 1)), "MULTIPLY")
    nrm, e = m.edges(.018); chip = e * m.ramp(m.noise(9., 5), .45, .6)
    jj = j * m.ramp(m.noise(3., 4), .2, .5); c = m.mix(jj * .8, c, (.16, .125, .085, 1))
    c = m.mix(chip * .5, c, tuple(min(1, x * 1.35) for x in tint) + (1,))
    c = m.weather(c, LEVELS, dirt, streak, foot)
    pits = m.ramp(m.noise(38., 4, .7), .34, .24); c = m.mix(pits * .55, c, (.20, .15, .10, 1))
    return m.done(c, (ro * (1 - polish) + .25 * polish).max(.3), d * .55 + r * .18 - j * 1.1 - pits * .25 - chip * .5, relief, nrm)


def carved(name, tint, rock="marble_rock_02", size=1.8, relief=.008, dirt=.55, streak=.7, w=0, h=0):
    """Marble or fine limestone cut into columns, mouldings, bases: smooth, weathered, chipped at the edges."""
    m = Mat(name); r = None; j = None
    if w: j, r = m.blocks(w, h, .003)
    c, ro, d = m.scan(rock, size, r, tint); c = m.mix(.45, c, (*tint, 1)); nrm, e = m.edges(.012)
    vein = m.ramp((m.noise(1.3, 10, .7, None, 1.4) - .5).abs(), .035, .0); c = m.mix(vein * .32, c, (.45, .44, .43, 1), "MULTIPLY")
    chip = e * m.ramp(m.noise(11., 6), .5, .62); c = m.mix(chip * .6, c, (.70, .62, .48, 1))
    pits = m.ramp(m.noise(55., 3, .7), .33, .25) * m.ramp(m.noise(1.1, 4), .4, .6); c = m.mix(pits * .6, c, (.24, .20, .15, 1))
    c = m.weather(c, LEVELS, dirt, streak, .5, occl=.75); H = d * .25 - pits * .6 - chip * 1.2 + m.noise(6., 8) * .3
    if w: c = m.mix(j * .6, c, (.22, .18, .13, 1)); H = H - j * 1.5 + r * .25
    return m.done(c, .52 + ro * .25, H, relief, nrm, sub=.04)


def paving(name, w, h, tint, rock="worn_rock_natural_01", relief=.018, polish=.45, dust=.7, joint=.009):
    """Slabs under foot: worn smooth, sunk or tilted a little, earth and sand in the joints and lying in drifts."""
    m = Mat(name); j, r = m.blocks(w, h, joint, off=.37); c, ro, d = m.scan(rock, 2.1, r, tint); c2, _, d2 = m.scan("marble_rock_02", 2.6, r, tint); c = m.mix(m.ramp(r, .35, .65), c, c2)
    c = m.mix(1., c, m.mix(r, (.76, .74, .72, 1), (1.14, 1.09, 1.0, 1)), "MULTIPLY"); nrm, e = m.edges(.015)
    crack = m.ramp((m.noise(.9, 12, .62, m.vec(m.a + r * 31, m.b + r * 17, r * 9), .6) - .5).abs(), .006, .0) * (r > .66); c = m.mix(crack * .8, c, (.14, .11, .08, 1))
    n = m.noise(.5, 9, .62); drift = m.ramp(n + j * .30 + (m.noise(6., 8, .7) - .5) * .25, .44, .60) * dust; s, _, sd = m.scan("dry_ground_rocks", 1.7, None, (.36, .27, .17))
    c = m.mix(j * .75, c, (.17, .13, .085, 1)); c = m.weather(c, (), .9, 0, 0); c = m.mix(m.ramp(m.noise(.13, 8, .65), .46, .64) * .4, c, (.58, .50, .40, 1), "MULTIPLY"); c = m.mix(drift, c, s)
    worn = m.ramp(m.noise(.8, 4), .4, .65) * polish
    return m.done(c, (ro * (1 - worn) + worn * .33).max(drift * .9), (d * .4 + r * .9 + m.noise(1.1, 3) * 1.6 - j * 1.4 - crack * .8) * (1 - drift) + drift * (sd * .5 + .5), relief, nrm, spec=.4)


def plaster(name, tint=(.66, .60, .50), paint=None, broken=.5, image=None, relief=.012, gloss=0., dirt=.5):
    """Lime plaster over rubble: uneven trowelled face, hair cracks, stains, patches fallen off showing the wall.
    paint(m, c): what is painted on it. image: a picture already on the model, by its own coordinates."""
    m = Mat(name); c, ro, d = m.scan("white_rough_plaster", 1.9, None, tint); c2, _, d2 = m.scan("white_plaster_rough_01", 2.7, None, tint); c = m.mix(.5, c, c2)
    g = c; nrm, e = m.edges(.012)
    if image:
        p = S(m.t, m.node("ShaderNodeTexImage", {0: m.uv}, image=image).outputs[0]); fade = m.ramp(m.noise(.9, 10, .7), .38, .75)
        lum = m.mix(1., (.8, .8, .8, 1), m.grey(m.noise(7., 8, .7) * .5 + .72), "MULTIPLY"); p = m.mix(1., p, lum, "MULTIPLY"); c = m.mix(fade * .42, p, m.mix(.55, g, p)); gloss = .5
    if paint:
        p, k = paint(m); wear = m.ramp(m.noise(1.1, 11, .72), .50, .70); flake = m.ramp(m.noise(16., 6, .7), .60, .66); c = m.mix(k * (1 - wear * .65) * (1 - flake * .7), c, m.mix(1., p, m.grey(m.noise(5., 9, .7) * .7 + .62), "MULTIPLY"))
    crack = m.ramp((m.noise(1.5, 12, .6, None, .5) - .5).abs(), .0035, .0) * m.ramp(m.noise(.6, 3), .45, .6); c = m.mix(crack * .7, c, (.20, .15, .10, 1))
    H = (m.noise(1.6, 4) * 1.2 + d * .35 + d2 * .2 - crack * .4)
    if broken:
        n = m.noise(.55, 12, .58, None, .35); low = 0.
        for z in LEVELS: h = m.z - z; low = low + m.ramp(h, 1.1, 0.) * (h > -.3)
        n = n + low * .07 * broken + e * .06
        th = .675 - .065 * broken; hole = m.ramp(n, th, th + .006); rim = m.ramp(n, th - .022, th) * (1 - hole)
        rc, rr, rd = m.scan("plastered_stone_wall", 1.6, None, (.36, .28, .19)); c = m.mix(rim * .55, c, (.62, .55, .44, 1)); c = m.mix(hole, c, rc); H = H * (1 - hole) + hole * (rd * 1.8 - 2.4)
    c = m.weather(c, LEVELS, dirt, .5, .7 if not image else .4, occl=.45)
    return m.done(c, ro * (1 - gloss) + gloss * (.34 + m.noise(8., 5) * .25), H, relief, nrm, spec=.35 + .15 * gloss)


def panels(base, module=2.7, top=3.2, red=(.30, .045, .025)):
    """Painting on a portico's wall: a dark red socle with a white line, above it wide fields framed in red and ochre."""
    def f(m):
        lev = [m.z - z for z in base]; z = lev[0]
        for q in lev[1:]: z = (q > -.1) * q + (1 - (q > -.1)) * z
        u = (m.U / module).frac() * module; du = u.min(module - u); wob = (m.noise(3., 3) - .5) * .012; du, z = du + wob, z + wob
        band = lambda x, a, b: (x > a) * (x < b)
        soc = z < 1.05; line = band(z, 1.05, 1.085) + band(z, .93, .945); post = (du < .13) * band(z, 1.085, top); thin = (band(du, .26, .275) * band(z, 1.28, top - .2) + band(z, 1.28, 1.295) * (du > .26) + band(z, top - .2, top - .185) * (du > .26)); frieze = band(z, top, top + .16); over = band(z, top + .16, top + .19)
        c = m.mix(0., (*red, 1), (*red, 1)); c = m.mix(soc * (du < .5), c, (.055, .035, .03, 1)); c = m.mix(line.min(1), c, (.62, .56, .44, 1)); c = m.mix(thin.min(1), c, (.10, .17, .12, 1)); c = m.mix(over, c, (.48, .27, .06, 1))
        return c, (soc + line + post + thin + frieze + over).min(1)
    return f


def roof(name):
    m = Mat(name); r = S(m.t, m.node("ShaderNodeAttribute", attribute_name="own").outputs["Fac"]); c, ro, d = m.scan("concrete_wall_006", 1.1, r, (.40, .17, .085))
    c = m.mix(1., c, m.mix(r, (.55, .52, .50, 1), (1.45, 1.25, 1.05, 1)), "MULTIPLY"); li = m.ramp(m.noise(7., 9, .7) + m.noise(.6, 4) * .5, .80, .92); c = m.mix(li * .7, c, (.33, .31, .22, 1)); dk = m.ramp(m.noise(1.1, 8), .5, .72); c = m.mix(dk * .6, c, (.35, .29, .25, 1), "MULTIPLY")
    return m.done(c, .88, d + li * .5 + m.noise(30., 4) * .5, .006, spec=.25)


def soil(name, scale=1., green=.5):
    m = Mat(name); a, ra, da = m.scan("dry_ground_rocks", 2.6 * scale, None, (.33, .24, .145)); b, _, db = m.scan("rocky_trail", 3.1 * scale, None, (.30, .23, .16)); g, _, dg = m.scan("grass_path_2", 2.4 * scale, None, (.16, .155, .065))
    k = m.ramp(m.noise(.23, 7), .42, .62); q = m.ramp(m.noise(.11, 9, .65), .60 - .2 * green, .74 - .2 * green); c = m.mix(q * .85, m.mix(k, a, b), g); H = (da * (1 - k) + db * k) * (1 - q) + dg * q
    c = m.mix(1., c, m.grey(m.noise(.05, 6) * .8 + .62), "MULTIPLY"); return m.done(c, .93, H, .05 * scale, spec=.2)


def far(name):
    m = Mat(name); a, _, d = m.scan("aerial_grass_rock", 37., None, (.22, .19, .11)); b, _, _ = m.scan("aerial_grass_rock", 211., .4, (.22, .19, .11)); g = m.mix(.5, a, b); lum = S(m.t, m.node("ShaderNodeRGBToBW", {0: g}).outputs[0]) * 5.5
    v = m.node("ShaderNodeTexVoronoi", {"Vector": m.vec(m.x + m.noise(.004, 3) * 160, m.y + m.noise(.0041, 3) * 160), "Scale": .0065, "Randomness": .85}, voronoi_dimensions="2D"); f = S(m.t, v.outputs["Color"]); q, q2, _ = m.split(f)
    c = m.mix(m.ramp(q, .15, .75), (.15, .145, .06, 1), (.36, .27, .15, 1)); c = m.mix((q2 > .72) * .7, c, (.27, .16, .085, 1)); wild = m.ramp(m.noise(.0021, 8, .6) + m.ramp(m.z, 20., 130.) * .25, .50, .60); c = m.mix(wild, c, (.16, .15, .075, 1)); c = m.mix(.75, c, m.grey(lum), "MULTIPLY")
    t = m.ramp(m.noise(.11, 6, .7) + m.noise(.004, 6, .6) * .5, .86, .92); c = m.mix(t * .8, c, (.035, .042, .018, 1)); cam = S(m.t, m.node("ShaderNodeCameraData").outputs["View Distance"])
    haze = m.ramp(cam, -2500., 30000.).pow(1.25) * .92 - .02; haze = haze.max(0.); c = m.mix(haze, c, (0., 0., 0., 1)); m.done(c, .95, d, .8, spec=.1)
    em = m.node("ShaderNodeEmission", {0: (.46, .56, .70, 1), 1: haze * .75}); ad = m.node("ShaderNodeAddShader"); o = [n for n in m.t.nodes if n.type == "OUTPUT_MATERIAL"][0]
    m.t.links.new(m.bsdf.outputs[0], ad.inputs[0]); m.t.links.new(em.outputs[0], ad.inputs[1]); m.t.links.new(ad.outputs[0], o.inputs[0]); return m.mat


def timber(name, tint=(.20, .115, .06)):
    m = Mat(name); g = m.noise(1., 9, .7, m.vec(m.x * 2.2, m.y * 2.2, m.z * 30)) ; c, ro, d = m.scan("old_planks_02", 1.5, None, tint); nrm, e = m.edges(.01)
    c = m.mix(1., c, m.grey(m.noise(2., 5) * .8 + .6), "MULTIPLY"); c = m.mix(e * .4, c, (.42, .30, .19, 1)); return m.done(c, .62, d * .8 + g * .2, .004, nrm)


def bronze(name, gilt=0.):
    m = Mat(name); n = m.ramp(m.noise(9., 9, .7), .45, .62); c = m.mix(n, (.26, .14, .055, 1) if not gilt else (.85, .56, .18, 1), (.10, .17, .13, 1) if not gilt else (.45, .26, .09, 1)); return m.done(c, .32 + n * .4, m.noise(40., 4), .0015, metal=(1 - n * .7))


def plain(name, c, rough=.9): m = Mat(name); return m.done((*c, 1), rough)
def water(name):
    m = Mat(name); h = m.noise(5., 5, .5) * 1. + m.noise(23., 3) * .15; bu = m.node("ShaderNodeBump", {"Height": h, "Distance": .012}); g = m.node("ShaderNodeBsdfGlass", {"Color": (.86, .95, .93, 1), "IOR": 1.33, "Roughness": .0, "Normal": S(m.t, bu.outputs[0])})
    lp = m.node("ShaderNodeLightPath"); tr = m.node("ShaderNodeBsdfTransparent", {0: (.8, .9, .88, 1)}); mx = m.node("ShaderNodeMixShader"); o = m.node("ShaderNodeOutputMaterial")
    m.t.links.new(lp.outputs["Is Shadow Ray"], mx.inputs[0]); m.t.links.new(g.outputs[0], mx.inputs[1]); m.t.links.new(tr.outputs[0], mx.inputs[2]); m.t.links.new(mx.outputs[0], o.inputs[0]); return m.mat


# ---------------------------------------------------------------------------------------------------------------
# The models, and tiles laid on their roofs one by one
def meshes(): return [o for o in bpy.data.objects if o.type == "MESH"]
def mesh(name, V, F, mat, smooth=False, parent=None, own=None):
    me = bpy.data.meshes.new(name); V, F = np.asarray(V, float), np.asarray(F, int); me.from_pydata([], [], []); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel()); me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(len(F)) * F.shape[1]); me.polygons.foreach_set("loop_total", np.full(len(F), F.shape[1])); me.update(); me.validate()
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if own is not None: at = me.attributes.new("own", "FLOAT", "POINT"); at.data.foreach_set("value", np.asarray(own, "f"))
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); me.materials.append(mat)
    if parent: o.parent = parent
    return o


def tiles(names, mat, pitch=.30, run=.42, keep=.994, k1=1.):
    """Cover tiles (imbrices) over flat ones on every sloping face of these materials, each a little out of line."""
    n = 7; arc = np.linspace(0, math.pi, n); V, F, W = [], [], []; k = 0; rr = np.random.default_rng(3)
    for o in meshes():
        me = o.data; M = o.matrix_world
        ids = [i for i, s in enumerate(o.material_slots) if s.material and s.material.name.split(".")[0] in names]
        if not ids: continue
        # faces in one plane are taken together, so that the rows run on over their seams
        G = {}
        for p in me.polygons:
            if p.material_index in ids:
                N = (M.to_3x3() @ p.normal).normalized()
                if .5 < N.z < .9995: G.setdefault((round(N.x, 2), round(N.y, 2), round((M @ p.center).dot(N), 1)), []).append([M @ me.vertices[i].co for i in p.vertices])
        for (nx, ny, _), P in G.items():
            N = Vector((nx, ny, math.sqrt(max(0, 1 - nx * nx - ny * ny)))); a = Vector((-N.y, N.x, 0)).normalized(); d = a.cross(N).normalized(); d = -d if d.z > 0 else d; O = P[0][0]
            T = [np.array([((q - O).dot(a), (q - O).dot(d)) for q in t]) for t in P]; lo = np.min([t.min(0) for t in T], 0); hi = np.max([t.max(0) for t in T], 0)
            X, Y = np.meshgrid(np.arange(lo[0] + pitch / 2, hi[0], pitch), np.arange(lo[1] + run / 2, hi[1] + run * .3, run)); C = np.stack([X.ravel(), Y.ravel()], 1); ok = np.zeros(len(C), bool); Q = C - [0, run * .25]
            for t in T:
                s = np.ones(len(C), int) * 0; pos = np.ones(len(C), bool); neg = pos.copy()
                for i in range(len(t)): e = t[(i + 1) % len(t)] - t[i]; cr = e[0] * (Q[:, 1] - t[i][1]) - e[1] * (Q[:, 0] - t[i][0]); pos &= cr >= -1e-6; neg &= cr <= 1e-6
                ok |= pos | neg
            C = C[ok & (rr.random(len(C)) < keep)]; ON = np.array(O); an, dn, nn = np.array(a), np.array(d), np.array(N)
            for cover in (1, 0):          # the half-round tile, and the flat one between two of them with its raised rims
                for c in C:
                    jx, jy, tw, up = rr.normal(0, .006), rr.normal(0, .010), rr.normal(0, .016), rr.uniform(0, .008); own = rr.random()
                    if cover: prof = [(.083 * math.cos(q), .078 * math.sin(q) + .006) for q in arc]; xs = c[0]
                    else: prof = [(-.135, .042), (-.12, .042), (-.118, .012), (0, .010), (.118, .012), (.12, .042), (.135, .042)]; xs = c[0] + pitch / 2
                    for end in (0, 1):
                        y = (end - .5) * (run + .06); w = (1.0 + .10 * end) if cover else 1.; h = .004 + .026 * end
                        for px, pz in prof: V.append(ON + an * (xs + jx + px * k1 * w + y * tw) + dn * (c[1] + jy + y) + nn * (pz * w + h + up)); W.append(own)
                    for px, pz in prof: V.append(ON + an * (xs + jx + px * k1 * w * .86 + y * tw) + dn * (c[1] + jy + y) + nn * (pz * w * .80 + h + up - .006)); W.append(own)
                    for b in (0, n): F += [(k + b + i, k + b + i + 1, k + b + n + i + 1, k + b + n + i) for i in range(n - 1)]
                    k += 3 * n
    if V: mesh("tiles", V, F, mat, own=W); print("tiles", k // (3 * n))


STAIRS = {}
def stairs(keys):
    """The steps are solids one within another: a point with a step above it is not seen."""
    from mathutils.bvhtree import BVHTree
    V, F, n = [], [], 0
    for o in meshes():
        if o.name not in keys: continue
        me = o.data; me.calc_loop_triangles(); v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", v); t = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get("vertices", t); V.append(v.reshape(-1, 3)); F.append(t.reshape(-1, 3) + n); n += len(V[-1])
    STAIRS[0] = BVHTree.FromPolygons(np.concatenate(V).tolist(), np.concatenate(F).tolist(), all_triangles=True)
def inside(q, w): return STAIRS[0].ray_cast(Vector(q) + Vector((0, 0, .004)), Vector((0, 0, 1)))[0] is not None


def wear(o, L, amp, chip=.0, f=1.7, cull=False):
    """The stone as age leaves it: the faces divided to edges of L m, all of it a little out of true, the arrises chipped."""
    from mathutils import noise
    me = o.data; me.calc_loop_triangles(); V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3); T = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get("vertices", T); T = T.reshape(-1, 3)
    _, i, inv = np.unique(np.round(V, 3), axis=0, return_index=True, return_inverse=True); V, T = V[i], inv.ravel()[T]; T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]
    for step in range(16):
        if step == 4 and cull:
            n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); c = V[T].mean(1); hid = np.ones(len(T), bool)
            for p in (c, *[V[T[:, j]] * .97 + c * .03 for j in range(3)]): hid &= np.fromiter((hid[i] and inside(q, w) for i, (q, w) in enumerate(zip(p + n * .012, n))), bool, len(T))
            T = T[~hid]
        E = np.sort(np.stack([T, np.roll(T, -1, 1)], 2).reshape(-1, 2), 1); U, k = np.unique(E, axis=0, return_inverse=True); long = np.linalg.norm(V[U[:, 0]] - V[U[:, 1]], axis=1) > (max(L, 1.) if step < 4 else L)
        if not long.any():
            if step < 4: continue
            break
        mid = np.full(len(U), -1); mid[long] = len(V) + np.arange(long.sum()); V = np.concatenate([V, (V[U[long, 0]] + V[U[long, 1]]) / 2]); M = mid[k.ravel()].reshape(-1, 3); c = (M >= 0).sum(1); out = [T[c == 0]]
        for n in (1, 2):                     # turned so that the one divided (or whole) edge comes first
            t, q = T[c == n], M[c == n]; s = np.argmax((q >= 0) if n == 1 else (q < 0), 1)[:, None]; ix = (np.arange(3)[None] + s) % 3; t, q = np.take_along_axis(t, ix, 1), np.take_along_axis(q, ix, 1); a, b, d = t.T
            if n == 1: out += [np.stack([a, q[:, 0], d], 1), np.stack([q[:, 0], b, d], 1)]
            else: out += [np.stack([a, b, q[:, 1]], 1), np.stack([a, q[:, 1], q[:, 2]], 1), np.stack([q[:, 2], q[:, 1], d], 1)]
        t, q = T[c == 3], M[c == 3]; a, b, d = t.T; x, y, z = q.T; out += [np.stack(w, 1) for w in ((a, x, z), (x, b, y), (z, y, d), (x, y, z))]; T = np.concatenate(out)
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); Nn = np.zeros_like(V); [np.add.at(Nn, T[:, j], n) for j in range(3)]; cnt = np.bincount(T.ravel(), minlength=len(V)).clip(1); Nn /= cnt[:, None]; sharp = np.linalg.norm(Nn, axis=1) < .93
    D = np.array([noise.noise_vector(Vector(v) * f) * amp + noise.noise_vector(Vector(v) * f * 5.3) * (amp * .3) for v in V])
    if chip:
        for i in np.nonzero(sharp)[0]: q = Vector(V[i]); a = max(0., noise.noise(q * 4.1) * .6 + noise.noise(q * 13.) * .55 + noise.noise(q * .7) * .45 - .22); D[i] -= Nn[i] * min(a * chip * 3, chip)
    mats = [s.material for s in o.material_slots]; new = mesh(o.name + "_worn", V + D, T, mats[0], parent=o.parent); new.matrix_world = o.matrix_world.copy(); print("worn", o.name, len(T)); bpy.data.objects.remove(o); return new


# Things made here
def lathe(name, prof, mat, n=40, flute=0., k=0):
    V = [(x * (1 + flute * math.cos(k * 2 * math.pi * i / n)) * math.cos(2 * math.pi * i / n), x * (1 + flute * math.cos(k * 2 * math.pi * i / n)) * math.sin(2 * math.pi * i / n), z) for x, z in prof for i in range(n)]
    o = mesh(name, V, [(a * n + i, a * n + (i + 1) % n, a * n + n + (i + 1) % n, a * n + n + i) for a in range(len(prof) - 1) for i in range(n)], mat, True); bpy.data.objects.remove(o); return bpy.data.meshes[name]


def put_mesh(me, p, size=1., yaw=0., tilt=0.):
    o = bpy.data.objects.new(me.name, me); sc.collection.objects.link(o); o.matrix_world = Matrix.Translation(p) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(tilt, 4, "X") @ (Matrix.Diagonal((*size, 1)) if hasattr(size, "__len__") else Matrix.Scale(size, 4)); return o


def tube(P, r, n=8):
    V, F = [], []
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); a = d.orthogonal().normalized() if abs(d.z) > .9 else d.cross(Vector((0, 0, 1))).normalized(); b = d.cross(a); V += [p + (a * math.cos(6.2832 * j / n) + b * math.sin(6.2832 * j / n)) * (r[i] if hasattr(r, "__len__") else r) for j in range(n)]
        if i: F += [((i - 1) * n + j, (i - 1) * n + (j + 1) % n, i * n + (j + 1) % n, i * n + j) for j in range(n)]
    return V, F


def join(name, parts, mat, smooth=True):
    V, F = [], []
    for v, f in parts: n = len(V); V += list(v); F += [tuple(n + i for i in q) for q in f]
    o = mesh(name, V, F, mat, smooth); bpy.data.objects.remove(o); return bpy.data.meshes[name]


def leafage(name, P, r, mat, per=170, size=.075, fruit=None):
    """Laurel tied round a cord: leaves along the curve P, pointing on and outwards; fruit: a material for berries."""
    V, F, W, L = [], [], [], 0.; bV, bF = [], []
    for a, b in zip(P, P[1:]):
        d = (b - a); l = d.length; d.normalize(); x = d.orthogonal().normalized(); y = d.cross(x)
        for _ in range(int(per * l)):
            q = R.uniform(0, 6.283); out = x * math.cos(q) + y * math.sin(q); o = a + d * R.uniform(0, l) + out * r * R.uniform(.25, .9); g = (d * R.uniform(.3, 1.) + out * R.uniform(.4, 1.) + Vector((0, 0, -.15))).normalized(); w = g.cross(out + d * R.uniform(-.6, .6)).normalized(); u = g.cross(w); z = size * R.uniform(.7, 1.25); n = len(V)
            V += [o, o + g * z * .35 + w * z * .17 + u * z * .05, o + g * z * .35 - u * z * .015, o + g * z * .35 - w * z * .17 + u * z * .05, o + g * z * .72 + w * z * .13 + u * z * .02, o + g * z * .72 - w * z * .13 + u * z * .02, o + g * z - u * z * .06]; W += [R.random()] * 7
            F += [(n, n + 1, n + 2), (n, n + 2, n + 3), (n + 1, n + 4, n + 2), (n + 2, n + 5, n + 3), (n + 2, n + 4, n + 6), (n + 2, n + 6, n + 5)]
    o = mesh(name, V, F, mat, own=W); bpy.data.objects.remove(o); return bpy.data.meshes[name]


def swag(a, b, sag, n=16): return [a.lerp(b, i / n) - Vector((0, 0, sag * (1 - (2 * i / n - 1) ** 2))) for i in range(n + 1)]
def leaf(name, c=(.045, .085, .025)):
    m = Mat(name); r = S(m.t, m.node("ShaderNodeAttribute", attribute_name="own").outputs["Fac"]); q = m.mix(r, tuple(x * .6 for x in c) + (1,), (c[0] * 2.1, c[1] * 1.7, c[2] * 1.5, 1)); q = m.mix((r > .93) * 1., q, (.22, .15, .05, 1)); m.done(q, .42, spec=.45)
    tr = m.node("ShaderNodeBsdfTranslucent", {0: m.mix(.5, q, (.20, .30, .04, 1))}); mx = m.node("ShaderNodeMixShader", {0: .25}); o = [n for n in m.t.nodes if n.type == "OUTPUT_MATERIAL"][0]; m.t.links.new(m.bsdf.outputs[0], mx.inputs[1]); m.t.links.new(tr.outputs[0], mx.inputs[2]); m.t.links.new(mx.outputs[0], o.inputs[0]); return m.mat


def cloth(name, c=(.33, .025, .02)):
    m = Mat(name); n = m.noise(1., 5, .6, m.vec(m.x * 260, m.y * 260, m.z * 260)); f = m.mix(m.ramp(m.noise(1.4, 7), .4, .75) * .4, (*c, 1), (c[0] * 1.35, c[1] * 2.4, c[2] * 2.4, 1)); f = m.mix(m.ramp(m.z, .45, .0) * .35 if not CAP else 0., f, (.20, .13, .08, 1)); m.done(f, .92, n, .0012, spec=.15); m.bsdf.inputs["Sheen Weight"].default_value = .35; return m.mat


def curtain(a, b, z0, z1, mat, folds=9, deep=.07):
    """A hanging cloth between two points, gathered, freely falling."""
    n, k = folds * 12, 24; d = (b - a); w = Vector((-d.y, d.x, 0)).normalized(); ph = [R.uniform(-.5, .5) for _ in range(folds + 2)]
    V = []
    for j in range(k + 1):
        t = j / k; z = z1 + (z0 - z1) * t
        for i in range(n + 1): q = i / n; V.append(a + d * (q + .012 * math.sin(9 * q + 3 * t)) + w * deep * (.55 + .6 * t) * (math.sin(2 * math.pi * folds * q + ph[int(q * folds)] * t) + .35 * math.sin(2 * math.pi * folds * 2.3 * q + 1.7)) + Vector((0, 0, z - a.z + (.02 * math.sin(2 * math.pi * folds * q) if j == k else 0))))
    return mesh("curtain", V, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(k) for i in range(n)], mat, True)


def tripod(mat, coal):
    """A bronze brazier on three legs, as those from Pompeii and Herculaneum."""
    P = [lathe("tri_bowl", [(.02, .86), (.12, .87), (.22, .93), (.27, 1.0), (.29, 1.0), (.285, 1.02), (.26, 1.02), (.2, .95), (.02, .93)], mat)]
    parts = []
    for i in range(3):
        a = 2.0944 * i; e = Vector((math.cos(a), math.sin(a), 0)); parts.append(tube([e * x + Vector((0, 0, z)) for x, z in ((.30, .0), (.33, .03), (.30, .10), (.265, .25), (.245, .5), (.235, .72), (.25, .86), (.29, .95), (.31, 1.03))], [.028, .034, .022, .015, .013, .014, .018, .02, .012], 10))
        f = Vector((math.cos(a + 2.0944), math.sin(a + 2.0944), 0)); parts += [tube([e * .25 + Vector((0, 0, .42)), f * .25 + Vector((0, 0, .42))], .007), tube([e * .262 + Vector((0, 0, .26)), f * .245 + Vector((0, 0, .5))], .006), tube([e * .245 + Vector((0, 0, .5)), f * .262 + Vector((0, 0, .26))], .006)]
    return P + [join("tri_legs", parts, mat), lathe("tri_coal", [(.0, .985), (.1, .99), (.2, .975), (.25, .96)], coal)]


def amphora(name, mat, jug=False):
    h = [(.0, 0), (.035, .01), (.045, .10), (.09, .22), (.15, .45), (.165, .62), (.15, .76), (.09, .85), (.055, .89), (.05, 1.02), (.068, 1.04), (.07, 1.07), (.05, 1.075), (.042, 1.0)] if not jug else [(0, 0), (.07, 0), (.075, .02), (.12, .10), (.14, .2), (.12, .29), (.06, .34), (.05, .40), (.07, .42), (.06, .425), (.04, .38)]
    return lathe(name, h, mat)


def handles(name, mat): return join(name, [tube([Vector((s * x, 0, z)) for x, z in ((.05, 1.0), (.10, 1.01), (.125, .97), (.13, .88), (.12, .79))], .013) for s in (1, -1)], mat)
def ceramic(name, c=(.40, .20, .11)): m = Mat(name); q, ro, d = m.scan("concrete_wall_006", .7, None, c); q = m.weather(q, (), .7, .3, 0); return m.done(q, .8, d, .003)


def lettering(i, p, w, h, yaw):
    """The inscription as the page cuts it (raw/photo/letters), on the marble of its base."""
    m = Mat(f"letters{i}"); D = RAW / "letters"; im = bpy.data.images.load(str(D / f"{i}_map.png")); nr = bpy.data.images.load(str(D / f"{i}_nor.png")); nr.colorspace_settings.name = "Non-Color"
    c = S(m.t, m.node("ShaderNodeTexImage", {0: m.uv}, image=im).outputs[0]); n = S(m.t, m.node("ShaderNodeNormalMap", {"Color": S(m.t, m.node("ShaderNodeTexImage", {0: m.uv}, image=nr).outputs[0]), "Strength": 1.4}).outputs[0])
    c = m.mix(1., c, (.80, .76, .68, 1), "MULTIPLY"); pits = m.ramp(m.noise(60., 3, .7), .34, .26); c = m.mix(pits * .5, c, (.25, .2, .15, 1)); c = m.weather(c, (), .75, .6, 0, occl=0); mt = m.done(c, .62, m.noise(14., 9) * .5 - pits, .0025, n)
    o = mesh(f"letters{i}", [(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], [(0, 1, 2, 3)], mt); u = o.data.uv_layers.new(); u.data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1]); o.matrix_world = Matrix.Translation(p) @ Matrix.Rotation(yaw, 4, "Z"); return o


def weeds(points, src, n, lo=.5, hi=1.3, near=.0, ok=lambda x: True):
    for p in points:
        h = drop(p, p[2] if len(p) > 2 else 60.)
        if h and h[1].z > .8 and ok(h[3]):
            for _ in range(n): place(src, h[0] + Vector((R.gauss(0, near), R.gauss(0, near), 0)), R.uniform(lo, hi))


def scatter_source(name, lod="LOD1", only=None):
    with bpy.data.libraries.load(str(RAW / "model" / name / f"{name}.blend")) as (a, b):
        q = [o for o in a.objects if o.endswith(lod)] or list(a.objects); b.objects = [o for o in q if not only or only in o]
    out = []
    for o in b.objects:
        if o and o.type == "MESH":
            o.matrix_world = Matrix(); out.append(o)
            for s in o.material_slots:
                if s.material: s.material.name = name + "_" + s.material.name
    return out


def place(src, p, size, yaw=None, tilt=0.):
    o = src if isinstance(src, bpy.types.Object) else R.choice(src); q = bpy.data.objects.new(o.name, o.data); sc.collection.objects.link(q)
    q.matrix_world = Matrix.Translation(p) @ Matrix.Rotation(R.uniform(0, 6.28) if yaw is None else yaw, 4, "Z") @ Matrix.Rotation(tilt, 4, "X") @ Matrix.Scale(size, 4); return q


def load(f):
    old = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=str(SITES / f)); return [o for o in bpy.data.objects if o not in old]


GROUND = []
def drop(p, up=60.):
    """The first surface under a point: where, its normal, and which material (the tiles left out; built once)."""
    if not GROUND:
        from mathutils.bvhtree import BVHTree
        bpy.context.view_layer.update(); V, F, K, n = [], [], [], 0
        for o in meshes():
            if o.name.startswith(("tiles", "garland", "palm", "curtain", "letters", "statue", "tri_", "wreath")) or not any(s.material and s.material.name.startswith("p_") for s in o.material_slots): continue
            me = o.data; me.calc_loop_triangles(); v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", v); M = np.array(o.matrix_world); v = v.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; t = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get("vertices", t); i = np.empty(len(me.loop_triangles), int); me.loop_triangles.foreach_get("material_index", i)
            V.append(v); F.append(t.reshape(-1, 3) + n); n += len(v); names = [s.material.name if s.material else "" for s in o.material_slots]; K += [names[j] if j < len(names) else "" for j in i]
        GROUND.extend((BVHTree.FromPolygons(np.concatenate(V).tolist(), np.concatenate(F).tolist(), all_triangles=True), K)); print("ground", len(K), flush=True)
    q, n, i, _ = GROUND[0].ray_cast(Vector((p[0], p[1], up)), Vector((0, 0, -1))); return (q, n if n.z > 0 else -n, None, GROUND[1][i]) if q else None


SCENE = Path(__file__).parent / f"photo_{A.site.split('_')[0]}.py"; exec(compile(SCENE.read_text(), SCENE.name, "exec"))


# ---------------------------------------------------------------------------------------------------------------
# Sky, camera, light
w = bpy.data.worlds.new("sky"); sc.world = w; w.use_nodes = True; t = w.node_tree; bg = t.nodes["Background"]
env = t.nodes.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(str(RAW / "hdri" / f"{SKY[0]}.hdr")); mp = t.nodes.new("ShaderNodeMapping"); tc = t.nodes.new("ShaderNodeTexCoord"); mp.inputs["Rotation"].default_value[2] = math.radians(SKY[1])
t.links.new(tc.outputs["Generated"], mp.inputs[0]); t.links.new(mp.outputs[0], env.inputs[0]); t.links.new(env.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = SKY[2]
w.cycles.sampling_method = "MANUAL"; w.cycles.sample_map_resolution = 4096
sc.render.engine = "CYCLES"; cy = sc.cycles; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "METAL"; pr.get_devices()
for d in pr.devices: d.use = d.type == "METAL"
cy.device = "GPU"; cy.samples = A.spp; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .015; cy.use_denoising = True; cy.denoiser = "OPENIMAGEDENOISE"; cy.max_bounces = 10; cy.diffuse_bounces = 5; cy.glossy_bounces = 4; cy.transmission_bounces = 8; cy.transparent_max_bounces = 24
cy.caustics_reflective = cy.caustics_refractive = False; cy.sample_clamp_indirect = 8; cy.blur_glossy = .5; sc.render.use_persistent_data = True
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
cd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam; cd.clip_start = .05; cd.clip_end = 90000
if A.blend: bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=A.blend, compress=True)
for name in [v for v in (A.view.split(",") if A.view else VIEWS)]:
    if A.view == "none": break
    p, to, lens, ev = VIEWS[name]; p, to = Vector(p), Vector(to); cam.location = p; sc.view_settings.exposure = ev
    if A.flat: cd.type = "PERSP"; cd.lens = lens; cam.rotation_euler = (to - p).to_track_quat("-Z", "Y").to_euler(); W, H = A.width, A.width * 2 // 3
    else: cd.type = "PANO"; cd.panorama_type = "EQUIRECTANGULAR"; cam.rotation_euler = (math.pi / 2, 0, 0); W, H = A.width, A.width // 2
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100; sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 93
    sc.render.filepath = str(Path(A.out) / f"{A.site}_{name}{'_flat' if A.flat else ''}.jpg"); bpy.ops.render.render(write_still=True); print("rendered", name)
