# Clip keys, in the player's eye space: (right, forward, up) in metres. Executed by build_fp_rig.py.
def A(item, grip, k, f, free=24, curl=None): return hand(E(*grip) + LIFT[0], d3(*k), d3(*f), curl, item, free)
def low(s, curl=None):   # relaxed arm, out of view
    x = .24 if s == "r" else -.24
    return hand(E(x, .20, -.52), d3(-x, .6, .5), d3(0, .7, -.7), curl or RELAX, None, 0)
def bent(grip, k, f, curl=None, item=None, free=48): return hand(E(*grip) + LIFT[0], d3(*k), d3(*f), curl or RELAX, item, free)

def one(item, idle, attack, heavy, show=None, extraA=None, extraH=None):
    """idle: (grip, knuckle axis, finger direction); attack/heavy: [(time, grip, k, f, ease)]"""
    s = GRIP[item]["s"]; o = "l" if s == "r" else "r"
    show = show or {"prop_" + item}
    def P_(g, k, f): return {s: A(item, g, k, f), o: low(o)}
    clip(item + "_Idle", [(0, P_(*idle), "mj"), (3.2, P_(*idle), "mj")], show, loop=True)
    for tag, keys, ex in (("Attack", attack, extraA), ("Heavy", heavy, extraH)):
        clip(f"{item}_{tag}", [(0, P_(*idle), "mj")] + [(t, P_(g, k, f), e) for t, g, k, f, e in keys[:-1]]
             + [(keys[-1], P_(*idle), "settle")], show, extra=ex)

# ----- spears: two hands, the shaft sliding through the front hand on the lunge -----
def spear(item):
    def P_(g, k, off, f=(-.85, .2, -.5)):
        r = A(item, g, k, f, 84); l = hand(off=off, curl=CURL[item], item=item)
        return {"r": r, "l": l}
    G_ = GRIP[item]; gx = G_["gx"]
    idle = lambda: P_((.22, .27, -.29), (-.22, .965, .14), gx + .25)
    clip(item + "_Idle", [(0, idle(), "mj"), (3.2, idle(), "mj")], {"prop_" + item}, two=item, loop=True)
    clip(item + "_Attack", [(0, idle(), "mj"),
        (.13, P_((.25, .09, -.29), (-.18, .975, .13), gx + .29), "out"),
        (.26, P_((.11, .45, -.10), (-.11, .99, .08), gx + .12), "snap"),
        (.34, P_((.105, .47, -.105), (-.11, .99, .07), gx + .11), "out"),
        (.52, P_((.19, .30, -.27), (-.17, .97, .12), gx + .20), "mj"),
        (.82, idle(), "settle")], {"prop_" + item}, two=item)
    clip(item + "_Heavy", [(0, idle(), "mj"),
        (.36, P_((.27, .06, -.23), (-.20, .975, .07), gx + .30), "out"),
        (.50, P_((.10, .49, -.12), (-.08, .996, .05), gx + .09), "snap"),
        (.66, P_((.095, .50, -.135), (-.08, .996, .02), gx + .08), "out"),
        (.92, P_((.22, .22, -.31), (-.20, .97, .13), gx + .22), "mj"),
        (1.25, idle(), "settle")], {"prop_" + item}, two=item)
for n in ("FlintSpear", "BoneSpear", "FireSpear"): spear(n)

# ----- knife and torch: slash, stab -----
for n, idle in (("FlintKnife", ((.19, .37, -.21), (-.30, .60, .74), (-.45, .85, -.25))),
                ("Torch", ((.24, .38, -.22), (-.10, .28, .95), (-.5, .85, -.2)))):
    one(n, idle,
        [(.14, (.29, .32, -.08), (.30, .35, .89), (-.7, .7, 0), "out"), (.25, (.03, .45, -.20), (-.62, .72, .30), (-.55, .55, -.62), "snap"),
         (.38, (-.08, .36, -.30), (-.80, .55, -.20), (-.3, .5, -.8), "out"), .72],
        [(.30, (.27, .22, -.06), (-.10, .80, .60), (-.8, .4, -.4), "out"), (.44, (.09, .48, -.23), (-.22, .96, .05), (-.9, .2, -.4), "snap"),
         (.56, (.085, .49, -.25), (-.22, .97, -.05), (-.9, .2, -.4), "out"), 1.0])

# ----- axe, chopper, stick: downward chop with recoil -----
for n, idle, heavy_t in (("HandAxe", ((.22, .34, -.24), (-.18, .36, .92), (-.3, .93, -.3)), 1.15),
                         ("Chopper", ((.20, .35, -.23), (-.20, .62, .76), (-.45, .80, -.4)), 1.1),
                         ("Stick", ((.21, .34, -.26), (-.35, .55, .76), (-.5, .82, -.3)), 1.1)):
    one(n, idle,
        [(.22, (.24, .36, -.09), (.12, -.20, .97), (-.3, .95, .2), "out"), (.34, (.07, .47, -.23), (-.32, .93, .18), (-.3, -.1, -.95), "snap"),
         (.41, (.08, .45, -.195), (-.30, .90, .32), (-.3, 0, -.95), "out"), (.55, (.02, .42, -.33), (-.45, .88, -.15), (-.3, -.1, -.95), "mj"), .92],
        [(.42, (.26, .34, -.05), (.20, -.55, .81), (-.3, .85, .45), "out"), (.58, (.05, .49, -.27), (-.36, .93, .02), (-.3, -.1, -.95), "snap"),
         (.66, (.065, .46, -.22), (-.34, .91, .22), (-.3, 0, -.95), "out"), (.86, (-.02, .40, -.37), (-.52, .80, -.30), (-.2, -.2, -.96), "mj"), heavy_t])

# ----- club: two hands -----
def club():
    def P_(g, k): return {"r": A("Club", g, k, (-.8, .6, -.15), 60), "l": hand(item="Club", curl=CURL["Club"])}
    idle = lambda: P_((.18, .24, -.28), (-.42, .50, .76))
    clip("Club_Idle", [(0, idle(), "mj"), (3.2, idle(), "mj")], {"prop_Club"}, two="Club", loop=True)
    for tag, T, up, hit in (("Attack", 1.05, ((.21, .33, -.15), (.25, -.15, .95)), ((.04, .44, -.20), (-.35, .93, .02))),
                            ("Heavy", 1.45, ((.23, .41, -.17), (.30, -.55, .78)), ((.02, .46, -.23), (-.30, .93, -.22)))):
        clip("Club_" + tag, [(0, idle(), "mj"), (T * .30, P_(*up), "out"), (T * .43, P_(*hit), "snap"),
             (T * .50, P_((hit[0][0], hit[0][1] - .02, hit[0][2] + .03), (hit[1][0], hit[1][1], hit[1][2] + .15)), "out"),
             (T, idle(), "settle")], {"prop_Club"}, two="Club")
club()

# ----- thrown: stone and sling leave the hand at the release -----
def gone(name, at): 
    def f(t):
        if at <= t < at + .28: rig.pose.bones["prop_" + name].scale = (.0005,) * 3
    return f
one("Stone", ((.17, .41, -.17), (-.9, .2, .35), (-.2, .9, .35)),
    [(.24, (.27, .35, -.04), (-.6, -.5, .6), (.1, .5, .85), "out"), (.36, (.07, .49, -.03), (-.9, .4, .1), (-.1, .8, .55), "snap"),
     (.55, (-.02, .40, -.30), (-.8, .5, -.3), (-.2, .5, -.8), "out"), .95],
    [(.45, (.28, .31, -.02), (-.4, -.8, .4), (.2, .3, .9), "out"), (.60, (.05, .51, -.04), (-.9, .4, .1), (-.1, .8, .55), "snap"),
     (.85, (-.04, .38, -.34), (-.8, .5, -.3), (-.2, .5, -.8), "out"), 1.3], extraA=gone("Stone", .33), extraH=gone("Stone", .57))
def whirl(turns, t0, rad):
    out = []
    for i in range(turns * 4):
        a = i * math.pi / 2
        out.append((t0 + i * .085, (.18 + rad * math.sin(a), .34 + rad * math.cos(a), -.02), (.3 * math.sin(a), .3 * math.cos(a), .9), (-.6, .8, 0), "lin"))
    return out
one("Sling", ((.21, .37, -.22), (0, .2, .98), (-.6, .8, -.1)),
    whirl(2, .22, .08) + [(1.02, (.08, .50, -.08), (-.2, .9, .4), (-.6, .7, -.4), "snap"), (1.2, (0, .40, -.30), (-.4, .9, -.1), (-.5, .4, -.7), "out"), 1.6],
    whirl(3, .24, .11) + [(1.38, (.07, .51, -.08), (-.2, .9, .4), (-.6, .7, -.4), "snap"), (1.58, (-.02, .40, -.32), (-.4, .9, -.1), (-.5, .4, -.7), "out"), 2.0])

# ----- short jabs -----
for n, idle in (("FlintArrow", ((.19, .34, -.23), (-.28, .86, .42), (-.9, .2, -.3))), ("PoisonArrow", ((.19, .34, -.23), (-.28, .86, .42), (-.9, .2, -.3))),
                ("FireArrow", ((.19, .34, -.23), (-.28, .86, .42), (-.9, .2, -.3))), ("Flint", ((.18, .37, -.20), (-.25, .55, .8), (-.5, .85, -.1))),
                ("Berries", ((.13, .36, -.22), (.95, .1, .1), (-.35, .93, .1)))):
    one(n, idle,
        [(.14, (.22, .22, -.20), idle[1], idle[2], "out"), (.26, (.08, .50, -.18), idle[1], idle[2], "snap"), .65],
        [(.28, (.24, .18, -.17), idle[1], idle[2], "out"), (.42, (.06, .52, -.20), idle[1], idle[2], "snap"), .9])

# ----- self bow: draw and loose -----
BOW_K = (.22, .06, .97); BOW_F = (.9, .42, -.05)
def bow_pose(lg, rg, rcurl, rk=(0, -.1, 1), rf=(-1, .25, 0)):
    return {"l": A("SelfBow", lg, BOW_K, BOW_F), "r": bent(rg, rk, rf, rcurl)}
HOOK = {f: [10, 70, 55] for f in ("index", "middle", "ring")}; HOOK["pinky"] = [50, 80, 60]; HOOK["thumb"] = [20, 25, 20]
bow_idle = bow_pose((-.12, .44, -.20), (.24, .22, -.45), RELAX)
def bow_extra(draw_from, release):
    def f(t):
        pbs = rig.pose.bones
        bpy.context.view_layer.update()
        grip = pbs["prop_SelfBow"].matrix @ pbs["prop_SelfBow"].bone.matrix_local.inverted() @ (GRIP["SelfBow"]["centre"])
        rest_string = pbs["prop_string"].matrix.translation.copy()
        fingers = pbs["index_02_r"].head.lerp(pbs["middle_02_r"].head, .5)
        nocked_ = draw_from <= t < release
        if nocked_:
            m = pbs["prop_string"].matrix.copy(); m.translation = fingers; pbs["prop_string"].matrix = m
        start = fingers if nocked_ else rest_string
        dirn = (grip + V((0, 0, .035)) - start).normalized()
        flight = max(0, t - release)
        origin = start + dirn * (.38 + flight * 45)
        q = V((0, -1, 0)).rotation_difference(dirn)
        pb = pbs["prop_nocked"]
        pb.matrix = Matrix.Translation(origin) @ q.to_matrix().to_4x4() @ Matrix.Translation(-NOCK_AT) @ pb.bone.matrix_local
        pb.scale = (1, 1, 1) if draw_from - .25 <= t < release + .09 else (.0005,) * 3
    return f
bow_show = {"prop_SelfBow", "prop_nocked"}
clip("SelfBow_Idle", [(0, bow_idle, "mj"), (3.2, bow_idle, "mj")], {"prop_SelfBow"}, loop=True)
for tag, hold in (("Attack", .25), ("Heavy", .8)):
    raise_ = bow_pose((-.06, .50, -.08), (.0, .37, -.09), HOOK)
    full = bow_pose((-.05, .51, -.07), (.09, .11, -.07), HOOK)
    rel = .85 + hold
    clip("SelfBow_" + tag, [(0, bow_idle, "mj"), (.40, raise_, "mj"), (.85, full, "mj"), (rel, full, "lin"),
        (rel + .08, bow_pose((-.055, .50, -.09), (.16, .05, -.09), OPEN), "out"), (rel + .35, bow_pose((-.07, .49, -.12), (.18, .07, -.14), RELAX), "mj"),
        (rel + .8, bow_idle, "mj")], bow_show, extra=bow_extra(.40, rel))

# ----- empty hands -----
hands_idle = {"r": low("r"), "l": low("l")}
clip("Hands_Idle", [(0, hands_idle, "mj"), (3.2, hands_idle, "mj")], set(), loop=True)
for tag, T in (("Attack", .7), ("Heavy", .95)):
    fist = lambda g: {"r": bent(g, (-.4, .1, .9), (-.5, .85, 0), FIST), "l": low("l")}
    clip("Hands_" + tag, [(0, hands_idle, "mj"), (T * .28, fist((.24, .24, -.20)), "out"), (T * .45, fist((.06, .52, -.17)), "snap"),
        (T * .6, fist((.08, .46, -.19)), "out"), (T, hands_idle, "mj")], set())

# ----- flint knapping: core braced in the left hand, hammer stone striking it -----
CORE = (-.07, .36, -.25)
def knap(rg, dip=0.0, rk=(-.8, .4, .45), rf=(-.6, .5, -.6)):
    return {"l": bent((CORE[0], CORE[1], CORE[2] - dip), (-.55, .75, .35), (.75, .6, .25), CURL["Flint"]),
            "r": bent(rg, rk, rf, CURL["Stone"], "Stone")}
contact = (CORE[0] + .075, CORE[1] + .0, CORE[2] + .045)
keys = [(0, knap((.14, .33, -.20)), "mj")]
t = .35
for i, amp in enumerate((.8, 1.0, .65, 1.1)):
    shift = (i % 2) * .012
    hit = (contact[0] - shift, contact[1] + shift, contact[2])
    keys += [(t + .24, knap((CORE[0] + .19 * amp, CORE[1] - .03, CORE[2] + .16 * amp)), "out"),
             (t + .36, knap(hit), "snap"),
             (t + .44, knap((hit[0] + .03, hit[1], hit[2] + .03), .018 * amp), "out"),
             (t + .66, knap((contact[0] + .05, contact[1], contact[2] + .03)), "mj")]
    t += .72
keys.append((t + .3, knap((.14, .33, -.20)), "mj"))
clip("Knap", keys, {"prop_core", "prop_Stone"})

# ----- binding: the right hand winds cord round the piece -----
def wind(a, pull=0.0):
    g = (CORE[0] + .085 + pull, CORE[1] + .06 * math.cos(a), CORE[2] + .02 + .065 * math.sin(a))
    return {"l": bent(CORE, (-.55, .75, .35), (.75, .6, .25), CURL["Flint"]), "r": bent(g, (-.7, .5, .5), (-.75, .4, -.5), CURL["Flint"])}
keys = [(0, wind(1.57), "mj")] + [(.3 + i * .14, wind(1.57 + i * math.pi / 2), "lin") for i in range(13)] + [(2.35, wind(1.0, .14), "snap"), (2.8, wind(1.57), "settle")]
def cord_grow(t):
    rig.pose.bones["prop_cord"].scale = (1, 1, 1) if t > .4 else (.0005,) * 3
clip("Bind", keys, {"prop_core", "prop_cord"}, extra=cord_grow)

LIFT[0] = V((0, 0, 0))     # butchery happens on the ground, seen looking down
# ----- butchery: open the belly, peel the hide, lift out the guts -----
def world(bone, at):
    pb = rig.pose.bones[bone]; m = pb.matrix.copy(); m.translation = at; pb.matrix = m
def fist_point(s):
    pbs = rig.pose.bones; return pbs["hand_" + s].head.lerp(pbs["middle_02_" + s].head, .7)
BRACE = lambda dx=0.0: bent((-.14 + dx, .37, -.54), (.5, .8, .1), (.8, -.4, -.45), RELAX)
def knife(g, k=(-.15, .75, -.65), f=(-.5, -.45, -.75)): return A("FlintKnife", g, k, f, 60)
def saw(g): return {"l": BRACE(), "r": knife(g)}
CUTS = [(0, saw((.14, .36, -.40)), "mj"), (.5, saw((.035, .46, -.47)), "mj"), (.75, saw((.03, .46, -.54)), "snap")]
for i in range(6):
    y = .46 - (i + 1) * .032
    CUTS += [(.98 + i * .34, saw((.028, y - .012, -.545)), "mj"), (1.09 + i * .34, saw((.032, y + .008, -.525)), "out")]
CUTS += [(3.4, saw((.14, .30, -.42)), "mj")]
def cut_extra(t):
    g = min(1, max(.02, (t - .75) / 2.2))
    pb = rig.pose.bones["prop_incision"]; pb.scale = (1, max(.02, g), 1) if False else (1, 1, 1)
    # grow from the far end toward the body
    axis = pb.bone.matrix_local.to_3x3().inverted() @ V((0, 1, 0))
    i = max(range(3), key=lambda j: abs(axis[j])); sc_ = [1, 1, 1]; sc_[i] = g; pb.scale = sc_ if t > .7 else (.0005,) * 3
    world("prop_incision", INCISION + V((0, -.17 * (1 - g), 0)))
clip("Butcher_Cut", CUTS, {"prop_FlintKnife", "prop_incision"}, extra=cut_extra)

PINCH = {f: [55, 70, 50] for f in ("index", "middle", "ring", "pinky")}; PINCH["thumb"] = [22, 28, 22]
def skin_pose(lg, rg): return {"l": bent(lg, (.3, .9, .2), (.7, -.2, -.65), PINCH), "r": knife(rg, (-.8, .45, -.35), (-.4, -.3, -.87))}
SKIN = [(0, skin_pose((-.02, .39, -.44), (.20, .38, -.42)), "mj"), (.55, skin_pose((-.01, .40, -.55), (.14, .40, -.46)), "mj")]
t = .55
for i, x in enumerate((-.07, -.13, -.19)):
    lg = (x, .39 - i * .01, -.50 + i * .035)
    SKIN += [(t + .32, skin_pose(lg, (.12 - i * .02, .43, -.50)), "snap"), (t + .52, skin_pose(lg, (x + .13, .42, -.54)), "mj"),
             (t + .70, skin_pose(lg, (x + .15, .35, -.53)), "out")]
    t += .72
SKIN += [(3.3, skin_pose((-.23, .34, -.45), (.18, .34, -.44)), "mj")]
def skin_extra(t):
    held = E(-.01, .40, -.56)
    world("prop_hidepull", fist_point("l") if t > .55 else held)
    world("prop_incision", INCISION)
clip("Butcher_Skin", SKIN, {"prop_FlintKnife", "prop_hide", "prop_hidepull", "prop_incision"}, extra=skin_extra)

def cup2(y, z, x=0.0, spread=.085):
    return {"r": bent((x + spread, y, z), (.55, .6, -.55), (-.85, .45, -.2), PINCH), "l": bent((x - spread, y, z), (-.55, .6, -.55), (.85, .45, -.2), PINCH)}
GUT = [(0, cup2(.34, -.40, spread=.16), "mj"), (.6, cup2(.40, -.56), "mj"), (1.0, cup2(.42, -.61, spread=.07), "out"),
       (1.35, cup2(.41, -.59, spread=.065), "mj"), (2.1, cup2(.38, -.42, spread=.075), "out"), (2.45, cup2(.37, -.40, spread=.075), "settle"),
       (3.1, cup2(.34, -.46, .16, .075), "mj"), (3.4, cup2(.34, -.50, .20, .12), "snap"), (4.0, cup2(.34, -.40, spread=.16), "mj")]
def gut_extra(t):
    mid = (fist_point("r") + fist_point("l")) / 2 + V((0, 0, .01))
    rest = E(0, .40, -.64)
    if t < 1.2: at = rest
    elif t < 3.3: at = rest.lerp(mid, min(1, (t - 1.2) / .25))
    else:
        fall = t - 3.3; at = E(.24, .36, -.52) + V((0, 0, -4.9 * fall * fall))
    world("prop_guts", at)
    if t > 3.65: rig.pose.bones["prop_guts"].scale = (.0005,) * 3
    world("prop_hidepull", E(-.23, .34, -.45)); world("prop_incision", INCISION)
clip("Butcher_Gut", GUT, {"prop_guts", "prop_hide", "prop_hidepull", "prop_incision"}, extra=gut_extra)

REVIEW = [(f"{n}_Idle", 0) for n in ITEMS] + [("Hands_Idle", 0),
    ("FlintSpear_Attack", .3), ("FlintSpear_Heavy", .36), ("FlintKnife_Attack", .25), ("HandAxe_Attack", .22), ("HandAxe_Attack", .34),
    ("Chopper_Attack", .34), ("Club_Heavy", .45), ("Club_Heavy", .62), ("SelfBow_Attack", .9), ("Stone_Attack", .24), ("Hands_Attack", .32),
    ("Knap", .59), ("Knap", .71), ("Bind", 1.2), ("Butcher_Cut", 1.8), ("Butcher_Skin", 1.9), ("Butcher_Gut", 2.3)]
