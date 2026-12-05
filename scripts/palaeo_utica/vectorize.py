"""Vectorize the sea (blue) and the 'previous studies' coastline (thick black arc) of Fig. 7B."""
import sys, os, json
import numpy as np
from PIL import Image
from skimage import measure, morphology
from shapely.geometry import Polygon, LineString, box, mapping
from shapely.ops import unary_union

S = sys.argv[1]; OUT = sys.argv[2]
aff = json.load(open(os.path.join(S, "affine.json")))
cx, cy = np.array(aff["x"]), np.array(aff["y"])
img = np.asarray(Image.open(os.path.join(S, "panelB_full.png")).convert("RGB")).astype(int)
X0, X1, Y0, Y1 = 97, 882, 34, 745
r, g, b = img[..., 0], img[..., 1], img[..., 2]
print("sample sea px", img[300, 700], "sample fan", img[450, 520])

# Sea: light blue. Close small gaps left by labels and dashed arrows.
sea = (b > 180) & (g > 150) & (r < 140)
sea[:Y0, :] = False; sea[Y1 + 1:, :] = False; sea[:, :X0] = False; sea[:, X1 + 1:] = False
sea = morphology.binary_closing(sea, morphology.disk(4))
sea = morphology.remove_small_objects(sea, 400)
sea = morphology.remove_small_holes(sea, 400)

def to_ll(pts):  # pts as (row, col)
    return [(float(cx @ [c, r_, 1]), float(cy @ [c, r_, 1])) for r_, c in pts]

polys = []
for cnt in measure.find_contours(np.pad(sea, 1).astype(float), 0.5):
    cnt = cnt - 1
    if len(cnt) < 50: continue
    p = Polygon([(c, r_) for r_, c in cnt]).buffer(0)
    if p.area > 2000: polys.append(p)
sea_px = unary_union(polys).simplify(1.5)
frame_px = box(X0, Y0, X1, Y1)
sea_px = sea_px.intersection(frame_px)
print("sea polygons:", getattr(sea_px, "geoms", [sea_px]).__len__() if hasattr(sea_px, "geoms") else 1, "area px", round(sea_px.area))

def poly_ll(p):
    ext = to_ll([(y, x) for x, y in p.exterior.coords])
    holes = [to_ll([(y, x) for x, y in i.coords]) for i in p.interiors]
    return Polygon(ext, holes)
geoms = list(sea_px.geoms) if hasattr(sea_px, "geoms") else [sea_px]
sea_ll = unary_union([poly_ll(p) for p in geoms])

# Shoreline = sea boundary minus the figure frame (where the sea simply runs off the map).
inner = frame_px.buffer(-3)
shore_px = sea_px.boundary.intersection(inner)
shore_lines = [l for l in (shore_px.geoms if hasattr(shore_px, "geoms") else [shore_px]) if l.length > 15]
shore_ll = [LineString(to_ll([(y, x) for x, y in l.coords])) for l in shore_lines]

# Previous-studies coastline: thick black arc (dark, thicker than text strokes).
dark = (r < 60) & (g < 60) & (b < 60)
thick = morphology.binary_opening(dark, morphology.disk(3))
lab = measure.label(thick)
arc = None
for reg in measure.regionprops(lab):
    if reg.area > 300 and reg.bbox[3] - reg.bbox[1] > 80:
        arc = reg
if arc is not None:
    ys, xs = np.nonzero(lab == arc.label)
    order = np.argsort(xs); xs, ys = xs[order], ys[order]
    pts = []
    for x in range(xs.min(), xs.max() + 1, 6):
        sel = ys[xs == x]
        if len(sel): pts.append((float(sel.mean()), float(x)))
    prev_ll = LineString(to_ll(pts))
    print("previous coastline arc pts:", len(pts))
else:
    prev_ll = None; print("arc not found")

extent_ll = Polygon(to_ll([(Y0, X0), (Y0, X1), (Y1, X1), (Y1, X0), (Y0, X0)]))

SRC = ("Delile, H. et al. (2015) The geoarchaeology of Utica, Tunisia: the paleogeography of the Mejerda delta "
       "and hypotheses concerning the location of the ancient harbor. Geoarchaeology 30: 291-306, "
       "doi:10.1002/gea.21514, Fig. 7B")
METHOD = (f"Fig. 7B digitised; georeferenced by affine fit to 7 spot heights matched to DEM peaks + Utica "
          f"(RMSE {aff['rmse_m']:.0f} m). Schematic source map.")
common = {"source": SRC, "method": METHOD, "rmse_m": round(aff["rmse_m"]), "period": "4th c. BC – 6th c. AD",
          "periodStart": -350, "periodEnd": 550}
feats = [{"type": "Feature", "geometry": mapping(sea_ll),
          "properties": {**common, "kind": "sea", "certainty": "Conjectured",
                         "label": "ローマ期の海域（ウティカ湾・海の回廊）"}}]
for l in shore_ll:
    feats.append({"type": "Feature", "geometry": mapping(l),
                  "properties": {**common, "kind": "shoreline", "certainty": "Conjectured", "label": "ローマ期の推定海岸線"}})
if prev_ll is not None:
    feats.append({"type": "Feature", "geometry": mapping(prev_ll),
                  "properties": {**common, "kind": "previous_coastline", "certainty": "Superseded",
                                 "label": "先行研究の海岸線（Paskoff & Trousset 1992; Chelbi et al. 1995）",
                                 "source": SRC + " (black line: coastline of the previous studies, rejected by Delile et al.)"}})
feats.append({"type": "Feature", "geometry": mapping(extent_ll),
              "properties": {**common, "kind": "extent", "label": "復元の対象範囲（この外は未復元）"}})
def rnd(o):
    if isinstance(o, float): return round(o, 5)
    if isinstance(o, (list, tuple)): return [rnd(v) for v in o]
    if isinstance(o, dict): return {k: rnd(v) for k, v in o.items()}
    return o
json.dump({"type": "FeatureCollection", "features": rnd(feats)}, open(OUT, "w"), ensure_ascii=False)
print("wrote", OUT, len(feats), "features")
