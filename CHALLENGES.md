# Challenges & Hard Problems

*A research record of the genuinely difficult problems encountered while building
automatic dataset labeling for drone-based object detection (end application:
landmine detection). Ordered by how fundamental each problem is. Last updated:
2026-08-17.*

Each entry: **Problem → Why it's hard → How we handled it → What's still open.**

---

## 1. Silently-wrong labels are worse than no labels

- **Problem:** In auto-labeling, a subtly wrong box computation produces no error —
  it produces a *large, confidently mislabeled* dataset that quietly poisons training.
- **Why it's hard:** The failure is invisible. Blender uses a bottom-left-origin,
  y-up image convention; YOLO uses top-left-origin, y-down. A missing `1 − y` flip
  yields boxes that look plausible but are vertically mirrored on **every** image.
- **How we handled it:** Every batch renders a `previews/` copy with the box drawn
  on the image; we visually verify before scaling up. See `generate_dataset.py`
  (the `1 - y` flip) and `make_previews.py`.
- **Still open:** Verification is manual/visual. A programmatic check (e.g. box vs.
  a rendered segmentation mask, IoU threshold) would scale better than eyeballing.

## 2. Tight bounding boxes on curved / complex geometry

- **Problem:** The obvious method — Blender's 8-corner `bound_box` — gives *loose*
  boxes on anything not box-shaped. A cylinder's true silhouette sits inside its
  8 projected corners.
- **Why it's hard:** It looks correct on a cube and wrong on a mug, so it passes a
  quick glance and fails on real objects.
- **How we handled it:** Project **every mesh vertex** through the camera (not just
  8 corners) and take the min/max of the real silhouette. Separately confirmed the
  box correctly **excludes the object's shadow** (the airplane box looked loose but
  was right — the shadow extended past it). See `yolo_bbox()` in `generate_dataset.py`.
- **Still open:** Vertex projection gives a tight *axis-aligned* box; it slightly
  over-covers thin diagonal shapes (e.g. wings). A pixel/segmentation-derived box
  would be tighter.

## 3. The sim-to-real gap (the central problem)

- **Problem:** A detector learns the *appearance it was trained on*. The grey,
  untextured 3D mug did well on plain mugs but poorly on decorated real ones
  (~3/8 in an early test).
- **Why it's hard:** This is the fundamental synthetic-data problem — the model
  latches onto whatever the synthetic data happens to encode (grey, matte, no
  printing) instead of the object's true identity.
- **How we handled it:** Two attacks — (a) **domain randomization** (viewpoint,
  scale, lighting, ground, occlusion, negatives) to force invariance; (b) a
  **second pipeline (cut-paste)** injecting the object's real photographed appearance.
- **Still open:** For a single specific target this specialization is *desirable*,
  but the dataset must then match deployment imagery (drone altitude/angle/ground).
  "How much realism is enough" is unquantified.

## 4. Acquiring the real 3D geometry (the scanning bottleneck)

- **Problem:** Photogrammetry repeatedly failed ("feature alignment failure") on
  the mug, across multiple apps.
- **Why it's hard:** Glossy, featureless, single-color surfaces give the scanner no
  stable features to triangulate — properties shared by many manufactured objects.
- **How we handled it:** Pivoted to cut-paste (needs only phone photos, no scan).
  Documented the capture fix for next time: matte + textured object + textured
  background, even lighting, two height rings of ~40–60 photos.
- **Still open:** The entire 3D pipeline is gated on a successful scan. For the real
  target this is a genuine acquisition risk needing a reliable capture protocol.

## 5. Appearance-vs-geometry tradeoff between the two pipelines

- **Problem:** Neither pipeline had everything. 3D render = full viewpoint/lighting
  freedom but fake grey texture. Cut-paste = real texture but flat 2D stickers (no
  true perspective or lighting consistency).
- **Why it's interesting:** We measured a real, non-obvious result — **cut-paste
  detected more reliably (10/10 vs 9/10), but the 3D-render model drew *tighter*
  boxes** because it learned genuine 3D perspective. Complementary strengths.
- **Still open:** A scanned (textured) 3D model would combine both — the untested
  best case, and the strongest next experiment.

## 6. Light-object-on-light-background separation

- **Problem:** A white mug on a white table — the cut-paste model could not cleanly
  separate figure from ground.
- **Why it's hard:** All initial backgrounds were outdoor terrain, so the model
  never learned to find a light object against a light surface.
- **How we handled it:** Added a background class of **plain light indoor surfaces**
  (white/beige/wood base + gradient falloff + faint grain) in `random_background()`
  so the hardest figure-ground case is represented.
- **Still open:** Really a "background diversity must cover the hard cases" lesson —
  hard to enumerate every hard case in advance.

## 7. Smaller but real sub-problems

- **Cut-paste label precision:** early boxes measured the *padded rotated canvas*,
  not the object's pixels → loose labels. Fixed by measuring the **alpha channel's**
  content bbox (`getchannel("A").getbbox()` in `cutpaste_dataset.py`).
- **Lighting realism:** lighting is the classic sim-to-real weak spot — genuinely
  distinct regimes (day/overcast/golden/night/indoor) required explicit per-regime
  sun strength/color/height + exposure tuning, not one daytime look.
- **Inference cleanup:** duplicate/overlapping boxes and false positives → tuned
  confidence/IoU thresholds + agnostic NMS, plus **negative frames** (empty labels)
  in training to cut false alarms.
- **Compute constraint:** no GPU → CPU training caps model size and slows iteration,
  so all results so far are proofs-of-concept, not tuned final models.

---

## Lessons for the real target (the mine)

1. **Verify labels visually before every scale-up.** A silent labeling bug is the
   most dangerous failure mode in this whole approach.
2. **Match the synthetic distribution to deployment imagery.** The detector will
   specialize to what it sees; aim the randomization at real drone altitude, angle,
   and ground types.
3. **De-risk the scan early.** The 3D pipeline is only as available as the scan is
   reliable — establish a capture protocol before it's on the critical path.
4. **Specialization is a feature here, not a bug.** For one specific target, a model
   that nails *that* object beats a general one — both the scan (3D) and phone
   photos (cut-paste) provide that.
