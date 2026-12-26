import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from itemlib import *
# a water-worn cobble that fills a hand: flattened, one end heavier
bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=7, radius=1.0)
for v in bm.verts:
    d = v.co.normalized()
    k = 1 + 0.13 * noise.noise(d * 1.1 + V((4, 8, 2))) + 0.012 * noise.noise(d * 3.5) + 0.07 * d.x
    v.co = V((d.x * 0.066, d.y * 0.050, d.z * 0.033)) * k
for n_, h in (((0.1, -0.2, 1), 0.027), ((0.5, 0.85, 0.15), 0.043), ((-0.8, -0.5, 0.2), 0.052)):   # faces worn flat
    n_ = V(n_).normalized()
    for v in bm.verts:
        e = v.co.dot(n_) - h
        if e > 0: v.co -= n_ * e * 0.8
bm.normal_update()
for v in bm.verts:
    p = v.co
    v.co += v.normal * (0.0006 * noise.noise(p * 160) - 0.0016 * max(0, noise.noise(p * 110 + V((2, 5, 9))) - 0.3))
zmin = min(v.co.z for v in bm.verts)
for v in bm.verts: v.co.z -= zmin + 0.004
o = obj('Stone', bm)
s = Shader('stone')
c = s.mix((0.115, 0.105, 0.092), (0.27, 0.245, 0.205), s.remap(s.noise(26, 8, 0.65), 0.4, 0.64))
c = s.mix(c, (0.40, 0.37, 0.31), s.remap(s.noise(330, 2), 0.62, 0.70, 0, 0.8))   # pale grains
c = s.mix(c, (0.035, 0.032, 0.030), s.remap(s.noise(260, 3), 0.62, 0.70, 0, 0.8))  # dark grains
c = s.mix(c, (0.13, 0.085, 0.045), s.remap(s.noise(19, 6), 0.52, 0.70, 0, 0.6))   # soil stain
o.data.materials.append(s.done(c, s.remap(s.noise(70), 0.3, 0.7, 0.66, 0.88), s.noise(380, 8, 0.7), 0.0008))
run('Stone', [o], low_tris=8000, size=2048)
