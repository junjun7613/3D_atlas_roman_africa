# Even, bright light for showing the House of the Laberii in Blender, its rooms included. In Blender, with
# web/data/sites/uthina/buildings/laberii/model/laberii_full.glb imported: Scripting tab > Open > this file > Run (it can be run again after
# changing the numbers). Every surface gives off a little of its own colour, so that closed rooms are lit too;
# a pale sky and a soft sun keep the shapes.
import bpy
from math import radians

GLOW = 0.42        # the surfaces' own light: 0 none, 1 flat and shadowless
SKY = 0.35         # the light from all round, out of doors
SUN = 1.2          # the sun
HIDE_ROOFS = False  # True: look in from above

for m in {s.material for o in bpy.data.objects if o.type == "MESH" for s in o.material_slots if s.material}:
    if not m.use_nodes:
        continue
    for n in [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"]:
        base, glow = n.inputs["Base Color"], n.inputs.get("Emission Color") or n.inputs["Emission"]   # (Blender 4 / 3)
        if base.is_linked:
            m.node_tree.links.new(base.links[0].from_socket, glow)
        else:
            glow.default_value = base.default_value
        n.inputs["Emission Strength"].default_value = GLOW

scene = bpy.context.scene
world = scene.world or bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
for n in world.node_tree.nodes:
    if n.type == "BACKGROUND":
        n.inputs["Color"].default_value = (0.85, 0.92, 1.0, 1)
        n.inputs["Strength"].default_value = SKY

sun = bpy.data.objects.get("display_sun")
if not sun:
    sun = bpy.data.objects.new("display_sun", bpy.data.lights.new("display_sun", "SUN"))
    scene.collection.objects.link(sun)
sun.data.energy, sun.data.angle = SUN, radians(5)
sun.rotation_euler = (radians(40), 0, radians(35))

scene.view_settings.view_transform = "Standard"   # (AgX and Filmic, the usual settings, dull the colours)
scene.view_settings.exposure = 0

for name in ("roofs", "portico_roof"):
    o = bpy.data.objects.get(name)
    for p in ([o, *o.children_recursive] if o else []):
        p.hide_viewport = p.hide_render = HIDE_ROOFS

# the 3D views: rendered with this sky and sun
for w in bpy.context.window_manager.windows:
    for a in w.screen.areas:
        if a.type == "VIEW_3D":
            sh = a.spaces.active.shading
            sh.type, sh.use_scene_lights_render, sh.use_scene_world_render = "RENDERED", True, True
