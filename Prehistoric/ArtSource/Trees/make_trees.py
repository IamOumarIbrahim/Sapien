"""Grows game-ready Pleistocene trees at true scale with three LODs each. Run: blender -b -P make_trees.py"""
import bpy, bmesh, math, random
from mathutils import Vector
from pathlib import Path

ROOT = Path(bpy.data.filepath or __file__).resolve().parent
TEX, FBX = ROOT / "tex", ROOT / "fbx"

class Mesh:
    def __init__(self):
        self.v, self.f, self.uv, self.m, self.n = [], [], [], [], []
    def face(self, pts, uvs, mat, normals):
        base = len(self.v)
        self.v += pts; self.f.append(tuple(range(base, base + len(pts))))
        self.uv.append(uvs); self.m.append(mat); self.n += normals

    def tube(self, path, radii, sides, mat, vscale=2.0):
        """Smooth tapered tube. Shared seam UVs run once around, V in metres / vscale."""
        rings, dist = [], 0.0
        for i, p in enumerate(path):
            d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            a = d.orthogonal().normalized() if abs(d.z) < 0.9 else Vector((1, 0, 0)) - d * d.x
            a.normalize(); b = d.cross(a)
            if i: dist += (p - path[i - 1]).length
            ring = []
            for k in range(sides + 1):
                t = math.tau * (k % sides) / sides
                nrm = a * math.cos(t) + b * math.sin(t)
                ring.append((p + nrm * radii[i], nrm))
            rings.append((ring, dist / vscale))
        reps = max(1, round(math.tau * radii[0] / vscale))
        for i in range(len(rings) - 1):
            (r0, v0), (r1, v1) = rings[i], rings[i + 1]
            for k in range(sides):
                u0, u1 = reps * k / sides, reps * (k + 1) / sides
                q = [r0[k], r0[k + 1], r1[k + 1], r1[k]]
                self.face([x[0] for x in q], [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], mat, [x[1] for x in q])

    def bough(self, root, yaw, pitch, length, width, droop, mat, centre, segs, roll=0.0):
        """A curved two-winged branch card. Normals bulge away from the trunk so the crown lights as a volume."""
        out = Vector((math.cos(yaw), math.sin(yaw), 0))
        side = Vector((-out.y, out.x, 0))
        spine = []
        for i in range(segs + 1):
            t = i / segs
            z = math.sin(pitch) * length * t - droop * length * (t * t)
            spine.append(root + out * (math.cos(pitch) * length * t) + Vector((0, 0, z)))
        def nrm(p):
            return ((p - centre).normalized() * 0.7 + Vector((0, 0, 0.6))).normalized()
        for wing, (va, vb) in ((-1, (0.0, 0.5)), (1, (0.5, 1.0))):
            off = side * (wing * width * 0.5 * math.cos(0.28)) + Vector((0, 0, -width * 0.5 * math.sin(0.28) + wing * roll))
            for i in range(segs):
                a, b = spine[i], spine[i + 1]
                u0, u1 = i / segs, (i + 1) / segs
                pa, pb = a + off, b + off
                if wing < 0: pts, uvs = [pa, pb, b, a], [(u0, va), (u1, va), (u1, vb), (u0, vb)]
                else:        pts, uvs = [a, b, pb, pa], [(u0, va), (u1, va), (u1, vb), (u0, vb)]
                self.face(pts, uvs, mat, [nrm(p) for p in pts])

    def cluster(self, pos, size, mat, centre, rng, planes):
        nrm = ((pos - centre).normalized() * 0.75 + Vector((0, 0, 0.55))).normalized()
        for k in range(planes):
            a = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.5, 0.5))).normalized()
            b = a.orthogonal().normalized()
            if k == 0: a, b = Vector((1, 0, 0)), Vector((0, 1, rng.uniform(-0.3, 0.3))).normalized()
            h = size * 0.5
            pts = [pos - a * h - b * h, pos + a * h - b * h, pos + a * h + b * h, pos - a * h + b * h]
            self.face(pts, [(0, 0), (1, 0), (1, 1), (0, 1)], mat, [nrm] * 4)

    def build(self, name, mats):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        uv = me.uv_layers.new(name="UVMap")
        for poly, uvs, m in zip(me.polygons, self.uv, self.m):
            poly.material_index = m; poly.use_smooth = True
            for li, c in zip(poly.loop_indices, uvs): uv.data[li].uv = c
        for m in mats: me.materials.append(m)
        me.normals_split_custom_set_from_vertices(self.n)
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        return ob

def material(name, tex, alpha):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; bsdf = nt.nodes["Principled BSDF"]
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(str(TEX / tex))
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.8
    if alpha: nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    return m

def trunk(mesh, rng, H, R, sides, segs, lean=0.012, flare=1.55, top=0.04):
    path, radii = [], []
    drift = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0)).normalized() * lean * H
    for i in range(segs + 1):
        t = (i / segs) ** 1.25
        z = -0.6 + t * (H + 0.6)
        path.append(Vector((drift.x * t * t + math.sin(t * 9) * R * 0.08, drift.y * t * t, z)))
        butt = 1.0 + (flare - 1.0) * math.exp(-max(z, 0) / (R * 1.6))
        radii.append(max(top, R * (1 - t) ** 0.82 + top) * butt)
    mesh.tube(path, radii, sides, 0)
    def at(z):
        for i in range(len(path) - 1):
            if path[i + 1].z >= z:
                k = (z - path[i].z) / (path[i + 1].z - path[i].z)
                return path[i].lerp(path[i + 1], k), radii[i] + (radii[i + 1] - radii[i]) * k
        return path[-1], radii[-1]
    return at

def roots(mesh, rng, R, sides):
    for k in range(6):
        a = k / 6 * math.tau + rng.uniform(-0.3, 0.3)
        d = Vector((math.cos(a), math.sin(a), 0))
        reach = R * rng.uniform(2.0, 3.2)
        mesh.tube([d * R * 0.6 + Vector((0, 0, R * 1.0)), d * R * 1.5 + Vector((0, 0, R * 0.12)), d * reach + Vector((0, 0, -R * 0.5))],
                  [R * 0.34, R * 0.22, R * 0.05], max(4, sides // 2), 0)

# H height, R butt radius, base = bare trunk share, spread = longest bough, n = boughs
CONIFERS = {
    "DouglasFirA": dict(H=52, R=1.05, base=0.34, spread=7.2, n=190, droop=0.20, pitch=(0.05, 0.55), leaf="Bough_Fir", bark="Fir", seed=11),
    "DouglasFirB": dict(H=44, R=0.80, base=0.42, spread=5.8, n=150, droop=0.24, pitch=(0.0, 0.5), leaf="Bough_Fir", bark="Fir", seed=12),
    "RedCedar":    dict(H=36, R=1.20, base=0.14, spread=7.0, n=200, droop=0.42, pitch=(0.0, 0.6), leaf="Bough_Cedar", bark="Cedar", seed=13),
    "Spruce":      dict(H=27, R=0.46, base=0.06, spread=4.6, n=200, droop=0.26, pitch=(-0.1, 0.55), leaf="Bough_Spruce", bark="Fir", seed=14),
    "Pine":        dict(H=23, R=0.50, base=0.45, spread=4.8, n=90,  droop=0.02, pitch=(0.1, 0.6), leaf="Bough_Pine", bark="Pine", seed=15),
    "YoungFir":    dict(H=8,  R=0.14, base=0.04, spread=2.2, n=90,  droop=0.12, pitch=(0.0, 0.6), leaf="Bough_Fir", bark="Fir", seed=16),
}
BROADLEAF = {
    "Alder":  dict(H=19, R=0.34, crown=5.6, n=520, leaf="Spray_Alder", bark="Alder", seed=21),
    "Maple":  dict(H=12, R=0.30, crown=5.0, n=430, leaf="Spray_Maple", bark="Alder", seed=22),
}

def conifer(c, lod):
    rng = random.Random(c["seed"]); m = Mesh()
    H, R = c["H"], c["R"]
    sides = (14, 8, 5)[lod]
    at = trunk(m, rng, H, R, sides, (18, 9, 4)[lod])
    if lod == 0:
        roots(m, rng, R, sides)
        for _ in range(int(H * 0.5) if c["base"] > 0.2 else 0):      # dead branch stubs on the bare bole
            z = rng.uniform(2.5, H * c["base"]); p, r = at(z); a = rng.random() * math.tau
            d = Vector((math.cos(a), math.sin(a), -0.15))
            m.tube([p + d * r * 0.7, p + d * (r + rng.uniform(0.3, 1.1))], [0.06, 0.015], 4, 0)
    n = int(c["n"] * (1.7, 0.7, 0.2)[lod]); widen = (1.15, 1.6, 2.4)[lod]
    for i in range(n):
        t = (i + rng.random() * 0.8) / n                              # 0 lowest crown, 1 top
        z = H * (c["base"] + (0.985 - c["base"]) * t)
        p, r = at(z)
        yaw = i * 2.39996 + rng.uniform(-0.35, 0.35)
        length = c["spread"] * (1.0 - t) ** 0.72 * min(1.0, 0.6 + t * 3.0) * rng.uniform(0.72, 1.12) + H * 0.022
        pitch = c["pitch"][0] + (c["pitch"][1] - c["pitch"][0]) * t + rng.uniform(-0.12, 0.12)
        root = p + Vector((math.cos(yaw), math.sin(yaw), 0)) * r * 0.6
        centre = Vector((p.x, p.y, z - length * 0.5))
        m.bough(root, yaw, pitch, length, length * 0.56 * widen, c["droop"] * rng.uniform(0.6, 1.3), 1, centre,
                (4, 2, 1)[lod], rng.uniform(-0.1, 0.1) * length)
        if lod == 0 and i % 2 == 0:                                    # hanging fringe gives the bough depth from the side
            m.bough(root, yaw + rng.uniform(-0.25, 0.25), pitch - 0.22, length * 0.8, length * 0.36, c["droop"] * 1.3, 1,
                    centre, 3, length * 0.2)
    top = at(H - 0.2)[0]
    for k in range(5):                                                # leader tuft
        m.bough(top - Vector((0, 0, H * 0.035)), k * 1.257, 1.15, H * 0.06, H * 0.028 * widen, 0.0, 1, top - Vector((0, 0, 2)), 1)
    return m

def broadleaf(c, lod):
    rng = random.Random(c["seed"]); m = Mesh()
    H, R, C = c["H"], c["R"], c["crown"]
    sides = (12, 7, 5)[lod]
    at = trunk(m, rng, H * 0.78, R, sides, (12, 6, 3)[lod], lean=0.05, flare=1.4)
    if lod == 0: roots(m, rng, R, sides)
    centre = Vector((0, 0, H - C * 0.95))
    tips = []
    for i in range(11):
        z = H * rng.uniform(0.32, 0.72); p, r = at(z); a = i * 2.39996
        end = centre + Vector((math.cos(a) * C * rng.uniform(0.55, 0.85), math.sin(a) * C * rng.uniform(0.55, 0.85), rng.uniform(-0.3, 0.7) * C))
        mid = p.lerp(end, 0.5) + Vector((0, 0, 0.8))
        if lod < 2 or i < 5: m.tube([p, mid, end], [r * 0.55, r * 0.3, 0.03], (7, 5, 4)[lod], 0)
        tips += [end, mid.lerp(end, 0.55)]
    n = int(c["n"] * (1.5, 0.55, 0.13)[lod]); grow = (1.0, 1.55, 2.9)[lod]
    for i in range(n):
        anchor = tips[i % len(tips)]
        off = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 0.7))) * C * 0.19
        m.cluster(anchor + off, rng.uniform(1.3, 2.0) * grow * C / 5.6, 1, centre, rng, (2, 1, 1)[lod])
    return m

def snag(lod):
    rng = random.Random(31); m = Mesh()
    H, R = 17, 0.6
    at = trunk(m, rng, H, R, (14, 8, 5)[lod], (12, 6, 3)[lod], lean=0.04, top=0.16)
    if lod == 0: roots(m, rng, R, 12)
    for i in range((14, 8, 4)[lod]):
        z = rng.uniform(H * 0.3, H * 0.93); p, r = at(z); a = i * 2.39996
        d = Vector((math.cos(a), math.sin(a), rng.uniform(-0.2, 0.7)))
        ln = rng.uniform(1.0, 3.6)
        m.tube([p, p + d * ln * 0.55 + Vector((0, 0, 0.2)), p + d * ln + Vector((0, 0, rng.uniform(-0.4, 0.9)))],
               [r * 0.45, r * 0.2, 0.02], (7, 5, 4)[lod], 0)
    return m

bpy.ops.wm.read_factory_settings(use_empty=True)
FBX.mkdir(exist_ok=True)
jobs = [(n, lambda lod, c=c: conifer(c, lod), c) for n, c in CONIFERS.items()]
jobs += [(n, lambda lod, c=c: broadleaf(c, lod), c) for n, c in BROADLEAF.items()]
jobs += [("Snag", snag, dict(bark="Cedar", leaf=None))]
made = []
for name, grow, c in jobs:
    mats = [material(f"MI_Bark_{c['bark']}", f"Bark_{c['bark']}_D.jpg", False)]
    mats[0].name = f"Bark_{c['bark']}"
    if c["leaf"]:
        mats.append(material(f"Leaf_{c['leaf']}", f"{c['leaf']}.png", True)); mats[1].name = c["leaf"]
    for lod in range(3):
        ob = grow(lod).build(f"SM_Tree_{name}_LOD{lod}", mats)
        bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=str(FBX / f"SM_Tree_{name}_LOD{lod}.fbx"), use_selection=True,
                                 mesh_smooth_type="FACE", axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL")
        tris = sum(len(p.vertices) - 2 for p in ob.data.polygons)
        print(f"TREE {name} LOD{lod} tris={tris} h={ob.dimensions.z:.1f} w={ob.dimensions.x:.1f}")
        if lod == 0: made.append(ob)
        else: bpy.data.objects.remove(ob)
    for mm in mats: mm.name = mm.name + "_used"

# review sheet: all LOD0 trees in a row at true scale with a 1.8 m figure
x = 0.0
for ob in made:
    w = ob.dimensions.x; ob.location.x = x + w / 2; x += w + 2.0
bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=1.8, location=(-2.0, 0, 0.9))
sc = bpy.context.scene
cam = bpy.data.cameras.new("c"); cam.type = "ORTHO"; cam.ortho_scale = x + 6
co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co)
co.location = (x / 2 - 2, -200, 26); co.rotation_euler = (math.pi / 2, 0, 0); sc.camera = co
sun = bpy.data.lights.new("s", "SUN"); sun.energy = 4
so = bpy.data.objects.new("s", sun); sc.collection.objects.link(so); so.rotation_euler = (0.8, 0.3, 0.5)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.45, 0.55, 0.7, 1)
sc.render.engine = "CYCLES"; sc.cycles.samples = 24; sc.cycles.device = "GPU"; sc.cycles.transparent_max_bounces = 64
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"; prefs.get_devices()
for d in prefs.devices: d.use = True
sc.render.resolution_x = 2000; sc.render.resolution_y = 700
sc.render.filepath = "/tmp/trees.png"; bpy.ops.render.render(write_still=True)
