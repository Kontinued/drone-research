"""
Load ANY 3D model file, frame it, and compute its bounding box label.

This is the object-agnostic version of render_one.py. Nothing here knows or
cares what the object is -- it loads whatever file you point it at, reads that
mesh's own corners, and computes the box. Cube, mug, chair, or the real scanned
target later: same code, just a different file path.

Run:
    blender -b -P render_model.py -- models/mug.glb
    blender -b -P render_model.py -- models/chair.glb

(everything after the -- is passed to this script, not to Blender)

Writes into ./out/ :
    <name>.png   the rendered image
    <name>.txt   YOLO label: class cx cy w h  (normalized 0-1)
"""

import bpy
import os
import sys
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view


def script_dir():
    for i, a in enumerate(sys.argv):
        if a == "-P" and i + 1 < len(sys.argv):
            return os.path.dirname(os.path.abspath(sys.argv[i + 1]))
    return os.getcwd()


def model_path_from_argv():
    # everything after a lone "--" is ours
    if "--" in sys.argv:
        extras = sys.argv[sys.argv.index("--") + 1:]
        if extras:
            return os.path.abspath(extras[0])
    raise SystemExit("usage: blender -b -P render_model.py -- <model file>")


HERE = script_dir()
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

MODEL = model_path_from_argv()
NAME = os.path.splitext(os.path.basename(MODEL))[0]
scene = bpy.context.scene

# ---------------------------------------------------------------------------
# Scene setup
# ---------------------------------------------------------------------------
scene.render.resolution_x = 640
scene.render.resolution_y = 480
scene.render.resolution_percentage = 100

for engine in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "BLENDER_WORKBENCH"):
    try:
        scene.render.engine = engine
        break
    except TypeError:
        continue
print("render engine:", scene.render.engine)

# Start clean: remove the default startup cube so only our model is in frame.
if "Cube" in bpy.data.objects:
    bpy.data.objects.remove(bpy.data.objects["Cube"], do_unlink=True)

# ---------------------------------------------------------------------------
# Load the model. Blender picks the importer by extension.
# ---------------------------------------------------------------------------
before = set(bpy.data.objects)
ext = os.path.splitext(MODEL)[1].lower()
if ext in (".glb", ".gltf"):
    bpy.ops.import_scene.gltf(filepath=MODEL)
elif ext == ".obj":
    bpy.ops.wm.obj_import(filepath=MODEL)
elif ext == ".fbx":
    bpy.ops.import_scene.fbx(filepath=MODEL)
else:
    raise SystemExit("unsupported format: %s" % ext)

imported = list(set(bpy.data.objects) - before)
meshes = [o for o in imported if o.type == "MESH"]
if not meshes:
    raise SystemExit("no mesh found in %s" % MODEL)
print("imported %d objects (%d meshes)" % (len(imported), len(meshes)))

bpy.context.view_layer.update()

# ---------------------------------------------------------------------------
# Frame the object: instead of moving the model, we move the CAMERA to look at
# it from a fixed angle, at a distance that fits it in view. This leaves the
# model completely untouched -- important, because touching an imported
# hierarchy is where things silently break.
# ---------------------------------------------------------------------------
corners = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
lo = Vector((min(c[i] for c in corners) for i in range(3)))
hi = Vector((max(c[i] for c in corners) for i in range(3)))
center = (lo + hi) / 2.0
radius = max((c - center).length for c in corners)  # bounding-sphere radius

camera = scene.camera
if camera is None:
    cam_data = bpy.data.cameras.new("Camera")
    camera = bpy.data.objects.new("Camera", cam_data)
    scene.collection.objects.link(camera)
    scene.camera = camera

# fixed viewing direction (slightly above, off to the side) and a distance with
# padding so the whole object stays inside the frame
view_dir = Vector((1.0, -1.0, 0.6)).normalized()
camera.location = center + view_dir * (radius * 3.0)
# aim the camera at the object's center
look = center - camera.location
camera.rotation_euler = look.to_track_quat("-Z", "Y").to_euler()

# make sure something lights the scene (box math doesn't need it, but a black
# render is useless for eyeballing)
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
sun.data.energy = 3.0
scene.collection.objects.link(sun)

bpy.context.view_layer.update()


# ---------------------------------------------------------------------------
# The labeling math.
#
# IMPORTANT: we project the object's ACTUAL mesh vertices, not the 8 corners of
# its bounding box. The 8-corner trick is only tight for box-shaped objects --
# for a cylinder (mug) or any curved shape, those corners sit in empty space
# beyond the silhouette and the box puffs out with margin. Projecting the real
# surface points gives a box that hugs any shape.
# ---------------------------------------------------------------------------
def yolo_bbox(objs, cam, scn):
    xs, ys = [], []
    for obj in objs:
        mw = obj.matrix_world
        for v in obj.data.vertices:             # every real surface point
            world = mw @ v.co
            co = world_to_camera_view(scn, cam, world)
            if co.z <= 0:                       # behind the camera
                continue
            xs.append(co.x)
            ys.append(1.0 - co.y)               # flip Y -> top-left origin
    if not xs:
        return None
    left, right = max(0.0, min(xs)), min(1.0, max(xs))
    top, bottom = max(0.0, min(ys)), min(1.0, max(ys))
    w, h = right - left, bottom - top
    if w <= 0 or h <= 0:
        return None
    return (left + w / 2.0, top + h / 2.0, w, h)


box = yolo_bbox(meshes, camera, scene)
if box is None:
    raise SystemExit("ERROR: model not visible from camera")

# ---------------------------------------------------------------------------
# Render + write label
# ---------------------------------------------------------------------------
scene.render.filepath = os.path.join(OUT, NAME + ".png")
bpy.ops.render.render(write_still=True)

with open(os.path.join(OUT, NAME + ".txt"), "w") as f:
    f.write("0 %.6f %.6f %.6f %.6f\n" % box)

print("label: 0 %.6f %.6f %.6f %.6f" % box)
print("wrote:", os.path.join(OUT, NAME + ".png"))
print("wrote:", os.path.join(OUT, NAME + ".txt"))
