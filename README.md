# Automatic Dataset Labeling — Blender Pipeline

Building a labeled object-detection dataset of a single target across many
realistic contexts, **without annotating anything by hand.**

## The idea

Hand-labeling a detection dataset means a person drags a box around the object
in thousands of images. It's the bottleneck in the whole field.

The core insight here: **if we compose the scene ourselves, we already know
where the object is.** We place a 3D model of the target into a rendered scene,
so the bounding box is *computed* from the model's geometry — never drawn by
hand. Do that thousands of times while randomizing everything we don't care
about (viewpoint, distance, lighting, ground, occlusion), and the result is a
large, correctly-labeled, realistic dataset.

## Status: done and validated

- Full generator implemented in Blender (`generate_dataset.py`), headless.
- Labeling verified correct on three different downloaded stand-in models —
  a mug (curved), a chair (tall), and an airplane (thin wings) — confirming the
  pipeline is **object-agnostic**: nothing in the code is specific to any object.
- A complete **500-image mug dataset** generated and inspected end to end
  (~8 minutes; ~1 second per image; scales linearly to thousands).

The plan from the earlier 2D prototype is now complete: rebuild in Blender →
validate on free models → confirm boxes across viewpoints → **swap in the real
scanned target (a one-line change) when the scan is ready.**

## How the label is computed

Every mesh is a cloud of surface points. For each frame we project **every
vertex of the target** through the virtual camera into the image and take the
min/max extent — that rectangle is the label. Because it reads the real
geometry, it hugs any shape (a cylinder, a chair, thin wings) and can't miss a
part of the object or accidentally include its shadow.

> Coordinate note: Blender's `world_to_camera_view` returns bottom-left-origin,
> y-up; YOLO wants top-left-origin, y-down — hence a `1 - y` flip. This
> convention mismatch is the single most common source of silently-wrong labels.

## What each rendered frame randomizes

Domain randomization + realism, so the detector learns the *object*, not the
scene around it:

| Axis | Varies |
|---|---|
| Viewpoint | full orbit around the target |
| Distance / scale | object fills the frame → a tiny speck (drone altitude) |
| Orientation | target spun to any heading |
| Lighting + background | real-world HDRI environments (Poly Haven, CC0) |
| Ground | real terrain-photo textures, tiled/rotated, with contact shadow |
| Sensor look | slight blur, chromatic aberration, film grain, exposure jitter |
| Occlusion | scattered rocks/debris partly hiding the target |
| Negatives | ~15% of frames have **no target** (empty label) — cuts false alarms |

## Run it

```
blender -b -P generate_dataset.py -- models/mug.glb 500
blender -b -P generate_dataset.py -- models/<real_target>.glb 2000
```

`-b` = headless, `-P` = run script, everything after `--` is arguments
(model file, image count; optional `--samples N`, `--engine workbench`).

## Output layout

```
dataset/<object>/
  data.yaml  YOLO config naming the classes (labels store class 0; this says 0 = <name>)
  images/    clean training images  (NO box burned in)
  labels/    YOLO labels: class cx cy w h, normalized 0–1  (empty file = negative)
  previews/  same images with the box drawn on — verification only
```

The class **name** is set with `--class <name>` (defaults to the model
filename) and written into `data.yaml`. Labels themselves store only the class
**number** (0) — this is a single-object detector; `data.yaml` maps 0 to the name.

`python make_previews.py <object> 24` regenerates the preview copies.
A 24-frame contact sheet is in `samples/mug_sheet.png`.

## Two things that are easy to get wrong (and are handled)

- **Training images are kept clean.** The box lives only in the label file.
  Burning it into the image would teach the model to look for green rectangles.
- **Every batch is visually verified** via `previews/`. A silently-wrong
  auto-labeler produces a large, confidently mislabeled dataset — worse than no
  dataset. Eyeballing previews before scaling up is cheap insurance; it's how we
  caught (and fixed) a loose-box bug on curved surfaces early on.

## Next steps

1. **Swap in the real scanned target** once available — `... -- models/real.glb N`,
   no other change.
2. **Train a detector** (e.g. Ultralytics YOLO) on the generated dataset and
   test it on *real photos* of the target — the true measure of whether the
   synthetic-to-real transfer works.
3. Tune realism toward the actual deployment imagery if needed (camera angle
   range, altitude, ground types).

**One thing worth confirming:** that **YOLO** is the expected label format —
trivial to switch now, annoying to redo later.

## v2 — End-to-end training + a second auto-labeling pipeline

v2 closed the loop: we trained real detectors on the auto-labeled data and
tested them on **real photos**, and added a second, independent labeling method.

### Cut-and-paste pipeline (`cutpaste_dataset.py`)
When 3D-scanning the object is impractical (a plain glossy mug kept failing
photogrammetry), we used the **"Cut, Paste and Learn"** method (Dwibedi 2017):

1. Take regular phone photos of the object from many angles.
2. Auto-segment the object out of each (`yolov8n-seg`, COCO `cup` class) → cutouts.
3. Composite the real cutouts onto varied backgrounds at random scale/position/
   rotation, with auto-computed boxes + negatives.

This puts the object's **real appearance** (true color, texture, printed
graphics) into training — the thing the plain-grey 3D model lacked — from only
phone photos. Fully automatic; no manual annotation.

### Train + test
- `train_yolo.py [data.yaml] [epochs] [imgsz]` — fine-tune `yolov8n` (CPU here).
- `detect_real.py [weights] [conf]` — run on real photos; `conf=0.4, iou=0.3,
  agnostic_nms` cleans duplicate/overlapping boxes.
- **Honest test:** 10 real photos of the mug were held out (`realtest_mug/`) and
  their cutouts excluded from training.

### Results (trained on synthetic ONLY, tested on held-out REAL photos)
| Model | Found the mug | Notes |
|---|---|---|
| Blender (grey 3D mug) | 9/10 | streakier confidence |
| Cut-paste (real photos) | **10/10** | steady high confidence |

See `realtest_mug/_compare_cleaned.png`. Trained models: `models_trained/`.

**Key finding:** a detector learns the appearance it's trained on. The Blender
grey mug did well on *plain* mugs but poorly on *decorated* web mugs (3/8
earlier); the cut-paste model nailed *this specific mug*. For a **single
specific target** (the mine), that specialization is exactly what you want — and
both the scanned model (3D pipeline) and phone photos (cut-paste) provide it.

## v3 — Lighting types + renderer survey

- **Lighting regimes** in `generate_dataset.py`: each frame picks one of
  `day / overcast / golden / night / indoor` and tunes the HDRI type, sun
  strength/colour/height, and exposure to match — genuinely different lighting
  conditions instead of one generic daytime look. HDRIs are organized by type in
  `hdris/<type>/`. Force one with `--light night`. See `samples/lighting_types.png`.
- **`RENDERERS.md`**: comparison of Blender Cycles, BlenderProc, Kubric,
  NVIDIA Omniverse/Isaac Sim, Unity Perception (discontinued), and Unreal — with a
  recommendation (switch to **Cycles** first; **BlenderProc** if we want a
  maintained framework; **Omniverse** only if RTX hardware justifies it).

## Requirements

- Blender 5.2 (pipeline uses the 5.2 compositor node-group API)
- `pip install pillow ultralytics` (ultralytics pulls torch; CPU is fine)
- Asset folders included: `models/` (3 stand-ins), `hdris/` (5 environments),
  `ground_tex/` (5 terrain sets), `grain/` (film-grain images)
```
