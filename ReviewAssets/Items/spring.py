import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from itemlib import *
R = random.uniform
WATER_Z = 0.03

def mat_rock():
    s = Shader('rock')
    c = s.mix((0.075, 0.062, 0.048), (0.27, 0.23, 0.17), s.remap(s.noise(11, 9, 0.68), 0.35, 0.68))
    c = s.mix(c, (0.40, 0.37, 0.29), s.remap(s.noise(48, 6), 0.58, 0.70, 0, 0.7))          # lichen flecks
    up = s.N.new('ShaderNodeSeparateXYZ'); s.L.new(s.N.new('ShaderNodeNewGeometry').outputs['Normal'], up.inputs[0])
    z = s.N.new('ShaderNodeSeparateXYZ'); s.L.new(s.pos, z.inputs[0])
    moss = s.math('MULTIPLY', s.remap(up.outputs['Z'], 0.45, 0.85), s.remap(s.noise(8, 7, 0.7), 0.46, 0.60))
    mc = s.mix((0.018, 0.040, 0.004), (0.11, 0.16, 0.018), s.remap(s.noise(190, 3), 0.35, 0.65))
    c = s.mix(c, mc, moss)
    wet = s.remap(s.math('ADD', z.outputs['Z'], s.math('MULTIPLY', s.noise(30), 0.04)), WATER_Z + 0.022, WATER_Z + 0.055, 1, 0)
    ln = s.N.new('ShaderNodeVectorMath'); ln.operation = 'LENGTH'; s.L.new(s.pos, ln.inputs[0])
    wet = s.math('MULTIPLY', wet, s.remap(ln.outputs['Value'], 0.50, 0.60, 1, 0))      # only stones at the pool edge
    c = s.mix(c, (0.45, 0.42, 0.38), wet, 'MULTIPLY')
    rough = s.math('SUBTRACT', s.remap(moss, 0, 1, 0.78, 0.95), s.math('MULTIPLY', wet, 0.45))
    height = s.math('ADD', s.math('ADD', s.noise(70, 10, 0.72), s.math('MULTIPLY', s.voronoi(120), 0.35)),
                    s.math('MULTIPLY', s.math('MULTIPLY', moss, s.noise(330, 4)), 1.4))
    return s.done(c, rough, height, 0.006)

def mat_water():
    s = Shader('water'); edge = s.attr('edge')
    vor = s.N.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = 21
    warp = s.N.new('ShaderNodeVectorMath'); warp.operation = 'ADD'
    nz = s.N.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 20; s.L.new(s.pos, nz.inputs['Vector'])
    sc = s.N.new('ShaderNodeVectorMath'); sc.operation = 'SCALE'; s.L.new(nz.outputs['Color'], sc.inputs[0]); sc.inputs['Scale'].default_value = 0.11
    s.L.new(s.pos, warp.inputs[0]); s.L.new(sc.outputs[0], warp.inputs[1]); s.L.new(warp.outputs[0], vor.inputs['Vector'])
    sep = s.N.new('ShaderNodeSeparateColor'); s.L.new(vor.outputs['Color'], sep.inputs[0])
    peb = s.mix((0.045, 0.028, 0.012), (0.20, 0.15, 0.08), sep.outputs[0])            # stones seen through clear water
    peb = s.mix((0.012, 0.010, 0.005), peb, s.remap(vor.outputs['Distance'], 0.45, 0.75, 1, 0))
    c = s.mix((0.006, 0.014, 0.010), peb, s.remap(edge, 0.15, 0.95, 0.12, 1.0))         # deeper, darker middle
    ripple = s.math('ADD', s.noise(9, 2), s.math('MULTIPLY', s.noise(26, 2), 0.35))
    return s.done(c, 0.04, ripple, 0.006, 0.55)

ROCK, WATER = mat_rock(), mat_water()
parts = []

def outline(a):
    return 1 + 0.16 * noise.noise(V((math.cos(a) * 1.7, math.sin(a) * 1.7, 4))) 

def stone(centre, size, yaw, name):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    seed = V((R(0, 50), R(0, 50), R(0, 50)))
    cuts = [(V((R(-1, 1), R(-1, 1), R(-0.3, 1))).normalized(), R(0.66, 0.9)) for _ in range(7)]
    turn = Matrix.Rotation(yaw, 3, 'Z') @ Matrix.Rotation(R(-0.3, 0.3), 3, 'X')
    for v in bm.verts:
        p = v.co.normalized() * (1 + 0.28 * noise.noise(v.co * 1.3 + seed) + 0.08 * noise.noise(v.co * 4 + seed))
        for d, h in cuts:                       # split faces
            over = p.dot(d) - h
            if over > 0: p -= d * over * 0.88
        v.co = turn @ V((p.x * size.x, p.y * size.y, p.z * size.z)) + centre
    o = obj(name, bm); o.data.materials.append(ROCK); o.data.set_sharp_from_angle(angle=math.radians(38)); parts.append(o)

# the pool: a gently domed-down sheet whose rim runs under the ring of stones
bm = bmesh.new(); le = bm.verts.layers.float.new('edge')
N, RINGS = 72, 16
mid = bm.verts.new((0, 0, WATER_Z)); mid[le] = 0
rows = []
for r in range(1, RINGS + 1):
    t = r / RINGS; row = []
    for i in range(N):
        a = 2 * math.pi * i / N; rad = 0.46 * outline(a) * t
        v = bm.verts.new((math.cos(a) * rad, math.sin(a) * rad * 0.82, WATER_Z if r < RINGS else -0.012)); v[le] = t; row.append(v)
    rows.append(row)
for i in range(N):
    bm.faces.new((mid, rows[0][i], rows[0][(i + 1) % N]))
    for a, b in zip(rows, rows[1:]):
        bm.faces.new((a[i], b[i], b[(i + 1) % N], a[(i + 1) % N]))
o = obj('pool', bm); o.data.materials.append(WATER); parts.append(o)

a = 0.0; k = 0
while a < 2 * math.pi - 0.08:
    big = R(0.11, 0.155) if random.random() < 0.3 else R(0.045, 0.09)
    rad = 0.46 * outline(a) + big * R(0.15, 0.75)
    # gap at the front (-Y) where the water overflows
    if abs(a - 1.5 * math.pi) > 0.27:
        stone(V((math.cos(a) * rad, math.sin(a) * rad * 0.82, R(-0.025, 0.012))), V((big * R(0.9, 1.45), big * R(0.65, 1.05), big * R(0.4, 0.85))),
              a + math.pi / 2 + R(-0.8, 0.8), f'ring{k}')
        if random.random() < 0.4:                 # a smaller stone wedged behind
            s = R(0.028, 0.05); r2 = rad + big * 0.85; a2 = a + R(-0.12, 0.12)
            stone(V((math.cos(a2) * r2, math.sin(a2) * r2 * 0.82, -0.004)), V((s * 1.3, s, s * 0.7)), R(0, 6), f'wedge{k}')
    a += big * R(1.35, 1.9) / rad; k += 1
for i in range(14):   # washed pebbles trailing out of the overflow
    y = -0.38 - R(0, 0.5); s = R(0.012, 0.032)
    stone(V((R(-0.1, 0.1) * (0.6 - y), y, -s * 0.25)), V((s * 1.3, s, s * 0.6)), R(0, 6), f'run{i}')
# the rock the water seeps from, with two shoulders
stone(V((-0.03, 0.55, 0.07)), V((0.34, 0.19, 0.27)), 0.15, 'head')
stone(V((-0.14, 0.66, 0.05)), V((0.22, 0.16, 0.19)), 0.9, 'head2')
stone(V((0.27, 0.50, 0.03)), V((0.15, 0.13, 0.13)), -0.5, 'shoulder1')
stone(V((-0.33, 0.47, 0.02)), V((0.14, 0.12, 0.11)), 0.7, 'shoulder2')
for i in range(34):   # loose gravel trodden into the soil around it
    a = R(0, 2 * math.pi); rad = R(0.66, 0.92); s = R(0.014, 0.038)
    stone(V((math.cos(a) * rad, math.sin(a) * rad * 0.82, -s * 0.15)), V((s * 1.3, s, s * 0.65)), R(0, 6), f'gravel{i}')

run('Spring', parts, low_tris=0, size=2048, margin=0.0015)
