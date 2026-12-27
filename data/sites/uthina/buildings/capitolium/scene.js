// What only the Capitol of Uthina has in the viewer (web/monument.html): its two restorations, its viewpoints and what
// the page says of the model (scripts/blender/uthina_capitol.py). u, v: the model's axes, from the top of the great stairs.
export const facing = [0, 10];   // (one put down on the map looks to this point: the temple's front)

// The restorations to choose from: the model's groups "view" and "plan"
export const variants = {
  view: "ゴルヴァンの俯瞰の再現図による。基壇の上の神域を壁と列柱廊が囲み、正面に切妻の門、奥に後陣のついた小ぶりの神殿が建つ。北東にアーチの並ぶ中庭、南西に列柱のある中庭がつく。",
  plan: "ゴルヴァンの縮尺付きの平面図と東側立面図（第3期、遅くともセウェルス朝）による。高さ約17mの円柱6本を正面に並べたユピテルの神殿の両脇に、小さな神殿が一つずつ建つ。今も遺跡に立つ6本の円柱は、この案の正面の柱に当たる。" };

export const views = ({ X, at, over, eye, orbit, back, groundAt, variant }) => {
  const F = () => X.temple_floor;
  return [
  ["再現図の視点", () => over(-118, 168, 118, 3, -12)],
  ["フォルムの上から", () => over(60, -150, 75, 0, -5, 4)],
  ["真上から", () => { const t = at(0, -8); orbit([t.x, 250 * back(), t.z + 0.05], t.toArray()); }],
  ["フォルムに立つ", () => eye(6, -47, 0, -6, 47, 0.12)],
  ["大階段の下", () => eye(5, -30, 0, -4, 30, 0.3)],
  ["神殿の正面から町を見下ろす", () => eye(0, -2.4, F(), 0.15, -1, -0.12)],
  ["神殿の中", () => variant() === "plan" ? eye(0, 14, F(), 0, 1, 0.1) : eye(0, 34, F() + .9, 0, 1, 0.05)],
  ["神域の中庭／小神殿の前", () => variant() === "plan" ? eye(27.5, 1.0, F(), -1, 0.45, 0.2) : eye(9.5, 9, F(), -.45, 1, 0.12)],
  ["後陣を見上げる", () => eye(-14, 82, groundAt(-14, 82), 14, -34, 0.2)],
  ["西の谷から丘を見る", () => over(-330, 130, 12, 0, 0, 2)],
  ["丘と南の山並み", () => over(-130, 330, 75, 0, 0, 0)],
  ];
};

export const about = ({ b, esc }) => `
  <p>考古学者・建築家 J.-C. ゴルヴァンの図をもとに Blender で組み立てたもの。神殿の復元は図によって違うため、二つの案を切り替えられる。</p>
  <dl class="f">
    <dt>平面図・立面図による</dt><dd>基壇の形と高さ（フォルムから神殿の床まで8.7m、背後の地面まで13.7m）、後ろの半円の張り出し、下の階のアーチの列、大階段、「平面図・立面図の案」の神殿の平面と高さ</dd>
    <dt>再現図による</dt><dd>フォルム、バシリカ、二つの中庭、「再現図の案」の神殿と囲い。再現図は寸法のない俯瞰図なので、基壇と貯水槽を手がかりに視点を計算して測った。数m以上の誤差がある</dd>
    <dt>今の地図による</dt><dd>位置と向き（平面図を衛星写真の遺構に重ねた。誤差は約2m）、フォルムの東の貯水槽の輪郭（OpenStreetMap）</dd>
    <dt>地形</dt><dd>アトラスと同じ標高データ（Mapzen Terrain Tiles、SRTM、約30m間隔）を同じ処理で使い、地平線（約36km）まで実際の高さで表示。高さの強調はしていない。今の地形なので、ローマ時代の段々の造成や、その後の堆積・掘削は分からない。フォルムの高さは標高約132.5mとした。遠くの土地の色は想像</dd>
    <dt>推定</dt><dd>石の大きさ・積み方・色、漆喰の壁と赤い腰壁（高さ1.3m。ローマ建築の一般例による。ウティナの壁の仕上げは確認していない）、瓦の色と質感、柱頭や軒の細部、フォルムの柱廊とバシリカの高さ、貯水槽の高さ、神殿の内部、建物のまわり約40mの地面のならし方、台座の像（《ドリュフォロス》の模刻を仮に置いた。ウティナの出土品ではない。騎馬像は台座だけ）、まわりの家並み</dd>
    <dt>碑文</dt><dd>この建物の出土と記録された3件を、仮の場所に置いた。本文は EDCS / EDH による。EDH に写真はなく、3件とも薄い石板と記録されている。アエクイタスの碑文は実寸の石板を台座にはめ込み、断片の2件は、チュニジアに残る像の台座にならって、大理石の台座の碑面に彫った姿で作った。台座の形と大きさ、書体は推定</dd>
    <dt>まだないもの</dt><dd>神像、彫刻、基壇の中の部屋、バシリカの内部、再現図の右奥に見える別の神殿や市場</dd>
  </dl>
  <p class="note">${esc(b.desc)}</p>`;

export const foot = () => `参照した図：J.-C. Golvin による俯瞰の再現図、平面図（神殿の階、基壇の上の階・下の階）、東側立面図。平面図と立面図は <a style="color:var(--accent)" href="https://www.inp2020.tn/en/2020/03/10/oudhna/" target="_blank" rel="noopener">Institut national du patrimoine « Oudhna »</a> に掲載。原図はここには載せていない。
  遺跡の輪郭：© OpenStreetMap contributors（ODbL）。モデル：scripts/blender/uthina_capitol.py。像：デンマーク国立美術館 KAS11 の3Dスキャン（CC0）。`;
