"""
Draw YOLO labels back onto their images so they can be checked by eye.

Runs on normal system Python (needs pillow), NOT inside Blender -- keeping
verification independent of the renderer means a bug in one can't hide a bug
in the other.

Usage:
    python verify.py out/render.png out/render.txt
    python verify.py                          # defaults to the above
"""

import os
import sys
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))

img_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out", "render.png")
lbl_path = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "out", "render.txt")

img = Image.open(img_path).convert("RGB")
W, H = img.size
draw = ImageDraw.Draw(img)

with open(lbl_path) as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        cls, cx, cy, bw, bh = line.split()
        cx, cy, bw, bh = float(cx), float(cy), float(bw), float(bh)
        # YOLO (normalized center+size, top-left origin) -> pixel corners
        x0, y0 = (cx - bw / 2) * W, (cy - bh / 2) * H
        x1, y1 = (cx + bw / 2) * W, (cy + bh / 2) * H
        draw.rectangle([x0, y0, x1, y1], outline=(0, 255, 0), width=3)
        print("label %s -> pixel box (%.0f,%.0f)-(%.0f,%.0f) on %dx%d"
              % (line, x0, y0, x1, y1, W, H))

out = os.path.join(os.path.dirname(img_path), "verified_" + os.path.basename(img_path))
img.save(out)
print("wrote:", out)
