# First-person arms for eating and drinking: rig -> minimum-jerk motion -> review renders -> FBX.
# blender -b --python-exit-code 1 --python build_fp_consume.py
import bpy, bmesh, os, math, json, random
from mathutils import Vector as V, Matrix, Quaternion, noise

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "../Humans/Tribes/Temperate_Man_A/Temperate_Man_A.blend")
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
FPS = 60; random.seed(3)
bpy.ops.wm.open_mainfile(filepath=SRC)
sc = bpy.context.scene
rig = bpy.data.objects["SKEL_Man_T1"]
body = bpy.data.objects["SK_Temperate_Man_A_Body"]; attire = bpy.data.objects["SK_Temperate_Man_A_Attire"]
for o in list(sc.objects):
    if o not in (rig, body, attire): bpy.data.objects.remove(o)
# The joint-limit constraints clamp after solving and break the IK; the limits are checked after baking instead.
print("CONSTRAINTS", sorted({c.type for pb in rig.pose.bones for c in pb.constraints}))
for pb in rig.pose.bones:
    for c in list(pb.constraints): pb.constraints.remove(c)
    pb.matrix_basis.identity()

# ---------- keep only the arms ----------
ARMS = ("upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")
for o in (body, attire):
    if o.data.shape_keys: o.shape_key_clear()
    names = [g.name for g in o.vertex_groups]
    bm = bmesh.new(); bm.from_mesh(o.data); dl = bm.verts.layers.deform.active
    drop = [v for v in bm.verts if sum(w for g, w in v[dl].items() if names[g].startswith(ARMS)) < 0.6]
    bmesh.ops.delete(bm, geom=drop, context='VERTS'); bm.to_mesh(o.data); bm.free()

J = {b.name: b.head_local.copy() for b in rig.data.bones}
EYE = V((0, -0.125, 1.665))
def P(right, fwd, up): return EYE + V((-right, -fwd, up))
def D(right, fwd, up): return V((-right, -fwd, up)).normalized()

# the baked skin and attire normal maps lost their paths in the source file
for o in (body, attire):
    for m in o.data.materials:
        for nd in m.node_tree.nodes if m and m.use_nodes else []:
            if nd.type == 'TEX_IMAGE' and (not nd.image or not nd.image.filepath):
                kind = "Skin" if "Skin" in m.name else "Attire" if "Attire" in m.name else None
                if kind:
                    nd.image = bpy.data.images.load(os.path.join(HERE, f"../Humans/Tribes/Temperate_Man_A/textures/T_Temperate_Man_A_{kind}_N.png"))
                    nd.image.colorspace_settings.name = 'Non-Color'
                    print("RELINKED", m.name)

# ---------- extra joints for the food and the water ----------
bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT')
for n in ("prop_food", "prop_water"):
    e = rig.data.edit_bones.new(n); e.head = P(0, .35, -.3); e.tail = e.head + V((0, 0, .05)); e.parent = rig.data.edit_bones["Root"]
bpy.ops.object.mode_set(mode='OBJECT')

def rigid(o, bone):
    o.data.transform(Matrix.Translation(rig.data.bones[bone].head_local))   # modelled at the origin, skinned at its joint
    o.vertex_groups.clear(); g = o.vertex_groups.new(name=bone); g.add(range(len(o.data.vertices)), 1.0, 'REPLACE')
    o.parent = rig; m = o.modifiers.new("arm", 'ARMATURE'); m.object = rig

def material(name, base, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*base, 1); b.inputs["Roughness"].default_value = rough
    return m

# ---------- a torn joint of meat on a rib ----------
def meat_mesh():
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1)
    for v in bm.verts:
        d = v.co.normalized()
        k = 1 + .28 * noise.noise(d * 1.7) + .12 * noise.noise(d * 4.3) + .035 * noise.noise(d * 14)
        k += .05 * abs(noise.noise(V((d.x * 2, d.y * 9, d.z * 9))))          # muscle fibres run along x
        v.co = V((d.x * .075, d.y * .045, d.z * .038)) * k
    n0 = len(bm.verts)
    ret = bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=.0095, radius2=.0085, depth=.26)
    bmesh.ops.rotate(bm, verts=ret["verts"], matrix=Matrix.Rotation(math.pi / 2, 3, 'Y'))
    for sx in (-1, 1):
        k = bmesh.ops.create_icosphere(bm, subdivisions=3, radius=.014)
        bmesh.ops.translate(bm, verts=k["verts"], vec=V((sx * .13, 0, 0)))
    me = bpy.data.meshes.new("FoodMeat"); bm.to_mesh(me); bm.free()
    col = me.color_attributes.new("bone", 'FLOAT_COLOR', 'POINT')
    for i, d in enumerate(col.data): d.color = (1, 1, 1, 1) if i >= n0 else (0, 0, 0, 1)
    for p in me.polygons: p.use_smooth = True
    o = bpy.data.objects.new("FoodMeat", me); sc.collection.objects.link(o); return o

meat = meat_mesh()
bpy.context.view_layer.objects.active = meat; meat.select_set(True)
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=.02); bpy.ops.object.mode_set(mode='OBJECT')
meat.data.uv_layers[0].name = "UVMap"

# procedural source, baked to textures
src = bpy.data.materials.new("M_FP_Meat"); src.use_nodes = True; n, l = src.node_tree.nodes, src.node_tree.links; bsdf = n["Principled BSDF"]
def N(t, **kw):
    x = n.new(t)
    for k, v in kw.items(): setattr(x, k, v)
    return x
tc = N("ShaderNodeTexCoord")
def noise_tex(scale, stretch=(1, 1, 1), detail=8):
    mp = N("ShaderNodeMapping"); mp.inputs["Scale"].default_value = stretch; l.new(tc.outputs["Object"], mp.inputs["Vector"])
    t = N("ShaderNodeTexNoise"); t.inputs["Scale"].default_value = scale; t.inputs["Detail"].default_value = detail
    l.new(mp.outputs[0], t.inputs["Vector"]); return t.outputs["Fac"]
def ramp(fac, stops):
    r = N("ShaderNodeValToRGB"); el = r.color_ramp.elements
    el[0].position, el[0].color = stops[0]; el[1].position, el[1].color = stops[-1]
    for p, c in stops[1:-1]: el.new(p).color = c
    l.new(fac, r.inputs["Fac"]); return r.outputs["Color"]
def mix(f, a, b):
    m = N("ShaderNodeMix", data_type='RGBA'); l.new(f, m.inputs[0])
    l.new(a, m.inputs[6]); l.new(b, m.inputs[7]); return m.outputs[2]
flesh = ramp(noise_tex(38, (.25, 1, 1)), [(.35, (.07, .008, .006, 1)), (.5, (.19, .025, .018, 1)), (.68, (.3, .07, .045, 1))])
fat = ramp(noise_tex(22, (.4, 1, 1)), [(.55, (0, 0, 0, 1)), (.63, (1, 1, 1, 1))])
fatc = ramp(noise_tex(90), [(.3, (.42, .27, .16, 1)), (.7, (.66, .5, .33, 1))])
c = mix(fat, flesh, fatc)
bonec = ramp(noise_tex(60), [(.3, (.4, .31, .19, 1)), (.7, (.62, .54, .39, 1))])
at = N("ShaderNodeAttribute", attribute_name="bone")
c = mix(at.outputs["Fac"], c, bonec)
l.new(c, bsdf.inputs["Base Color"])
rr = ramp(noise_tex(30), [(.3, (.22, .22, .22, 1)), (.7, (.55, .55, .55, 1))]); l.new(rr, bsdf.inputs["Roughness"])
bump = N("ShaderNodeBump"); bump.inputs["Distance"].default_value = .004
l.new(noise_tex(55, (.2, 1, 1)), bump.inputs["Height"]); l.new(bump.outputs[0], bsdf.inputs["Normal"])
meat.data.materials.clear(); meat.data.materials.append(src)

sc.render.engine = 'CYCLES'; sc.cycles.samples = 16
prefs = bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type = 'OPTIX'; prefs.get_devices()
for dv in prefs.devices: dv.use = dv.type != 'CPU'
sc.cycles.device = 'GPU'
baked = {}
for kind, btype, colorspace in (("D", 'DIFFUSE', 'sRGB'), ("N", 'NORMAL', 'Non-Color'), ("R", 'ROUGHNESS', 'Non-Color')):
    img = bpy.data.images.new("T_FP_Meat_" + kind, 1024, 1024, alpha=False); img.colorspace_settings.name = colorspace
    tn = N("ShaderNodeTexImage"); tn.image = img; n.active = tn
    kw = dict(type=btype, margin=8)
    if btype == 'DIFFUSE': kw["pass_filter"] = {'COLOR'}
    if btype == 'NORMAL': kw["normal_g"] = 'NEG_Y'          # DirectX, for Unreal
    bpy.ops.object.bake(**kw)
    img.filepath_raw = os.path.join(OUT, img.name + ".png"); img.file_format = 'PNG'; img.save(); baked[kind] = img
rigid(meat, "prop_food")

# water held in the cup of the two palms: a shallow lens
bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1)
for v in bm.verts:
    v.co = V((v.co.x * .05, v.co.y * .034, v.co.z * (.004 if v.co.z > 0 else .016)))
me = bpy.data.meshes.new("CupWater"); bm.to_mesh(me); bm.free()
for p in me.polygons: p.use_smooth = True
water = bpy.data.objects.new("CupWater", me); sc.collection.objects.link(water)
wm = material("M_FP_Water", (.55, .68, .66), .03)
wm.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = 1.0
wm.node_tree.nodes["Principled BSDF"].inputs["IOR"].default_value = 1.33
me.materials.append(wm); rigid(water, "prop_water")

# ---------- hand frames and IK ----------
def palm_frame(s):
    h, idx, pk, mid = J["hand_" + s], J["index_01_" + s], J["pinky_01_" + s], J["middle_01_" + s]
    f = (mid - h).normalized(); palm = (idx - h).cross(pk - h).normalized()
    side = 1 if h.x > 0 else -1
    if palm.dot(V((-side, 0, -1))) < 0: palm = -palm
    return f, (palm - f * palm.dot(f)).normalized()
def basis(a, b):
    a = a.normalized(); b = (b - a * b.dot(a)).normalized()
    return Matrix((a, b, a.cross(b))).transposed()
def place(name, head, rot):
    """rot: world rotation applied to the bone's rest orientation."""
    pb = rig.pose.bones[name]; rest = pb.bone.matrix_local
    M = (rot @ rest.to_3x3()).to_4x4(); M.translation = head; pb.matrix = M
    bpy.context.view_layer.update()

# human range of motion in degrees (AAOS), kept 2 degrees inside
SUP, WFLEX, WDEV, MCP_ABD = (-78, 78), (-68, 78), (-28, 18), 18
def wrap(x): return (x + 180) % 360 - 180
def limit(x, lo, hi):
    """nearest allowed angle, going the short way round the circle"""
    x = wrap(x)
    return x if lo <= x <= hi else min((lo, hi), key=lambda e: abs(wrap(x - e)))

def arm(s, wrist, finger, palm, swivel):
    """two-bone arm with the elbow swivelled about the shoulder-wrist line; hand limited to human forearm and wrist motion"""
    side = 1 if s == "l" else -1
    a, b, c = J["upperarm_" + s], J["lowerarm_" + s], J["hand_" + s]
    l1, l2 = (b - a).length, (c - b).length
    to = wrist - a; d = min(max(to.length, abs(l1 - l2) + .01), (l1 + l2) * .995); dirn = to.normalized()
    pole = V((side * .35, .25, -.9)); pole = (pole - dirn * pole.dot(dirn)).normalized()
    pole = Matrix.Rotation(math.radians(swivel) * side, 3, dirn) @ pole
    ca = (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d)
    elbow = a + dirn * (l1 * ca) + pole * (l1 * math.sqrt(max(0, 1 - ca * ca)))
    end = a + dirn * d
    hum, fore = (elbow - a).normalized(), (end - elbow).normalized()
    med = hum.cross(fore).normalized() * side                     # palm direction with the thumb up
    up = -hum + fore * hum.dot(fore); up.normalize()             # palm direction fully supinated
    pn = (palm - fore * palm.dot(fore)).normalized()
    sup = limit(math.degrees(math.atan2(pn.dot(up), pn.dot(med))), *SUP); c_, s_ = math.cos(math.radians(sup)), math.sin(math.radians(sup))
    pn, radial = med * c_ + up * s_, up * c_ - med * s_
    f = finger.normalized()
    dev = limit(math.degrees(math.asin(max(-1, min(1, f.dot(radial))))), *WDEV)
    flex = limit(math.degrees(math.atan2(f.dot(pn), f.dot(fore))), *WFLEX)
    cf, sf, cd, sd = (fn(math.radians(x)) for x in (flex, dev) for fn in (math.cos, math.sin))
    f2 = (fore * cf + pn * sf) * cd + radial * sd
    p2 = pn * cf - fore * sf
    # how far the hand ends up from the pose asked for, plus an unnatural-shoulder cost
    miss = f2.angle(f) + p2.angle(palm - f * palm.dot(f))
    fwd = V((0, -1, 0)); fwd = (fwd - hum * fwd.dot(hum)).normalized()
    bent = (fore - hum * fore.dot(hum)).normalized()
    rot = math.degrees(math.atan2(fwd.cross(bent).dot(-hum), fwd.dot(bent))) * side
    cost = miss + 4 * math.radians(max(0, -65 - rot, rot - 85)) + .6 * max(0, (elbow.x - a.x) * side) / l1
    return elbow, end, f2, p2, cost

def best_swivel(s, wrist, finger, palm):
    return min(range(-100, 101, 4), key=lambda w: arm(s, wrist, finger, palm, w)[4] + .002 * abs(w))

def solve(s, wrist, finger, palm, swivel):
    side = 1 if s == "l" else -1
    a, b, c = J["upperarm_" + s], J["lowerarm_" + s], J["hand_" + s]
    elbow, end, finger, palm, _ = arm(s, wrist, finger, palm, swivel)
    rest_n = (b - a).cross(c - b).normalized()
    new_n = (elbow - a).cross(end - elbow).normalized()
    R1 = basis(elbow - a, new_n) @ basis(b - a, rest_n).inverted()
    R2 = basis(end - elbow, new_n) @ basis(c - b, rest_n).inverted()
    f0, p0 = palm_frame(s)
    RH = basis(finger, palm) @ basis(f0, p0).inverted()
    # give the forearm part of the hand's twist so the wrist does not pinch
    axis = (end - elbow).normalized()
    q = (RH @ R2.inverted()).to_quaternion()
    proj = axis * V((q.x, q.y, q.z)).dot(axis)
    tw = Quaternion((q.w, *proj)); tw.normalize()
    ang = tw.angle if tw.angle <= math.pi else tw.angle - 2 * math.pi
    ang *= 1 if tw.axis.dot(axis) >= 0 else -1
    R2t = Matrix.Rotation(ang * .6, 3, axis) @ R2
    place("upperarm_" + s, a, R1); place("lowerarm_" + s, elbow, R2t); place("hand_" + s, end, RH)
    return RH, end

CONVERGE = .35   # share of the knuckle spacing taken out at the tips
def curl(s, base, thumb, close=0.0):
    """flex finger joints about their hinges, degrees"""
    f0, p0 = palm_frame(s)
    for fi, extra in (("index", -6), ("middle", 0), ("ring", 4), ("pinky", 8), ("thumb", 0)):
        for k, scale in ((1, .8), (2, 1.0), (3, .7)):
            n = f"{fi}_0{k}_{s}"; pb = rig.pose.bones[n]; b = pb.bone
            d = (b.tail_local - b.head_local).normalized()
            hinge = d.cross(p0).normalized()
            ang = math.radians((thumb if fi == "thumb" else base + extra) * scale)
            local = b.matrix_local.to_3x3().inverted() @ hinge
            q = Quaternion(local, ang)
            if k == 1 and close > 0:   # draw the fingers together so the cupped hands can hold water
                ref = rig.pose.bones["middle_01_" + s].bone
                dm = (ref.tail_local - ref.head_local).normalized()
                a0 = d - p0 * d.dot(p0); a1 = dm - p0 * dm.dot(p0)
                if fi == "thumb": a1 = a1 * .8 + a0 * .2
                else:   # parallel fingers still leave gaps between the tapered tips: lean them in toward the middle finger
                    am = a1.normalized(); gap = ref.head_local - b.head_local
                    gap -= am * gap.dot(am) + p0 * gap.dot(p0)
                    a1 = am + gap * (CONVERGE / .08)          # .08 m: knuckle to fingertip
                adduct = a0.rotation_difference(a1)
                axis = b.matrix_local.to_3x3().inverted() @ adduct.axis
                q = Quaternion(axis, adduct.angle * close * (.6 if fi == "thumb" else 1.0)) @ q
            if k == 1 and fi != "thumb":   # knuckle side-to-side limit, measured against its own metacarpal
                toR = b.matrix_local.to_3x3(); d1 = (toR @ q.to_matrix() @ toR.inverted()) @ d
                meta = (b.head_local - J["hand_" + s]).normalized()
                n_ = (p0 - meta * p0.dot(meta)).normalized(); lat = meta.cross(n_)
                x = d1.dot(lat); m = math.sin(math.radians(MCP_ABD))
                if abs(x) > m:
                    plane = (d1 - lat * x).normalized()
                    d2_ = plane * math.sqrt(1 - m * m) + lat * math.copysign(m, x)
                    q = (toR.inverted() @ d1.rotation_difference(d2_).to_matrix() @ toR).to_quaternion() @ q
            pb.rotation_mode = 'QUATERNION'; pb.rotation_quaternion = q

# ---------- motion: minimum-jerk between poses (Flash & Hogan, 1985) ----------
def mj(t):
    # real reaches peak early, about 41% through (drinking-task motion capture, J NeuroEng Rehabil), not at 50%
    t = t ** 0.777
    return t * t * t * (10 - 15 * t + 6 * t * t)
def sample(keys, t):
    """keys: [(time, {name: value})]. Returns values with zero velocity and acceleration at each key."""
    if t <= keys[0][0]: return keys[0][1]
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t <= t1:
            k = mj((t - t0) / (t1 - t0))
            out = {}
            for n in a:
                out[n] = a[n].lerp(b[n], k) if isinstance(a[n], V) else a[n] + (b[n] - a[n]) * k
            return out
    return keys[-1][1]

def K(rw, lw, rf, rp, lf, lp, curl_, thumb, food=1.0, water=0.0, close=0.0):
    return dict(rw=P(*rw), lw=P(*lw), rf=D(*rf), rp=D(*rp), lf=D(*lf), lp=D(*lp), curl=curl_, thumb=thumb, food=food, water=water, close=close)

# eating: both hands hold the joint, two bites, chewing between
def eat_pose(x, y, z, tip=0.0, food=1.0):
    # each hand grips one bone end: palm up under the bone, fingers wrapping over it
    z += .05 if z > -.5 else 0
    return K((x + .165, y - .075, z - .02), (x - .165, y - .075, z - .02),
             (-.55, .82, .12 + tip), (-.15, -.25 - tip * .5, .95), (.55, .82, .12 + tip), (.15, -.25 - tip * .5, .95), 62, 34, food)
EAT_REST = eat_pose(.05, .12, -.62)
EAT = [(0.0, EAT_REST), (0.75, eat_pose(0, .36, -.27)), (1.0, eat_pose(0, .36, -.265)),
       (1.6, eat_pose(0, .27, -.165, .3)), (1.85, eat_pose(0, .265, -.165, .3)),
       (2.15, eat_pose(.035, .33, -.22, -.1, .84)),            # the tear: fast, away and to the side
       (2.9, eat_pose(.01, .34, -.29, 0, .84)), (3.3, eat_pose(0, .33, -.28, 0, .84)),
       (3.9, eat_pose(0, .27, -.165, .3, .84)), (4.15, eat_pose(0, .265, -.165, .3, .84)),
       (4.45, eat_pose(-.035, .33, -.22, -.1, .68)), (5.2, eat_pose(0, .34, -.30, 0, .68)),
       (5.9, eat_pose(.05, .12, -.62, 0, .68))]

# drinking: cup the hands, dip, lift, tip to the mouth; twice
def cup(y, z, tilt, water, spread=.061, x=0.0):
    z += .075
    return K((x + spread, y, z), (x - spread, y, z),
             (-.07, .93, tilt), (-.28, -.05 - tilt * .8, .95), (.07, .93, tilt), (.28, -.05 - tilt * .8, .95), 30, 4, 0.0, water, close=1.0)
def open_rest(): return K((.24, .14, -.6), (-.24, .14, -.6), (-.1, .9, -.3), (-.9, 0, .2), (.1, .9, -.3), (.9, 0, .2), 18, 10, 0.0, 0.0, close=.4)
DRINK = [(0.0, open_rest()), (0.8, cup(.36, -.33, -.3, 0)), (1.25, cup(.38, -.43, -.35, 0)),
         (1.65, cup(.37, -.39, 0, 1)), (2.55, cup(.20, -.17, .15, 1)), (3.25, cup(.165, -.135, .65, .05)),
         (3.45, cup(.17, -.14, .6, 0)), (4.15, cup(.37, -.38, -.3, 0)), (4.55, cup(.38, -.43, -.35, 0)),
         (4.95, cup(.37, -.39, 0, 1)), (5.85, cup(.20, -.17, .15, 1)), (6.55, cup(.165, -.135, .65, .05)),
         (6.8, cup(.2, -.17, .4, 0)), (7.6, open_rest())]

for keys in (EAT, DRINK):
    for _, p_ in keys:
        for s_, w, f, pa in (("r", "rw", "rf", "rp"), ("l", "lw", "lf", "lp")):
            p_["sw_" + s_] = float(best_swivel(s_, p_[w], p_[f].normalized(), p_[pa].normalized()))

def pose(p, t, act):
    bpy.context.view_layer.update()
    # physiological tremor and breathing: millimetres, smooth
    j = V((noise.noise(V((t * 1.3, 0, 0))), noise.noise(V((0, t * 1.1, 0))), noise.noise(V((0, 0, t * .9))))) * .004
    out = {}
    for s, w, f, pa in (("r", "rw", "rf", "rp"), ("l", "lw", "lf", "lp")):
        out[s] = solve(s, p[w] + j, p[f].normalized(), p[pa].normalized(), p["sw_" + s])
        curl(s, p["curl"], p["thumb"], p["close"])
    bpy.context.view_layer.update()
    palms = []
    for s in "rl":
        pb = rig.pose.bones
        palms.append(pb["hand_" + s].head * .3 + pb["middle_01_" + s].head * .7)
    mid = (palms[0] + palms[1]) / 2
    RH = out["r"][0]; f0, p0 = palm_frame("r")
    tip = (RH @ f0).z - .1 if act == "eat" else (RH @ f0).z
    for name, pos, scale, rot in (("prop_food", mid + V((0, 0, .026)), p["food"], Matrix.Rotation(-tip * .5, 3, 'X')),
                                  ("prop_water", mid + V((0, -.012, .014)), p["water"], Matrix.Identity(3))):
        pb = rig.pose.bones[name]
        M = (rot @ pb.bone.matrix_local.to_3x3()).to_4x4(); M.translation = pos
        pb.matrix = M; pb.scale = (max(scale, 0.0005),) * 3
    bpy.context.view_layer.update()
    return out

rig.animation_data_create()
def bake(name, keys, act):
    # pass 1: solve every frame with no action bound, so nothing overwrites the pose mid-solve
    rig.animation_data.action = None
    for pb in rig.pose.bones: pb.rotation_mode = 'QUATERNION'; pb.matrix_basis.identity()
    frames = int(round(keys[-1][0] * FPS)) + 1; track = []; poses = []; prev = {}; rom = [0, 0]
    moving = [pb for pb in rig.pose.bones if pb.name.startswith(ARMS) or pb.name.startswith("prop_")]
    for i in range(frames):
        t = i / FPS; p = sample(keys, t); out = pose(p, t, act)
        track.append([list(p["rw"]), list(out["r"][1]), list(rig.pose.bones["hand_r"].head)])
        frame = {}
        for pb in moving:
            q = pb.rotation_quaternion.copy()
            if pb.name in prev: q.make_compatible(prev[pb.name])
            prev[pb.name] = q; frame[pb.name] = (q, pb.location.copy(), pb.scale.copy())
        poses.append(frame)
        for s_ in "rl":
            u, f, h = (rig.pose.bones[n + s_] for n in ("upperarm_", "lowerarm_", "hand_"))
            flex = math.degrees((f.head - u.head).angle(h.head - f.head))
            wristbend = math.degrees((h.head - f.head).angle(rig.pose.bones["middle_01_" + s_].head - h.head))
            rom[0] = max(rom[0], flex); rom[1] = max(rom[1], wristbend)
    # pass 2: key it
    a = bpy.data.actions.new(name); a.use_fake_user = True; rig.animation_data.action = a
    for i, frame in enumerate(poses):
        for n, (q, loc, scl) in frame.items():
            pb = rig.pose.bones[n]; pb.rotation_quaternion = q; pb.keyframe_insert('rotation_quaternion', frame=i + 1)
            if n.startswith("prop_"):
                pb.location = loc; pb.scale = scl
                pb.keyframe_insert('location', frame=i + 1); pb.keyframe_insert('scale', frame=i + 1)
    err = max((V(w) - V(h)).length for _, w, h in track)
    print("IK_CHECK", name, "max wrist error mm", round(err * 1000, 2))
    print("ROM_CHECK", name, "max elbow flexion %.0f deg (limit 145), max wrist bend %.0f deg (limit 75)" % tuple(rom))
    return a, frames, track

def playback_error(a, track):
    rig.animation_data.action = a; rig.animation_data.action_slot = a.slots[0]
    worst = 0
    for i in range(0, len(track), 7):
        sc.frame_set(i + 1); worst = max(worst, (rig.pose.bones["hand_r"].head - V(track[i][2])).length)
    print("PLAYBACK_CHECK", a.name, "max error mm", round(worst * 1000, 2))
acts = {"eat": bake("A_FP_Eat", EAT, "eat"), "drink": bake("A_FP_Drink", DRINK, "drink")}
for v in acts.values(): playback_error(v[0], v[2])
json.dump({k: {"fps": FPS, "frames": v[1], "wrist": v[2]} for k, v in acts.items()}, open(os.path.join(OUT, "tracks.json"), "w"))

# ---------- export ----------
def select(*objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = rig
# the game textures for the meat
meat_game = material("M_FP_Meat_Game", (1, 1, 1), .4)
nt = meat_game.node_tree; b = nt.nodes["Principled BSDF"]
for kind, sock in (("D", "Base Color"), ("R", "Roughness"), ("N", "Normal")):
    t = nt.nodes.new("ShaderNodeTexImage"); t.image = baked[kind]
    if kind == "N":
        sp = nt.nodes.new("ShaderNodeSeparateColor"); cb = nt.nodes.new("ShaderNodeCombineColor"); inv = nt.nodes.new("ShaderNodeMath"); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(t.outputs["Color"], sp.inputs[0]); nt.links.new(sp.outputs[1], inv.inputs[1])
        nt.links.new(sp.outputs[0], cb.inputs[0]); nt.links.new(inv.outputs[0], cb.inputs[1]); nt.links.new(sp.outputs[2], cb.inputs[2])
        nt.links.new(cb.outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], b.inputs[sock])
    else: nt.links.new(t.outputs["Color"], b.inputs[sock])
meat.data.materials.clear(); meat.data.materials.append(meat_game)

FBX = dict(use_selection=True, add_leaf_bones=False, mesh_smooth_type='FACE', use_armature_deform_only=False)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "FPConsume.blend"))
rig.animation_data.action = None
for pb in rig.pose.bones: pb.matrix_basis.identity()
select(rig, body, attire, meat, water)
bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, "SK_FPConsume.fbx"), bake_anim=False, **FBX)
for name, (a, frames, _) in acts.items():
    rig.animation_data.action = a; sc.frame_start, sc.frame_end = 1, frames; sc.render.fps = FPS
    select(rig)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, f"{a.name}.fbx"), bake_anim=True, bake_anim_use_all_actions=False,
                             bake_anim_use_nla_strips=False, bake_anim_simplify_factor=0.0, **FBX)
print("BUILD_DONE", {k: v[1] for k, v in acts.items()})
