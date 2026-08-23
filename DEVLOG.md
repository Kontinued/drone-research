# Development Log

*A dated, step-by-step lab record of the automatic-dataset-labeling project
(drone object detection; end application: landmine detection). Newest entries at
the bottom. Dates before 2026-08-17 are anchored to git commit history and file
timestamps; where an exact day within a work session is not separately recorded,
the entry is dated to the commit that captured it (noted inline).*

**How to keep this log (going forward):** every step gets its own entry with a
date stamp (`YYYY-MM-DD`), a one-line title, a detailed description of *what* was
done and *why*, and — where relevant — the files touched and the outcome. Append;
do not rewrite history.

---

## 2026-07-20 — Downloaded stand-in 3D models
Acquired three free 3D models to develop and validate the pipeline against before
the real target is available: `models/mug.glb` (curved), `models/chair.glb` (tall),
`models/airplane.glb` (thin wings). Purpose: prove the pipeline is object-agnostic
across genuinely different shapes. *(Date from file timestamps.)*

## 2026-07-31 — v1: Blender auto-labeling pipeline `[tag: v1]`
Rebuilt the earlier 2D prototype as a full headless Blender generator
(`generate_dataset.py`). Core capabilities in this version:
- Loads any `.glb`/model and renders it in a randomized scene.
- **Automatic YOLO label** computed by projecting **every mesh vertex** through the
  camera and taking the min/max extent — the fix for tight boxes on curved shapes
  (8-corner `bound_box` was too loose). Includes the Blender→YOLO `1 − y` coordinate
  flip.
- Domain randomization: viewpoint (full orbit), distance/scale, orientation,
  HDRI environment lighting, real terrain ground textures with contact shadow,
  sensor effects (blur, chromatic aberration, grain, exposure), occlusion clutter,
  and ~15% negative frames (empty labels).
- Output in standard YOLO layout: `dataset/<object>/{images,labels}` + `data.yaml`,
  plus `previews/` with the box drawn on for visual verification.
- **Validated** labeling correctness on all three stand-ins (mug, chair, airplane).
- **Why:** establish a trustworthy, object-agnostic labeler; the real scanned target
  is intended to drop in as a one-line change.

## 2026-08-13 — v2: End-to-end training + cut-paste pipeline `[tag: v2]`
*(Several sub-steps below were all captured in the v2 commit at 17:11.)*
- **Trained a real detector** on synthetic-only data (`train_yolo.py`, yolov8n, CPU)
  and tested on **held-out real photos** (`detect_real.py`) — closing the loop from
  labels to a working model. This was David's stated v2 goal.
- **Scanning attempts failed.** Tried photogrammetry of a real mug across multiple
  apps (incl. Kiri); repeated "feature alignment failure" — the plain glossy,
  low-feature surface gave the scanner nothing to align. Documented as the scanning
  bottleneck (see `CHALLENGES.md` §4).
- **Pivoted to cut-paste** (`cutpaste_dataset.py`, the Dwibedi 2017 "Cut, Paste and
  Learn" method): segment the object out of ~64 regular phone photos (yolov8n-seg,
  COCO `cup` class) → composite the real cutouts onto varied backgrounds with
  auto-computed boxes. This injects the object's **real appearance** without a scan.
- **Held-out honest test:** 10 real mug photos set aside, their cutouts excluded
  from training. Result — **cut-paste 10/10, Blender grey-mug 9/10** on real photos.
- **Key finding recorded:** a detector learns the appearance it is trained on; for a
  single specific target this specialization is desirable.
- **Why:** verify synthetic→real transfer actually works, and provide a scan-free
  route to the object's real appearance.

## 2026-08-13 — v3a: Lighting regimes + renderer survey
*(Captured in commit at 18:14.)*
- Added a **lighting-regime system** to `generate_dataset.py`: each frame picks one
  of `day / overcast / golden / night / indoor` and tunes HDRI type, sun
  strength/color/height, and exposure to match — genuinely different conditions
  instead of one generic daytime look. Forceable with `--light <regime>`. HDRIs
  organized by type under `hdris/<type>/`. Directly addresses David's note that
  "lighting is difficult."
- Wrote **`RENDERERS.md`**: survey of Blender Cycles, BlenderProc, Kubric, NVIDIA
  Omniverse/Isaac Sim, Unity Perception (discontinued), Unreal — with a
  recommendation (Cycles first; BlenderProc for a maintained framework; Omniverse
  only if RTX hardware justifies it). Addresses David's "brainstorm other realistic
  renderers."

## 2026-08-13 — v3b: Presentation assets + cut-paste box fixes `[tag: v3]`
*(Captured in commit at 21:05.)*
- **Fixed loose cut-paste labels:** measured the object's actual pixels via the
  **alpha channel bbox** instead of the padded, rotated canvas; reduced rotation to
  ±15°, capped scale to 12–60% of frame width, and kept pastes mostly in-frame.
- **Fixed light-on-light figure-ground:** added a plain-light-indoor background class
  (white/beige/wood + gradient + faint grain) to `random_background()`, so a white
  object on a white surface is represented.
- **Discovered** the 3D-render model localizes **tighter boxes** on real photos than
  the cut-paste model (it learned real 3D perspective vs. flat 2D cutouts) — used
  the Blender model for the results figure.
- **Built the presentation deliverable** (`presentation/`): six slide figures
  (`01`–`06`) + `talking_points.md` (captions, a 6-slide flow, key numbers, honest
  caveats). Explicitly images-only, for the user's own slides — no website/artifact.
- Cleaned scratch files; committed and tagged `v3`.

## 2026-08-17 — Documentation pass
- Wrote **`CHALLENGES.md`**: the toughest problems encountered, ordered by how
  fundamental each is, each as Problem → Why hard → How handled → Still open, plus a
  "lessons for the real target" section — for the research writeup.
- Started **this `DEVLOG.md`** as the ongoing dated lab record, and adopted the
  practice of a dated, detailed entry per step from here forward.
- **Discussion (no code):** confirmed the current status honestly — there is **no
  working scan on disk** (only the three downloaded stand-ins), so the full 3D loop
  (scan → generate → train → test) has every stage proven *except* the object-swap,
  which awaits a usable scan. Agreed the strongest next validation is to run the
  entire 3D loop on an **easy-to-scan, textured, matte object** (recommended: a
  rock — most mine-like in shape/context — or a sneaker/textured box) before the
  real target arrives.

## 2026-08-17 — Re-run of the synthetic→real loop (started, then paused)
- Began a fresh **train-on-synthetic / test-on-real** run to re-demonstrate the
  loop live. Training the Blender 3D-render mug dataset (`dataset/mug`, 500 images),
  yolov8n, 20 epochs, imgsz 512, CPU.
- **Fixed two path bugs found on launch:** (a) Ultralytics resolved the dataset
  `path: .` against the wrong working directory → added `dataset/mug/train.yaml`
  with an **absolute** path; (b) `detect_real.py` globbed the old `realtest/`
  folder/patterns → repointed it to `realtest_mug/*.jpg` (the actual held-out
  photos, `IMG_60xx.jpg`).
- **Paused** training a few minutes in, to resume at a later time. Resume command:
  `python train_yolo.py dataset/mug/train.yaml 20 512`, then
  `python detect_real.py runs/mug_v2/weights/best.pt`. (Considered a UT Austin /
  TACC GPU VM to speed this up — deferred; worth it for the scaling/mine phase, not
  for this single CPU proof.)

## 2026-08-17 — Robust combined-data training run
Deliberately built a stronger training run (user had ~2h of compute to spend):
- **Combined dataset** `dataset/mug_combined/` — merged the Blender 3D-render frames
  (`b_` prefix) and the cut-paste frames (`c_` prefix) into **1000 images**, so the
  model gets geometry/viewpoint variety *and* the object's real photographed
  appearance in one training set. Built an **85/15 train/val split** (858/142) via
  `train.txt`/`val.txt` for honest in-training mAP. Config: `train.yaml` (absolute
  paths).
- **Bigger model + tuning:** `yolov8s` (vs `yolov8n`), imgsz 512, batch 8, cosine LR,
  early-stopping `patience=12`, default augmentation (mosaic/HSV/flips) on. Script:
  `train_robust.py`.
- **Sized to the compute budget:** measured real CPU speed at **~6–8 min/epoch**
  (yolov8s@512, 858 train imgs). 24 epochs would have been 3+ hours, so set to
  **12 epochs ≈ ~95 min** to fit inside the 2-hour window. (Lesson: yolov8s at 512
  on CPU is ~3× slower per epoch than yolov8n; model size dominates CPU time.)
- Output: `runs/mug_robust/weights/best.pt` (saved as
  `models_trained/mug_combined_robust.pt`).
- **Result — completed 12 epochs in 1.81 h.** Held-out *synthetic* val split:
  P 0.999, R 1.000, mAP@50 0.995, mAP@50-95 0.961. Held-out **REAL** photos
  (`detect_real.py`, conf 0.65): **10/10 detected, zero false positives**, tight
  boxes, confidence 0.77–0.96. (At conf 0.40 it was also 10/10 but with one weak
  0.60 false positive on background clutter in one photo; raising the threshold to
  0.65 removed it without losing any true detection.) This is the **best real-photo
  result so far** — the combined dataset (geometry + real appearance) beats either
  pipeline alone on box tightness *and* reliability. Figure:
  `presentation/07_robust_real_results.png`.

## 2026-08-17 — One-shot full-loop runner built + validated
- Wrote `run_full_loop.py` (kept **local/unpushed** per request, git-ignored): given
  a model file, it runs the whole 3D loop — Blender generate/label → write
  absolute-path `train.yaml` → train yolov8s → real-photo test if
  `realtest_<name>/` exists. So validating a new object (the rock, then the real
  target) is a single command.
- **Validated end-to-end on the airplane** (`python run_full_loop.py
  models/airplane.glb airplane 200 6`): generated 200 auto-labeled images (170 with
  object + 30 negatives, 0 corrupt), trained 6 epochs in ~15 min, synthetic val
  mAP@50 0.914. Real-photo step correctly skipped (no `realtest_airplane/` photos).
  Confirms the runner works before the real scan arrives.
- Committed the robust run + docs (`1abd652`) and **pushed to private repo
  `github.com/Kontinued/drone-research`** (branches master/v2/v3 + tags v1/v2/v3).
  `run_full_loop.py` intentionally NOT pushed.

## 2026-08-17 — Paper-support docs (from David's meeting summary)
David shared his roadmap (EinScan object scanning now available; paper writing;
key-difference-vs-others; SOTA comparison; environment mods; documenting variables;
single-object pipeline test). Wrote two paper-ready documents:
- **`EXPERIMENT_VARIABLES.md`** — every system/experiment variable with exact
  ranges pulled from code (domain-randomization axes, 5 lighting regimes, sensor
  model, label method, cut-paste params, training config, eval protocol, results,
  compute env). Serves David's *documenting variables* item.
- **`METHOD_VS_SOTA.md`** — how our method differs from Dwibedi 2017 (cut-paste),
  Tobin 2017 (domain randomization), and photoreal frameworks; the precise claim;
  and a controlled comparison + ablation experiment plan (arms A–E, needs a
  hand-labeled real test set of N≥50 for real mAP). Serves *key difference* + *SOTA
  comparison*. **Key honest gap flagged:** current results are detection-rate only;
  publishable claims need a hand-labeled real test set for mAP/IoU.
- Note: EinScan availability effectively removes the scan bottleneck — the full 3D
  loop can now run on a real professional scan.

---

## Next steps (not yet started)
- Scan a photogrammetry-friendly stand-in and run the **full 3D loop** on it, to
  prove the one remaining unproven link (a real scan flowing end-to-end).
- Wire a one-shot script: given a `.glb` in `models/`, run generate → train → test
  and emit a results figure like `06`.
- When available, swap in the **real scanned target** (one-line change).
- Tune realism toward actual deployment imagery (drone altitude/angle/ground).
