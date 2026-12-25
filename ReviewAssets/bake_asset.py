# texture_tent.py  -  blender -b HideTent_clay.blend --python texture_tent.py
import bpy, os, json, math, random, urllib.request
import numpy as np, sys
NAME, DIR = sys.argv[sys.argv.index("--")+1:][:2]
VIEW = float(sys.argv[sys.argv.index("--")+3])
random.seed(3)
OUT = os.path.abspath(DIR); LIB = os.path.dirname(os.path.abspath(__file__)); TEX = LIB + "/cc0"; BK = OUT + "/textures"
os.makedirs(TEX, exist_ok=True); os.makedirs(BK, exist_ok=True)
SIZE = 4096

def fetch(ids):
    for i in ids:
        try:
            req = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Sapien-art"}), timeout=60).read()
            d = json.loads(req("https://api.polyhaven.com/files/" + i))
            out = {}
            for key, tag in (("Diffuse", "diff"), ("nor_gl", "nor"), ("Rough", "rough")):
                p = f"{TEX}/{i}_{tag}.jpg"
                if not os.path.exists(p): open(p, "wb").write(req(d[key]["2k"]["jpg"]["url"]))
                out[tag] = p
            print("TEXTURE", i); return out
        except Exception as e: print("skip", i, e)
    raise SystemExit("no texture for " + str(ids))

hide = fetch(["brown_leather", "leather_red_03", "fabric_leather_02", "leather_white"])
bark = fetch(["bark_willow_02", "bark_brown_02", "pine_bark"])
rock = fetch(["rock_boulder_dry", "rock_06", "aerial_rocks_02"])
cordt = fetch(["rough_linen", "hessian_230", "fabric_pattern_07"])

def material(name, t, scale, tint, sat=1.0, val=1.0, bump=1.0, dirt=True, rough_add=0.0):
    dirt = dirt and VIEW > 0.3
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links
    bsdf = N["Principled BSDF"]
    geo = N.new("ShaderNodeNewGeometry")
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale,)*3
    mp.inputs["Location"].default_value = (random.random(), random.random(), random.random())
    L.new(geo.outputs["Position"], mp.inputs["Vector"])
    def img(path, data):
        n = N.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(path, check_existing=True)
        n.projection = 'BOX'; n.projection_blend = 0.3
        if data: n.image.colorspace_settings.name = 'Non-Color'
        L.new(mp.outputs[0], n.inputs[0]); return n
    d, r, nm = img(t["diff"], False), img(t["rough"], True), img(t["nor"], True)
    hsv = N.new("ShaderNodeHueSaturation"); hsv.inputs["Saturation"].default_value = sat; hsv.inputs["Value"].default_value = val
    L.new(d.outputs[0], hsv.inputs["Color"])
    def mix(blend, a, b, fac):
        n = N.new("ShaderNodeMix"); n.data_type = 'RGBA'; n.blend_type = blend
        for sock, v in ((n.inputs[6], a), (n.inputs[7], b), (n.inputs[0], fac)):
            if isinstance(v, bpy.types.NodeSocket): L.new(v, sock)
            else: sock.default_value = v
        return n.outputs[2]
    col = mix('MULTIPLY', hsv.outputs[0], (*tint, 1), 1.0)
    def noise(sc):
        n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = sc; n.inputs["Detail"].default_value = 8
        L.new(geo.outputs["Position"], n.inputs["Vector"]); return n.outputs["Fac"]
    def remap(v, a, b, c=0.0, e=1.0):
        n = N.new("ShaderNodeMapRange"); n.clamp = True
        L.new(v, n.inputs[0]); n.inputs[1].default_value = a; n.inputs[2].default_value = b
        n.inputs[3].default_value = c; n.inputs[4].default_value = e; return n.outputs[0]
    if dirt:
        col = mix('MULTIPLY', col, (0.55, 0.45, 0.37, 1), remap(noise(1.7), 0.42, 0.68, 0, 0.85))   # smoke and grease blotches
        z = N.new("ShaderNodeSeparateXYZ"); L.new(geo.outputs["Position"], z.inputs[0])
        col = mix('MIX', col, (0.075, 0.052, 0.034, 1), remap(z.outputs["Z"], 0.04, 0.5, 0.7, 0))   # ground mud
        col = mix('MULTIPLY', col, (0.3, 0.26, 0.23, 1), remap(z.outputs["Z"], 1.6, 2.5, 0, 0.8))   # soot near smoke hole
    L.new(col, bsdf.inputs["Base Color"])
    add = N.new("ShaderNodeMath"); add.operation = 'ADD'; add.use_clamp = True; add.inputs[1].default_value = rough_add
    L.new(r.outputs[0], add.inputs[0]); L.new(add.outputs[0], bsdf.inputs["Roughness"])
    # height bump from the scan's colour keeps tangent space correct under box projection
    bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = 0.006
    L.new(d.outputs[0], bp.inputs["Height"]); L.new(bp.outputs[0], bsdf.inputs["Normal"])
    return m

hides = [material(f"hide{i}", hide, 1.1, c, sat=0.5, val=v, rough_add=0.25) for i, (c, v) in enumerate(
    [((0.95, 0.90, 0.72), 2.2), ((0.80, 0.76, 0.62), 1.9), ((1.0, 0.97, 0.84), 2.8), ((0.66, 0.60, 0.49), 1.7), ((0.90, 0.80, 0.62), 2.1)])]
wood = material("wood", bark, 3.0, (1.0, 0.86, 0.7), val=1.15, bump=1.0)
stone = material("stone", rock, 2.4, (0.48, 0.45, 0.40), sat=0.6, dirt=False, rough_add=0.1)
rope = material("rope", cordt, 9.0, (0.55, 0.40, 0.24), sat=0.7, val=1.1, dirt=False, rough_add=0.2)

fresh = fetch(["wood_table_001", "fine_grained_wood", "plywood"])
tip = material("tipwood", fresh, 3.0, (1.0, 0.92, 0.70), sat=0.35, val=3.6, dirt=False, rough_add=0.15)
flint = material("flint", rock, 9.0, (0.16, 0.14, 0.12), sat=0.5, val=0.9, bump=0.5, dirt=False, rough_add=-0.45)
deps = bpy.context.evaluated_depsgraph_get()
objs = [o for o in bpy.context.scene.collection.objects if o.type == 'MESH' and not o.name.startswith("Plane")]
for o in list(bpy.context.scene.collection.objects):
    if o not in objs: bpy.data.objects.remove(o)
for o in objs:
    n = o.name
    m = tip if n.startswith("Tip") else flint if n.startswith("Flint") else stone if n.startswith("Stone") else wood if n.startswith("Pole") else \
        random.choice(hides) if n.startswith(("Hide", "DoorFlap")) else rope
    if o.modifiers:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(deps)); o.modifiers.clear(); o.data = me
        deps = bpy.context.evaluated_depsgraph_get()
    o.data.materials.clear(); o.data.materials.append(m)
bpy.ops.object.select_all(action='DESELECT')
for o in objs: o.select_set(True)
bpy.context.view_layer.objects.active = objs[0]
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.ops.object.join()
tent = bpy.context.object; tent.name = tent.data.name = f"SM_Prop_{NAME}"
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0015)
bpy.ops.uv.pack_islands(margin=0.0015)
bpy.ops.object.mode_set(mode='OBJECT')

sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 24
try:
    p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'OPTIX'; p.get_devices()
    for d in p.devices: d.use = d.type == 'OPTIX'
    sc.cycles.device = 'GPU'
except Exception as e: print("CPU", e)
w = sc.world or bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.light_settings.distance = 0.5
w.node_tree.nodes['Background'].inputs[0].default_value = (0.45, 0.55, 0.7, 1)

def bake(kind, fname, data, **kw):
    im = bpy.data.images.new(fname, SIZE, SIZE, alpha=False)
    if data: im.colorspace_settings.name = 'Non-Color'
    for m in tent.data.materials:
        n = m.node_tree.nodes.new("ShaderNodeTexImage"); n.image = im; m.node_tree.nodes.active = n
    bpy.ops.object.bake(type=kind, margin=6, **kw)
    if kind == 'NORMAL':                       # DirectX convention for UE: flip green
        a = np.empty(SIZE*SIZE*4, np.float32); im.pixels.foreach_get(a); a[1::4] = 1 - a[1::4]; im.pixels.foreach_set(a)
    im.filepath_raw = f"{BK}/{fname}.png"; im.file_format = 'PNG'; im.save(); print("BAKED", fname); return im

maps = dict(alb=bake('DIFFUSE', f"T_{NAME}_D", False, pass_filter={'COLOR'}),
            rough=bake('ROUGHNESS', f"T_{NAME}_R", True),
            nor=bake('NORMAL', f"T_{NAME}_N", True),
            ao=bake('AO', f"T_{NAME}_AO", True))

# single game material
m = bpy.data.materials.new(f"M_{NAME}"); m.use_nodes = True
N, L = m.node_tree.nodes, m.node_tree.links; bsdf = N["Principled BSDF"]
def t(im):
    n = N.new("ShaderNodeTexImage"); n.image = im; return n
L.new(t(maps['alb']).outputs[0], bsdf.inputs["Base Color"])
L.new(t(maps['rough']).outputs[0], bsdf.inputs["Roughness"])
sep = N.new("ShaderNodeSeparateColor"); comb = N.new("ShaderNodeCombineColor"); inv = N.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1
L.new(t(maps['nor']).outputs[0], sep.inputs[0]); L.new(sep.outputs[1], inv.inputs[1])
L.new(sep.outputs[0], comb.inputs[0]); L.new(inv.outputs[0], comb.inputs[1]); L.new(sep.outputs[2], comb.inputs[2])
nm = N.new("ShaderNodeNormalMap"); L.new(comb.outputs[0], nm.inputs["Color"]); L.new(nm.outputs[0], bsdf.inputs["Normal"])
tent.data.materials.clear(); tent.data.materials.append(m)
for p in tent.data.polygons: p.material_index = 0

bpy.ops.export_scene.fbx(filepath=OUT + f"/SM_Prop_{NAME}.fbx", use_selection=True, object_types={'MESH'},
                         mesh_smooth_type='FACE', use_tspace=False, apply_scale_options='FBX_SCALE_NONE', path_mode='STRIP')
bpy.ops.wm.save_as_mainfile(filepath=OUT + f"/{NAME}_final.blend")
tent.data.calc_loop_triangles()
print("TRIS", len(tent.data.loop_triangles), "DIMS", tuple(round(v, 2) for v in tent.dimensions))

# review renders
g = bpy.data.materials.new("ground"); g.use_nodes = True
g.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.09, 0.085, 0.045, 1)
g.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
bpy.ops.mesh.primitive_plane_add(size=40); bpy.context.object.data.materials.append(g)
sun = bpy.data.lights.new("s", 'SUN'); sun.energy = 3.6; sun.color = (1, 0.93, 0.82); sun.angle = 0.02
so = bpy.data.objects.new("s", sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(55), 0, math.radians(-35))
w.node_tree.nodes["Background"].inputs[1].default_value = 0.75
cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co
from mathutils import Vector
sc.cycles.samples = 64; sc.render.resolution_x, sc.render.resolution_y = 900, 700
for name, pos, tgt, lens in (("front", (0.8, -7.2, 1.7), (0, 0, 1.3), 45), ("back", (-4.5, 5.4, 2.6), (0, 0, 1.2), 45),
                             ("aerial", (3.2, -3.6, 6.6), (0, 0, 0.8), 45), ("close", (1.5, -3.3, 1.0), (0.2, -1.4, 0.65), 40)):
    pos, tgt = Vector(pos)*VIEW, Vector(tgt)*VIEW; co.location = pos; cam.lens = lens
    co.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = f"{OUT}/final_{name}.png"; bpy.ops.render.render(write_still=True)

