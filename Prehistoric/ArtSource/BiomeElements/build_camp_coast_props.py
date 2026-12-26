"""Camp, coast and highland props. Run: blender -b -P build_camp_coast_props.py
True scale (metres). The ground is z=0; bases reach below it so a slope never shows a gap.
Material slot names are surfaces; import_camp_props_ue.py builds one UE material for each."""
import math
import os
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "CampProps")
os.makedirs(OUT, exist_ok=True)


class Mesh:
    def __init__(self):
        self.bm = bmesh.new()
        self.slots = []

    def slot(self, name):
        if name not in self.slots:
            self.slots.append(name)
        return self.slots.index(name)

    def _tag(self, verts, mat, smooth=True):
        i = self.slot(mat)
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index, f.smooth = i, smooth

    def rock(self, mat, at, size, seed, rough=0.35, sub=3, angular=True):
        """Broken stone: a noisy sphere cut by random planes."""
        rng = random.Random(seed)
        vs = bmesh.ops.create_icosphere(self.bm, subdivisions=sub, radius=1.0)["verts"]
        cuts = [(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.6, 1))).normalized(), rng.uniform(0.55, 0.85)) for _ in range(9 if angular else 0)]
        rot = Matrix.Rotation(rng.uniform(0, 6.28), 3, "Z")
        for v in vs:
            p = v.co.copy()
            p *= 1.0 + rough * noise.fractal(p * 1.6 + Vector((seed, 0, 0)), 0.8, 2.0, 4)
            for n, d in cuts:
                over = p.dot(n) - d
                if over > 0:
                    p -= n * over * 0.92
            v.co = rot @ Vector((p.x * size[0] / 2, p.y * size[1] / 2, p.z * size[2] / 2)) + Vector(at)
        self._tag(vs, mat, not angular)

    def tube(self, mat, pts, radii, seed=0, sides=8, wobble=0.12, cap="Char"):
        """A limb, log or bone along a polyline with its own radius at every point."""
        rings = []
        for k, p in enumerate(pts):
            p = Vector(p)
            d = (Vector(pts[min(k + 1, len(pts) - 1)]) - Vector(pts[max(k - 1, 0)])).normalized()
            a = d.orthogonal().normalized()
            b = d.cross(a)
            ring = []
            for s in range(sides):
                t = s / sides * 6.28318
                r = radii[k] * (1 + wobble * noise.noise(Vector((s * 1.7, k * 0.9, seed))) * 2)
                ring.append(self.bm.verts.new(p + (a * math.cos(t) + b * math.sin(t)) * r))
            rings.append(ring)
        i = self.slot(mat)
        for r0, r1 in zip(rings, rings[1:]):
            for s in range(sides):
                f = self.bm.faces.new((r0[s], r0[(s + 1) % sides], r1[(s + 1) % sides], r1[s]))
                f.material_index, f.smooth = i, True
        for ring in (list(reversed(rings[0])), rings[-1]):
            f = self.bm.faces.new(ring)
            f.material_index = self.slot(cap or mat)

    def sheet(self, mat, nx, ny, fn):
        """A thin surface fn(u, v) -> point, seen from both sides (hides, kelp, blades)."""
        i = self.slot(mat)
        g = [[self.bm.verts.new(fn(x / nx, y / ny)) for x in range(nx + 1)] for y in range(ny + 1)]
        for y in range(ny):
            for x in range(nx):
                f = self.bm.faces.new((g[y][x], g[y][x + 1], g[y + 1][x + 1], g[y + 1][x]))
                f.material_index, f.smooth = i, True

    def shell(self, at, r, seed):
        """A ribbed cockle valve lying at a random tilt."""
        rng = random.Random(seed)
        m = Matrix.Rotation(rng.uniform(0, 6.28), 3, "Z") @ Matrix.Rotation(rng.uniform(-0.5, 0.5), 3, "X")
        up = -1 if rng.random() < 0.2 else 1

        def fn(u, v):
            a = (u - 0.5) * 2.4
            rr = r * v
            z = up * (math.sin(v * 2.6) * 0.38 + 0.05 * math.cos(u * 50) * v) * r
            return m @ Vector((math.sin(a) * rr, math.cos(a) * rr - r * 0.5, z)) + Vector(at)
        self.sheet("Shell" if rng.random() < 0.7 else "ShellDark", 12, 4, fn)

    def save(self, name):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        uv = self.bm.loops.layers.uv.new("UVMap")
        for f in self.bm.faces:
            n = f.normal
            ax = max(range(3), key=lambda i: abs(n[i]))
            for l in f.loops:
                c = l.vert.co
                l[uv].uv = (c.y, c.z) if ax == 0 else (c.x, c.z) if ax == 1 else (c.x, c.y)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        for s in self.slots:
            me.materials.append(bpy.data.materials.new(s))
        ob = bpy.data.objects.new(name, me)
        bpy.context.collection.objects.link(ob)
        ob.select_set(True)
        bpy.ops.export_scene.fbx(filepath=f"{OUT}/{name}.fbx", use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                                 axis_forward="-Z", axis_up="Y", mesh_smooth_type="FACE")
        print("EXPORTED", name, len(me.polygons), tuple(round(d, 2) for d in ob.dimensions))


R = random.Random


def hearth():
    m, rng = Mesh(), R(1)
    for i in range(13):
        a = i / 13 * 6.283
        m.rock("Stone", (0.62 * math.cos(a), 0.62 * math.sin(a), 0.04), (rng.uniform(.22, .34), rng.uniform(.18, .28), rng.uniform(.16, .24)), 10 + i)
    m.rock("Ash", (0, 0, -0.02), (1.05, 1.05, 0.12), 3, 0.15, 3, False)
    for i in range(7):
        a = i * 0.9 + rng.random()
        m.tube("Char", [(0.45 * math.cos(a), 0.45 * math.sin(a), 0.07), (0.05 * math.cos(a), 0.05 * math.sin(a), 0.15)], [0.05, 0.035], i)
    for i in range(40):
        m.rock("Char", (rng.gauss(0, .22), rng.gauss(0, .22), 0.04), (0.06, 0.05, 0.035), 100 + i, sub=1)
    m.save("SM_Camp_Hearth")


def woodpile():
    m, rng = Mesh(), R(2)
    for row, n in enumerate((8, 7, 5, 3)):
        for i in range(n):
            x = (i - (n - 1) / 2) * 0.17 + rng.uniform(-.02, .02)
            z = 0.06 + row * 0.13
            r, l = rng.uniform(.06, .085), rng.uniform(.8, 1.05)
            o = rng.uniform(-.08, .08)
            m.tube("Wood", [(x, -l / 2 + o, z), (x + rng.uniform(-.02, .02), o, z + rng.uniform(-.015, .015)), (x, l / 2 + o, z)], [r, r * .95, r * .9], row * 20 + i, cap="Heartwood")
    for x in (-0.76, 0.76):
        m.tube("Wood", [(x, 0, -0.3), (x * 1.04, 0, 0.55)], [0.05, 0.04], 7, cap="Heartwood")
    m.save("SM_Camp_Woodpile")


def knapping():
    m, rng = Mesh(), R(3)
    m.rock("Stone", (0, 0, 0.11), (0.55, 0.46, 0.34), 5, 0.25)
    m.rock("Stone", (0.12, 0.03, 0.31), (0.11, 0.09, 0.08), 6, 0.1, 2, False)
    for i, (x, y) in enumerate(((-.1, .05), (.42, -.2), (-.45, -.12))):
        m.rock("Obsidian", (x, y, 0.33 if i == 0 else 0.03), (0.17, 0.12, 0.1), 40 + i, 0.3, 2)
    for i in range(150):
        r, a = abs(rng.gauss(0, .38)) + .2, rng.uniform(0, 6.28)
        m.rock("Flint" if i % 4 else "Obsidian", (r * math.cos(a), r * math.sin(a), 0.008), (rng.uniform(.03, .09), rng.uniform(.02, .05), 0.012), 200 + i, 0.3, 1)
    m.tube("Antler", [(-.35, .3, .04), (-.15, .42, .045), (.08, .44, .035)], [.032, .026, .014], 9, cap="Bone")
    m.save("SM_Camp_KnapStation")


def bone(m, rng, at, length, rad, yaw):
    d = Vector((math.cos(yaw), math.sin(yaw), rng.uniform(-.2, .2))) * length / 2
    c = Vector(at)
    m.tube("Bone", [c - d, c - d * .8, c, c + d * .8, c + d], [rad * 1.7, rad * 1.1, rad * .75, rad, rad * 1.5], rng.randrange(999), 7, cap="Bone")


def midden(name, seed, shells):
    m, rng = Mesh(), R(seed)
    m.rock("Earth", (0, 0, -0.07), (1.7, 1.4, 0.4), seed, 0.25, 4, False)
    top = lambda x, y: 0.16 * max(0, 1 - (x / .85) ** 2 - (y / .7) ** 2)
    for i in range(520 if shells else 60):
        x, y = rng.gauss(0, .36), rng.gauss(0, .3)
        m.shell((x, y, top(x, y) + rng.uniform(.0, .04)), rng.uniform(.035, .075), seed + i)
    for i in range(14 if shells else 44):
        x, y = rng.gauss(0, .34), rng.gauss(0, .28)
        bone(m, rng, (x, y, top(x, y) + .02), rng.uniform(.12, .42), rng.uniform(.008, .022), rng.uniform(0, 6.28))
    if not shells:
        for i in range(2):
            for k in range(5):
                x = -.35 + k * .09 + i * .4
                m.tube("Bone", [(x, -.25, .05), (x, -.12, .26), (x, .06, .28), (x, .18, .1)], [.018, .016, .013, .006], k, 6, cap="Bone")
    m.save(name)


def bedding():
    m, rng = Mesh(), R(5)
    for i in range(420):
        x, y = rng.uniform(-.55, .55), rng.uniform(-.95, .95)
        a = rng.gauss(1.57, .5)
        d = Vector((math.cos(a), math.sin(a), 0)) * rng.uniform(.1, .2)
        c = Vector((x, y, rng.uniform(.0, .06)))
        m.tube("Straw", [c - d, c, c + d], [.004, .006, .002], i, 4, cap="Straw")
    for k, (mat, w, l, dx, dy, z) in enumerate((("Hide", 1.0, 1.7, 0, 0, .085), ("Fur", .8, .95, .08, -.3, .125))):
        def fn(u, v):
            x, y = (u - .5) * w, (v - .5) * l
            edge = 1 + .16 * noise.noise(Vector((u * 6, v * 6, k)))
            rim = max(abs(u - .5), abs(v - .5)) * 2
            return Vector((x * edge + dx, y * edge + dy, z + .03 * noise.noise(Vector((x * 6, y * 6, k))) - .07 * rim ** 6))
        m.sheet(mat, 24, 36, fn)
    m.tube("Fur", [(-.4, .72, .15), (0, .75, .17), (.4, .72, .15)], [.09, .13, .09], 3, 14, .3, cap="Fur")
    m.save("SM_Camp_Bedding")


def fish_rack():
    m, rng = Mesh(), R(6)
    for x in (-.9, .9):
        for y in (-.45, .45):
            m.tube("Wood", [(x, y, -.25), (x, y * .05, 1.45)], [.045, .032], int(x * 7 + y * 3), cap="Heartwood")
    for z, y in ((1.38, 0), (.95, -.16), (.95, .16)):
        m.tube("Wood", [(-1.05, y, z), (0, y, z - .02), (1.05, y, z)], [.028, .03, .026], int(z * 31), cap="Heartwood")
        for i in range(10):
            x, l = -.8 + i * .178 + rng.uniform(-.03, .03), rng.uniform(.24, .36)
            m.tube("DriedFish", [(x, y, z), (x, y, z - l * .25), (x, y, z - l * .6), (x, y, z - l * .85), (x + .02, y, z - l)], [.006, .034, .03, .008, .03], i, 8, cap="DriedFish")
    m.save("SM_Camp_FishRack")


def shell_bed():
    m, rng = Mesh(), R(7)
    for i in range(170):
        x, y = rng.gauss(0, .7), rng.gauss(0, .45)
        m.shell((x, y, rng.uniform(-.004, .012)), rng.uniform(.02, .055), 900 + i)
    for i in range(45):
        m.rock("Stone", (rng.gauss(0, .8), rng.gauss(0, .5), 0.004), (rng.uniform(.03, .09), .05, .03), 300 + i, sub=1)
    m.save("SM_Coast_ShellBed")


def kelp():
    m, rng = Mesh(), R(8)
    for i in range(34):
        x, y = rng.gauss(0, .5), rng.gauss(0, .3)
        a, l, w = rng.gauss(0, .6), rng.uniform(.5, 1.3), rng.uniform(.05, .11)

        def fn(u, v):
            s = math.sin(v * 9 + i) * .08
            px, py = v * l, (u - .5) * w * math.sin(min(v * 1.05, 1) * 3.0 + .12) + s
            return Vector((x + px * math.cos(a) - py * math.sin(a), y + px * math.sin(a) + py * math.cos(a),
                           .012 + .018 * math.sin(v * 17 + u * 4 + i) + i * .0006))
        m.sheet("Kelp", 3, 18, fn)
    for i in range(12):
        m.rock("Kelp", (rng.gauss(0, .5), rng.gauss(0, .3), .025), (.06, .05, .045), i, sub=2, angular=False)
    m.save("SM_Coast_Kelp")


def reeds(name, seed, n, height, spread, mat):
    m, rng = Mesh(), R(seed)
    for i in range(n):
        x, y = rng.gauss(0, spread), rng.gauss(0, spread)
        a, lean, h = rng.uniform(0, 6.28), rng.uniform(.08, .5), height * rng.uniform(.55, 1.1)
        w = rng.uniform(.007, .014)

        def fn(u, v):
            out = lean * v * v * h
            side = (u - .5) * w * (1 - v * .85)
            return Vector((x + math.cos(a) * out - math.sin(a) * side, y + math.sin(a) * out + math.cos(a) * side, -.08 + h * v * (1 - .2 * lean * v)))
        m.sheet(mat, 2, 6, fn)
        if mat == "Reed" and i % 9 == 0:
            m.tube("Seed", [(x, y, h * .95), (x, y, h * 1.12)], [.014, .014], i, 6, cap="Seed")
    m.save(name)


def tide_pool():
    m, rng = Mesh(), R(9)
    m.sheet("Water", 24, 24, lambda u, v: Vector(((u - .5) * 2.5 * math.sqrt(1 - .5 * (2 * v - 1) ** 2), (v - .5) * 1.9 * math.sqrt(1 - .5 * (2 * u - 1) ** 2), .06)))
    for i in range(30):
        a = i / 30 * 6.283 + rng.uniform(-.08, .08)
        s = rng.uniform(.35, .75)
        m.rock("WetStone", (1.25 * math.cos(a) * rng.uniform(.93, 1.1), .95 * math.sin(a) * rng.uniform(.93, 1.1), rng.uniform(-.02, .07)), (s, s * .8, s * .55), 400 + i)
    for i in range(30):
        x, y = rng.uniform(-.8, .8), rng.uniform(-.55, .55)
        if i % 3:
            m.shell((x, y, .07), rng.uniform(.025, .05), i)
        else:
            m.rock("WetStone", (x, y, .05), (.14, .11, .08), i, sub=2)
    m.save("SM_Coast_TidePool")


def driftwood():
    m, rng = Mesh(), R(10)
    for i in range(9):
        a, l = rng.gauss(0, .5), rng.uniform(1.0, 2.8)
        c = Vector((rng.gauss(0, .5), rng.gauss(0, .35), .07 + i * .025))
        d = Vector((math.cos(a), math.sin(a), rng.uniform(-.06, .08)))
        pts = [c + d * l * (t - .5) + Vector((0, rng.uniform(-.09, .09), rng.uniform(-.03, .05))) for t in (0, .25, .5, .75, 1)]
        r = rng.uniform(.04, .12)
        m.tube("Driftwood", pts, [r * 1.25, r, r * .9, r * .75, r * .35], i, 10, .28, cap="Driftwood")
        k = pts[2]
        m.tube("Driftwood", [k, k + Vector((rng.uniform(-.3, .3), rng.uniform(-.3, .3), rng.uniform(.1, .4)))], [r * .45, r * .12], i + 50, 7, .2, cap="Driftwood")
    m.save("SM_Coast_Driftwood")


def whale():
    """Coastal landmark: the ribs, spine and jaws of a stranded whale, tall enough to read from far off."""
    m, rng = Mesh(), R(11)
    for i in range(11):
        x = -4.2 + i * .82
        s = math.sin((i + 1.2) / 13 * math.pi)
        m.rock("Bone", (x, rng.uniform(-.06, .06), .22), (.6, .62, .5), 500 + i, .25, 3, False)
        for side in (-1, 1):
            if (i, side) in ((1, 1), (8, -1), (9, -1)):
                continue
            h, w = 3.6 * s, 1.75 * s
            m.tube("Bone", [(x, side * .2, .3), (x + .12, side * w * .8, h * .25), (x + .25, side * w, h * .6), (x + .35, side * w * .7, h * .93), (x + .4, side * w * .3, h)],
                   [.15, .13, .11, .075, .03], i * 3 + side, 9, cap="Bone")
    for side in (-1, 1):
        m.tube("Bone", [(4.6, side * .35, .15), (5.8, side * .95, .22), (7.0, side * .7, .14), (7.9, side * .1, .06)], [.2, .24, .16, .07], side + 5, 10, cap="Bone")
    m.rock("Bone", (4.9, 0, .35), (1.5, 1.2, .8), 77, .3, 4, False)
    m.save("SM_Coast_WhaleBones")


def spire():
    """Highland landmark: a leaning fang of black volcanic glass over a broken apron."""
    m, rng = Mesh(), R(12)
    for k, (x, y, h, w, lean) in enumerate(((0, 0, 9.0, 2.4, .16), (1.5, .6, 4.8, 1.5, .3), (-1.3, -.7, 3.2, 1.2, -.35), (.2, -1.5, 2.0, .9, -.1))):
        n = 6
        for j in range(n):
            t = j / n
            m.rock("Obsidian", (x + lean * h * t, y + .04 * h * t, h * t * .9), (w * (1 - .7 * t), w * (1 - .65 * t), h / n * 2.3), 600 + k * 10 + j, .18, 3)
    for i in range(70):
        r, a = rng.uniform(1.2, 3.8), rng.uniform(0, 6.28)
        s = rng.uniform(.12, .55) * (1.3 - r / 5)
        m.rock("Obsidian" if i % 3 else "Stone", (r * math.cos(a), r * math.sin(a), s * .15), (s, s * .7, s * .6), 700 + i, .3, 2)
    m.save("SM_High_ObsidianSpire")


def flint_cluster():
    m, rng = Mesh(), R(13)
    m.rock("Stone", (0, 0, .1), (1.1, .8, .55), 8, .3, 4)
    for i in range(16):
        a = rng.uniform(0, 6.28)
        r = rng.uniform(.1, .75)
        m.rock("Flint" if i % 3 else "Obsidian", (r * math.cos(a), r * .7 * math.sin(a), max(.03, .36 - r * .45)), (rng.uniform(.1, .26), .12, .13), 800 + i, .3, 2)
    m.save("SM_High_FlintNodules")


def overhang():
    """Rock shelter: a back wall and a jutting roof. The mouth faces +X and stands 3 m high."""
    m, rng = Mesh(), R(14)
    for i in range(9):
        a = math.radians(95 + i * 21.25)
        x, y = 3.3 * math.cos(a), 3.9 * math.sin(a)
        for j, z in enumerate((.5, 1.9, 3.0)):
            m.rock("Cliff", (x * (1 - .06 * j) - .3, y * (1 - .05 * j), z), (rng.uniform(2.0, 2.7), rng.uniform(2.0, 2.7), rng.uniform(1.8, 2.3)), 900 + i * 5 + j, .3, 4)
    for i, (x, y, sx, sy) in enumerate(((-2.1, -2.1, 4.2, 4.4), (-2.3, 1.9, 4.4, 4.6), (-1.2, 0, 4.8, 4.6), (-3.3, 0, 3.6, 6.5))):
        m.rock("Cliff", (x, y, 4.05 + .12 * i), (sx, sy, 1.5), 960 + i, .22, 5)
    for i in range(26):
        a = rng.uniform(1.4, 4.9)
        s = rng.uniform(.25, .9)
        m.rock("Cliff", (4.3 * math.cos(a), 4.9 * math.sin(a), s * .2), (s, s * .8, s * .65), 980 + i, .3, 2)
    m.save("SM_High_Overhang")


def cairn():
    m, rng = Mesh(), R(15)
    z = 0
    for i, s in enumerate((1.1, .92, .8, .66, .56, .45, .34, .24)):
        m.rock("Stone", (rng.uniform(-.06, .06), rng.uniform(-.06, .06), z + s * .17), (s, s * .85, s * .42), 1000 + i, .2, 3)
        z += s * .31
    m.tube("Antler", [(0, 0, z - .05), (.06, .02, z + .35), (.3, .05, z + .6)], [.04, .028, .01], 3, cap="Antler")
    m.tube("Antler", [(.06, .02, z + .3), (-.2, .0, z + .55)], [.024, .008], 4, cap="Antler")
    m.save("SM_High_Cairn")


for fn in (hearth, woodpile, knapping, bedding, fish_rack, shell_bed, kelp, tide_pool, driftwood, whale, spire, flint_cluster, overhang, cairn):
    fn()
midden("SM_Camp_ShellMidden", 20, True)
midden("SM_Camp_BoneMidden", 21, False)
reeds("SM_Coast_Reeds", 30, 130, 1.5, .28, "Reed")
reeds("SM_Coast_Marram", 31, 150, .65, .2, "Marram")
reeds("SM_High_Herb", 32, 70, .28, .08, "Herb")
