import os
HERE = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(HERE, "../../lib.py")).read())
V = Vector
rnd = random.uniform

def rock(name, c, r, rot=0.0, rough=0.22, sub=4):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1)
    seed = V((rnd(0, 99), rnd(0, 99), rnd(0, 99)))
    # a few random cleave planes give flat broken faces instead of potato shapes
    cuts = [(V((rnd(-1, 1), rnd(-1, 1), rnd(-1, 1))).normalized(), rnd(0.5, 0.86)) for _ in range(11)]
    for v in bm.verts:
        p = v.co.copy()
        for n, d in cuts:
            e = p.dot(n) - d
            if e > 0: p -= n * e * 0.92
        p *= 1 + rough * noise.noise(p * 1.6 + seed) + 0.07 * noise.noise(p * 6 + seed)
        v.co = V((p.x * r[0], p.y * r[1], p.z * r[2]))
    o = obj(name, bm, False); o.location = c; o.rotation_euler = (rnd(-.08, .08), rnd(-.08, .08), rot)
    return o

def sheet(name, nu, nv, f, thick=0.012):
    bm = bmesh.new()
    g = [[bm.verts.new(f(i / nu, j / nv)) for j in range(nv + 1)] for i in range(nu + 1)]
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((g[i][j], g[i+1][j], g[i+1][j+1], g[i][j+1]))
    o = obj(name, bm)
    m = o.modifiers.new("t", 'SOLIDIFY'); m.thickness = thick; m.offset = 0
    return o

def pole(name, a, b, r0, r1, wob=0.025, seg=24):
    pts, rad = [], []
    for k in range(seg + 1):
        t = k / seg; s = math.sin(math.pi * t)
        pts.append(a.lerp(b, t) + V((noise.noise(V((a.x*3, t*3, 1))), noise.noise(V((t*3, a.y*3, 5))), 0)) * wob * s)
        rad.append(r0 + (r1 - r0) * t)
    return limb(name, pts, rad, 16, 0.16)

# ---------- frame: forked posts, two beams, four rafters
YF, YB = -1.05, 1.15
XS = (-1.75, -0.6, 0.6, 1.75)
def zr(y): return 2.22 + (1.68 - 2.22) * (y - YF) / (YB - YF)     # rafter axis
RR, BR = 0.045, 0.062
for y, tag in ((YF, "F"), (YB, "B")):
    zb = zr(y) - RR - BR
    for x in (-1.6, 1.6):
        top = V((x, y, zb - BR * 0.7))
        pole(f"Post{tag}{x}", V((x + rnd(-.04, .04), y, -0.05)), top, 0.085, 0.065, 0.04)
        for s in (-1, 1):   # natural fork cradling the beam
            limb(f"Fork{tag}{x}{s}", [top + V((0, 0, -.12)), top + V((0, s*.07, .02)), top + V((0, s*.09, .16))], [.05, .035, .018], 10)
        coil(f"lash{tag}{x}", V((x, y, zb - .13)), V((0, 0, 1)), 0.074, 0.09, 8)
        for k in range(5):  # footing stones wedge each post
            a = k * 1.26 + rnd(-.2, .2)
            rock("Foot", V((x + .17*math.cos(a), y + .17*math.sin(a), .045)), (.11, .09, .075), a)
    pole(f"Beam{tag}", V((-2.0, y, zb)), V((2.0, y, zb)), BR, BR * 0.9, 0.012)
for x in XS:
    pole(f"Raft{x}", V((x, YF - .3, zr(YF - .3))), V((x, YB + .25, zr(YB + .25))), RR, RR * .85, 0.008)
    for y in (YF, YB):
        coil(f"x{x}{y}", V((x, y, zr(y) - RR)), V((0, 1, 0)), 0.092, 0.05, 5)

# ---------- hide roof: three overlapping skins, sagging between rafters, ragged edges
def sag(x):
    for a, b in zip(XS, XS[1:]):
        if a <= x <= b: return 0.055 * math.sin(math.pi * (x - a) / (b - a)) ** 2
    return 0.10 * min(1, min(abs(x - XS[0]), abs(x - XS[-1])) / .25) ** 2
for n, (x0, x1, lift) in enumerate(((-1.98, -0.45, 0), (-0.72, 0.78, .02), (0.5, 1.98, .004))):
    def f(u, v, x0=x0, x1=x1, lift=lift, n=n):
        ex = noise.noise(V((v * 6, n * 7, 0))) * .14 + .17 * math.exp(-((v - .12)/.06)**2) + .15 * math.exp(-((v - .86)/.07)**2) - .08 * math.exp(-((v - .5)/.2)**2)
        ey = noise.noise(V((u * 6, n * 3, 4))) * .15 + .12 * math.exp(-((u - .1)/.07)**2) + .12 * math.exp(-((u - .9)/.07)**2) - .06 * math.sin(math.pi*u)
        x = x0 + (x1 - x0) * u + ex * (1 if u > .5 else -1) * abs(2*u - 1) ** 6
        y = (YF - .36) + (YB - YF + .58) * v + ey * abs(2*v - 1) ** 6
        z = zr(y) + RR + .012 + lift - sag(x) + .008 * noise.noise(V((x * 7, y * 7, n))) + .007 * abs(noise.noise(V((x * 3, y * 11, n))))
        return V((x, y, z))
    sheet(f"Roof{n}", 72, 60, f, 0.014)
    for u, v in ((.1, 0), (.9, 0), (.1, 1), (.9, 1)):   # tie-down thongs
        c = f(u, v); front = v == 0
        if abs(c.x) < 1.9:
            y = YF if front else YB
            e = V((c.x, y, zr(y) - RR - BR))
            limb("Thong", [c, c.lerp(e, .5) + V((0, -.05 if front else .05, -.02)), e], [.007]*3, 7)
            coil(f"th{n}{u}{v}", e + V((0, 0, .0)), V((1, 0, 0)), BR + .006, .025, 3)
for n, x in enumerate((-.585, .645)):   # laced seams where skins overlap
    for k in range(17):
        y = YF - .2 + k * .147
        z = zr(y) + RR + .045 - sag(x)
        limb("Lace", [V((x - .09, y, z - .012)), V((x, y + .035, z + .008)), V((x + .09, y + .07, z - .012))], [.006]*3, 6)

# side skin hung from the west beam ends, keeps the low sun out
def side(u, v):
    y = YF + .12 + (YB - YF - .24) * u
    top = zr(y) + RR + .0
    z = top - (top - .06) * v
    x = -1.80 - .33 * v ** 1.5 + .06 * math.sin(u * 19 + v * 2) * v + .03 * noise.noise(V((u*8, v*8, 2)))
    return V((x, y, z + .05 * noise.noise(V((u * 9, 0, 0))) * v))
sheet("SideSkin", 60, 50, side)
for u in (.05, .35, .65, .95):
    p = side(u, 1)
    rock("Hold", V((p.x - .03, p.y, .07)), (.17, .14, .1), rnd(0, 3))

# ---------- dry-stone crescent windbreak
def arc(a, R): return V((2.45 * math.cos(a) * R, 0.15 + 2.05 * math.sin(a) * R, 0))
A0, A1 = math.radians(18), math.radians(162)
for c in range(7):
    a = A0 + rnd(0, .08)
    while a < A1:
        edge = min(a - A0, A1 - a)
        L = rnd(.09, .30)
        if c < 2 + edge * 8 + rnd(-.6, .6):
            p = arc(a, 1.0 + rnd(-.03, .03) - .007 * c); p.z = .065 + c * .118 + rnd(-.02, .02)
            rock("Wall", p, (L, rnd(.15, .24) - c * .01, rnd(.07, .11)), math.atan2(2.05*math.cos(a), -2.45*math.sin(a)) + rnd(-.3, .3), .28)
            q = arc(a + L*.33, 1.0 + rnd(.03, .07)*random.choice((-1, 1))); q.z = p.z + .045
            rock("Chink", q, (rnd(.05, .09), .07, .04), rnd(0, 6), sub=3)
        a += L * 1.5 / 2.25
for k in range(90):  # rubble at the wall foot
    a = rnd(math.radians(14), math.radians(166))
    p = arc(a, rnd(.86, 1.19)); s = rnd(.025, .075); p.z = s * .35
    rock("Rubble", p, (s, s * .8, s * .65), rnd(0, 6), sub=3)

# ---------- hearth
H = V((0.15, -1.95, 0))
for k in range(12):
    a = k / 12 * 6.283
    rock("Hearth", H + V((.40*math.cos(a), .40*math.sin(a), .065)), (.12, .09, .09), a + 1.57)
for k in range(7):
    a = k * .9 + rnd(-.2, .2)
    pole(f"Char{k}", H + V((.31*math.cos(a), .31*math.sin(a), .03)), H + V((-.05*math.cos(a), -.05*math.sin(a), .13 + k*.008)), .032, .02)
for k in range(60):
    a, d = rnd(0, 6.28), rnd(0, .27)
    rock("Ash", H + V((d*math.cos(a), d*math.sin(a), .012)), (.03, .024, .016), a, sub=2)

# ---------- bedding
def pelt(name, cx, cy, rx, ry, rot, z, seed):
    def f(u, v):
        a = u * 6.2832
        k = 1 + .2 * noise.noise(V((math.cos(a)*2.3, math.sin(a)*2.3, seed)))
        k += .16 * max(0, math.cos(4*a + .7)) ** 3           # leg flaps
        d = v
        x, y = rx*k*d*math.cos(a), ry*k*d*math.sin(a)
        h = z*(1 - .75*d**6) + .035*(1 - d**2) + .012*abs(noise.noise(V((x*23, y*23, seed)))) + .022*noise.noise(V((x*7, y*7, seed))) * min(1, d*4)
        c, s = math.cos(rot), math.sin(rot)
        return V((cx + x*c - y*s, cy + x*s + y*c, max(.014, h)))
    sheet(name, 96, 16, f, .016)
def straw(cx, cy, rx, ry, n):
    for k in range(n):
        a, d = rnd(0, 6.28), math.sqrt(rnd(0, 1))
        p = V((cx + rx*d*math.cos(a), cy + ry*d*math.sin(a), rnd(.006, .07)*(1.15 - d)))
        t = rnd(0, 6.28) if d < .8 else a + rnd(-1, 1)
        e = V((math.cos(t), math.sin(t), 0)) * rnd(.07, .17)
        limb("Straw", [p - e, p + V((0, 0, rnd(0, .025))), p + e], [.004, .0055, .001], 4, 0)
straw(-.85, .5, .65, 1.02, 1400); straw(.5, .62, .6, .95, 1300)
pelt("Bed1", -.85, .5, .5, .86, .12, .085, 3)
pelt("Bed2", .5, .62, .45, .78, -.2, .085, 8)
pole("Roll", V((-1.3, 1.3, .15)), V((-.45, 1.4, .15)), .125, .12, .02)
for x in (-1.12, -.65):
    coil(f"roll{x}", V((x, 1.3 + (x + 1.3)*.118, .15)), V((1, .118, 0)), .13, .06, 4)

# ---------- ostrich eggshell water flasks in a sand-set ring
for k, (dx, dy) in enumerate(((0, 0), (.17, .04), (.07, .17), (-.09, .15), (.2, -.14))):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=30, radius=1)
    for v in bm.verts: v.co = V((v.co.x*.07, v.co.y*.07, v.co.z*.092))
    o = obj("Egg", bm); o.location = (1.22 + dx, .85 + dy, .08); o.rotation_euler = (rnd(-.25, .25), rnd(-.25, .25), 0)
    p = o.location
    limb("Stopper", [p + V((0, 0, .08)), p + V((0, 0, .115))], [.022, .017], 10)
    for j in range(6):
        a = j + k
        rock("Nest", V((p.x + .083*math.cos(a), p.y + .083*math.sin(a), .022)), (.038, .03, .028), a, sub=2)

# ---------- waterskin hung from the front east post
top = V((1.6, YF - .072, 1.52))
coil("peg", V((1.6, YF, 1.52)), V((0, 0, 1)), .083, .03, 3)
pts = [top + V((0, -.01 - .075*min(1, t*2.4), -t*.62)) for t in [i/24 for i in range(25)]]
limb("Skin", pts, [.009 if i < 8 else .009 + .125*math.sin(math.pi*min(.93, (i-7)/19))**.75 for i in range(25)], 28, .07)

# ---------- quern, firewood, spears
rock("Quern", V((1.15, -.25, .06)), (.33, .23, .09), .5, .1)
rock("Muller", V((1.12, -.24, .175)), (.085, .075, .055), 0, .06)
for k in range(13):
    row = 0 if k < 6 else 1 if k < 11 else 2
    i = k - (0, 6, 11)[row]
    y = .15 + i*.085 + row*.043
    pole(f"Wood{k}", V((-1.62 + rnd(-.06, .06), y, .045 + row*.072)) + V((0, 0, 0)), V((-1.55 + rnd(-.06, .06), y + .5, .045 + row*.072)), .043, .034, .015)
for k, x in enumerate((.95, 1.14, 1.3)):
    a = V((x + .06, YB - .55 - .03*k, -.01)); b = V((x - .03, YB - BR - .022, zr(YB) - RR - BR + .01))
    pole(f"Spear{k}", a, b, .019, .015, .006)
    d = (b - a).normalized()
    limb(f"Point{k}", [b - d*.02, b + d*.045, b + d*.15], [.018, .030, .002], 6, .22)

# ---------- wind-rippled sand, drifted against the windward side of the wall (seamless Cartesian grid)
def ground(u, v):
    x = -4.6 + 9.2 * u
    y = -4.3 + 8.4 * v
    d = min(1.0, math.hypot(x/4.6, (y + .1)/4.2))
    q = math.hypot(x/2.45, (y - .15)/2.05); ang = math.atan2((y - .15)/2.05, x/2.45)
    drift = .30*math.exp(-((q - 1.17)/.13)**2) * max(0, min(1, (ang - .3)*2, (2.84 - ang)*2))
    ripple = .010*math.sin((x*.8 + y*.35)*24 + 2.5*noise.noise(V((x, y, 0)))) * min(1, max(0, q - 1.15)*3)
    return V((x, y, -.02*max(0, d - .8)/.2 + .006*min(1, (1 - d)*5) + (drift + ripple + .02*noise.noise(V((x*1.3, y*1.3, 3))))*min(1, (1 - d)*6)))
sheet("Sand", 220, 200, ground, .004)

finish(HERE, "Desert", 1.18)
