# First-person arm rig: forearm twist bones, items bound to the hands, IK clips, review renders, FBX.
# blender -b --python-exit-code 1 --python build_fp_rig.py [-- norender]
import bpy, bmesh, os, sys, math, random
from mathutils import Vector as V, Matrix, noise
from mathutils.bvhtree import BVHTree

import functools, faulthandler; print = functools.partial(print, flush=True); faulthandler.dump_traceback_later(240, repeat=True, file=open("/tmp/fp_trace.txt", "w"))
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "../.."))
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
ART = ROOT + "/Prehistoric/ArtSource/Weapons"; CC0 = ROOT + "/ReviewAssets/cc0"
FPS = 60; random.seed(5)

# Reuse the proven rig preparation and two-bone solver of the eating/drinking build (everything before its prop section).
consume = open(ROOT + "/ReviewAssets/Consume/build_fp_consume.py").read()
def section(a, b): return consume[consume.index(a):consume.index(b)]
HERE_FP = HERE
g = globals()
g["HERE"] = ROOT + "/ReviewAssets/Consume"
g["SRC"] = os.path.join(g["HERE"], "../Humans/Tribes/Temperate_Man_A/Temperate_Man_A.blend")
bpy.ops.wm.open_mainfile(filepath=SRC)
sc = bpy.context.scene
rig = bpy.data.objects["SKEL_Man_T1"]
body = bpy.data.objects["SK_Temperate_Man_A_Body"]; attire = bpy.data.objects["SK_Temperate_Man_A_Attire"]
for o in list(sc.objects):
    if o not in (rig, body, attire): bpy.data.objects.remove(o)
for pb in rig.pose.bones:
    for c in list(pb.constraints): pb.constraints.remove(c)
    pb.matrix_basis.identity()
exec(section("# ---------- keep only the arms", "# ---------- extra joints"))
exec(section("# ---------- hand frames and IK", "def solve(s, wrist"))
HERE = HERE_FP
SIDE = {"l": 1, "r": -1}

# ---------- items: (source, grip x on the long axis, hand, second grip x or None) ----------
ITEMS = {
    "FlintSpear": (f"{ART}/SM_Weapon_FlintSpear.fbx", -.22, "r", .10),
    "BoneSpear": (f"{ART}/SM_Weapon_BoneSpear.fbx", -.22, "r", .10),
    "FireSpear": (f"{ART}/SM_Weapon_FireHardenedSpear.fbx", -.22, "r", .10),
    "FlintArrow": (f"{ART}/SM_Weapon_FlintArrow.fbx", -.08, "r", None),
    "PoisonArrow": (f"{ART}/SM_Weapon_PoisonArrow.fbx", -.08, "r", None),
    "FireArrow": (f"{ART}/SM_Weapon_FireArrow.fbx", -.08, "r", None),
    "SelfBow": (f"{ART}/SM_Weapon_SelfBow.fbx", 0.0, "l", None),
    "Sling": (f"{ART}/SM_Weapon_Sling.fbx", -.50, "r", None),
    "Stone": (f"{ART}/SM_Weapon_ThrowingStone.fbx", 0.0, "r", None),
    "FlintKnife": (ROOT + "/ReviewAssets/FlintKnife/SM_Prop_FlintKnife.fbx", -.06, "r", None),
    "HandAxe": ("make", -.12, "r", None), "Chopper": ("make", 0.0, "r", None),
    "Club": ("make", -.22, "r", .02), "Torch": ("make", -.14, "r", None), "Stick": ("make", -.10, "r", None),
    "Flint": ("make", 0.0, "r", None), "Berries": ("make", 0.0, "r", None),
}

# ---------- meshes made here ----------
def tex_material(name):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m
def textured(name, stem, tint=(1, 1, 1)):
    m = tex_material(name); n, l = m.node_tree.nodes, m.node_tree.links; b = n["Principled BSDF"]
    t = n.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(f"{CC0}/{stem}_diff.jpg", check_existing=True)
    mx = n.new("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1
    l.new(t.outputs[0], mx.inputs[6]); mx.inputs[7].default_value = (*tint, 1); l.new(mx.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = .7
    return m
def flat(name, color, rough):
    m = tex_material(name); b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough
    return m
WOOD = lambda: textured("M_FPI_Wood", "bark_willow_02", (.95, .75, .55))
ROCK = lambda: textured("M_FPI_Flint", "rock_boulder_dry", (.34, .33, .34))
HIDE = lambda: textured("M_FPI_Wrap", "brown_leather", (.9, .7, .5))

def obj(name, bm, mat, smooth=True):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    for p in me.polygons: p.use_smooth = smooth
    uv = me.uv_layers.new(name="UVMap")
    for p in me.polygons:                                   # box projection, 25 cm tiles
        ax = max(range(3), key=lambda i: abs(p.normal[i]))
        for li in p.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            uv.data[li].uv = [co[i] * 4 for i in range(3) if i != ax]
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o

def tube(x0, x1, radius, mat, seg=18, rings=40, bumps=.06, bend=0.0, name="t"):
    bm = bmesh.new(); loops = []
    for i in range(rings + 1):
        t = i / rings; x = x0 + (x1 - x0) * t; r = radius(t)
        loop = []
        for j in range(seg):
            a = 2 * math.pi * j / seg
            k = 1 + bumps * noise.noise(V((x * 18, math.cos(a) * 2, math.sin(a) * 2)))
            loop.append(bm.verts.new((x, math.cos(a) * r * k, math.sin(a) * r * k + bend * math.sin(math.pi * t))))
        loops.append(loop)
    for a, b in zip(loops, loops[1:]):
        for j in range(seg): bm.faces.new((a[j], a[(j + 1) % seg], b[(j + 1) % seg], b[j]))
    bm.faces.new(loops[0][::-1]); bm.faces.new(loops[-1])
    return obj(name, bm, mat)

def knapped(half, mat, point=0.0, sub=4, name="k", offset=V((0, 0, 0)), facet=.16):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1)
    for v in bm.verts:
        d = v.co.normalized()
        cell = noise.cell(d * 3.1)                          # flake scars: flat facets of different depth
        k = 1 + facet * (cell - .5) + .09 * noise.noise(d * 2.2)
        tip = 1 - point * max(d.x, 0) ** 2
        v.co = V((d.x * half[0], d.y * half[1] * tip, d.z * half[2] * tip)) * k + offset
    return obj(name, bm, mat, smooth=False)

def join(parts, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1: bpy.ops.object.join()
    parts[0].name = name; return parts[0]

def lashing(x0, x1, r, name="lash"):
    return tube(x0, x1, lambda t: r + .0022 * abs(math.sin(t * (x1 - x0) / .008 * math.pi)), HIDE(), rings=60, bumps=.02, name=name)

def make(name):
    if name == "HandAxe":      # hafted stone axe, edge along +Z of the item
        h = tube(-.20, .20, lambda t: .0165 + .004 * t + .004 * (t < .08), WOOD(), bend=.004)
        head = knapped((.034, .019, .082), ROCK(), name="head", offset=V((.165, 0, .03)))
        return join([h, head, lashing(.128, .202, .024)], name)
    if name == "Chopper":      # hand-held core chopper
        return join([knapped((.062, .030, .046), ROCK(), point=.35, facet=.24, name=name)], name)
    if name == "Club":
        return join([tube(-.30, .34, lambda t: .019 + .030 * max(0, t - .35) ** 1.4, WOOD(), bumps=.12), lashing(-.28, -.17, .020)], name)
    if name == "Torch":
        head = tube(.17, .29, lambda t: .024 + .016 * math.sin(math.pi * min(t * .9 + .05, 1)), flat("M_FPI_Char", (.02, .012, .008), .85), bumps=.3)
        return join([tube(-.24, .2, lambda t: .0165, WOOD(), bend=.006), head, lashing(.14, .185, .019)], name)
    if name == "Stick":
        return join([tube(-.28, .30, lambda t: .017 - .006 * t, WOOD(), bumps=.2, bend=.012)], name)
    if name == "Flint":
        return join([knapped((.045, .024, .032), ROCK(), point=.2, facet=.3, name=name)], name)
    if name == "Berries":
        m = flat("M_FPI_Berry", (.11, .004, .02), .25); parts = []
        for i in range(17):
            a = random.random() * 6.3; r = random.random() ** .5 * .027
            parts.append(knapped((.0095,) * 3, m, sub=2, facet=0, name="b", offset=V((math.cos(a) * r, math.sin(a) * r, random.uniform(-.008, .014)))))
        return join(parts, name)

def load(name, src):
    if src == "make": return make(name)
    old = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=src)
    new = set(bpy.data.objects) - old
    o = [x for x in new if x.type == 'MESH'][0]
    bpy.context.view_layer.update(); o.data.transform(o.matrix_world); o.parent = None; o.matrix_world = Matrix()
    for x in new - {o}: bpy.data.objects.remove(x)
    o.name = name; o.modifiers.clear()
    if len(o.data.vertices) > 7000:
        m = o.modifiers.new("d", 'DECIMATE'); m.ratio = 7000 / len(o.data.vertices)
        bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier="d")
    if o.data.uv_layers: o.data.uv_layers[0].name = "UVMap"
    o.data.materials.clear()
    mname = "M_FPI_" + os.path.basename(src)[:-4].replace("SM_Weapon_", "").replace("SM_Prop_", "")
    m = tex_material(mname); n, l = m.node_tree.nodes, m.node_tree.links
    stem = ROOT + "/ReviewAssets/FlintKnife/textures/T_FlintKnife_D.png" if "FlintKnife" in src else f"{ART}/Textures/T_{os.path.basename(src)[:-4]}_BaseColor.png"
    t = n.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(stem, check_existing=True)
    l.new(t.outputs[0], n["Principled BSDF"].inputs["Base Color"])
    o.data.materials.append(m)
    return o

# ---------- forearm twist bones ----------
bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
eb = rig.data.edit_bones
for s in "lr":
    a, b = J["lowerarm_" + s], J["hand_" + s]
    for i, t in ((1, .5), (2, .85)):
        e = eb.new(f"lowerarm_twist_0{i}_{s}"); e.head = a.lerp(b, t); e.tail = a.lerp(b, t + .12)
        e.roll = 0; e.parent = eb["lowerarm_" + s]
bpy.ops.object.mode_set(mode='OBJECT')
for o in (body, attire):
    for s in "lr":
        a, b = J["lowerarm_" + s], J["hand_" + s]; axis = b - a
        base = o.vertex_groups.get("lowerarm_" + s)
        if not base: continue
        t1 = o.vertex_groups.new(name=f"lowerarm_twist_01_{s}"); t2 = o.vertex_groups.new(name=f"lowerarm_twist_02_{s}")
        for v in o.data.vertices:
            w = next((x.weight for x in v.groups if x.group == base.index), 0)
            if w <= 0: continue
            t = max(0, min(1, (v.co - a).dot(axis) / axis.length_squared))
            split = (1 - t / .5, t / .5, 0) if t < .5 else (0, max(0, 1 - (t - .5) / .35), min(1, (t - .5) / .35))
            for grp, f in zip((base, t1, t2), split):
                grp.add([v.index], w * f, 'REPLACE')

# ---------- grips ----------
OBLIQUE = math.radians(24)
def hand_axes(s):
    h, idx, pk = J["hand_" + s], J["index_01_" + s], J["pinky_01_" + s]
    f0, p0 = palm_frame(s)
    k0 = idx - pk; k0 = (k0 - f0 * k0.dot(f0)); k0 = (k0 - p0 * k0.dot(p0)).normalized()
    sign = 1 if p0.dot(k0.cross(f0)) > 0 else -1
    k1 = (k0 * math.cos(OBLIQUE) + f0 * math.sin(OBLIQUE)).normalized()
    return (f0 - k1 * f0.dot(k1)).normalized(), p0, k1, sign

meshes = {}; GRIP = {}
for name, (src, gx, s, off) in ITEMS.items():
    o = load(name, src); meshes[name] = o
    near = [v.co for v in o.data.vertices if abs(v.co.x - gx) < .05] or [v.co for v in o.data.vertices]
    yc = (min(c.y for c in near) + max(c.y for c in near)) / 2; zc = (min(c.z for c in near) + max(c.z for c in near)) / 2
    if name == "SelfBow":       # the stave is the thick cluster; the string is the thin one
        lo = [c for c in near if c.y < yc]; hi = [c for c in near if c.y >= yc]
        stave, string = (lo, hi) if len(lo) > len(hi) else (hi, lo)
        yc = sum(c.y for c in stave) / len(stave); zc = sum(c.z for c in stave) / len(stave)
        STRING_Y = sum(c.y for c in string) / len(string)
        SV = [v.index for v in o.data.vertices if abs(v.co.y - yc) > abs(v.co.y - STRING_Y) and abs(v.co.x) < .66]
    if name in ("HandAxe", "Club", "Torch", "Stick"): yc = zc = 0.0
    r = sorted(math.hypot(c.y - yc, c.z - zc) for c in near)[int(len(near) * .6)]
    r = max(.006, min(r, .034))
    f0, p0, k0, sign = hand_axes(s)
    centre = (J["index_01_" + s] + J["pinky_01_" + s]) / 2 + p0 * (r + .010) - f0 * .006
    # item +X runs out of the thumb side of the fist, item +Z (the edge) points where the knuckles point
    R = Matrix((k0, f0.cross(k0), f0)).transposed()
    if name == "SelfBow":       # the string lies toward the wrist, the back of the stave toward the knuckles
        string = V((0, 1 if STRING_Y > yc else -1, 0))
        R = Matrix((k0, -f0, k0.cross(-f0))).transposed() @ Matrix((V((1, 0, 0)), string, V((1, 0, 0)).cross(string))).transposed().inverted()
    M = Matrix.Translation(centre) @ R.to_4x4() @ Matrix.Translation(-V((gx, yc, zc)))
    o.data.transform(M)
    GRIP[name] = dict(s=s, r=r, M=M, gx=gx, off=off, yc=yc, zc=zc, centre=centre)

# props used by the sequences, built in eye space
def E(right, fwd, up): return EYE + V((-right, -fwd, up))
def ball(half, mat, name, at, sub=3, facet=0.1):
    return knapped(half, mat, sub=sub, facet=facet, name=name, offset=at)
guts_m = flat("M_FPI_Guts", (.22, .05, .055), .18); blood_m = flat("M_FPI_Blood", (.09, .004, .004), .2)
def gut_mesh():
    bm = bmesh.new(); n = 260; seg = 10; loops = []
    for i in range(n + 1):
        t = i / n; a = t * 26
        c = V((.085 * math.sin(a * .73) * (1 - .3 * t), .05 * math.sin(a * 1.31), .028 * math.sin(a * 1.9) - .02))
        d = V((.085 * .73 * math.cos(a * .73), .05 * 1.31 * math.cos(a * 1.31), .028 * 1.9 * math.cos(a * 1.9))).normalized()
        u = d.orthogonal().normalized(); w = d.cross(u); r = .0125 * (1 + .25 * math.sin(t * 190))
        loops.append([bm.verts.new(c + (u * math.cos(j / seg * 6.283) + w * math.sin(j / seg * 6.283)) * r) for j in range(seg)])
    for a, b in zip(loops, loops[1:]):
        for j in range(seg): bm.faces.new((a[j], a[(j + 1) % seg], b[(j + 1) % seg], b[j]))
    bm.faces.new(loops[0][::-1]); bm.faces.new(loops[-1])
    o = obj("Guts", bm, guts_m)
    liver = knapped((.06, .042, .022), blood_m, facet=.05, name="liver", offset=V((.02, .01, -.02)))
    return join([o, liver], "Guts")
HIDE_A = E(.15, .40, -.62)          # where the hide still holds on the carcass
HIDE_B = E(-.01, .40, -.56)         # the edge the hand takes
fat_m = flat("M_FPI_Fat", (.42, .24, .17), .38)
def hide_mesh():
    bm = bmesh.new(); nx, ny = 22, 24; grid = []
    across = V((0, 1, 0))
    for i in range(nx + 1):
        t = i / nx; row = []
        for j in range(ny + 1):
            u = j / ny - .5
            # torn, uneven outline; the pelt sags round the belly and curls where the hand takes it
            edge = 1 + .16 * noise.noise(V((t * 5.3, 2.1 if u > 0 else -3.7, 0))) * abs(2 * u) ** 3
            width = (.27 - .13 * t) * (1 - .22 * (2 * t - 1) ** 6) * edge
            p = HIDE_A.lerp(HIDE_B, t) + across * u * width
            p += (HIDE_B - HIDE_A).normalized() * (.014 * noise.noise(V((u * 11, 7.0, 0))) * t ** 4)
            sag = -.035 * (2 * u) ** 2 + .016 * max(0, t - .75) * 4
            p += V((0, 0, sag + .009 * noise.noise(V((t * 6, u * 10, 0))) + .004 * noise.noise(V((t * 23, u * 31, 1)))))
            row.append(bm.verts.new(p))
        grid.append(row)
    for i in range(nx):
        for j in range(ny):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
    bm.normal_update()
    top = bm.faces[:]
    geom = bmesh.ops.extrude_face_region(bm, geom=top)["geom"]
    bmesh.ops.translate(bm, verts=[v for v in geom if isinstance(v, bmesh.types.BMVert)], vec=V((0, 0, -.005)))
    o = obj("Hide", bm, textured("M_FPI_Hide", "brown_leather", (1.0, .55, .42)))
    # the side turned up is the raw inside of the skin: pale fat and membrane, leather beneath
    o.data.materials.append(fat_m)
    o.data.update()
    zmid = {}
    for poly in o.data.polygons:
        c = poly.center; t = (c - HIDE_A).dot(HIDE_B - HIDE_A) / (HIDE_B - HIDE_A).length_squared
        if poly.normal.z * (1 if o.data.polygons[0].normal.z > 0 else -1) > .5:
            poly.material_index = 1
    return o
INCISION = E(0.0, .39, -.60)
def incision_mesh():
    # an opened slit lying on the belly: a shallow dark wound between two pale lips of fat
    wide = lambda t: math.sin(math.pi * t) ** .7
    wound = tube(-.16, .16, lambda t: .001 + .015 * wide(t), blood_m, seg=12, bumps=.25, name="Incision")
    for v in wound.data.vertices: v.co.z *= .22
    lips = []
    for side in (-1, 1):
        lip = tube(-.16, .16, lambda t: .0008 + .0038 * wide(t), fat_m, seg=8, bumps=.5, name="Lip")
        for v in lip.data.vertices:
            v.co.y += side * (.001 + .015 * wide((v.co.x + .16) / .32)); v.co.z = v.co.z * .6 + .002
        lips.append(lip)
    return join([wound] + lips, "Incision")
def cord_mesh():
    bm = bmesh.new(); seg = 8; loops = []
    for i in range(241):
        t = i / 240; a = t * 6.283 * 5
        c = V((-.022 + .044 * t, .022 * math.cos(a), .022 * math.sin(a)))
        u = V((0, math.cos(a), math.sin(a))); w = V((1, 0, 0))
        loops.append([bm.verts.new(c + (u * math.cos(j / seg * 6.283) + w * math.sin(j / seg * 6.283)) * .0028) for j in range(seg)])
    for a, b in zip(loops, loops[1:]):
        for j in range(seg): bm.faces.new((a[j], a[(j + 1) % seg], b[(j + 1) % seg], b[j]))
    return obj("Cord", bm, HIDE())

# ---------- prop bones ----------
props = {}   # bone -> (mesh, parent bone, rest head)
for name, o in meshes.items():
    s = GRIP[name]["s"]; props["prop_" + name] = (o, "hand_" + s, GRIP[name]["centre"])
# second copies for sequences: the hammer stone, the core in the left hand, the knife
def place_in_hand(o, s, r, gx=0.0, yc=0.0, zc=0.0):
    f0, p0, k0, sign = hand_axes(s)
    centre = (J["index_01_" + s] + J["pinky_01_" + s]) / 2 + p0 * (r + .008) - f0 * .006
    R = Matrix((k0, f0.cross(k0), f0)).transposed()
    o.data.transform(Matrix.Translation(centre) @ R.to_4x4() @ Matrix.Translation(-V((gx, yc, zc))))
    return centre
core = knapped((.05, .02, .036), ROCK(), point=.3, facet=.3, name="Core")
props["prop_core"] = (core, "hand_l", place_in_hand(core, "l", .022))
cord = cord_mesh(); props["prop_cord"] = (cord, "hand_l", place_in_hand(cord, "l", .022))
nocked = load("Nocked", ITEMS["FlintArrow"][0]); NOCK_AT = E(0, .45, -.2)
nocked.data.transform(Matrix.Translation(NOCK_AT) @ Matrix.Rotation(-math.pi / 2, 4, 'Z'))   # item +X forward
props["prop_nocked"] = (nocked, "Root", NOCK_AT)
props["prop_guts"] = (gut_mesh(), "Root", E(0, .40, -.64))
hide = hide_mesh(); props["prop_hide"] = (hide, "Root", HIDE_A)
props["prop_hidepull"] = (None, "Root", HIDE_B)
props["prop_incision"] = (incision_mesh(), "Root", INCISION)
props["prop_guts"][0].data.transform(Matrix.Translation(props["prop_guts"][2]))
props["prop_incision"][0].data.transform(Matrix.Translation(INCISION) @ Matrix.Rotation(-math.pi / 2, 4, 'Z'))
# the bow string follows the drawing hand
M_bow = GRIP["SelfBow"]["M"]
nock_rest = M_bow @ V((0, STRING_Y, GRIP["SelfBow"]["zc"]))
props["prop_string"] = (None, "prop_SelfBow", nock_rest)

bpy.ops.object.mode_set(mode='OBJECT') if bpy.context.object and bpy.context.object.mode != 'OBJECT' else None
bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT'); eb = rig.data.edit_bones
for name, (_, parent, head) in props.items():
    e = eb.new(name); e.head = head; e.tail = head + V((0, 0, .04)); e.parent = eb[parent]
bpy.ops.object.mode_set(mode='OBJECT')
def bind(o, bone):
    o.vertex_groups.clear(); g_ = o.vertex_groups.new(name=bone); g_.add(range(len(o.data.vertices)), 1.0, 'REPLACE')
    o.parent = rig
    m = o.modifiers.new("arm", 'ARMATURE'); m.object = rig
for name, (o, _, _) in props.items():
    if o: bind(o, name)
# hide: blend from the fixed edge to the pulled edge
pull = hide.vertex_groups.new(name="prop_hidepull"); fix = hide.vertex_groups["prop_hide"]; ab = HIDE_B - HIDE_A
for v in hide.data.vertices:
    t = max(0, min(1, (v.co - HIDE_A).dot(ab) / ab.length_squared))
    fix.add([v.index], 1 - t, 'REPLACE'); pull.add([v.index], t, 'REPLACE')
bow = meshes["SelfBow"]; sg = bow.vertex_groups.new(name="prop_string"); bg = bow.vertex_groups["prop_SelfBow"]
for i in SV:
    local = M_bow.inverted() @ bow.data.vertices[i].co
    w = max(0, 1 - abs(local.x) / .68)
    sg.add([i], w, 'REPLACE'); bg.add([i], 1 - w, 'REPLACE')

# ---------- fingers: close each until it touches the item ----------
def bvh(o):
    return BVHTree.FromPolygons([v.co for v in o.data.vertices], [p.vertices for p in o.data.polygons])
def set_finger(s, fi, deg, spread=0.0):
    f0, p0 = palm_frame(s)
    for k, a in zip((1, 2, 3), deg):
        pb = rig.pose.bones[f"{fi}_0{k}_{s}"]; b = pb.bone
        d = (b.tail_local - b.head_local).normalized()
        local = b.matrix_local.to_3x3().inverted() @ d.cross(p0).normalized()
        pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = Matrix.Rotation(math.radians(a), 3, local).to_quaternion()
def touch(s, fi, tree):
    """closest signed distance of the two outer phalanges to the item surface"""
    bpy.context.view_layer.update(); best = 1.0
    for k in (2, 3):
        pb = rig.pose.bones[f"{fi}_0{k}_{s}"]
        for t in (.3, .65, 1.0):
            p = pb.head.lerp(pb.tail, t)
            loc, n, _, d = tree.find_nearest(p)
            if loc is None: continue
            best = min(best, -d if (p - loc).dot(n) < 0 else d)
    return best
def fit(s, tree, fingers=("index", "middle", "ring", "pinky", "thumb"), maxs=1.0):
    out = {}; report = []
    for fi in fingers:
        base = (22, 28, 20) if fi == "thumb" else (72, 92, 62)
        chosen = None
        for step in range(0, 33):
            k = step / 32 * maxs
            set_finger(s, fi, [a * k for a in base])
            d = touch(s, fi, tree)
            if d < .0065: chosen = step; break
        k = (chosen if chosen is not None else 32) / 32 * maxs
        set_finger(s, fi, [a * k for a in base]); d = touch(s, fi, tree)
        out[fi] = [a * k for a in base]; report.append(f"{fi}:{d * 1000:.0f}")
    for fi in fingers:
        for k in (1, 2, 3): rig.pose.bones[f"{fi}_0{k}_{s}"].rotation_quaternion = (1, 0, 0, 0)
    bpy.context.view_layer.update()
    return out, " ".join(report)
RELAX = {f: [a * .32 for a in (62, 70, 45)] for f in ("index", "middle", "ring", "pinky")}; RELAX["thumb"] = [8, 10, 8]
FIST = {f: [68, 88, 60] for f in ("index", "middle", "ring", "pinky")}; FIST["thumb"] = [20, 30, 24]
OPEN = {f: [14, 18, 10] for f in ("index", "middle", "ring", "pinky")}; OPEN["thumb"] = [4, 6, 4]
CURL = {}
for name, o in meshes.items():
    G = GRIP[name]; tree = bvh(o)
    CURL[name], rep = fit(G["s"], tree)
    print("CONTACT", name, "radius mm %.0f" % (G["r"] * 1000), rep)

# ---------- posing ----------
def put(bone, head, rot):
    pb = rig.pose.bones[bone]; M = (rot @ pb.bone.matrix_local.to_3x3()).to_4x4(); M.translation = head
    pb.matrix = M; bpy.context.view_layer.update()
def hand_target(s, k, f):
    """finger and palm directions for a fist whose thumb side points along k, knuckles toward f"""
    f0, p0, k0, sign = hand_axes(s)
    k = k.normalized(); f = f - k * f.dot(k)
    if f.length < 1e-3: f = k.orthogonal()
    f.normalize()
    p = k.cross(f) * sign
    return f * math.cos(OBLIQUE) + k * math.sin(OBLIQUE), p
def fist_offset(s, f, p, r):
    """vector from the wrist to the centre of the fist, for a hand whose fingers point along f, palm p"""
    f0, p0 = palm_frame(s)
    RH = basis(f, p) @ basis(f0, p0).inverted()
    centre = (J["index_01_" + s] + J["pinky_01_" + s]) / 2 + p0 * (r + .009) - f0 * .006
    return RH @ (centre - J["hand_" + s])
def reach(s, grip, f, p, r, swivel):
    wrist = grip - fist_offset(s, f, p, r)
    a = J["upperarm_" + s]; L = (J["lowerarm_" + s] - a).length + (J["hand_" + s] - J["lowerarm_" + s]).length
    to = wrist - a
    shift = to.normalized() * min(.10, max(0, to.length - .93 * L))          # clavicle protraction
    return wrist - shift, shift
def solve(s, grip, f, p, r, swivel):
    f2, p2 = f, p
    for _ in range(3):                                      # the wrist limits turn the hand: move the wrist to suit
        wrist, shift = reach(s, grip, f2, p2, r, swivel)
        elbow, end, f2, p2, cost = arm(s, wrist, f, p, swivel)
    a, b, c = J["upperarm_" + s], J["lowerarm_" + s], J["hand_" + s]
    rest_n = (b - a).cross(c - b).normalized(); new_n = (elbow - a).cross(end - elbow).normalized()
    R1 = basis(elbow - a, new_n) @ basis(b - a, rest_n).inverted()
    R2 = basis(end - elbow, new_n) @ basis(c - b, rest_n).inverted()
    f0, p0 = palm_frame(s)
    RH = basis(f2, p2) @ basis(f0, p0).inverted()
    # pronation/supination: none at the elbow, half at mid forearm, nearly all of it above the wrist
    axis = (end - elbow).normalized()
    q = (RH @ R2.inverted()).to_quaternion()
    ang = 2 * math.atan2(V((q.x, q.y, q.z)).dot(axis), q.w); ang = (ang + math.pi) % (2 * math.pi) - math.pi
    put("upperarm_" + s, a + shift, R1)
    put("lowerarm_" + s, elbow + shift, R2)
    for i, t, share in ((1, .5, .5), (2, .85, .92)):
        put(f"lowerarm_twist_0{i}_{s}", (elbow + shift).lerp(end + shift, t), Matrix.Rotation(ang * share, 3, axis) @ R2)
    put("hand_" + s, end + shift, RH)
    centre = (J["index_01_" + s] + J["pinky_01_" + s]) / 2 + p0 * (r + .009) - f0 * .006
    return RH, end + shift, end + shift + RH @ (centre - c), math.degrees(ang)

def best(s, grip, k, f, r, rolls, prefer=0.0):
    """(roll, swivel) that puts the fist on the grip with the least strain"""
    out = None
    for roll in rolls:
        ff = Matrix.Rotation(math.radians(roll), 3, k.normalized()) @ f
        fd, pd = hand_target(s, k, ff)
        for sw in range(-80, 81, 10):
            wrist, _ = reach(s, grip, fd, pd, r, sw)
            _, end, f2, p2, cost = arm(s, wrist, fd, pd, sw)
            c = cost + fd.angle(f2) + pd.angle(p2) + (end - wrist).length * 12 + .0016 * abs(roll - prefer) + .001 * abs(sw)
            if out is None or c < out[0]: out = (c, roll, sw)
    return out[1], out[2]

# ---------- motion curves ----------
def ease(kind, t):
    if kind == "snap": return t ** 2.6                               # accelerate into the impact
    if kind == "out": return 1 - (1 - t) ** 2.4                      # decelerate: wind-up, recoil
    if kind == "settle": return 1 - math.exp(-5.5 * t) * math.cos(7.0 * t) * (1 - t)   # small overshoot
    if kind == "lin": return t
    u = t ** .8; return u ** 3 * (10 - 15 * u + 6 * u * u)           # minimum jerk
def mix(a, b, k):
    if isinstance(a, str): return a
    if a is None or b is None: return a if k < .5 else b
    if isinstance(a, V): return a.lerp(b, k)
    if isinstance(a, dict): return {n: [x + (y - x) * k for x, y in zip(a[n], b[n])] for n in a}
    return a + (b - a) * k
def sample(keys, t):
    for (t0, a, _), (t1, b, kind) in zip(keys, keys[1:]):
        if t <= t1:
            u = ease(kind, max(0, (t - t0) / (t1 - t0)))
            return {n: mix(a[n], b[n], u) for n in a}
    return dict(keys[-1][1])

LIFT = [V((0, 0, .075))]
def d3(right, fwd, up): return V((-right, -fwd, up)).normalized()
def hand(grip=None, k=None, f=None, curl=None, item=None, free=24, off=None):
    return dict(grip=grip, k=k, f=f, curl=curl, item=item, free=free, off=off, roll=None, sw=None)

rig.animation_data_create()
ALL_PROPS = list(props)
MOVING = [pb.name for pb in rig.pose.bones if pb.name.startswith(ARMS + ("lowerarm_twist", "prop_"))]
CLIPS = {}

def clip(name, frames_keys, show, two=None, extra=None, rolls=None, loop=False):
    """frames_keys: [(time, {"r": hand, "l": hand}, ease)]. two: item held by both hands."""
    if os.environ.get("ONLY") and name not in os.environ["ONLY"].split(","): return
    rig.animation_data.action = None
    for pb in rig.pose.bones: pb.rotation_mode = 'QUATERNION'; pb.matrix_basis.identity()
    G = GRIP.get(two) if two else None
    # choose the hand roll and elbow swivel at every key, then interpolate them
    primary = {}
    for s in "rl":
        prev = 0.0
        for _, pose_, _ in frames_keys:
            h = pose_[s]
            if two and s == "l": continue
            r = GRIP[h["item"]]["r"] if h.get("item") else .016
            free = h.get("free", 24)
            roll, sw = best(s, h["grip"], h["k"], h["f"], r, range(-free, free + 1, 12), prev)
            h["roll"], h["sw"], prev = float(roll), float(sw), roll
    if two:
        for _, pose_, _ in frames_keys:
            h = pose_["r"]; k = h["k"].normalized()
            goal = h["grip"] + k * ((G["off"] if pose_["l"]["off"] is None else pose_["l"]["off"]) - G["gx"])
            roll, sw = best("l", goal, k, V((-.2, -1, 0)), G["r"], range(-180, 180, 15), 0)
            pose_["l"].update(roll=float(roll), sw=float(sw))
    frames = int(round(frames_keys[-1][0] * FPS)) + 1; poses = []; prev = {}; worst = 0.0; twist = 0.0; miss = 0.0
    keys = {s: [(t, p[s], e) for t, p, e in frames_keys] for s in "rl"}
    for i in range(frames):
        t = i / FPS
        for pb in rig.pose.bones: pb.matrix_basis.identity()
        bpy.context.view_layer.update()
        breathe = V((.0016 * math.sin(t * 2.3), 0, .0032 * math.sin(t * 2 * math.pi / (frames_keys[-1][0] if loop else 3.2))))
        item_axis = None
        for s in "rl":
            h = sample(keys[s], t)
            item = frames_keys[0][1][s].get("item")
            if two and s == "l":
                # off-hand IK: the grip point is read back from where the main hand really put the shaft
                origin, axis = item_axis
                want = (G["off"] if h["off"] is None else h["off"]) - G["gx"]
                fd, pd = hand_target("l", axis, Matrix.Rotation(math.radians(h["roll"]), 3, axis) @ V((.2, 1, 0)).normalized() * -1)
                # out of reach: the hand slides along the shaft (and may rotate its elbow) until it really holds it
                best_try = None
                for step, dsw in [(n, d) for n in range(21) for d in (0, 20, -20, 40, -40, 60, -60, 80, -80)]:
                    along = want * (1 - step * .035)
                    RH, end, centre, ang = solve("l", origin + axis * along, fd, pd, G["r"], h["sw"] + dsw)
                    rel = centre - origin; gap = (rel - axis * rel.dot(axis)).length
                    if best_try is None or gap < best_try[0]: best_try = (gap, along, dsw)
                    if gap < .003: break
                gap, along, dsw = best_try
                RH, end, centre, ang = solve("l", origin + axis * along, fd, pd, G["r"], h["sw"] + dsw)
                miss = max(miss, gap)
            else:
                r = GRIP[item]["r"] if item else .016
                k = h["k"].normalized()
                fd, pd = hand_target(s, k, Matrix.Rotation(math.radians(h["roll"]), 3, k) @ h["f"])
                goal = h["grip"] + breathe
                RH, end, centre, ang = solve(s, goal, fd, pd, r, h["sw"])
                f0, p0, k0, sign = hand_axes(s)
                if two and s == "r":
                    item_axis = (centre, (RH @ k0).normalized())
            twist = max(twist, abs(ang))
            for fi, deg in (h["curl"] or (CURL[item] if item else RELAX)).items():
                set_finger(s, fi, deg)
        bpy.context.view_layer.update()
        for n in ALL_PROPS:
            rig.pose.bones[n].scale = (1, 1, 1) if n in show else (.0005,) * 3
        bpy.context.view_layer.update()
        if extra: extra(t)
        bpy.context.view_layer.update()
        frame = {}
        for n in MOVING:
            pb = rig.pose.bones[n]; q = pb.rotation_quaternion.copy()
            if n in prev: q.make_compatible(prev[n])
            prev[n] = q; frame[n] = (q, pb.location.copy(), pb.scale.copy())
        poses.append(frame)
    a = bpy.data.actions.new("A_FP_" + name); a.use_fake_user = True; rig.animation_data.action = a
    for i, frame in enumerate(poses):
        for n, (q, loc, scl) in frame.items():
            pb = rig.pose.bones[n]; pb.rotation_quaternion = q; pb.location = loc; pb.scale = scl
            for path in ('rotation_quaternion', 'location', 'scale'):
                pb.keyframe_insert(path, frame=i + 1)
    CLIPS[name] = (a, frames)
    print("CLIP %s frames %d max forearm twist %.0f deg%s" % (name, frames, twist, "  off-hand gap mm %.1f" % (miss * 1000) if two else ""))

# posing is pure bone math: do not skin the meshes on every dependency update
for o in sc.objects:
    for m in o.modifiers: m.show_viewport = False
exec(open(os.path.join(HERE, "fp_clips.py")).read())
for o in sc.objects:
    for m in o.modifiers: m.show_viewport = True

# ---------- review renders from the player's eyes ----------
def setup_render():
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.location = EYE; cam.rotation_euler = (math.radians(90), 0, 0); cam.data.angle = math.radians(80); cam.data.clip_start = .05
    sc.render.engine = 'BLENDER_WORKBENCH'; sh = sc.display.shading; sh.light = 'STUDIO'; sh.color_type = 'TEXTURE'; sh.show_cavity = True
    sc.render.resolution_x, sc.render.resolution_y = 480, 270
    return cam
if "norender" not in sys.argv:
    cam = setup_render(); shots = []
    for name, at in [x for x in REVIEW if x[0] in CLIPS]:
        a, frames = CLIPS[name]; rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
        sc.frame_set(1 + int(at * FPS))
        cam.rotation_euler = (math.radians(90 - (38 if name.startswith("Butcher") else 8 if name in ("Knap", "Bind") else 0)), 0, 0)
        sc.render.filepath = f"{OUT}/r_{name}_{int(at * 100):03d}.png"; bpy.ops.render.render(write_still=True)
        shots.append(sc.render.filepath)
    open(f"{OUT}/shots.txt", "w").write("\n".join(shots))
    bpy.data.objects.remove(cam)

# ---------- export ----------
FBX = dict(use_selection=True, add_leaf_bones=False, mesh_smooth_type='FACE', use_armature_deform_only=False)
def select(*objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = rig
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "FPArms.blend"))
rig.animation_data.action = None
for pb in rig.pose.bones: pb.matrix_basis.identity()
select(rig, body, attire, *[o for o, _, _ in props.values() if o])
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "SK_FPArms.fbx"), bake_anim=False, **FBX)
for name, (a, frames) in CLIPS.items():
    for pb in rig.pose.bones: pb.matrix_basis.identity()
    rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]; sc.frame_start, sc.frame_end = 1, frames; sc.render.fps = FPS
    select(rig)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"{a.name}.fbx"), bake_anim=True, bake_anim_use_all_actions=False,
                             bake_anim_use_nla_strips=False, bake_anim_simplify_factor=0.0, **FBX)
print("BUILD_DONE", len(CLIPS))
