// What only the amphitheatre of Uthina has in the viewer (web/monument.html): its viewpoints and what the page says of
// the model (scripts/blender/uthina_amphitheatre.py). u, v: the model's axes, from the middle of the arena.
export const facing = [0, 0];   // (one put down on the map looks to this point)

export const basisLegend = `<span class="sw" style="background:#7f9bb3"></span>遺跡の写真による（寸法は INP の数値と写真の比から）<br>
  <span class="sw" style="background:#9b86c2"></span>写真に見える形を、崩れた所までめぐらせたもの（上の段の席、外壁とアーチの階）<br>
  <span class="sw" style="background:#d9803f"></span>推定（欄干、アーチの数、アーチの裏の通路、まわりの地面のならし）<br>地形は標高データのまま。平面の位置と大きさは OpenStreetMap の輪郭による`;

export const views = ({ X, at, over, eye, orbit, back, read }) => {
  const [, AB, , POD, ZO, ZI, ZS] = X.arena;
  return [
  ["東の上空から", () => over(-95, -120, 75, 0, 0)],
  ["真上から", () => { orbit([0, 220 * back(), 0.05], [0, 0, 0]); }],
  ["アレナの真ん中に立つ", () => eye(0, -4, 0, 0.6, 1, 0.12)],
  ["西の門からアレナを見る", () => eye(-27.5, 0, 0, 1, 0, 0.08)],
  ["東の通路を抜けてアレナへ", () => eye(36, 0, 0, -1, 0, 0.02)],
  ["欄干の名の銘", () => read(5)],
  ["最前列の席", () => eye(0, -(AB + 2.4), POD + 0.42, 0, 1, -0.28)],
  ["下の段の上の通路", () => eye(0, -(AB + 11.55 + 0.8), ZI, 0, 1, -0.3)],
  ["最上段から", () => eye(0, -(AB + 24.05 - 0.4), ZS, 0, 1, -0.35)],
  ["東の入口の前", () => eye(72, -3, ZO, -1, 0.05, 0.12)],
  ["丘と南の山並み", () => over(-160, 240, 40, 0, 0, 6)],
  ];
};

// The photographs looked at (Wikimedia Commons), not shown here
const P = [["20231211 177Uthina.jpg", "CC BY-SA 4.0"], ["20231211 172Uthina.jpg", "CC BY-SA 4.0"], ["20231211 181Uthina.jpg", "CC BY-SA 4.0"], ["Amphitheatre romain Uthina Tunisie.jpg", "CC BY-SA 4.0"],
    ["Amphithéâte 2.JPG", "CC BY-SA 3.0"], ["Amphitheater Udhna.jpg", "CC BY-SA 4.0"], ["Amphithéâtre vue 2.jpg", "CC BY-SA 4.0"], ["Arena de l'amphithéâtre Oudhna.jpg", "CC BY-SA 4.0"]];

export const about = ({ X, b, esc }) => `
  <p>断面図も復元図も手元にないので、今の遺跡の写真と、公表されている寸法から Blender で組み立てた。上の部分は大きく崩れているので、写真に見える形をまわりにめぐらせて補った。</p>
  <dl class="f">
    <dt>今の地図による</dt><dd>位置と向き、外形とアレナの大きさ（OpenStreetMap の輪郭に楕円を当てた。外形 約115×91m、アレナ 約63×34m。長軸は東から北へ約30°）。寸法は INP の 112.5×89m（観客席の奥行き27m）とアレナの58×35mに合わせた</dd>
    <dt>遺跡の写真による</dt><dd>アレナの壁（高さ約3.6m、上に軒の帯）と足もとの小さな戸口、長軸の両端の門とその上の桟敷、アレナの床の長軸の溝と小さな穴、下の段の席（13列）、その上の通路と壁、席の間の階段、出入口（ウォミトリウム）、長軸の地下の通路とそこから外への階段、外壁の下の窓のない壁と入口。丘に掘り込まれていて、外の地面はアレナの床より約10m高いとした</dd>
    <dt>写真の形をめぐらせたもの</dt><dd>上の段の席（14列）、外壁の上のアーチの階（付け柱、軒、アティック）。今は一部しか立っていない</dd>
    <dt>地形</dt><dd>アトラスと同じ標高データ（SRTM、約30m間隔）。アレナの床を標高約${Math.round(X.sea)}mとした。建物のまわり約40mは平らにならした（推定）</dd>
    <dt>推定</dt><dd>欄干の高さ（1m）、アーチの数（80）と大きさ、アーチの裏の通路、席の列の数と寸法、石の積み方と色、アレナの砂の色</dd>
    <dt>碑文</dt><dd>闘技場で出土した17件。16件は欄干に刻まれた席の持ち主の名（4〜5世紀）で、どこにあったかは記録にないので、長辺に並べた。ハドリアヌス帝の時代の銘板は東の門の脇に置いた（仮）</dd>
    <dt>まだないもの</dt><dd>アレナの下の部屋、席の下の通路と階段の多く、桟敷の細部、日よけの幕（ウェラリウム）の柱</dd>
  </dl>
  <p class="note">${esc(b.desc)}</p>`;

export const foot = ({ esc }) => `参照した写真（Wikimedia Commons。撮影者は各ページ）：${P.map(([f, l]) => `<a style="color:var(--accent)" href="https://commons.wikimedia.org/wiki/File:${encodeURIComponent(f.replace(/ /g, "_"))}" target="_blank" rel="noopener">${esc(f)}</a>（${l}）`).join("、")}。写真はここには載せていない。
  寸法：<a style="color:var(--accent)" href="https://www.inp2020.tn/en/2020/03/10/oudhna/" target="_blank" rel="noopener">Institut national du patrimoine « Oudhna »</a>。遺跡の輪郭：© OpenStreetMap contributors（ODbL）。モデル：scripts/blender/uthina_amphitheatre.py。`;
