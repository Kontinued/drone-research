"""
Run the trained detector on REAL photos it has never seen -- the actual test of
whether training on synthetic data transfers to the real world.

Usage:
    python detect_real.py [weights] [conf]
    python detect_real.py runs/mug_v2/weights/best.pt 0.25
"""

import sys
import glob
from ultralytics import YOLO

weights = sys.argv[1] if len(sys.argv) > 1 else "runs/mug_v2/weights/best.pt"
conf = float(sys.argv[2]) if len(sys.argv) > 2 else 0.4

imgs = sorted(glob.glob("realtest/mug_real_*.jpg")) + sorted(glob.glob("realtest/real_*.jpg"))
if not imgs:
    raise SystemExit("no real test images in realtest/")

# conf=0.4 drops weak false positives; iou=0.3 + agnostic NMS merges the
# overlapping duplicate boxes the model sometimes draws on one object.
model = YOLO(weights)
results = model.predict(imgs, save=True, project="runs", name="mug_v2_realtest",
                        exist_ok=True, conf=conf, iou=0.3, agnostic_nms=True)
for r in results:
    n = len(r.boxes)
    confs = [round(float(c), 2) for c in r.boxes.conf] if n else []
    print("%-40s detections: %d  %s" % (r.path.split("/")[-1][-38:], n, confs))
print("\nannotated results -> runs/mug_v2_realtest/")
