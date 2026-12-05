import sys, os, math
sys.argv = [sys.argv[0], sys.argv[1]]
exec(open(os.path.join(os.path.dirname(__file__), "georef.py")).read().split("rows = []")[0])
# Fig.4 frame (deg), panel B frame (px)
W, E, N, Sth = 9 + 59/60 + 2.29/3600, 10 + 11/60 + 3.58/3600, 37 + 10/60 + 22.4/3600, 37 + 1/60 + 37.68/3600
X0, X1, Y0, Y1 = 97, 882, 34, 745
def frame(px, py):
    return W + (px - X0) / (X1 - X0) * (E - W), N - (py - Y0) / (Y1 - Y0) * (N - Sth)
print("Utica via frame:", frame(*UTICA_PX), "Pleiades:", UTICA_LL)
for (px, py), h in SPOTS:
    lon, lat = frame(px, py)
    e, plon, plat = search(lon, lat, h, radius_km=0.8)
    print(f"label {h:>4}  frame=({lon:.4f},{lat:.4f}) e={elev(lon,lat):6.1f}   max within 0.8km={e:6.1f} at ({plon:.4f},{plat:.4f})")
