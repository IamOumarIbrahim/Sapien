"""Builds the two parents for the New Game cutscene with MPFB: rigged, hide-clothed, animated.
blender --background --python build_parents.py  -> FBX/SK_Mother.fbx, FBX/SK_Father.fbx, preview_*.png"""
import bpy, bmesh, math, os, random, sys
from mathutils.bvhtree import BVHTree
from mathutils import Vector, Matrix, noise
from bl_ext.blender_org.mpfb.services.humanservice import HumanService
from bl_ext.blender_org.mpfb.services.targetservice import TargetService

HERE = os.path.dirname(os.path.abspath(__file__))
os.makedirs(HERE + '/FBX', exist_ok=True)
PACK = HERE + '/mh'      # CC0 MakeHuman asset pack, only the parts used
CLAY = '--clay' in sys.argv


def mat(name, rgb, rough):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough
    m.diffuse_color = (*rgb, 1)
    return m


def build(name, gender, height, weight, seed):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.preferences.addon_enable(module='bl_ext.blender_org.mpfb')
    random.seed(seed)
    female = gender < .5
    macro = TargetService.get_default_macro_info_dict()
    macro.update(gender=gender, age=0.5 if female else 0.58, muscle=0.6, weight=weight, height=height)
    macro['race'] = {'asian': .3, 'caucasian': .65, 'african': .05}
    if female:
        macro.update(age=0.47, muscle=0.62)
        macro['race'] = {'asian': .75, 'caucasian': .25, 'african': 0.0}
    body = HumanService.create_human(macro_detail_dict=macro)
    arm = HumanService.add_builtin_rig(body, 'game_engine')
    bpy.context.view_layer.objects.active = body
    if female:
        # terrified: eyes wide, inner brows up, mouth open mid-shout
        import bl_ext.blender_org.mpfb as mpfb
        units = os.path.dirname(mpfb.__file__) + '/data/targets/expression/units/asian/'
        for unit, weight in (('eye-left-opened-up', .8), ('eye-right-opened-up', .8), ('eyebrows-left-inner-up', 1.0),
                             ('eyebrows-right-inner-up', 1.0), ('eyebrows-left-up', .4), ('eyebrows-right-up', .4),
                             ('mouth-open', .55), ('mouth-depression', .35), ('nose-left-dilatation', .5),
                             ('nose-right-dilatation', .5), ('neck-platysma', .6)):
            TargetService.load_target(body, units + unit + '.target.gz', weight=weight, name=unit)
    if body.data.shape_keys:
        bpy.ops.object.shape_key_remove(all=True, apply_mix=True)

    who = 'W' if female else 'M'
    parts = []
    for kind, path, slot in (('Eyes', 'eyes/low-poly/low-poly.mhclo', 'M_Eye'),
                             ('Eyebrows', 'eyebrows/eyebrow001/eyebrow001.mhclo', 'M_Brow'),
                             *((('Teeth', 'teeth/teeth_base/teeth_base.mhclo', 'M_Teeth'),
                                ('Eyelashes', 'eyelashes/eyelashes02/eyelashes02.mhclo', 'M_Lash')) if female else
                               (('Hair', 'hair/short02/short02.mhclo', 'M_M_Hair'),))):
        before = set(bpy.data.objects)
        HumanService.add_mhclo_asset(f'{PACK}/{path}', body, asset_type=kind, subdiv_levels=0, material_type='MAKESKIN')
        for o in set(bpy.data.objects) - before:
            if o.type == 'MESH':
                o.data.materials.clear(); o.data.materials.append(mat(slot, (.05, .03, .02), .6)); parts.append(o)

    for m in list(body.modifiers):
        if m.type != 'ARMATURE':
            body.modifiers.remove(m)
    groups = {g.name: g.index for g in body.vertex_groups}
    bm = bmesh.new(); bm.from_mesh(body.data)
    d = bm.verts.layers.deform.verify()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if groups['body'] not in v[d]], context='VERTS')
    uv = bm.loops.layers.uv.verify()
    bm.to_mesh(body.data); bm.free()
    bpy.context.view_layer.objects.active = body
    sd = body.modifiers.new('sd', 'SUBSURF'); sd.levels = sd.render_levels = 1
    bpy.ops.object.modifier_move_to_index(modifier='sd', index=0)
    bpy.ops.object.modifier_apply(modifier='sd')
    bm = bmesh.new(); bm.from_mesh(body.data)
    d = bm.verts.layers.deform.verify()
    uv = bm.loops.layers.uv.verify()
    body.data.materials.clear()
    for m in (mat(f'M_{who}_Skin', (.3, .17, .11), .55), mat('M_Hide', (.09, .05, .025), .9), mat('M_FurCard', (.08, .05, .03), .9),
              mat('M_Rope', (.16, .11, .06), .95), mat('M_IntroBlood', (.07, .002, .001), .25)):
        body.data.materials.append(m)
    SKIN, HIDE, FUR, ROPE, BLOOD = range(5)
    bm.faces.ensure_lookup_table(); bm.normal_update()
    for f in bm.faces:
        f.smooth = True; f.material_index = SKIN
    names = {g.index: g.name for g in body.vertex_groups}

    def bone_of(v):
        return max(((w, names[i]) for i, w in v[d].items() if names[i] in arm.data.bones), default=(0, ''))[1]

    top = max(v.co.z for v in bm.verts)
    owner = {v: bone_of(v) for v in bm.verts}
    groin = [v for v in bm.verts if abs(v.co.x) < .085 and top * .40 < v.co.z < top * .53 and v.co.y < .02]
    for _ in range(60):
        bmesh.ops.smooth_vert(bm, verts=groin, factor=.6, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    def shell(faces, offset, index, rag, solid):
        res = bmesh.ops.duplicate(bm, geom=faces)
        new_edges = [g for g in res['geom'] if isinstance(g, bmesh.types.BMEdge)]
        new_faces = [g for g in res['geom'] if isinstance(g, bmesh.types.BMFace)]
        cut = bmesh.ops.subdivide_edges(bm, edges=new_edges, cuts=1, use_grid_fill=True, smooth=.5)
        all_faces = {f for f in new_faces if f.is_valid} | {g for g in cut['geom'] if isinstance(g, bmesh.types.BMFace)}
        verts = list({v for f in all_faces for v in f.verts})
        bm.normal_update()
        for v in verts:
            fold = noise.noise(Vector((v.co.x * 14, v.co.y * 14, v.co.z * 46 + 3 * noise.noise(v.co * 7))))
            v.co += v.normal * (offset + solid * abs(noise.noise(v.co * 23.0)) + solid * .7 * max(0.0, fold))
            if rag and any(e.is_boundary for e in v.link_edges):
                v.co.z -= rag * (0.2 + 2 * abs(noise.noise(v.co * 41.0)))
        for g in all_faces:
                g.material_index = index
                g.smooth = True
                for l in g.loops:
                    l[uv].uv = ((l.vert.co.x + l.vert.co.y) * 2.2, l.vert.co.z * 2.2)

    def card(root, down, out, length, width, group):
        """One tuft of fur: a strip hanging from the root, textured with strands."""
        side = down.cross(out).normalized() * width
        rows = []
        for i in range(3):
            t = i / 2
            p = root + down * length * t + out * (.012 * math.sin(t * 2.5))
            pair = [bm.verts.new(p - side * (1 - .8 * t)), bm.verts.new(p + side * (1 - .8 * t))]
            for v in pair:
                for k, w in group.items():
                    v[d][k] = w
            rows.append(pair)
        for i, (a, b) in enumerate(zip(rows, rows[1:])):
            f = bm.faces.new((a[0], a[1], b[1], b[0])); f.material_index = FUR; f.smooth = True
            for l, c in zip(f.loops, ((0, 1 - i / 2), (1, 1 - i / 2), (1, .5 - i / 2), (0, .5 - i / 2))):
                l[uv].uv = c

    skin = [f for f in bm.faces]
    torso = ('spine_', 'pelvis', 'thigh_', 'clavicle_', 'breast')
    tunic = [f for f in skin if all(owner[v].startswith(torso) and v.co.z > top * .34 for v in f.verts)]
    boots = [f for f in skin if all(owner[v].startswith(('foot_', 'ball_', 'calf_')) and v.co.z < top * .24 for v in f.verts)]
    wraps = [f for f in skin if all(owner[v].startswith('lowerarm_') for v in f.verts) and abs(f.calc_center_median().x) > .34 * top / 1.7]
    shoulders = [f for f in tunic if f.calc_center_median().z > top * .735]
    hem = [v for v in {v for f in tunic for v in f.verts} if v.co.z < top * .40 and False]
    waist = [f.calc_center_median() for f in tunic if abs(f.calc_center_median().z - top * .585) < .02]
    for f in skin:
        if noise.noise(f.calc_center_median() * 9.0 + Vector((seed, 0, 0))) > (.74 if female else .45):
            f.material_index = BLOOD
    toes = list({v for f in boots for v in f.verts if v.co.z < top * .07 and v.co.y < -.05})
    for _ in range(45):
        bmesh.ops.smooth_vert(bm, verts=toes, factor=.7, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    chest = [v for v in {v for f in tunic for v in f.verts} if v.co.y < 0 and top * .66 < v.co.z < top * .76]
    for _ in range(25):
        bmesh.ops.smooth_vert(bm, verts=chest, factor=.6, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    shell(tunic, .02, HIDE, .03, .016)
    shell(boots, .009, HIDE, 0, .006)
    shell(wraps, .007, HIDE, .004, .004)
    # fur collar, hem and boot tops
    for f in random.sample(shoulders, min(len(shoulders), 1100)):
        c = f.calc_center_median(); n = f.normal
        card(c + n * .042, Vector((n.x * .5, n.y * .5, -1)).normalized(), n, random.uniform(.05, .11), .007, dict(f.verts[0][d]))
    for v in random.sample(hem, min(len(hem), 260)):
        n = v.normal
        card(v.co + n * .016, Vector((n.x * .3, n.y * .3, -1)).normalized(), n, random.uniform(.07, .15), .02, dict(v[d]))
    # twisted rope: wrist rings and the belt
    def ring(center, axis, radius, thick, group, turns=40):
        u = axis.orthogonal().normalized(); w = axis.cross(u).normalized()
        loops = []
        for i in range(turns):
            a = i / turns * math.tau
            r = u * math.cos(a) + w * math.sin(a)
            loop = []
            for j in range(6):
                b = j / 6 * math.tau + a * 6
                p = center + r * (radius + math.cos(b) * thick) + axis * math.sin(b) * thick
                vert = bm.verts.new(p)
                for k, val in group.items():
                    vert[d][k] = val
                loop.append(vert)
            loops.append(loop)
        for i in range(turns):
            a, b = loops[i], loops[(i + 1) % turns]
            for j in range(6):
                f = bm.faces.new((a[j], a[(j + 1) % 6], b[(j + 1) % 6], b[j])); f.material_index = ROPE; f.smooth = True
    for side in 'lr':
        bone = arm.data.bones[f'lowerarm_{side}']
        axis = (bone.tail_local - bone.head_local).normalized()
        for t in ((.34, .40, .47, .53, .585, .64, .69, .74, .79, .86, .91, .95) if female else (.62, .70, .93)):
            c = bone.head_local.lerp(bone.tail_local, t)
            near = [v for f in wraps for v in f.verts if abs((v.co - c).dot(axis)) < .02 and (v.co - c).length < .08]
            if near:
                radius = sum(((v.co - c) - axis * (v.co - c).dot(axis)).length for v in near) / len(near)
                ring(c, axis + Vector((random.uniform(-.12,.12), random.uniform(-.12,.12), random.uniform(-.12,.12))), radius + .010, .0045, {body.vertex_groups[f'lowerarm_{side}'].index: 1.0})
    mid = sum(waist, Vector()) / len(waist)
    radius = max((Vector((p.x, p.y, mid.z)) - mid).length for p in waist)
    belt_group = {body.vertex_groups['spine_01'].index: 1.0}
    for dz in (0, .022):
        ring(mid + Vector((0, 0, dz)), Vector((0, 0, 1)), radius + .012, .009, belt_group, 60)
    # a ragged hide skirt from the belt to mid thigh, split between the pelvis and each leg
    g = {n: body.vertex_groups[n].index for n in ('pelvis', 'thigh_l', 'thigh_r')}
    cols, rows = 144, 16
    grid = []
    for r in range(rows):
        t = r / (rows - 1)
        row = []
        for i in range(cols):
            a = i / cols * math.tau
            drop = top * .19 * t * (1 + (.35 * noise.noise(Vector((i * .9, seed, 0))) if r == rows - 1 else 0))
            pleat = t * (.014 * math.sin(a * 17 + 2.5 * noise.noise(Vector((a * 3, t * 4, seed)))) + .01 * noise.noise(Vector((a * 9, t * 9, 0))))
            p = Vector((math.cos(a) * (radius + .014 + .045 * t + pleat), mid.y + math.sin(a) * (radius * .78 + .014 + .06 * t + pleat), mid.z - drop))
            vert = bm.verts.new(p)
            side = 'thigh_l' if p.x > 0 else 'thigh_r'
            w = t * min(1.0, abs(p.x) / .09) * .9
            vert[d][g[side]] = w
            vert[d][g['pelvis']] = 1 - w
            row.append(vert)
        grid.append(row)
    for r in range(rows - 1):
        for i in range(cols):
            f = bm.faces.new((grid[r][i], grid[r + 1][i], grid[r + 1][(i + 1) % cols], grid[r][(i + 1) % cols]))
            f.material_index = HIDE; f.smooth = True
            for l, (u, v) in zip(f.loops, ((i, r), (i, r + 1), (i + 1, r + 1), (i + 1, r))):
                l[uv].uv = (u / 36, -v / 24)
    for i, vert in enumerate(grid[-1]):
        if i % 6 == 0:
            out = Vector((vert.co.x, vert.co.y - mid.y, 0)).normalized()
            card(vert.co + Vector((0, 0, .03)), Vector((0, 0, -1)), out, random.uniform(.06, .1), .016, dict(vert[d]))
    if female:
        hair(bm, d, uv, body, next(o for o in parts if 'eyes' in o.name.lower() or 'low-poly' in o.name.lower()), seed)
    bm.to_mesh(body.data); bm.free()

    bpy.ops.object.select_all(action='DESELECT')
    for o in parts + [body]:
        o.select_set(True)
    for o in parts:
        for m in list(o.modifiers):
            if m.type != 'ARMATURE':
                o.modifiers.remove(m)
        if o.data.uv_layers:
            o.data.uv_layers[0].name = body.data.uv_layers[0].name
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    body.name = name
    for o in (body, arm):
        o.data.transform(Matrix.Scale(100, 4))
    bpy.context.scene.unit_settings.scale_length = 0.01
    return body, arm


def hair(bm, d, uv, body, eyes, seed):
    """Sculpted hair: tapered strands swept back into a loose bun, with locks fallen across the face."""
    rng = random.Random(seed)
    pts = [eyes.matrix_world @ v.co for v in eyes.data.vertices]
    eye = sum(pts, Vector()) / len(pts)
    body.data.materials.append(mat('M_W_Hair', (.02, .012, .008), .5)); slot = len(body.data.materials) - 1
    bm.normal_update()
    tree = BVHTree.FromBMesh(bm)
    head = {body.vertex_groups['head'].index: 1.0}
    centre = Vector((0, eye.y + .085, eye.z + .015))

    def scalp(c):
        rel = c - centre
        if rel.length > .16 or c.z < eye.z - .075:
            return False
        front = -rel.y                       # +front is towards the face
        line = eye.z + .052 - 9.6 * abs(c.x) ** 2
        if front > .035:
            return c.z > line
        if front > -.01:
            return c.z > eye.z + .025 or (c.z > eye.z - .02 and abs(c.x) < .055)
        return c.z > eye.z - .07

    roots = [f for f in bm.faces if f.material_index == 0 and scalp(f.calc_center_median())]
    areas = [f.calc_area() for f in roots]
    bun = centre + Vector((0, .105, .005))

    def surface(p, lift):
        hit, normal, *_ = tree.find_nearest(p)
        if (p - hit).dot(normal) < lift:
            p = hit + normal * lift
        return p

    def ribbon(path, width):
        rows = []
        for i, p in enumerate(path):
            t = i / (len(path) - 1)
            along = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            side = along.cross(p - centre).normalized() * width * (1 - .85 * t)
            pair = [bm.verts.new(p - side), bm.verts.new(p + side)]
            for v in pair:
                for k, w in head.items():
                    v[d][k] = w
            rows.append((pair, t))
        for (a, ta), (b, tb) in zip(rows, rows[1:]):
            f = bm.faces.new((a[0], a[1], b[1], b[0])); f.material_index = slot; f.smooth = True
            for l, c in zip(f.loops, ((0, 1 - ta), (1, 1 - ta), (1, 1 - tb), (0, 1 - tb))):
                l[uv].uv = c

    for f in rng.choices(roots, areas, k=3600):
        a = f.verts[0].co.lerp(f.verts[1].co, rng.random())
        p0 = a.lerp(f.calc_center_median(), rng.random())
        lift = rng.uniform(.002, .014)
        target = bun + Vector((rng.uniform(-.025, .025), rng.uniform(-.01, .01), rng.uniform(-.025, .025)))
        path = []
        for i in range(9):
            t = i / 8
            p = surface(p0.lerp(target, t), lift * min(1, t * 3 + .15))
            p += Vector((noise.noise(p * 38), noise.noise(p * 38 + Vector((5, 0, 0))), noise.noise(p * 38 + Vector((0, 5, 0))))) * .006 * t
            path.append(p)
        ribbon(path, .0022)
    # the bun: coils
    for i in range(420):
        axis = Vector((rng.uniform(-.4, .4), 1, rng.uniform(-.4, .4))).normalized()
        u = axis.orthogonal().normalized(); w = axis.cross(u)
        r, a0 = rng.uniform(.012, .042), rng.uniform(0, math.tau)
        ribbon([bun + axis * rng.uniform(-.005, .035) + (u * math.cos(a0 + j * .55) + w * math.sin(a0 + j * .55)) * r for j in range(9)], .0022)
    # loose locks: hang from the hairline, beside and partly across the face
    front = [f.calc_center_median() for f in roots if -(f.calc_center_median() - centre).y > .03]
    locks = sorted(front, key=lambda c: -abs(c.x))[:len(front) // 2] + rng.sample(front, min(len(front), 5))
    for _ in range(20):
        c = rng.choice(locks)
        side = 1 if c.x >= 0 else -1
        length = rng.uniform(.12, .27)
        out = rng.uniform(.02, .036)
        for k in range(7):
            jit = Vector((rng.uniform(-.006, .006), rng.uniform(-.006, .006), rng.uniform(-.004, .004)))
            path = []
            for i in range(14):
                t = i / 13
                p = c + jit + Vector((side * out * math.sin(min(1, t * 1.6) * math.pi / 2) + .008 * math.sin(t * 9 + k * .3 + c.x * 90),
                                      -.02 * math.sin(t * math.pi), .018 * math.sin(t * math.pi) - length * t * t))
                path.append(surface(p, .004 + .006 * t))
            ribbon(path, .0015)


def aim(arm, bone, direction):
    """Swings a pose bone so it points along a world direction."""
    bpy.context.view_layer.update()
    pb = arm.pose.bones[bone]
    current = (pb.tail - pb.head).normalized()
    swing = current.rotation_difference(Vector(direction).normalized()).to_matrix().to_4x4()
    pivot = Matrix.Translation(pb.head)
    pb.matrix = pivot @ swing @ pivot.inverted() @ pb.matrix
    bpy.context.view_layer.update()


def lay(arm, degrees, height):
    """Tips the whole figure over at the pelvis and sets it just above the ground."""
    pb = arm.pose.bones['pelvis']
    pb.matrix = Matrix.Translation((0, 0, height)) @ Matrix.Rotation(math.radians(degrees), 4, 'X') \
        @ Matrix.Translation(-pb.head) @ pb.matrix
    bpy.context.view_layer.update()


def reset(arm):
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix()
    bpy.context.view_layer.update()


def key(arm, frame):
    for pb in arm.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        for p in ('location', 'rotation_quaternion'):
            pb.keyframe_insert(p, frame=frame)


def smooth(a, b, t):
    x = min(1, max(0, (t - a) / (b - a)))
    return x * x * (3 - 2 * x)


def flee(arm, t):
    """Fleeing towards -Y: one hand thrown out to her child, the other flung back towards the beast."""
    reset(arm)
    moving = 1 - smooth(8.2, 9.2, t)
    step = math.sin(t * math.tau * 1.15) * moving
    pant = math.sin(t * math.tau * .9)
    aim(arm, 'spine_01', (.02, -.30, 1)); aim(arm, 'spine_02', (.05, -.36 - .02 * pant, 1)); aim(arm, 'spine_03', (.08, -.34, 1))
    aim(arm, 'neck_01', (-.04, -.30, 1)); aim(arm, 'head', (-.10 + .03 * pant, -.12, 1))
    aim(arm, 'upperarm_r', (-.30, -1, -.06 + .03 * pant)); aim(arm, 'lowerarm_r', (-.02, -1, .05 + .05 * step)); aim(arm, 'hand_r', (0, -1, .2))
    aim(arm, 'upperarm_l', (.85, .55, -.15 + .08 * step)); aim(arm, 'lowerarm_l', (.9, .25, .12)); aim(arm, 'hand_l', (1, .1, .25))
    for side, sign in (('l', 1), ('r', -1)):
        s = step * sign
        aim(arm, f'thigh_{side}', (.07 * sign, -.15 - .45 * s, -1))
        aim(arm, f'calf_{side}', (.03 * sign, .18 - .2 * s + max(0, -s) * .7, -1))


def down(arm, t):
    """Struck down: prone, head towards the child, still reaching."""
    reset(arm)
    lay(arm, 90, 17)
    k = 1 - .65 * smooth(13.5, 17, t)
    heave = math.sin(t * 6.0) * .07 * k
    shake = math.sin(t * 23.0) * .05 * k
    aim(arm, 'spine_01', (0, -1, .08 + heave)); aim(arm, 'spine_02', (.04, -1, .2 + heave)); aim(arm, 'spine_03', (.06, -1, .38 * k + heave))
    aim(arm, 'neck_01', (0, -.8, .55 * k)); aim(arm, 'head', (0, -.3, .9 * k - .1))
    aim(arm, 'upperarm_r', (-.25, -1, .14 * k - .12 + heave)); aim(arm, 'lowerarm_r', (shake, -1, .24 * k - .1)); aim(arm, 'hand_r', (shake, -1, .5 * k - .15))
    aim(arm, 'upperarm_l', (.75, -.35, -.55)); aim(arm, 'lowerarm_l', (-.25, -1, -.12))
    aim(arm, 'thigh_l', (.16, 1, -.05)); aim(arm, 'calf_l', (.1, 1, .04))
    aim(arm, 'thigh_r', (-.3, 1, -.05)); aim(arm, 'calf_r', (.05, 1, -.02))


def reach(arm, side, target, pole):
    """Two-bone IK: puts the wrist on the target, the elbow bending towards the pole."""
    bpy.context.view_layer.update()
    up, low = arm.pose.bones[f'upperarm_{side}'], arm.pose.bones[f'lowerarm_{side}']
    start = up.head.copy()
    a, b = up.length, low.length
    line = Vector(target) - start
    d = min(line.length, (a + b) * .985)
    axis = line.normalized()
    along = (a * a - b * b + d * d) / (2 * d)
    out = Vector(pole) - axis * Vector(pole).dot(axis)
    elbow = start + axis * along + out.normalized() * math.sqrt(max(0, a * a - along * along))
    aim(arm, up.name, elbow - start)
    aim(arm, low.name, start + axis * d - elbow)


def hero(arm, t):
    """The held shot: crouched between the beast and her child, looking straight at him."""
    reset(arm)
    pant = math.sin(t * math.tau * .9)
    pelvis = arm.pose.bones['pelvis']
    pelvis.matrix = Matrix.Translation((0, 0, -17 + .6 * pant)) @ pelvis.matrix
    bpy.context.view_layer.update()
    aim(arm, 'thigh_l', (.16, -.55, -1)); aim(arm, 'calf_l', (.04, .45, -1)); aim(arm, 'foot_l', (.1, -1, -.5))
    aim(arm, 'thigh_r', (-.2, -.1, -1)); aim(arm, 'calf_r', (-.04, .75, -.75))
    aim(arm, 'spine_01', (-.03, -.28, 1)); aim(arm, 'spine_02', (-.06, -.4 - .02 * pant, 1)); aim(arm, 'spine_03', (-.05, -.36, 1))
    aim(arm, 'neck_01', (.02, -.3, 1)); aim(arm, 'head', (-.12 + .02 * pant, -.05, 1))
    def twist(name, angle):
        bpy.context.view_layer.update()
        pb = arm.pose.bones[name]
        pivot = Matrix.Translation(pb.head)
        pb.matrix = pivot @ Matrix.Rotation(angle, 4, 'Z') @ pivot.inverted() @ pb.matrix
        bpy.context.view_layer.update()
    twist('spine_01', .25); twist('spine_02', .3); twist('neck_01', -.3); twist('head', -.22)
    head = arm.pose.bones['head'].head.copy()
    reach(arm, 'r', head + Vector((-9, -50, -10 + 1.5 * pant)), (-1, .2, -.5))
    reach(arm, 'l', head + Vector((26, 46, -12)), (.2, .5, -1))
    for side, x in (('r', -.25), ('l', 1.0)):
        aim(arm, f'hand_{side}', (x, -1 if side == 'r' else .2, .25 if side == 'r' else .2))


def blend(arm, a, b, k):
    a(arm)
    first = {p.name: p.matrix_basis.copy() for p in arm.pose.bones}
    b(arm)
    for p in arm.pose.bones:
        p.matrix_basis = first[p.name].lerp(p.matrix_basis, k)


def mother_pose(arm, t):
    """t is cutscene seconds: flee, stop and shout (the held shot), go down at 11.6."""
    stop = smooth(7.6, 8.8, t)
    fall = smooth(11.6, 12.3, t)
    if fall >= 1:
        return down(arm, t)
    if stop <= 0:
        return flee(arm, t)
    if fall > 0:
        return blend(arm, lambda r: hero(r, t), lambda r: down(r, t), fall)
    if stop >= 1:
        return hero(arm, t)
    blend(arm, lambda r: flee(r, t), lambda r: hero(r, t), stop)


def father_pose(arm):
    """On his back, limp."""
    reset(arm)
    lay(arm, -90, 15)
    aim(arm, 'head', (.6, .7, -.1))
    aim(arm, 'upperarm_l', (1, -.15, -.12)); aim(arm, 'lowerarm_l', (.55, .8, -.03))
    aim(arm, 'upperarm_r', (-.6, -.8, -.12)); aim(arm, 'lowerarm_r', (.3, -1, -.02))
    aim(arm, 'thigh_l', (.2, -1, -.02)); aim(arm, 'calf_l', (.35, -1, -.02))
    aim(arm, 'thigh_r', (-.15, -.8, .5)); aim(arm, 'calf_r', (-.05, -.8, -.55))


def clay(name, arm):
    """Untextured sculpt check: whole body, face and three-quarter."""
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new('W'); scene.world.color = (.12, .12, .13)
    scene.render.engine = 'BLENDER_WORKBENCH'
    sh = scene.display.shading
    sh.light, sh.color_type, sh.single_color = 'STUDIO', 'SINGLE', (.55, .5, .46)
    sh.show_cavity, sh.cavity_type, sh.show_shadows = True, 'BOTH', True
    scene.display.render_aa = '16'
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam')); scene.collection.objects.link(cam); scene.camera = cam
    cam.data.clip_end = 10000
    body = next(o for o in scene.collection.objects if o.type == 'MESH' and o.name.startswith(name))
    head = Vector((0, 0, max(v.co.z for v in body.data.vertices) - 22))
    for tag, pos, look, lens, size in (('body', (60, -330, 120), (0, 0, 88), 55, (600, 900)),
                                       ('face', (12, head.y - 75, head.z + 9), (0, head.y, head.z + 8), 70, (900, 900)),
                                       ('side', (85, head.y - 30, head.z + 14), (0, head.y, head.z + 4), 65, (900, 900))):
        cam.location, cam.data.lens = Vector(pos), lens
        bpy.context.view_layer.update()
        cam.rotation_euler = (Vector(look) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
        scene.render.resolution_x, scene.render.resolution_y = size
        scene.render.filepath = f'/tmp/clay_{name}_{tag}.png'
        bpy.ops.render.render(write_still=True)


def export(name, body, arm, frames, pose):
    arm.name = 'Armature'
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.frame_start, scene.frame_end = 1, frames
    for frame in range(1, frames + 1):
        pose((frame - 1) / max(1, frames - 1))
        key(arm, frame)
    scene.frame_set(1)
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True); arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(filepath=f'{HERE}/FBX/SK_{name}.fbx', use_selection=True, object_types={'ARMATURE', 'MESH'},
                             add_leaf_bones=False, bake_anim=True, bake_anim_use_all_actions=False,
                             bake_anim_use_nla_strips=False, bake_anim_simplify_factor=0.0, mesh_smooth_type='FACE')


body, arm = build('Mother', 0.0, 0.52, 0.45, 11)
FPS = 24
if '--hero' in sys.argv:
    hero(arm, 9.6)
    bpy.context.view_layer.update()
    head = arm.pose.bones['head'].head
    print('HEROHEAD', tuple(round(c, 1) for c in head), 'hand', tuple(round(c, 1) for c in arm.pose.bones['hand_r'].head))
    for name, rgb in (('M_W_Skin', (.36, .2, .13)), ('M_W_Hair', (.015, .008, .005)), ('M_Hide', (.1, .06, .03)),
                      ('M_Rope', (.2, .14, .08)), ('M_FurCard', (.11, .08, .055)), ('M_Teeth', (.5, .45, .38)), ('M_Eye', (.05, .02, .01))):
        mat(name, rgb, .6)
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new('W'); scene.world.color = (.05, .07, .11)
    scene.render.engine = 'BLENDER_WORKBENCH'
    sh = scene.display.shading
    sh.light, sh.color_type, sh.show_cavity, sh.show_shadows = 'STUDIO', 'MATERIAL', True, True
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam')); scene.collection.objects.link(cam); scene.camera = cam
    cam.location = head + Vector((12, -108, -2))
    cam.rotation_euler = (math.pi / 2, 0, 0)
    cam.data.angle, cam.data.clip_end = math.radians(68), 10000
    scene.render.resolution_x, scene.render.resolution_y = 1350, 748
    scene.render.filepath = '/tmp/hero_w.png'
    bpy.ops.render.render(write_still=True)
    sys.exit(0)
if CLAY:
    clay('Mother', arm)
    sys.exit(0)
export('Mother', body, arm, 28 * FPS, lambda t: mother_pose(arm, t * (28 * FPS - 1) / FPS))
body, arm = build('Father', 1.0, 0.62, 0.55, 23)
export('Father', body, arm, 2, lambda t: father_pose(arm))
