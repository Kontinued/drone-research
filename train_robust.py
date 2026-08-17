"""
Robust training run: train a detector on the COMBINED synthetic dataset
(Blender 3D render + cut-paste) so the model gets both geometry/viewpoint variety
AND the object's real photographed appearance -- the two pipelines' complementary
strengths in one model.

Differences from the quick train_yolo.py:
  - bigger model (yolov8s vs yolov8n) for more capacity / robustness
  - combined 1000-image dataset with a held-out 15% validation split (real mAP)
  - early stopping (patience) + cosine LR schedule
  - built-in augmentation left on (mosaic, HSV, flips) for extra robustness

Usage:
    python train_robust.py [data.yaml] [epochs] [imgsz] [model]
    python train_robust.py dataset/mug_combined/train.yaml 24 512 yolov8s.pt
"""

import sys
from ultralytics import YOLO

data = sys.argv[1] if len(sys.argv) > 1 else "dataset/mug_combined/train.yaml"
epochs = int(sys.argv[2]) if len(sys.argv) > 2 else 24
imgsz = int(sys.argv[3]) if len(sys.argv) > 3 else 512
model_name = sys.argv[4] if len(sys.argv) > 4 else "yolov8s.pt"

model = YOLO(model_name)             # pretrained; auto-downloads first run
model.train(
    data=data,
    epochs=epochs,
    imgsz=imgsz,
    batch=8,                         # smaller batch keeps CPU memory comfortable at 512
    device="cpu",
    project="C:/Users/admin/Desktop/Research/blender_pipeline/runs",
    name="mug_robust",
    exist_ok=True,
    patience=12,                     # stop if val hasn't improved in 12 epochs
    cos_lr=True,                     # cosine LR decay -> smoother convergence
    seed=0,
    verbose=True,
)
print("\ntraining done -> runs/mug_robust/weights/best.pt")
