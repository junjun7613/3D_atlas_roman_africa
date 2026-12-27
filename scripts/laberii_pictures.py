"""The small pictures on the walls of the House of the Laberii's 3D model: four Roman landscape paintings cut out of
photographs (Gary Todd, Wikimedia Commons, public domain) of frescoes in the Naples museum, set side by side in
one image, web/data/shared/roman_pictures.jpg (2 x 2, each square). The paintings are from Campania, not from Uthina:
they stand for the kind of picture such walls carried. Photographs: raw/sites/uthina/art/, 1920 px wide, from
https://commons.wikimedia.org/wiki/File:<title>.
Run: uv run --with pillow --with numpy python scripts/laberii_pictures.py
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT, N = ROOT / "raw" / "sites" / "uthina" / "art", ROOT / "web" / "data" / "shared" / "roman_pictures.jpg", 640
# file, title on Commons, the picture's corners in the photograph (top left, top right, bottom right, bottom left; as
# fractions of its width), the light it was taken in taken out (gains for red, green, blue)
PICS = [
    ("boscotrecase_tree", "Roman Fresco Idyllic rural landscape; from Boscotrecase, Villa of Agrippa Postumus (48452369781).jpg",
     [(0.225, 0.012), (0.805, 0.012), (0.805, 0.592), (0.225, 0.592)], (1.06, 1.2, 1.42)),
    ("boscotrecase_shrine", "Roman Fresco of a Landscape with Alexandrian buildings, statues, fountains, and travellers in front of a shrine with a leafy tree; from Villa of Agrippa Posthumus, Boscotrecase, c. 20BC - 10 AD (48452522217).jpg",
     [(0.21, 0.02), (0.82, 0.02), (0.82, 0.63), (0.21, 0.63)], (1.06, 1.2, 1.42)),
    ("isis_osiris", "Roman fresco Landscape with fisherman and a priest offering in front of the sarcophagus of Osiris; from the Temple of Isis, Pompeii (48451915231).jpg",
     [(0.25, 0.083), (0.68, 0.083), (0.68, 0.505), (0.25, 0.505)], (1.12, 1.2, 1.35)),
    ("isis_ibis", "Roman fresco Landscape with Ibis from the Ekklesiasterion of the Temple of Isis, Pompeii (48452183847).jpg",
     [(0.19, 0.05), (0.75, 0.05), (0.765, 0.575), (0.18, 0.575)], (1.18, 1.25, 1.42)),
]
atlas = Image.new("RGB", (2 * N, 2 * N))
for k, (f, _, q, gain) in enumerate(PICS):
    im = Image.open(SRC / f"{f}.jpg").convert("RGB")
    c = [(x * im.width, y * im.width) for x, y in q]
    im = im.transform((N, N), Image.Transform.QUAD, [v for p in (c[0], c[3], c[2], c[1]) for v in p], Image.Resampling.BICUBIC)
    a = np.clip(np.asarray(im, float) * gain, 0, 255)
    atlas.paste(Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.UnsharpMask(1.2, 60, 2)), (k % 2 * N, k // 2 * N))
atlas.save(OUT, quality=86)
print("wrote", OUT, OUT.stat().st_size, "bytes")
