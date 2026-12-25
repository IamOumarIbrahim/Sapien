"""Shared builder for the camp-life review assets (metres, Z up, ground at 0).
blender -b --python <asset>.py -- clay | tex
clay: untextured views + a grounding/floating-part check.  tex: unique UVs, baked D/R/N(DirectX)/AO, FBX, textured views."""
import bpy, bmesh, math, os, random, sys
from mathutils import Vector, Matrix, noise
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.abspath(__file__))
MODE = sys.argv[-1]
# name: (Poly Haven stem or None, tint, roughness, box scale per metre)
SURF = {'wood': ('bark_willow_02', (.8, .66, .52), .85, 2.5), 'peeled': ('bark_willow_02', (1.5, 1.15, .8), .7, 3.0),
        'hide': ('brown_leather', (1.15, .95, .75), .75, 1.6), 'skin_inner': ('brown_leather', (2.6, 2.1, 1.55), .85, 1.3),
        'cord': ('hessian_230', (.85, .72, .52), .95, 8.0), 'grass': ('hessian_230', (1.15, .9, .5), .9, 6.0),
        'stone': ('rock_boulder_dry', (.8, .77, .72), .8, 3.0), 'bone': (None, (.55, .47, .32), .45, 1),
        'meat': (None, (.16, .035, .02), .55, 1), 'fish': (None, (.075, .058, .038), .35, 1), 'flesh': (None, (.4, .13, .04), .5, 1), 'fat': (None, (.62, .5, .24), .3, 1),
        'soot': (None, (.012, .009, .007), .9, 1), 'ochre': (None, (.42, .09, .025), .9, 1), 'ochre_y': (None, (.5, .25, .035), .9, 1),
        'berry': (None, (.09, .008, .03), .25, 1), 'nut': (None, (.2, .09, .03), .4, 1)}
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
PARTS = []


def material(kind):
    m = bpy.data.materials.get(kind)
    if m:
        return m
    stem, tint, rough, scale = SURF[kind]
    m = bpy.data.materials.new(kind); m.use_nodes = True; m.diffuse_color = (*tint, 1)
    n, links = m.node_tree.nodes, m.node_tree.links
    bsdf = n['Principled BSDF']
    coords = n.new('ShaderNodeTexCoord')
    grime = n.new('ShaderNodeTexNoise'); grime.inputs['Scale'].default_value = 9; grime.inputs['Detail'].default_value = 8
    links.new(coords.outputs['Object'], grime.inputs['Vector'])
    ramp = n.new('ShaderNodeMapRange')
    ramp.inputs['From Min'].default_value, ramp.inputs['From Max'].default_value = .3, .7
    ramp.inputs['To Min'].default_value, ramp.inputs['To Max'].default_value = .6, 1.2
    links.new(grime.outputs['Fac'], ramp.inputs['Value'])
    mul = n.new('ShaderNodeVectorMath'); mul.operation = 'MULTIPLY'
    wear = n.new('ShaderNodeVectorMath'); wear.operation = 'SCALE'
    links.new(mul.outputs[0], wear.inputs[0]); links.new(ramp.outputs[0], wear.inputs['Scale'])
    links.new(wear.outputs[0], bsdf.inputs['Base Color'])
    mul.inputs[1].default_value = tint
    bsdf.inputs['Roughness'].default_value = rough
    if stem:
        mapping = n.new('ShaderNodeMapping'); mapping.inputs['Scale'].default_value = (scale,) * 3
        links.new(coords.outputs['Object'], mapping.inputs['Vector'])

        def image(suffix, data):
            t = n.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(f'{ROOT}/cc0/{stem}_{suffix}.jpg', check_existing=True)
            if data:
                t.image.colorspace_settings.name = 'Non-Color'
            t.projection, t.projection_blend = 'BOX', .25
            links.new(mapping.outputs[0], t.inputs['Vector'])
            return t
        colour = image('diff', False).outputs[0]
        if kind == 'skin_inner':                       # raw, fleshy side: drained of the tanned orange
            hsv = n.new('ShaderNodeHueSaturation'); hsv.inputs['Saturation'].default_value = .45
            links.new(colour, hsv.inputs['Color']); colour = hsv.outputs[0]
        links.new(colour, mul.inputs[0])
        bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .6; bump.inputs['Distance'].default_value = .006
        height = n.new('ShaderNodeRGBToBW'); links.new(image('diff', False).outputs[0], height.inputs[0])
        links.new(height.outputs[0], bump.inputs['Height']); links.new(bump.outputs[0], bsdf.inputs['Normal'])
    else:
        mul.inputs[0].default_value = (1, 1, 1)
        fine = n.new('ShaderNodeTexNoise'); fine.inputs['Scale'].default_value = 90; links.new(coords.outputs['Object'], fine.inputs['Vector'])
        bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = .5; bump.inputs['Distance'].default_value = .004
        links.new(fine.outputs['Fac'], bump.inputs['Height']); links.new(bump.outputs[0], bsdf.inputs['Normal'])
    return m


def obj(name, bm, kind, smooth=True):
    me = bpy.data.meshes.new(name); bm.normal_update(); bm.to_mesh(me); bm.free()
    me.materials.append(material(kind))
    for p in me.polygons:
        p.use_smooth = smooth
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); PARTS.append(o)
    return o


def tube(path, radii, kind, sides=12, rough=0.0, cap=True):
    """A swept limb along a polyline, with bark/wear noise."""
    pts = [Vector(p) for p in path]
    if isinstance(radii, (int, float)):
        radii = [radii] * len(pts)
    bm, rings, u = bmesh.new(), [], None
    for i, p in enumerate(pts):
        axis = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u = axis.orthogonal().normalized() if u is None else (u - axis * u.dot(axis)).normalized()
        w = axis.cross(u)
        ring = []
        for j in range(sides):
            a = j / sides * math.tau
            d = u * math.cos(a) + w * math.sin(a)
            r = radii[i] * (1 + rough * noise.noise((p + d * radii[i]) * 37))
            ring.append(bm.verts.new(p + d * r))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for j in range(sides):
            bm.faces.new((a[j], a[(j + 1) % sides], b[(j + 1) % sides], b[j]))
    if cap:
        bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    return obj('tube', bm, kind)


def pole(a, b, radius, kind='wood'):
    a, b = Vector(a), Vector(b)
    n = max(6, int((b - a).length / .05))
    pts, side = [], (b - a).orthogonal().normalized()
    for i in range(n + 1):
        t = i / n
        pts.append(a.lerp(b, t) + side * noise.noise(a * 3 + Vector((t * 3, 0, 0))) * radius * .8 * math.sin(math.pi * t))
    return tube(pts, [radius * (1.12 - .24 * i / n) for i in range(n + 1)], kind, 14, .16)


def lash(centre, axis, radius, turns=6, thick=.005):
    """Cord wound round a joint."""
    c, axis = Vector(centre), Vector(axis).normalized()
    u = axis.orthogonal().normalized(); w = axis.cross(u)
    steps = turns * 18
    pts = []
    for i in range(steps + 1):
        a = i / 18 * math.tau
        r = radius + thick * (.6 + .5 * noise.noise(Vector((i * .13, radius * 50, 0))))
        pts.append(c + (u * math.cos(a) + w * math.sin(a)) * r + axis * ((i / steps - .5) * turns * thick * 1.9))
    return tube(pts, thick, 'cord', 6)


def cord(a, b, radius=.004, sag=0.0):
    a, b = Vector(a), Vector(b)
    pts = [a.lerp(b, i / 10) - Vector((0, 0, sag * math.sin(math.pi * i / 10))) for i in range(11)]
    return tube(pts, radius, 'cord', 6)


def blob(centre, scale, kind, lumps=.12, sub=4, flatten=None):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1)
    seed = Vector(centre) * 11
    for v in bm.verts:
        v.co *= 1 + lumps * noise.noise(v.co * 1.6 + seed) + lumps * .35 * noise.noise(v.co * 5 + seed)
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2]))
        if flatten is not None:
            v.co.z = max(v.co.z, flatten)
        v.co += Vector(centre)
    return obj('blob', bm, kind)


def lathe(profile, kind, centre=(0, 0, 0), sides=64, wobble=.03, ripple=0.0):
    """Surface of revolution from (radius, height) pairs; ripple makes coiled basketry ridges."""
    bm, rings = bmesh.new(), []
    for r, z in profile:
        ring = []
        for j in range(sides):
            a = j / sides * math.tau
            k = 1 + wobble * noise.noise(Vector((math.cos(a) * 2, math.sin(a) * 2, z * 9))) + ripple * math.sin(a * 46 + z * 300)
            ring.append(bm.verts.new(Vector(centre) + Vector((math.cos(a) * r * k, math.sin(a) * r * k, z))))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
        for j in range(sides):
            bm.faces.new((a[j], a[(j + 1) % sides], b[(j + 1) % sides], b[j]))
    return obj('lathe', bm, kind)


def check():
    """Every part must touch the ground or, through other parts, something that does."""
    trees = []
    for o in PARTS:
        vs = [o.matrix_world @ v.co for v in o.data.vertices]
        trees.append((vs, BVHTree.FromPolygons(vs, [list(p.vertices) for p in o.data.polygons])))

    def touching(i, j):
        if trees[i][1].overlap(trees[j][1]):
            return True
        return any((hit := trees[j][1].find_nearest(v, .008))[0] is not None for v in trees[i][0][::3])
    held = {i for i, (vs, _) in enumerate(trees) if min(v.z for v in vs) < .012}
    grew = True
    while grew:
        grew = False
        for i in range(len(PARTS)):
            if i not in held and any(touching(i, j) for j in list(held)):
                held.add(i); grew = True
    low = min(min(v.z for v in vs) for vs, _ in trees)
    pts = [v for vs, _ in trees for v in vs]
    size = [max(p[k] for p in pts) - min(p[k] for p in pts) for k in range(3)]
    print('CHECK parts=%d floating=%d lowest=%.3f size_m=%.2f x %.2f x %.2f' % (len(PARTS), len(PARTS) - len(held), low, *size))
    for i in range(len(PARTS)):
        if i not in held:
            c = sum(trees[i][0], Vector()) / len(trees[i][0])
            print('FLOAT', i, PARTS[i].active_material.name, tuple(round(x, 2) for x in c))
    return pts


def views(out, tag, pts, engine):
    scene = bpy.context.scene
    lo = Vector([min(p[k] for p in pts) for k in range(3)]); hi = Vector([max(p[k] for p in pts) for k in range(3)])
    mid, rad = (lo + hi) / 2, (hi - lo).length / 2
    scene.world = bpy.data.worlds.new('w'); scene.world.use_nodes = True
    bg = scene.world.node_tree.nodes['Background']
    bg.inputs['Color'].default_value = (.35, .4, .5, 1); bg.inputs['Strength'].default_value = .7
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, -.001))
    floor = bpy.context.object
    fm = bpy.data.materials.new('floor'); fm.use_nodes = True; fm.diffuse_color = (.2, .2, .2, 1)
    fm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (.09, .07, .05, 1)
    floor.data.materials.append(fm)
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); scene.collection.objects.link(sun)
    sun.data.energy, sun.data.angle, sun.rotation_euler = 3.5, .1, (.75, .2, .6)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); scene.collection.objects.link(cam); scene.camera = cam
    cam.data.lens = 60
    scene.render.resolution_x, scene.render.resolution_y = 800, 700
    if engine == 'clay':
        scene.render.engine = 'BLENDER_WORKBENCH'
        sh = scene.display.shading
        sh.light, sh.color_type, sh.single_color = 'STUDIO', 'SINGLE', (.55, .5, .45)
        sh.show_cavity, sh.cavity_type, sh.show_shadows = True, 'BOTH', True
    else:
        scene.render.engine = 'CYCLES'; scene.cycles.samples = 48; scene.cycles.use_denoising = True
        prefs = bpy.context.preferences.addons['cycles'].preferences
        prefs.compute_device_type = 'OPTIX'; prefs.get_devices()
        for dev in prefs.devices:
            dev.use = dev.type != 'CPU'
        scene.cycles.device = 'GPU'
    files = []
    for name, az, el, zoom in (('front', -90, 14, 1), ('quarter', -48, 22, 1), ('back', 115, 25, 1), ('close', -68, 32, .48)):
        a, e = math.radians(az), math.radians(el)
        d = rad * 3.5 * zoom
        cam.location = mid + Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) * d
        cam.rotation_euler = (mid - cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = f'{out}/{tag}_{name}.png'; files.append(scene.render.filepath)
        bpy.ops.render.render(write_still=True)
    import numpy as np
    sheet = np.zeros((1400, 1600, 4), np.float32)
    for i, f in enumerate(files):
        im = bpy.data.images.load(f)
        px = np.empty(800 * 700 * 4, np.float32); im.pixels.foreach_get(px)
        y, x = (1 - i // 2) * 700, (i % 2) * 800
        sheet[y:y + 700, x:x + 800] = px.reshape(700, 800, 4)
    s = bpy.data.images.new('s', 1600, 1400, alpha=True); s.pixels.foreach_set(sheet.ravel())
    s.filepath_raw, s.file_format = f'{out}/{tag}_sheet.png', 'PNG'; s.save()
    bpy.data.objects.remove(floor)


def finish(name):
    out = f'{ROOT}/{name}'; os.makedirs(out, exist_ok=True)
    bpy.context.view_layer.update()
    pts = check()
    if MODE == 'clay':
        views(out, 'clay', pts, 'clay')
        bpy.ops.wm.save_as_mainfile(filepath=f'{out}/{name}_clay.blend')
        return
    # one mesh, unique non-overlapping UVs, everything baked into one texture set
    bpy.ops.object.select_all(action='DESELECT')
    for o in PARTS:
        o.select_set(True)
    bpy.context.view_layer.objects.active = PARTS[0]
    bpy.ops.object.join()
    o = bpy.context.object; o.name = f'SM_{name}'
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=.002)
    bpy.ops.uv.pack_islands(margin=.002)
    bpy.ops.object.mode_set(mode='OBJECT')
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'; scene.cycles.samples = 32
    images = {}
    for key, kind, data in (('D', 'DIFFUSE', False), ('R', 'ROUGHNESS', True), ('N', 'NORMAL', True), ('AO', 'AO', True)):
        img = bpy.data.images.new(f'T_{name}_{key}', 2048, 2048, alpha=False)
        if data:
            img.colorspace_settings.name = 'Non-Color'
        for m in o.data.materials:
            node = m.node_tree.nodes.new('ShaderNodeTexImage'); node.image = img
            m.node_tree.nodes.active = node
        extra = dict(pass_filter={'COLOR'}) if kind == 'DIFFUSE' else {}
        bpy.ops.object.bake(type=kind, margin=6, **extra)
        if key == 'N':                                   # OpenGL -> DirectX: flip green
            import numpy as np
            px = np.empty(2048 * 2048 * 4, np.float32); img.pixels.foreach_get(px); px[1::4] = 1 - px[1::4]; img.pixels.foreach_set(px)
        img.filepath_raw, img.file_format = f'{out}/T_{name}_{key}.png', 'PNG'; img.save()
        images[key] = img
    final = bpy.data.materials.new(f'M_{name}'); final.use_nodes = True
    n, links = final.node_tree.nodes, final.node_tree.links
    bsdf = n['Principled BSDF']

    def tex(key):
        t = n.new('ShaderNodeTexImage'); t.image = images[key]; return t
    links.new(tex('D').outputs[0], bsdf.inputs['Base Color'])
    links.new(tex('R').outputs[0], bsdf.inputs['Roughness'])
    split, join, inv, nmap = n.new('ShaderNodeSeparateColor'), n.new('ShaderNodeCombineColor'), n.new('ShaderNodeInvert'), n.new('ShaderNodeNormalMap')
    links.new(tex('N').outputs[0], split.inputs[0]); links.new(split.outputs[1], inv.inputs['Color'])
    links.new(split.outputs[0], join.inputs[0]); links.new(inv.outputs[0], join.inputs[1]); links.new(split.outputs[2], join.inputs[2])
    links.new(join.outputs[0], nmap.inputs['Color']); links.new(nmap.outputs[0], bsdf.inputs['Normal'])
    o.data.materials.clear(); o.data.materials.append(final)
    for p in o.data.polygons:
        p.material_index = 0
    bpy.ops.export_scene.fbx(filepath=f'{out}/SM_{name}.fbx', use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE')
    print('TRIS', sum(len(p.vertices) - 2 for p in o.data.polygons))
    views(out, 'tex', [o.matrix_world @ v.co for v in o.data.vertices], 'cycles')
    bpy.ops.wm.save_as_mainfile(filepath=f'{out}/{name}.blend')
