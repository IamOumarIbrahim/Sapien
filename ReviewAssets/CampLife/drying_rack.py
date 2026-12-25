import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
# two shear-leg ends, three rails, split fish and meat strips over them, a smudge fire bed below
H = 1.35
for x in (-.85, .85):
    pole((x, -.5, 0), (x, .09, H + .2), .032)
    pole((x + .03, .5, 0), (x + .03, -.09, H + .2), .032)
    lash((x + .015, 0, H + .05), (1, 0, 0), .062, 8)
    pole((x, -.33, .5), (x, .33, .5), .022)
rails = [(0.0, H + .075), (-.29, .53), (.29, .53)]
pole((-1.08, 0, H + .085), (1.08, 0, H + .085), .028, 'peeled')
for yy in (-.27, .27):
    pole((-1.02, yy, .535), (1.02, yy, .535), .02, 'peeled')


def drape(x, yy, z, rail, length, width, kind, thick, twist):
    """A strip folded over a rail, hanging down both sides."""
    bm = bmesh.new()
    n, w = 40, 7
    grid = []
    for i in range(n + 1):
        t = i / n * 2 - 1                      # -1 .. 1, 0 = on top of the rail
        s = abs(t) * length * (1.0 if t < 0 else .7)
        arc = rail + thick * .4
        if s < arc * math.pi / 2:
            a = s / arc
            off, drop = math.sin(a) * arc, math.cos(a) * arc
        else:
            d = s - arc * math.pi / 2
            off, drop = arc + .012 * math.sin(d * 26 + x * 20) * min(1, d * 6), -d
        row = []
        half = width / 2 * (1 - .55 * abs(t) ** 2.2) * (1 + .22 * noise.noise(Vector((i * .35, x * 30, t))))
        for j in range(w):
            u = j / (w - 1) * 2 - 1
            curl = .012 * u * u * abs(t) + .008 * noise.noise(Vector((u * 2.5, t * 9, x * 13)))
            row.append(bm.verts.new((x + u * half + twist * s * .12, yy + math.copysign(off, t) + curl * math.copysign(1, t), z + drop)))
        grid.append(row)
    for a, b in zip(grid, grid[1:]):
        for j in range(w - 1):
            bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
    o = obj('strip', bm, kind)
    mod = o.modifiers.new('s', 'SOLIDIFY'); mod.thickness, mod.offset = thick, 0
    bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='s')


for k, x in enumerate((-.66, -.5, -.36, -.2, -.05)):
    drape(x + random.uniform(-.02, .02), 0, H + .085, .028, random.uniform(.24, .4), random.uniform(.07, .1), 'meat', .016, random.uniform(-1, 1))
    if k % 2 == 0:
        drape(x + .06, 0, H + .085, .028, .2, .03, 'fat', .011, random.uniform(-1, 1))
for yy in (-.27, .27):
    for x in (-.62, -.38, -.15, .1):
        drape(x + random.uniform(-.04, .04), yy, .535, .02, random.uniform(.13, .2), random.uniform(.045, .07), 'meat', .012, random.uniform(-1, 1))


def fish(x, L):
    """Gutted fish hung by the tail on a cord."""
    top = Vector((x, 0, H + .07))
    tail = top + Vector((0, random.uniform(-.015, .015), -random.uniform(.13, .2)))
    cord(top, tail, .0035)
    pts, radii = [], []
    for i in range(17):
        t = i / 16
        pts.append(tail + Vector((.014 * math.sin(t * 3 + x * 9), .006 * math.sin(t * 5), -L * t + .008)))
        radii.append(.008 + L * .12 * math.sin(math.pi * min(1, t * .93 + .02)) ** .9 * (.35 + .65 * t))
    body = tube(pts, radii, 'fish', 20, .08)
    for v in body.data.vertices:
        v.co.y = v.co.y * .42                      # flattened flanks
    face = tube([p + Vector((0, -r * .2, 0)) for p, r in zip(pts[2:15], radii[2:15])], [r * .72 for r in radii[2:15]], 'flesh', 18, .14)
    for v in face.data.vertices:
        mid_y = -.006
        v.co.y = mid_y + (v.co.y - mid_y) * .42 - .003
    for i in (4, 6, 8, 10, 12):                    # knife scores across the flesh
        p, r = pts[i], radii[i]
        yf = p.y - r * .2 * .42 - r * .72 * .42 - .004
        tube([Vector((p.x - r * .55, yf + .004, p.z + .006)), Vector((p.x, yf, p.z - .002)), Vector((p.x + r * .55, yf + .004, p.z + .006))], [.0012, .0022, .0012], 'fish', 6)
    for side in (-1, 1):                           # forked tail and a back fin
        tube([pts[1], pts[0] + Vector((side * .02, 0, .012)), pts[0] + Vector((side * .045, 0, .03))], [.012, .007, .002], 'fish', 8)
    mid = pts[9]
    tube([mid + Vector((radii[9] * .8, 0, .02)), mid + Vector((radii[9] + .025, 0, -.015))], [.012, .002], 'fish', 8)
    for side in (-1, 1):
        blob(pts[13] + Vector((.008, side * radii[13] * .42, 0)), (.008, .006, .008), 'soot', 0, sub=2)


for x in (.16, .3, .46, .6, .73):
    fish(x, random.uniform(.24, .33))
# smudge fire: ring of stones, charred sticks, ash
for i in range(11):
    a = i / 11 * math.tau
    blob((math.cos(a) * .3, math.sin(a) * .2, .032), (random.uniform(.05, .075), random.uniform(.045, .065), .045), 'stone', .3, sub=3, flatten=-.034)
blob((0, 0, .004), (.24, .15, .028), 'soot', .35, flatten=-.006)
for i in range(6):
    a = i / 6 * math.tau + .4
    pole((math.cos(a) * .22, math.sin(a) * .14, .022), (-math.cos(a) * .04, -math.sin(a) * .03, .06), .016, 'soot')
finish('DryingRack')
