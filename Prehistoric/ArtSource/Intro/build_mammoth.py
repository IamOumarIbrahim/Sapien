"""The woolly mammoth: sculpted from overlapping spheres, coated in wool cards, rigged and animated on the cutscene clock.
+X is forward, centimetres. -> FBX/SK_Mammoth.fbx, preview_Mammoth.png"""
import bpy, bmesh, math, os, random, sys
from mathutils import Vector, Matrix, noise, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.read_factory_settings(use_empty=True)
random.seed(5)
scene = bpy.context.scene


def mat(name, rgb, rough):
    m = bpy.data.materials.new(name); m.diffuse_color = (*rgb, 1); m.roughness = rough
    return m


# ---- skeleton (metres) : name, head, tail, parent
B = [('root', (0, 0, 0), (0, 0, .3), None),
     ('body', (-1.0, 0, 2.15), (.7, 0, 2.4), 'root'),
     ('head', (.9, 0, 2.55), (1.75, 0, 2.75), 'body'),
     ('trunk1', (1.85, 0, 2.4), (2.15, 0, 1.75), 'head'),
     ('trunk2', (2.15, 0, 1.75), (2.25, 0, 1.15), 'trunk1'),
     ('trunk3', (2.25, 0, 1.15), (2.22, 0, .65), 'trunk2'),
     ('trunk4', (2.22, 0, .65), (2.45, 0, .35), 'trunk3'),
     ('tail', (-1.65, 0, 2.2), (-2.0, 0, 1.2), 'body')]
for end, x in (('f', .75), ('b', -1.05)):
    for side, y in (('l', .55), ('r', -.55)):
        B += [(f'{end}{side}1', (x, y, 1.85), (x + (.05 if end == 'f' else .12), y, .95), 'body'),
              (f'{end}{side}2', (x + (.05 if end == 'f' else .12), y, .95), (x, y, .05), f'{end}{side}1')]

arm = bpy.data.objects.new('Armature', bpy.data.armatures.new('Armature'))
scene.collection.objects.link(arm); bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
for n, h, t, p in B:
    e = arm.data.edit_bones.new(n); e.head = h; e.tail = t
    if p:
        e.parent = arm.data.edit_bones[p]
bpy.ops.object.mode_set(mode='OBJECT')

# ---- hide: spheres along capsules, fused by remeshing
bm = bmesh.new()


def ball(p, r):
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=Matrix.Translation(p))


def capsule(a, b, ra, rb):
    a, b = Vector(a), Vector(b)
    n = max(2, int((b - a).length / (min(ra, rb) * .35)) + 1)
    for i in range(n):
        t = i / (n - 1)
        ball(a.lerp(b, t), ra + (rb - ra) * t)


capsule((-1.05, 0, 2.05), (.2, 0, 2.2), .82, .9)          # barrel
capsule((.2, 0, 2.3), (.75, 0, 2.55), .95, .72)           # shoulder hump
capsule((-1.05, 0, 2.05), (-1.5, 0, 1.9), .75, .52)       # rump
capsule((.8, 0, 2.55), (1.55, 0, 2.75), .62, .5)          # neck and skull
capsule((1.55, 0, 2.95), (1.75, 0, 2.55), .42, .4)        # domed brow
capsule((1.7, 0, 2.4), (1.95, 0, 2.15), .36, .29)         # muzzle
for n, ra, rb in (('trunk1', .28, .2), ('trunk2', .2, .15), ('trunk3', .15, .11), ('trunk4', .11, .08)):
    h, t = next((b[1], b[2]) for b in B if b[0] == n)
    capsule(h, t, ra, rb)
for end in 'fb':
    for side in 'lr':
        up = next(b for b in B if b[0] == f'{end}{side}1'); lo = next(b for b in B if b[0] == f'{end}{side}2')
        capsule(up[1], up[2], .46, .3); capsule(lo[1], (lo[2][0], lo[2][1], .24), .29, .25); ball((lo[2][0] + .04, lo[2][1], .2), .28)
capsule((-1.7, 0, 2.15), (-2.0, 0, 1.25), .14, .07)
for side in (1, -1):
    capsule((1.25, .55 * side, 2.75), (1.05, .66 * side, 2.3), .2, .15)   # small ears

mesh = bpy.data.meshes.new('hide'); bm.to_mesh(mesh); bm.free()
body = bpy.data.objects.new('Mammoth', mesh); scene.collection.objects.link(body)
bpy.context.view_layer.objects.active = body; body.select_set(True)
for kind, props in (('REMESH', dict(mode='VOXEL', voxel_size=.03)), ('SMOOTH', dict(factor=.6, iterations=8)), ('DECIMATE', dict(ratio=.2))):
    m = body.modifiers.new(kind, kind)
    for k, v in props.items():
        setattr(m, k, v)
    bpy.ops.object.modifier_apply(modifier=m.name)
for m in (mat('M_Wool', (.075, .045, .028), .95), mat('M_WoolCard', (.11, .068, .04), .9), mat('M_Ivory', (.62, .52, .34), .35),
          mat('M_BeastEye', (.01, .006, .004), .1)):
    body.data.materials.append(m)

bm = bmesh.new(); bm.from_mesh(body.data); bm.normal_update()
uv = bm.loops.layers.uv.verify(); d = bm.verts.layers.deform.verify()
for n, *_ in B:
    body.vertex_groups.new(name=n)
index = {g.name: g.index for g in body.vertex_groups}
segments = [(index[n], Vector(h), Vector(t), n) for n, h, t, p in B if n != 'root']


def weights(p):
    found = []
    for i, h, t, n in segments:
        s = max(0, min(1, (p - h).dot(t - h) / (t - h).length_squared))
        dist = (p - h.lerp(t, s)).length
        if n[0] in 'fb' and len(n) == 3:
            if (p.y > 0) != (n[1] == 'l') or p.z > 2.0:
                continue
        dist /= {'body': 2.4, 'head': 1.6}.get(n, 1)
        found.append((dist, i))
    found.sort()
    w = [(1 / (dist + .03) ** 6, i) for dist, i in found[:3]]
    total = sum(x for x, _ in w)
    return {i: x / total for x, i in w}


for v in bm.verts:
    v.co += v.normal * (.025 * noise.noise(v.co * 5) + .008 * noise.noise(v.co * 17))
    if v.co.x > 1.8 and v.co.z < 2.2 and abs(v.co.y) < .35:          # ringed trunk
        v.co += v.normal * .014 * math.sin(v.co.z * 68 + 2 * noise.noise(v.co * 4))
    for i, w in weights(v.co).items():
        v[d][i] = w
for f in bm.faces:
    f.material_index = 0; f.smooth = True
    n = f.normal
    for l in f.loops:
        c = l.vert.co
        l[uv].uv = ((c.y if abs(n.x) > .7 else c.x) * .8, (c.y if abs(n.z) > .7 else c.z) * .8)

# ---- wool: clumps of tapered strands, curtains on the belly, legs and chin, tufts on the crown
faces = list(bm.faces)
areas = [f.calc_area() for f in faces]
for f in random.choices(faces, areas, k=15000):
    vs = f.verts
    a, b = random.random(), random.random()
    if a + b > 1:
        a, b = 1 - a, 1 - b
    p = vs[0].co.lerp(vs[1].co, a) + (vs[2].co - vs[0].co) * b
    n = f.normal.copy()
    if p.z < .2 or (p.x > 1.78 and p.z < 2.3 and abs(p.y) < .3):   # feet and trunk stay bare
        continue
    face_front = p.x > 1.6 and p.z > 2.25 and abs(p.y) < .5
    down = Vector((-.12, 0, -1))
    down = (down - n * down.dot(n))
    down = (down.normalized() if down.length > .05 else Vector((-1, 0, 0))) + n * .1 + Vector((0, 0, -.3))
    length = .24
    if n.z < .15 and .6 < p.z < 2.35:
        length = .62
    if p.x > 1.2 and p.z > 2.85:
        length = .26
    if face_front and p.z < 2.85:
        length = .19
    length *= random.uniform(.55, 1.4)
    across = down.cross(n).normalized()
    w = weights(p)
    for _ in range(3):
        root = p + across * random.uniform(-.045, .045)
        curl = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-.4, .4))) * .05
        ln, wide = length * random.uniform(.7, 1.15), random.uniform(.009, .018)
        rows = []
        for i in range(4):
            t = i / 3
            q = root + down.normalized() * ln * t + n * (.01 + .05 * math.sin(t * 2.2)) + curl * t * t * (ln / .4)
            q.z = max(q.z, .1 + .12 * random.random())
            half = across * wide * (1 - .92 * t)
            pair = [bm.verts.new(q - half), bm.verts.new(q + half)]
            for v in pair:
                for k, x in w.items():
                    v[d][k] = x
            rows.append((pair, t))
        for (r0, t0), (r1, t1) in zip(rows, rows[1:]):
            face = bm.faces.new((r0[0], r0[1], r1[1], r1[0])); face.material_index = 1; face.smooth = True
            for l, c in zip(face.loops, ((0, 1 - t0), (1, 1 - t0), (1, 1 - t1), (0, 1 - t1))):
                l[uv].uv = c


def tube(points, radii, material, group):
    rings = []
    u = None
    for i, p in enumerate(points):
        axis = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        u = axis.orthogonal().normalized() if u is None else (u - axis * u.dot(axis)).normalized()
        w = axis.cross(u)
        ring = []
        for j in range(10):
            a = j / 10 * math.tau
            v = bm.verts.new(p + (u * math.cos(a) + w * math.sin(a)) * radii[i]); v[d][index[group]] = 1
            ring.append(v)
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for j in range(10):
            f = bm.faces.new((a[j], a[(j + 1) % 10], b[(j + 1) % 10], b[j])); f.material_index = material; f.smooth = True


def bezier(p0, p1, p2, p3, t):
    u = 1 - t
    return p0 * u ** 3 + p1 * 3 * u * u * t + p2 * 3 * u * t * t + p3 * t ** 3


# the great curved tusks: down and forward, sweeping up and back in towards each other
for s in (1, -1):
    ctrl = [Vector(c) for c in ((1.78, .3 * s, 2.2), (2.35, .9 * s, .6), (3.45, 1.6 * s, .85), (3.15, .62 * s, 2.25))]
    pts = [bezier(*ctrl, i / 28) for i in range(29)]
    tube(pts, [.14 * (1 - .9 * (i / 28) ** 1.7) for i in range(29)], 2, 'head')
    for end, x in (('f', .75), ('b', -1.05)):                       # toenails
        for a in (-.75, 0, .75):
            nail = Vector((x + .04 + .25 * math.cos(a), .55 * s + .25 * math.sin(a), .1))
            tube([nail + Vector((0, 0, -.07)), nail + Vector((.015 * math.cos(a), .015 * math.sin(a), 0)), nail + Vector((0, 0, .08))],
                 [.04, .068, .02], 2, f'{end}{"l" if s > 0 else "r"}2')
    eye = Vector((1.93, .37 * s, 2.62))
    tube([eye - Vector((.04, 0, 0)), eye, eye + Vector((.035, 0, 0))], [.01, .055, .01], 3, 'head')
bm.to_mesh(body.data); bm.free()
body.parent = arm
body.modifiers.new('Armature', 'ARMATURE').object = arm


def clay():
    scene.world = bpy.data.worlds.new('W'); scene.world.color = (.12, .12, .13)
    scene.render.engine = 'BLENDER_WORKBENCH'
    sh = scene.display.shading
    sh.light, sh.color_type, sh.single_color = 'STUDIO', 'SINGLE', (.55, .5, .46)
    sh.show_cavity, sh.cavity_type, sh.show_shadows = True, 'BOTH', True
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam')); scene.collection.objects.link(cam); scene.camera = cam
    for tag, pos in (('front', (8.6, -3.0, 1.8)), ('side', (1.5, -8.5, 2.0))):
        cam.location, cam.data.lens = Vector(pos), 55
        cam.rotation_euler = (Vector((.5, 0, 1.7)) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        scene.render.resolution_x, scene.render.resolution_y = 1100, 900
        scene.render.filepath = f'/tmp/clay_mam_{tag}.png'
        bpy.ops.render.render(write_still=True)


if '--clay' in sys.argv:
    clay()
    sys.exit(0)


# ---- animation on the cutscene clock
def smooth(a, b, t):
    x = min(1, max(0, (t - a) / (b - a)))
    return x * x * (3 - 2 * x)


def turn(name, pitch=0.0, yaw=0.0):
    """Rotates a bone about world axes at its joint; positive pitch lifts what points forward."""
    pb = arm.pose.bones[name]
    rest = pb.bone.matrix_local.to_quaternion()
    q = Quaternion((0, 0, 1), yaw) @ Quaternion((0, 1, 0), -pitch)
    pb.rotation_mode = 'QUATERNION'
    pb.rotation_quaternion = rest.inverted() @ q @ rest


def pose(t):
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    walk = 1 - smooth(10.5, 11.5, t) + smooth(17.5, 18.5, t)       # advancing before and after the attack
    phase = t * math.tau * .75
    for leg, off in (('fl', 0), ('br', .5 * math.pi), ('fr', math.pi), ('bl', 1.5 * math.pi)):
        swing = math.sin(phase + off) * .3 * walk
        turn(leg + '1', swing)
        turn(leg + '2', -max(0, math.cos(phase + off)) * .55 * walk)
    lift = smooth(8.6, 9.3, t) - smooth(10.4, 11.0, t)          # rears a foreleg in the held shot
    if lift > 0:
        turn('fr1', .55 * lift); turn('fr2', -1.0 * lift)
    roar = max(smooth(.5, 1.2, t) - smooth(2.8, 3.5, t), smooth(12.6, 13.4, t) - smooth(15.8, 16.8, t), smooth(20.6, 21.3, t) - smooth(23, 24, t))
    sweep = smooth(11.0, 11.5, t) - smooth(12.0, 12.6, t)          # the blow that fells her
    turn('head', .22 * roar - .3 * sweep + .05 * math.sin(phase * 2) * walk, .25 * math.sin((t - 11.2) * 5) * sweep)
    for i, k in enumerate((.35, .5, .6, .7)):
        turn(f'trunk{i + 1}', k * roar * 1.2 - .1 * sweep, .1 * math.sin(t * 2.1 - i * .7))
    turn('tail', .15 * math.sin(t * 3))
    pb = arm.pose.bones['root']
    pb.location = pb.bone.matrix_local.to_3x3().inverted() @ Vector((0, 0, .06 * abs(math.sin(phase)) * walk))


# Unreal wants centimetres baked into the data
for o in (body, arm):
    o.data.transform(Matrix.Scale(100, 4))
scene.unit_settings.scale_length = 0.01
_pose = pose


def pose_cm(t):
    _pose(t)
    arm.pose.bones['root'].location *= 100


scene.render.fps = 24
scene.frame_start, scene.frame_end = 1, 28 * 24
for frame in range(1, 28 * 24 + 1):
    pose_cm((frame - 1) / 24)
    for pb in arm.pose.bones:
        pb.keyframe_insert('rotation_quaternion', frame=frame)
    arm.pose.bones['root'].keyframe_insert('location', frame=frame)
scene.frame_set(1)

bpy.ops.object.select_all(action='DESELECT'); body.select_set(True); arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.export_scene.fbx(filepath=f'{HERE}/FBX/SK_Mammoth.fbx', use_selection=True, object_types={'ARMATURE', 'MESH'}, add_leaf_bones=False,
                         bake_anim=True, bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False, bake_anim_simplify_factor=0.0,
                         mesh_smooth_type='FACE')
print('MAMMOTH tris', sum(len(p.vertices) - 2 for p in body.data.polygons))
