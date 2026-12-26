import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from itemlib import *
R = random.uniform
s = Shader('fibre'); var = s.attr('var')
c = s.mix((0.20, 0.15, 0.065), (0.46, 0.39, 0.21), var)
c = s.mix(c, (0.12, 0.14, 0.045), s.remap(s.noise(24, 5), 0.54, 0.70, 0, 0.7))   # still green in places
FIB = s.done(c, 0.72, s.noise(900, 5), 0.0004)
parts = []
def strip(i):
    """one flat peeled ribbon, pinched together where the bundle is tied"""
    a, rad = R(0, 6.283), math.sqrt(random.random())
    y0, z0 = math.cos(a) * rad, math.sin(a) * rad
    L = R(0.24, 0.34); x0 = -L / 2 + R(-0.025, 0.025); ph = R(0, 6.28); w = R(0.0012, 0.0028)
    bm = bmesh.new(); lv = bm.verts.layers.float.new('var'); vv = random.random(); rows = []
    for k in range(29):
        t = k / 28; x = x0 + L * t
        spread = 0.007 + 0.034 * min(1, abs(x + 0.02) / 0.15) ** 1.6
        y = y0 * spread + 0.004 * math.sin(t * 11 + ph) * abs(t - 0.45)
        z = 0.0075 + z0 * min(spread, 0.012) * 0.7 + 0.0015 * math.sin(t * 17 + ph)
        tw = ph + t * R(2.6, 3.0)
        side = V((0, math.cos(tw) , math.sin(tw) * 0.45)) * w * (1 - 0.75 * abs(2 * t - 1) ** 4)
        p = V((x, y, max(z, 0.0016)))
        row = [bm.verts.new(p - side), bm.verts.new(p + side)]
        for q in row: q[lv] = vv
        rows.append(row)
    for a_, b_ in zip(rows, rows[1:]): bm.faces.new((a_[0], a_[1], b_[1], b_[0]))
    o = obj('strip', bm); o.data.materials.append(FIB); parts.append(o)
for i in range(150): strip(i)
for n in range(4):   # the binding: a few turns of the same fibre
    x = -0.028 + n * 0.0036
    pts = [V((x + 0.0036 * k / 24, 0.0105 * math.cos(k / 24 * 6.283), 0.0095 + 0.0090 * math.sin(k / 24 * 6.283))) for k in range(25)]
    o = tube('tie', pts, [0.0017] * 25, 6, FIB); parts.append(o)
    a = o.data.attributes.new('var', 'FLOAT', 'POINT'); a.data.foreach_set('value', [0.25] * len(o.data.vertices))
run('Fibre', parts, low_tris=0, size=2048)
