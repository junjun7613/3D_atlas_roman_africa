"""The all-round pictures of scripts/blender/photo.py for the web: photo/ in the building's folder (full, _s for phones,
_t in the list) and what web/photo.html says of each place.
Run: uv run --with pillow python scripts/photo_pages.py DIR   (DIR: where photo.py wrote them)"""
import json
import math
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent; SRC = Path(sys.argv[1])
B = math.radians(33); at = lambda u, v, z: [round(u * math.cos(B) - v * math.sin(B), 2), round(u * math.sin(B) + v * math.cos(B), 2), z]
CREDIT = "石・漆喰・土などの素材、草木、胸像、鉢、籠などの小物、空：Poly Haven（CC0）。像：ポリュクレイトス《ドリュフォロス》、デンマーク国立美術館の石膏コピー KAS11 の3Dスキャン（CC0）。描画：Blender / Cycles。"
HOW = ["作り方", "歩ける3Dモデルと同じ形に、実物をスキャンした石や漆喰の素材を貼り、光の反射を計算して描いた360°画像。実際の写真ではない。見る場所は決まっていて、自由には歩けない。"]
TO = {"capitolium": {"forum": ["bases", "front", "portico"], "bases": ["forum", "front"], "portico": ["forum"], "front": ["forum", "court"], "court": ["front"], "air": ["forum", "court"]},
      "capitolium_plan": {"forum": ["front"], "front": ["forum", "cella", "side"], "cella": ["front"], "side": ["front"], "air": ["forum"]},
      "laberii": {"room12": ["portico", "court"], "portico": ["court", "room12", "room17", "room30", "pool"], "court": ["portico", "room33", "room7", "room38", "room12"], "room33": ["court", "room38"], "room38": ["court", "room33"],
                  "pool": ["portico", "room17"], "room17": ["portico", "pool"], "room30": ["portico"], "room7": ["court"]}}      # the rings shown: places in sight or next door
SITES = {
    "capitolium": dict(title="カピトリウム", sub="ウティナ（オウドナ） · Capitolium · 写実版（想像復元）", model="monument.html?site=uthina&b=capitolium", credit=CREDIT + " 建物の形：J.-C. Golvin の復元図を参考にした推定。", about=[HOW,
        ["推定で加えたもの", "欠け、しみ、はがれた漆喰、石のすきまの草などの傷みは、年月を経た姿の想像で、記録にもとづくものではない。柱廊の壁の彩色、月桂樹の花綱、青銅の火鉢、鉢植え、胸像、像、金色の屋根飾りと盾形の飾り、神殿の幕、供え物も、ローマ世界の一般的な例による推定。胸像と像は、ここで見つかったものではない。"],
        ["碑文", "3件の碑文は EDH の記録と本文による。台座と置いた場所は仮のもの。くわしくは3Dモデルの画面の説明を参照。"]], points=[
        ("forum", "フォルムの中央", "広場から大階段と神域の正面を見る。", at(6, -47, 1.65), at(0, 0, 7)),
        ("bases", "碑文の台座の前", "セウェルス帝とカラカラ帝のための奉納碑文。大階段の右手前。", at(17.3, -27.2, 1.65), at(16.1, -22.8, 1.35)),
        ("portico", "西の柱廊の中", "漆喰の壁に赤い腰壁。胸像と鉢植えが並ぶ。", at(-48.4, -16, 1.65), at(-47.6, -60, 2.2)),
        ("front", "大階段の上", "神域の門の前。ふり返ると広場と丘が見える。", at(0, -2.4, 10.35), at(0, 30, 12)),
        ("court", "神域の中庭", "神殿の正面。赤い幕のかかる入口と、金色の屋根飾り。", at(9.5, 9, 10.35), at(0, 34, 13)),
        ("air", "上空から", "南の上空から見た全体と、まわりの土地。民家は想像。", at(-75, -115, 48), at(0, -8, 4))]),
    "capitolium_plan": dict(title="カピトリウム", sub="ウティナ（オウドナ） · Capitolium · 写実版（平面図・立面図の案）", model="monument.html?site=uthina&b=capitolium", credit=CREDIT + " 建物の形：J.-C. Golvin の平面図・立面図にもとづく推定。", points=[
        ("forum", "フォルムの中央", "広場から大階段と、六柱式の大神殿、左右の小神殿を見る。", at(6, -47, 1.65), at(0, 0, 13)),
        ("front", "大神殿の正面", "高さ約17mの柱のあいだから、開いた扉を見る。", at(0, -2.5, 10.35), at(0, 9, 15.1)),
        ("cella", "大神殿の中", "両側に柱と壁のくぼみが並び、奥に主神の台座がある。色大理石の壁と床、格天井は推定。", at(0, 13.2, 10.35), at(0, 40, 13.2)),
        ("side", "東の小神殿の前", "ユノかミネルウァの神殿。どちらがどちらかは分かっていない。", at(27.5, 1.0, 10.35), at(15, 6.6, 13.7)),
        ("air", "上空から", "南の上空から見た全体と、まわりの土地。民家は想像。", at(-75, -115, 48), at(0, -8, 4))]),
    "laberii": dict(title="ラベリイ家の邸宅", sub="ウティナ（オウドナ） · Domus Laberiorum · 写実版（想像復元）", model="model.html?site=uthina&b=laberii", credit=CREDIT + " 間取りとモザイク：P. Gauckler, Monuments Piot 3 (1896) ほか。個々のモザイクと壁の小さな絵の出典は、3Dモデルの画面を参照。", about=[HOW,
        ["推定で加えたもの", "柱や壁の傷み、はがれた漆喰、床のよごれと欠けは、年月を経た姿の想像で、記録にもとづくものではない。壁画、庭の草木、家具や壺も、ローマの住宅の一般的な例による推定。室内は、見やすいように光を補っている。"],
        ["開いた屋根と水", "部屋30の中央が空に開いていたことは、ゴークレールの目録（1910）の記録による。部屋7と17は推定で、目録は中央を「インプルウィウム」（雨水受け）と呼ぶが、空に開いていたとは書いていない。水盤の部屋（部屋21）と部屋7の水の深さも推定。部屋12・33・38を覆う屋根も推定。"],
        ["部屋の床", "割り付けと文様の種類は記録による。部屋7と17の魚と舟、メダイヨンの鳥や獣の絵は、同じ一族の浴場などのモザイクの写真から借りたもので、どの動物がどこにいたかは分からない。"]], points=[
        ("room12", "玄関の間（部屋12）", "通りの扉を入ったところ。敷石の床の先に、中庭が見える。扉の形は推定。", [-18.7, 9.8, 1.75], [-12.7, 6.3, 1.2]),
        ("portico", "中庭の柱廊", "幾何学文様のモザイクの床と、赤と黄土の壁画。", [-13.5, -3.3, 1.75], [-3, -2.2, 1.0]),
        ("court", "中庭", "泉水と像、刈り込んだ生垣の庭。", [3.6, -3.1, 1.45], [-6, .5, 1.1]),
        ("room33", "部屋33（広間）", "ディオニュソスがイカリオスにぶどうを授けるモザイクの部屋。", [-3.6, -19.4, 1.75], [-1.6, -14.5, .6]),
        ("pool", "水盤のある部屋（部屋21）", "浅い雨水の底に、田園のモザイクが見える。", [-21.9, -7.2, 1.75], [-26.5, -9.4, .4]),
        ("room7", "海のモザイクの部屋（部屋7）", "浅い雨水の底に、釣りと魚のモザイク。開いた屋根と水は推定。", [-5.25, 12.3, 1.75], [-2.2, 12.95, .1]),
        ("room17", "船のモザイクの部屋（部屋17）", "柱の向こうに、2隻の船のいる海のモザイク。開いた屋根は推定。", [-17.75, -1.6, 1.75], [-15.4, -1.75, .3]),
        ("room30", "小さな中庭のある部屋（部屋30）", "三方を回廊が囲む、空に開いた中庭（ゴークレールの記録による）。", [-13.6, -18.4, 1.75], [-16.0, -20.9, .5]),
        ("room38", "鱗文の床の部屋（部屋38）", "記録による鱗文のモザイクの床と、柱の列。屋根は推定。", [5.15, -20.2, 1.75], [6.9, -17.3, .9])])}
ALT = [["capitolium", "再現図の案"], ["capitolium_plan", "平面図・立面図の案"]]
SITES["capitolium"]["alt"] = SITES["capitolium_plan"]["alt"] = ALT; SITES["capitolium_plan"]["back"] = "capitolium"
SITES["capitolium_plan"]["about"] = [HOW, ["この案について", "ゴルヴァンの平面図と立面図にもとづく案。ユピテルの大神殿を中央に、小神殿を左右に置く。「再現図の案」（俯瞰図にもとづく）とは神殿の形が違い、どちらが正しいかは決められていない。広場と大階段は二つの案で同じ。主神の台座の上の像は、形が分からないので置いていない。"], *SITES["capitolium"]["about"][1:]]
for k, d in SITES.items():
    if not any((SRC / f"{k}_{q[0]}.jpg").exists() for q in d["points"]): print("no pictures of", k); continue
    bld, _, version = k.partition("_")      # (capitolium_plan: a second version of the Capitol's)
    dst, pre, about = ROOT / "web/data/sites/uthina/buildings" / bld / "photo", version and version + "_", (version or "photo") + ".json"; dst.mkdir(exist_ok=True); P = []
    for i, title, note, p, t in d["points"]:
        n, f = f"{pre}{i}", SRC / f"{k}_{i}.jpg"; x, y, z = (b - a for a, b in zip(p, t)); yaw = math.degrees(math.atan2(x, y)); pitch = math.degrees(math.atan2(z, math.hypot(x, y)))
        if f.exists():
            im = Image.open(f).convert("RGB"); w, h = im.size; im.save(dst / f"{n}.jpg", quality=88, progressive=True, subsampling=0); im.resize((min(w, 3072), min(h, 1536)), Image.LANCZOS).save(dst / f"{n}_s.jpg", quality=84, progressive=True)
            c = im.resize((3600, 1800), Image.LANCZOS); cx = (yaw / 360 + .5) * 3600; big = Image.new("RGB", (7200, 1800)); big.paste(c, (0, 0)); big.paste(c, (3600, 0)); cx += 3600 if cx < 500 else 0; cy = min(1500, max(300, 900 - pitch * 10)); big.crop((int(cx - 450), int(cy - 180), int(cx + 450), int(cy + 180))).resize((720, 288), Image.LANCZOS).save(dst / f"{n}_t.jpg", quality=82)
        else: print("missing", f)
        P.append(dict(id=i, title=title, note=note, at=p, look=[round(yaw, 1), round(pitch, 1)], img=n, to=TO[k][i]))
    (dst / about).write_text(json.dumps({**d, "points": P}, ensure_ascii=False, indent=1) + "\n")
    print(k, sum(f.stat().st_size for f in dst.iterdir()) // 1024, "KB")
