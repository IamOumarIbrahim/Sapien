import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from itemlib import *
R = random.uniform
Z = V((0, 0, 1))

def mat_leaf():
    s = Shader('leaf'); var = s.attr('var'); side = s.attr('side'); along = s.attr('along')
    c = s.mix((0.030, 0.085, 0.012), (0.105, 0.19, 0.030), var)
    c = s.mix(c, (0.20, 0.26, 0.055), s.remap(s.noise(55, 6), 0.52, 0.72, 0, 0.6))
    vein = s.math('SINE', s.math('MULTIPLY', s.math('SUBTRACT', along, s.math('MULTIPLY', side, 0.22)), 44.0), 0)
    vein = s.math('MAXIMUM', s.remap(vein, 0.9, 1.0), s.remap(side, 0.0, 0.09, 1.0, 0.0))
    c = s.mix(c, (0.20, 0.27, 0.08), s.math('MULTIPLY', vein, 0.75))
    c = s.mix(c, (0.17, 0.085, 0.022), s.remap(s.math('ADD', side, s.math('MULTIPLY', s.noise(140, 4), 1.2)), 1.45, 1.75))  # browned edges
    height = s.math('ADD', s.math('MULTIPLY', vein, -0.6), s.noise(420, 4))
    return s.done(c, s.remap(s.noise(80), 0.3, 0.7, 0.45, 0.68), height, 0.0006)

def mat_wood():
    s = Shader('cane')
    c = s.mix((0.085, 0.040, 0.022), (0.11, 0.115, 0.035), s.remap(s.noise(18, 5), 0.4, 0.62))
    return s.done(c, 0.7, s.noise(600, 6), 0.0006)

def mat_berry():
    s = Shader('berry'); var = s.attr('var')
    c = s.mix((0.33, 0.012, 0.012), (0.010, 0.004, 0.018), s.remap(var, 0.22, 0.34))
    c = s.mix(c, (0.05, 0.018, 0.06), s.remap(s.noise(260, 3), 0.55, 0.75, 0, 0.6))
    c = s.mix((0.004, 0.001, 0.004), c, s.remap(s.attr('bump'), 0.0, 0.55, 0.15, 1.0))
    return s.done(c, s.remap(s.noise(400), 0.3, 0.7, 0.16, 0.34), s.noise(900, 3), 0.00015)

LEAF, WOOD, BERRY = mat_leaf(), mat_wood(), mat_berry()
parts = []

def layers(bm):
    return [bm.verts.layers.float.new(n) for n in ('var', 'side', 'along')]

def leaf(base, out, length):
    """toothed, cupped leaf whose stalk starts exactly at base"""
    out = out.normalized()
    stalk_end = base + out * length * 0.35
    stalk_end.z = max(stalk_end.z, 0.02)
    parts.append(tube('stalk', [base, base.lerp(stalk_end, 0.5) + Z * 0.003, stalk_end], [0.0012, 0.001, 0.0008], 5, WOOD))
    fwd = V((out.x, out.y, R(-0.55, 0.15))).normalized()
    right = fwd.cross(Z).normalized(); up = right.cross(fwd).normalized()
    roll = Matrix.Rotation(R(-0.6, 0.6), 3, fwd); right, up = roll @ right, roll @ up
    bm = bmesh.new(); lv, ls, la = layers(bm); var = random.random(); rows = []
    N = 11
    for i in range(N + 1):
        t = i / N
        w = length * 0.34 * math.sin(math.pi * min(1, t ** 0.75 * 0.97 + 0.015)) * (1 + (0.11 if i % 2 else -0.08) * (0 < i < N))
        row = []
        for j in (-1, -0.5, 0, 0.5, 1):
            droop = -length * 0.28 * t * t
            p = stalk_end + fwd * (length * t + abs(j) * length * 0.035 * (i % 2)) + right * (j * w) + up * (droop + abs(j) * w * 0.32 + 0.0012 * math.sin(t * 9 + j * 3))
            p.z = max(p.z, 0.012)
            v = bm.verts.new(p); v[lv] = var; v[ls] = abs(j); v[la] = t; row.append(v)
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for k in range(4):
            bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
    o = obj('leaf', bm); o.data.materials.append(LEAF); parts.append(o)

def berry(base, direction):
    direction = direction.normalized()
    r = R(0.0075, 0.0105); end = base + direction * R(0.018, 0.03); end.z = max(end.z, 0.02)
    parts.append(tube('pedicel', [base, base.lerp(end, 0.55) + Z * 0.004, end], [0.0009, 0.0008, 0.0008], 5, WOOD))
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    lv = bm.verts.layers.float.new('var'); lb = bm.verts.layers.float.new('bump'); var = random.random()
    seeds = []
    for i in range(22):   # evenly spread drupelets
        y = 1 - 2 * (i + 0.5) / 22; q = math.sqrt(1 - y * y); a = i * 2.39996
        seeds.append(V((q * math.cos(a), q * math.sin(a), y)))
    axis = V((0, 0, -1)).lerp(direction, 0.5).normalized()
    turn = V((0, 0, -1)).rotation_difference(axis)
    for v in bm.verts:
        d = v.co.normalized(); near = max(d.dot(s) for s in seeds)
        bump = max(0.0, 1 - math.acos(min(1, near)) / 0.52)
        k = r * (0.62 + 0.46 * bump ** 0.45)
        v.co = turn @ V((d.x * k, d.y * k, d.z * k * 1.2)) + end + axis * r * 0.85
        v[lv] = var; v[lb] = bump
    o = obj('berry', bm); o.data.materials.append(BERRY); parts.append(o)

def bez(a, b, c, t):
    return a.lerp(b, t).lerp(b.lerp(c, t), t)

CANES = 13
for i in range(CANES):
    a = i * 2.39996 + R(-0.25, 0.25)
    d = V((math.cos(a), math.sin(a), 0))
    reach = R(0.09, 0.27) if i > 2 else R(0.02, 0.08)
    height = R(0.24, 0.40) if reach < 0.19 else R(0.17, 0.27)
    p0 = d * R(0.004, 0.025) + V((0, 0, -0.035))
    p1 = d * reach * 0.35 + Z * height * 1.25
    p2 = d * reach + Z * height * R(0.6, 0.95)
    pts = [bez(p0, p1, p2, k / 16) + (V((noise.noise(V((k * .4, i, 0))), noise.noise(V((i, k * .4, 3))), 0)) * 0.012 if k else V()) for k in range(17)]
    parts.append(tube('cane', pts, [0.0048 * (1 - 0.75 * k / 16) for k in range(17)], 7, WOOD))
    side = d.cross(Z)
    for k in range(3, 17):
        flip = 1 if k % 2 else -1
        out = side * flip + d * R(0.0, 0.8) + Z * R(-0.1, 0.5)
        leaf(pts[k], out, R(0.040, 0.066) * (1 - 0.25 * (k / 16) ** 3))
        if k % 3 == 0: leaf(pts[k], -side * flip + d * R(-0.4, 0.5), R(0.033, 0.05))
    leaf(pts[16], d + Z * 0.3, 0.04)
    for k in (9, 12, 14, 16):
        if random.random() < 0.6:
            for n in range(random.randint(2, 4)):
                berry(pts[k], d * R(0.2, 1) + side * R(-0.8, 0.8) + Z * R(-0.2, 0.6))

run('BerryBush', parts, low_tris=0, size=4096, margin=0.0008)
