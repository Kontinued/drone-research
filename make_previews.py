"""
Draw the auto-generated labels back onto their images so we can check by eye.

Runs on normal system Python (needs pillow), NOT inside Blender -- keeping the
checker independent of the renderer means a bug in one can't hide a bug in the
other. Training images stay clean; boxes only ever appear in these previews.
A frame with an empty label (a negative example) is copied through with no box.

Usage:
    python make_previews.py <object> [count]
    python make_previews.py mug 20
    python make_previews.py               # auto-picks the newest object folder
"""

import os
import sys
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "dataset")

# which object folder?
if len(sys.argv) > 1 and os.path.isdir(os.path.join(ROOT, sys.argv[1])):
    obj = sys.argv[1]
    rest = sys.argv[2:]
else:
    subs = [d for d in os.listdir(ROOT) if os.path.isdir(os.path.join(ROOT, d, "images"))]
    if not subs:
        raise SystemExit("no dataset/<object>/images folders found")
    obj = max(subs, key=lambda d: os.path.getmtime(os.path.join(ROOT, d, "images")))
    rest = sys.argv[1:]

IMG = os.path.join(ROOT, obj, "images")
LBL = os.path.join(ROOT, obj, "labels")
PRE = os.path.join(ROOT, obj, "previews")
os.makedirs(PRE, exist_ok=True)

N = int(rest[0]) if rest else 12
names = sorted(f[:-4] for f in os.listdir(IMG) if f.endswith(".png"))[:N]

for name in names:
    img = Image.open(os.path.join(IMG, name + ".png")).convert("RGB")
    W, H = img.size
    draw = ImageDraw.Draw(img)
    with open(os.path.join(LBL, name + ".txt")) as f:
        for line in f:
            if not line.strip():
                continue                      # empty label = negative, no box
            _, cx, cy, bw, bh = (float(x) if i else x for i, x in enumerate(line.split()))
            x0, y0 = (cx - bw / 2) * W, (cy - bh / 2) * H
            x1, y1 = (cx + bw / 2) * W, (cy + bh / 2) * H
            draw.rectangle([x0, y0, x1, y1], outline=(0, 255, 0), width=3)
    img.save(os.path.join(PRE, name + ".png"))

print("object '%s': wrote %d previews to %s" % (obj, len(names), PRE))
