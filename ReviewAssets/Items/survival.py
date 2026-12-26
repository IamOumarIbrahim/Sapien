"""Stone axe, roasting spit and three meat cuts.  blender -b --python survival.py -- <Name> <clay|tex>"""
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
WHICH = sys.argv[-2]
from itemlib import *


def rough(pts, radii, sides, name, mat, amp=0.06):
    fine, rad = [], []
    for k in range(len(pts) - 1):
        for q in range(6):
            fine.append(pts[k].lerp(pts[k + 1], q / 6)); rad.append(radii[k] + (radii[k + 1] - radii[k]) * q / 6)
    fine.append(pts[-1]); rad.append(radii[-1])
    o = tube(name, fine, rad, sides, mat)
    o.data.update()
    normals = [v.normal.copy() for v in o.data.vertices]
    for v, n in zip(o.data.vertices, normals):
        v.co += n * amp * rad[0] * noise.noise(v.co * 70)
    return o


def wood():
    s = Shader('wood')
    c = s.mix((0.085, 0.052, 0.028), (0.23, 0.15, 0.08), s.remap(s.noise(35, 8, 0.65), 0.38, 0.66))
    c = s.mix(c, (0.03, 0.02, 0.012), s.remap(s.noise(140, 4), 0.55, 0.68, 0, 0.8))
    return s.done(c, s.remap(s.noise(60), 0.3, 0.7, 0.6, 0.85), s.noise(220, 8, 0.7), 0.0015)


def cord():
    s = Shader('cord')
    c = s.mix((0.20, 0.14, 0.07), (0.42, 0.32, 0.17), s.remap(s.noise(120, 6), 0.4, 0.65))
    return s.done(c, 0.9, s.noise(600, 6), 0.0006)


def wrap(name, centre, axis, radius, width, turns, mat, thick=0.0032):
    axis = axis.normalized(); u = axis.orthogonal().normalized(); v = axis.cross(u); n = turns * 18
    return tube(name, [centre + axis * width * (k / n - 0.5) + (u * math.cos(k / 18 * 2 * math.pi) + v * math.sin(k / 18 * 2 * math.pi)) * radius
                       for k in range(n + 1)], [thick] * (n + 1), 6, mat)


def axe():
    w, c = wood(), cord()
    handle = rough([V((0.004, 0, 0.0)), V((0, 0, 0.03)), V((-0.008, 0, 0.18)), V((0.004, 0, 0.34)), V((0, 0, 0.47))],
                   [0.021, 0.018, 0.0165, 0.02, 0.022], 18, 'handle', w)
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.0)
    for vert in bm.verts:
        d = vert.co.normalized()
        edge = max(0.0, d.x)                       # thins and widens towards the bit
        vert.co = V((d.x * 0.085, d.y * 0.030 * (1 - 0.82 * edge ** 1.5), d.z * 0.042 * (1 + 0.35 * edge)))
    random.seed(5)
    for _ in range(70):                            # flake scars
        n_ = V((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
        h = max(v.co.dot(n_) for v in bm.verts) - random.uniform(0.0015, 0.0045)
        for v in bm.verts:
            e = v.co.dot(n_) - h
            if e > 0: v.co -= n_ * e * 0.9
    bmesh.ops.translate(bm, vec=V((0.028, 0, 0.425)), verts=bm.verts)
    head = obj('head', bm, smooth=False)
    s = Shader('flintstone')
    col = s.mix((0.045, 0.042, 0.040), (0.17, 0.155, 0.135), s.remap(s.noise(40, 8, 0.65), 0.4, 0.66))
    col = s.mix(col, (0.32, 0.29, 0.23), s.remap(s.noise(300, 2), 0.64, 0.72, 0, 0.7))
    head.data.materials.append(s.done(col, s.remap(s.noise(80), 0.3, 0.7, 0.35, 0.6), s.noise(300, 8, 0.7), 0.0006))
    parts = [handle, head,
             wrap('lash1', V((0, 0, 0.425)), V((0.55, 0, 1)), 0.033, 0.026, 6, c),
             wrap('lash2', V((0, 0, 0.425)), V((-0.55, 0, 1)), 0.033, 0.026, 6, c),
             wrap('lash3', V((0, 0, 0.467)), V((0, 0, 1)), 0.023, 0.018, 5, c),
             wrap('lash4', V((0, 0, 0.375)), V((0, 0, 1)), 0.022, 0.026, 7, c),
             wrap('grip', V((-0.001, 0, 0.07)), V((0, 0, 1)), 0.020, 0.07, 14, c)]
    return parts, 14000, 2048


def rack():
    w, c = wood(), cord()
    parts = []
    for i, y in enumerate((-0.55, 0.55)):          # a forked stick driven in at each end
        parts.append(rough([V((0.01, y, -0.04)), V((-0.008, y, 0.25)), V((0.006, y, 0.50)), V((0, y, 0.675))], [0.030, 0.027, 0.025, 0.024], 16, f'post{i}', w, 0.12))
        for j, x in enumerate((-1, 1)):
            parts.append(rough([V((0, y, 0.66)), V((x * 0.028, y, 0.715)), V((x * 0.04, y, 0.78))], [0.019, 0.015, 0.009], 12, f'fork{i}{j}', w, 0.12))
        parts.append(wrap(f'tie{i}', V((0, y, 0.66)), V((0, 0, 1)), 0.029, 0.04, 6, c, 0.004))
        for j in range(3):                          # wedging stones at the foot
            bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=0.05)
            a = 2.1 * j + i
            for v in bm.verts: v.co *= 1 + 0.3 * noise.noise(v.co * 25 + V((j, i, 0))); v.co.z *= 0.6
            bmesh.ops.translate(bm, vec=V((math.cos(a) * 0.06, y + math.sin(a) * 0.06, 0.015)), verts=bm.verts)
            o = obj(f'rock{i}{j}', bm)
            s = Shader(f'rk{i}{j}')
            col = s.mix((0.07, 0.065, 0.055), (0.2, 0.18, 0.15), s.remap(s.noise(30, 8), 0.4, 0.65))
            o.data.materials.append(s.done(col, 0.85, s.noise(200, 8), 0.001)); parts.append(o)
    parts.append(rough([V((0, -0.66, 0.718)), V((0.004, -0.2, 0.721)), V((-0.003, 0.25, 0.719)), V((0, 0.66, 0.72))], [0.014, 0.0135, 0.013, 0.012], 14, 'spit', w, 0.08))
    return parts, 22000, 2048


def meat(size):
    random.seed(int(size * 1000))
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.0)
    for v in bm.verts:
        d = v.co.normalized()
        k = 1 + 0.22 * noise.noise(d * 1.6 + V((size * 90, 1, 3))) + 0.07 * noise.noise(d * 5)
        # a slab folded over the pole, which runs through its middle along Y
        v.co = V((d.x * 0.78 * size, d.y * 0.46 * size * (1 - 0.35 * abs(d.x) ** 3), d.z * 0.24 * size)) * k
        v.co.z -= (v.co.x / (0.78 * size)) ** 2 * size * 0.55 - 0.08 * size
    bm.normal_update()
    for v in bm.verts:
        v.co += v.normal * size * 0.018 * noise.noise(V((v.co.x * 260, v.co.y * 40, v.co.z * 90)))
    o = obj('meat', bm)
    s = Shader('flesh')
    col = s.mix((0.20, 0.012, 0.010), (0.42, 0.045, 0.030), s.remap(s.noise(30 / (size * 8), 7), 0.4, 0.64))
    for level in (0.44, 0.60):                     # thin marbled fat seams
        n2 = s.noise(17 / (size * 8), 4, 0.6)
        col = s.mix(col, (0.62, 0.42, 0.30), s.math('MULTIPLY', s.remap(n2, level - 0.014, level, 0, 1), s.remap(n2, level, level + 0.014, 1, 0)))
    col = s.mix(col, (0.10, 0.004, 0.006), s.remap(s.noise(260, 3), 0.58, 0.72, 0, 0.6))
    o.data.materials.append(s.done(col, s.remap(s.noise(55), 0.3, 0.7, 0.3, 0.55), s.noise(170, 8, 0.7), 0.0016))
    return [o], 5000, 1024


build = {'StoneAxe': axe, 'CookRack': rack, 'MeatSmall': lambda: meat(0.085), 'MeatMedium': lambda: meat(0.13), 'MeatLarge': lambda: meat(0.17)}[WHICH]
objs, tris, size = build()
run(WHICH, objs, low_tris=tris, size=size)
