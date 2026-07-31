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

## Requirements

- Blender 5.2 (pipeline uses the 5.2 compositor node-group API)
- `pip install pillow` (for the preview/verification scripts, which run on
  system Python, deliberately separate from the renderer)
- Asset folders included: `models/` (3 stand-ins), `hdris/` (5 environments),
  `ground_tex/` (5 terrain sets), `grain/` (film-grain images)
```
