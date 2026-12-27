# The Capitol and its forum (run by photo.py)
SKY = ("kloofendal_48d_partly_cloudy_puresky", 70, 1.)
B = math.radians(33); u2w = Matrix.Rotation(B, 4, "Z")
def at(u, v, z=0.): return u2w @ Vector((u, v, z))
load("uthina/buildings/capitolium/model/capitolium.glb")
# (parts resting on other than their group's basis come as "<group>-<basis>_<material>": joined back to their kind,
# "<group>_<material>", which is what is asked for below)
KIND = {}
for o in meshes(): KIND.setdefault(__import__("re").sub(r"^([a-z0-9]+)-[a-z-]+_", r"\1_", o.name.split(".")[0]), []).append(o)
for n, os_ in KIND.items():
    os_.sort(key=lambda o: o.name != n)
    if len(os_) > 1:
        with bpy.context.temp_override(active_object=os_[0], object=os_[0], selected_objects=os_, selected_editable_objects=os_): bpy.ops.object.join()
    os_[0].name = n
VAR, NOT = ("plan", "view") if A.site.endswith("_plan") else ("view", "plan"); T, PLAN = 8.7, VAR == "plan"
for o in list(meshes()):
    if o.parent and o.parent.name == NOT: bpy.data.objects.remove(o)

# The great temple within: coloured marbles on the walls and the floor, a coffered ceiling (supposed, after the usual)
GIALLO, WHIT, PORPH, SERP, GREY, PAVO = (.55, .36, .17), (.66, .62, .55), (.17, .035, .035), (.045, .085, .055), (.30, .30, .30), (.60, .53, .50)
def veined(m, c, r, k=.4):
    """Marble of colour c: clouds and veins, another piece for each slab (r)."""
    p = m.vec(m.a + r * 37., m.b + r * 23., r * 11.); v = m.ramp((m.noise(1.5, 11, .68, p, 1.6) - .5).abs(), .030, .0); q = m.mix(1., c, m.mix(m.noise(2.6, 9, .65, p), (.72, .68, .64, 1), (1.22, 1.2, 1.16, 1)), "MULTIPLY"); return m.mix(v * k, q, m.mix(.55, q, (.12, .07, .06, 1)))
def veneer(name):
    m = Mat(name); z = m.z - T; w = 2.2; n = (m.U / w).floor(); u = (m.U / w).frac() * w; du = u.min(w - u); band = lambda x, a, b: (x > a) * (x < b)
    r = S(m.t, m.node("ShaderNodeTexWhiteNoise", {"Vector": m.vec(n, m.side * 7. + (z > 1.7) * 3., (z / 1.15).floor() * (z > 7.2))}).outputs["Value"])
    jt, jr = m.blocks(2.2, 1.15, .003); up_ = z > 7.2
    c = m.mix(0., (*WHIT, 1), (0, 0, 0, 1)); c = m.mix(up_ * (jr > .55), c, (*PAVO, 1)); c = m.mix(band(z, 1.75, 6.5) * (du > .24), c, m.mix((n / 2).frac() > .25, (*PAVO, 1), (*GIALLO, 1))); c = m.mix(band(z, 1.75, 6.5) * band(du, .15, .24), c, (*PORPH, 1)); c = m.mix(band(z, 1.75, 1.9) + band(z, 6.35, 6.5), c, (*PORPH, 1))
    c = m.mix(band(z, .35, 1.55), c, m.mix(du > .22, (*GREY, 1), (*GIALLO, 1))); c = m.mix(band(z, .5, 1.4) * (du > .36), c, (*SERP, 1)); c = m.mix(z < .35, c, (*GREY, 1)); c = m.mix(band(z, 6.72, 7.02), c, (*SERP, 1)); c = veined(m, c, r)
    lost = m.ramp(m.noise(.42, 11, .58, None, .3) + m.ramp(z, 2., .0) * .03, .640, .645); cr = m.ramp((m.noise(.7, 12, .6, m.vec(m.U + r * 9, m.z, r * 5.), .6) - .5).abs(), .0028, 0.) * (r > .5); rc, rr, rd = m.scan("plastered_stone_wall", 1.6, None, (.36, .29, .21))
    edge = (band(du, .15, .158) + band(du, .232, .24)) * band(z, 1.75, 6.5) + (du < .003) + up_ * jt; c = m.mix(edge.min(1) * .7, c, (.12, .09, .06, 1)); c = m.mix(cr * .8, c, (.10, .07, .05, 1)); c = m.mix(lost, c, rc); c = m.weather(c, (T,), .55, .5, .5, occl=.6)
    return m.done(c, (.24 + m.noise(1.1, 8) * .35) * (1 - lost) + lost * .9, (m.noise(1.1, 3) * 1.2 - edge * .3 - cr * .4) * (1 - lost) + lost * (rd - 2.), .010, spec=.5)
def sectile(name):
    """Opus sectile: squares of white with discs and lozenges in colour."""
    m = Mat(name); w = 2.4; X, Y = m.a + 1.2, m.b + .4; n, k = (X / w).floor(), (Y / w).floor(); x, y = (X / w).frac() * w - w / 2, (Y / w).frac() * w - w / 2; ax, ay = x.abs(), y.abs(); e = ax.max(ay); r = S(m.t, m.node("ShaderNodeTexWhiteNoise", {"Vector": m.vec(n, k, (e > .98) * 1.)}).outputs["Value"]); odd = ((n + k) / 2).frac() > .25; rad = (x * x + y * y).pow(.5); loz = ax + ay
    c = m.mix(odd, (*WHIT, 1), (*GIALLO, 1)); c = m.mix(odd * (loz < .86), c, (*PAVO, 1)); c = m.mix(odd * (loz < .62), c, (*SERP, 1)); c = m.mix((1 - odd) * (rad < .80), c, (*GREY, 1)); c = m.mix((1 - odd) * (rad < .70), c, (*PORPH, 1)); c = m.mix(e > .98, c, (*GREY, 1)); c = m.mix(e > 1.06, c, (*PAVO, 1)); c = veined(m, c, r)
    g = ((e - .98).abs() < .004) + ((e - 1.06).abs() < .004) + (e > 1.196); cr = m.ramp((m.noise(.8, 12, .6, m.vec(X + r * 9, Y, r * 5.), .6) - .5).abs(), .004, 0.) * (r > .45); lost = m.ramp(m.noise(.6, 11, .6), .665, .67); rc, _, rd = m.scan("gravel_floor_02", 1., None, (.40, .34, .26)); dust = m.ramp(m.noise(.5, 9, .65), .48, .68) * .55; s, _, _ = m.scan("dry_ground_rocks", 1.7, None, (.36, .28, .19))
    c = m.mix(g.min(1) * .7, c, (.12, .09, .06, 1)); c = m.mix(cr * .8, c, (.09, .07, .05, 1)); c = m.mix(lost, c, rc); c = m.mix(dust, c, s); c = m.weather(c, (), .5, 0, 0); return m.done(c, (.16 + m.noise(.9, 7) * .35 + dust * .6).min(.95) * (1 - lost) + lost * .9, (m.noise(1.2, 3) * 1.4 + r * .25 - g * .3 - cr * .5) * (1 - lost) + lost * (rd - 1.2), .010, spec=.5)
def coffers(name):
    m = Mat(name); w = 1.55; x, y = ((m.x + w / 2) / w).frac() * w - w / 2, (m.y / w).frac() * w - w / 2; e = x.abs().max(y.abs()); rad = (x * x + y * y).pow(.5); ang = m.noise(1., 0, 0., m.vec(x * 14, y * 14, 0.)); g, _, d = m.scan("old_planks_02", 1.5, None, (.22, .12, .06)); ros = (rad < .20) * 1.
    c = m.mix(e < .60, g, (.40, .20, .05, 1)); c = m.mix(e < .55, c, m.mix(1., g, (1.1, .5, .4, 1), "MULTIPLY")); c = m.mix(e < .44, c, (.48, .27, .07, 1)); c = m.mix(e < .40, c, (.035, .075, .14, 1)); c = m.mix(ros, c, (.60, .36, .10, 1)); wear_ = m.ramp(m.noise(2.2, 10, .7), .48, .66); c = m.mix(wear_ * .6, c, g); c = m.weather(c, (), .8, 0, 0, occl=.5)
    H = m.ramp(e, .50, .62) * 5. + m.ramp(e, .36, .44) * 4. + ros * (1.5 + ang * 1.5 - rad * 6.) + d * .25; return m.done(c, .55, H, .022)
if PLAN:
    for nm, new, test in (("plan_dressed", "veneer", lambda c, n: abs(c.x) < 12.45 and 12.05 < c.y < 46 and c.z < T + 16.65 and (c.y < 37.95 or abs(c.x) < 8) and (Vector((0, 27, 0)) - Vector((c.x, c.y, 0))).dot(n) > -.6 * (c - Vector((0, 27, c.z))).length), ("plan_wood", "coffers", lambda c, n: abs(n.z) > .9 and c.z > T + 14 and 8. < c.y < 43), ("plan_floor", "sectile", lambda c, n: abs(c.x) < 13.5)):
        o = bpy.data.objects[nm]; me = o.data; ids = [p.index for p in me.polygons if test(p.center, p.normal)]; print(nm, new, len(ids), "of", len(me.polygons))
        q = o.copy(); q.data = me.copy(); q.name = "plan_" + new; sc.collection.objects.link(q); q.data.materials.clear(); mt = bpy.data.materials.new(new); q.data.materials.append(mt)
        import bmesh
        for ob, keep in ((q, True), (o, False)):
            S_ = set(ids); bm = bmesh.new(); bm.from_mesh(ob.data); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if (f.index in S_) != keep], context="FACES"); bm.to_mesh(ob.data); bm.free()

SET = {"veneer": lambda: veneer("p_veneer"), "sectile": lambda: sectile("p_sectile"), "coffers": lambda: coffers("p_coffers"), "marble": lambda: carved("p_marble", (.64, .58, .48)), "base": lambda: carved("p_base", (.66, .62, .54), dirt=.35), "stone": lambda: masonry("p_stone", 1.3, .55, PALE, joint=.005, relief=.015),
       "ashlar": lambda: masonry("p_ashlar", 1.35, .62, WARM), "podium": lambda: masonry("p_podium", 1.5, .65, PALE, relief=.028), "dressed": lambda: masonry("p_dressed", 1.1, .5, (.62, .56, .46), "marble_rock_02", joint=.004, relief=.014, dirt=.5, even=.72),
       "terrace": lambda: paving("p_terrace", 60, 60, (.46, .39, .29)), "paving": lambda: paving("p_paving", 1.45, .95, (.47, .40, .30)), "floor": lambda: paving("p_floor", 1.2, 1.2, (.60, .55, .47), "marble_rock_02", relief=.006, polish=.8, dust=.35, joint=.004),
       "riser": lambda: masonry("p_riser", 1.7, 50, (.52, .45, .34), joint=.005, relief=.02, streak=.2), "step": lambda: paving("p_step", 1.7, .9, (.52, .45, .34), dust=.55),
       "mortar": lambda: plain("p_mortar", (.22, .17, .11)), "dark": lambda: plain("p_dark", (.012, .01, .008)), "wood": lambda: timber("p_wood"), "plaster": lambda: plaster("p_plaster"),
       "dado": lambda: plaster("p_dado", paint=panels((.3,)), broken=.6), "dadot": lambda: plaster("p_dadot", paint=panels((8.7,)), broken=.4), "tile": lambda: roof("p_tile"), "housetile": lambda: roof("p_housetile"),
       "house": lambda: plaster("p_house", (.58, .50, .38), broken=1.), "earth": lambda: soil("p_earth"), "land": lambda: far("p_land"), "water": lambda: water("p_water"),
       **{f"block{i}": (lambda i=i: masonry(f"p_block{i}", 40, 40, tuple(c * (.86 + .09 * i) for c in PALE), relief=.02)) for i in range(4)}}
TL = roof("p_tiles"); tiles(("tile",), TL); tiles(("housetile",), TL, .48, .66, .99, 1.6)
for k, f in SET.items():
    old = bpy.data.materials.get(k)
    if old: old.user_remap(f())

# the stone out of true and chipped
stairs((VAR + "_riser", VAR + "_step"))
for o in list(meshes()):
    k = o.name.split("_", 1)[-1]; g = o.parent.name if o.parent else ""
    if g in ("forum", VAR):
        if k in ("riser", "step"): wear(o, .13, .006, .035, cull=True)
        elif k == "base": wear(o, .07, .002, .012)
        elif o.name in (VAR + "_ashlar", VAR + "_stone"): wear(o, .5 if PLAN else .25, .009, .03)
        elif o.name in ("view_podium", "forum_ashlar"): wear(o, 1.2, .012)
        elif k.startswith("block"): wear(o, .10, .006, .025)
        elif k in ("plaster", "dado", "dadot"): wear(o, 1., .012)
        elif k in ("paving", "floor"): wear(o, .9, .010)

# the inscriptions on their bases
J = json.loads((SITES / "uthina/buildings/capitolium/inscriptions.json").read_text())["panels"]
for i, q in enumerate(J):
    u, v, w, d, h = q["base"]; sl = q.get("slab"); lettering(i, at(u, v - d / 2 - (.008 if sl else .004), q.get("slab_at") or .09 + h / 2), sl[0] if sl else w - .2, sl[1] if sl else h - .82, B)

BR, GILT, RED, LAUREL, CLAY = bronze("p_bronze"), bronze("p_gilt", 1.), cloth("p_cloth"), leaf("p_laurel"), ceramic("p_clay")
COAL = Mat("p_coal"); COAL = COAL.done(COAL.mix(COAL.ramp(COAL.noise(26., 4), .45, .6), (.025, .02, .018, 1), (.30, .28, .26, 1)), .95, COAL.noise(26., 5), .03)
MARB = carved("p_statue", (.68, .63, .54), dirt=.5, streak=.8, relief=.002, size=1.2)
# statues on the forum's bases (the Doryphoros, as on the page), busts on pillars along the porticoes
dor = [o for o in load("../shared/doryphoros.glb") if o.type == "MESH"]
def statue(p, H, yaw, mat):
    P = [o.matrix_world @ Vector(c) for o in dor for c in o.bound_box]; lo, hi = [Vector([f(q[i] for q in P) for i in range(3)]) for f in (min, max)]; M = Matrix.Translation(p) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Scale(H / (hi.z - lo.z), 4) @ Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
    for o in dor: q = bpy.data.objects.new("statue", o.data.copy()); sc.collection.objects.link(q); q.matrix_world = M @ o.matrix_world; q.data.materials.clear(); q.data.materials.append(mat)
for u, v, f, mt in ((31, -55.5, 0, BR), (24.5, -55.5, 0, MARB), (-37, -54, math.pi, MARB)): statue(at(u, v, 2.4 if False else 2.4), 2.0, B + f, mt)
for s in (1, -1): statue(at(s * 12.6, -17.9, 4.9), 2.5, B, BR)
bust = scatter_source("marble_bust_01"); HERM = join("herm", [([(x * a, y * a, z) for z, a in ((0, .30), (.12, .30), (.12, .25), (.16, .22), (1.22, .20), (1.25, .24), (1.34, .26)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(4 * i + j, 4 * i + (j + 1) % 4, 4 * i + 4 + (j + 1) % 4, 4 * i + 4 + j) for i in range(6) for j in range(4)] + [(24, 25, 26, 27)])], MARB, False)
def herm(u, v, f): p = at(u, v, 12. if False else 0.); put_mesh(HERM, p, 1., B + f); place(bust, p + Vector((0, 0, 1.37)), 1.25, B + f)
for v in (-53, -43.5, -34, -24.5, -15): herm(-50.6, v, math.pi / 2); herm(58.6, v, -math.pi / 2)
for u in (-38, -29.5, 25.5, 34, 42.5): herm(u, -7.3, 0)

# laurel hung between the columns, with red ribbons; pots, braziers, jars, a curtain
A2 = 2.0
def festoon(u0, v0, u1, v1, n, z, sag=.5, skip=()):
    a, b = at(u0, v0, z), at(u1, v1, z); d = (b - a) / n; G = leafage(f"garland{u0}{v0}", swag(Vector((0, 0, 0)), d, sag), .075, LAUREL); T = join(f"tie{u0}{v0}", [tube([Vector((0, 0, .05)), Vector((.015, .01, -.25)), Vector((-.01, .02, -.62))], [.02, .035, .045], 6)], RED)
    for i in range(n + 1):
        if i < n and i not in skip: put_mesh(G, a + d * i)
        put_mesh(T, a + d * i, 1., R.uniform(0, 6))
festoon(-45, -62, -45, -12, 17, 4.75); festoon(53, -62, 53, -12, 17, 4.75); festoon(-42.05, -12, -20.5, -12, 7, 4.75); festoon(20.6, -12, 50.05, -12, 10, 4.75); festoon(-42.05, -62, -12.1, -62, 10, 4.75)
if not PLAN:
    for s in (1, -1): festoon(s * 5.6, -.95, s * 17.35, -.95, 5, 8.7 + 5.45)
    festoon(-4.1, -1.15, 4.1, -1.15, 3, 8.7 + 6.7, .7); festoon(-9.4, 23.95, 9.4, 23.95, 5, 8.7 + 8.6, .9)
else:
    CU = [-12.3, -7.6, -2.85, 2.85, 7.6, 12.3]; [festoon(a, -1.0, b, -1.0, 1, T + 13.6, .9) for a, b in zip(CU, CU[1:])]
g = Vector((0, 0, 0)); ALT = leafage("altar_garland", swag(at(-1.75, -28.47, 1.25), at(0, -28.47, 1.25), .42) + swag(at(0, -28.47, 1.25), at(1.75, -28.47, 1.25), .42), .085, LAUREL, 200); put_mesh(ALT, (0, 0, 0))
T3 = tripod(BR, COAL)
for u, v, z, k in ((-6.2, -23.6, 0, 1.25), (6.2, -23.6, 0, 1.25), (0, -27.15, 1.64, .8), *(((-5.2, -2.2, T, 1.5), (5.2, -2.2, T, 1.5), (-3.6, 35.6, T + .04, 1.4), (3.6, 35.6, T + .04, 1.4), (-17.3, 3.9, T, 1.2), (17.3, 3.9, T, 1.2), (-22.3, 3.9, T, 1.2), (22.3, 3.9, T, 1.2)) if PLAN else ((-3.0, -1.9, 8.7, 1.2), (3.0, -1.9, 8.7, 1.2), (-2.9, 22.6, 8.7, 1.25), (2.9, 22.6, 8.7, 1.25), (0, 15.7, 10.0, .75)))): [put_mesh(q, at(u, v, z), k, R.uniform(0, 6)) for q in T3]
pot = scatter_source("planter_pot_clay"); bush = scatter_source("searsia_lucida"); ole = scatter_source("shrub_04"); peri = scatter_source("periwinkle_plant")
def potted(u, v, z, k=2.4, H=1.3):
    p = at(u, v, z); place(pot, p, k); e = [o for o in bush if o.data and len(o.data.polygons) > 2500]; hh = lambda o: max(c[2] for c in o.bound_box) or 1; o = R.choice(e)
    for _ in range(3): place(o, p + Vector((R.gauss(0, .05), R.gauss(0, .05), .19 * k)), H / hh(o) * R.uniform(.8, 1.05))
for s in (1, -1):
    if not PLAN: [potted(s * (5.6 + 2.35 * (i + .5)), -1.0, 8.7) for i in range(0, 5, 2)]
    potted(s * 10.4, -23.3, 0, 2.8, 1.7)
    if not PLAN: potted(s * 8.2, 21.9, 8.7, 2.8, 1.6)
    else: [potted(s * u, v, T, 2.8, 1.7) for u, v in ((9.95, -1.0), (3.3, 8.5), (15.6, 3.8), (24.2, 3.8))]
for v in (-57.6, -45.8, -28.2, -16.4): potted(-44.2, v + .0, 0, 2.4, 1.3); potted(52.2, v, 0, 2.4, 1.3)
for g0 in (45.5, 20.0, -5.5):
    for s in (1, -1): potted(g0 + s * 3.1, -60.9, .32, 2.2, 1.2)
if not PLAN: curtain(at(-1.8, 30.9, 8.7), at(-.75, 30.9, 8.7), 9.65, 15.0, RED, 4, .07); curtain(at(.75, 30.9, 8.7), at(1.8, 30.9, 8.7), 9.65, 15.0, RED, 4, .07)
else:
    for a, b in ((-1.85, -1.0), (1.0, 1.85)): curtain(at(a, 9.75, T), at(b, 9.75, T), T + .05, T + 7.45, RED, 4, .08)
    for s in (1, -1):
        for a, b in ((-1.4, -.75), (.75, 1.4)): curtain(at(s * 19.8 + a, 5.25, T), at(s * 19.8 + b, 5.25, T), T + .04, T + 5.3, RED, 3, .06)
am, jh, jug = amphora("amphora", CLAY), handles("amphora_h", CLAY), amphora("jug", CLAY, True); bask = scatter_source("wicker_basket_01"); pom = scatter_source("food_pomegranate_01")
def jars(u, v, z, n):
    for i in range(n): p = at(u + i * .37 + R.uniform(-.04, .04), v + R.uniform(-.05, .05), z); y, t = R.uniform(0, 6), R.uniform(.05, .11); put_mesh(am, p, 1., B, t); put_mesh(jh, p, 1., B, t)
jars(22.2, -6.75, 0, 5); jars(-36., -6.75, 0, 4); jars(47.8, -6.75, 0, 3)
for u, v in ((-1.0, -27.0), (1.05, -27.3)):
    p = at(u, v, 1.66); place(bask, p, 1.1)
    for _ in range(9): place(pom, p + Vector((R.uniform(-.11, .11), R.uniform(-.08, .08), .05 + R.uniform(0, .06))), .85, None, R.uniform(0, 2))
for u, v, z in ((.7, -26.5, 1.66), (-8.6, -23.4, 0)): put_mesh(jug, at(u, v, z), 1., R.uniform(0, 6))
# gilded bronze on the gables: palmettes at the corners and the top, a wreathed shield in the middle
def palmette(H):
    parts = []
    for i in range(-4, 5):
        a = i * .33; l = H * (1 - .055 * abs(i) ** 1.3); Q = [Vector((math.sin(a * t) * l * t * 1.0, 0, math.cos(a * t * .9) * l * t)) for t in [k / 10 for k in range(11)]]; parts.append(tube(Q, [H * (.018 + .05 * math.sin(math.pi * min(1, k / 10 * .9 + .05)) ** 2) for k in range(11)], 8))
    return join(f"palm{H}", parts + [tube([Vector((-H * .3, 0, 0)), Vector((H * .3, 0, 0))], H * .06)], GILT)
p1, p2 = palmette(1.15), palmette(1.7)
for u, v, z, q in ((0, -1.7, 8.7 + 9.2 + 2.35, p1), (-5.1, -1.6, 8.7 + 9.35, p1), (5.1, -1.6, 8.7 + 9.35, p1), (0, 23.3, 8.7 + 16.4, p2), (-10.5, 23.3, 8.7 + 12.4, p2), (10.5, 23.3, 8.7 + 12.4, p2)) if not PLAN else (): put_mesh(q, at(u, v, z), 1., B)
SH = lathe("shield", [(.0, .10), (.12, .09), (.16, .06), (.34, .05), (.36, .075), (.40, .075), (.42, .03), (.55, .015), (.58, .04), (.62, .035), (.63, 0)], GILT, 64)
for u, v, z, k in ((0, -1.30, 8.7 + 9.98, 1.0), (0, 23.5, 8.7 + 13.7, 1.9)) if not PLAN else ((0, -1.32, T + 22.6, 2.2),):
    o = put_mesh(SH, (0, 0, 0)); o.matrix_world = Matrix.Translation(at(u, v, z)) @ Matrix.Rotation(B, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Scale(k, 4)
    W = leafage(f"wreath{v}", [at(u + math.cos(t) * .78 * k, v - .04, z + math.sin(t) * .78 * k) for t in [2 * math.pi * i / 40 for i in range(41)]], .07 * k, GILT, 130, .10 * k); put_mesh(W, (0, 0, 0))
for s in (1, -1):
    for i in range(5): o = put_mesh(SH, (0, 0, 0)); o.matrix_world = Matrix.Translation((at(s * (5.6 + 2.35 * (i + .5)), -1.15, 8.7 + 6.95) if not PLAN else at(s * (0, 5.2, 9.95, 5.2, 9.95)[i], -.87, T + 18.6))) @ Matrix.Rotation(B, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Scale(.62 if not PLAN else .95, 4)

# plants: in the joints, along the walls' feet, on the slopes; trees round the hill
bpy.context.view_layer.update(); grass = scatter_source("grass_medium_01"); berm = scatter_source("grass_bermuda_01", "zz"); dand = scatter_source("dandelion_01"); weed = scatter_source("weed_plant_02")
hard = lambda k: k.startswith(("p_pav", "p_step", "p_floor", "p_terrace"))
def feet(u0, v0, u1, v1, n, z=1.2):
    for _ in range(n): t = R.random() ** 1.; yield at(u0 + (u1 - u0) * t + R.gauss(0, .035), v0 + (v1 - v0) * t + R.gauss(0, .035), z)
for a in ((-14.1, -21.5, -11.4, -21.55, 40), (11.4, -21.5, 14.1, -21.55, 40), (-14.05, -21.4, -14.05, -12, 120), (14.05, -21.4, 14.05, -12, 120), (-1.95, -28.6, 1.95, -28.6, 34), (-1.95, -25.7, 1.95, -25.7, 30), (-20.5, -12.5, -45, -12.5, 70), (20.5, -12.5, 53, -12.5, 80), (-44.5, -62, -44.5, -12, 110), (52.5, -62, 52.5, -12, 110)):
    P = list(feet(*a)); weeds(P[::2], grass, 3, .7, 1.8, .04, hard); weeds(P[1::4], dand, 1, .8, 1.5, .02, hard); weeds(P[3::4], weed, 1, .9, 1.9, .02, hard)
from mathutils import noise as MN
for _ in range(2600):
    p = at(round(R.uniform(-44, 52) / 1.45) * 1.45 + R.gauss(0, .02), R.uniform(-61, -13), 1.5)
    if MN.noise(p * .13) + MN.noise(p * .5) * .5 < .16: continue
    weeds([p], grass if R.random() < .7 else dand, R.choice((1, 2, 3)), .6, 1.7, .03, hard)
for _ in range(160): p = at(R.uniform(-11, 11), R.uniform(-20, -3), 9.5); weeds([p], grass if R.random() < .6 else weed, 2, .5, 1.2, .02, hard)
for _ in range(260): s = R.choice((1, -1)); p = at(s * R.uniform(3, 15), R.uniform(6.5, 45), 14); weeds([p], grass, 2, .6, 1.4, .03, lambda k: k.startswith("p_pav"))
rock = scatter_source("namaqualand_stones_01"); tree = scatter_source("island_tree_02", "LOD1", "tree_02_LOD1"); tr2 = scatter_source("tree_small_02", "LOD1", "small_02_LOD1"); earth = lambda k: k.startswith(("p_earth", "p_land"))
for _ in range(9000):
    a, r0 = R.uniform(0, 6.283), 75 + 260 * R.random() ** 1.4; weeds([(math.cos(a) * r0, math.sin(a) * r0)], R.choice((grass, grass, bush, ole)), 1, 1., 2.6, 0, earth)
for _ in range(1500): a, r0 = R.uniform(0, 6.283), 85 + 1500 * R.random() ** 1.6; weeds([(math.cos(a) * r0, math.sin(a) * r0, 300.)], tree if R.random() < .7 else tr2, 1, .7, 1.35, 0, earth)
for _ in range(500): a, r0 = R.uniform(0, 6.283), 75 + 150 * R.random(); weeds([(math.cos(a) * r0, math.sin(a) * r0)], rock, 1, .5, 2., 0, earth)

E = 1.65
VIEWS = {"forum": (at(6, -47, E), at(0, 0, 8), 24, .1), "bases": (at(17.3, -27.2, E), at(15.6, -22, 1.6), 26, .1), "stairs": (at(-9.5, -31, E), at(-17.5, -20, 1.6), 24, .0), "portico": (at(-48.4, -16, E), at(-47.6, -60, 2.2), 24, 2.2), "front": (at(0, -2.4, 8.7 + E), at(8, -60, 2), 24, .1), "court": (at(9.5, 9, 8.7 + E), at(0, 34, 13), 24, .3), "air": (at(-75, -115, 48), at(0, -8, 4), 32, 0)}
if PLAN:
    # a soft light in the temple, as in the rooms of the house
    for v, w in ((17., 420.), (30., 420.)): l = bpy.data.lights.new("soft", "AREA"); l.size = 7.; l.energy = w; l.color = (1., .88, .72); o = bpy.data.objects.new("soft", l); o.location = at(0, v, T + 12.5); sc.collection.objects.link(o); o.visible_camera = o.visible_glossy = False
    VIEWS = {"forum": VIEWS["forum"], "front": (at(0, -2.5, T + E), at(0, 9, T + 6.4), 18, .5), "side": (at(27.5, 1.0, T + E), at(15, 6.6, T + 5), 20, .2), "cella": (at(0, 13.2, T + E), at(0, 40, T + 4.5), 18, 1.5), "cella2": (at(6.5, 30, T + E), at(-9, 18, T + 4.), 18, 1.5), "air": VIEWS["air"]}
