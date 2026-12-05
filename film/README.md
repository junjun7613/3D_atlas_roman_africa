# 旅映像（試作）: CARTHAGO → UTICA

ローマ期のカルタゴからウティカへの1日の航海を、150秒に圧縮した試作映像。Eostrata「The Last Autumn Before the War」を参考にしている。

## 使い方
```sh
cd film
npm install                 # node_modules は Dropbox の同期対象から除外済み
npm run studio              # Remotion Studio でプレビュー
npm run render              # out/voyage.mp4 を書き出し（1280×720, 30fps, 150秒、船首方向の固定視点）
npm run build:player        # 対話型プレーヤーを ../web/voyage/ に書き出し（アトラスに埋め込み）
```

アトラスの紹介動画（約3分、1920×1080、音声解説つき）:
```sh
npm run promo                     # 映像 → out/promo.mp4（音声なし。連番画像は一時フォルダに書き出す）
RESUME_FROM=trip npm run promo    # 指定した場面から撮り直す（前の場面は撮らずに再生だけする）
npm run promo:voice               # 解説文（promo/narration.tsv）を macOS の読み上げ（Kyoko）で音声にし、重ねる
npm run promo:mix                 # promo/voice/ の音声を重ねるだけ → out/promo_narrated.mp4
```
- 現在の声は Google Cloud Text-to-Speech の Chirp 3 HD（Charon）。作り直し: `node promo/synth.mjs --engine google --voice ja-JP-Chirp3-HD-Charon && npm run promo:mix`（API キーは環境変数 `GOOGLE_TTS_API_KEY` か `~/.config/atlas-promo/google_tts_key`。解説文が Google に送られる）
- AivisSpeech（アプリを起動しておく）: `node promo/synth.mjs --engine aivis --list` で声の一覧、`--engine aivis --speaker <ID>` で合成。`--scenes look,miles --out ../out/voice_samples` で聞き比べ用のサンプルだけを作る
- `npm run promo:voice` は macOS の読み上げ（Kyoko）で作り直す（promo/voice/ を上書きする）
- 英語版: どのコマンドにも `PROMO_LANG=en` を付ける。解説文は promo/narration_en.tsv、音声は promo/voice_en/、場面の長さは timing.mjs の英語用の表、字幕とカードは capture.mjs の `T(日本語, 英語)`。出力は out/promo_en.mp4 と out/promo_narrated_en.mp4（アトラスの画面表示は日本語のまま）
  ```sh
  PROMO_LANG=en node promo/synth.mjs --engine google      # en-US-Chirp3-HD-Charon
  PROMO_LANG=en npm run promo && PROMO_LANG=en npm run promo:mix
  ```
- 場面の長さは `promo/timing.mjs` で固定している（Kyoko の読み上げ＋約3.5秒）。声を替えても映像は撮り直さなくてよい
- 声の差し替え: `promo/voice/` に場面名のファイル（`title.wav`、`overview.m4a` など。wav・m4a・mp3・aiff・flac）を置いて `npm run promo:mix`。各場面の頭から1秒後に始まる。場面より長い音声は警告が出る（文を縮めるか、`timing.mjs` で場面を延ばして撮り直す）
- クレジットの「解説音声」の表記は `timing.mjs` の `VOICE_CREDIT`。変えたら `RESUME_FROM=credits npm run promo` で最後の場面だけ撮り直す
- 解説文では固有名詞をカタカナ、数字を漢字で書く（読み上げがラテン文字や数字を読み違えるため）
- 読み上げの読み違いは `promo/readings.tsv`（表記<TAB>読み）で直す（道路網→どうろもう、里程標→りていひょう など）。`npm run promo:voice` のときだけ使い、`narration.tsv` は原稿のまま残す。`[[slnc 100]]` は100ミリ秒の無音（トゥッガの「っ」）
`promo/capture.mjs` が `web/` を配信し、ヘッドレスの Chrome（Playwright の Chrome for Testing）でアトラスを操作して1フレームずつ撮る。ページの時計（performance.now・requestAnimationFrame）を仮想化し、地図のタイルが揃うのを待ってから撮るので、読み込みが遅くてもカメラの動きは滑らか。テロップとタイトルはページに重ねた要素。撮影には地形タイルの取得を含めて30分〜1時間かかる。

アトラス（`web/`）の「航海（船上の視点）」から、対話型プレーヤーを開ける。
- 船尾甲板の固定視点。ドラッグで360°見回し、ホイールでズーム、ダブルクリックかFキーで前を向く
- 再生・一時停止（スペースキー）、シーク、速度の切り替え
- 船の位置と見ている方向をアトラスへ postMessage で送り、地図上に赤い点と扇形で表示する

データを作り直すとき（プロジェクトのルートで実行）:
```sh
uv run --with numpy --with pillow --with scipy --with scikit-image --with shapely --with mapbox-vector-tile \
  python film/data/prepare.py
cp web/data/palaeo_utica.geojson film/public/
```

## 構成
- `data/prepare.py`：高さマップ（`public/terrain.png`）、水域マスク、航路、地名を作る
  - 水域: 現代の水域は OpenStreetMap、復元範囲の中は Delile et al. 2015 図7B によるローマ期のウティカ湾
  - 航路: 水域の上で、岸から少し離れる最小コスト経路
- `src/astro.ts`：太陽位置（Meeus の低精度アルゴリズム）
  - 検算: 2024年夏至のカルタゴの日の出は計算 04:00 UT、実際の値 04:01 UT
  - 時刻は UT から求めた地方平均太陽時。ΔT（後150年で約2.6時間）は地球の自転角に影響しないので、日の出と日の入りの時刻には効かない
- `src/timeline.ts`：映像の時刻、航海の時刻、船の位置、カメラ
- `src/Scene.tsx`：地形、海、空（three.js の Sky）、太陽光、船、航跡、古海岸の線
- `src/Overlay.tsx`：地名ラベル、時刻表示、典拠つきテロップ、クレジット
- `src/load.ts`：データの読み込み。航路の平滑化（`smoothRoute`）もここで行う
- `src/player/main.tsx`：アトラスに埋め込む対話型プレーヤー（見回し、再生操作、方位表示）

## 画面のぶれ（v0.1）の原因と修正
- 原因：航路は約80m格子の最小コスト経路で、細かくジグザグしている。そのため船の向きが1フレームごとに0.5〜0.9°揺れていた。空撮カメラは船から約2.6km離れた位置にあり、この揺れが拡大されて画面全体がぶれた
- 修正：航路を10m間隔に取り直し、ガウス平滑化（σ=120m）をかけた。向きの変化率のぶれは1フレームあたり最大0.69°から0.05°に下がった
- あわせて行った変更：
  - 出航と到着で、速度が急に変わらないように加減速をつけた
  - 遠くで水面と陸がちらつかない（z-fighting）よう、深度バッファを対数深度に変えた

## 仮定（映像の中でも明示）
| 項目 | 値 | 根拠 |
|---|---|---|
| 日付 | 夏至（後150年6月24日、ユリウス暦）。プレーヤーでは春分・秋分（3月22日）、冬至（12月22日）も選べる | 仮定。年は天体計算のためだけに置き、画面には出さない（湾はローマ期全体の復元） |
| 出航 | 日の出の30分後 | 仮定 |
| 船速 | 平均4.5ノット | Casson, L. 1951, "Speed under Sail of Ancient Ships", *TAPA* 82（順風時の商船） |
| 航路 | 水上の最小コスト経路（約54km） | 史料にもとづく航路ではない |
| 地形の誇張 | 陸の高さ×1.6 | 見やすさのため |

## 既知の制約
- 復元範囲（Delile 図7Bの枠）の外は、現代の海岸線のまま
  - 東端（東経10.21°付近）では、復元した湾と現代の陸地が直線で接している（映像の中で説明）
- 船は一般的なローマの丸型商船を模した簡単な形状（全長約24m、横帆1枚、舷側の舵2本）で、特定の沈没船を再現したものではない
- 海面は平らな面に、さざ波の法線マップを重ねただけ（うねりはない）。遠くで模様の縞が出ることがある
- 視点の高さ：船尾甲板から約1.9m

### ウェブ公開用
`npm run promo:web` で、日本語版と英語版を圧縮して web/video/ に書き出す（各約40MB、GitHub の50MBの警告未満）。web/video/index.html が再生ページで、アトラスの画面下の「紹介動画」からリンクしている。動画を作り直したら、これも実行し直す。
