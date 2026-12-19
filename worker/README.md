# 編集サービス（専門家による入力）

アトラス（`web/index.html`）と都市の詳細マップ（`web/site.html`）に、ログインした専門家だけが使える「編集」を付けるための小さなサービスです（Cloudflare Worker）。

## 仕組み
- 専門家は GitHub アカウントでログインする（権限は公開プロフィールの読み取りだけ。GitHub のトークンは保存せず、ログイン名だけを署名つきのセッションにして7日間使う）。
- 編集できるのは `web/data/edits/editors.json`（main ブランチ）に GitHub のログイン名が載っている人だけ。それ以外の人はログインできても編集ボタンが出ず、サービスも受け付けない（403）。
- 編集は1件ずつの「操作」として、`web/data/edits/places.json`（地点）・`web/data/edits/site-<都市>.json`（建物・碑文・出土物）に追記される。追記先はブランチ `edits` で、そこから main へのプルリクエストを1つ開いておき、編集のたびに内容と典拠をコメントする。最後のプルリクエストがマージか却下されたあとの編集は、main から作り直した `edits` に積む。
- ページは読み込みのときに `web/data/edits/` の操作を順に当てる（ビルドのデータはそのまま）。ログインした編集者には、審査中の操作も「審査中」の印つきで見える。公開されるのは、プルリクエストをマージして Pages に反映したとき。
- 典拠（src）はすべての操作で必須。

操作の種類：`place.set`・`place.add`（地点の名前・種類・種別・年代・説明・位置）、`building.set`・`building.add`（建物の名前・ラテン語名・種類・年代・見渡しモードの年・説明・出典・図の番号・位置）、`inscr.link`・`find.link`（都市全体の一覧の碑文・出土物を建物に結び付ける）、`inscr.add`・`find.add`（LIRE・Wikidata にない碑文・出土物を加える。詳細マップでは `site-<都市>.json`、アトラスでは `inscriptions.json`・`finds.json`）、`text.add`（古典文献の記述、`texts.json`）、`milestone.add`（里程標、`milestones.json`）。

## 現地の写真
- 編集者は、詳細マップ（`web/site.html`）と3Dモデル（`web/model.html`・`web/monument.html`）の「＋ 現地の写真を加える」から、スマホのカメラで撮った写真を加えられる（`web/photo.js`・`web/photos3d.js`）。
- その場で撮るほか、スマホに入っている写真を選ぶこともできる。撮った位置は、写真に記録された GPS があればそれ、なければ撮ったばかり（10分以内）の写真に限ってそのときのスマホの位置（前に撮った写真では使わない。方位計も同じ）。向きはスマホの方位計（写真に記録があればそれ）。どちらも、地図かモデルの上をクリック（タップ）して直せる。モデルの上で指定した点は、経緯度のほかにモデルの座標（`set.xyz`・`set.model`）も残る。
- 写真はページで長辺2000px（と480pxの縮小版）にして送る。そのとき写真の中のメタデータ（カメラの記録した位置など）は外れる。画像は R2 のバケット（`PHOTOS`）に置かれ、`GET /photo/<id>.jpg` で誰でも見られる（id は推測できない）。
- 何が・どこから写っているかは操作 `photo.add`（`site-<都市>.json`。位置 `set.at`、向き `set.heading`、説明、建物、撮影者、ライセンス）として、ほかの編集と同じくプルリクエストで確認される。直しは `photo.set`。マージまでは、ログインした専門家にだけ「審査中」として見える。ページを開いているあいだは1分ごとに読み直すので、ほかの専門家の写真もすぐに出る。
- 電波がないときは写真を端末（IndexedDB）に溜め、つながったときに送る。

## 設定（一度だけ）
1. **GitHub OAuth App** を作る（GitHub → Settings → Developer settings → OAuth Apps → New）。
   - Homepage URL: `https://junjun7613.github.io/3D_atlas_roman_africa/`
   - Authorization callback URL: `https://<worker の URL>/callback`（手順3で決まる URL。あとで直せる）
   - Client ID と Client secret を控える。
2. **Fine-grained personal access token** を作る（Settings → Developer settings → Personal access tokens → Fine-grained）。
   - Repository access: このリポジトリだけ
   - Permissions: Contents = Read and write、Pull requests = Read and write
3. **Worker を公開する**（Cloudflare の無料アカウント）：
   ```sh
   cd worker
   npx wrangler login
   npx wrangler secret put GITHUB_CLIENT_ID
   npx wrangler secret put GITHUB_CLIENT_SECRET
   npx wrangler secret put GITHUB_TOKEN          # 手順2のトークン
   npx wrangler secret put SESSION_SECRET        # 長いランダムな文字列（例: openssl rand -hex 32）
   npx wrangler r2 bucket create atlas-photos    # 現地の写真の置き場（wrangler.toml の [[r2_buckets]]）
   npx wrangler deploy                           # https://atlas-edit.<アカウント>.workers.dev
   ```
   `wrangler.toml` の `ALLOWED_ORIGINS` に、ページを開くオリジン（GitHub Pages と手元の確認用）を並べる。
4. OAuth App の callback URL を、手順3の URL の `/callback` にする。
5. `web/data/edits/config.json` を `{"api": "https://atlas-edit.<アカウント>.workers.dev"}` にして、Pages に反映する。これでページに「専門家ログイン（編集）」が出る（空のあいだは出ない）。

## 編集者を加える
`web/data/edits/editors.json` の `editors` に GitHub のログイン名を足して main に push する（Pages への反映は不要。サービスは main のファイルを読む）。

## 手元での確認
`node worker/test/harness.mjs` で、偽の GitHub を相手にサービスを :8767 で動かせる。`web/data/edits/config.json` を `{"api": "http://localhost:8767"}` にし、`web/` を :8766 で配信してログインする（ログインは GitHub を通らずに通る）。`/_user/<名前>` で次にログインする人を変え、`/_state` でプルリクエストとコメント、`/_merge` でマージの代わり。
