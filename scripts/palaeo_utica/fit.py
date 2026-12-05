import sys, os, math, json
sys.argv = [sys.argv[0], sys.argv[1]]
exec(open(os.path.join(os.path.dirname(__file__), "test_frame.py")).read().split('print("Utica via frame"')[0])
KMX = 111.32 * math.cos(math.radians(37.08)); KMY = 110.95
# Use spot heights whose nearby DEM peak matches the label within ~35 %, plus Utica (Fig. 4 georeference).
USE = {136, 175, 36, 100, 20, 30}
gcps = []
for (px, py), h in SPOTS:
    if h not in USE and not (h == 160 and py < 400): continue
    if h == 20 and px > 600: continue   # the eastern '20' did not match the DEM
    lon, lat = frame(px, py)
    e, plon, plat = search(lon, lat, h, radius_km=0.8)
    gcps.append((px, py, plon, plat, f"spot {h} m (DEM {e:.0f} m)"))
gcps.append((UTICA_PX[0], UTICA_PX[1], 10.0613, 37.0553, "Utica (Fig.4 georef; Pleiades 10.0600,37.0559)"))
A = np.array([[px, py, 1] for px, py, *_ in gcps]); bx = np.array([g[2] for g in gcps]); by = np.array([g[3] for g in gcps])
cx, *_ = np.linalg.lstsq(A, bx, rcond=None); cy, *_ = np.linalg.lstsq(A, by, rcond=None)
res = []
for (px, py, lon, lat, name) in gcps:
    flon, flat = cx @ [px, py, 1], cy @ [px, py, 1]
    d = math.hypot((flon - lon) * KMX, (flat - lat) * KMY) * 1000
    res.append(d); print(f"{name:45s} residual {d:5.0f} m")
print(f"RMSE {math.sqrt(sum(r*r for r in res)/len(res)):.0f} m")
# compare frame-only transform at Utica
print("frame-only Utica error:", round(math.hypot((frame(*UTICA_PX)[0]-10.0613)*KMX,(frame(*UTICA_PX)[1]-37.0553)*KMY)*1000), "m")
json.dump({"x": cx.tolist(), "y": cy.tolist(), "gcps": gcps, "rmse_m": math.sqrt(sum(r*r for r in res)/len(res))}, open(os.path.join(S, "affine.json"), "w"), indent=1)
