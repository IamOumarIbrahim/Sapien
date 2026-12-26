import bpy, bmesh, os, math
from mathutils import Vector as V, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "FPConsume.blend"))
sc = bpy.context.scene; rig = bpy.data.objects["SKEL_Man_T1"]
meshes = [bpy.data.objects[n] for n in ("SK_Temperate_Man_A_Body", "SK_Temperate_Man_A_Attire", "FoodMeat", "CupWater")]
EYE = V((0, -.125, 1.665))
cam = bpy.data.objects.new("fp", bpy.data.cameras.new("fp")); sc.collection.objects.link(cam); sc.camera = cam
cam.location = EYE; cam.rotation_euler = (math.radians(90 - 8), 0, math.pi); cam.data.angle = math.radians(80); cam.data.clip_start = .03
sc.render.resolution_x, sc.render.resolution_y = 640, 360
sc.world = bpy.data.worlds.new("w"); sc.world.use_nodes = True
bg = sc.world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.35, .42, .5, 1); bg.inputs[1].default_value = .8
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", 'SUN')); sc.collection.objects.link(sun)
sun.data.energy = 3.5; sun.rotation_euler = (math.radians(-40), math.radians(-25), 0)
def bones_mesh(solid):
    bm = bmesh.new()
    for pb in rig.pose.bones:
        if not pb.name.startswith(("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky", "prop_")): continue
        a, b = rig.matrix_world @ pb.head, rig.matrix_world @ pb.tail
        kids = [c for c in pb.children]
        if pb.name.startswith(("upperarm", "lowerarm")): b = kids[0].head
        d = b - a; L = d.length
        r = min(L * .14, .022) if solid else .0016
        M = d.to_track_quat('Z', 'Y').to_matrix()
        ring = [bm.verts.new(a + d * .15 + M @ V((r * math.cos(k * math.pi / 2), r * math.sin(k * math.pi / 2), 0))) for k in range(4)]
        v0, v1 = bm.verts.new(a), bm.verts.new(b)
        for k in range(4):
            bm.faces.new((v0, ring[(k + 1) % 4], ring[k])); bm.faces.new((v1, ring[k], ring[(k + 1) % 4]))
    me = bpy.data.meshes.new("b"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("bones", me); sc.collection.objects.link(o); return o
TIMES = {"eat": (0.75, 1.75, 2.15, 4.15), "drink": (1.25, 1.65, 2.55, 3.25)}
for act, times in TIMES.items():
    a = bpy.data.actions["A_FP_" + act.title()]; rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
    for i, t in enumerate(times):
        sc.frame_set(int(t * 60) + 1)
        for stage in ("1lines", "2skeleton", "3silhouette", "4clay", "5pbr"):
            bones = bones_mesh(stage == "2skeleton") if stage in ("1lines", "2skeleton") else None
            for m in meshes: m.hide_render = bones is not None
            if stage == "5pbr":
                sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.device = 'CPU'; sc.cycles.samples = 32
            else:
                sc.render.engine = 'BLENDER_WORKBENCH'; sh = sc.display.shading
                sh.light = 'FLAT' if stage in ("1lines", "3silhouette") else 'STUDIO'
                sh.color_type = 'SINGLE'
                sh.single_color = {"1lines": (.9, .9, .9), "3silhouette": (0, 0, 0)}.get(stage, (.6, .57, .53))
                sc.display.shading.show_cavity = stage == "4clay"
            sc.render.film_transparent = False
            if stage == "3silhouette": bg.inputs[0].default_value = (1, 1, 1, 1); sc.world.color = (.8, .8, .8)
            else: bg.inputs[0].default_value = (.35, .42, .5, 1); sc.world.color = (.05, .05, .06)
            sc.view_settings.view_transform = 'AgX' if stage == "5pbr" else 'Standard'
            sc.render.filepath = os.path.join(OUT, f"r_{act}_{stage}_{i}.png"); bpy.ops.render.render(write_still=True)
            if bones: bpy.data.objects.remove(bones)
