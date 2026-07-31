"""
Benchmark render speed so we pick settings from data, not guesses.

Key thing being measured: the FIRST frame in a process is slow (shader
compilation, engine warm-up); later frames are much faster. That gap is why
a batch should render many frames inside ONE Blender process rather than
relaunching Blender per image.

Run:
    blender -b -P benchmark.py
"""

import bpy
import time
import os
import sys

scene = bpy.context.scene
scene.render.resolution_percentage = 100

# Render to a temp path we overwrite; we only care about timing here.
OUTDIR = os.path.join(os.path.dirname(os.path.abspath(sys.argv[sys.argv.index("-P") + 1])), "bench_out")
os.makedirs(OUTDIR, exist_ok=True)
scene.render.filepath = os.path.join(OUTDIR, "bench.png")

target = bpy.data.objects.get("Cube")

FRAMES = 5

def time_config(label, engine, res, samples=None):
    try:
        scene.render.engine = engine
    except TypeError:
        print("%-38s ENGINE NOT AVAILABLE" % label)
        return
    scene.render.resolution_x, scene.render.resolution_y = res

    # EEVEE sample count (fewer samples = faster, slightly noisier)
    if samples is not None:
        try:
            scene.eevee.taa_render_samples = samples
        except AttributeError:
            pass

    times = []
    for i in range(FRAMES):
        # nudge the object so nothing is trivially cached between frames
        if target:
            target.rotation_euler[2] += 0.1
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        times.append(time.time() - t0)

    first = times[0]
    rest = sum(times[1:]) / max(1, len(times) - 1)
    print("%-38s first %6.2fs   then %6.2fs/frame   -> %5.0f img/min"
          % (label, first, rest, 60.0 / rest if rest > 0 else 0))


print("\n=== render speed benchmark (%d frames each) ===" % FRAMES)
time_config("EEVEE  640x480  64 samples",  "BLENDER_EEVEE", (640, 480), 64)
time_config("EEVEE  640x480  16 samples",  "BLENDER_EEVEE", (640, 480), 16)
time_config("EEVEE  640x480   8 samples",  "BLENDER_EEVEE", (640, 480), 8)
time_config("WORKBENCH 640x480",           "BLENDER_WORKBENCH",  (640, 480))
time_config("WORKBENCH 320x240",           "BLENDER_WORKBENCH",  (320, 240))
print("\nNote: 'first' includes one-time warm-up. 'then' is the steady-state rate")
print("you actually get when batching inside a single Blender process.")
