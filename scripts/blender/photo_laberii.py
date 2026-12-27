# The House of the Laberii (run by photo.py): the model with its painting and mosaics
SKY = ("kloofendal_48d_partly_cloudy_puresky", 20, 1.)
load("uthina/buildings/laberii/model/laberii_full.glb")
def picture_of(mt):
    for n in mt.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image and n.outputs[0].links and any(l.to_socket.name in ("Base Color", "Color", "A", "B", "Color1", "Color2") for l in n.outputs[0].links): return n.image
def mosaic(name, im, tint=None):
    """Tesserae: the picture, worn and dusty, on a ground that has settled, each stone a little up or down."""
    m = Mat(name); g = m.node("ShaderNodeTexVoronoi", {"Vector": m.P, "Scale": 85., "Randomness": .45}, feature="DISTANCE_TO_EDGE"); e = m.ramp(S(m.t, g.outputs[0]), .10, .02); v = m.node("ShaderNodeTexVoronoi", {"Vector": m.P, "Scale": 85., "Randomness": .45}); own, _, _ = m.split(S(m.t, v.outputs["Color"]))
    c = S(m.t, m.node("ShaderNodeTexImage", {0: m.uv}, image=im).outputs[0]) if im else m.mix(0., (*(tint or (.5, .46, .38)), 1), (0, 0, 0, 1)); c = m.mix(1., c, m.grey(own * .42 + .70), "MULTIPLY"); c = m.mix(e * .55, c, (.20, .165, .12, 1))
    dust = m.ramp(m.noise(.8, 9, .65), .50, .74); c = m.mix(dust * .45, c, (.42, .33, .22, 1)); lost = m.ramp(m.noise(.7, 11, .6, None, .3), .712, .718); mr, _, md = m.scan("gravel_floor_02", .9, None, (.36, .31, .24)); c = m.mix(lost, c, mr); c = m.weather(c, (), .5, 0, 0)
    return m.done(c, (.30 + dust * .5 + lost * .4 + own * .12), (own * .35 - e * .6 + m.noise(1.2, 3) * 7.) * (1 - lost) + lost * (md - 1.5 + m.noise(1.2, 3) * 7), .0035, spec=.45)
def stucco(name):
    """The columns: brick and stone under white stucco, the lower part red."""
    def f(m): z = m.z - .1; return m.mix((z > 1.28) * 1., (.30, .05, .03, 1), (.12, .03, .02, 1)), (z < 1.31) * 1.
    return plaster(name, (.68, .63, .54), paint=f, broken=.55, relief=.008)
def rainwater(name):
    """Two centimetres of clear water over a mosaic: refracted and mirrored to the eye, and letting the light down to the
    stones and back (Cycles drops light that glass has bent, and left them black)."""
    m = Mat(name); h = m.noise(3.2, 4, .5) + m.noise(14., 3) * .2; bu = m.node("ShaderNodeBump", {"Height": h, "Distance": .022}); g = m.node("ShaderNodeBsdfGlass", {"Color": (.96, .99, .98, 1), "IOR": 1.33, "Roughness": .0, "Normal": S(m.t, bu.outputs[0])})
    lp = m.node("ShaderNodeLightPath"); tr = m.node("ShaderNodeBsdfTransparent", {0: (.96, .985, .975, 1)}); mx = m.node("ShaderNodeMixShader", {0: S(m.t, lp.outputs["Is Shadow Ray"]).max(S(m.t, lp.outputs["Is Diffuse Ray"]))}); o = m.node("ShaderNodeOutputMaterial")
    m.t.links.new(g.outputs[0], mx.inputs[1]); m.t.links.new(tr.outputs[0], mx.inputs[2]); m.t.links.new(mx.outputs[0], o.inputs[0]); return m.mat
old = {m.name: m for m in list(bpy.data.materials)}; CUT, TILE, WOOD, BR, CLOTH = {}, None, timber("p_wood"), bronze("p_bronze"), cloth("p_cloth")
garden = {int(o.name[7:]): [o.matrix_world @ v.co for v in o.data.vertices] for o in meshes() if o.name[7:].isdigit() and o.name.startswith("garden_")}
for o in [o for o in meshes() if o.name[7:].isdigit() and o.name.startswith("garden_")]: bpy.data.objects.remove(o)
tiles(("roof",), roof("p_tiles"))
for k, mt in old.items():
    b = k.split(".")[0]; new = None; im = picture_of(mt)
    if b.startswith("wall_painting"): new = plaster("p_" + k, image=im, broken=.45, dirt=.5) if im else plaster("p_" + k, paint=panels((.1,), 2.4, 2.9), broken=.5)
    elif b == "column_stucco": new = stucco("p_column")
    elif b == "stone": new = carved("p_stone", (.60, .54, .44), dirt=.6)
    elif b == "basin_stone": new = masonry("p_basin", 40, 40, (.56, .48, .36), relief=.012)
    elif b in ("door", "wood"): new = timber("p_" + k)
    elif b == "bronze": new = BR
    elif b == "roof": m = Mat("p_roof"); c, ro, d = m.scan("concrete_wall_006", 2.2, None, (.50, .43, .33)); new = m.done(m.weather(c, (), .9, 0, 0), .9, d, .008)
    elif b in ("court",) or k in [s.name for o in bpy.data.objects if o.name == "gravel" for s in o.material_slots]: m = Mat("p_court"); c, ro, d = m.scan("gravel_floor_02", 1.3, None, (.27, .215, .145)); q, _, dq = m.scan("dry_ground_rocks", 1.6, None, (.36, .27, .17)); k2 = m.ramp(m.noise(.8, 8), .42, .62); new = m.done(m.mix(k2 * .7, c, q), .92, d * (1 - k2 * .5) + dq * k2, .012)
    elif b == "floor_mosaics": new = mosaic("p_floors", im)
    elif b == "floor_edge": new = plain("p_edge", (.40, .34, .26))
    elif b in ("uthina_laberii_rural", "uthina_laberii_hunt", "uthina_ikarios", "rural", "sea", "hunt", "ikarios"): new = mosaic("p_" + k, im)
    elif b in ("signinum", "basin_mortar"): m = Mat("p_" + k); c, ro, d = m.scan("gravel_floor_02", .6, None, (.42, .25, .17)); new = m.done(m.weather(c, (), .7, .4, 0), .7, d, .004)
    elif b == "water_deep": new = water("p_" + k)
    elif b == "water_clear": new = rainwater("p_" + k)
    elif any(s.material == mt for o in bpy.data.objects if o.name.startswith("curtain") and o.type == "MESH" for s in o.material_slots): new = CLOTH
    elif any(s.material == mt for o in bpy.data.objects if o.name.startswith("room33") for s in o.material_slots): new = mosaic("p_" + k, None, (.55, .51, .43) if "ground" in str([o.name for o in bpy.data.objects if o.name.startswith("room33") and any(s.material == mt for s in o.material_slots)]) else (.12, .11, .10))
    elif any(s.material == mt for o in bpy.data.objects if o.name.startswith("doryphoros") for s in o.material_slots): new = carved("p_statue", (.68, .63, .54), relief=.002, size=1.2, streak=.8)
    if new: mt.user_remap(new)
# The garden, planted anew where the model has it: hedges and clipped balls of leaves, lawns gone a little wild, a tree
def foliage(name, pts, size, mat):
    """Leaves at (place, outward) pairs."""
    V, F, W = [], [], []
    for o, out in pts:
        g = (out * R.uniform(.5, 1.2) + Vector((R.gauss(0, .5), R.gauss(0, .5), R.gauss(.25, .45)))).normalized(); w = g.cross(Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1)))).normalized(); u = g.cross(w); z = size * R.uniform(.6, 1.3); n = len(V)
        V += [o, o + g * z * .35 + w * z * .24 + u * z * .05, o + g * z * .35 - u * z * .02, o + g * z * .35 - w * z * .24 + u * z * .05, o + g * z * .72 + w * z * .18, o + g * z * .72 - w * z * .18, o + g * z - u * z * .05]; W += [R.random()] * 7
        F += [(n, n + 1, n + 2), (n, n + 2, n + 3), (n + 1, n + 4, n + 2), (n + 2, n + 5, n + 3), (n + 2, n + 4, n + 6), (n + 2, n + 6, n + 5)]
    return mesh(name, V, F, mat, own=W)
from mathutils import noise as MN
BOX, MYRT, DARK = leaf("p_box", (.040, .075, .022)), leaf("p_myrtle", (.035, .068, .028)), plain("p_twigs", (.018, .016, .010)); e1 = Vector((math.cos(TURN), math.sin(TURN), 0)); e2 = Vector((-e1.y, e1.x, 0)); UPV = Vector((0, 0, 1))
def lump(p): return 1 + .55 * MN.noise(p * 2.3) + .3 * MN.noise(p * 6.)
for k in [*range(3, 7), *range(8, 12), *range(13, 17), *range(18, 22)]:
    P = garden[k]; a0, a1 = min(p.dot(e1) for p in P), max(p.dot(e1) for p in P); b0, b1 = min(p.dot(e2) for p in P), max(p.dot(e2) for p in P); ln = a1 - a0 > b1 - b0; d, w = (e1, e2) if ln else (e2, e1); l0, l1 = (a0, a1) if ln else (b0, b1); c = ((b0 + b1) if ln else (a0 + a1)) / 2; pts = []
    for _ in range(int((l1 - l0) * 2600)):
        q = R.uniform(-.35, math.pi + .35); x, z = math.cos(q), math.sin(q); t = R.uniform(l0, l1); o = d * t + w * c; f = lump(o); rr = R.uniform(.72, 1.) * f; pts.append((o + w * x * .155 * rr + UPV * (-.06 + (z * .23 + .02) * rr), (w * x + UPV * z)))
    foliage(f"hedge{k}", pts, .045, BOX); box = [d * t + w * (c + s * .11) + UPV * z for t in (l0, l1) for s in (-1, 1) for z in (-.26, .06)]; mesh(f"hedge_in{k}", box, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (1, 3, 7, 5)], DARK)
for k in range(28, 39):
    P = garden[k]; lo, hi = [Vector([f(p[i] for p in P) for i in range(3)]) for f in (min, max)]; c, h = (lo + hi) / 2, (hi - lo) / 2; pts = []
    for _ in range(int(16000 * h.x * h.z)): n = Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0, 1))).normalized(); q = R.uniform(.82, 1.) * (1 + .13 * MN.noise((c + n * h.x) * 4.)); pts.append((c + Vector((n.x * h.x, n.y * h.y, n.z * h.z)) * q, n))
    foliage(f"ball{k}", pts, .055, MYRT); core = lathe(f"core{k}", [(max(.001, h.x * .8 * math.sin(t)), -h.z * .8 * math.cos(t)) for t in [math.pi * i / 10 for i in range(11)]], DARK, 20); put_mesh(core, c)
grass, dand, peri, weed, gaz = scatter_source("grass_medium_01"), scatter_source("dandelion_01"), scatter_source("periwinkle_plant"), scatter_source("weed_plant_02"), scatter_source("flower_gazania")
for k in (2, 7, 12, 17):
    P = garden[k]; a0, a1 = min(p.dot(e1) for p in P), max(p.dot(e1) for p in P); b0, b1 = min(p.dot(e2) for p in P), max(p.dot(e2) for p in P); mesh(f"bed{k}", [e1 * a + e2 * b + UPV * -.215 for a, b in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))], [(0, 1, 2, 3)], soil(f"p_bed{k}", .45, 1.6))
    for _ in range(int((a1 - a0) * (b1 - b0) * 420)):
        p = e1 * R.uniform(a0 + .1, a1 - .1) + e2 * R.uniform(b0 + .1, b1 - .1) + UPV * -.22
        if MN.noise(p * .9) > -.42: place(grass, p, R.uniform(.45, 1.1))
    for _ in range(int((a1 - a0) * (b1 - b0) * 2.2)): p = e1 * R.uniform(a0 + .3, a1 - .3) + e2 * R.uniform(b0 + .3, b1 - .3) + UPV * -.22; place(R.choice((dand, peri, peri)), p, R.uniform(.7, 1.1))
    for n, (u0, v0, u1, v1) in enumerate(((a0, b0, a1, b0), (a0, b1, a1, b1), (a0, b0, a0, b1), (a1, b0, a1, b1))):
        for _ in range(int(math.hypot(u1 - u0, v1 - v0) * 2.2)): t = R.random(); place(peri if R.random() < .75 else weed, e1 * (u0 + (u1 - u0) * t + R.gauss(0, .06)) + e2 * (v0 + (v1 - v0) * t + R.gauss(0, .06)) + UPV * -.2, R.uniform(.6, 1.1))
T = garden[22]; tp = sum(T, Vector()) / len(T); tree = scatter_source("island_tree_02", "LOD1", "tree_02_LOD1"); hh = max(v.co.z for v in tree[0].data.vertices); place(tree, Vector((tp.x, tp.y, -.3)), 5.2 / hh, 2.)
# furnishings
COAL = Mat("p_coal"); COAL = COAL.done(COAL.mix(COAL.ramp(COAL.noise(26., 4), .45, .6), (.025, .02, .018, 1), (.30, .28, .26, 1)), .95, COAL.noise(26., 5), .03); CLAY = ceramic("p_clay"); MARB = carved("p_bust", (.68, .63, .54), dirt=.3, relief=.002, size=1.)
T3 = tripod(BR, COAL); am, jh, jug = amphora("amphora", CLAY), handles("amphora_h", CLAY), amphora("jug", CLAY, True); bask, pom, pot, ole = scatter_source("wicker_basket_01"), scatter_source("food_pomegranate_01"), scatter_source("planter_pot_clay"), scatter_source("searsia_lucida")
def brazier(x, y, k=.9): [put_mesh(q, (x, y, .1), k, 1.) for q in T3]
brazier(-4.3, -15.6); brazier(-22.0, -10.6, .8)
for q in ((-14.4, -9.2), (-9.6, 8.2), (8.0, -14.2), (12.3, 1.2)):
    p = Vector((*q, .1)); place(pot, p, 2.2); o = max(ole, key=lambda o: len(o.data.polygons)); [place(o, p + UPV * .42, 1.1 / max(v.co.z for v in o.data.vertices)) for _ in range(3)]
for i in range(3): p = Vector((-4.75 + i * .12, -20.55 + i * .37, .1)); put_mesh(am, p, .9, 2., .07); put_mesh(jh, p, .9, 2., .07)
b = Vector((-.45, -15.2, .1)); place(bask, b, 1.1); [place(pom, b + Vector((R.uniform(-.11, .11), R.uniform(-.08, .08), .05 + R.uniform(0, .05))), .85, None, R.uniform(0, 2)) for _ in range(9)]; put_mesh(jug, (-.2, -15.75, .1), 1., 1.)
# what a photographer adds indoors: a wide soft light under the ceiling, not itself seen
def soft(x, y, z, w, watt, c=(1., .86, .68)): l = bpy.data.lights.new("soft", "AREA"); l.size = w; l.energy = watt; l.color = c; o = bpy.data.objects.new("soft", l); o.location = (x, y, z); sc.collection.objects.link(o); o.visible_camera = o.visible_glossy = False
soft(-23.5, -8.6, 4.2, 3., 60., (.85, .92, 1.)); soft(-2.3, -17.9, 3.9, 4., 170.); soft(5.4, -19.2, 3.5, 1.4, 45.); soft(7.2, -20.0, 3.5, 1.4, 45.); soft(-5.2, 12.6, 3.6, 1.1, 30.); soft(-17.75, -1.6, 3.6, .9, 25.); soft(-13.8, -18.2, 3.6, 1.4, 30.); soft(-16.8, 9.2, 3.8, 3.5, 110.)
E = 1.65
VIEWS = {"portico": ((-13.5, -3.3, .1 + E), (-3, -2.2, 1.0), 22, .8), "court": ((3.6, -3.1, -.2 + E), (-6, .5, 1.1), 24, .4), "garden": ((-5.9, .6, -.2 + E), (4, -6, .8), 22, .4), "room33": ((-3.6, -19.4, .1 + E), (-1.6, -14.5, .6), 18, 1.5), "pool": ((-21.9, -7.2, .1 + E), (-26.5, -9.4, .4), 20, 2.0),
         "room7": ((-5.25, 12.3, .1 + E), (-2.2, 12.95, .1), 18, 1.9),
         "room17": ((-17.75, -1.6, .1 + E), (-15.4, -1.75, .3), 18, 1.8),
         "room12": ((-18.7, 9.8, .1 + E), (-12.7, 6.3, 1.2), 18, 1.6),
         "room38": ((5.15, -20.2, .1 + E), (6.9, -17.3, .9), 18, 1.25),
         "room30": ((-13.6, -18.4, .1 + E), (-16.0, -20.9, .5), 18, 1.8)}
