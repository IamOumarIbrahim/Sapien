import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from itemlib import *
R = random.uniform
s = Shader('cord')
c = s.mix((0.17, 0.12, 0.055), (0.38, 0.30, 0.16), s.remap(s.noise(130, 5), 0.38, 0.64))
c = s.mix(c, (0.09, 0.065, 0.03), s.remap(s.noise(17, 4), 0.52, 0.70, 0, 0.7))   # handled, dirty stretches
CORD = s.done(c, 0.78, s.noise(1100, 6), 0.0005)
# centre line: a loose hand coil of five turns, then a tail
def centre(u):
    a = u * 2 * math.pi
    r = 0.056 + 0.010 * math.sin(u * 4.7) + 0.005 * math.sin(u * 8.9)
    z = 0.0042 + 0.0030 * u + 0.0022 * math.sin(a * 1.7 + u)
    if u > 5:
        e = u - 5; r += 0.05 * e * e; z = max(0.0042, z - 0.022 * e)
    return V((r * math.cos(a), r * math.sin(a) * 0.88, z))
N = 2600
pts = [centre(5.45 * i / N) for i in range(N + 1)]
parts = []; dist = [0.0]
for a, b in zip(pts, pts[1:]): dist.append(dist[-1] + (b - a).length)
for ply in range(2):
    path = []
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, N)] - pts[max(i - 1, 0)]).normalized()
        u = d.cross(V((0, 0, 1))).normalized(); v = d.cross(u)
        tw = dist[i] / 0.014 * 2 * math.pi + ply * math.pi
        path.append(p + (u * math.cos(tw) + v * math.sin(tw)) * 0.0017)
    parts.append(tube('ply', path, [0.0021] * len(path), 8, CORD))
for end, sign in ((pts[0], -1), (pts[-1], 1)):   # frayed ends
    d = ((pts[-1] - pts[-12]) if sign > 0 else (pts[0] - pts[11])).normalized()
    for i in range(14):
        tip = end + d * R(0.01, 0.022) + V((R(-.007, .007), R(-.007, .007), R(-.003, .004)))
        tip.z = max(tip.z, 0.001)
        parts.append(tube('hair', [end, end.lerp(tip, 0.5) + V((0, 0, 0.001)), tip], [0.0007, 0.0005, 0.0002], 4, CORD))
run('Cord', parts, low_tris=0, size=2048)
