"""Builds the nine prehistoric weapons, presentation set and renders.

blender -b --python build_weapons.py -- [preview|final|views]
Units are metres, all weapons share one true scale.
"""
import bpy, bmesh, math, random, sys, os
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.abspath(__file__))
MODE = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "preview"
random.seed(11)
bpy.ops.wm.read_factory_settings(use_empty=True)
SC = bpy.context.scene
TAU = math.tau


# ---------------------------------------------------------------- materials
class NT:
    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.t = self.m.node_tree
        self.b = next(n for n in self.t.nodes if n.type == "BSDF_PRINCIPLED")
        self.out = next(n for n in self.t.nodes if n.type == "OUTPUT_MATERIAL")

    def n(self, kind, **kw):
        node = self.t.nodes.new(kind)
        for k, v in kw.items():
            setattr(node, k, v)
        return node

    def link(self, a, b):
        self.t.links.new(a, b)

    def coords(self, scale=(1, 1, 1), kind="Object"):
        tc = self.n("ShaderNodeTexCoord")
        mp = self.n("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = scale
        self.link(tc.outputs[kind], mp.inputs["Vector"])
        return mp.outputs[0]

    def noise(self, vec, scale, detail=6, rough=0.6, distortion=0.0):
        n = self.n("ShaderNodeTexNoise")
        self.link(vec, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough
        n.inputs["Distortion"].default_value = distortion
        return n.outputs[0]

    def voronoi(self, vec, scale, feature="F1"):
        n = self.n("ShaderNodeTexVoronoi", feature=feature)
        self.link(vec, n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale
        return n.outputs[0]

    def ramp(self, fac, *stops):
        r = self.n("ShaderNodeValToRGB")
        els = r.color_ramp.elements
        while len(els) < len(stops):
            els.new(0.5)
        for e, (p, c) in zip(els, stops):
            e.position = p
            e.color = (*c, 1) if isinstance(c, tuple) else (c, c, c, 1)
        self.link(fac, r.inputs[0])
        return r.outputs[0]

    def mix(self, fac, a, b, blend="MIX"):
        m = self.n("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        for sock, v in ((m.inputs[0], fac), (m.inputs[6], a), (m.inputs[7], b)):
            if isinstance(v, (int, float)):
                sock.default_value = v
            elif isinstance(v, tuple):
                sock.default_value = (*v, 1)
            else:
                self.link(v, sock)
        return m.outputs[2]

    def attr(self, name):
        a = self.n("ShaderNodeAttribute")
        a.attribute_name = name
        return a.outputs["Fac"]

    def set(self, name, v):
        s = self.b.inputs[name]
        if isinstance(v, (int, float)):
            s.default_value = v
        elif isinstance(v, tuple):
            s.default_value = (*v, 1) if len(v) == 3 and s.type == "RGBA" else v
        else:
            self.link(v, s)

    def bump(self, height, strength, dist, normal=None):
        b = self.n("ShaderNodeBump")
        b.inputs["Strength"].default_value = strength
        b.inputs["Distance"].default_value = dist
        self.link(height, b.inputs["Height"])
        if normal:
            self.link(normal, b.inputs["Normal"])
        return b.outputs[0]

    def img(self, path, vec, data=False, box=False):
        t = self.n("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(ROOT, "PBR", path), check_existing=True)
        if data:
            t.image.colorspace_settings.name = "Non-Color"
        if box:
            t.projection = "BOX"
            t.projection_blend = 0.3
        self.link(vec, t.inputs["Vector"])
        return t.outputs[0]


def wood_mat(name, light, dark, rough=0.5):
    """Hand-worked sapling wood: long grain, mottling, grime, optional char."""
    g = NT(name)
    grain = g.noise(g.coords((2.2, 160, 160)), 1.0, 8, 0.62, 0.8)
    blotch = g.noise(g.coords((5, 28, 28)), 1.0, 5, 0.65)
    pores = g.noise(g.coords((160, 1500, 1500)), 1.0, 2, 0.5)
    col = g.mix(g.ramp(grain, (0.36, 0.0), (0.64, 1.0)), dark, light)
    col = g.mix(g.ramp(blotch, (0.42, 0.0), (0.72, 0.75)), col,
                tuple(c * 0.38 for c in dark))
    col = g.mix(g.ramp(pores, (0.56, 0.0), (0.66, 0.6)), col, tuple(c * 0.3 for c in dark))
    char = g.attr("char")
    cn = g.noise(g.coords((60, 60, 60)), 1.0, 8, 0.7)
    cm = g.n("ShaderNodeMath", operation="ADD")
    g.link(char, cm.inputs[0])
    cs = g.n("ShaderNodeMath", operation="SUBTRACT")
    g.link(cn, cs.inputs[0])
    cs.inputs[1].default_value = 0.5
    g.link(cs.outputs[0], cm.inputs[1])
    col = g.mix(g.ramp(cm.outputs[0], (0.08, 0.0), (0.45, 1.0)), col, (0.11, 0.035, 0.01))
    black = g.ramp(cm.outputs[0], (0.45, 0.0), (0.82, 1.0))
    col = g.mix(black, col, (0.008, 0.006, 0.005))
    paste = g.attr("paste")
    col = g.mix(paste, col, (0.012, 0.009, 0.004))
    g.set("Base Color", col)
    r = g.ramp(blotch, (0.3, rough - 0.12), (0.75, rough + 0.2))
    g.set("Roughness", g.mix(paste, r, (0.14, 0.14, 0.14)))
    n1 = g.bump(grain, 0.5, 0.0009)
    n2 = g.bump(pores, 0.4, 0.00025, n1)
    n3 = g.bump(g.ramp(g.voronoi(g.coords((70, 130, 130)), 1.0, "DISTANCE_TO_EDGE"), (0.0, 0.0), (0.12, 1.0)),
                0.0, 0.001, n2)
    g.set("Normal", n3)
    return g.m


def stone_mat(name, tint, rough=0.7, scale=9.0, bump=0.6):
    g = NT(name)
    v = g.coords((scale,) * 3)
    col = g.img("stone/rock_01_color_4k.jpg", v, box=True)
    mott = g.noise(g.coords((45,) * 3), 1.0, 7, 0.68)
    col = g.mix(1.0, col, g.ramp(mott, (0.3, tuple(c * 0.55 for c in tint)), (0.72, tint)), "MULTIPLY")
    speck = g.noise(g.coords((650,) * 3), 1.0, 2)
    col = g.mix(g.ramp(speck, (0.6, 0.0), (0.7, 0.7)), col, (0.55, 0.45, 0.33))
    g.set("Base Color", col)
    g.set("Roughness", g.ramp(mott, (0.3, rough - 0.15), (0.7, rough + 0.1)))
    n1 = g.bump(g.img("stone/rock_01_height_4k.jpg", v, True, True), bump, 0.004)
    g.set("Normal", g.bump(speck, 0.35, 0.0005, n1))
    return g.m


def flint_mat():
    g = NT("Knapped flint")
    band = g.noise(g.coords((30, 60, 60)), 1.0, 9, 0.72, 1.6)
    col = g.ramp(band, (0.34, (0.012, 0.011, 0.011)), (0.5, (0.06, 0.047, 0.038)),
                 (0.63, (0.17, 0.125, 0.085)), (0.78, (0.035, 0.03, 0.028)))
    fleck = g.noise(g.coords((700,) * 3), 1.0, 2)
    col = g.mix(g.ramp(fleck, (0.65, 0.0), (0.73, 0.5)), col, (0.3, 0.27, 0.22))
    col = g.mix(g.ramp(g.attr("edge"), (0.55, 0.0), (1.0, 0.75)), col, (0.3, 0.2, 0.12))
    g.set("Base Color", col)
    g.set("Roughness", g.ramp(band, (0.35, 0.2), (0.75, 0.42)))
    g.set("IOR", 1.54)
    n1 = g.bump(g.noise(g.coords((190,) * 3), 1.0, 5), 0.25, 0.0007)
    g.set("Normal", g.bump(fleck, 0.2, 0.0002, n1))
    return g.m


def bone_mat():
    g = NT("Aged bone")
    a = g.noise(g.coords((14, 55, 55)), 1.0, 7, 0.65)
    col = g.ramp(a, (0.32, (0.27, 0.17, 0.075)), (0.55, (0.62, 0.5, 0.3)), (0.75, (0.76, 0.67, 0.47)))
    pore = g.noise(g.coords((220, 900, 900)), 1.0, 2)
    pm = g.ramp(pore, (0.57, 0.0), (0.66, 1.0))
    col = g.mix(pm, col, (0.11, 0.065, 0.03))
    crack = g.ramp(g.voronoi(g.coords((11, 150, 150)), 1.0, "DISTANCE_TO_EDGE"), (0.0, 1.0), (0.035, 0.0))
    col = g.mix(crack, col, (0.13, 0.075, 0.035))
    col = g.mix(g.ramp(g.attr("edge"), (0.0, 0.0), (1.0, 0.25)), col, (0.8, 0.74, 0.57))
    g.set("Base Color", col)
    g.set("Roughness", g.ramp(a, (0.3, 0.55), (0.7, 0.36)))
    g.set("Subsurface Weight", 0.15)
    g.set("Subsurface Scale", 0.002)
    n1 = g.bump(pm, -0.35, 0.0004) if False else g.bump(pore, 0.3, -0.0003)
    g.set("Normal", g.bump(crack, 0.5, -0.0005, n1))
    return g.m


def fibre_mat(name, c1, c2, rough=0.6, twist=2600.0):
    """Sinew / plant fibre / rawhide cord. UV: u=length (m), v=around (0..1)."""
    g = NT(name)
    uv = g.coords((1, 1, 1), "UV")
    sep = g.n("ShaderNodeSeparateXYZ")
    g.link(uv, sep.inputs[0])
    m = g.n("ShaderNodeMath", operation="MULTIPLY_ADD")
    g.link(sep.outputs[0], m.inputs[0])
    m.inputs[1].default_value = twist
    mv = g.n("ShaderNodeMath", operation="MULTIPLY")
    g.link(sep.outputs[1], mv.inputs[0])
    mv.inputs[1].default_value = TAU * 3
    g.link(mv.outputs[0], m.inputs[2])
    s = g.n("ShaderNodeMath", operation="SINE")
    g.link(m.outputs[0], s.inputs[0])
    n = g.noise(g.coords((240,) * 3), 1.0, 6, 0.65)
    col = g.mix(g.ramp(n, (0.35, 0.0), (0.68, 1.0)), c2, c1)
    col = g.mix(g.ramp(s.outputs[0], (0.0, 0.45), (0.8, 0.0)), col, tuple(c * 0.3 for c in c2))
    g.set("Base Color", col)
    g.set("Roughness", rough)
    n1 = g.bump(s.outputs[0], 0.5, 0.00025)
    g.set("Normal", g.bump(g.noise(g.coords((1200,) * 3), 1.0, 3), 0.5, 0.0003, n1))
    return g.m


def leather_mat(name, tint, scale=7.0):
    g = NT(name)
    v = g.coords((scale,) * 3, "UV")
    col = g.img("leather/fabric_leather_01_color_4k.jpg", v)
    bw = g.n("ShaderNodeRGBToBW")
    g.link(col, bw.inputs[0])
    wear = g.noise(g.coords((30,) * 3), 1.0, 7, 0.7)
    c = g.mix(g.ramp(wear, (0.35, 0.0), (0.7, 1.0)), tuple(x * 0.4 for x in tint), tint)
    c = g.mix(0.75, c, g.ramp(bw.outputs[0], (0.0, 0.35), (0.4, 1.0)), "MULTIPLY")
    g.set("Base Color", c)
    g.set("Roughness", g.ramp(wear, (0.3, 0.72), (0.7, 0.48)))
    nm = g.n("ShaderNodeNormalMap")
    g.link(g.img("leather/fabric_leather_01_normal_gl_4k.jpg", v, True), nm.inputs["Color"])
    nm.inputs["Strength"].default_value = 0.8
    g.set("Normal", g.bump(wear, 0.4, 0.0012, nm.outputs[0]))
    return g.m


def pitch_mat(name, rough=0.22, ember=False):
    g = NT(name)
    a = g.noise(g.coords((110,) * 3), 1.0, 6, 0.65)
    col = g.ramp(a, (0.4, (0.006, 0.004, 0.003)), (0.68, (0.055, 0.027, 0.01)))
    g.set("Base Color", col)
    g.set("Roughness", g.ramp(a, (0.35, rough), (0.7, rough + 0.3)))
    g.set("Normal", g.bump(a, 0.6, 0.0015))
    if ember:
        e = g.noise(g.coords((75,) * 3), 1.0, 5, 0.7)
        g.set("Emission Color", g.ramp(e, (0.56, (0.0, 0.0, 0.0)), (0.64, (0.9, 0.08, 0.004)), (0.76, (1.0, 0.42, 0.05))))
        g.set("Emission Strength", 9.0)
    return g.m


def feather_mat():
    g = NT("Barred flight feather")
    uv = g.coords((1, 1, 1), "UV")
    sep = g.n("ShaderNodeSeparateXYZ")
    g.link(uv, sep.inputs[0])

    def math_(op, a, b):
        m = g.n("ShaderNodeMath", operation=op)
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                g.link(v, m.inputs[i])
        return m.outputs[0]

    u, v = sep.outputs[0], sep.outputs[1]
    slant = math_("ADD", u, math_("MULTIPLY", v, 0.022))
    barbs = math_("SINE", math_("MULTIPLY", slant, 4200.0), 0)
    wob = g.noise(g.coords((60,) * 3), 1.0, 4)
    bars = math_("SINE", math_("ADD", math_("MULTIPLY", slant, 260.0), math_("MULTIPLY", wob, 5.0)), 0)
    col = g.mix(g.ramp(bars, (0.05, 0.0), (0.55, 1.0)), (0.47, 0.38, 0.25), (0.065, 0.038, 0.02))
    col = g.mix(g.ramp(barbs, (-0.3, 0.45), (0.6, 0.0)), col, (0.025, 0.015, 0.008))
    g.set("Base Color", col)
    g.set("Roughness", 0.55)
    g.set("Sheen Weight", 0.3)
    g.set("Normal", g.bump(barbs, 0.6, 0.00025))
    return g.m


def cloth_mat():
    g = NT("Charcoal linen")
    v = g.coords((1, 1, 1))
    waves = []
    for axis in ((1, 0, 0), (0, 1, 0)):
        mp = g.coords((420 if axis[0] else 9, 420 if axis[1] else 9, 1))
        waves.append(g.noise(mp, 1.0, 2, 0.5))
    weave = g.mix(0.5, waves[0], waves[1])
    big = g.noise(v, 2.3, 8, 0.65)
    col = g.ramp(big, (0.3, (0.04, 0.034, 0.028)), (0.72, (0.082, 0.07, 0.057)))
    col = g.mix(1.0, col, g.ramp(weave, (0.3, 0.78), (0.7, 1.22)), "MULTIPLY")
    g.set("Base Color", col)
    g.set("Roughness", 0.93)
    g.set("Specular IOR Level", 0.2)
    g.set("Normal", g.bump(weave, 0.55, 0.0018))
    return g.m


M = dict(
    ash=wood_mat("Ash sapling", (0.33, 0.19, 0.085), (0.13, 0.062, 0.025)),
    yew=wood_mat("Oiled yew", (0.36, 0.15, 0.05), (0.13, 0.046, 0.016), 0.36),
    reed=wood_mat("Dogwood shoot", (0.42, 0.27, 0.12), (0.19, 0.1, 0.04), 0.46),
    stone=stone_mat("River cobble", (0.75, 0.66, 0.55), 0.62, bump=0.3),
    pebble=stone_mat("Sling stone", (0.5, 0.52, 0.52), 0.55, 14),
    flint=flint_mat(),
    bone=bone_mat(),
    sinew=fibre_mat("Dried sinew", (0.52, 0.34, 0.15), (0.2, 0.11, 0.045), 0.42),
    cord=fibre_mat("Plant fibre cord", (0.4, 0.27, 0.12), (0.16, 0.1, 0.045), 0.8, 1300),
    raw=fibre_mat("Rawhide string", (0.55, 0.4, 0.21), (0.27, 0.17, 0.075), 0.5, 700),
    leather=leather_mat("Tanned hide", (0.36, 0.16, 0.065)),
    wrap=leather_mat("Grip leather", (0.16, 0.066, 0.028), 12),
    pitch=pitch_mat("Pine pitch"),
    poison=pitch_mat("Toxin paste", 0.12),
    ember=pitch_mat("Smouldering fibre", 0.6, True),
    feather=feather_mat(),
    cloth=cloth_mat(),
)


# ---------------------------------------------------------------- mesh helpers
COL = None


def collection(name):
    global COL
    COL = bpy.data.collections.new(name)
    SC.collection.children.link(COL)
    return COL


def make(name, verts, faces, uvs, mat, attrs=None, smooth=True, sharp=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    layer = me.uv_layers.new(name="UVMap")
    i = 0
    for f in uvs:
        for uv in f:
            layer.data[i].uv = uv
            i += 1
    for k, vals in (attrs or {}).items():
        me.attributes.new(k, "FLOAT", "POINT").data.foreach_set("value", vals)
    me.materials.append(mat)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    if sharp:
        me.set_sharp_from_angle(angle=math.radians(sharp))
    ob = bpy.data.objects.new(name, me)
    COL.objects.link(ob)
    return ob


def resample(pts, n):
    """Catmull-Rom through control points, n samples."""
    pts = [Vector(p) for p in pts]
    if len(pts) == 2:
        return [pts[0].lerp(pts[1], i / (n - 1)) for i in range(n)]
    ext = [pts[0] * 2 - pts[1]] + pts + [pts[-1] * 2 - pts[-2]]
    out = []
    for i in range(n):
        t = i / (n - 1) * (len(pts) - 1)
        k = min(int(t), len(pts) - 2)
        f = t - k
        a, b, c, d = ext[k:k + 4]
        out.append(0.5 * ((2 * b) + (-a + c) * f + (2 * a - 5 * b + 4 * c - d) * f * f
                          + (-a + 3 * b - 3 * c + d) * f ** 3))
    return out


def sweep(name, path, section, mat, sides=24, attr=None, cap=True, sharp=None):
    """Tube along path. section(t, theta) -> (side, up) offsets in metres."""
    n = len(path)
    verts, faces, uvs, av = [], [], [], []
    up = Vector((0, 0, 1))
    prev = None
    lengths = [0.0]
    for i in range(1, n):
        lengths.append(lengths[-1] + (path[i] - path[i - 1]).length)
    for i, p in enumerate(path):
        tan = (path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized()
        if prev is None:
            ref = up if abs(tan.dot(up)) < 0.95 else Vector((0, 1, 0))
            u = (ref - tan * ref.dot(tan)).normalized()
        else:
            u = (prev - tan * prev.dot(tan)).normalized()
        prev = u
        s = tan.cross(u)
        t = i / (n - 1)
        for j in range(sides):
            th = TAU * j / sides
            a, b = section(t, th)
            v = p + s * a + u * b
            verts.append(v)
            if attr:
                av.append(attr(t, th))
    for i in range(n - 1):
        for j in range(sides):
            k = (j + 1) % sides
            faces.append((i * sides + j, i * sides + k, (i + 1) * sides + k, (i + 1) * sides + j))
            uvs.append([(lengths[i], j / sides), (lengths[i], (j + 1) / sides),
                        (lengths[i + 1], (j + 1) / sides), (lengths[i + 1], j / sides)])
    if cap:
        for i, rev in ((0, True), (n - 1, False)):
            ring = [i * sides + j for j in range(sides)]
            if rev:
                ring.reverse()
            faces.append(tuple(ring))
            uvs.append([(0.5 + 0.02 * math.cos(TAU * j / sides), 0.5 + 0.02 * math.sin(TAU * j / sides))
                        for j in range(sides)])
    attrs = {attr.__name__: av} if attr else None
    return make(name, verts, faces, uvs, mat, attrs, sharp=sharp)


def tube(name, pts, radius, mat, n=None, sides=10, fuzz=0.06):
    pts = [Vector(p) for p in pts]
    if n:
        pts = resample(pts, n)

    def sec(t, th):
        r = radius * (1 + fuzz * noise.noise(Vector((t * 90, th * 2, radius * 999))))
        return r * math.cos(th), r * math.sin(th)

    return sweep(name, pts, sec, mat, sides)


def shaft(name, x0, x1, radius, mat, bend=0.0, knots=(), char=None, seed=1, n=420, sides=40, facets=None):
    """Wooden shaft along +x. radius(x) in metres. Returns (object, centre(x))."""

    def centre(x):
        t = (x - x0) / (x1 - x0)
        w = math.sin(math.pi * max(0, min(1, t)))
        return Vector((x, bend * noise.noise(Vector((x * 2.6, seed, 0))) * w,
                       bend * 0.4 * noise.noise(Vector((x * 2.6, 0, seed))) * w))

    path = [centre(x0 + (x1 - x0) * i / (n - 1)) for i in range(n)]

    def sec(t, th):
        x = x0 + (x1 - x0) * t
        r = radius(x)
        r *= 1 + 0.035 * noise.noise(Vector((x * 14, math.cos(th) * 1.5, math.sin(th) * 1.5 + seed)))
        for kx, kth, h in knots:
            d = math.atan2(math.sin(th - kth), math.cos(th - kth))
            r += h * math.exp(-((x - kx) / 0.012) ** 2 - (d / 0.55) ** 2)
        if facets:  # hand-scraped flats near the point
            f0, k = facets
            if x > f0:
                flat = math.cos(math.pi / k) / math.cos((th % (TAU / k)) - math.pi / k)
                r *= 1 - min(1, (x - f0) / 0.06) * (1 - flat)
        return r * math.cos(th), r * math.sin(th)

    def char_(t, th):
        x = x0 + (x1 - x0) * t
        return char(x) if char else 0.0

    char_.__name__ = "char"
    return sweep(name, path, sec, mat, sides, char_), centre


def smooth01(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def interp(x, table):
    if x <= table[0][0]:
        return table[0][1]
    for (a, va), (b, vb) in zip(table, table[1:]):
        if x <= b:
            return va + (vb - va) * (x - a) / (b - a)
    return table[-1][1]


def blade(name, x0, length, left, right, thick, mat, scars=0, serr=0.0, seed=1, nu=260, nv=90, ridge=0.0):
    """Two-faced point lying in the xy plane. left/right(t) = half widths, thick(t) = half thickness."""
    rnd = random.Random(seed)
    sc = {1: [], -1: []}
    for side in (1, -1):
        for edge in (1, -1):
            t = 0.06 + rnd.random() * 0.04
            while t < 0.97:
                step = (0.7 + rnd.random() * 0.7) / max(scars, 1)
                if scars:
                    w = (left if edge > 0 else right)(t)
                    rx = step * length * 0.72
                    ry = w * (0.75 + rnd.random() * 0.4)
                    sc[side].append((t * length, edge * w * 1.02, rx, ry, 0.28 + rnd.random() * 0.18,
                                     0.25 + rnd.random() * 0.3))
                t += step
    verts, faces, uvs, edge_attr = [], [], [], []
    ids = {}
    for side in (1, -1):
        for i in range(nu + 1):
            t = i / nu
            wl, wr = left(t), right(t)
            for j in range(nv + 1):
                v = -1 + 2 * j / nv
                rim = j in (0, nv) or i in (0, nu)
                key = (i, j) if rim else (i, j, side)
                if key in ids:
                    continue
                w = wl if v > 0 else wr
                y = v * w
                x = t * length
                if serr and j in (0, nv):
                    s = noise.noise(Vector((x / length * 38, v * 3, seed)))
                    y *= 1 + serr * s * 1.6
                lens = max(0.0, 1 - abs(v) ** 1.6) ** 0.85
                z = thick(t) * lens
                z *= 1 + ridge * max(0, 1 - abs(v) * 3)
                if scars:
                    cut = 0.0
                    for sx, sy, rx, ry, depth, skew in sc[side]:
                        dx = (x - sx + (abs(y - sy)) * skew) / rx
                        dy = (y - sy) / ry
                        d = dx * dx + dy * dy
                        if d < 1:
                            cut = max(cut, depth * (1 - d))
                    z *= 1 - cut
                    z += thick(t) * 0.05 * noise.noise(Vector((x * 260, y * 260, side + seed))) * lens
                ids[key] = len(verts)
                verts.append(Vector((x0 + x, y, side * z)))
                edge_attr.append(abs(v) ** 4)
        for i in range(nu):
            for j in range(nv):
                q = []
                for a, b in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                    k = (a, b) if (b in (0, nv) or a in (0, nu)) else (a, b, side)
                    q.append(ids[k])
                if side < 0:
                    q.reverse()
                if len(set(q)) < 3:
                    continue
                faces.append(tuple(q))
                uvs.append([(verts[k].x * 6 + (0 if side > 0 else 0.5), verts[k].y * 6 + 0.5) for k in q])
    ob = make(name, verts, faces, uvs, mat, {"edge": edge_attr}, sharp=32 if scars else 42)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def wrap(name, x0, x1, a_of, b_of, cord, mat, centre, pitch=2.05, phase=0.0, jitter=0.25, end_tail=True):
    """Tight helical binding around an elliptical cross-section a(y) x b(z)."""
    turns = (x1 - x0) / (cord * pitch)
    n = int(turns * 30) + 2
    pts = []
    for i in range(n):
        t = i / (n - 1)
        th = phase + TAU * turns * t
        x = x0 + (x1 - x0) * t + cord * jitter * noise.noise(Vector((t * turns, 7.1, 0)))
        c = centre(x)
        a = a_of(x) + cord * 0.62
        b = b_of(x) + cord * 0.62
        pts.append(c + Vector((x - c.x, a * math.cos(th), b * math.sin(th))))
    tube(name, pts, cord, mat, sides=8, fuzz=0.14)
    if end_tail:  # tucked, loose end of the cord
        p = pts[-1]
        c = centre(p.x)
        d = (p - c)
        tube(name + " tail", [p, p + Vector((cord * 3, 0, 0)) + d * 0.12,
                              p + Vector((cord * 9, 0, 0)) + d * 0.22 + Vector((0, cord * 3, 0))],
             cord * 0.75, mat, n=14, sides=7, fuzz=0.2)


def blob(name, centre, rx, ry, rz, mat, rough=0.25, seed=3, sub=5):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1)
    verts = []
    for v in bm.verts:
        d = v.co.normalized()
        k = 1 + rough * noise.fractal(d * 1.7 + Vector((seed, 0, 0)), 1.0, 2.0, 4)
        verts.append(Vector((d.x * rx * k, d.y * ry * k, d.z * rz * k)) + Vector(centre))
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    uvs = []
    for f in faces:
        uvs.append([(verts[i].x * 8, verts[i].y * 8) for i in f])
    return make(name, verts, faces, uvs, mat)


def hafted_point(prefix, x_tip, shaft_r, plen, half_w, half_t, mat, centre, bind_len, cord, kind="flint", seed=1):
    """Point set into a split shaft end: jaws, tang, pitch and sinew lashing.

    Returns the x where the split starts (end of the full-round shaft)."""
    base = x_tip - plen
    split = base - bind_len * 0.55
    mouth = base + bind_len * 0.45
    tang_w = shaft_r * 1.04

    def outline(t):
        x = t * plen
        tang = tang_w * (0.55 + 0.45 * smooth01(0, bind_len * 0.3, x))
        if x < bind_len * 0.45:
            return tang
        s = (x - bind_len * 0.45) / (plen - bind_len * 0.45)
        if kind == "flint":  # notched shoulders then leaf-shaped blade
            bell = interp(s, [(0, tang_w), (0.07, tang_w * 0.9), (0.17, half_w * 0.97), (0.33, half_w),
                              (0.55, half_w * 0.86), (0.75, half_w * 0.57), (0.9, half_w * 0.27), (1, 0.00025)])
            return bell
        return interp(s, [(0, tang_w), (0.18, half_w * 0.8), (0.45, half_w * 0.72), (0.8, half_w * 0.34),
                          (1, 0.0002)])

    def barbed(t, offs):
        w = outline(t)
        x = t * plen
        for o in offs:  # backward facing barbs cut into the outline
            d = x / plen - o
            if 0 <= d < 0.16:  # swept hook: quick rounded heel, long concave ramp to the tip side
                w += half_w * 0.72 * (1 - d / 0.16) ** 1.7 * smooth01(-0.022, 0.022, d)
        return w

    def thick(t):
        x = t * plen
        if x < bind_len * 0.5:
            return half_t * 0.72
        s = (x - bind_len * 0.5) / (plen - bind_len * 0.5)
        return interp(s, [(0, half_t * 0.72), (0.15, half_t), (0.55, half_t * 0.8), (0.85, half_t * 0.45),
                          (1, 0.0003)])

    if kind == "flint":
        blade(prefix + " flint point", base, plen, outline, outline, thick, mat,
              scars=11, serr=0.085, seed=seed)
    elif kind == "bone":
        blade(prefix + " barbed bone point", base, plen, lambda t: barbed(t, (0.33, 0.51, 0.68)),
              outline, lambda t: thick(t) * 1.35, mat, seed=seed, nu=420, ridge=0.18)
    else:
        blade(prefix + " barbed point", base, plen, lambda t: barbed(t, (0.42, 0.66)),
              lambda t: barbed(t, (0.54,)), thick, mat, seed=seed, nu=360, ridge=0.15)

    # two jaws of the split shaft clamp the tang from above and below
    gap = half_t * 0.62

    def jaw_h(x):
        return interp(x, [(split, shaft_r), (base, shaft_r * 1.16), (mouth - 0.3 * (mouth - base), shaft_r * 1.05),
                          (mouth, gap + shaft_r * 0.2)])

    for sgn, label in ((1, "upper"), (-1, "lower")):
        path = [centre(split - 0.004 + (mouth - split + 0.004) * i / 59) for i in range(60)]

        def sec(t, th, sgn=sgn):
            x = split + (mouth - split) * t
            h = jaw_h(x)
            g = gap * smooth01(split - 0.004, split + bind_len * 0.3, x)
            w = shaft_r * interp(x, [(split, 1.0), (base, 1.04), (mouth, 0.72)])
            a = w * math.cos(th)
            b = h * math.sin(th)
            b = max(b, g) if sgn > 0 else min(b, -g)
            return a, b

        # sweep frame has side = tan x up = -y, up = z
        sweep(prefix + f" {label} jaw", path, sec, shaft_mat_of[prefix], 40, sharp=50)

    def a_of(x):
        return max(shaft_r * 1.04, outline(max(0, (x - base) / plen)) if x > base else 0) * 1.0

    def b_of(x):
        return jaw_h(x) * 0.99

    # pine pitch packed in the split mouth and under the lashing
    for sgn in (1, -1):
        blob(prefix + " pitch", centre(mouth - bind_len * 0.11) + Vector((0, 0, sgn * gap * 1.0)),
             bind_len * 0.13, shaft_r * 0.56, shaft_r * 0.2, M["pitch"], 0.3, seed + sgn, 4)
    wrap(prefix + " lashing", split - cord * 4, mouth - cord * 0.8, a_of, b_of, cord, M["sinew"], centre)
    wrap(prefix + " lashing over", base - bind_len * 0.12, base + bind_len * 0.2,
         lambda x: a_of(x) + cord * 1.5, lambda x: b_of(x) + cord * 1.5, cord * 0.95, M["sinew"], centre,
         pitch=2.9, phase=2.0, jitter=0.6)
    return split


shaft_mat_of = {}
WEAPONS = []  # (key, label, collection)


def weapon(key, label):
    c = collection(label.title())
    WEAPONS.append((key, label, c))
    return c


# ---------------------------------------------------------------- 1 throwing stone
def throwing_stone(name, centre, rx, ry, rz, mat, seed, flats=7, rough=0.16):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=7, radius=1)
    rnd = random.Random(seed)
    planes = [(Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized(),
               0.8 + rnd.random() * 0.16) for _ in range(flats)]
    verts = []
    for v in bm.verts:
        d = v.co.normalized()
        p = d * (1 + rough * noise.fractal(d * 1.3 + Vector((seed, 2, 1)), 1.0, 2.1, 5))
        for n_, off in planes:  # soft water-worn facets
            over = p.dot(n_) - off
            if over > 0:
                p -= n_ * over * 0.82
        p *= 1 + 0.012 * noise.fractal(d * 9, 1.0, 2.0, 4)
        pit = noise.noise(d * 14 + Vector((seed, 0, 0)))
        if pit > 0.45:
            p *= 1 - 0.05 * (pit - 0.45)
        verts.append(Vector((p.x * rx, p.y * ry, p.z * rz)) + Vector(centre))
    faces = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    uvs = []
    for f in faces:
        ds = [(verts[i] - Vector(centre)).normalized() for i in f]
        us = [math.atan2(d.y, d.x) / TAU + 0.5 for d in ds]
        if max(us) - min(us) > 0.5:
            us = [u + 1 if u < 0.5 else u for u in us]
        uvs.append([(u, math.asin(max(-1, min(1, d.z))) / math.pi + 0.5) for u, d in zip(us, ds)])
    return make(name, verts, faces, uvs, mat, sharp=50)


weapon("stone", "THROWING STONE")
throwing_stone("Hand stone", (0, 0, 0), 0.062, 0.048, 0.037, M["stone"], 5, 6, 0.07)


# ---------------------------------------------------------------- 2 fire-hardened spear
weapon("firespear", "FIRE-HARDENED SPEAR")
shaft("Fire-hardened shaft", -1.0, 1.0,
      lambda x: interp(x, [(-1.0, 0.0045), (-0.998, 0.0095), (-0.993, 0.013), (-0.982, 0.0150), (-0.6, 0.0158), (0.2, 0.0150), (0.62, 0.0138),
                           (0.80, 0.0112), (0.91, 0.0068), (0.975, 0.0028), (1.0, 0.0005)]),
      M["ash"], bend=0.014, knots=[(-0.62, 1.2, 0.0032), (-0.08, 2.4, 0.0028), (0.41, 0.4, 0.0030)],
      char=lambda x: smooth01(0.70, 0.95, x), seed=4, n=900, facets=(0.80, 7))


# ---------------------------------------------------------------- 3 flint spear
def haft_spear(key, label, kind, mat, plen, half_w, half_t, bind, seed):
    weapon(key, label)
    r = 0.0145
    shaft_mat_of[key] = M["ash"]
    x_tip = 1.0
    split = x_tip - plen - bind * 0.55
    _, centre = shaft(label.title() + " shaft", -1.0, split,
                      lambda x: interp(x, [(-1.0, 0.0045), (-0.998, 0.0095), (-0.993, 0.013), (-0.982, 0.0148), (-0.5, 0.0155), (split, r)]),
                      M["ash"], bend=0.012,
                      knots=[(-0.55 + seed * 0.02, seed, 0.003), (0.18, seed * 2.1, 0.0028)], seed=seed, n=700)
    hafted_point(key, x_tip, r, plen, half_w, half_t, mat, centre, bind, 0.0017, kind, seed)
    # hide hand grip with stitched-on cord at both ends
    path = [centre(-0.2 + 0.24 * i / 79) for i in range(80)]

    def sec(t, th):
        x = -0.2 + 0.24 * t
        rr = 0.0167 + 0.0004 * math.sin(x * TAU / 0.022 + th) + 0.0002 * noise.noise(Vector((x * 80, th, 0)))
        return rr * math.cos(th), rr * math.sin(th)

    if kind == "flint":
        sweep(label.title() + " hide grip", path, sec, M["wrap"], 40)
        for a in (-0.212, 0.028):
            wrap(label.title() + " grip tie", a, a + 0.024, lambda x: 0.0158, lambda x: 0.0158,
                 0.0015, M["cord"], centre)
    else:
        wrap(label.title() + " cord grip", -0.19, 0.04, lambda x: 0.0153, lambda x: 0.0153,
             0.0019, M["cord"], centre, pitch=2.0)


haft_spear("flintspear", "FLINT SPEAR", "flint", M["flint"], 0.17, 0.030, 0.0068, 0.085, 2)


# ---------------------------------------------------------------- 4 self bow
weapon("bow", "SELF BOW")
HALF, BRACE = 0.76, 0.16


def bow_y(x):
    u = abs(x) / HALF
    return -BRACE * (u ** 2.1) * (1 - 0.0)


bow_path = [Vector((x, bow_y(x), 0)) for x in (-HALF + 2 * HALF * i / 599 for i in range(600))]


def bow_sec(t, th):
    x = -HALF + 2 * HALF * t
    u = abs(x) / HALF
    w = interp(u, [(0, 0.0150), (0.09, 0.0150), (0.17, 0.0185), (0.55, 0.0155), (0.92, 0.0090),
                   (0.94, 0.0062), (0.955, 0.0062), (0.968, 0.0088), (0.99, 0.0064), (0.997, 0.0043), (1.0, 0.0016)])
    h = interp(u, [(0, 0.0165), (0.09, 0.0160), (0.2, 0.0108), (0.6, 0.0095), (0.92, 0.0072), (0.99, 0.0058), (0.997, 0.0040), (1.0, 0.0016)])
    c, s = math.cos(th), math.sin(th)
    # D section: flat back (away from string), rounded belly
    a = w * math.copysign(abs(c) ** 0.8, c)
    b = h * math.copysign(abs(s) ** 0.8, s)
    return a, b


sweep("Yew bow stave", bow_path, bow_sec, M["yew"], 44)
grip_path = [Vector((x, bow_y(x), 0)) for x in (-0.062 + 0.124 * i / 89 for i in range(90))]


def grip_sec(t, th):
    x = -0.062 + 0.124 * t
    a, b = bow_sec((x + HALF) / (2 * HALF), th)
    k = 1.085 + 0.022 * math.sin(x * TAU / 0.017 + th)
    return a * k, b * k


sweep("Bow leather grip", grip_path, grip_sec, M["wrap"], 44)
for gx in (-0.076, 0.062):
    wrap("Grip binding", gx, gx + 0.015, lambda x: 0.0152, lambda x: 0.0165, 0.0013, M["sinew"],
         lambda x: Vector((x, bow_y(x), 0)))
NX = HALF * 0.9475
string_y = bow_y(NX)
tube("Twisted rawhide string", [(-NX, string_y - 0.0068, 0), (-NX * 0.5, string_y - 0.0068, -0.006),
                                (0, string_y - 0.0068, -0.008), (NX * 0.5, string_y - 0.0068, -0.006),
                                (NX, string_y - 0.0068, 0)], 0.0022, M["raw"], n=400, sides=10)
for sgn in (-1, 1):
    ctr = Vector((sgn * NX, bow_y(NX), 0))
    slope = -BRACE * 2.1 * (NX / HALF) ** 1.1 / HALF * sgn
    tang = Vector((1, slope, 0)).normalized()
    side = Vector((-tang.y, tang.x, 0))
    for k in range(4):  # string loop seated in the nock groove
        off = (k - 1.5) * 0.0032
        tube("Nock loop", [ctr + tang * off + side * 0.0078 * math.cos(a) + Vector((0, 0, 0.0088 * math.sin(a)))
                           for a in (TAU * i / 40 for i in range(41))], 0.0017, M["raw"], sides=8)


# ---------------------------------------------------------------- arrows
def fletching(prefix, x0, length, r, centre, seed):
    rnd = random.Random(seed)
    for k, ang in enumerate((math.radians(90), math.radians(210), math.radians(330))):
        nu, nv = 140, 14
        verts, uvs, faces, grid = [], [], [], {}
        splits = [rnd.uniform(0.15, 0.85) for _ in range(3)]
        radial = Vector((0, math.cos(ang), math.sin(ang)))
        normal = Vector((0, -math.sin(ang), math.cos(ang)))
        uvg = []
        for i in range(nu + 1):
            t = i / nu
            h = interp(t, [(0, 0.001), (0.07, 0.010), (0.3, 0.0165), (0.68, 0.019), (0.86, 0.015), (1, 0.0015)])
            for j in range(nv + 1):
                v = j / nv
                gapx = sum(0.004 * max(0, 1 - abs(t - s) / 0.012) for s in splits) * v
                x = x0 + t * length - v * v * 0.012 - gapx
                ragged = 1 + 0.05 * noise.noise(Vector((t * 45, k, seed))) * (j == nv)
                c = centre(x)
                p = c + radial * (r * 0.85 + h * v * ragged) + normal * (0.0016 * v * v * math.sin(t * 2.6))
                grid[(i, j)] = len(verts)
                verts.append(p)
                uvg.append((t * length + k * 0.037, h * v))
        for i in range(nu):
            t = (i + 0.5) / nu
            for j in range(nv):
                if j > nv * 0.45 and any(abs(t - s) < 0.5 / nu + 0.002 for s in splits):
                    continue
                q = [grid[(i, j)], grid[(i + 1, j)], grid[(i + 1, j + 1)], grid[(i, j + 1)]]
                faces.append(tuple(q))
                uvs.append([uvg[a] for a in q])
        make(prefix + " vane", verts, faces, uvs, M["feather"])
        quill = [centre(x0 - 0.006 + (length + 0.012) * i / 39) + radial * (r + 0.00045) for i in range(40)]
        tube(prefix + " quill", quill, 0.0008, M["bone"], sides=8)
    for a, b in ((x0 - 0.014, x0 + 0.006), (x0 + length - 0.006, x0 + length + 0.014)):
        wrap(prefix + " fletch thread", a, b, lambda x: r + 0.0004, lambda x: r + 0.0004, 0.00075,
             M["sinew"], centre, end_tail=False)


ARR_R = 0.0048


def arrow(key, label, end_x, seed):
    """Shaft with cut nock from -0.37 to end_x, plus fletching."""
    x0 = -0.37
    _, centre = shaft(label.title() + " shaft", x0 + 0.014, end_x,
                      lambda x: interp(x, [(x0, ARR_R * 1.12), (x0 + 0.05, ARR_R), (end_x, ARR_R * 1.05)]),
                      M["reed"], bend=0.004, knots=[(-0.08 + seed * 0.013, seed, 0.0007),
                                                    (0.14 - seed * 0.011, seed * 3, 0.0006)], seed=seed, sides=28)
    for sgn in (1, -1):  # two prongs of the string notch
        path = [Vector((x0 + 0.017 * i / 19, 0, 0)) for i in range(20)]

        def sec(t, th, sgn=sgn):
            r = ARR_R * 1.14
            a, b = r * math.cos(th), r * math.sin(th)
            g = 0.0019 * (1 - smooth01(0.65, 0.95, t))
            a = max(a, g) if sgn > 0 else min(a, -g)
            return a, b

        sweep(label.title() + " nock prong", path, sec, M["reed"], 28, sharp=45)
    wrap(label.title() + " nock binding", x0 + 0.015, x0 + 0.027, lambda x: ARR_R * 1.12,
         lambda x: ARR_R * 1.12, 0.0007, M["sinew"], centre, end_tail=False)
    fletching(label.title(), x0 + 0.045, 0.105, ARR_R, centre, seed)
    return centre


def arrow_head(key, label, kind, mat, plen, half_w, half_t, seed):
    weapon(key, label)
    shaft_mat_of[key] = M["reed"]
    tip, bind = 0.39, 0.030
    centre = arrow(key, label, tip - plen - bind * 0.55, seed)
    hafted_point(key, tip, ARR_R * 1.05, plen, half_w, half_t, mat, centre, bind, 0.00072, kind, seed)
    return centre


arrow_head("flintarrow", "FLINT ARROW", "flint", M["flint"], 0.062, 0.0125, 0.0031, 7)
arrow_head("poisonarrow", "POISON ARROW", "barb", wood_mat("Hardwood point", (0.34, 0.2, 0.09), (0.15, 0.075, 0.03), 0.4),
           0.105, 0.0075, 0.0032, 8)
# tarry paste dried onto the point itself, thickest in the barb roots
pt = next(o for o in COL.objects if "barbed point" in o.name)
paste = []
for v in pt.data.vertices:
    n = noise.fractal(Vector((v.co.x * 160, v.co.y * 300, v.co.z * 120)), 1.0, 2.0, 4)
    m = smooth01(0.305, 0.325, v.co.x + n * 0.010) * (1 - smooth01(0.366, 0.378, v.co.x + n * 0.008))
    paste.append(m)
    v.co.z *= 1 + m * (0.28 + 0.25 * max(0, n))
pt.data.attributes.new("paste", "FLOAT", "POINT").data.foreach_set("value", paste)


centre = arrow_head("firearrow", "FIRE ARROW", "flint", M["flint"], 0.042, 0.0095, 0.0028, 9)
FX0, FX1 = 0.215, 0.318


def fire_r(x):
    return interp(x, [(FX0, 0.0062), (FX0 + 0.018, 0.0135), (FX0 + 0.05, 0.0165), (FX1 - 0.02, 0.0135), (FX1, 0.0062)])


def fire_sec(t, th):
    x = FX0 + (FX1 - FX0) * t
    r = fire_r(x) * (1 + 0.16 * noise.fractal(Vector((x * 130, math.cos(th) * 2.5, math.sin(th) * 2.5)), 1, 2, 4))
    return r * math.cos(th), r * math.sin(th)


sweep("Firearrow tinder bundle", [centre(FX0 + (FX1 - FX0) * i / 89) for i in range(90)], fire_sec, M["ember"], 56)
rnd = random.Random(21)
for s in range(46):  # loose pitch-soaked fibres wound over the bundle
    a, turns = rnd.uniform(FX0, FX1 - 0.04), rnd.uniform(0.6, 2.4) * rnd.choice((-1, 1))
    ln, ph, lift = rnd.uniform(0.03, 0.06), rnd.uniform(0, TAU), rnd.uniform(1.0, 1.14)
    pts = []
    for i in range(30):
        t = i / 29
        x = min(FX1, a + ln * t)
        th = ph + TAU * turns * t
        rr = fire_r(x) * lift + (0.004 * smooth01(0.82, 1, t) if s % 5 == 0 else 0)
        pts.append(centre(x) + Vector((0, rr * math.cos(th), rr * math.sin(th))))
    tube("Firearrow fibre", pts, rnd.uniform(0.0005, 0.0011), M["pitch"] if s % 3 else M["cord"], sides=6, fuzz=0.3)
for a in (FX0 - 0.002, FX1 - 0.012):
    wrap("Firearrow bundle tie", a, a + 0.013, lambda x: fire_r(x) * 1.08, lambda x: fire_r(x) * 1.08,
         0.0011, M["sinew"], centre)


# ---------------------------------------------------------------- 7 sling
def braid(name, ctrl, radius, mat, n=1400, lay=0.026):
    path = resample(ctrl, n)
    dist = 0.0
    strands = [[], [], []]
    for i, p in enumerate(path):
        if i:
            dist += (p - path[i - 1]).length
        tan = (path[min(i + 1, n - 1)] - path[max(0, i - 1)]).normalized()
        s = tan.cross(Vector((0, 0, 1))).normalized()
        u = s.cross(tan)
        for k in range(3):
            ph = TAU * dist / lay + TAU * k / 3
            strands[k].append(p + s * radius * 0.82 * math.sin(ph) + u * radius * 0.4 * math.sin(2 * ph))
    for k in range(3):
        tube(f"{name} strand {k}", strands[k], radius * 0.62, mat, sides=8, fuzz=0.1)


weapon("sling", "SLING")
PL, PW = 0.078, 0.040


def pouch_z(u, v):
    return 0.024 * v * v * (1 - u ** 6) + 0.006 * u * u


def pouch_w(u):
    return PW * max(0.0, 1 - abs(u) ** 2.2) ** 0.8 + 0.0045


def pouch(name):
    nu, nv, th = 120, 60, 0.0034
    verts, faces, uvs, ids = [], [], [], {}
    for side in (1, 0):
        for i in range(nu + 1):
            u = -1 + 2 * i / nu
            for j in range(nv + 1):
                v = -1 + 2 * j / nv
                y = v * pouch_w(u) * (1 + 0.025 * noise.noise(Vector((u * 9, v * 3, 2))))
                z = pouch_z(u, v * pouch_w(u) / PW) + side * th + 0.0007 * noise.noise(Vector((u * 7, v * 5, 0)))
                ids[(i, j, side)] = len(verts)
                verts.append(Vector((u * PL, y, z)))

    def hole(u, v):  # two retention slits and the cord eyes
        return (abs(u) < 0.28 and abs(v) < 0.045) or ((abs(abs(u) - 0.88) < 0.03) and abs(v) < 0.2)

    live = [[not hole(-1 + 2 * (i + 0.5) / nu, -1 + 2 * (j + 0.5) / nv) for j in range(nv)] for i in range(nu)]

    def add(q):
        faces.append(tuple(q))
        uvs.append([(verts[a].x * 1.6, verts[a].y * 1.6) for a in q])

    for i in range(nu):
        for j in range(nv):
            if not live[i][j]:
                continue
            c = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            add([ids[(a, b, 1)] for a, b in c])
            add([ids[(a, b, 0)] for a, b in reversed(c)])
            for (di, dj), e in zip(((0, -1), (1, 0), (0, 1), (-1, 0)), range(4)):
                x, y = i + di, j + dj
                if 0 <= x < nu and 0 <= y < nv and live[x][y]:
                    continue
                a, b = c[e], c[(e + 1) % 4]
                add([ids[(*a, 0)], ids[(*b, 0)], ids[(*b, 1)], ids[(*a, 1)]])
    make(name, verts, faces, uvs, M["leather"], sharp=60)
    # saddle stitching around the rim
    for edge in (-1, 1):
        for k in range(17):
            u = -0.76 + k * 0.095
            pts = []
            for du in (0, 0.022, 0.044):
                w = pouch_w(u + du)
                v = edge * 0.86
                pts.append(Vector(((u + du) * PL, v * w, pouch_z(u + du, v * w / PW) + th + 0.0003
                                   + (0.0009 if du == 0.022 else -0.0006))))
            tube("Pouch stitch", pts, 0.00075, M["raw"], n=12, sides=6)


pouch("Cupped hide pouch")
EX, EZ = PL * 0.88, pouch_z(0.88, 0) + 0.0017
for sgn in (-1, 1):
    wrap("Sling eye binding", sgn * PL * 0.985 - 0.007, sgn * PL * 0.985 + 0.007, lambda x: 0.0046, lambda x: 0.0046,
         0.0012, M["sinew"], lambda x: Vector((x, 0, pouch_z(x / PL, 0) + 0.0017)), end_tail=False)
    for off in (-0.004, 0.004):
        tube("Sling eye loop", [(sgn * EX - sgn * 0.004, off, EZ - 0.0035), (sgn * EX, off, EZ + 0.004),
                                (sgn * (PL + 0.004), off * 0.45, EZ + 0.001)], 0.0019, M["cord"], n=30)
L = PL + 0.002
braid("Retention cord", [(-L, 0, EZ), (-0.14, 0.004, 0.004), (-0.24, 0.045, 0.004), (-0.36, 0.055, 0.004),
                         (-0.45, 0.01, 0.004), (-0.50, -0.01, 0.004)], 0.0042, M["cord"])
braid("Release cord", [(L, 0, EZ), (0.14, -0.006, 0.004), (0.24, -0.048, 0.004), (0.35, -0.05, 0.004),
                       (0.45, -0.005, 0.004), (0.50, 0.012, 0.004)], 0.0042, M["cord"])
loop = [Vector((-0.533 + 0.034 * math.cos(a), -0.014 + 0.019 * math.sin(a), 0.004)) for a in
        (TAU * i / 12 for i in range(13))]
braid("Finger loop", loop, 0.0042, M["cord"], 500)
for x, y in ((-0.499, -0.010), (0.50, 0.012)):
    for k in range(5):
        tube("Sling knot turn", [Vector((x + (k - 2) * 0.0036, y + 0.0062 * math.cos(a), 0.004 + 0.0062 * math.sin(a)))
                                 for a in (TAU * i / 24 for i in range(25))], 0.0022, M["cord"], sides=8)
rnd = random.Random(4)
for k in range(14):  # frayed release tassel
    a = rnd.uniform(-0.55, 0.55)
    ln = rnd.uniform(0.025, 0.055)
    tube("Sling tassel", [(0.492, 0.0113, 0.004), (0.505 + ln * 0.5, 0.012 + a * ln * 0.45, 0.004 + rnd.uniform(-0.002, 0.003)),
                          (0.505 + ln, 0.012 + a * ln + rnd.uniform(-0.004, 0.004), 0.0012)],
         0.00085, M["cord"], n=20, sides=6, fuzz=0.25)
throwing_stone("Sling shot stone", (0.0, 0.0, 0.0246), 0.031, 0.024, 0.021, M["pebble"], 12, 3, 0.08)


# ---------------------------------------------------------------- 8 bone spear
haft_spear("bonespear", "BONE SPEAR", "bone", M["bone"], 0.23, 0.019, 0.0062, 0.095, 6)


# ---------------------------------------------------------------- layout and settling
def bounds(objs):
    pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


SLOTS = {  # centre of each weapon on the cloth
    "firespear": (0.0, 0.665), "flintspear": (0.0, 0.515), "bonespear": (0.0, 0.365),
    "bow": (0.0, 0.16),
    "flintarrow": (-0.67, -0.085), "poisonarrow": (-0.67, -0.27), "firearrow": (-0.67, -0.455),
    "stone": (-0.16, -0.28), "sling": (0.56, -0.27),
}
ROOTS = {}
for key, label, col in WEAPONS:
    bpy.context.view_layer.update()
    lo, hi = bounds(col.objects)
    root = bpy.data.objects.new(label.title() + " root", None)
    col.objects.link(root)
    for o in col.objects:
        if o is not root:
            o.parent = root
    mid = (lo + hi) / 2
    x, y = SLOTS[key]
    root.location = (x - mid.x, y - mid.y, -lo.z)
    ROOTS[key] = root
bpy.context.view_layer.update()

# arrows: tip about the fletching until the front end rests on the cloth too
for key in ("flintarrow", "poisonarrow", "firearrow"):
    root = ROOTS[key]
    col = next(c for k, _, c in WEAPONS if k == key)
    for _ in range(4):
        bpy.context.view_layer.update()
        pts = [o.matrix_world @ v.co for o in col.objects if o.type == "MESH" for v in o.data.vertices]
        xm = root.location.x
        back = min((p for p in pts if p.x < xm), key=lambda p: p.z)
        front = min((p for p in pts if p.x > xm), key=lambda p: p.z)
        root.rotation_euler.y += math.atan2(front.z - back.z, front.x - back.x)
        bpy.context.view_layer.update()
        root.location.z -= min((o.matrix_world @ v.co).z for o in col.objects if o.type == "MESH" for v in o.data.vertices)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ v.co for o in col.objects if o.type == "MESH" for v in o.data.vertices]
    print("REST", key, "back %.4f front %.4f" % (min(p.z for p in pts if p.x < root.location.x),
                                              min(p.z for p in pts if p.x > root.location.x)))


# ---------------------------------------------------------------- contact check
def contact_report(tol=0.0012):
    """Every part of a weapon must touch the rest of it."""
    ok = True
    for key, label, col in WEAPONS:
        objs = [o for o in col.objects if o.type == "MESH" and not o.name.startswith("Sling shot")]
        trees, pts = [], []
        for o in objs:
            vs = [o.matrix_world @ v.co for v in o.data.vertices]
            trees.append(BVHTree.FromPolygons(vs, [list(p.vertices) for p in o.data.polygons]))
            lo = Vector(map(min, zip(*vs)))
            hi = Vector(map(max, zip(*vs)))
            pts.append((vs, lo, hi))

        def touching(i, j):
            (vi, li, hi_), (vj, lj, hj) = pts[i], pts[j]
            if any(li[a] > hj[a] + tol or lj[a] > hi_[a] + tol for a in range(3)):
                return False
            if trees[i].overlap(trees[j]):
                return True
            step = max(1, len(vi) // 1500)
            return any((h := trees[j].find_nearest(v, tol))[0] is not None for v in vi[::step])

        seen, todo = {0}, [0]
        while todo:
            i = todo.pop()
            for j in range(len(objs)):
                if j not in seen and (touching(i, j) or touching(j, i)):
                    seen.add(j)
                    todo.append(j)
        loose = [objs[i].name for i in range(len(objs)) if i not in seen]
        ok &= not loose
        print("CONTACT", label, "parts", len(objs), "loose", loose[:8], len(loose))
    print("CONTACT_ALL_OK", ok)


contact_report()


# ---------------------------------------------------------------- set, labels, lights
collection("Presentation")
S = 3.0
make("Linen backdrop", [Vector((-S, -S, -0.0016)), Vector((S, -S, -0.0016)), Vector((S, S, -0.0016)),
                        Vector((-S, S, -0.0016))], [(0, 1, 2, 3)], [[(0, 0), (1, 0), (1, 1), (0, 1)]], M["cloth"])
ink = bpy.data.materials.new("Label ink")
ink.use_nodes = True
it = ink.node_tree
em = it.nodes.new("ShaderNodeEmission")
em.inputs["Color"].default_value = (0.56, 0.47, 0.34, 1)
it.links.new(em.outputs[0], next(n for n in it.nodes if n.type == "OUTPUT_MATERIAL").inputs[0])
font_path = "/usr/share/fonts"
FONT = None
for base, _, files in os.walk(font_path):
    for f in files:
        if f in ("EBGaramond-Regular.ttf", "LiberationSerif-Regular.ttf", "DejaVuSerif.ttf") and FONT is None:
            FONT = bpy.data.fonts.load(os.path.join(base, f))


def text(body, x, y, size, spacing=1.18):
    cu = bpy.data.curves.new(body, "FONT")
    cu.body, cu.size, cu.align_x = body, size, "CENTER"
    cu.space_character = spacing
    if FONT:
        cu.font = FONT
    ob = bpy.data.objects.new("Label " + body, cu)
    ob.location = (x, y, 0.001)
    cu.materials.append(ink)
    ob.visible_shadow = False
    COL.objects.link(ob)
    return ob


LABELS = []
for key, label, col in WEAPONS:
    lo, hi = bounds([o for o in col.objects if o.type == "MESH"])
    x, y = SLOTS[key]
    ly = lo.y - 0.040
    if key == "bow":
        ly = hi.y - 0.125
    if key in ("stone",):
        ly = SLOTS["sling"][1] - 0.150
    if key == "sling":
        ly = SLOTS["sling"][1] - 0.150
    LABELS.append(text(label, x, ly, 0.026))


def area(name, loc, energy, size, colour, target=(0, 0, 0)):
    li = bpy.data.lights.new(name, "AREA")
    li.energy, li.size, li.color = energy, size, colour
    ob = bpy.data.objects.new(name, li)
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    COL.objects.link(ob)
    return ob


area("Key softbox", (-1.5, 0.9, 1.15), 48, 0.55, (1.0, 0.9, 0.78))
area("Fill softbox", (1.7, -0.3, 1.6), 17, 1.6, (0.78, 0.86, 1.0))
area("Rim strip", (0.7, 1.55, 0.45), 16, 0.5, (1.0, 0.82, 0.62))
area("Low kicker", (-0.2, -1.6, 0.8), 8, 0.9, (1.0, 0.95, 0.9))
ember = bpy.data.lights.new("Ember glow", "POINT")
ember.energy, ember.color, ember.shadow_soft_size = 0.09, (1.0, 0.3, 0.05), 0.02
eo = bpy.data.objects.new("Ember glow", ember)
COL.objects.link(eo)
eo.parent = ROOTS["firearrow"]
eo.location = (0.265, 0, 0.045)
world = bpy.data.worlds.new("Studio")
SC.world = world
world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.22, 0.2, 0.19, 1)
bg.inputs["Strength"].default_value = 0.6

SC.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
for kind in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = kind
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type == kind
        if any(d.use for d in prefs.devices):
            SC.cycles.device = "GPU"
            break
    except TypeError:
        pass
print("DEVICE", SC.cycles.device, prefs.compute_device_type)
SC.cycles.use_denoising = True
SC.cycles.use_adaptive_sampling = True
SC.view_settings.view_transform = "AgX"
SC.view_settings.look = "AgX - Medium High Contrast"


def camera(name, target, width, tilt=0.0, turn=0.0, lens=110, fstop=None):
    cam = bpy.data.cameras.new(name)
    cam.lens = lens
    ob = bpy.data.objects.new(name, cam)
    COL.objects.link(ob)
    dist = width * lens / cam.sensor_width
    el, az = math.radians(90 - tilt), math.radians(-90 + turn)
    t = Vector(target)
    ob.location = t + Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))) * dist
    ob.rotation_euler = (t - ob.location).to_track_quat("-Z", "Y").to_euler()
    if fstop:
        cam.dof.use_dof = True
        cam.dof.focus_distance = dist
        cam.dof.aperture_fstop = fstop
    return ob


def at(key, x, y=0.0, z=0.0):
    return ROOTS[key].matrix_world @ Vector((x, y, z))


MAIN = camera("Overview camera", (0.0, 0.085, 0.0), 2.36, tilt=8, lens=135)
CLOSE = {
    "00_throwing_stone": camera("c0", at("stone", 0, 0, 0.035), 0.24, 42, -20, 100, 6.3),
    "01_sling_pouch": camera("c1", at("sling", 0, 0, 0.02), 0.30, 38, -18, 90, 4.0),
    "02_fire_hardened_tip": camera("c2", at("firespear", 0.86), 0.34, 42, 12, 100, 4.0),
    "03_flint_spear_haft": camera("c3", at("flintspear", 0.875), 0.27, 40, -14, 100, 4.5),
    "04_bone_spear_haft": camera("c4", at("bonespear", 0.84), 0.33, 36, 14, 100, 4.5),
    "05_bow_grip": camera("c5", at("bow", 0.02), 0.27, 45, -20, 90, 4.0),
    "06_bow_nock": camera("c6", at("bow", NX - 0.02, bow_y(NX)), 0.14, 40, 22, 100, 5.0),
    "07_flint_arrow_point": camera("c7", at("flintarrow", 0.345), 0.14, 40, -14, 100, 5.6),
    "08_poison_arrow_point": camera("c8", at("poisonarrow", 0.33), 0.17, 40, 12, 100, 5.6),
    "09_fire_arrow_head": camera("c9", at("firearrow", 0.295, 0, 0.012), 0.22, 36, -16, 100, 5.0),
    "10_fletching_and_nock": camera("c10", at("flintarrow", -0.285, 0, 0.012), 0.22, 42, 18, 100, 5.0),
}
SC.camera = MAIN

# pack textures so the .blend is self-contained
bpy.ops.file.pack_all()


def render(cam, path, w, h, samples):
    SC.camera = cam
    SC.render.resolution_x, SC.render.resolution_y = w, h
    SC.cycles.samples = samples
    SC.render.filepath = path
    bpy.ops.render.render(write_still=True)


if MODE == "preview":
    d = "/tmp/wp"
    render(MAIN, d + "/main.png", 2000, 1250, 40)
    for name, cam in CLOSE.items():
        render(cam, f"{d}/{name}.png", 900, 675, 32)
elif MODE == "views":
    # isolated top / side / three-quarter views of each weapon to hunt floating parts
    d = "/tmp/wv"
    for key, label, col in WEAPONS:
        for k2, _, c2 in WEAPONS:
            for o in c2.objects:
                o.hide_render = k2 != key
        for o in LABELS:
            o.hide_render = True
        lo, hi = bounds([o for o in col.objects if o.type == "MESH"])
        mid, ext = (lo + hi) / 2, max(hi.x - lo.x, hi.y - lo.y)
        for vname, tilt, turn in (("top", 0, 0), ("side", 89, 0), ("iso", 50, 40)):
            render(camera("v", mid, ext * 1.12, tilt, turn, 110), f"{d}/{key}_{vname}.png", 1100, 500, 16)
else:
    render(MAIN, ROOT + "/prehistoric_weapons_pbr_4k.png", 3840, 2400, 320)
    os.makedirs(ROOT + "/closeups", exist_ok=True)
    for name, cam in CLOSE.items():
        render(cam, f"{ROOT}/closeups/{name}.png", 2000, 1500, 224)
    SC.camera = MAIN
    SC.render.resolution_x, SC.render.resolution_y = 3840, 2400
    SC.cycles.samples = 320
    SC.render.filepath = "//prehistoric_weapons_pbr_4k.png"
    bpy.ops.wm.save_as_mainfile(filepath=ROOT + "/prehistoric_weapons.blend", compress=True)
