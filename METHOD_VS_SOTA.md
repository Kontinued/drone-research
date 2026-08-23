# How Our Method Differs from the State of the Art

*A framing document for the paper: what is standard in auto-labeling / synthetic
training, where our approach diverges, and a concrete experiment plan to
**substantiate** (not just assert) that it improves on prior methods. Last
updated: 2026-08-17.*

---

## 1. The landscape (what we compare against)

| Prior approach | Core idea | Limitation we address |
|---|---|---|
| **Cut, Paste and Learn** (Dwibedi et al., 2017) | paste real object cutouts onto random backgrounds; label is known | flat 2D — no true 3D perspective, no consistent lighting/shadow |
| **Domain randomization** (Tobin et al., 2017) | randomize textures/lighting with *abstract* variety to force invariance | deliberately unrealistic; large sim-to-real gap for appearance |
| **Photoreal synthetic frameworks** (BlenderProc, Kubric, NVIDIA Omniverse/Isaac) | general-purpose photoreal synthetic data engines | heavyweight, general-purpose; not tuned to a single specific target or a lightweight demining/drone setting |
| **Manual annotation** | humans draw boxes | the bottleneck this whole field exists to remove |

## 2. What our method does differently

1. **Label is computed from scene geometry, never drawn.** Because we compose the
   scene, the box comes from projecting the target's mesh vertices — exact,
   consistent, and free. (Standard for synthetic, but we combine it with real
   appearance — see below.)

2. **Two complementary pipelines, then *combined*.** The novel empirical claim:
   - 3D render contributes **geometry** (true perspective, viewpoint, lighting,
     contact shadow) — and gives the *tightest* boxes on real photos.
   - Cut-paste contributes **real appearance** (true colour, texture, printed
     graphics) — and gives the *highest* detection reliability.
   - **Trained together, one detector beats either alone** (10/10 real photos, 0
     false positives, vs 9/10 for 3D-only). This "geometry + appearance" fusion is
     the differentiator to foreground.

3. **Single-target specialization by design.** Prior work chases *category*
   generalization ("mugs in general"). For demining, the target is *one specific
   object*; we deliberately trade generality for precision on that one target —
   and show the detector specializes to exactly it. Both routes (a scan for
   geometry, phone photos for appearance) supply that one target cheaply.

4. **An integrated, lightweight realism stack — all in Blender.** HDRI lighting
   *regimes* (5 named conditions), real terrain ground with contact shadow, a
   sensor model (aberration/blur/grain/exposure), occlusion, and negatives, in a
   single-file pipeline — not a general framework. Randomization is aimed at the
   **drone deployment envelope** (top-down elevation, altitude-driven scale range).

## 3. The claim to prove, stated precisely

> *A detector trained on our fully-synthetic, auto-labeled data (3D + cut-paste,
> combined) matches or beats detectors trained by prior synthetic methods on
> real-world test images of the target — with zero manual annotation.*

This is currently supported by a **detection-rate** result (10/10). To make a
*publishable* comparison we need per-box accuracy on a properly labeled real test
set. That is the experiment plan below.

## 4. Comparison experiment plan

**Controlled variable:** the training data source. **Held constant:** detector
(yolov8s), epochs/budget, image count, seed, and the **real test set**.

### 4a. Build a proper real test set (prerequisite)
- Collect **N ≥ 50** real photos of the target across varied backgrounds/lighting.
- **Hand-label** them once (the only manual labels in the whole study — used for
  *evaluation only*, never training). This unlocks real **mAP / IoU**, not just a
  yes/no detection count.

### 4b. Train-source arms (same detector, same budget, same test set)
| Arm | Training data | Represents |
|---|---|---|
| A | 3D render only | our geometry pipeline |
| B | cut-paste only | Dwibedi 2017 baseline |
| C | **combined (ours)** | our full method |
| D | abstract domain randomization | Tobin 2017 baseline |
| E *(upper bound)* | small real-labeled set | "if we had annotated real data" |

**Metrics per arm:** real-photo mAP@50, mAP@50-95, box IoU vs hand-drawn GT,
detection rate, false-positive rate.

### 4c. Ablations (which realism components matter)
Retrain arm C removing one component at a time and measure the real-photo mAP drop:
- − sensor model (aberration/blur/grain/exposure)
- − lighting regimes (single daytime look only)
- − negatives
- − occlusion clutter
- − real ground textures (flat colour instead)

The ranked mAP drops become the paper's "which environment modifications matter"
figure — and directly feed David's *environment-modifications* and
*experiment-variables* items.

### 4d. Scaling curve
Real-photo mAP vs training-set size (e.g. 100 / 250 / 500 / 1000 / 2000 images),
to show how much synthetic data is "enough."

## 5. Honest threats to validity (for the paper's discussion)
- **One target so far (a mug stand-in).** The EinScan makes multi-object
  validation feasible; repeat A–E on ≥ 2 more objects.
- **Detection rate ≠ localization quality.** Hence the hand-labeled real test set
  in 4a.
- **CPU budget** capped model size/epochs; a GPU run removes that confound.
- **Test-set size.** 10 photos demonstrates transfer; N ≥ 50 is needed for stable
  mAP.

## 6. One-paragraph "our contribution" (draft for the paper)
> We present a zero-annotation pipeline that trains a target-specific detector
> from two complementary automatic sources — a geometry-exact 3D renderer and a
> real-appearance cut-paste compositor — and show that **combining** them yields a
> detector that localizes a real object in real photographs more reliably and more
> tightly than either source alone, with no hand-drawn training labels. An
> integrated, lightweight Blender realism stack (photoreal lighting regimes, real
> ground, a sensor model, occlusion, and negatives) closes the sim-to-real gap for
> a drone-deployment setting, and ablations quantify each component's contribution.
