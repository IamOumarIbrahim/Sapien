"""Belly wound overlays for the deer carcass (gut inside / gut removed), fitted to the deer skin by raycast.
Run: blender -b -P deer_wound.py   -> FBX/Carcass/*.fbx and T_DeerWound_{Albedo,Roughness,Normal,AO}.png"""
import bpy, os, math, random
import numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'Carcass'); os.makedirs(OUT, exist_ok=True)
S = 1024

def textures():
    """Atlas of four horizontal bands: torn flesh, cavity wall, gut, bone."""
    rng = np.random.default_rng(5)
    def fbm(octaves=6):
        out = np.zeros((S, S)); amp = 1.0
        for o in range(octaves):
            n = 2**(o+3); g = rng.random((n+1, n+1))
            x = np.linspace(0, n-1e-3, S); i = x.astype(int); f = x-i; f = f*f*(3-2*f)
            a = g[i][:, i]*(1-f) + g[i][:, i+1]*f; b = g[i+1][:, i]*(1-f) + g[i+1][:, i+1]*f
            out += amp*(a*(1-f[:, None]) + b*f[:, None]); amp *= .55
        return (out-out.min())/(out.max()-out.min())
    n1, n2 = fbm(), fbm()
    base = [((92, 14, 10), (150, 48, 38), .42), ((28, 4, 3), (86, 14, 10), .28), ((158, 92, 88), (196, 140, 124), .25), ((168, 140, 108), (214, 196, 160), .55)]
    alb = np.zeros((S, S, 3)); rough = np.zeros((S, S))
    for k, (a, b, r) in enumerate(base):
        rows = slice(k*S//4, (k+1)*S//4)
        t = n1[rows][..., None]; alb[rows] = np.array(a)*(1-t) + np.array(b)*t
        blood = np.clip((n2[rows]-.62)*5, 0, 1)[..., None]*(.8 if k else .5)
        alb[rows] = alb[rows]*(1-blood) + np.array((70, 3, 2))*blood
        rough[rows] = r + (n2[rows]-.5)*.2
    height = n1*.6 + n2*.4
    dy, dx = np.gradient(height*60)
    nrm = np.dstack((-dx, -dy, np.ones_like(dx))); nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)  # DirectX: +green is down the image
    ao = np.clip(.55 + .45*height, 0, 1)
    for name, data in (('Albedo', alb/255), ('Roughness', np.dstack([rough]*3)), ('Normal', nrm*.5+.5), ('AO', np.dstack([ao]*3))):
        img = bpy.data.images.new(name, S, S, alpha=True)
        rgba = np.ones((S, S, 4), np.float32); rgba[..., :3] = np.clip(data, 0, 1)[::-1]
        img.pixels.foreach_set(rgba.ravel()); img.filepath_raw = f'{OUT}/T_DeerWound_{name}.png'; img.file_format = 'PNG'; img.save()

def build(full):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(HERE, 'FBX', 'SK_Deer.fbx'))
    deer = next(o for o in bpy.data.objects if o.type == 'MESH')
    mw = deer.matrix_world.copy()
    verts = [mw @ v.co for v in deer.data.vertices]
    tree = BVHTree.FromPolygons(verts, [list(p.vertices) for p in deer.data.polygons])
    unit = max(v.z for v in verts) / 1.98   # scene units per metre
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    random.seed(11)
    CX, A, B = -.32*unit, .30*unit, .13*unit

    def skin(x, y):
        hit, normal, _, _ = tree.ray_cast(Vector((x, y, .45*unit)), Vector((0, 0, 1)), .6*unit)
        return hit if hit else Vector((x, y, .70*unit))
    V, F, UV = [], [], []
    def grid(nu, nv, point, band, wrap=False):
        start = len(V)
        for i in range(nu+1):
            for j in range(nv+1):
                V.append(point(i/nu, j/nv)); UV.append((i/nu, 1-(band+.05+.9*j/nv)/4))
        for i in range(nu):
            for j in range(nv):
                a = start+i*(nv+1)+j; F.append((a, a+nv+1, a+nv+2, a+1))

    def patch(u, v, r0, r1, depth, ragged):
        ang = u*2*math.pi; r = r0+(r1-r0)*v
        jag = 1 + ragged*noise.noise(Vector((math.cos(ang)*4, math.sin(ang)*4, v*3)))
        p = skin(CX + math.cos(ang)*A*r*jag, math.sin(ang)*B*r*jag)
        return p + Vector((0, 0, -depth(v)*unit))
    # torn, curled skin edge, then the dark opening (pushed slightly proud of the animated belly so fur never pokes through)
    grid(72, 6, lambda u, v: patch(u, v, .86, 1.12, lambda t: .006+.024*math.sin(math.pi*t)*(1-t*.5), .28), 0)
    grid(72, 8, lambda u, v: patch(u, v, .02, .88, lambda t: .015*(1-t*.35), .28*v), 1)

    def tube(path, radius, band, sides=10):
        start = len(V); n = len(path)
        for i, p in enumerate(path):
            t = (path[min(i+1, n-1)] - path[max(i-1, 0)]).normalized(); u = t.orthogonal().normalized(); w = t.cross(u)
            for j in range(sides+1):
                a = 2*math.pi*j/sides
                r = radius(i/(n-1))
                V.append(p + (u*math.cos(a)+w*math.sin(a))*r); UV.append((i/(n-1), 1-(band+.05+.9*j/sides)/4))
        for i in range(n-1):
            for j in range(sides):
                a = start+i*(sides+1)+j; F.append((a, a+1, a+sides+2, a+sides+1))
    if full:
        # intestine: one long folded loop bulging out of the opening
        path = []
        for i in range(261):
            t = i/260
            x = CX + A*.68*(2*t-1) + .045*unit*math.sin(t*61)
            y = B*.66*math.sin(t*37) + .012*unit*math.sin(t*113)
            path.append(skin(x, y) + Vector((0, 0, -(.034+.022*math.sin(t*23)**2)*unit)))
        tube(path, lambda t: .022*unit*(.85+.15*math.sin(t*190)), 2)
        # paunch and liver
        for cx, rx, ry, rz, band in ((CX+A*.55, .09, .07, .05, 2), (CX-A*.6, .075, .06, .035, 1)):
            c = skin(cx, 0) + Vector((0, 0, -.015*unit))
            grid(20, 10, lambda u, v: c + Vector((rx*unit*math.sin(v*math.pi)*math.cos(u*2*math.pi), ry*unit*math.sin(v*math.pi)*math.sin(u*2*math.pi), rz*unit*math.cos(v*math.pi))), band)
    else:
        # emptied cavity: the ribs and spine line show cleanly along the dark wall
        for k in range(6):
            x = CX + A*(-.65+.26*k)
            path = [skin(x + .012*unit*math.sin(t/20*math.pi), B*.78*(t/10-1)) + Vector((0, 0, -.020*unit)) for t in range(21)]
            tube(path, lambda t: .0075*unit*(.35+.65*math.sin(math.pi*t)), 3, 8)
        tube([skin(CX + A*.75*(i/10-1), 0) + Vector((0, 0, -.023*unit)) for i in range(21)], lambda t: .011*unit, 3, 8)

    name = 'SM_DeerWound_' + ('Full' if full else 'Empty')
    V = [v * (100.0 / unit) for v in V]   # FBX in centimetres, like the creatures
    me = bpy.data.meshes.new(name); me.from_pydata(V, [], F); me.update()
    layer = me.uv_layers.new(name='UVMap')
    for p in me.polygons:
        p.use_smooth = True
        for li in p.loop_indices: layer.data[li].uv = UV[me.loops[li].vertex_index]
    m = bpy.data.materials.new('M_DeerWound'); me.materials.append(m)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.select_set(True)
    bpy.context.scene.unit_settings.scale_length = .01
    bpy.ops.export_scene.fbx(filepath=f'{OUT}/{name}.fbx', use_selection=True, mesh_smooth_type='FACE', path_mode='STRIP')
    print('OUT', name, len(V), 'unit', unit)

textures(); build(True); build(False)
