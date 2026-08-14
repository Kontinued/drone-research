"""
Generate a randomized, auto-labeled dataset from ONE 3D model.

Loads the model once, then for every frame randomizes the things we DON'T care
about -- camera angle around the object, distance, lighting, background color,
and the object's own spin -- and keeps constant the one thing we DO care about:
it's the target. A tight bounding box is computed for every frame from the
model's real surface points, so the label is never drawn by hand.

Everything runs inside ONE Blender process (the whole batch), which is what
makes it fast -- Blender's slow part is starting up, not rendering.

Run:
    blender -b -P generate_dataset.py -- models/mug.glb 200
    blender -b -P generate_dataset.py -- models/mug.glb 200 --class mug
    blender -b -P generate_dataset.py -- models/mug.glb 200 --engine workbench
    blender -b -P generate_dataset.py -- models/mug.glb 200 --samples 8

    --class NAME  names class 0 in data.yaml (defaults to the model filename)

Writes into ./dataset/ :
    images/  frame_00000.png ...   clean training images (NO box burned in)
    labels/  frame_00000.txt ...   YOLO label: class cx cy w h  (normalized 0-1)
"""

import bpy
import os
import sys
import math
import random
import time
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view


# --------------------------------------------------------------------------
# argument parsing (everything after a lone "--" is ours)
# --------------------------------------------------------------------------
def script_dir():
    for i, a in enumerate(sys.argv):
        if a == "-P" and i + 1 < len(sys.argv):
            return os.path.dirname(os.path.abspath(sys.argv[i + 1]))
    return os.getcwd()


argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if len(argv) < 1:
    raise SystemExit("usage: blender -b -P generate_dataset.py -- <model> [count] "
                     "[--engine eevee|workbench] [--samples N]")

MODEL = os.path.abspath(argv[0])
COUNT = int(argv[1]) if len(argv) > 1 and argv[1].isdigit() else 50
ENGINE = "eevee"
SAMPLES = 8
if "--engine" in argv:
    ENGINE = argv[argv.index("--engine") + 1].lower()
if "--samples" in argv:
    SAMPLES = int(argv[argv.index("--samples") + 1])
# debug: also render a clutter-free copy of each frame (same pose) so the box
# can be checked against the fully-visible target
DEBUGPAIRS = "--debugpairs" in argv
# human-readable name for class 0 (defaults to the model's filename)
CLASS_NAME = argv[argv.index("--class") + 1] if "--class" in argv else None

HERE = script_dir()
# each object gets its OWN folder so runs never clobber each other
OBJNAME = os.path.splitext(os.path.basename(MODEL))[0]
DS = os.path.join(HERE, "dataset", OBJNAME)
IMG_DIR = os.path.join(DS, "images")
LBL_DIR = os.path.join(DS, "labels")
os.makedirs(IMG_DIR, exist_ok=True)
os.makedirs(LBL_DIR, exist_ok=True)
# start clean so a rerun doesn't leave stale frames from a larger previous run
for _d in (IMG_DIR, LBL_DIR):
    for _fn in os.listdir(_d):
        if _fn.endswith((".png", ".txt")):
            os.remove(os.path.join(_d, _fn))
print("output:", DS)

# Write the YOLO dataset config that names the classes. The labels store only
# the class NUMBER (0); this file is what says "0 = <name>". Single-object
# detector -> one class.
if CLASS_NAME is None:
    CLASS_NAME = OBJNAME
with open(os.path.join(DS, "data.yaml"), "w") as f:
    f.write("# YOLO dataset config (Ultralytics format)\n")
    f.write("path: .\n")          # dataset root = this folder
    f.write("train: images\n")    # (split off a val set later as needed)
    f.write("val: images\n")
    f.write("nc: 1\n")
    f.write("names:\n  0: %s\n" % CLASS_NAME)
print("class 0 =", CLASS_NAME)

# deterministic so a rerun reproduces the same dataset
random.seed(0)

scene = bpy.context.scene
_res = int(argv[argv.index("--res") + 1]) if "--res" in argv else 640  # output width
scene.render.resolution_x = _res
scene.render.resolution_y = int(_res * 3 / 4)
scene.render.resolution_percentage = 100

# pick engine
if ENGINE.startswith("work"):
    scene.render.engine = "BLENDER_WORKBENCH"
else:
    for e in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            scene.render.engine = e
            break
        except TypeError:
            continue
    try:
        scene.eevee.taa_render_samples = SAMPLES
    except AttributeError:
        pass
print("engine:", scene.render.engine, "| samples:", SAMPLES, "| count:", COUNT)

# --------------------------------------------------------------------------
# load model + measure it
# --------------------------------------------------------------------------
if "Cube" in bpy.data.objects:
    bpy.data.objects.remove(bpy.data.objects["Cube"], do_unlink=True)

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
    raise SystemExit("no mesh in %s" % MODEL)

# a parent empty so we can spin the whole model as one unit each frame
pivot = bpy.data.objects.new("Pivot", None)
scene.collection.objects.link(pivot)
bpy.context.view_layer.update()
corners = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
lo = Vector((min(c[i] for c in corners) for i in range(3)))
hi = Vector((max(c[i] for c in corners) for i in range(3)))
center = (lo + hi) / 2.0
radius = max((c - center).length for c in corners)
pivot.location = center
for o in imported:
    if o.parent is None:
        o.parent = pivot
        o.matrix_parent_inverse = pivot.matrix_world.inverted()

# camera
cam = scene.camera
if cam is None:
    cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    scene.collection.objects.link(cam)
    scene.camera = cam

# --------------------------------------------------------------------------
# World = a real environment (HDRI). One HDRI is a 360-degree photo of a real
# place; Blender uses it as BOTH the background you see AND the light hitting
# the object. Swapping the HDRI each frame drops the object into a new real
# world, correctly lit -- no fake sun needed.
# --------------------------------------------------------------------------
HDRI_DIR = os.path.join(HERE, "hdris")
# HDRIs are organized by lighting type (hdris/day, hdris/night, ...). Each type
# loads into its own list so a lighting "regime" can pull the matching sky.
hdris_by_type = {}
for sub in sorted(os.listdir(HDRI_DIR)):
    d = os.path.join(HDRI_DIR, sub)
    if os.path.isdir(d):
        imgs = [bpy.data.images.load(os.path.join(d, f)) for f in sorted(os.listdir(d))
                if f.lower().endswith((".hdr", ".exr"))]
        if imgs:
            hdris_by_type[sub] = imgs
loose = [bpy.data.images.load(os.path.join(HDRI_DIR, f)) for f in sorted(os.listdir(HDRI_DIR))
         if f.lower().endswith((".hdr", ".exr"))]
if loose:
    hdris_by_type.setdefault("day", []).extend(loose)
if not hdris_by_type:
    raise SystemExit("no HDRIs found under %s/<type>/" % HDRI_DIR)
print("HDRIs by type: " + ", ".join("%s=%d" % (k, len(v)) for k, v in hdris_by_type.items()))

# Lighting regimes: each is a TYPE of light. Per frame we pick one and set the
# sky brightness, sun strength/colour, sun height, and exposure to match, so the
# dataset spans genuinely different lighting conditions (David's "different types").
#   sky=HDRI strength range, sun=sun-lamp energy, elev=sun height (deg from
#   horizon), col=sun colour (warm/cool), exp=exposure in stops (neg = darker)
REGIMES = [
    dict(name="day",      types=["day"],      sky=(1.0, 1.7),  sun=(5.0, 9.0), elev=(35, 70), col=(1.00, 0.97, 0.90), exp=(0.00, 0.35)),
    dict(name="overcast", types=["overcast"], sky=(0.8, 1.3),  sun=(0.0, 0.2), elev=(45, 85), col=(0.95, 0.98, 1.05), exp=(-0.05, 0.10)),
    dict(name="golden",   types=["sunset"],   sky=(0.5, 0.9),  sun=(3.5, 6.0), elev=(6, 18),  col=(1.00, 0.60, 0.30), exp=(0.00, 0.25)),
    dict(name="night",    types=["night"],    sky=(0.08, 0.3), sun=(0.0, 0.3), elev=(20, 60), col=(0.45, 0.60, 1.00), exp=(-1.20, -0.55)),
    dict(name="indoor",   types=["indoor"],   sky=(0.4, 0.85), sun=(1.0, 2.5), elev=(30, 70), col=(1.00, 0.82, 0.58), exp=(-0.20, 0.10)),
]
LIGHT_FORCE = argv[argv.index("--light") + 1] if "--light" in argv else None  # force one regime

world = scene.world or bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
nt = world.node_tree
nt.nodes.clear()
w_out = nt.nodes.new("ShaderNodeOutputWorld")
w_bg = nt.nodes.new("ShaderNodeBackground")
w_env = nt.nodes.new("ShaderNodeTexEnvironment")
w_map = nt.nodes.new("ShaderNodeMapping")
w_tc = nt.nodes.new("ShaderNodeTexCoord")
nt.links.new(w_tc.outputs["Generated"], w_map.inputs["Vector"])
nt.links.new(w_map.outputs["Vector"], w_env.inputs["Vector"])
nt.links.new(w_env.outputs["Color"], w_bg.inputs["Color"])
nt.links.new(w_bg.outputs["Background"], w_out.inputs["Surface"])

# --------------------------------------------------------------------------
# Ground plane so the object rests on a surface instead of floating, plus a
# sun so it casts a real contact shadow (the thing that visually "glues" an
# object to the ground). The ground gets a procedural earthy texture we
# recolor each frame -> dirt / sand / gravel variety, all inside Blender.
# --------------------------------------------------------------------------
bpy.ops.mesh.primitive_plane_add(size=radius * 40.0,
                                 location=(center.x, center.y, lo.z))
ground = bpy.context.active_object

# load the real ground textures: each is a color photo of terrain plus a
# matching normal map (which fakes the little bumps/relief of the surface).
GT_DIR = os.path.join(HERE, "ground_tex")
ground_sets = []
for f in sorted(os.listdir(GT_DIR)):
    if f.endswith("_diff.jpg"):
        slug = f[:-len("_diff.jpg")]
        diff = bpy.data.images.load(os.path.join(GT_DIR, f))
        npath = os.path.join(GT_DIR, slug + "_nor.jpg")
        nor = None
        if os.path.exists(npath):
            nor = bpy.data.images.load(npath)
            nor.colorspace_settings.name = "Non-Color"   # relief data, not color
        ground_sets.append((diff, nor))
if not ground_sets:
    raise SystemExit("no ground textures in %s" % GT_DIR)
print("loaded %d ground textures" % len(ground_sets))

gmat = bpy.data.materials.new("Ground")
gmat.use_nodes = True
ground.data.materials.append(gmat)
gnt = gmat.node_tree
g_bsdf = gnt.nodes.get("Principled BSDF")
g_bsdf.inputs["Roughness"].default_value = 1.0        # matte dirt, not shiny
g_tc = gnt.nodes.new("ShaderNodeTexCoord")
g_map = gnt.nodes.new("ShaderNodeMapping")             # tiles / rotates the photo
g_col = gnt.nodes.new("ShaderNodeTexImage")            # the ground color photo
g_nor = gnt.nodes.new("ShaderNodeTexImage")            # its normal map
g_norm = gnt.nodes.new("ShaderNodeNormalMap")
g_col.image, g_nor.image = ground_sets[0]
gnt.links.new(g_tc.outputs["Generated"], g_map.inputs["Vector"])
gnt.links.new(g_map.outputs["Vector"], g_col.inputs["Vector"])
gnt.links.new(g_map.outputs["Vector"], g_nor.inputs["Vector"])
gnt.links.new(g_col.outputs["Color"], g_bsdf.inputs["Base Color"])
gnt.links.new(g_nor.outputs["Color"], g_norm.inputs["Color"])
gnt.links.new(g_norm.outputs["Normal"], g_bsdf.inputs["Normal"])

sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
scene.collection.objects.link(sun)

# --------------------------------------------------------------------------
# Sensor realism: a real camera photo has slight blur, color fringing at edges
# (chromatic aberration), film grain, and small exposure/contrast shifts. A
# clean CGI render has none of that, and that "too perfect" look is a big part
# of why models trained on synthetic data stumble on real photos. We add these
# back with Blender's compositor (post-processing applied to each render).
# --------------------------------------------------------------------------
# Blender 5.2 moved the compositor to a node-group on the scene
# (scene.compositing_node_group). The group's "Image" output becomes the final
# rendered frame. Node types also changed (no Composite/Texture/MixRGB nodes).
scene.use_nodes = True
scene.render.use_compositing = True
cnt = bpy.data.node_groups.new("Comp", "CompositorNodeTree")
scene.compositing_node_group = cnt
cnt.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")

# film grain: a set of pre-made noise images we overlay, one picked per frame
GRAIN_DIR = os.path.join(HERE, "grain")
grain_imgs = [bpy.data.images.load(os.path.join(GRAIN_DIR, f))
              for f in sorted(os.listdir(GRAIN_DIR)) if f.endswith(".png")]

c_rl = cnt.nodes.new("CompositorNodeRLayers")
c_lens = cnt.nodes.new("CompositorNodeLensdist")      # chromatic aberration
c_blur = cnt.nodes.new("CompositorNodeBlur")          # slight softness
c_img = cnt.nodes.new("CompositorNodeImage")          # film grain source image
c_mix = cnt.nodes.new("ShaderNodeMix")                # overlay grain on render
c_mix.data_type = "RGBA"
c_mix.blend_type = "OVERLAY"
c_bc = cnt.nodes.new("CompositorNodeBrightContrast")  # small contrast jitter
c_exp = cnt.nodes.new("CompositorNodeExposure")       # per-regime exposure (stops)
c_out = cnt.nodes.new("NodeGroupOutput")
if grain_imgs:
    c_img.image = grain_imgs[0]
cnt.links.new(c_rl.outputs["Image"], c_lens.inputs["Image"])
cnt.links.new(c_lens.outputs["Image"], c_blur.inputs["Image"])
cnt.links.new(c_blur.outputs["Image"], c_mix.inputs[6])   # A (RGBA) = the render
cnt.links.new(c_img.outputs["Image"], c_mix.inputs[7])    # B (RGBA) = grain
cnt.links.new(c_mix.outputs[2], c_bc.inputs["Image"])     # Result (RGBA)
cnt.links.new(c_bc.outputs["Image"], c_exp.inputs["Image"])
cnt.links.new(c_exp.outputs["Image"], c_out.inputs["Image"])

# --------------------------------------------------------------------------
# Occlusion clutter: a pool of rock-ish objects we scatter on the ground around
# the target so it's sometimes partly hidden (real targets aren't always fully
# in view). These are NEVER in `meshes`, so they never affect the label -- the
# box always covers the whole target, occluded or not (standard for detection).
# --------------------------------------------------------------------------
rock_mat = bpy.data.materials.new("Rock")
rock_mat.use_nodes = True
rock_bsdf = rock_mat.node_tree.nodes.get("Principled BSDF")
rock_bsdf.inputs["Roughness"].default_value = 1.0

clutter = []
for k in range(6):
    if k % 2 == 0:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0)
    else:
        bpy.ops.mesh.primitive_cube_add(size=1.0)
    o = bpy.context.active_object
    o.data.materials.append(rock_mat)
    o.hide_render = True
    clutter.append(o)

NEG_PROB = 0.15      # fraction of frames that are negatives (no target at all)


def yolo_bbox(objs, camera, scn):
    xs, ys = [], []
    for obj in objs:
        mw = obj.matrix_world
        for v in obj.data.vertices:
            co = world_to_camera_view(scn, camera, mw @ v.co)
            if co.z <= 0:
                continue
            xs.append(co.x)
            ys.append(1.0 - co.y)
    if not xs:
        return None
    left, right = max(0.0, min(xs)), min(1.0, max(xs))
    top, bottom = max(0.0, min(ys)), min(1.0, max(ys))
    w, h = right - left, bottom - top
    if w <= 0 or h <= 0:
        return None
    return (left + w / 2.0, top + h / 2.0, w, h)


# --------------------------------------------------------------------------
# the render loop
# --------------------------------------------------------------------------
made = 0
t0 = time.time()
for i in range(COUNT):
    # --- randomize the things we don't care about ---
    az = random.uniform(0.0, 2 * math.pi)          # around the object
    el = math.radians(random.uniform(15.0, 75.0))  # height of camera (drone-ish, looking down)
    # how far the camera sits -> how big the object looks. A wide range means
    # the object is sometimes close and fills the frame, but often far and
    # small with lots of ground around it -- the drone-at-altitude look.
    dist = radius * random.uniform(2.5, 28.0)
    cam.location = center + Vector((
        math.cos(el) * math.cos(az),
        math.cos(el) * math.sin(az),
        math.sin(el),
    )) * dist
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()

    pivot.rotation_euler = (0.0, 0.0, random.uniform(0.0, 2 * math.pi))  # spin object

    # pick a lighting regime (day / overcast / golden / night / indoor) and a
    # matching sky, spun to a random heading, at the regime's brightness
    reg = next((r for r in REGIMES if r["name"] == LIGHT_FORCE), None) or random.choice(REGIMES)
    pool = [im for t in reg["types"] for im in hdris_by_type.get(t, [])] \
        or [im for v in hdris_by_type.values() for im in v]
    w_env.image = random.choice(pool)
    w_map.inputs["Rotation"].default_value[2] = random.uniform(0, 2 * math.pi)
    w_bg.inputs["Strength"].default_value = random.uniform(*reg["sky"])

    # random real ground: pick a terrain photo, tile it, spin it
    diff, nor = random.choice(ground_sets)
    g_col.image = diff
    if nor:
        g_nor.image = nor
    s = random.uniform(18.0, 45.0)                 # how many times it tiles across
    g_map.inputs["Scale"].default_value = (s, s, s)
    g_map.inputs["Rotation"].default_value[2] = random.uniform(0, 2 * math.pi)

    # sun tuned to the regime: strength, warmth, and height above the horizon
    el_deg = random.uniform(*reg["elev"])
    sun.rotation_euler = (math.radians(90 - el_deg), 0.0, random.uniform(0, 2 * math.pi))
    sun.data.energy = random.uniform(*reg["sun"])
    sun.data.color = reg["col"]

    # random sensor look for this frame
    c_lens.inputs["Dispersion"].default_value = random.uniform(0.0, 0.025)
    _bs = random.choice([0.0, 1.0, 2.0, 3.0])          # blur radius in pixels
    c_blur.inputs["Size"].default_value = (_bs, _bs)
    if grain_imgs:
        c_img.image = random.choice(grain_imgs)
    c_mix.inputs[0].default_value = random.uniform(0.04, 0.14)          # grain amount
    c_bc.inputs["Bright"].default_value = random.uniform(-0.03, 0.03)
    c_bc.inputs["Contrast"].default_value = random.uniform(-0.04, 0.10)
    c_exp.inputs["Exposure"].default_value = random.uniform(*reg["exp"])   # per-regime stops

    # negative frame? if so, hide the target entirely (image = ground + rocks,
    # label = empty). Otherwise the target is shown.
    negative = random.random() < NEG_PROB
    for o in meshes:
        o.hide_render = negative

    # scatter some clutter (used both for occlusion and to populate negatives)
    g = random.uniform(0.15, 0.5)
    rock_bsdf.inputs["Base Color"].default_value = (
        g * random.uniform(0.9, 1.2), g * random.uniform(0.8, 1.1),
        g * random.uniform(0.7, 1.0), 1.0)
    for o in clutter:
        if random.random() < 0.5:
            o.hide_render = False
            ang = random.uniform(0, 2 * math.pi)
            rr = random.uniform(0.3, 1.4) * radius
            o.location = (center.x + math.cos(ang) * rr,
                          center.y + math.sin(ang) * rr,
                          lo.z + random.uniform(0.0, 0.4 * radius))
            sc = random.uniform(0.15, 0.6) * radius
            o.scale = (sc, sc, sc)
            o.rotation_euler = (random.uniform(0, math.pi),
                                random.uniform(0, math.pi),
                                random.uniform(0, math.pi))
        else:
            o.hide_render = True

    bpy.context.view_layer.update()

    name = "frame_%05d" % i
    scene.render.filepath = os.path.join(IMG_DIR, name + ".png")
    if negative:
        bpy.ops.render.render(write_still=True)
        open(os.path.join(LBL_DIR, name + ".txt"), "w").close()   # empty = negative
        made += 1
    else:
        box = yolo_bbox(meshes, cam, scene)
        if box is None:
            continue                                # target not visible; skip
        bpy.ops.render.render(write_still=True)
        with open(os.path.join(LBL_DIR, name + ".txt"), "w") as f:
            f.write("0 %.6f %.6f %.6f %.6f\n" % box)
        made += 1

        if DEBUGPAIRS:                              # same pose, clutter hidden
            for o in clutter:
                o.hide_render = True
            scene.render.filepath = os.path.join(IMG_DIR, name + "_noocc.png")
            bpy.ops.render.render(write_still=True)
            with open(os.path.join(LBL_DIR, name + "_noocc.txt"), "w") as f:
                f.write("0 %.6f %.6f %.6f %.6f\n" % box)
            scene.render.filepath = os.path.join(IMG_DIR, name + ".png")

    if made % 10 == 0:
        rate = made / (time.time() - t0)
        print("  %d/%d  (%.1f img/s)" % (made, COUNT, rate))

dt = time.time() - t0
print("\nDONE: %d images in %.1fs  ->  %.2f s/img,  %.1f img/min"
      % (made, dt, dt / max(1, made), 60.0 * made / dt))
print("images:", IMG_DIR)
print("labels:", LBL_DIR)
