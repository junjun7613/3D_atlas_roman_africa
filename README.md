# Digital Roman Africa — Africa Proconsularis 3D Atlas

ローマ期北アフリカ（Africa Proconsularis）の3D地形アトラス。ブラウザで動作。

## 使い方
```sh
cd web && python3 -m http.server 8765   # → http://localhost:8765/
```

## データ更新
```sh
scripts/fetch_data.sh          # raw/ に元データを取得
python3 scripts/build_data.py  # web/data/*.geojson を生成
uv run --with pandas --with pyarrow --with numpy python scripts/build_milestones.py  # web/data/milestones.geojson
python3 scripts/build_texts.py [--check]  # web/data/texts.json（--check で Humanitext のリンク先を確認）
uv run --with shapely --with mapbox-vector-tile --with numpy python scripts/build_regions.py  # web/data/regions.geojson
```

## 構成
- `raw/` 元データ（Pleiades CSV、Itiner-e GeoPackage、AWMC GeoJSON、LIRE parquet）
- `scripts/build_milestones.py` LIRE から里程標を抽出し、同じ座標の石を1地点にまとめる。マイル数（「mil(ia) N」か最終行の数字）と起点（「a Karthagine」など）を本文から自動で読み取り、最寄りの道路までの距離を付ける
- `scripts/data/classical_passages.json` 古典文献の箇所（下書き、42箇所：プリニウス『博物誌』32、ストラボン『地理誌』17巻3章10）。箇所ごとに Pleiades ID（または地点のない地方の目印）、主題、日本語の題と要約、注を持つ。要約は原文から作ったもので翻訳ではない
- `scripts/build_texts.py` Perseus の原文を切り出し、Humanitext Reader と Perseus（Scaife）へのリンクを付けて `web/data/texts.json` を作る。プリニウスは標準の「巻.節」で引用するが、Humanitext と Perseus は「巻.章」で番号を振るため、Perseus XML の節の区切りから章を求める（NH 5.24 は 5.4章）。長い章は Humanitext で #1, #2 に分かれるので、後半にある箇所は元データで指定する
- `scripts/build_regions.py` 地方の範囲と地方名の線を作る。ビュザキウム・ゼウギタナ・トリポリタナは、Barrington Atlas の地方名の位置（Pleiades の「BAtlas Map Label Location」）と、プリニウスがその地方に挙げる町（NH 5.23–25, 5.27）を囲む凸包に、7・15・24km の幅をとった3重の輪（15kmの輪を旅の判定に使う）。リビュフェニキア人とガエトゥリ人は Pleiades に Barrington Atlas の地図区画しかないため、区画に内接する楕円。どれも OpenStreetMap の水域（海と大きな潟）で切り抜く
- 古典文献：地点の詳細パネルに、その地点に触れた箇所の要約・原文（折りたたみ）・リンクを表示。ビュザキウムなど地点のない地方は、字間を空けたラテン語の地方名で示す。地方名をクリックすると、その地方だけ縁をぼかした淡い紫の範囲が現れ、記述が開く。陸路の旅では、記述のある地点（道から3km以内）に最も近づく点の前後3kmの間と、地方の範囲に入ってから6kmの間、要約のカードを表示する（地方の中にいる間は時刻の欄に地方名を出す）。複数の地点に触れる箇所は、旅で最初に出会う地点でだけ出す
- 里程標：地図に出土地点を表示し、クリックで碑文の一覧（年代・マイル数・本文・EDCS/EDH へのリンク）を表示する。見渡しモードでは5km以内の里程標もタグで示す。陸路の旅では、経路から500m以内の里程標の前後800mを通る間、碑文のカードを表示する
- `scripts/build_data.py` 対象範囲（東経7–19.5°、北緯29.5–37.7°、シチリア・マルタ除外）と時代（roman / late-antique）で抽出
- `web/index.html` MapLibre GL JS 5.20（地形: AWS Terrain Tiles / terrarium）
- `web/data/` 生成データ
- 地点の詳細パネルの「この場所から周囲を見渡す」で、その地点の目の高さ（2〜300m）から360°見回せる。地形は実寸（起伏の強調なし）、地名は引き出し線で地上の位置を指し、距離と方位角を表示。地形の陰になる地点は破線（標高データによる概算の見通し判定）。目の高さは、カメラ直下の地形メッシュのマス（z14で約15m）の四隅のうち最も高い点から測る（斜面でカメラがメッシュの面の下に入り、手前の地面に穴が開くのを防ぐため。斜面では地点の標高より数m高くなる）。地上2mでは下を向けるのを20°までに制限（足元のデータが1〜2画素しかなく一色になるため）
- サイドバーの「旅（陸路・海路）」の陸路：出発地と目的地（地点の詳細パネルで選ぶ）を Itiner-e の道路網の最短経路で結び、目の高さからたどる。徒歩・荷車で1日30km。日の出30分後に発ち、休みを挟んで日没ごろ着くとして時刻を表示（地方太陽時）。季節（夏至・春分秋分・冬至）をサイドバーと旅の操作パネルで選べ、太陽の高さ・方位と日の長さが変わる（赤緯 ±23.68°／0°、後2世紀の黄道傾斜）。「年代で絞り込む」がオンのときは、その年で旅をする：建設年の記録がその年より後の道路は経路探索で4倍の距離として避け、避けられずに通る区間は地図に破線で示して道路名と年を挙げる（記録は舗装・整備の年で、前身の道があった可能性があるため、通行不可にはしない）。沿道の里程標はその年までに建てられた石（年代の下限 ≤ その年）だけ、見渡しのタグと経由地はその時代の地点だけにする。旅の途中で年を変えても、経路は出発時のまま空・霧の色と地形の陰影は太陽の高度・方位で変わり、日と日の間は夜営として5秒止まる。地点と最寄りの道路の間は直線でつなぐ。道路網は全体が1つにつながっている（頂点を1e-5°で同一視）
- 同じく海路：海に面した地点（海から8km以内）どうしを、海上の最短航路で結んで船上からたどる。航路は海のマスク（`web/data/sea_mask.png`、0.005°≈500m四方、OpenFreeMap z10 から、`scripts/sea/build_sea_mask.py`）の上の A* 探索：OpenStreetMap の水域のうち外海につながる部分で、ウティカ湾の復元範囲ではローマ期の海で置き換える。陸に接するマスは3倍の費用として岸から離し、そのあと陸に接しないマスだけを通る限り直線に引き直す（直線の区間は岬や島に接するマスを通らない）。海のマスは、125m四方の16の小区画がすべて水面のときだけ海とする（防波堤・土手道・細い岬を通り抜けないため）。海岸線は z10 で描き、海岸にかかる部分は z12 で描き直す。ジェルバ島のエル・カンタラの土手道（古代から）は、現代の橋の切れ目があっても閉じている。出発・到着は地点から最寄りの海上のマス。帆船は約4.5ノット、日の出30分後から日没ごろまで進み夜は停泊（1日約100km、速さの表示は陸路と同じく「1日＝…」）。目の高さの最低は甲板4m。船は航海映像と同じ商船の想定図（全長24m、`film/src/Scene.tsx`）を three.js（esm.sh から読み込み）の MapLibre カスタムレイヤーで描き、視点は船尾（船の中心の9.5m後ろ）。旅の間は航路の線を隠し、差し込み地図に示す。年代で絞り込むと沿岸のタグと主要都市はその時代の地点だけ。海岸線は現代（ウティカ湾を除く）
- 海面：地形用の標高ソース（`dem`）では、海のマスク（約2km広げたもの）の中で0m未満を0mにしている（`flatSea`）。標高タイルは海底の深さ（ETOPO1）を持つため、水域の図形が海底に沈み、船上からは海面が数十m下に見えていた。マスクから遠い内陸の低地（メルリール湖 −30m など）はそのまま。ローマ期のウティカ湾（復元の海域、約50m四方で塗ったもの）の中は、現代の陸地でも0mにする（船が浮かぶように）。見渡しモード・旅の間は、湾を地図用の淡い水色ではなく海と同じ色で塗る。旅の差し込み地図にも湾を描く。陰影・色分け用の `shade` ソースは海底を保つ
- `web/voyage/` カルタゴ→ウティカ航海の対話型プレーヤー（`film/` で `npm run build:player` により生成）。サイドバーの「航海（船上の視点）」から開く。湾は期間全体（前4〜後6世紀）の復元なので年は指定せず、季節だけを選べる（初めは陸路の旅と同じ季節。`?season=summer|equinox|winter`）
- `film/` 航海映像のソース（Remotion / three.js）。詳しくは `film/README.md`

## データとライセンス
| データ | 出典 | ライセンス |
|---|---|---|
| 地点 | Pleiades (pleiades.stoa.org) | CC BY 3.0 |
| ローマ道路 | Itiner-e static version 2024 — de Soto, P., Pažout, A., Brughmans, T. et al. (2025) *Itiner-e: a high-resolution dataset of roads of the Roman Empire*, Scientific Data, doi:10.1038/s41597-025-06140-z; データ doi:10.5281/zenodo.17122148 | CC BY 4.0 |
| 古海岸（ウティカ湾、前4〜後6世紀） | Delile et al. 2015, *Geoarchaeology* 30: 291–306, doi:10.1002/gea.21514, Fig. 7B から作成（手順は `scripts/palaeo_utica/README.md`） | 派生データ（出典明記） |
| 里程標 | LIRE v3.0 — Kaše, V., Heřmánková, P., Sobotková, A. et al., doi:10.5281/zenodo.8431452（EDCS・EDH の統合データ） | CC BY 4.0 |
| 古典文献の原文 | Perseus Digital Library（PerseusDL/canonical-latinLit, canonical-greekLit） | CC BY-SA 4.0 |
| 属州境界（後200年） | AWMC geodata (github.com/AWMC/geodata) | ODbL |
| 標高 | AWS Terrain Tiles（SRTM, GMTED, ETOPO1 ほか） | 各提供元の条件 |

## 既知の制約
- 海岸線・河川は現代の地形。ウティカ湾だけ古海岸を図層として重ねている（位置誤差 約500m）。標高 −2m 未満を海として着色
- 標高タイルは読み込み時に3×3メディアンフィルタをかけている（`web/index.html` の `demclean` プロトコル）。z14–15 はフィルタ後の z13 から3次Bスプラインで補間して作る（双線形だと15mごとに傾きが折れ、陰影が地平線へ向かう帯になる）。処理済みのタイルは地形用と陰影用の2つのソースで共有し、PNG に戻さず ImageBitmap で渡す。陸路の旅では、この先12kmの標高タイル（z11–13）と4kmの水域タイル（z14）を先読みする。SRTMの針状ノイズが目の高さや起伏の強調で尖った山に見えるため。航海映像の地形と同じ処理
- 見渡しモード・陸路の旅では、MapLibre の近接面（これより手前を描かない距離）を目の高さの30%（最低0.5m）まで縮めている（`web/index.html` の `_calculateNearFarZIfNeeded` の差し替え）。既定では画面の高さ/50 ピクセル分で、地上の視点では約130m 先まで地面が切り取られ、画面下部に地形の裏側とタイル縁の壁が縦縞となって映っていた。MapLibre の内部メソッドに依存するため、版を上げたら見渡しモードの足元を確認する
- AWMCの属州境界は線データで、本範囲では断片的（2本のみ）
- Itiner-e の元データは EPSG:3395（World Mercator）。`build_data.py` で WGS84 に逆投影している
- 現代のダム湖：北緯27–38°・東経5–21°の現代のダム湖・貯水池796か所（OpenStreetMap で water=reservoir / basin・landuse=reservoir、1ha以上。シディ・サレム湖、ベニ・ハルーン湖、シディ・エル・バラク湖など。名前が sebkha / chott の天然の塩湖は除外。ダム湖なのに lake と記録されたエル・ウアレブ湖は追加）は、当時は陸地なので地図から水面を外している（`web/data/modern_reservoirs.geojson`、輪郭を80m広げたもの。`scripts/reservoirs/`：Geofabrik の国別データ（チュニジア・アルジェリア・リビア・マルタ・シチリア/サルデーニャ）から `allres_pbf.py` で抜き出し、`allout.py` で書き出す）。ベースマップのベクタータイルを `osmres` プロトコルに通し、この範囲に9割以上が入る水域の図形を落として再エンコードする（MapLibre の `within` は面に効かないため）。ダム湖にかからないタイルはそのまま通す。標高データはそこでは水面の高さ（SRTM、2000年）なので、地面は沈んだ谷底より高い平らな面になる。点線の輪郭で位置を示す。天然の湖・塩湖（イシュケル湖、Chott el-Fejaj など）、涸れ川、ジェルバ島への渡りはそのまま
- 年代フィルタ：地点は Pleiades の時代区分（roman＝前30〜後300 など）による粗い判定。道路は `Cons_per_e`（建設者・年）がある149区間のみ、その年より前を薄く表示（里程標などに基づく建設・改修記録で、初建設とは限らない）
- 里程標は LIRE（位置と年代の両方があるラテン碑文だけを集めた部分集合）による196基・107地点で、網羅的ではない。座標は出土地点で、石は動かされていることがある。約8割が道路から1km以内。マイル数を読み取れたのは69基、起点が刻まれているのは13基だけ
- 古典文献の要約はアトラス用の下書きで、専門家の校閲を経ていない。地点との対応（住民名から町への対応、「その島」の比定など）はこちらの判断で、注に記した。Humanitext の日本語訳は AI による下訳で、全文には付いていない
- 地方の範囲は境界ではなく目安。古代に定まった境界はなく、後の属州ビュザケナの境界とも別物
- `raw/awmc_roads.geojson` は現在未使用（Itiner-e に置き換え）

## 公開（GitHub Pages）
サイトは `gh-pages` ブランチ（web/ の中身だけ）から配信する。web/ を変えたら、main にコミットしてから次を実行する。

```sh
git push origin main
git push origin "$(git subtree split --prefix web)":refs/heads/gh-pages
```

（`git subtree split` は web/ の履歴だけのコミットを作り、それを gh-pages に送る。同じ内容なら同じコミットになるので、何度実行しても安全。）
