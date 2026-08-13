# Renderer / Synthetic-Data Engine Options — Brainstorm

*For: choosing how we render synthetic training data going forward.*
*Context: we currently use **Blender 5.2 + EEVEE** with a custom auto-labeling
script. This surveys alternatives David asked us to consider.*

## What we're optimizing for

| Axis | Why it matters here |
|---|---|
| **Photorealism** (esp. lighting) | The sim-to-real gap is the whole game; David flagged lighting as hard. |
| **Auto-labeling** | The mandate is *no manual annotation* — the tool must emit boxes/masks. |
| **Hardware needs** | We currently have **no GPU** (CPU-only). Some tools require RTX GPUs. |
| **Maturity / maintenance** | Don't build on an abandoned tool. |
| **Fit / migration cost** | We already have working Blender knowledge and code. |

---

## The options

### 0. Blender **Cycles** (an engine swap, not a new tool) — *quickest win*
Cycles is Blender's **path-traced** renderer (vs EEVEE's faster rasterizer).
Physically accurate light bounces, soft shadows, reflections, and refraction.
- **Pros:** Directly attacks the lighting realism problem. **One-line change** in
  our existing pipeline (`scene.render.engine = "CYCLES"`). All our auto-labeling,
  HDRIs, ground, occlusion, and lighting regimes carry over unchanged.
- **Cons:** Much slower on CPU (path tracing is heavy); really wants a GPU.
- **Fit:** ⭐ Highest bang-for-buck. Use it for a realistic subset / the final
  dataset even if we keep EEVEE for fast iteration.

### 1. **BlenderProc** (DLR) — *natural evolution of what we built*
An open-source Python framework **built on Blender**, purpose-made for synthetic
training data. Physics engine (objects fall/settle naturally), domain
randomization, and **built-in annotations** in standard formats (COCO, BOP).
Actively used in 2026 research; scales to ~50k-image datasets.
- **Pros:** It's the "productized" version of our custom scripts — our Blender
  knowledge transfers directly. Handles labels, physics-based placement, and
  many annotation types (boxes, masks, depth, pose) out of the box. PBR via Cycles.
- **Cons:** A framework to learn/adopt; less bespoke control than our own script.
- **Fit:** ⭐ Strong medium-term target if we want a maintained, standardized
  pipeline instead of hand-rolled scripts.

### 2. **Kubric** (Google Research) — *scale + video + physics*
Open-source, **Blender + PyBullet**, actively maintained (2026). Photorealistic
scenes with rich annotations (segmentation, depth, optical flow) and it's built
to **scale across thousands of machines**.
- **Pros:** Excellent for large-scale generation and video/motion (a drone flies —
  temporal data could matter later). Rich ground truth. Still Blender-based.
- **Cons:** Heavier setup (Docker/PyBullet); oriented to big distributed jobs;
  overkill for a first single-object detector.
- **Fit:** Consider if we scale to large or video datasets with real compute.

### 3. **NVIDIA Omniverse Replicator / Isaac Sim** — *max realism, heavy hardware*
NVIDIA's physically-accurate synthetic-data + robotics-sim stack (USD, RTX ray
tracing, PhysX). Generates ground truth that's hard to label by hand — occlusion,
depth, velocity, and **adverse weather** — and simulates sensors accurately.
- **Pros:** Top-tier realism and sensor/physics fidelity; ideal ground truth;
  strong fit for a *drone-perception* program specifically (weather, sensors).
- **Cons:** **Requires NVIDIA RTX GPUs** (16 GB+ VRAM for complex scenes) — we
  have none right now. Steep learning curve; USD-centric.
- **Fit:** The "if the lab invests in RTX hardware and wants a serious drone-sim
  program" option. Powerful but a big jump in cost/complexity.

### 4. **Unity Perception** — *not recommended (discontinued)*
Unity's synthetic-data toolkit. **Officially discontinued by Unity** (community
support only now). Capable historically, but building on an abandoned tool is a
risk. Skip unless a Unity workflow already exists.

### 5. **Unreal Engine + UnrealCV / NDDS** — *high realism, game-engine route*
Photoreal game engine with plugins for synthetic data. Great visuals, but a
heavyweight game-dev workflow, GPU-hungry, and a larger departure from our stack.
Lower priority for us.

### 6. **Emerging: generative / diffusion augmentation** — *watch this*
2026 work combines 3D renders with **diffusion models** to add realism/variety
(e.g., BlendFusion). Promising as a *complement* — render geometry (for exact
labels) then use a generative model to make it photoreal. Not a primary tool yet,
but worth tracking.

---

## Side-by-side

| Tool | Realism | Auto-labels | Needs GPU | Maintained | Migration cost |
|---|---|---|---|---|---|
| **Cycles** (Blender) | High | (our script) | CPU ok / GPU better | ✅ | **~zero** |
| **BlenderProc** | High (Cycles) | ✅ built-in | CPU ok / GPU better | ✅ | Low–medium |
| **Kubric** | High | ✅ rich | GPU preferred | ✅ | Medium |
| **Omniverse/Isaac** | **Highest** | ✅ rich | **RTX required** | ✅ | High |
| Unity Perception | High | ✅ | GPU | ❌ discontinued | — |
| Unreal + UnrealCV | High | ✅ | GPU | ~ | High |

---

## Recommendation

1. **Now (free, one line): switch to Cycles for realism.** It directly improves
   lighting/shadow fidelity — David's concern — with zero pipeline change. Keep
   EEVEE for fast dev iteration; render the final dataset in Cycles.
2. **Next: evaluate BlenderProc.** It's the maintained, standardized version of
   what we hand-built, still Blender-based (our knowledge carries over), with
   physics and built-in annotations. Natural home if this project grows.
3. **If the lab gets RTX GPUs and wants a serious drone-sim program:** invest in
   **Omniverse/Isaac Sim** for top realism, sensor/weather simulation, and rich
   ground truth — the best long-term fit for drone perception, at real cost.
4. **Avoid Unity Perception** (discontinued). **Track** diffusion-based
   augmentation as a future realism booster.

**Bottom line:** we don't need to leave Blender to get a big realism jump —
**Cycles first**, **BlenderProc** if we want a maintained framework, and
**Omniverse** only if hardware and program scope justify it.

---

### Sources
- BlenderProc — https://github.com/DLR-RM/BlenderProc ; HF tutorial: https://huggingface.co/learn/computer-vision-course/en/unit10/blenderProc
- Kubric — https://github.com/google-research/kubric (paper: https://arxiv.org/abs/2203.03570)
- Omniverse Replicator — https://docs.omniverse.nvidia.com/extensions/latest/ext_replicator.html ; Isaac Sim: https://developer.nvidia.com/isaac/sim ; requirements: https://docs.isaacsim.omniverse.nvidia.com/latest/installation/requirements.html
- Unity Perception (discontinued) — https://github.com/Unity-Technologies/com.unity.perception
