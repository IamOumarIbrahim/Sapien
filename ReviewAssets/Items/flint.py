import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from itemlib import *
import mathutils.geometry

bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=8, radius=1.0)
S = V((0.072, 0.049, 0.036))
for v in bm.verts:
    d = v.co.normalized()
    k = 1 + 0.34 * noise.noise(d * 1.6 + V((3, 1, 7))) + 0.12 * noise.noise(d * 4.0)
    v.co = V((d.x * S.x, d.y * S.y, d.z * S.z)) * k
verts = list(bm.verts)
co = np.array([v.co for v in verts], np.float64)
scar = np.zeros(len(co), np.float32)
rng = np.random.default_rng(5)
cortex_dir = np.array((-0.75, 0.35, 0.56)); cortex_dir /= np.linalg.norm(cortex_dir)
made = 0
while made < 42:
    d = rng.normal(size=3); d /= np.linalg.norm(d)
    if d @ cortex_dir > 0.45: continue
    R = rng.uniform(0.07, 0.22); depth = rng.uniform(0.007, 0.019) if made < 24 else rng.uniform(0.002, 0.007)
    h = (co @ d).max() - depth
    C = d * (h + R)
    # strike point sits at one rim of the scar, so the ripples run across it
    t = np.cross(d, rng.normal(size=3)); t /= np.linalg.norm(t)
    strike = d * h + t * 0.035
    rel = co - C; dist = np.linalg.norm(rel, axis=1)
    hit = dist < R
    if hit.sum() < 50: continue
    n = rel[hit] / dist[hit, None]
    s = np.linalg.norm(co[hit] - strike, axis=1)
    ripple = 0.00006 * np.sin(s * 2 * np.pi / 0.009 + 2.5 * np.sin(s * 210)) * np.exp(-s / 0.032)
    co[hit] = C + n * (R + ripple)[:, None]
    scar[hit] = 1.0
    made += 1
for v, p, sc_ in zip(verts, co, scar):
    v.co = V(p)
bm.normal_update()
disp = []
for v, s_ in zip(verts, scar):
    p = v.co
    if s_ < 0.5:   # weathered, pitted cortex
        a = 0.0007 * noise.noise(p * 190) + 0.0004 * noise.noise(p * 520) - 0.0012 * max(0, noise.noise(p * 95 + V((9, 2, 4))) - 0.25)
    else:
        a = 0.000025 * noise.noise(p * 200)
    disp.append(v.normal * a)
for v, a in zip(verts, disp): v.co += a
# Rest it the way a stone settles: on the widest hull facet that lies under its centre of mass.
hb = bmesh.new()
for v in verts[::7]: hb.verts.new(v.co)
bmesh.ops.convex_hull(hb, input=hb.verts[:]); hb.normal_update()
com = sum((v.co for v in verts), V()) / len(verts)
faces = [f for f in hb.faces if f.is_valid and len(f.verts) == 3]
def support(f):
    n = f.normal
    if (com - f.verts[0].co).dot(n) > 0: n = -n
    return n
def area_near(f):   # total hull area facing within 15 degrees of this facet
    n = support(f)
    return sum(g.calc_area() for g in faces if support(g).dot(n) > 0.966)
def under_com(f):
    n = support(f); d = (f.verts[0].co - com).dot(n); p = com + n * d
    a_, b_, c_ = (x.co for x in f.verts)
    return abs(mathutils.geometry.area_tri(p, a_, b_) + mathutils.geometry.area_tri(p, b_, c_)
               + mathutils.geometry.area_tri(p, c_, a_) - f.calc_area()) < f.calc_area() * 0.05
best = max((f for f in faces if under_com(f)), key=area_near)
turn = support(best).rotation_difference(V((0, 0, -1)))
for v in verts: v.co = turn @ (v.co - com)
hb.free()
zmin = min(v.co.z for v in verts)
for v in verts: v.co.z -= zmin + 0.007
o = obj('Flint', bm, False)
at = o.data.attributes.new('scar', 'FLOAT', 'POINT'); at.data.foreach_set('value', scar)

bpy.context.view_layer.objects.active = o; o.select_set(True)
o.data.remesh_voxel_size = 0.00045; o.data.use_remesh_preserve_attributes = True
bpy.ops.object.voxel_remesh()
assert 'scar' in o.data.attributes
sh = Shader('flint')
scar_f = sh.attr('scar')
glass = sh.mix((0.022, 0.019, 0.016), (0.085, 0.066, 0.046), sh.remap(sh.noise(34, 9, 0.65), 0.42, 0.68))
glass = sh.mix(glass, (0.17, 0.15, 0.12), sh.remap(sh.noise(150, 4), 0.60, 0.72, 0, 0.55))
glass = sh.mix(glass, (0.13, 0.072, 0.032), sh.remap(sh.noise(21, 5), 0.55, 0.70, 0, 0.6))
cortex = sh.mix((0.27, 0.21, 0.14), (0.52, 0.47, 0.37), sh.remap(sh.noise(75, 8, 0.7), 0.38, 0.66))
cortex = sh.mix(cortex, (0.11, 0.075, 0.045), sh.remap(sh.noise(28, 7), 0.54, 0.68, 0, 0.8))
edge = sh.remap(sh.math('ADD', scar_f, sh.math('MULTIPLY', sh.math('SUBTRACT', sh.noise(130, 6), 0.5), 1.5)), 0.35, 0.65)
color = sh.mix(cortex, glass, edge)
rough = sh.math('ADD', sh.remap(edge, 0, 1, 0.9, 0.33), sh.math('MULTIPLY', sh.math('SUBTRACT', sh.noise(90), 0.5), 0.22))
height = sh.math('ADD', sh.math('MULTIPLY', sh.noise(420, 8, 0.7), sh.remap(edge, 0, 1, 1.0, 0.08)),
                 sh.math('MULTIPLY', sh.remap(sh.voronoi(650), 0, 0.6), sh.remap(edge, 0, 1, 0.6, 0.0)))
o.data.materials.append(sh.done(color, rough, height, 0.0007))
run('Flint', [o], low_tris=14000, size=2048)
