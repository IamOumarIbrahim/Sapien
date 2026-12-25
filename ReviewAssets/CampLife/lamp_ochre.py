import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *
# a pecked stone grease lamp (tallow and a moss wick) beside an ochre grinding set, on a flat work slab
slab = blob((0, 0, .022), (.3, .2, .03), 'stone', .18, sub=6, flatten=-.022)
for v in slab.data.vertices:                                   # split rim facets and pecked, pitted face
    a = math.atan2(v.co.y, v.co.x)
    rim = min(1.0, math.hypot(v.co.x / .3, v.co.y / .2))
    chip = round(noise.noise(Vector((a * 4.2, v.co.z * 40, 2))) * 3) / 3
    v.co.x *= 1 + .12 * chip * rim ** 4
    v.co.y *= 1 + .12 * chip * rim ** 4
    if v.co.z > .002:
        v.co.z += .0035 * noise.noise(v.co * 55) - .004 * abs(noise.noise(v.co * 18))
top = .046
def bowl(c, R, depth, spout=True):
    c = Vector(c)
    prof = [(R * .62, 0), (R * .9, depth * .35), (R, depth * .8), (R * .96, depth), (R * .86, depth * 1.04),
            (R * .74, depth * .86), (R * .5, depth * .5), (R * .22, depth * .4), (.001, depth * .38)]
    o = lathe(prof, 'stone', c, 56, .09)
    if spout:                                                 # the handle stub of the old cave lamps
        tube([c + Vector((R * .85, 0, depth * .72)), c + Vector((R * 1.45, 0, depth * .7)), c + Vector((R * 1.8, 0, depth * .66))],
             [.017, .015, .012], 'stone', 14, .15)
    return o
lc = (-.12, .02, top - .004)
bowl(lc, .07, .04)
lathe([(.052, .022), (.03, .0245), (.001, .025)], 'fat', lc, 40, .02)
wick = [Vector(lc) + Vector(p) for p in ((.012, .005, .024), (-.012, -.002, .03), (-.034, -.008, .034), (-.047, -.011, .046))]
tube(wick, [.006, .0055, .005, .0022], 'soot', 8, .5)
# ochre: a grinding slab with its pounder, raw lumps, a shell of mixed paint
blob((.1, -.02, top + .004), (.085, .065, .012), 'stone', .15, flatten=-.008)
blob((.1, -.02, top + .0145), (.05, .038, .004), 'ochre', .5)
blob((.14, -.005, top + .032), (.03, .028, .022), 'stone', .2)
for x, y, s, k in ((.2, .07, .026, 'ochre'), (.235, .035, .019, 'ochre'), (.16, .1, .022, 'ochre_y'), (.205, .105, .014, 'ochre_y'), (.02, .09, .02, 'soot')):
    blob((x, y, top + s * .55), (s * 1.2, s, s * .75), k, .45, sub=3)
sc = Vector((.04, -.11, top - .006))
lathe([(.014, 0), (.034, .006), (.048, .017), (.045, .019), (.03, .011), (.001, .008)], 'bone', sc, 46, .05, .045)
lathe([(.031, .0125), (.001, .013)], 'ochre', sc, 40, .06)
# a bone spatula leaning on the slab, and a stub of charcoal
tube([(-.02, -.13, top - .002), (.05, -.075, top + .012), (.085, -.05, top + .02)], [.009, .0055, .0045], 'bone', 10, .1)
tube([(-.05, .12, top + .004), (.0, .135, top + .006)], [.008, .007], 'soot', 8, .4)
finish('LampAndOchre')
