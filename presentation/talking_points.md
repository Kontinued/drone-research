# Presentation assets — captions & talking points

Drop the PNGs in this folder straight into your slides. Suggested title +
caption + the point to make for each. Numbers are from our runs.

## One-line pitch
> We generate labeled training images **automatically** — the object's box is
> *computed* from how we built the scene, never hand-drawn — and a detector
> trained only on those synthetic images finds the real object in real photos.

## Key numbers
- **500** auto-labeled images per object, generated in **~8 minutes**, **0** hand-drawn boxes.
- Validated object-agnostic on **3** different shapes (mug, chair, aircraft).
- **5** lighting regimes (day / overcast / golden / night / indoor).
- **Two** independent auto-labeling pipelines: 3D render **and** cut-paste from phone photos.
- Real-photo test (trained on synthetic only): **cut-paste detects 10/10**, **3D-render detects 9/10** — and the **3D-render model draws the tightest boxes** on real photos (it learned real perspective, not flat 2D cutouts).
- **Best result — combined pipeline:** training one model on **both** synthetic sets (Blender 3D + cut-paste, 1000 images, yolov8s) detects **10/10 real photos with zero false positives** and tight boxes (confidence 0.77–0.96). Held-out synthetic val: mAP@50 **0.995**. See `07_robust_real_results.png`.

---

## Slide-by-slide

**`01_hero.png`** / **`01_hero_labeled.png`** — *Hero*
- Title: **"Ground truth, drawn by no one"**
- Point: one composed scene; the green box is computed from the 3D model's geometry.
- Use `01_hero.png` (clean) as a background, or `01_hero_labeled.png` (with box) to make the point.

**`02_dataset_variety.png`** — *The dataset*
- Title: **"500 images, zero manual labels"**
- Caption: position, scale, viewpoint, ground, lighting and occlusion all randomized; the box is written automatically for every frame — including background-only negatives.

**`03_any_object.png`** — *Object-agnostic*
- Title: **"Same code, any target"**
- Caption: nothing is tuned to the object — mug, chair, aircraft all get a tight box, because it's derived from the mesh. The real target drops in unchanged.

**`04_lighting_types.png`** — *Lighting*
- Title: **"Five kinds of light"**
- Caption: day, overcast, golden hour, night, indoor — so the detector learns the object, not the conditions. (Lighting is the usual sim-to-real weak point.)

**`05_cutpaste_realappearance.png`** — *Second pipeline*
- Title: **"When you can't scan, photograph"**
- Caption: real phone photos of the object, auto-segmented and composited onto varied backgrounds — real texture and appearance, still auto-labeled.

**`06_real_results.png`** — *The payoff*
- Title: **"Trained on synthetic. Tested on real."**
- Caption: a detector trained only on synthetic images finds the real mug with a
  tight box — on photos it never saw. Boxes here are from the **3D-render model**,
  which localizes tightest on real photos because it learned real 3D perspective
  (the cut-paste model detects all 10/10 too, but with looser boxes).
- Point worth making: the two pipelines have complementary strengths — cut-paste
  brings the object's real *appearance*; 3D rendering brings precise *geometry*.

**`07_robust_real_results.png`** — *Best result (combined pipeline)*
- Title: **"Both pipelines, one model — 10/10"**
- Caption: a single detector trained on **both** synthetic sources together (Blender
  3D render for geometry + cut-paste for real appearance, 1000 images) finds the
  real mug in **all 10** held-out photos with **no false positives** and tight boxes.
- Point: the two pipelines aren't competitors — **combined**, they beat either alone.
  This is the recipe to reuse for the real target: scan (geometry) + phone photos
  (appearance) → one strong detector.

---

## Suggested 6-slide flow
1. The problem — labeling by hand is the bottleneck.
2. The idea — compose the scene, so the label is computed (`01`).
3. The data — variety at scale, auto-labeled (`02`), works on any object (`03`).
4. Realism — lighting and conditions (`04`).
5. Two routes — 3D render and cut-paste from photos (`05`).
6. Proof — it finds the real object in real photos (`06`).

## Honest caveats (for Q&A)
- Demonstrated on a **mug stand-in**; the real target (being 3D-scanned) drops in unchanged.
- The detector learns the **specific appearance** it's trained on — ideal for one
  specific target, less so for "mugs in general." That specialization is what you want here.
- First runs are **CPU-trained proofs of concept**, not tuned final models.
