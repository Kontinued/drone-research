# System & Experiment Variables

*Paper-ready reference of every configurable variable in the auto-labeling system,
with the exact ranges used in our runs. Values are pulled directly from the code
(`generate_dataset.py`, `cutpaste_dataset.py`, `train_robust.py`). Last updated:
2026-08-17.*

For the paper, the tables below can be dropped in as-is (e.g. a "domain
randomization parameters" table and a "training configuration" table). Everything
uses a **fixed random seed (0)**, so every dataset is exactly reproducible.

---

## 1. Rendering (Blender 3D pipeline)

| Variable | Value / range | Notes |
|---|---|---|
| Engine | EEVEE Next (default); Workbench optional | `--engine`, real-time rasterizer |
| Render samples | 8 (TAA) | `--samples` |
| Output resolution | 640 × 480 (4:3) | `--res` sets width; height = 3/4 width |
| Frames per object | 200–500 (scales linearly) | dataset size |
| Random seed | 0 (fixed) | full reproducibility |

## 2. Domain-randomization parameters (per frame)

Randomized independently every frame; the target's identity is the only constant.

| Axis | Range | Meaning |
|---|---|---|
| Camera azimuth | 0–360° | full orbit around target |
| Camera elevation | 15°–75° | top-down / drone-like viewing angle |
| Camera distance | 2.5×–28× object radius | object fills frame → tiny speck (altitude) |
| Object yaw (spin) | 0–360° | target rotated to any heading |
| HDRI environment | random from pool, by regime | real 360° photo = background **and** light |
| HDRI rotation | 0–360° | sky spun to random heading |
| Ground texture | random of 5 real terrain sets | diffuse photo + normal map, roughness 1.0 |
| Ground tiling | 18×–45× | how many times the terrain repeats |
| Ground rotation | 0–360° | terrain spun |
| Occlusion clutter | 6 primitives, each 50% shown | scattered rocks/cubes partly hiding target |
| — clutter placement | 0.3×–1.4× radius from center | random angle + slight height |
| — clutter scale | 0.15×–0.6× radius | random per object |
| Negative frames | 15% | target hidden, **empty label** (cuts false alarms) |

## 3. Lighting regimes (5 types)

Each frame draws one regime and matches the sky, sun, and exposure to it — so the
dataset spans genuinely different lighting conditions rather than one daytime look.

| Regime | HDRI strength | Sun energy | Sun elevation | Sun colour (warm↔cool) | Exposure (stops) |
|---|---|---|---|---|---|
| day | 1.0–1.7 | 5.0–9.0 | 35°–70° | (1.00, 0.97, 0.90) | 0.00 – 0.35 |
| overcast | 0.8–1.3 | 0.0–0.2 | 45°–85° | (0.95, 0.98, 1.05) | −0.05 – 0.10 |
| golden | 0.5–0.9 | 3.5–6.0 | 6°–18° | (1.00, 0.60, 0.30) | 0.00 – 0.25 |
| night | 0.08–0.3 | 0.0–0.3 | 20°–60° | (0.45, 0.60, 1.00) | −1.20 – −0.55 |
| indoor | 0.4–0.85 | 1.0–2.5 | 30°–70° | (1.00, 0.82, 0.58) | −0.20 – 0.10 |

Forceable with `--light <regime>`. HDRI pool (Poly Haven, CC0): day 5, overcast 2,
sunset 2, night 2, indoor 2 (13 total), organized under `hdris/<type>/`.

## 4. Sensor-realism model (compositor, per frame)

Added because a "too-perfect" CGI look is a main cause of sim-to-real failure.

| Effect | Range | Node |
|---|---|---|
| Chromatic aberration (dispersion) | 0.0–0.025 | Lens Distortion |
| Blur radius | {0, 1, 2, 3} px | Blur |
| Film grain overlay | 0.04–0.14 mix | 1 of 6 pre-made noise images, OVERLAY |
| Brightness jitter | −0.03 – 0.03 | Bright/Contrast |
| Contrast jitter | −0.04 – 0.10 | Bright/Contrast |
| Exposure | per-regime (see §3) | Exposure |

## 5. Label computation (both pipelines)

| Variable | Value |
|---|---|
| Method | project **all** mesh vertices through camera → min/max extent |
| Coordinate flip | Blender y-up (bottom-left) → YOLO y-down (top-left): `1 − y` |
| Clipping | box clipped to image [0, 1] |
| Format | YOLO `class cx cy w h`, normalized; class 0 (single-object) |
| Empty label | negative frame (no target) |

## 6. Cut-paste pipeline parameters

| Variable | Value / range |
|---|---|
| Cutout source | real phone photos, auto-segmented (yolov8n-seg, COCO `cup`) |
| Cutouts used | 58 (from 68 photos; 10 held out for testing) |
| Rotation | ±15° |
| Scale | 0.12–0.60 × frame width |
| Position | mostly in-frame (≤ 1/6 overhang) |
| Brightness | 0.7–1.25 |
| Alpha-edge softening | 0.8 px Gaussian |
| Background mix | 45% real terrain / 35% plain light indoor / 20% procedural clutter |
| Negatives | 15% |
| Box | tight from alpha content bbox; require ≥ 35% of object visible |
| Frame size | 640 × 480 |

## 7. Training configuration

| Variable | Quick run (`train_yolo.py`) | Robust run (`train_robust.py`) |
|---|---|---|
| Base model | yolov8n (COCO-pretrained) | **yolov8s** (COCO-pretrained) |
| Training data | one dataset (500 imgs) | **combined 1000** (Blender + cut-paste) |
| Train/val split | train == val | **85/15 held-out** (858/142) |
| Image size | 512 | 512 |
| Batch | 16 | 8 |
| Epochs | 20–30 | 12 (CPU-time-bounded) |
| Optimizer | AdamW (auto), lr ≈ 0.002, momentum 0.9 | same |
| LR schedule | default | cosine |
| Early stopping | — | patience 12 |
| Augmentation | Ultralytics defaults (mosaic, HSV, flips) | same |
| Device | CPU | CPU |
| Seed | 0 | 0 |

## 8. Evaluation protocol

| Variable | Value |
|---|---|
| True test set | held-out **real photos** (10 for the mug), never seen in training |
| Held-out isolation | those photos' cutouts excluded from the cut-paste set |
| Inference conf | 0.40 (default) / 0.65 (clean, 0 false positives) |
| Inference IoU (NMS) | 0.30, class-agnostic NMS |
| Reported metrics | real-photo detection rate; synthetic-val mAP@50 / mAP@50-95 |

## 9. Headline results (trained on synthetic ONLY, tested on held-out REAL photos)

| Model | Real-photo detections | Synthetic val mAP@50 |
|---|---|---|
| Blender 3D-render only (yolov8n) | 9/10 | — |
| Cut-paste only (yolov8n) | 10/10 | — |
| **Combined, yolov8s (robust)** | **10/10, 0 false positives** | **0.995** |

## 10. Compute environment

Blender 5.2 LTS · **no GPU** (CPU training; yolov8s@512 ≈ 6–8 min/epoch, yolov8n
≈ 3× faster) · Python 3.14 · PyTorch 2.13 (CPU) · Ultralytics 8.4.113.
