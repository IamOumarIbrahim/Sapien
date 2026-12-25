"""Builds the hand-made props: blender -b -P build_crafted.py
Writes SM_*.fbx (cm-correct, pivot on the ground), bone/egg textures, materials.json and review.png."""
import bpy, bmesh, math, random, json, os
import numpy as np
from mathutils import Vector, Matrix, noise

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = HERE + "/tex"

# ------------------------------------------------------------------ generated textures (bone, egg, flint)
def fbm(n, octs, seed):
    rng = np.random.default_rng(seed); out = np.zeros((n, n)); amp = 1.0
    for o in range(octs):
        r = 4 << o
        g = rng.random((r, r))
        x = np.linspace(0, r, n, endpoint=False); i = x.astype(int); f = x - i; f = f * f * (3 - 2 * f)
        a = g[i % r][:, i % r]; b = g[i % r][:, (i + 1) % r]; c = g[(i + 1) % r][:, i % r]; d = g[(i + 1) % r][:, (i + 1) % r]
        out += amp * ((a * (1 - f) + b * f) * (1 - f[:, None]) + (c * (1 - f) + d * f) * f[:, None]); amp *= 0.55
    return (out - out.min()) / (out.max() - out.min())

def save_png(name, rgb):
    n = rgb.shape[0]
    img = bpy.data.images.new(name, n, n, alpha=True)
    img.pixels = np.dstack([rgb, np.ones((n, n))]).astype(np.float32).ravel()
    img.filepath_raw = f"{TEX}/{name}.jpg"; img.file_format = "JPEG"; img.save()

def make_set(name, base, dark, rough, seed, crack=0.0, speck=0.0):
    n = 1024
    a, b, c = fbm(n, 7, seed), fbm(n, 6, seed + 1), fbm(n, 8, seed + 2)
    mix = np.clip((a - 0.45) * 2.2, 0, 1)[..., None]
    col = np.array(base) * (1 - mix) + np.array(dark) * mix
    col *= (0.82 + 0.36 * c)[..., None]
    lines = np.clip(1 - np.abs(b - 0.5) * 90, 0, 1) * crack
    col *= (1 - 0.6 * lines)[..., None]
    dots = (np.random.default_rng(seed).random((n, n)) > 0.997) * speck
    col *= (1 - dots)[..., None]
    h = c * 1.2 + a - lines * 1.5
    gy, gx = np.gradient(h); nx, ny, nz = -gx * 6, -gy * 6, np.ones_like(gx); l = np.sqrt(nx * nx + ny * ny + nz * nz)
    save_png(name + "_diff", np.clip(col, 0, 1))
    save_png(name + "_norm", np.dstack([nx / l, ny / l, nz / l]) * 0.5 + 0.5)
    r = np.clip(rough + (c - 0.5) * 0.25, 0, 1); save_png(name + "_rough", np.dstack([r, r, r]))

make_set("bone", (0.66, 0.59, 0.45), (0.37, 0.28, 0.17), 0.72, 3, crack=1.0)
make_set("egg", (0.74, 0.68, 0.54), (0.52, 0.42, 0.28), 0.5, 9, speck=0.55)
make_set("flint", (0.20, 0.19, 0.18), (0.07, 0.065, 0.06), 0.35, 17)

# material name -> (texture set, metres covered by one texture tile, colour tint)
MATS = {
    "Bone": ("bone", 0.8, (1, 1, 1)), "Egg": ("egg", 0.25, (1, 1, 1)), "Twig": ("bark", 0.35, (1.25, 1.05, 0.8)),
    "Straw": ("wood", 0.25, (1.8, 1.45, 0.75)), "Bark": ("bark", 0.6, (1, 1, 1)), "Wood": ("wood", 0.7, (1, 0.9, 0.75)),
    "Rock": ("rock", 1.2, (1, 1, 1)), "FossilRock": ("rock", 1.0, (1.15, 1.02, 0.85)), "Flint": ("flint", 0.3, (1, 1, 1)),
    "Charcoal": ("bark", 0.4, (0.12, 0.11, 0.10)), "Ash": ("ash", 0.8, (1.3, 1.25, 1.2)), "Hide": ("bone", 0.4, (0.55, 0.36, 0.22)),
    "Ember": ("ash", 0.2, (1, 0.3, 0.05)), "Fossil": ("bone", 0.35, (0.55, 0.40, 0.27)),
}

def material(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; bsdf = nt.nodes["Principled BSDF"]
    sett, tile, tint = MATS[name]
    def tex(kind, data):
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(f"{TEX}/{sett}_{kind}.jpg", check_existing=True)
        if data: t.image.colorspace_settings.name = "Non-Color"
        uv = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (m["tile"], m["tile"], 1) if "tile" in m else (1, 1, 1)
        mp.name = "map_" + kind
        nt.links.new(uv.outputs["UV"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t
    mul = nt.nodes.new("ShaderNodeMixRGB"); mul.blend_type = "MULTIPLY"; mul.inputs["Fac"].default_value = 1
    mul.inputs["Color2"].default_value = (*tint, 1)
    nt.links.new(tex("diff", False).outputs["Color"], mul.inputs["Color1"])
    nt.links.new(mul.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex("rough", True).outputs["Color"], bsdf.inputs["Roughness"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(tex("norm", True).outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if name == "Ember":
        bsdf.inputs["Emission Color"].default_value = (1, 0.2, 0.02, 1); bsdf.inputs["Emission Strength"].default_value = 6
    return m

# ------------------------------------------------------------------ geometry helpers (metres)
parts = []
def obj_from(bm, mat, smooth=True):
    me = bpy.data.meshes.new("p"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("p", me); bpy.context.collection.objects.link(o)
    me.materials.append(material(mat))
    for p in me.polygons: p.use_smooth = smooth
    parts.append(o); return o

def tube(pts, radii, mat, sides=6, rough=0.0, smooth=True):
    """Capped tube through pts with a radius per point."""
    bm = bmesh.new(); rings = []
    pts = [Vector(p) for p in pts]; up = Vector((0.13, 0.27, 0.95)).normalized()
    for k, p in enumerate(pts):
        d = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized()
        a = d.cross(up).normalized(); b = d.cross(a).normalized()
        ring = []
        for s in range(sides):
            t = s / sides * 2 * math.pi
            r = radii[k] * (1 + rough * noise.noise((p + a * math.cos(t) + b * math.sin(t)) * 9))
            ring.append(bm.verts.new(p + (a * math.cos(t) + b * math.sin(t)) * r))
        rings.append(ring)
    for r0, r1 in zip(rings, rings[1:]):
        for s in range(sides):
            bm.faces.new((r0[s], r0[(s + 1) % sides], r1[(s + 1) % sides], r1[s]))
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from(bm, mat, smooth)

def curve(a, b, c, n):
    a, b, c = Vector(a), Vector(b), Vector(c)
    return [a * (1 - t) ** 2 + b * 2 * t * (1 - t) + c * t * t for t in (i / (n - 1) for i in range(n))]

def taper(r0, r1, n): return [r0 + (r1 - r0) * i / (n - 1) for i in range(n)]

def lump(center, size, mat, sub=4, amp=0.22, freq=2.2, seed=0, rot=0.0, smooth=False, flat_top=None):
    """Weathered stone: an icosphere pushed around by two octaves of noise."""
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    off = Vector((seed * 3.1, seed * 1.7, seed * 5.3)); R = Matrix.Rotation(rot, 3, "Z")
    for v in bm.verts:
        d = v.co.normalized()
        k = 1 + amp * noise.noise(d * freq + off) + amp * 0.45 * noise.noise(d * freq * 3 + off)
        p = Vector((d.x * size[0], d.y * size[1], d.z * size[2])) * k * 0.5
        if flat_top is not None and p.z > flat_top: p.z = flat_top + (p.z - flat_top) * 0.12
        v.co = R @ p + Vector(center)
    return obj_from(bm, mat, smooth)

def finish(name):
    """Joins the parts, unwraps without overlaps, records the tiling and exports."""
    global parts
    for o in bpy.context.selected_objects: o.select_set(False)
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    o = bpy.context.active_object; o.name = o.data.name = name; parts = []
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003)
    bpy.ops.object.mode_set(mode="OBJECT")
    me = o.data; uv = me.uv_layers[0].data
    area3 = sum(p.area for p in me.polygons); area_uv = 0
    for p in me.polygons:
        q = [uv[i].uv for i in p.loop_indices]
        area_uv += abs(sum(q[i].x * q[i - 1].y - q[i - 1].x * q[i].y for i in range(len(q)))) / 2
    metres_per_uv = math.sqrt(area3 / max(area_uv, 1e-9))
    info = {}
    for i, m in enumerate(me.materials):
        nm = f"{m.name}_{name}"; c = m.copy(); c.name = nm; me.materials[i] = c
        sett, tile, tint = MATS[m.name]; t = metres_per_uv / tile
        for node in c.node_tree.nodes:
            if node.type == "MAPPING": node.inputs["Scale"].default_value = (t, t, 1)
        info[nm] = {"set": sett, "tile": t, "tint": tint, "emissive": 6.0 if m.name == "Ember" else 0.0}
    bpy.ops.export_scene.fbx(filepath=f"{HERE}/{name}.fbx", use_selection=True, object_types={"MESH"},
                             apply_unit_scale=True, bake_space_transform=True, mesh_smooth_type="FACE",
                             path_mode="STRIP", axis_forward="-Y", axis_up="Z")
    return o, info

rnd = random.Random(7)
def U(a, b): return rnd.uniform(a, b)

# ------------------------------------------------------------------ 1. ground nest
def nest():
    lump((0, 0, 0.0), (0.82, 0.82, 0.09), "Twig", amp=0.12, freq=4)        # packed litter base
    for i in range(520):                                                    # woven wall
        a = U(0, 2 * math.pi); r = U(0.24, 0.41); span = U(0.6, 1.6)
        z = 0.02 + U(0, 1) * (0.15 - abs(r - 0.33) * 0.9)
        p = [((r + U(-0.04, 0.04)) * math.cos(a + span * t), (r + U(-0.04, 0.04)) * math.sin(a + span * t), max(0.008, z + U(-0.025, 0.025))) for t in (0, .25, .5, .75, 1)]
        w = U(0.004, 0.011)
        tube(p, taper(w, w * 0.45, 5), "Twig", sides=5)
    for i in range(520):                                                    # dry grass lining
        a = U(0, 2 * math.pi); r = U(0.0, 0.25); span = U(0.5, 1.5); z = 0.035 + r * r * 1.1
        p = [((r + 0.03 * t) * math.cos(a + span * t), (r + 0.03 * t) * math.sin(a + span * t), z + U(-0.008, 0.012)) for t in (0, .33, .66, 1)]
        tube(p, taper(0.0028, 0.001, 4), "Straw", sides=3)
    for (x, y, yaw, tilt) in [(-0.07, -0.02, 0.4, 1.45), (0.06, 0.04, 2.3, 1.55), (0.02, -0.085, 4.1, 1.35)]:
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
        R = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(tilt, 3, "Y")
        for v in bm.verts:
            c = v.co.copy(); k = 1 - 0.14 * max(c.z, 0)
            v.co = R @ Vector((c.x * 0.043 * k, c.y * 0.043 * k, c.z * 0.062)) + Vector((x, y, 0.083))
        obj_from(bm, "Egg")

# ------------------------------------------------------------------ 2. mammoth remains
def vertebra(x, z, s):
    lump((x, 0, z), (s * 0.85, s * 1.25, s), "Bone", sub=3, amp=0.3, seed=int(x * 40) + 90, smooth=True)
    tube(curve((x, 0, z), (x - 0.03, 0, z + s * 0.9), (x - 0.09, 0, z + s * 1.5), 5), taper(s * 0.2, s * 0.07, 5), "Bone", sides=6, rough=0.2)

def ribcage():
    for i in range(15):
        x = -1.5 + i * 0.2; s = 0.2 - abs(i - 6) * 0.007
        vertebra(x, 0.07, s)
    tube([(-1.55, 0, 0.05), (-0.2, 0, 0.06), (1.35, 0, 0.05)], [0.04, 0.05, 0.03], "Bone", sides=8, rough=0.3)
    for i in range(9):
        x = -1.15 + i * 0.25; h = 1.15 - abs(i - 3) * 0.1
        for side in (-1, 1):
            broken = rnd.random() < 0.22
            n = 14
            pts = [Vector((x + 0.14 * t * t + U(-.004, .004), side * (0.62 * math.sin(math.pi * t * 0.82)), 0.08 + h * math.sin(math.pi * t * 0.56) ** 1.0)) for t in (k / (n - 1) for k in range(n))]
            if broken:
                pts = pts[:rnd.randint(5, 8)]
            tube(pts, taper(0.052, 0.02 if not broken else 0.04, len(pts)), "Bone", sides=8, rough=0.25)
    for _ in range(5):                                                      # fallen rib pieces
        x, y = U(-1.4, 1.4), rnd.choice((-1, 1)) * U(0.7, 1.05); a = U(0, 6.28)
        tube(curve((x, y, 0.025), (x + 0.3 * math.cos(a), y + 0.3 * math.sin(a), 0.09), (x + 0.55 * math.cos(a + .5), y + 0.55 * math.sin(a + .5), 0.02), 8), taper(0.04, 0.022, 8), "Bone", sides=7, rough=0.25)
    # skull: domed cranium, narrow face, eye ridges and the two curving tusks
    lump((1.72, 0, 0.36), (0.62, 0.6, 0.68), "Bone", sub=5, amp=0.16, freq=2.6, seed=4, smooth=True)
    lump((2.02, 0, 0.22), (0.55, 0.36, 0.42), "Bone", sub=4, amp=0.2, seed=5, smooth=True)
    for side in (-1, 1):
        lump((1.95, side * 0.25, 0.40), (0.2, 0.14, 0.14), "Bone", sub=3, amp=0.25, seed=6, smooth=True)
        lump((2.02, side * 0.235, 0.315), (0.13, 0.11, 0.12), "Charcoal", sub=3, amp=0.1, seed=8, smooth=True)
        p = curve((2.15, side * 0.13, 0.18), (3.25, side * 0.55, -0.02), (3.05, side * 0.2, 0.72), 24)
        tube(p, [0.085 * (1 - (k / 23) ** 1.6) + 0.008 for k in range(24)], "Bone", sides=12, rough=0.06)

# ------------------------------------------------------------------ 3. ammonite fossil slab
def fossil():
    lump((0, 0, 0.02), (1.5, 1.15, 0.36), "FossilRock", sub=6, amp=0.2, freq=2.4, seed=11, flat_top=0.09)
    for i in range(9):
        a = U(0, 6.28); lump((0.78 * math.cos(a), 0.62 * math.sin(a), 0.01), (U(.09, .24),) * 2 + (U(.06, .12),), "FossilRock", sub=3, amp=0.35, seed=20 + i, rot=U(0, 6))
    def spiral(cx, cy, R, z):
        N = 900; turns = 2.9; pts, rad = [], []
        for k in range(N):
            t = k / (N - 1); th = t * turns * 2 * math.pi
            r = R * math.exp((t - 1) * turns * 0.78)
            pts.append((cx + r * math.cos(th), cy + r * math.sin(th), z + 0.008 * t))
            rad.append(max(0.006, r * 0.26 * (1 + 0.13 * math.sin(th * 22) ** 3)))
        tube(pts, rad, "Fossil", sides=14)
    spiral(-0.12, 0.03, 0.30, 0.092)
    spiral(0.42, -0.2, 0.11, 0.09)

# ------------------------------------------------------------------ 4. crafting table
def half_log(y, length, r, z, seed):
    n = 18; sides = 16
    bm = bmesh.new(); rings = []
    for k in range(n):
        x = -length / 2 + length * k / (n - 1); ring = []
        for s in range(sides):
            a = math.pi + math.pi * s / (sides - 1)          # lower half; the chord is the worked top
            q = 1 + 0.09 * noise.noise(Vector((x * 4 + seed, a * 3, 0.5)))
            ring.append(bm.verts.new((x, y + r * q * math.cos(a), z + r * q * math.sin(a))))
        rings.append(ring)
    faces_bark, faces_wood = [], []
    for r0, r1 in zip(rings, rings[1:]):
        for s in range(sides - 1): faces_bark.append(bm.faces.new((r0[s], r1[s], r1[s + 1], r0[s + 1])))
        faces_wood.append(bm.faces.new((r0[-1], r1[-1], r1[0], r0[0])))
    faces_wood += [bm.faces.new(rings[0]), bm.faces.new(list(reversed(rings[-1])))]
    for f in faces_wood: f.material_index = 1
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    o = obj_from(bm, "Bark", smooth=False); o.data.materials.append(material("Wood"))

def table():
    for i, x in enumerate((-0.42, 0.42)):                        # two cut stumps carry the top
        pts = [(x, 0, -0.04), (x, 0, 0.1), (x + 0.01, 0, 0.32), (x, 0, 0.555)]
        tube(pts, [0.2, 0.16, 0.14, 0.145], "Bark", sides=18, rough=0.18)
        tube([(x, 0, 0.53), (x, 0, 0.562)], [0.138, 0.136], "Wood", sides=18, rough=0.1, smooth=False)
    half_log(-0.135, 1.34, 0.135, 0.69, 1)
    half_log(0.135, 1.30, 0.135, 0.69, 5)
    for x in (-0.5, 0.5):                                        # hide lashing around the planks
        ring = [(x, 0.285 * math.cos(a), 0.62 + max(-0.075, 0.085 * math.sin(a))) for a in (k / 40 * 2 * math.pi for k in range(41))]
        tube(ring, [0.009] * 41, "Hide", sides=6)
    # work in progress on the top: hafted axe, hammerstone, flint flakes, cord
    tube([(-0.36, 0.08, 0.715), (0.02, 0.02, 0.718), (0.30, -0.03, 0.72)], [0.024, 0.02, 0.026], "Wood", sides=8, rough=0.15)
    lump((0.31, -0.035, 0.722), (0.09, 0.2, 0.055), "Flint", sub=3, amp=0.35, seed=31, rot=0.18)
    for k in range(5):
        tube([(0.262 + k * 0.011, -0.066, 0.712), (0.262 + k * 0.011, -0.03, 0.752), (0.262 + k * 0.011, 0.008, 0.712)], [0.0045] * 3, "Hide", sides=5)
    lump((-0.42, -0.13, 0.735), (0.13, 0.11, 0.09), "Rock", sub=4, amp=0.15, seed=33, smooth=True)
    for i in range(34):
        lump((U(-0.15, 0.55), U(-0.22, -0.08), 0.694), (U(.02, .06), U(.015, .035), 0.012), "Flint", sub=2, amp=0.5, seed=40 + i, rot=U(0, 6))
    for k in range(3):
        ring = [(-0.2 + (0.07 - k * 0.012) * math.cos(a), 0.19 + (0.07 - k * 0.012) * math.sin(a), 0.697 + k * 0.005) for a in (j / 30 * 2 * math.pi for j in range(31))]
        tube(ring, [0.006] * 31, "Hide", sides=5)

# ------------------------------------------------------------------ 5. campfire
def campfire():
    lump((0, 0, 0.0), (0.92, 0.92, 0.06), "Ash", sub=5, amp=0.1, freq=5, seed=50, smooth=True)
    for i in range(12):
        a = i / 12 * 2 * math.pi + U(-.08, .08); s = U(0.17, 0.25)
        lump((0.47 * math.cos(a), 0.47 * math.sin(a), 0.045), (s, s * U(.7, .9), s * U(.6, .8)), "Rock", sub=4, amp=0.3, seed=60 + i, rot=a + 1.57)
    for i in range(7):
        a = i / 7 * 2 * math.pi + 0.3
        tube([(0.36 * math.cos(a), 0.36 * math.sin(a), 0.035), (0.17 * math.cos(a), 0.17 * math.sin(a), 0.13), (-0.035 * math.cos(a), -0.035 * math.sin(a), 0.27 + U(-.02, .02))],
             [0.038, 0.034, 0.022], "Charcoal" if i % 3 else "Bark", sides=9, rough=0.25)
    for i in range(46):
        a, r = U(0, 6.28), U(0, 0.2)
        lump((r * math.cos(a), r * math.sin(a), 0.03), (U(.03, .07), U(.03, .06), U(.02, .04)), "Ember" if i % 3 == 0 else "Charcoal", sub=2, amp=0.4, seed=80 + i, rot=a)

bpy.ops.wm.read_factory_settings(use_empty=True)
manifest, built = {}, []
for name, fn in [("SM_Trace_GroundNest", nest), ("SM_Trace_MammothRibcage", ribcage), ("SM_Trace_FossilSlab", fossil),
                 ("SM_Prop_CraftingTable", table), ("SM_Prop_Campfire", campfire)]:
    fn(); o, info = finish(name); manifest.update(info); built.append(o)
    print("BUILT", name, sum(len(p.vertices) - 2 for p in o.data.polygons), "tris", [round(v, 2) for v in o.dimensions])
json.dump(manifest, open(HERE + "/materials.json", "w"), indent=1)

# ------------------------------------------------------------------ review renders
sc = bpy.context.scene; sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 800, 560
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.45, 0.52, 0.62, 1)
sun = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN")); sun.data.energy = 3.5; sun.rotation_euler = (0.75, 0.35, 0.5); sc.collection.objects.link(sun)
bpy.ops.mesh.primitive_plane_add(size=40); g = bpy.context.object
gm = bpy.data.materials.new("g"); gm.use_nodes = True; gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.09, 0.085, 0.04, 1); g.data.materials.append(gm)
cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); cam.data.lens = 55; sc.collection.objects.link(cam); sc.camera = cam
for o in built: o.hide_render = True
for o in built:
    o.hide_render = False
    ext = max(o.dimensions.x, o.dimensions.y); c = Vector((0.4 if "Rib" in o.name else 0, 0, o.dimensions.z * 0.3))
    cam.location = c + Vector((0.75, -1.15, 0.85)) * ext * 1.05
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = f"/tmp/crafted_{o.name}.png"; bpy.ops.render.render(write_still=True)
    o.hide_render = True
