"""Shared pipeline for pickup items (metres, Z up, ground at z=0).
blender -b --python <item>.py -- clay | tex
The item script builds objects, then calls run(name, objs, low_tris=N).
low_tris=0: the built mesh is the game mesh (thin geometry such as leaves); otherwise it is the
high-poly source and a decimated copy receives the bake."""
import bpy, bmesh, math, os, random, sys
import numpy as np
from mathutils import Vector, Matrix, noise

ROOT = os.path.dirname(os.path.abspath(__file__))
MODE = sys.argv[-1]
random.seed(11)
bpy.ops.wm.read_factory_settings(use_empty=True)
V = Vector


def obj(name, bm, smooth=True):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new(name, me); bpy.context.collection.objects.link(o)
    for p in me.polygons: p.use_smooth = smooth
    return o


def tube(name, pts, radii, sides=8, mat=None):
    bm = bmesh.new(); rings = []; u = None
    for k, p in enumerate(pts):
        d = (pts[min(k + 1, len(pts) - 1)] - pts[max(k - 1, 0)]).normalized()
        u = d.orthogonal().normalized() if u is None else (u - d * u.dot(d)).normalized()
        v = d.cross(u)
        rings.append([bm.verts.new(p + (u * math.cos(a) + v * math.sin(a)) * radii[k])
                      for a in (2 * math.pi * s / sides for s in range(sides))])
    for a, b in zip(rings, rings[1:]):
        for s in range(sides): bm.faces.new((a[s], a[(s + 1) % sides], b[(s + 1) % sides], b[s]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    o = obj(name, bm)
    if mat: o.data.materials.append(mat)
    return o


class Shader:
    """Terse node-material builder driven by world position."""
    def __init__(self, name):
        self.m = bpy.data.materials.new(name); self.m.use_nodes = True
        self.N = self.m.node_tree.nodes; self.L = self.m.node_tree.links
        self.bsdf = self.N['Principled BSDF']
        self.pos = self.N.new('ShaderNodeNewGeometry').outputs['Position']

    def _set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket): self.L.new(v, sock)
        else: sock.default_value = v

    def noise(self, scale, detail=6.0, rough=0.55):
        n = self.N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail; n.inputs['Roughness'].default_value = rough
        self.L.new(self.pos, n.inputs['Vector']); return n.outputs['Fac']

    def voronoi(self, scale):
        n = self.N.new('ShaderNodeTexVoronoi'); n.inputs['Scale'].default_value = scale
        self.L.new(self.pos, n.inputs['Vector']); return n.outputs['Distance']

    def attr(self, name):
        n = self.N.new('ShaderNodeAttribute'); n.attribute_name = name; return n.outputs['Fac']

    def remap(self, v, a, b, c=0.0, d=1.0):
        n = self.N.new('ShaderNodeMapRange'); n.clamp = True
        for i, x in enumerate((v, a, b, c, d)): self._set(n.inputs[i], x)
        return n.outputs[0]

    def math(self, op, a, b):
        n = self.N.new('ShaderNodeMath'); n.operation = op
        self._set(n.inputs[0], a); self._set(n.inputs[1], b); return n.outputs[0]

    def mix(self, a, b, f, blend='MIX'):
        n = self.N.new('ShaderNodeMix'); n.data_type = 'RGBA'; n.blend_type = blend
        for i, v in ((6, a), (7, b), (0, f)):
            self._set(n.inputs[i], (*v, 1) if isinstance(v, tuple) and len(v) == 3 else v)
        return n.outputs[2]

    def done(self, color, rough, height=None, dist=0.001, strength=1.0):
        self._set(self.bsdf.inputs['Base Color'], color if not isinstance(color, tuple) else (*color, 1))
        self._set(self.bsdf.inputs['Roughness'], rough)
        if height is not None:
            b = self.N.new('ShaderNodeBump'); b.inputs['Distance'].default_value = dist
            b.inputs['Strength'].default_value = strength
            self.L.new(height, b.inputs['Height']); self.L.new(b.outputs[0], self.bsdf.inputs['Normal'])
        return self.m


def _gpu(sc):
    sc.render.engine = 'CYCLES'
    try:
        p = bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type = 'OPTIX'; p.get_devices()
        for d in p.devices: d.use = d.type == 'OPTIX'
        sc.cycles.device = 'GPU'
    except Exception as e: print('CPU', e)


def _bounds(objs):
    pts = [o.matrix_world @ V(c) for o in objs for c in o.bound_box]
    lo = V((min(p[i] for p in pts) for i in range(3))); hi = V((max(p[i] for p in pts) for i in range(3)))
    return lo, hi


def _render(out, prefix, objs, ground_color, samples):
    sc = bpy.context.scene; _gpu(sc); sc.cycles.samples = samples; sc.cycles.use_denoising = True
    lo, hi = _bounds(objs); c = (lo + hi) * 0.5; r = max((hi - lo).length * 0.5, 0.03)
    g = bpy.data.materials.new('ground'); g.use_nodes = True
    g.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (*ground_color, 1)
    g.node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value = 0.95
    bpy.ops.mesh.primitive_plane_add(size=r * 60); floor = bpy.context.object; floor.data.materials.append(g)
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.5, 0.57, 0.68, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = 0.6
    sun = bpy.data.lights.new('s', 'SUN'); sun.energy = 3.4; sun.color = (1, 0.93, 0.83); sun.angle = 0.03
    so = bpy.data.objects.new('s', sun); sc.collection.objects.link(so); so.rotation_euler = (math.radians(50), 0, math.radians(-40))
    cam = bpy.data.cameras.new('c'); cam.lens = 60; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); sc.camera = co
    sc.render.resolution_x, sc.render.resolution_y = 800, 620
    files = []
    for name, d in (('front', (0.15, -1, 0.45)), ('back', (-0.6, 0.8, 0.5)), ('top', (0.02, -0.12, 1)), ('low', (1, -0.35, 0.16))):
        d = V(d).normalized(); co.location = c + d * r * 4.3
        co.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
        sc.render.filepath = f'{out}/{prefix}_{name}.png'; bpy.ops.render.render(write_still=True); files.append(sc.render.filepath)
    w_, h_ = 800, 620
    sheet = np.zeros((h_ * 2, w_ * 2, 4), np.float32)
    for i, f in enumerate(files):
        im = bpy.data.images.load(f); a = np.empty(w_ * h_ * 4, np.float32); im.pixels.foreach_get(a)
        y = (1 - i // 2) * h_; x = (i % 2) * w_; sheet[y:y + h_, x:x + w_] = a.reshape(h_, w_, 4); bpy.data.images.remove(im); os.remove(f)
    s = bpy.data.images.new('sheet', w_ * 2, h_ * 2, alpha=True); s.pixels.foreach_set(sheet.ravel())
    s.filepath_raw = f'{out}/{prefix}_sheet.png'; s.file_format = 'PNG'; s.save()
    bpy.data.objects.remove(floor)
    for o in (so, co): bpy.data.objects.remove(o)


def _join(objs, name):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(objs) > 1: bpy.ops.object.join()
    o = bpy.context.object; o.name = o.data.name = name
    return o


def run(name, objs, low_tris=0, size=2048, ground=(0.085, 0.07, 0.045), margin=0.004):
    out = f'{ROOT}/{name}'; os.makedirs(f'{out}/textures', exist_ok=True)
    if MODE == 'clay':
        clay = bpy.data.materials.new('Clay'); clay.use_nodes = True
        b = clay.node_tree.nodes['Principled BSDF']
        b.inputs['Base Color'].default_value = (0.42, 0.33, 0.27, 1); b.inputs['Roughness'].default_value = 0.8
        for o in objs:
            o.data.materials.clear(); o.data.materials.append(clay)
        bpy.ops.wm.save_as_mainfile(filepath=f'{out}/{name}_clay.blend')
        _render(out, 'clay', objs, (0.3, 0.24, 0.2), 48)
        return
    high = _join(objs, 'high')
    sc = bpy.context.scene; _gpu(sc); sc.cycles.samples = 24
    if low_tris:
        low = high.copy(); low.data = high.data.copy(); sc.collection.objects.link(low)
        low.data.calc_loop_triangles()
        mod = low.modifiers.new('d', 'DECIMATE'); mod.ratio = min(1.0, low_tris / len(low.data.loop_triangles))
        bpy.ops.object.select_all(action='DESELECT'); low.select_set(True); bpy.context.view_layer.objects.active = low
        bpy.ops.object.modifier_apply(modifier=mod.name)
        for p in low.data.polygons: p.use_smooth = True   # smooth cage: no ray gaps at sharp ridges
    else:
        low = high
    low.name = low.data.name = f'SM_Item_{name}'
    bpy.ops.object.select_all(action='DESELECT'); low.select_set(True); bpy.context.view_layer.objects.active = low
    while low.data.uv_layers: low.data.uv_layers.remove(low.data.uv_layers[0])
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=margin)
    bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(margin=margin)
    bpy.ops.object.mode_set(mode='OBJECT')
    w = bpy.data.worlds.new('bake'); sc.world = w; w.light_settings.distance = (_bounds([low])[1] - _bounds([low])[0]).length * 0.25
    ext = max(_bounds([low])[1] - _bounds([low])[0]) * 0.022
    targets = bpy.data.materials.new('bake_target'); targets.use_nodes = True
    if low_tris:
        low.data.materials.clear(); low.data.materials.append(targets)
        for p in low.data.polygons: p.material_index = 0

    def bake(kind, suffix, data, **kw):
        im = bpy.data.images.new(f'T_{name}_{suffix}', size, size, alpha=False)
        if data: im.colorspace_settings.name = 'Non-Color'
        for m in low.data.materials:
            n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = im; m.node_tree.nodes.active = n
        bpy.ops.object.select_all(action='DESELECT')
        if low_tris: high.select_set(True)
        low.select_set(True); bpy.context.view_layer.objects.active = low
        if low_tris:
            bpy.ops.object.bake(type=kind, margin=8, use_selected_to_active=True, cage_extrusion=ext, max_ray_distance=0.0, **kw)
        else:
            bpy.ops.object.bake(type=kind, margin=8, **kw)
        if kind == 'NORMAL':  # DirectX: flip green
            a = np.empty(size * size * 4, np.float32); im.pixels.foreach_get(a); a[1::4] = 1 - a[1::4]; im.pixels.foreach_set(a)
        im.filepath_raw = f'{out}/textures/T_{name}_{suffix}.png'; im.file_format = 'PNG'; im.save(); return im

    maps = [bake('DIFFUSE', 'D', False, pass_filter={'COLOR'}), bake('ROUGHNESS', 'R', True),
            bake('NORMAL', 'N', True)]
    if low_tris: high.hide_render = True
    ao_hidden = low_tris
    maps.append(None)
    if ao_hidden:  # AO of the game mesh itself
        high.hide_render = True
        im = bpy.data.images.new(f'T_{name}_AO', size, size, alpha=False); im.colorspace_settings.name = 'Non-Color'
        n = targets.node_tree.nodes.new('ShaderNodeTexImage'); n.image = im; targets.node_tree.nodes.active = n
        bpy.ops.object.select_all(action='DESELECT'); low.select_set(True)
        bpy.ops.object.bake(type='AO', margin=8)
        im.filepath_raw = f'{out}/textures/T_{name}_AO.png'; im.file_format = 'PNG'; im.save(); maps[3] = im
        bpy.data.objects.remove(high)
    else:
        maps[3] = bake('AO', 'AO', True)
    m = bpy.data.materials.new(f'M_{name}'); m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links; bsdf = N['Principled BSDF']
    def t(im):
        n = N.new('ShaderNodeTexImage'); n.image = im; return n.outputs[0]
    L.new(t(maps[0]), bsdf.inputs['Base Color']); L.new(t(maps[1]), bsdf.inputs['Roughness'])
    sep = N.new('ShaderNodeSeparateColor'); comb = N.new('ShaderNodeCombineColor'); inv = N.new('ShaderNodeMath')
    inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1
    L.new(t(maps[2]), sep.inputs[0]); L.new(sep.outputs[1], inv.inputs[1])
    L.new(sep.outputs[0], comb.inputs[0]); L.new(inv.outputs[0], comb.inputs[1]); L.new(sep.outputs[2], comb.inputs[2])
    nm = N.new('ShaderNodeNormalMap'); L.new(comb.outputs[0], nm.inputs['Color']); L.new(nm.outputs[0], bsdf.inputs['Normal'])
    low.data.materials.clear(); low.data.materials.append(m)
    for p in low.data.polygons: p.material_index = 0
    bpy.ops.object.select_all(action='DESELECT'); low.select_set(True)
    bpy.ops.export_scene.fbx(filepath=f'{out}/SM_Item_{name}.fbx', use_selection=True, object_types={'MESH'},
                             mesh_smooth_type='FACE', use_tspace=False, apply_scale_options='FBX_SCALE_NONE', path_mode='STRIP')
    bpy.ops.wm.save_as_mainfile(filepath=f'{out}/{name}_final.blend')
    low.data.calc_loop_triangles()
    lo, hi = _bounds([low])
    print('TRIS', len(low.data.loop_triangles), 'DIMS_CM', [round(v * 100, 1) for v in hi - lo], 'MIN_Z_CM', round(lo.z * 100, 1))
    _render(out, 'final', [low], ground, 96)
