# ウティカ湾 古海岸の復元（web/data/palaeo_utica.geojson）

元図: Delile et al. 2015, *Geoarchaeology* 30: 291–306, doi:10.1002/gea.21514, **Fig. 7B**
（前4世紀〜後6世紀。PDF は refs/ に私的研究用として保存。再配布不可）

## 手順
1. PDF の12ページを 400dpi で画像化し、地図Bを切り出す（`panelB_full.png`。枠のピクセル座標は x 97–882, y 34–745）
2. 地理参照
   - 仮説: 図7の説明「範囲は図4と同じ」に従い、地図Bの枠を図4の四隅の経緯度（9°59'2.29"E – 10°11'3.58"E, 37°01'37.68"N – 37°10'22.4"N）に当てる（`test_frame.py`）
   - 図4の地理参照の検算: 図4のウティカの点は Pleiades 315248 から約100m
   - 地図Bの標高点のうち、近くの DEM（AWS Terrain Tiles z13）の山頂と標高が合う7点と、ウティカを基準点にしてアフィン変換を最小二乗で当てはめる（`georef.py`, `fit.py`）
   - 結果は **RMSE 約480m**（`affine.json`）
   - 地図B付属の縮尺（2km＝149px）は実際の範囲と合わない。そのため模式図として扱い、縮尺は使っていない
3. 海域（水色）をマスクして輪郭を抽出し、太い黒線（先行研究の海岸線）も抽出して、どちらも経緯度に変換する（`vectorize.py`）

4. 枠の外への延長（`extend_east.py`）: 図の海域は枠の東端まで達するが、枠の外は現代の地形のままで、湾と外海の間にメジェルダ川河口の新しい陸地（古代より後の砂州・三角州）が細長く残っていた。海域が東端に接する区間について、東端から現代の海岸線（OpenStreetMap、z12）までの陸地を海として加える（`extension: true`、確実性 Inferred、約5.8km²）。図にもとづかない推定

実行:
`uv run --with pillow --with numpy --with scikit-image --with shapely python vectorize.py <作業dir> web/data/palaeo_utica.geojson`

延長は vectorize.py のあとに `python extend_east.py web/data/palaeo_utica.geojson`（作り直すと置き換わる）。そのあと `scripts/sea/build_sea_mask.py` で海のマスクも作り直す。

作業dirには `panelB_full.png`, `affine.json`, `dem/` を置く。

## 限界
- 元図は期間全体（前4世紀〜後6世紀）をまとめた模式図で、特定の年の海岸線ではない
- 位置の誤差は約500m
- 対象範囲（図の枠）の外は復元していない（東端から現代の海岸線までの延長だけは推定で加えている）
- Pleuger et al. 2019（QSR 220）の古地理図は未確認（閲覧制限）
