import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
# a lashed pole frame propped on two back stays, with a fresh hide laced into it
lean = .2
def y(z): return lean * z
posts = [(-.72, 1.55), (.72, 1.62)]
for x, h in posts:
    pole((x, y(0), 0), (x * 1.02, y(h), h), .036)
    pole((x, y(1.25), 1.25), (x * 1.12, y(1.25) + .72, 0), .028)
    lash((x * 1.015, y(1.25) + .02, 1.25), (0, lean, 1), .045)
for z in (.24, 1.43):
    pole((-.86, y(z) - .055, z), (.86, y(z) - .055, z), .03)
    for x, _ in posts:
        lash((x, y(z) - .03, z), (1, 0, 0), .052)
# the hide: an irregular outline with neck, legs and tail lobes, sagging in the middle
def outline(a, t_pull=1.0):
    lobes = sum(k * math.exp(-((math.atan2(math.sin(a - c), math.cos(a - c))) / w) ** 2) for c, k, w in
                ((.66, .42, .13), (2.48, .44, .13), (3.8, .4, .14), (5.62, .45, .14), (1.57, .24, .2), (4.71, .2, .06)))
    tug = .05 * t_pull * abs(math.sin(a * 12))
    return .7 + lobes + tug + .07 * noise.noise(Vector((math.cos(a) * 3, math.sin(a) * 3, 0)))
bm, N, R = bmesh.new(), 144, 22
centre_z = .84
rings = []
for i in range(1, R + 1):
    t = i / R
    ring = []
    for j in range(N):
        a = j / N * math.tau
        x = math.cos(a) * outline(a, t ** 6) * .57 * t
        z = centre_z + math.sin(a) * outline(a, t ** 6) * .5 * t
        yy = y(z) - .055 + .06 * (1 - t * t) + .012 * noise.noise(Vector((x * 7, z * 7, 1))) * (1 - t * .5) + .008 * t ** 10 * math.cos(a * 24) + .016 * noise.noise(Vector((x * 6, z * 11, 3))) * math.sin(math.pi * t)
        ring.append(bm.verts.new((x, yy, z)))
    rings.append(ring)
mid = bm.verts.new((0, y(centre_z) + .005, centre_z))
for j in range(N):
    bm.faces.new((mid, rings[0][j], rings[0][(j + 1) % N]))
for a, b in zip(rings, rings[1:]):
    for j in range(N):
        bm.faces.new((a[j], b[j], b[(j + 1) % N], a[(j + 1) % N]))
rim = [v.co.copy() for v in rings[-1]]
hide = obj('hide', bm, 'skin_inner')
sol = hide.modifiers.new('s', 'SOLIDIFY'); sol.thickness, sol.offset = .008, 0
bpy.context.view_layer.objects.active = hide; bpy.ops.object.modifier_apply(modifier='s')
tube(rim + rim[:1], .008, 'hide', 8)
# lacing from the rim to the nearest bar or post
for j in range(3, N, 6):
    p = rim[j]
    options = [(abs(p.z - 1.43), Vector((p.x * 1.05, y(1.43) - .055, 1.43))), (abs(p.z - .24), Vector((p.x * 1.05, y(.24) - .055, .24))),
               (abs(abs(p.x) - .72), Vector((math.copysign(.73, p.x), y(p.z), p.z)))]
    cord(p, min(options, key=lambda o: o[0])[1], .0045)
# the flint scraper and a stone, left at the foot
blob((.45, -.16, .05), (.11, .09, .06), 'stone', .3, flatten=-.052)
blob((.22, -.2, .018), (.075, .035, .02), 'stone', .25, sub=3, flatten=-.018)
finish('HideFrame')
