"""Rig and animate the static animal meshes of the source pack, export one FBX per species.
Run: blender -b -P rig_creatures.py [-- Species ...]
Animals face +X, +Y is their left, units are metres until export."""
import sys, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from creature_common import *
from mathutils import Vector, Matrix, Quaternion
OUT = os.path.join(HERE, 'FBX'); os.makedirs(OUT, exist_ok=True)
FPS = 30

# Landmarks read from orthographic side views, (x, z). Legs: hip, knee, ankle, toe.
def L(*p): return list(p)
R = {
 'Boar': dict(scale=.9, spine=L((-.62,.75),(-.2,.77),(.18,.77),(.42,.75),(.6,.7),(.92,.48)), tail=L((-.74,.85),(-.81,.7),(-.81,.5)),
   FR=L((.12,.62),(.1,.42),(.1,.17),(.2,.02)), FL=L((.1,.62),(.04,.42),(.05,.15),(.14,.02)),
   BR=L((-.62,.66),(-.6,.43),(-.66,.24),(-.52,.02)), BL=L((-.62,.66),(-.72,.42),(-.86,.18),(-.8,.02))),
 'Deer': dict(scale=.9, spine=L((-.95,1.28),(-.45,1.25),(.05,1.25),(.4,1.22),(.8,1.32),(1.12,1.07)), tail=L((-1.12,1.34),(-1.19,1.18),(-1.2,.99)),
   FR=L((.05,1.05),(-.07,.78),(-.04,.36),(.08,.03)), FL=L((.05,1.05),(-.07,.78),(-.05,.36),(.07,.03)),
   BR=L((-.9,1.18),(-.95,.85),(-1.13,.55),(-.99,.03)), BL=L((-.9,1.18),(-.94,.85),(-1.12,.55),(-.99,.03))),
 'Wolf': dict(scale=.75, spine=L((-.6,.92),(-.2,.9),(.18,.9),(.45,.98),(.7,1.12),(.95,1.0)), tail=L((-.72,1.0),(-.82,.68),(-.82,.36)),
   FR=L((.22,.8),(.17,.55),(.2,.2),(.32,.03)), FL=L((.2,.8),(.13,.55),(.17,.2),(.28,.03)),
   BR=L((-.6,.85),(-.55,.55),(-.7,.3),(-.5,.03)), BL=L((-.62,.85),(-.7,.55),(-.93,.28),(-.82,.03))),
 'Ibex': dict(scale=.85, spine=L((-.55,.97),(-.25,.93),(.1,.93),(.3,1.02),(.52,1.15),(.74,1.0)), tail=L((-.72,1.04),(-.77,.97),(-.79,.9)),
   FR=L((.02,.72),(.09,.48),(.21,.16),(.31,.02)), FL=L((.02,.72),(.13,.52),(.3,.33),(.46,.03)),
   BR=L((-.55,.88),(-.71,.45),(-.63,.15),(-.52,.02)), BL=L((-.55,.88),(-.70,.47),(-.64,.15),(-.55,.02)), neutral=(.08,-.6)),
 'Bear': dict(scale=.95, spine=L((-1.0,1.35),(-.4,1.35),(.15,1.35),(.55,1.45),(.95,1.48),(1.45,1.2)), tail=L((-1.3,1.3),(-1.38,1.22),(-1.4,1.12)),
   FR=L((.15,1.1),(.1,.7),(.1,.2),(.38,.04)), FL=L((.12,1.1),(.1,.7),(.2,.2),(.45,.04)),
   BR=L((-.9,1.15),(-.78,.7),(-.85,.2),(-.5,.04)), BL=L((-.9,1.15),(-.98,.65),(-1.2,.18),(-.95,.04))),
 'Hare': dict(scale=.75, hop=True, spine=L((-.1,.13),(-.05,.22),(.03,.31),(.08,.4),(.1,.47),(.19,.43)), tail=L((-.14,.06),(-.17,.04),(-.19,.07)),
   FR=L((.08,.24),(.05,.15),(.06,.05),(.11,.015)), FL=L((.08,.24),(.05,.15),(.06,.05),(.11,.015)),
   BR=L((-.08,.14),(.01,.12),(-.08,.03),(.06,.015)), BL=L((-.08,.14),(.01,.12),(-.08,.03),(.06,.015))),
 'Hyena': dict(scale=.9, spine=L((-.55,.68),(-.15,.72),(.2,.75),(.38,.82),(.62,.88),(.83,.72)), tail=L((-.66,.68),(-.8,.7),(-.9,.78)),
   FR=L((.22,.55),(.15,.43),(.36,.15),(.46,.02)), FL=L((.3,.55),(.3,.4),(.48,.15),(.6,.02)),
   BR=L((-.5,.62),(-.44,.43),(-.73,.23),(-.62,.02)), BL=L((-.45,.62),(-.27,.41),(-.6,.21),(-.43,.02)), neutral=(.27,-.55)),
 'Lioness': dict(scale=1.05, spine=L((-.45,.75),(0,.72),(.45,.72),(.68,.78),(.9,.85),(1.15,.7)), tail=L((-.6,.76),(-.95,.57),(-1.15,.72)),
   FR=L((.55,.62),(.52,.4),(.84,.12),(1.02,.03)), FL=L((.55,.62),(.42,.38),(.66,.14),(.84,.03)),
   BR=L((-.42,.68),(-.38,.45),(-.6,.25),(-.4,.02)), BL=L((-.38,.68),(-.2,.45),(-.42,.25),(-.23,.02)), neutral=(.55,-.42)),
 'Goose': dict(scale=1.0, biped=True, spine=L((-.1,.27),(0,.28),(.12,.3),(.19,.4),(.2,.55),(.36,.56)), tail=L((-.2,.28),(-.3,.27),(-.37,.27)),
   BR=L((-.02,.2),(-.045,.12),(-.04,.04),(.08,.008)), BL=L((0,.2),(0,.12),(.04,.045),(.16,.008))),
 'Porcupine': dict(scale=1.0, quills=True, spine=L((-.25,.27),(-.08,.28),(.1,.3),(.19,.36),(.28,.43),(.44,.4)), tail=L((-.33,.27),(-.38,.2),(-.36,.11)),
   FR=L((.13,.27),(.13,.15),(.14,.05),(.24,.01)), FL=L((.13,.27),(.15,.15),(.2,.04),(.27,.01)),
   BR=L((-.22,.24),(-.17,.13),(-.3,.08),(-.19,.01)), BL=L((-.25,.24),(-.32,.15),(-.44,.07),(-.37,.01))),
 'Crocodile': dict(scale=.9, sprawl=True, spine=L((.1,.3),(.55,.42),(1.0,.45),(1.35,.5),(1.65,.65),(2.15,.85)), tail=L((-.3,.25),(-.9,.18),(-1.5,.15),(-2.15,.08)),
   FR=L((1.05,.4),(1.0,.2),(.95,.08),(1.1,.02)), FL=L((1.15,.4),(1.2,.22),(1.3,.08),(1.42,.03)),
   BR=L((.15,.35),(.25,.2),(.15,.08),(.3,.04)), BL=L((.05,.35),(.05,.2),(-.05,.08),(.1,.04))),
}

R['Sabertooth'] = dict(R['Lioness'], scale=1.22)

def seg_dist(P, a, b):
    ab = b - a; t = np.clip((P - a) @ ab / max(ab @ ab, 1e-9), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)

def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)

def joint_y(co, x, z, side, r, fallback):
    m = ((co[:,0]-x)**2 + (co[:,2]-z)**2 < r*r) & (co[:,1]*side > 0.0)
    return float(np.median(co[m,1])) if m.sum() > 3 else side * fallback

def add_cone(verts, faces, base, direction, length, radius, sides=5):
    d = Vector(direction).normalized(); u = d.orthogonal().normalized(); v = d.cross(u); n = len(verts)
    for i in range(sides):
        a = 2*math.pi*i/sides
        verts.append(Vector(base) + (u*math.cos(a) + v*math.sin(a))*radius)
    verts.append(Vector(base) + d*length)
    for i in range(sides): faces.append((n+i, n+(i+1)%sides, n+sides))

def flat_material(name, colour, rough):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*colour, 1); b.inputs['Roughness'].default_value = rough
    return m

def attach_parts(o, verts, faces, mat, bone_name, weights_out):
    """Join extra horn-like geometry and remember which bone it rides on."""
    me = bpy.data.meshes.new('part'); me.from_pydata(verts, [], faces); me.update()
    me.materials.append(mat); uv = me.uv_layers.new(name=o.data.uv_layers[0].name if o.data.uv_layers else 'UVMap')
    for p in me.polygons:
        for i, li in enumerate(p.loop_indices): uv.data[li].uv = ((p.index % 64)/64 + (i==1)/128, (p.index//64)/64 + (i==2)/64)
    part = bpy.data.objects.new('part', me); bpy.context.scene.collection.objects.link(part)
    start = len(o.data.vertices)
    bpy.ops.object.select_all(action='DESELECT'); part.select_set(True); o.select_set(True)
    bpy.context.view_layer.objects.active = o; bpy.ops.object.join()
    weights_out.append((start, len(o.data.vertices), bone_name))

def straighten(o):
    """Posed source meshes bend sideways. Shear the body so each left/right leg pair straddles y = 0."""
    co = np.array([v.co[:] for v in o.data.vertices]); low = co[:,2] < co[:,2].max()*.28
    par = list(range(len(co)))
    def find(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    for e in o.data.edges:
        a, b = e.vertices
        if low[a] and low[b]: par[find(a)] = find(b)
    comps = {}
    for i in np.nonzero(low)[0]: comps.setdefault(find(i), []).append(i)
    big = sorted(comps.values(), key=len, reverse=True)[:4]
    if len(big) < 4 or len(big[3]) < 150: return
    cen = sorted((np.median(co[c,0]), np.median(co[c,1])) for c in big)
    xr, yr = (cen[0][0]+cen[1][0])/2, (cen[0][1]+cen[1][1])/2
    xf, yf = (cen[2][0]+cen[3][0])/2, (cen[2][1]+cen[3][1])/2
    t = np.clip((co[:,0]-xr)/(xf-xr), 0, 1); shift = yr + (yf-yr)*t*t*(3-2*t)
    for v, d in zip(o.data.vertices, shift): v.co.y -= float(d)
    o.data.update()

def build(key):
    cfg = R[key]; src = key
    o = load(src)
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.remove_doubles(threshold=1e-5); bpy.ops.object.mode_set(mode='OBJECT')
    straighten(o)
    co = np.array([v.co[:] for v in o.data.vertices])
    H = co[:,2].max(); S = max(H, .3)
    legs = [n for n in ('FR','FL','BR','BL') if n in cfg]
    half_w = float(np.percentile(np.abs(co[(co[:,2] > H*.35) & (co[:,2] < H*.7), 1]), 95)) if len(co) else .2
    J = {}
    for n in legs:
        side = -1 if n[1] == 'R' else 1
        pts = cfg[n]
        foot_y = joint_y(co, *pts[2], side, S*.09, half_w*.55)
        ys = [foot_y*.8, joint_y(co, *pts[1], side, S*.09, abs(foot_y))*.85, foot_y, joint_y(co, *pts[3], side, S*.07, abs(foot_y))]
        if abs(ys[1]) > half_w: ys[1] = side*half_w*.8
        J[n] = [np.array((p[0], y, p[1])) for p, y in zip(pts, ys)]
    spine = [np.array((p[0], 0, p[1])) for p in cfg['spine']]
    tail = [spine[0]] + [np.array((p[0], 0, p[1])) for p in cfg['tail']]

    # ---- bones: (name, head, tail, parent)
    B = [('root', np.zeros(3), np.array((0, 0, S*.2)), None),
         ('pelvis', spine[0], spine[1], 'root'), ('spine', spine[1], spine[2], 'pelvis'), ('chest', spine[2], spine[3], 'spine'),
         ('neck', spine[3], spine[4], 'chest'), ('head', spine[4], spine[5], 'neck')]
    for i in range(len(tail)-1): B.append((f'tail{i}', tail[i], tail[i+1], 'pelvis' if i == 0 else f'tail{i-1}'))
    for n in legs:
        par = 'chest' if n[0] == 'F' else 'pelvis'
        for i, part in enumerate(('upper', 'lower', 'foot')):
            B.append((f'{n}_{part}', J[n][i], J[n][i+1], par if i == 0 else f'{n}_{("upper","lower")[i-1]}'))

    # ---- skin weights
    P = np.array([v.co[:] for v in o.data.vertices]); N = len(P)
    names = [b[0] for b in B]; idx = {n: i for i, n in enumerate(names)}
    W = np.zeros((N, len(B)))
    trunk = [n for n in names if n in ('pelvis','spine','chest','neck','head') or n.startswith('tail')]
    D = np.stack([seg_dist(P, B[idx[n]][1], B[idx[n]][2]) for n in trunk], 1)
    T = 1.0/(D + S*.02)**6; T /= T.sum(1, keepdims=True)
    for k, n in enumerate(trunk): W[:, idx[n]] = T[:, k]
    # head end: anything beyond the head joint along the neck direction belongs to the head (ears, horns, jaw)
    hdir = spine[4] - spine[3]; hdir = hdir/np.linalg.norm(hdir)
    hm = smooth(-S*.06, S*.04, (P - spine[4]) @ hdir) * (np.linalg.norm(P - spine[4], axis=1) < S*.55)
    W *= (1-hm)[:,None]; W[:, idx['head']] += hm
    legD = np.stack([np.min([seg_dist(P, J[n][i], J[n][i+1]) for i in range(3)], 0) for n in legs], 1)
    nearest = legD.argmin(1)
    radius = S*(.17 if not cfg.get('biped') else .12)
    for k, n in enumerate(legs):
        pts = J[n]; side = -1 if n[1] == 'R' else 1
        hipz, kneez = pts[0][2], pts[1][2]
        alpha = smooth(hipz + (hipz-kneez)*.1, kneez + (hipz-kneez)*.15, P[:,2])   # 0 at the hip, 1 at the knee
        alpha *= smooth(radius*1.35, radius*.75, legD[:,k])
        alpha *= (nearest == k) * smooth(-S*.03, S*.02, P[:,1]*side)
        low = (P[:,2] < pts[2][2]*1.15) & (nearest == k) & (legD[:,k] < radius*2) & (P[:,1]*side > -S*.02)
        alpha = np.where(low, 1.0, alpha)
        segD = np.stack([seg_dist(P, pts[i], pts[i+1]) for i in range(3)], 1)
        G = 1.0/(segD + S*.008)**6; G /= G.sum(1, keepdims=True)
        W *= (1-alpha)[:,None]
        for i, part in enumerate(('upper','lower','foot')): W[:, idx[f'{n}_{part}']] += alpha*G[:,i]
    E = np.array([e.vertices[:] for e in o.data.edges])
    deg = np.zeros(N); np.add.at(deg, E[:,0], 1); np.add.at(deg, E[:,1], 1); deg = np.maximum(deg, 1)[:,None]
    for _ in range(8):
        A = np.zeros_like(W); np.add.at(A, E[:,0], W[E[:,1]]); np.add.at(A, E[:,1], W[E[:,0]])
        W = .5*W + .5*A/deg
    # antlers and horns are rigid on the head
    horn = [i for i, m in enumerate(o.data.materials) if m and 'antl' in m.name.lower()]
    if horn:
        hv = {v for p in o.data.polygons if p.material_index in horn for v in p.vertices}
        for v in hv: W[v] = 0; W[v, idx['head']] = 1

    extra = []
    if cfg.get('quills'):
        rng = np.random.default_rng(7); verts, faces = [], []
        polys = [p for p in o.data.polygons if p.center.z > .2 and p.normal.z > .15 and -.36 < p.center.x < .08]
        for p in rng.choice(len(polys), min(900, len(polys)*2), replace=True):
            f = polys[p]; a, b2, c = [o.data.vertices[i].co for i in f.vertices[:3]]
            u, v = rng.random(2)
            if u+v > 1: u, v = 1-u, 1-v
            base = a + (b2-a)*u + (c-a)*v
            d = f.normal*.55 + Vector((-.9, rng.uniform(-.25,.25), rng.uniform(0,.3)))
            add_cone(verts, faces, base - f.normal*.006, d, rng.uniform(.09,.19), .0026, 4)
        half = len(faces)//2
        attach_parts(o, verts, faces, flat_material('M_Quill', (.045,.032,.02), .45), 'spine', extra)
    if key == 'Sabertooth':
        near = np.linalg.norm(P[:, [0, 2]] - np.array((1.06, .66)), axis=1) < .07
        cy = float(np.median(P[near, 1])); hy = float(np.percentile(np.abs(P[near, 1]-cy), 80))
        verts, faces = [], []
        for side in (-1, 1):
            # a sabre in three tapering, curving segments, rooted inside the upper lip
            pts = [np.array((1.065, cy+side*hy*.55, .675)), np.array((1.085, cy+side*hy*.62, .625)),
                   np.array((1.088, cy+side*hy*.62, .575)), np.array((1.072, cy+side*hy*.6, .53))]
            rad = [.016, .013, .0085, .001]; ring0 = len(verts); n = 8
            for p3, r in zip(pts, rad):
                for i in range(n):
                    ang = 2*math.pi*i/n
                    verts.append(Vector((p3[0]+math.cos(ang)*r, p3[1]+math.sin(ang)*r*.6, p3[2])))
            for seg in range(3):
                for i in range(n):
                    a0 = ring0+seg*n+i; a1 = ring0+seg*n+(i+1)%n
                    faces.append((a0, a0+n, a1+n, a1))
        attach_parts(o, verts, faces, flat_material('M_Ivory', (.62,.53,.36), .35), 'head', extra)
    # ---- armature (authored at species scale, exported in centimetres)
    s = cfg['scale']*100.0
    o.data.transform(Matrix.Scale(s, 4))
    arm = bpy.data.armatures.new('Armature'); a = bpy.data.objects.new('Armature', arm); bpy.context.scene.collection.objects.link(a)
    bpy.context.scene.unit_settings.scale_length = 0.01
    bpy.ops.object.select_all(action='DESELECT'); a.select_set(True); bpy.context.view_layer.objects.active = a
    bpy.ops.object.mode_set(mode='EDIT')
    for n, h, t, p in B:
        e = arm.edit_bones.new(n); e.head = Vector(h*s); e.tail = Vector(t*s)
        if p: e.parent = arm.edit_bones[p]
    bpy.ops.object.mode_set(mode='OBJECT')
    keep = np.argsort(W, 1)[:, :-5:-1]
    groups = {n: o.vertex_groups.new(name=n) for n in names}
    for v in range(N):
        tot = W[v, keep[v]].sum()
        for j in keep[v]:
            if W[v, j] > 1e-3: groups[names[j]].add([v], float(W[v, j]/tot), 'REPLACE')
    for start, end, bone in extra:
        ids = list(range(start, end))
        for g in o.vertex_groups: g.remove(ids)
        if bone == 'head':
            groups['head'].add(ids, 1.0, 'REPLACE'); continue
        # quills follow the back: front half rides the spine, rear half the pelvis
        xs = [o.data.vertices[i].co.x for i in ids]; cut = spine[1][0]*s
        groups['spine'].add([i for i, x in zip(ids, xs) if x > cut], 1.0, 'REPLACE')
        groups['pelvis'].add([i for i, x in zip(ids, xs) if x <= cut], 1.0, 'REPLACE')
    o.parent = a; mod = o.modifiers.new('Armature', 'ARMATURE'); mod.object = a
    o.name = f'SK_{key}'
    # resting height comes from the trunk alone: antlers, horns and legs would hold the body off the ground
    trunk = (co[:,0] > spine[0][0]) & (co[:,0] < spine[2][0]) & (co[:,2] < 1.15*max(p[1] for p in cfg['spine'][:4]))
    belly = co[trunk & (np.abs(co[:,1]) < .08*H), 2]
    animate(key, cfg, a, B, {n: [p*s for p in J[n]] for n in legs}, [p*s for p in spine], s, half_w*s, H*s, float(-np.percentile(co[trunk & (co[:,2] > H*.35), 1], 2))*s, float(np.percentile(belly, 2))*s)
    meta = META[key]
    bpy.ops.object.select_all(action='DESELECT'); a.select_set(True); o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=f'{OUT}/SK_{key}.fbx', use_selection=True, object_types={'ARMATURE','MESH'},
        add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=True, bake_anim_use_nla_strips=False,
        bake_anim_simplify_factor=0.0, mesh_smooth_type='FACE', path_mode='STRIP')
    bpy.ops.wm.save_as_mainfile(filepath=f'/tmp/sap/{key}.blend')
    print('OUT built', key, N, meta)

META = {}
def ik2(hip, knee, ankle, target):
    """Sagittal (x,z) two-bone IK. Returns world pitch deltas about +Y for thigh and shin."""
    h, k, an = [np.array((p[0], p[2])) for p in (hip, knee, ankle)]
    l1, l2 = np.linalg.norm(k-h), np.linalg.norm(an-k)
    d = target - h; dist = np.clip(np.linalg.norm(d), abs(l1-l2)*1.02+1e-4, (l1+l2)*.999)
    base = math.atan2(d[1], d[0])
    bend = np.sign((k-h)[0]*(an-h)[1] - (k-h)[1]*(an-h)[0]) or 1.0
    a1 = math.acos(np.clip((l1*l1+dist*dist-l2*l2)/(2*l1*dist), -1, 1))
    ang1 = base - bend*a1
    kn = h + l1*np.array((math.cos(ang1), math.sin(ang1)))
    tg = h + dist*np.array((math.cos(base), math.sin(base)))
    ang2 = math.atan2(tg[1]-kn[1], tg[0]-kn[0])
    r1 = ang1 - math.atan2((k-h)[1], (k-h)[0]); r2 = ang2 - math.atan2((an-k)[1], (an-k)[0])
    wrap = lambda v: (v + math.pi) % (2*math.pi) - math.pi
    # rotation about +Y turns x towards -z, so the pitch is the negated planar angle
    return -wrap(r1), -wrap(r2)

def animate(key, cfg, a, B, J, spine, s, half_w, H, flank, belly):
    bones = a.pose.bones; rest = {b.name: a.data.bones[b.name].matrix_local.to_3x3() for b in bones}
    for b in bones: b.rotation_mode = 'QUATERNION'
    X, Y, Z = Vector((1,0,0)), Vector((0,1,0)), Vector((0,0,1))
    legs = list(J)
    biped, sprawl, hop = cfg.get('biped'), cfg.get('sprawl'), cfg.get('hop')
    ankle_x = {}
    for n in legs:
        pair = [J[m][2][0] for m in legs if m[0] == n[0]]
        ankle_x[n] = sum(pair)/len(pair)
        if 'neutral' in cfg: ankle_x[n] = cfg['neutral'][0 if n[0] == 'F' else 1]*s
        if hop or sprawl: ankle_x[n] = J[n][2][0]
    neutral = {n: np.array((ankle_x[n], J[n][2][2] - J[n][3][2] + .012*H)) for n in legs}
    if sprawl or hop: neutral = {n: np.array((J[n][2][0], J[n][2][2])) for n in legs}
    leg_len = float(np.mean([np.linalg.norm(J[n][1]-J[n][0]) + np.linalg.norm(J[n][2]-J[n][1]) for n in legs]))
    neck_reach = spine[3]

    def write(frame, rot, root_t=Vector((0,0,0))):
        for b in bones:
            q = Quaternion()
            for axis, ang in rot.get(b.name, []):
                q = Quaternion(rest[b.name].inverted() @ axis, ang) @ q
            b.rotation_quaternion = q; b.keyframe_insert('rotation_quaternion', frame=frame)
        rb = bones['root']; rb.location = rest['root'].inverted() @ root_t; rb.keyframe_insert('location', frame=frame)

    def add(rot, bone, axis, ang):
        if bone in bones: rot.setdefault(bone, []).append((axis, ang))

    def legs_pose(rot, targets, body_dz, pelvis_pitch=0.0):
        for n in legs:
            hip = J[n][0].copy()
            tg = targets[n] - np.array((0.0, body_dz))
            u, l = ik2(J[n][0], J[n][1], J[n][2], tg)
            par = sum(ang for ax, ang in rot.get('pelvis', []) if ax == Y)
            if n[0] == 'F': par += sum(ang for bn in ('spine','chest') for ax, ang in rot.get(bn, []) if ax == Y)
            add(rot, f'{n}_upper', Y, u - par)
            add(rot, f'{n}_lower', Y, l - u)
            add(rot, f'{n}_foot', Y, -l)

    def idle_base(t):
        rot = {}; br = math.sin(t*2*math.pi*2)
        add(rot, 'chest', Y, .012*br); add(rot, 'spine', Y, -.006*br)
        add(rot, 'neck', Z, .22*math.sin(t*2*math.pi)); add(rot, 'head', Z, .2*math.sin(t*2*math.pi + .7))
        add(rot, 'neck', Y, .05*math.sin(t*4*math.pi + 1.0))
        for i in range(4): add(rot, f'tail{i}', Z, (.1+.05*i)*math.sin(t*2*math.pi*3 - i*.8))
        return rot, br

    def clip(name, frames, fn):
        act = bpy.data.actions.new(name); act.use_fake_user = True
        a.animation_data_create(); a.animation_data.action = act
        for f in range(frames+1):
            rot, root = fn(f/frames)
            write(f+1, rot, root)

    def idle(t):
        rot, br = idle_base(t); dz = .0025*H*br
        legs_pose(rot, neutral, dz); return rot, Vector((0,0,dz))

    # head-down angle that brings the muzzle close to the ground
    nose = spine[5]; pivot = spine[3]; v = nose - pivot
    want = max(-.98, min(.98, (H*.13 - pivot[2]) / max(np.linalg.norm(v), 1e-3)))
    graze_ang = max(0.0, math.asin(max(-1, min(1, v[2]/np.linalg.norm(v)))) - math.asin(want))
    graze_ang = min(graze_ang, 1.75)

    def graze(t):
        rot = {}; env = float(smooth(0, .2, np.array(t)) * smooth(1, .8, np.array(t)))
        chew = math.sin(t*2*math.pi*9)
        add(rot, 'neck', Y, env*graze_ang*.72 + .03*env*chew); add(rot, 'head', Y, env*graze_ang*.28 + .05*env*chew)
        add(rot, 'neck', Z, .18*env*math.sin(t*2*math.pi*2)); add(rot, 'chest', Y, env*.12)
        for i in range(4): add(rot, f'tail{i}', Z, .14*math.sin(t*2*math.pi*4 - i*.8))
        dz = -env*.035*leg_len
        legs_pose(rot, neutral, dz); return rot, Vector((0,0,dz))

    def gait(stride, lift, phases, duty, bob, pitch, flex, nod):
        def fn(t):
            rot = {}
            dz = -.03*leg_len + bob*leg_len*math.sin(t*4*math.pi + .6)
            p = pitch*math.sin(t*2*math.pi)
            add(rot, 'pelvis', Y, p)
            add(rot, 'spine', Y, flex*math.sin(t*2*math.pi + 1.6)); add(rot, 'chest', Y, -p*.5)
            add(rot, 'neck', Y, nod*math.sin(t*4*math.pi) - p*.5); add(rot, 'head', Y, -nod*.6*math.sin(t*4*math.pi))
            for i in range(4): add(rot, f'tail{i}', Z, .12*math.sin(t*2*math.pi - i*.9))
            targets = {}
            for n in legs:
                u = (t + phases[n]) % 1.0
                if u < duty:
                    k = u/duty; dx = stride*(.5 - k); dzf = 0.0
                else:
                    k = (u-duty)/(1-duty); e = k*k*(3-2*k); dx = stride*(e - .5); dzf = lift*math.sin(math.pi*k)
                targets[n] = neutral[n] + np.array((dx, dzf))
                add(rot, f'{n}_foot', Y, .55*math.sin(math.pi*(u-duty)/(1-duty)) if u >= duty else 0.0)
            legs_pose(rot, targets, dz)
            return rot, Vector((0,0,dz))
        return fn

    def sprawl_gait(swing, lift):
        def fn(t):
            rot = {}; w = math.sin(t*2*math.pi)
            add(rot, 'pelvis', Z, .07*w); add(rot, 'spine', Z, -.09*w); add(rot, 'chest', Z, -.05*w); add(rot, 'neck', Z, .05*w); add(rot, 'head', Z, .04*w)
            for i in range(4): add(rot, f'tail{i}', Z, .2*math.sin(t*2*math.pi - 1.1*(i+1)))
            for n, ph in (('FL',0),('BR',0),('FR',.5),('BL',.5)):
                u = (t+ph) % 1.0; side = -1 if n[1] == 'R' else 1
                k = math.cos(u*2*math.pi)
                add(rot, f'{n}_upper', Z, side*swing*k)
                add(rot, f'{n}_upper', X, side*lift*max(0.0, math.sin(u*2*math.pi)))
            return rot, Vector((0,0,0))
        return fn

    def hop_gait(height, stride_pitch):
        def fn(t):
            rot = {}; air = math.sin(math.pi*min(t/.7, 1.0))
            p = stride_pitch*math.sin(t*2*math.pi)
            add(rot, 'pelvis', Y, .25*air + p); add(rot, 'neck', Y, -.12*air - p*.5); add(rot, 'head', Y, -.13*air - p*.5)
            ext = math.sin(math.pi*min(t/.45, 1.0))
            for n in ('BR','BL'):
                add(rot, f'{n}_upper', Y, .45*ext); add(rot, f'{n}_lower', Y, -.2*ext); add(rot, f'{n}_foot', Y, .15*ext)
            reach = math.sin(math.pi*max(0.0, min((t-.25)/.65, 1.0)))
            for n in ('FR','FL'):
                add(rot, f'{n}_upper', Y, -.55*reach + .2*ext); add(rot, f'{n}_lower', Y, -.2*reach)
            return rot, Vector((0,0,height*H*air))
        return fn

    def attack(t):
        rot = {}
        wind = float(smooth(0, .25, np.array(t)) * smooth(.45, .3, np.array(t)))
        hit = float(smooth(.3, .48, np.array(t)) * smooth(.95, .6, np.array(t)))
        add(rot, 'neck', Y, .35*wind - .2*hit); add(rot, 'head', Y, .3*wind - .45*hit)
        add(rot, 'chest', Y, .1*wind - .08*hit); add(rot, 'neck', Z, .15*math.sin(t*2*math.pi*3)*hit)
        dx = leg_len*(-.12*wind + .28*hit); dz = -leg_len*.1*wind + leg_len*.05*hit
        shifted = {n: neutral[n] - np.array((dx*.8, 0)) for n in legs}
        if not (sprawl or hop): legs_pose(rot, shifted, dz)
        return rot, Vector((dx, 0, dz))

    mid_z = H*.5 if not biped else H*.4
    def lying(rot, k):
        """Roll onto the right flank; the pivot keeps the body resting on the ground."""
        ang = k*math.pi*.5
        add(rot, 'root', X, ang)
        centre = Vector((0, 0, mid_z))
        rolled = Matrix.Rotation(ang, 3, 'X') @ centre
        height = mid_z + (flank*.96 - mid_z)*k
        return Vector((0, -rolled.y*1.0, height - rolled.z))

    def death(t):
        rot = {}
        # torso topples with gravity (slow, then fast), bounces once on impact; neck and head follow late
        fall = min(max((t-.08)/.55, 0.0), 1.0)**2.2
        k = fall - .06*math.sin(math.pi*min(max((t-.63)/.2, 0.0), 1.0))
        late = float(smooth(.4, .92, np.array(t)))
        add(rot, 'neck', Y, .5*math.sin(math.pi*min(t*2, 1)))
        # after the roll the ground lies towards the animal's right: yaw neck and head down until they rest on it
        reach = max(float(np.linalg.norm(spine[5]-spine[3])), 1e-3)
        drop = math.asin(min(.9, flank*.85/reach))
        if not (sprawl or biped):
            add(rot, 'neck', Z, -drop*.75*late); add(rot, 'head', Z, -drop*.35*late)
        add(rot, 'neck', Y, .2*late); add(rot, 'head', Y, .15*late)
        if key in ('Lioness','Sabertooth'):
            # the source cat is modelled with its head carried high and turned
            add(rot, 'neck', Z, -.35*late); add(rot, 'neck', Y, .35*late); add(rot, 'head', Z, -.3*late)
        for n in legs:
            sgn = -1 if n[0] == 'F' else 1
            add(rot, f'{n}_upper', Y, sgn*.25*k); add(rot, f'{n}_lower', Y, -sgn*.35*k)
            add(rot, f'{n}_upper', X, (-.2 if n[1] == 'L' else .12)*late)
        for i in range(4): add(rot, f'tail{i}', Z, -.18*late)
        return rot, lying(rot, k)

    def sleep(t):
        rot = {}; br = math.sin(t*2*math.pi*2)
        add(rot, 'chest', Y, .02*br); add(rot, 'neck', Y, .25 + .01*br); add(rot, 'head', Y, .2)
        if key in ('Deer','Ibex'): add(rot, 'neck', Z, .5); add(rot, 'head', Z, .3)
        for n in legs:
            sgn = -1 if n[0] == 'F' else 1
            add(rot, f'{n}_upper', Y, sgn*.45); add(rot, f'{n}_lower', Y, -sgn*.8); add(rot, f'{n}_foot', Y, sgn*.3)
            add(rot, f'{n}_upper', X, -.12 if n[1] == 'L' else .24)
        if sprawl or biped:
            # crocodiles and geese rest upright on their bellies
            if biped:
                # sit down on the breast with the neck folded back over the body
                add(rot, 'neck', Y, -1.0); add(rot, 'head', Y, 1.3); add(rot, 'neck', Z, .3)
                return rot, Vector((0, 0, -max(spine[1][2] - flank*1.1, 0.0)))
            return rot, Vector((0, 0, -belly*.9))
        return rot, lying(rot, 1.0)

    # ---- clips. Ground speed = distance a planted foot travels / time it is planted (cm/s)
    walk_frames = max(22, int(round(FPS*(0.55 + 0.42*math.sqrt(leg_len/80)))))
    run_frames = max(12, int(round(FPS*(0.3 + 0.2*math.sqrt(leg_len/80)))))
    walk_stride, run_stride = leg_len*.52, leg_len*.95
    walk_duty, run_duty = .65, .38
    clip('Idle', 150, idle)
    clip('Graze', 180, graze)
    if sprawl:
        clip('Walk', 40, sprawl_gait(.45, .35)); clip('Run', 20, sprawl_gait(.6, .45))
        walk_speed, run_speed = 2*J['FR'][0][1]*0 + leg_len*1.3, leg_len*4.0
    elif hop:
        clip('Walk', 24, hop_gait(.12, .05)); clip('Run', 14, hop_gait(.3, .12))
        walk_speed, run_speed = H*1.4, H*9.0
    else:
        if biped: wp = rp = {'BL':0, 'BR':.5}
        else:
            wp = {'BL':0, 'FL':.75, 'BR':.5, 'FR':.25}
            rp = {'BL':0, 'BR':.12, 'FL':.55, 'FR':.67}
        clip('Walk', walk_frames, gait(walk_stride, leg_len*.12, wp, walk_duty, .012, .012, .015, .05))
        clip('Run', run_frames, gait(run_stride, leg_len*.26, rp, run_duty, .045, .07, .09, .08))
        walk_speed = walk_stride/(walk_duty*walk_frames/FPS); run_speed = run_stride/(run_duty*run_frames/FPS)
    clip('Attack', 30, attack)
    clip('Death', 45, death)
    clip('Sleep', 120, sleep)
    a.animation_data.action = bpy.data.actions['Idle']
    bpy.context.scene.render.fps = FPS
    META[key] = dict(walk=round(float(walk_speed), 1), run=round(float(run_speed), 1), height=round(float(H), 1))

if __name__ == '__main__':
    keys = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else list(R)
    for k in keys:
        build(k)
    path = os.path.join(HERE, 'creature_meta.json')
    old = json.load(open(path)) if os.path.exists(path) else {}
    old.update(META); json.dump(old, open(path, 'w'), indent=1)
