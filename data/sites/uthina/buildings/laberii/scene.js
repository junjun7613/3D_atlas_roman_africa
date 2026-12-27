// What only the House of the Laberii has in the viewer (web/model.html): the painting of its rooms, room 33's mosaics,
// and what the page says of the model. The viewer reads the rest from the model's extras and from building.json.
// Schemes: 1 the court's portico and the passages (red and ochre panels with small landscapes, slender candelabra
// between them), 2 red with green trellis, 3 red with yellow panels and swags, 4 blue, 5 dark red, 6 ochre, 7 yellow.
export const roomScheme = { 1: 1, 12: 1, 20: 1, 37: 1, 9: 1, 21: 2, 33: 2, 7: 3, 30: 5, 31: 5, 38: 5, 4: 5, 2: 4, 27: 4, 23: 4, 25: 4, 8: 4, 34: 4,
  17: 6, 28: 6, 26: 6, 24: 6, 5: 6, 32: 6, 39: 6 };   // the rest: yellow
// The mosaics at the bottom of the basins under the open roofs (building.json: files)
export const poolMosaic = { 21: "rural", 7: "sea" };
// The rooms under the lower roofs
export const lowRooms = { 1: 1, 21: 1, 33: 1, 7: 1, 17: 1, 30: 1 };

export const planNote = "ゴークレールの平面図（1896）。上が西。数字は部屋の番号。● は今いる場所、扇形は見ている向き。";

// Room 33's mosaic, found in this house: Dionysos giving the vine to Ikarios (scripts/laberii_mosaic.py), on the panel
// Gauckler's plan draws between the columns. Its own proportions kept (the plan's panel is a little broader): as
// long as the panel, the strips left at its sides in white tesserae with a dark line.
// Returns the view of it, for the list of viewpoints; null without the panel.
export const mosaicLabel = "部屋33のモザイク";
export async function mosaic({ THREE, X, A, floors, floorArt, file, stand, yawTo }) {
  if (!X.mosaic33) return null;
  const P = []; for (let i = 0; i < 8; i += 2) P.push(new THREE.Vector3(X.mosaic33[i], (A.floor ?? 0.1) + 0.004, -X.mosaic33[i + 1]));
  const tex = await new THREE.TextureLoader().loadAsync(file("ikarios")); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 16;
  const U = P[1].clone().sub(P[0]), V = P[3].clone().sub(P[0]), wide = U.length(), long = V.length(), mid = P[0].clone().add(P[2]).multiplyScalar(0.5);
  U.normalize(); V.normalize();
  const slab = (w, l, y, mat, order) => {
    const at = (a, b) => mid.clone().addScaledVector(U, a * w / 2).addScaledVector(V, b * l / 2).setY(mid.y + y), c = [at(-1, -1), at(1, -1), at(1, 1), at(-1, 1)];
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(c.flatMap(p => p.toArray()), 3));
    g.setAttribute("uv", new THREE.Float32BufferAttribute([0, 1, 1, 1, 1, 0, 0, 0], 2));
    g.setIndex([0, 3, 2, 0, 2, 1]); g.computeVertexNormals();
    const m = new THREE.Mesh(g, mat); m.receiveShadow = true; m.renderOrder = order; floorArt.add(m); return m;
  };
  const plain = c => new THREE.MeshStandardMaterial({ color: c, roughness: 0.8 });
  slab(wide + 0.1, long + 0.1, 0, plain(0x3a332c), 0); slab(wide, long, 0.004, plain(0xd9ceb4), 0);
  slab(long * tex.image.width / tex.image.height, long, 0.008, new THREE.MeshStandardMaterial({ map: tex, roughness: 0.7 }), 0);
  if (floors?.hunt) {   // the hunt on the threshold of the great bay (no. 375), the same way up
    const h = floors.hunt, t = await new THREE.TextureLoader().loadAsync(file("hunt")); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16;
    const m = slab(h.size[0], h.size[1], 0.008, new THREE.MeshStandardMaterial({ map: t, roughness: 0.7 }), 0);
    m.position.set(h.at[0] - mid.x, 0, -h.at[1] - mid.z);
  }
  return () => { const eye = mid.clone().addScaledVector(V, long / 2 + 0.5); stand(eye.x, eye.z, yawTo(eye, mid), -0.62); };
}

export const about = ({ esc, A, b }) => `
  <p>ゴークレールの平面図（1896）から壁と柱を画像処理で書き起こし、Blender で立ち上げたもの。平面図の位置は詳細マップの重ね合わせと同じ。</p>
  <dl class="f">
    <dt>平面図による</dt><dd>壁の位置と厚さ、出入口、柱と柱脚の位置、中庭の列柱、中庭の泉水（47）</dd>
    <dt>出土品</dt><dd>部屋33の床のモザイク「ブドウの木をイカリオスに授けるディオニュソス」（バルド博物館蔵）。平面図で柱の間に描かれた区画に、モザイク自身の縦横比のまま敷いた。欠損は直していない。上下の端は白黒の写真に色を補ったもの。絵の向き（広い戸口から入って正しく見える向き）と寸法の細部は推定。
      戸口の敷居の「狩り」（猟犬エデラトゥスとムステラ）と、部屋21の水盤の底の「農園と狩りの風景」も、この家の実物の写真を正面に直したもの（農園の図は写真2枚をつなぎ、どちらにも写らない左下隅は無地、まわりの組紐は描き直し）</dd>
    <dt>記録による床</dt><dd>各部屋の床の割り付けと文様の種類は、全室のモザイクを描き込んだサドゥーの平面図（『ギリシア・ローマ古代事典』1904、図5249）と、ゴークレールの目録（1910、348〜380番）による。部屋12は敷石、14は大理石の板。柱廊の東寄りは、のちに敷き直された八角形と四角形の粗い床</dd>
    <dt>推定</dt><dd>壁の高さ（${esc(A.wall_h)}m、平屋）、柱の形（トスカナ式）と高さ、柱の上の梁（上端${esc(A.beam_top)}m）、
      屋根（平らな陸屋根。棟は壁の上、柱廊と部屋7・17・21・30・33は梁の上に一段低く）、小さな中庭の吹き抜け（部屋30の中央が「空に開いた中庭」だったことは、ゴークレールの目録370番の記述による。<b>部屋7と17の吹き抜けは推定</b>：目録355・359番が柱の列で「インプルウィウム」と「屋根のある回廊」に分かれると書くことからの推論で、空に開いていたとは書かれていない。17で柱の列のどちら側が開いていたかも推定。部屋21も推定。どの部屋も、開口の縁の位置と回廊の屋根の高さは推定。部屋33は柱の上まで屋根で覆う）、部屋46の壁（図では輪郭線と斜線で描かれる。凡例では斜線は改修）、戸口を閉じるもの（幅1.6mまでの戸口には木の扉。小さい方の部屋へ開き、1.1mを超えるものは両開き。それより広い間口には、戸口の内側に渡した棒から輪で吊る赤い無地のカーテン。セネカ『書簡』81、ヘルクラネウムの鉄のカーテン棒などによる。玄関は外壁の2本の半円の付け柱の間の両開きの扉と、脇の片開きの扉）、夜のランプ（青銅の燭台に油のランプ。置き場所は分からないため、各部屋に一つ、広い部屋には45m²ごとに一つ）、部屋21の水盤（図で柱の間から奥の壁際まで描かれたほぼ正方形のモザイクの区画を、床から3.5cm下げ、水面は床の1cm下で水の深さ2.5cm。部屋7の中央の海の情景も、吹き抜けの下で雨水を受けるものとして同じ深さの水盤にした。その上は奥の壁まで屋根を開ける）、
      床のモザイクの色（この家の残っている作品の色にならった）と文様の細部、円や四角の中の鳥・獣と部屋7・17の魚・舟（どの動物がどこにいたかは分からないため、同じ一族の浴場の「オルフェウス」、この家の農園の図、ウティナの「漁をするクピドの浴場」の実物の写真から借りた）、記述のない部屋10・11・13・15・16の白い床と部屋20のモルタルの床、
      部屋17・30・38の柱の列の上の梁と、部屋38の梁の上の屋根までの壁、柱と壁の装飾（この家の壁画や柱の彩色は、ここで使った資料では分からない。ローマの住宅の一般的な例にならった例示で、部屋ごとの色の割り当ても仮のもの。柱廊の小さな風景画は、カンパニアのローマ壁画4点の写真をはめ込んだもので、この家の絵ではない）、中庭の泉水の縁の石積み（石灰岩の切石2段に笠石）・水の深さ（46cm）・白い石片で文様を入れた防水モルタルの底（図にあるのは輪郭だけ）、中庭の庭（植栽・砂利の小道・像・噴水。記録はなく、一般的な復元図にならった例示。像はポリュクレイトスの《ドリュフォロス》で、ローマ世界で広く模刻された作品の例。ウティナの出土品ではない）、戸口の高さ（2.8m。その上は壁。戸口は図の壁の切れ目から取り出した）、壁ぎわ・入口の単独の柱脚を屋根までの石積みの柱としたこと、床と中庭の高さ、
      中庭の柱廊の東の外壁（図では細い二重線だけで、壁が残っていない。本文の「家は通りに面した入口でしか外とつながっていなかった」による）、中庭の南の列柱の2本（図ではのちの改変の斜線の範囲で描かれていない。北の列の間隔で補った）</dd>
    <dt>まだないもの</dt><dd>部屋17・30の吹き抜けの下の水盤、水盤の排水、部屋33の奥の半円形の水盤、使える画像が見つからなかった中央の絵（エウロペ、セレネとエンデュミオン、ケレス、ヘリオス、アテナ、バッコス、ファウヌス、シレノス。枠の中を無地にした）、部屋33の前の柱廊のアカンサスの間の獣、壁の窓、浴場</dd>
  </dl>
  <p class="note">屋根：ローマ時代のアフリカの住宅では、瓦の勾配屋根と平らな陸屋根のどちらも考えられ、この邸宅の屋根を示す記録はない。ここでは乾燥した気候の地域の伝統に合わせて陸屋根とした。</p>
  <p class="note">${esc(b.desc)}</p>`;

export const foot = ({ esc, X }) => `平面図：${esc(X.source || "")}（HathiTrust のスキャン、パブリックドメイン）。書き起こし：scripts/laberii_plan.py、モデル：scripts/blender/laberii_house.py。
  部屋33のモザイク：写真 Pascal Radigue（<a style="color:var(--accent)" href="https://commons.wikimedia.org/wiki/File:Mosaique_de_Dionysos_faisant_don_de_la_vigne_%C3%A0_Ikarios.jpg" target="_blank" rel="noopener">Wikimedia Commons</a>、<a style="color:var(--accent)" href="https://creativecommons.org/licenses/by-sa/4.0/deed.ja" target="_blank" rel="noopener">CC BY-SA 4.0</a>）と Merlin『Guide du musée Alaoui』図版III（パブリックドメイン）を合成・補色（合成した画像も CC BY-SA 4.0）。
  床：scripts/laberii_floors.py（サドゥーの図はパブリックドメイン）。写真 Tracey Hind（<a style="color:var(--accent)" href="https://commons.wikimedia.org/wiki/File:Detail_from_the_agricultural_themed_Laberii_House_mosaics_(52764231280).jpg" target="_blank" rel="noopener">農園</a>、<a style="color:var(--accent)" href="https://commons.wikimedia.org/wiki/File:Doug_admiring_mosaics_in_the_Laberii_House,_Uthina_Roman_Ruins_(52764076669).jpg" target="_blank" rel="noopener">狩り</a>、<a style="color:var(--accent)" href="https://commons.wikimedia.org/wiki/File:Some_close_up_detail_of_the_Cupid_Fishing_Baths_mosaics,_Uthina._(52764230970).jpg" target="_blank" rel="noopener">漁1</a>、<a style="color:var(--accent)" href="https://commons.wikimedia.org/wiki/File:Close_up_detail_of_The_Fishing_Cupid_Baths,_Uthina,_Tunisia_(52764230905).jpg" target="_blank" rel="noopener">漁2</a>、CC BY-SA 2.0）、Ahmed Ben Yaghlene（<a style="color:var(--accent)" href="https://commons.wikimedia.org/wiki/File:Mosa%C3%AFque_maison_Laberii_05.jpg" target="_blank" rel="noopener">農園</a>、CC BY-SA 3.0）、Carole Raddato（<a style="color:var(--accent)" href="https://commons.wikimedia.org/wiki/File:Mosaic_of_Orpheus_Taming_the_Animals,_mosaic_made_by_Masurus,_from_the_frigidarium_of_the_Baths_of_the_Laberii_at_Uthina_(Oudna),_dated_2nd-3rd_century_AD,_National_Museum_of_Bardo,_Tunisia_(54378117003).jpg" target="_blank" rel="noopener">オルフェウス</a>、CC BY-SA 2.0）を切り抜き・正面化・補色。できた床の画像3点も CC BY-SA 4.0。
  柱廊の風景画：ボスコトレカーゼのアグリッパ・ポストゥムスの別荘とポンペイのイシス神殿の壁画、写真 Gary Todd（<a style="color:var(--accent)" href="https://commons.wikimedia.org/wiki/File:Roman_Fresco_Idyllic_rural_landscape;_from_Boscotrecase,_Villa_of_Agrippa_Postumus_(48452369781).jpg" target="_blank" rel="noopener">Wikimedia Commons</a>、パブリックドメイン）。像：石膏コピー KAS11 の3Dスキャン、デンマーク国立美術館（<a style="color:var(--accent)" href="https://commons.wikimedia.org/wiki/File:Spydb%C3%A6reren_(doryforos)_-_KAS11.stl" target="_blank" rel="noopener">Wikimedia Commons</a>、CC0）`;
