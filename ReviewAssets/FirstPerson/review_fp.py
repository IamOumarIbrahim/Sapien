# Player's-eye review of the built clips: blender -b out/FPArms.blend --python review_fp.py -- Clip:seconds ...
import bpy, sys, os, math
out = os.path.dirname(bpy.data.filepath); sc = bpy.context.scene
rig = bpy.data.objects["SKEL_Man_T1"]
shots = [(a.split(":")[0], float(a.split(":")[1])) for a in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else []
if not shots:
    items = "FlintSpear BoneSpear FlintArrow SelfBow Sling Stone FlintKnife HandAxe Chopper Club Torch Stick Flint Berries Hands".split()
    shots = [(n + "_Idle", 0) for n in items] + [("FlintSpear_Attack", .3), ("FlintSpear_Heavy", .5), ("FlintKnife_Attack", .25),
        ("HandAxe_Attack", .22), ("HandAxe_Attack", .34), ("Chopper_Attack", .34), ("Club_Heavy", .45), ("Club_Heavy", .62),
        ("SelfBow_Attack", .9), ("Stone_Attack", .24), ("Hands_Attack", .32), ("Knap", .59), ("Knap", .71), ("Bind", 1.2),
        ("Butcher_Cut", 1.8), ("Butcher_Skin", 1.9), ("Butcher_Gut", 2.3)]
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0, -.125, float(os.environ.get("CZ", "1.665"))); cam.data.angle = math.radians(float(os.environ.get("FOV", "80"))); cam.data.clip_start = .05
sc.render.engine = 'BLENDER_WORKBENCH'; sh = sc.display.shading; sh.light = 'STUDIO'; sh.color_type = 'TEXTURE'; sh.show_cavity = True
sc.render.resolution_x, sc.render.resolution_y = 480, 270
files = []
for name, at in shots:
    a = bpy.data.actions["A_FP_" + name]; rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
    sc.frame_set(1 + int(at * 60))
    pitch = 38 if name.startswith("Butcher") else 10 if name in ("Knap", "Bind") else 0
    cam.rotation_euler = (math.radians(90 - pitch), 0, math.pi)
    sc.render.filepath = f"{out}/r_{name}_{int(at * 100):03d}.png"; bpy.ops.render.render(write_still=True); files.append(sc.render.filepath)
open(out + "/shots.txt", "w").write("\n".join(files))
