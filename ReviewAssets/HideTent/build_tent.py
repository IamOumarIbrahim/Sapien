# build_tent.py  -  blender -b --python build_tent.py   (metres, origin = ground centre)
import bpy, bmesh, math, random, os
from mathutils import Vector, noise
random.seed(7)
OUT = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.read_factory_settings(use_empty=True)
N, R, H = 11, 1.85, 2.55
DOOR = 0                      # bay 0 (between pole 0 and 1) is the doorway
def ang(i): return 2*math.pi*(i-0.5)/N - math.pi/2

def obj(name, bm, smooth=True):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    for p in me.polygons: p.use_smooth = smooth
    return o

def tube(name, pts, radii, sides=12, bark=0.0):
    bm = bmesh.new(); rings = []
    for k, p in enumerate(pts):
        d = (pts[min(k+1, len(pts)-1)] - pts[max(k-1, 0)]).normalized()
        u = d.orthogonal().normalized() if k == 0 else (u - d*u.dot(d)).normalized()
        v = d.cross(u)
        ring = []
        for s in range(sides):
            a = 2*math.pi*s/sides
            r = radii[k]*(1 + bark*noise.noise(Vector((s*1.7, k*0.45, len(name)))))
            ring.append(bm.verts.new(p + (u*math.cos(a) + v*math.sin(a))*r))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for s in range(sides):
            bm.faces.new((a[s], a[(s+1)%sides], b[(s+1)%sides], b[s]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    return obj(name, bm)

# ---- poles: each passes beside a common apex so they stack like a real tipi
apex = Vector((0, 0, H))
for i in range(N):
    a = ang(i)
    base = Vector((R*math.cos(a), R*math.sin(a), -0.06))
    twist = Vector((-math.sin(a), math.cos(a), 0))*0.055
    d = (apex + twist - base).normalized()
    length = (apex + twist - base).length + random.uniform(0.35, 0.7)
    pts, rad = [], []
    for k in range(25):
        t = k/24
        wob = Vector((noise.noise(Vector((i, t*4, 0))), noise.noise(Vector((i, t*4, 9))), 0))*0.012
        pts.append(base + d*length*t + wob); rad.append(0.042 - 0.022*t)
    tube(f"Pole_{i:02d}", pts, rad, 12, 0.12)

# ---- lashing at the crossing
pts = []
for k in range(260):
    t = k/259; a = t*2*math.pi*7
    r = 0.125 + 0.008*math.sin(a*3.1)
    pts.append(Vector((r*math.cos(a), r*math.sin(a), H - 0.09 + 0.17*t)))
tube("Lashing", pts, [0.012]*len(pts), 8)
tube("Lashing_Tail", [Vector((0.12, -0.02, H-0.09)), Vector((0.19, -0.05, H-0.2)), Vector((0.22, -0.06, H-0.38))], [0.012, 0.011, 0.008], 8)

# ---- hide cover
def cover(theta_bay, s, t, lift=0.0):
    """bay index, s across bay 0..1, t height 0..1 (ground -> apex)"""
    z = H*t
    def pole_pt(i):
        a = ang(i); r = R*(1-t) + 0.055*t + 0.052
        return Vector((r*math.cos(a), r*math.sin(a), z))
    p = pole_pt(theta_bay).lerp(pole_pt(theta_bay+1), s)
    radial = Vector((p.x, p.y, 0)).normalized()
    belly = math.sin(math.pi*s)
    p -= radial*belly*(0.11*(1-t)*(1+0.5*noise.noise(Vector((theta_bay*2.3,t*2,1)))))                                   # slack between poles
    w = noise.noise(Vector((p.x*3.2, p.y*3.2, z*5.0)))
    f = noise.noise(Vector((p.x*11, p.y*11, z*7)))
    # drape folds: diagonal creases pulled from the pole lashings, plus puckering at the hem
    u = theta_bay + s
    d = noise.noise(Vector((u*5.5 + t*4.0, t*2.2, 3.1)))
    crease = (1 - abs(d))**4
    hem = max(0.0, 1 - t/0.3)
    p += radial*(max(belly,0.0)**0.5)*(0.045*w + 0.014*f + 0.035*crease + 0.03*hem*noise.noise(Vector((u*14, t*6, 0))))*(1-0.5*t)
    flare = max(0.0, 1 - t/0.07)
    p += radial*(0.14*flare*flare)                                     # hem lies out on the ground
    p.z = max(0.012, p.z - 0.05*flare)
    return p + radial*lift

def panel(name, bay, t0, t1, lift, ragged=0.03):
    NS, NT = 44, 60
    bm = bmesh.new(); g = []
    for j in range(NT+1):
        row = []
        for i in range(NS+1):
            s = i/NS; v = j/NT
            lo = t0 + ragged*noise.noise(Vector((s*7, bay, t0*31))) if t0 > 0 else 0.0
            hi = t1 + ragged*noise.noise(Vector((s*7, bay, t1*31)))
            row.append(bm.verts.new(cover(bay, s, lo+(hi-lo)*v, lift)))
        g.append(row)
    for j in range(NT):
        for i in range(NS):
            bm.faces.new((g[j][i], g[j][i+1], g[j+1][i+1], g[j+1][i]))
    o = obj(name, bm)
    m = o.modifiers.new("thick", 'SOLIDIFY'); m.thickness = 0.011; m.offset = 0
    return o

def cord(name, pts, r=0.0045): tube(name, pts, [r]*len(pts), 6)

def stitch(name, fn, n, across):
    for k in range(n):
        q = (k+0.5)/n
        a, b = fn(q, -across), fn(q + 0.25/n, across)
        cord(f"{name}_{k}", [a, (a+b)/2 + Vector((a.x, a.y, 0)).normalized()*0.006, b])

SPLIT = [0.40, 0.47, 0.36, 0.44, 0.50, 0.38, 0.46, 0.41, 0.49, 0.37, 0.43]
TOP = 0.87
for b in range(N):
    s = SPLIT[b]
    if b == DOOR:
        panel("Hide_DoorLintel", b, 0.56, TOP, 0.008)
    else:
        panel(f"Hide_Low_{b}", b, 0.0, s+0.025, 0.0)
        panel(f"Hide_Up_{b}", b, s-0.015, TOP + 0.02*(b % 2), 0.014)
        stitch(f"SeamH_{b}", lambda q, d, b=b, s=s: cover(b, 0.04+0.92*q, s-0.004+d, 0.023), 11, 0.011)
    top = 0.56 if b == DOOR else 0.0
    edge = [cover(b, 0.0, top + (TOP-top)*k/40, 0.022) for k in range(41)]
    if b not in (DOOR, DOOR+1):
        stitch(f"SeamV_{b}", lambda q, d, b=b: cover(b, max(0, d*3.5) if d > 0 else 0, 0.05+0.78*q, 0.022) if d > 0 else cover((b-1) % N, 1+d*3.5, 0.05+0.78*q, 0.022), 16, 0.011)

# door edge binding + rolled flap tied up under the lintel
for s, b in ((1.0, N-1), (0.0, 1)):
    cord(f"DoorEdge_{b}", [cover(b, s, 0.004+0.56*k/40, 0.012) for k in range(41)], 0.014)
a0, a1 = cover(DOOR, -0.04, 0.575, 0.075), cover(DOOR, 1.04, 0.575, 0.075)
roll = [a0.lerp(a1, k/30) + Vector((0, 0, -0.03*math.sin(math.pi*k/30))) for k in range(31)]
tube("DoorFlap_Roll", roll, [0.062 + 0.008*noise.noise(Vector((k*0.6, 0, 0))) for k in range(31)], 18, 0.1)
for q in (0.2, 0.8):
    c = a0.lerp(a1, q) + Vector((0, 0, -0.03*math.sin(math.pi*q)))
    ax = (a1-a0).normalized(); u = Vector((0, 0, 1)); v = ax.cross(u).normalized()
    cord(f"FlapTie_{int(q*10)}", [c + (u*math.cos(k/20*2*math.pi)+v*math.sin(k/20*2*math.pi))*0.072 for k in range(21)], 0.007)

# ---- hem stones, sunk into the ground and resting on the hide
k = 0
for b in range(N):
    if b == DOOR: continue
    for s in (0.18, 0.55, 0.86):
        p = cover(b, s + random.uniform(-0.07, 0.07), 0.012)
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1)
        sc = Vector((random.uniform(.11, .19), random.uniform(.09, .14), random.uniform(.065, .10)))
        for v in bm.verts:
            n = 1 + 0.28*noise.noise(v.co*1.6 + Vector((k*3, 0, 0))) + 0.07*noise.noise(v.co*6)
            v.co = Vector((v.co.x*sc.x, v.co.y*sc.y, v.co.z*sc.z))*n
        o = obj(f"Stone_{k:02d}", bm, False)
        rad = Vector((p.x, p.y, 0)).normalized()
        o.location = (p.x + rad.x*0.03, p.y + rad.y*0.03, sc.z*0.6)
        o.rotation_euler.z = math.atan2(p.y, p.x) + math.pi/2 + random.uniform(-.4, .4)
        k += 1

bpy.ops.wm.save_as_mainfile(filepath=OUT + "/HideTent_clay.blend")

# ---- clay renders
sc = bpy.context.scene
clay = bpy.data.materials.new("Clay"); clay.use_nodes = True
b = clay.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.42, 0.33, 0.27, 1); b.inputs["Roughness"].default_value = 0.85
for o in sc.collection.objects:
    o.data.materials.clear(); o.data.materials.append(clay)
bpy.ops.mesh.primitive_plane_add(size=30); bpy.context.object.data.materials.append(clay)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.55, 0.62, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.45
sun = bpy.data.lights.new("s", 'SUN'); sun.energy = 3.2; sun.angle = 0.03
so = bpy.data.objects.new("s", sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(52), 0, math.radians(-38))
cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co
sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
try:
    p = bpy.context.preferences.addons['cycles'].preferences
    p.compute_device_type = 'OPTIX'; p.get_devices()
    for d in p.devices: d.use = d.type == 'OPTIX'
    sc.cycles.device = 'GPU'
except Exception as e: print("CPU fallback", e)
sc.render.resolution_x, sc.render.resolution_y = 900, 700
for name, pos, tgt, lens in (("front", (0.8, -7.2, 1.7), (0, 0, 1.3), 45), ("back", (-4.5, 5.4, 2.6), (0, 0, 1.2), 45),
                             ("aerial", (3.2, -3.6, 6.6), (0, 0, 0.8), 45), ("close", (1.5, -3.3, 1.0), (0.2, -1.4, 0.65), 40)):
    co.location = pos; cam.lens = lens
    co.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = f"{OUT}/clay_{name}.png"; bpy.ops.render.render(write_still=True)
