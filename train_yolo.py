"""
Train a YOLO detector on a synthetic dataset.

Starts from a small COCO-pretrained model (yolov8n) and fine-tunes it on our
generated images. Runs on CPU here (no GPU on this machine), which is fine for a
single-class proof -- just slower than a GPU would be.

Usage:
    python train_yolo.py [data.yaml] [epochs] [imgsz]
    python train_yolo.py dataset/mug/yolo.yaml 20 416
"""

import sys
from ultralytics import YOLO

data = sys.argv[1] if len(sys.argv) > 1 else "dataset/mug/yolo.yaml"
epochs = int(sys.argv[2]) if len(sys.argv) > 2 else 30
imgsz = int(sys.argv[3]) if len(sys.argv) > 3 else 512

model = YOLO("yolov8n.pt")          # pretrained; auto-downloads (~6 MB) first run
model.train(
    data=data,
    epochs=epochs,
    imgsz=imgsz,
    batch=16,
    device="cpu",
    project="runs",
    name="mug_v2",
    exist_ok=True,
)
print("\ntraining done -> runs/mug_v2/weights/best.pt")
