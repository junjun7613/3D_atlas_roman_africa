"""The inscriptions of the amphitheatre of Uthina, placed on the model (scripts/blender/uthina_amphitheatre.py) for
web/monument.html: web/data/sites/uthina/buildings/amphitheatre/inscriptions.json.

The texts are EDH's diplomatic ones (via LIRE), sizes from EDH where it gives them, else from the letters' height. 16
are names cut on the parapet over the arena's wall ("Podium, Brüstung"): where each stood is not recorded, so they are
spread along the long sides, where the seats in front were. The Hadrianic tablet is put on the arena's wall by the east
gate (its place is not recorded either).
 at: u, v on the model's axes; n: the way the face looks; size: breadth, height (m); y: its middle above the arena.
Run: python3 scripts/amphitheatre_inscriptions.py
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
A, B, POD = 29.0, 17.5, 3.65                     # (uthina_amphitheatre.py)

# edh, lines (letter height m, text; [ ] restored or lost), size (EDH, or None), title, translation
NAMES = [
    ("HD052500", [(0.075, "[—]EREI ANNI"), (0.07, "CLODIANI")], (0.55, 0.51), "…エレイウス・アンニウス・クロディアヌスの席", "…エレイウス・アンニウス・クロディアヌスの（席）。"),
    ("HD052504", [(0.035, "ALBANI"), (0.035, "MVRIC")], None, "アルバヌス・ムリクスの席", "アルバヌス・ムリクスの（席）。"),
    ("HD052505", [(0.05, "Q GRANI MARCIANIN")], None, "Q.グラニウス・マルキアニヌスの席", "クイントゥス・グラニウス・マルキアニヌスの（席）。"),
    ("HD052506", [(0.04, "Q GRANI PELA[—]")], None, "Q.グラニウス・ペラ…の席", "クイントゥス・グラニウス・ペラ…の（席）。前の銘と同じ一族の人。"),
    ("HD052501", [(0.055, "[—] MANLI VIBIANIANI")], (0.47, 0.55), "マンリウス・ウィビアニアヌスの席", "…マンリウス・ウィビアニアヌスの（席）。"),
    ("HD052508", [(0.055, "[—] FELICISS[—]")], None, "フェリキッシムスの席", "…フェリキッシムス…の（席）。"),
    ("HD052509", [(0.055, "[—]FI DVOBIRAL F P")], None, "二人委員経験者・終身神官の席", "…フスの（席）。二人委員（町の最高職）を務め、終身の神官（フラーメン）。"),
    ("HD052510", [(0.06, "DOG")], None, "ドガ…の席", "ドガ…（名の一部。下のドガシウスの銘と同じ家か）。"),
    ("HD052511", [(0.055, "[—]NI H V ET A[—]")], None, "名誉ある人…とA…の席", "…ヌス、名誉ある人（h.v.）と、A…の（席）。"),
    ("HD052512", [(0.05, "[—]S H V [—]")], None, "名誉ある人…の席", "…名誉ある人（h.v.）の（席）。"),
    ("HD052503", [(0.08, "OCTAVI ET OCTAVI")], (0.66, 0.32), "二人のオクタウィウスの席", "オクタウィウスとオクタウィウスの（席）。"),
    ("HD052514", [(0.07, "[DVO]BIRALICI MEMMII")], None, "二人委員経験者メンミウスの席", "二人委員を務めたメンミウス家の人々の（席）。"),
    ("HD052515", [(0.073, "M CVCVLLI H V")], None, "名誉ある人M.ククッリウスの席", "名誉ある人（h.v.）、マルクス・ククッリウスの（席）。"),
    ("HD052516", [(0.055, "L M L DOGASI H V")], None, "名誉ある人L.M.L.ドガシウスの席", "名誉ある人（h.v.）、ルキウス・M…・L…・ドガシウスの（席）。"),
    ("HD052507", [(0.05, "[—]ANI DVO[—]")], None, "…ヌス、二人委員…の席", "…ヌス、二人委員（経験者）…の（席）。"),
    ("HD052513", [(0.06, "PRAETEXTATI")], None, "プラエテクスタトゥスの席", "プラエテクスタトゥスの（席）。"),
]


def edge(t, d=0.0):
    """The point of the arena's edge (out by d) at t, and the way into the arena there"""
    x, y = (A + d) * math.cos(t), (B + d) * math.sin(t); nx, ny = -x / (A + d) ** 2, -y / (B + d) ** 2; l = math.hypot(nx, ny)
    return [round(x, 3), round(y, 3)], [round(nx / l, 4), round(ny / l, 4)]


panels = []
# the names: eight on each long side, between the stairs' places; 2 cm into the arena from the parapet's face
for i, (edh, lines, size, title, tr) in enumerate(NAMES):
    side, k = divmod(i, 8); t = (math.pi / 2 + (k - 3.5) * 0.17) * (1 if side == 0 else -1)
    at, n = edge(t, -0.02)
    if size is None:                              # the field: the longest line, and the lines with their spaces
        w = max(len(s) for _, s in lines); h = sum(c for c, _ in lines)
        size = (round(min(1.6, w * lines[0][0] * 0.95 + 0.2), 2), round(min(0.8, h * 1.9 + 0.12), 2))
    panels.append({"edh": edh, "title": title, "lines": [list(l) for l in lines], "tr": tr, "at": at, "n": n, "size": list(size), "y": POD + 0.5, "far": 3.5,
                   "place": f"アレナの欄干（{'北' if side == 0 else '南'}側の長辺。仮の場所）。出土したのは欄干だが、どこにあったかは記録にない。",
                   "made": f"欄干の石に直接彫られた名。文字の高さ約{round(lines[0][0] * 100, 1)}cm（EDH）。"
                           + (f"石は幅{round(size[0] * 100)}×高さ{round(size[1] * 100)}cm（EDH）。" if edh in ("HD052500", "HD052501", "HD052503") else "碑面の大きさは文字から推した。")})
at, n = edge(0.40, -0.02)
panels.insert(0, {"edh": "HD052465", "title": "ハドリアヌス帝の時代の顕彰の銘板",
                  "lines": [[0.08, "[—]D[—]"], [0.065, "[—] PVBL AB IM[P C]A[ES H]ADRIANO"], [0.06, "AVG F[L P]ERP O[B L]IBER"], [0.053, "HS CCCL SYLLAE P [D D] P P"]],
                  "tr": "…ハドリアヌス帝から公馬を授けられた（騎士で）、終身の神官（フラーメン）の…が、35万セステルティウスの気前よい寄付をしたことにより、…スッラに、都市参事会の決議により公費で建てた。",
                  "at": at, "n": n, "size": [1.24, 0.59], "y": 2.55, "far": 3.2,
                  "place": "アレナの壁、東の門の脇（仮の場所）。闘技場で出土したが、もとの場所は記録にない。",
                  "made": "幅124×高さ59cm、厚さ5cmの銘板、文字8〜5.3cm（EDH）。実寸の石板を壁にはめ込んだ。行ごとの文字の高さは記録の範囲で割り振った推定。",
                  "slab": [1.24, 0.59, 0.05], "slab_at": 2.55})
out = ROOT / "web/data/sites/uthina/buildings/amphitheatre/inscriptions.json"
out.write_text(json.dumps({"about": __doc__.split("\n\n")[0] + " (scripts/amphitheatre_inscriptions.py)", "panels": panels,
                           "note": "EDH に写真はない。名の銘の文字は欄干の石に彫った姿で作った。文字の組み方と碑面の大きさは推定。"}, ensure_ascii=False, indent=1))
print(out, len(panels))
