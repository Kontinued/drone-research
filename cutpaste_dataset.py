"""
Cut-and-paste synthetic dataset (the "Cut, Paste and Learn" method, Dwibedi 2017).

Instead of rendering a 3D model, we paste REAL photo cutouts of the object onto
varied backgrounds at random scale / position / orientation. The label is known
because we control where we paste it. This puts the object's REAL appearance
(true color, texture, printed graphics) into the training set -- the thing the
plain-grey 3D mug was missing -- using only regular phone photos.

Inputs:
    mug_photos/cutouts/*.png   RGBA cutouts (made by segmenting the photos)
    ground_tex/*_diff.jpg      real terrain photos used as backgrounds

Run:
    python cutpaste_dataset.py 500 --class mug

Output (same YOLO layout as the Blender pipeline):
    dataset/mug_cutpaste/{images,labels,previews}/  + data.yaml
"""

import os
import sys
import glob
import random
from PIL import Image, ImageEnhance, ImageFilter, ImageDraw, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[1:]
COUNT = int(argv[0]) if argv and argv[0].isdigit() else 500
CLASS_NAME = argv[argv.index("--class") + 1] if "--class" in argv else "mug"
NEG_PROB = 0.15
W, H = 640, 480
random.seed(0)

OBJ = "mug_cutpaste"
DS = os.path.join(HERE, "dataset", OBJ)
IMG_DIR, LBL_DIR = os.path.join(DS, "images"), os.path.join(DS, "labels")
for d in (IMG_DIR, LBL_DIR):
    os.makedirs(d, exist_ok=True)
    for f in os.listdir(d):
        if f.endswith((".png", ".txt")):
            os.remove(os.path.join(d, f))

cutouts = [Image.open(f).convert("RGBA") for f in sorted(glob.glob(os.path.join(HERE, "mug_photos/cutouts/*.png")))]
bg_files = sorted(glob.glob(os.path.join(HERE, "ground_tex/*_diff.jpg")))
if not cutouts:
    raise SystemExit("no cutouts in mug_photos/cutouts/")
print("cutouts: %d | backgrounds: %d | count: %d" % (len(cutouts), len(bg_files), COUNT))

with open(os.path.join(DS, "data.yaml"), "w") as f:
    f.write("path: .\ntrain: images\nval: images\nnc: 1\nnames:\n  0: %s\n" % CLASS_NAME)


def random_background():
    """A varied 640x480 background. Three kinds, so the detector sees the object
    on terrain, on plain LIGHT indoor surfaces (white/beige/grey/wood tables and
    walls), and on random clutter -- the middle kind is what teaches it to
    separate a light object from a light background (white-mug-on-white-table)."""
    r = random.random()
    if bg_files and r < 0.45:                              # real terrain crop
        bg = Image.open(random.choice(bg_files)).convert("RGB")
        s = random.uniform(1.0, 2.5)
        bg = bg.resize((max(int(W * s), W), max(int(H * s), H)))
        x = random.randint(0, bg.width - W)
        y = random.randint(0, bg.height - H)
        bg = bg.crop((x, y, x + W, y + H))
        if random.random() < 0.5:
            bg = bg.transpose(Image.FLIP_LEFT_RIGHT)
        bg = ImageEnhance.Brightness(bg).enhance(random.uniform(0.6, 1.3))
        bg = ImageEnhance.Color(bg).enhance(random.uniform(0.6, 1.4))
        return bg
    if r < 0.80:                                           # plain light surface
        base = random.choice([(0.92, 0.92, 0.90), (0.86, 0.85, 0.81), (0.96, 0.96, 0.96),
                               (0.74, 0.71, 0.66), (0.82, 0.77, 0.69), (0.66, 0.67, 0.69),
                               (0.55, 0.55, 0.57), (0.55, 0.42, 0.30), (0.46, 0.35, 0.25)])
        img = Image.new("RGB", (W, H), tuple(int(c * 255) for c in base))
        grad = Image.new("L", (1, H))                      # gentle lighting falloff
        t, b = random.randint(195, 255), random.randint(195, 255)
        for yy in range(H):
            grad.putpixel((0, yy), int(t + (b - t) * yy / H))
        img = ImageChops.multiply(img, grad.resize((W, H)).convert("RGB"))
        noise = Image.effect_noise((W, H), random.uniform(4, 12)).convert("RGB")
        return Image.blend(img, noise, 0.05)               # faint surface grain
    bg = Image.new("RGB", (W, H), tuple(random.randint(40, 200) for _ in range(3)))
    d = ImageDraw.Draw(bg)
    for _ in range(random.randint(15, 30)):
        x0, y0 = random.randint(0, W), random.randint(0, H)
        x1, y1 = x0 + random.randint(10, 200), y0 + random.randint(10, 200)
        c = tuple(random.randint(0, 255) for _ in range(3))
        (d.rectangle if random.random() < 0.5 else d.ellipse)([x0, y0, x1, y1], fill=c)
    return bg


def place_cutout(bg):
    """Paste one cutout with random flip/rotate/scale/brightness; return the
    pixel box (x0,y0,x1,y1) clipped to the frame, or None if too little shows."""
    cut = random.choice(cutouts)
    if random.random() < 0.5:
        cut = cut.transpose(Image.FLIP_LEFT_RIGHT)
    cut = cut.rotate(random.uniform(-15, 15), expand=True, resample=Image.BICUBIC)
    # scale so the mug spans 12%..60% of the frame width (near -> far variety;
    # capped so it doesn't fill the frame and push its box to the edges)
    target_w = random.uniform(0.12, 0.60) * W
    scale = target_w / cut.width
    cut = cut.resize((max(1, int(cut.width * scale)), max(1, int(cut.height * scale))),
                     Image.LANCZOS)
    cut = ImageEnhance.Brightness(cut).enhance(random.uniform(0.7, 1.25))
    # soften the alpha edge slightly so the paste doesn't have a hard seam
    r, g, b, a = cut.split()
    a = a.filter(ImageFilter.GaussianBlur(0.8))
    cut = Image.merge("RGBA", (r, g, b, a))

    # keep the object MOSTLY in frame (only a small overhang), so the model
    # doesn't learn that box edges belong at the image border
    ox, oy = cut.width // 6, cut.height // 6
    px = random.randint(-ox, max(-ox, W - cut.width + ox))
    py = random.randint(-oy, max(-oy, H - cut.height + oy))
    bg.paste(cut, (px, py), cut)

    # tight box = the actual mug pixels (alpha content), NOT the padded rotated
    # canvas. Measuring the canvas was making every label loose.
    abox = cut.getchannel("A").getbbox()
    if abox is None:
        return None
    gx0, gy0, gx1, gy1 = px + abox[0], py + abox[1], px + abox[2], py + abox[3]
    x0, y0 = max(0, gx0), max(0, gy0)
    x1, y1 = min(W, gx1), min(H, gy1)
    if (x1 - x0) < 8 or (y1 - y0) < 8:
        return None
    # require a decent fraction of the object to be visible
    if (x1 - x0) * (y1 - y0) < 0.35 * (gx1 - gx0) * (gy1 - gy0):
        return None
    return (x0, y0, x1, y1)


made = 0
for i in range(COUNT):
    bg = random_background()
    name = "frame_%05d" % i
    negative = random.random() < NEG_PROB
    box = None if negative else place_cutout(bg)
    if not negative and box is None:
        box = place_cutout(bg)                     # one retry
        if box is None:
            continue
    bg.save(os.path.join(IMG_DIR, name + ".png"))
    with open(os.path.join(LBL_DIR, name + ".txt"), "w") as f:
        if box:
            x0, y0, x1, y1 = box
            cx, cy = (x0 + x1) / 2 / W, (y0 + y1) / 2 / H
            bw, bh = (x1 - x0) / W, (y1 - y0) / H
            f.write("0 %.6f %.6f %.6f %.6f\n" % (cx, cy, bw, bh))
        # negative -> empty file
    made += 1
    if made % 100 == 0:
        print("  %d/%d" % (made, COUNT))

print("done: %d images -> %s" % (made, DS))
