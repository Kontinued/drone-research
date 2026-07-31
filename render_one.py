"""
Blender step 1: render ONE object and compute ONE bounding box.

Deliberately minimal -- no randomization yet. The goal is to prove the 3D
labeling math is correct before scaling anything up.

Run:
    blender -b -P render_one.py

(-b = background/headless, -P = run this python script)

Writes into ./out/ :
    render.png   the rendered image
    render.txt   YOLO label: class cx cy w h  (normalized 0-1)
"""

import bpy
import os
import sys
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view

# Blender doesn't set __file__ reliably when run with -P in all versions,
# so resolve the script directory from argv.
def script_dir():
    for i, a in enumerate(sys.argv):
        if a == "-P" and i + 1 < len(sys.argv):
            return os.path.dirname(os.path.abspath(sys.argv[i + 1]))
    return os.getcwd()

HERE = script_dir()
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

scene = bpy.context.scene

# ---------------------------------------------------------------------------
# Scene setup
# ---------------------------------------------------------------------------
scene.render.resolution_x = 640
scene.render.resolution_y = 480
scene.render.resolution_percentage = 100

# Use EEVEE for speed. The enum name changed across Blender versions, so try
# the known names and keep whichever is accepted.
for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "BLENDER_WORKBENCH"):
    try:
        scene.render.engine = engine
        break
    except TypeError:
        continue
print("render engine:", scene.render.engine)

# The default startup scene has a Cube, a Camera and a Light. Use the cube as
# our stand-in target -- this is where a real .obj/.fbx model gets loaded later.
target = bpy.data.objects.get("Cube")
if target is None:
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 0))
    target = bpy.context.active_object

camera = scene.camera
if camera is None:
    raise RuntimeError("No camera in scene")

# ---------------------------------------------------------------------------
# The labeling math (this is the part being validated)
# ---------------------------------------------------------------------------
def yolo_bbox(obj, cam, scn):
    """Project the object's 8 3D bounding-box corners into the image and take
    their extent. Same 'we placed it, so we know where it is' idea as the 2D
    pipeline, one dimension up.

    world_to_camera_view returns normalized coords with the ORIGIN AT BOTTOM-LEFT
    and y pointing UP. YOLO wants origin at TOP-LEFT with y pointing DOWN, hence
    the (1 - y) flip below. This convention mismatch is the single most common
    source of silently-wrong labels.
    """
    xs, ys = [], []
    for corner in obj.bound_box:                      # 8 corners, object-local space
        world = obj.matrix_world @ Vector(corner)     # local -> world
        co = world_to_camera_view(scn, cam, world)    # world -> normalized image
        if co.z <= 0:                                 # corner is behind the camera
            continue
        xs.append(co.x)
        ys.append(1.0 - co.y)                         # flip Y to top-left origin

    if not xs:
        return None

    left, right = max(0.0, min(xs)), min(1.0, max(xs))
    top, bottom = max(0.0, min(ys)), min(1.0, max(ys))
    w, h = right - left, bottom - top
    if w <= 0 or h <= 0:                              # fully out of frame
        return None
    return (left + w / 2.0, top + h / 2.0, w, h)


# Make sure object/camera matrices are up to date before we read them.
bpy.context.view_layer.update()

box = yolo_bbox(target, camera, scene)
if box is None:
    print("ERROR: target not visible from camera")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Render + write label
# ---------------------------------------------------------------------------
scene.render.filepath = os.path.join(OUT, "render.png")
bpy.ops.render.render(write_still=True)

with open(os.path.join(OUT, "render.txt"), "w") as f:
    f.write("0 %.6f %.6f %.6f %.6f\n" % box)

print("label: 0 %.6f %.6f %.6f %.6f" % box)
print("wrote:", os.path.join(OUT, "render.png"))
print("wrote:", os.path.join(OUT, "render.txt"))
