"""The statue of the court's garden in the House of the Laberii's 3D model: Polykleitos' Doryphoros, from the 3D scan
of the plaster cast KAS11 in the Royal Cast Collection, Copenhagen (Statens Museum for Kunst; CC0):
https://commons.wikimedia.org/wiki/File:Spydbæreren_(doryforos)_-_KAS11.stl, kept as
raw/sites/uthina/art/doryphoros_smk_kas11.stl. Thinned to TRIS triangles, made HEIGHT m high, its feet at the
origin, facing +z (glTF). That such a statue stood in this house is conjecture: the type was copied all over the
Roman world; it is not a find from Uthina.
Run: /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python scripts/blender/doryphoros.py
"""
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix

ROOT = Path(__file__).resolve().parent.parent.parent
TRIS, HEIGHT = 36000, 1.45
UP, FRONT = (0.07, 0.77, 0.64), (-1, 0, 0)   # roughly, in the scan's own axes (it lies askew); set true by the plinth

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
bpy.ops.wm.stl_import(filepath=str(ROOT / "raw" / "sites" / "uthina" / "art" / "doryphoros_smk_kas11.stl"))
o = bpy.context.view_layer.objects.active
print("scan:", len(o.data.polygons), "triangles; size", [round(v, 1) for v in o.dimensions], "bounds", [tuple(round(c, 1) for c in p) for p in (o.bound_box[0], o.bound_box[6])])
o.data = o.data.copy()
m = o.modifiers.new("thin", "DECIMATE"); m.ratio = TRIS / len(o.data.polygons)
bpy.ops.object.modifier_apply(modifier="thin")
me = o.data
# upright and facing -y by the plinth's faces: the mean normal of the faces looking nearly that way
n = np.array([f.normal[:] for f in me.polygons]); area = np.array([f.area for f in me.polygons])


def settle(d):
    d = np.array(d, float) / np.linalg.norm(d)
    for deg in (20, 12, 6, 3, 2):
        k = n @ d > np.cos(np.radians(deg)); d = (n[k] * area[k, None]).sum(0); d /= np.linalg.norm(d)
    return d


up = settle(UP)
front = np.array(FRONT, float); front -= up * (front @ up); front = settle(front)
front -= up * (front @ up); front /= np.linalg.norm(front)
me.transform(Matrix([[*np.cross(-front, up)], [*(-front)], [*up]]).to_4x4())   # rows: the new x, y, z
lo = [min(v.co[k] for v in me.vertices) for k in range(3)]; hi = [max(v.co[k] for v in me.vertices) for k in range(3)]
s = HEIGHT / (hi[2] - lo[2])
me.transform(Matrix.Scale(s, 4) @ Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
for f in me.polygons:
    f.use_smooth = True
me.materials.clear()
o.name = "doryphoros"
out = ROOT / "web" / "data" / "shared" / "doryphoros.glb"
bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", export_yup=True, export_materials="NONE", export_texcoords=False)
print("wrote", out, out.stat().st_size, "bytes", len(me.polygons), "triangles; foot", [round((hi[k] - lo[k]) * s, 2) for k in range(3)])
