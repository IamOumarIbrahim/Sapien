"""PBR texturing, Cycles preview, 2K map baking (D/R/N DirectX/AO), and FBX export for Desert Dwelling."""
import bpy, math, os
import numpy as np
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
CC0 = os.path.abspath(os.path.join(HERE, "../../CampLife/cc0"))
TEX_ENV = os.path.abspath(os.path.join(HERE, "../../../Prehistoric/ArtSource/CC0_Textures"))

bpy.ops.wm.open_mainfile(filepath=os.path.join(HERE, "Desert_clay.blend"))

# Clean out any leftover clay lights/camera/floor if present
for o in list(bpy.data.objects):
    if o.type in ('CAMERA', 'LIGHT') or o.name.startswith('Plane'):
        bpy.data.objects.remove(o, do_unlink=True)

def make_pbr(name, diff_path, nor_path, rough_path, tint, rough_mul=1.0, scale=2.0, bump_str=0.55, sat=1.0, val=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, links = m.node_tree.nodes, m.node_tree.links
    bsdf = n['Principled BSDF']
    coords = n.new('ShaderNodeTexCoord')

    # Macro grime/weathering variation
    grime = n.new('ShaderNodeTexNoise')
    grime.inputs['Scale'].default_value = 1.6
    grime.inputs['Detail'].default_value = 8.0
    grime.inputs['Roughness'].default_value = 0.6
    links.new(coords.outputs['Object'], grime.inputs['Vector'])
    ramp = n.new('ShaderNodeMapRange')
    ramp.inputs['From Min'].default_value, ramp.inputs['From Max'].default_value = 0.28, 0.72
    ramp.inputs['To Min'].default_value, ramp.inputs['To Max'].default_value = 0.72, 1.18
    links.new(grime.outputs['Fac'], ramp.inputs['Value'])

    mul = n.new('ShaderNodeVectorMath'); mul.operation = 'MULTIPLY'
    wear = n.new('ShaderNodeVectorMath'); wear.operation = 'SCALE'
    links.new(mul.outputs[0], wear.inputs[0])
    links.new(ramp.outputs[0], wear.inputs['Scale'])
    links.new(wear.outputs[0], bsdf.inputs['Base Color'])
    mul.inputs[1].default_value = tint

    if diff_path and os.path.exists(diff_path):
        mapping = n.new('ShaderNodeMapping')
        mapping.inputs['Scale'].default_value = (scale, scale, scale)
        links.new(coords.outputs['Object'], mapping.inputs['Vector'])

        def load_tex(path, non_color=False):
            t = n.new('ShaderNodeTexImage')
            t.image = bpy.data.images.load(path, check_existing=True)
            if non_color:
                t.image.colorspace_settings.name = 'Non-Color'
            t.projection = 'BOX'
            t.projection_blend = 0.25
            links.new(mapping.outputs[0], t.inputs['Vector'])
            return t

        td = load_tex(diff_path, False)
        col_out = td.outputs[0]
        if sat != 1.0 or val != 1.0:
            hsv = n.new('ShaderNodeHueSaturation')
            hsv.inputs['Saturation'].default_value = sat
            hsv.inputs['Value'].default_value = val
            links.new(col_out, hsv.inputs['Color'])
            col_out = hsv.outputs[0]
        links.new(col_out, mul.inputs[0])

        if rough_path and os.path.exists(rough_path):
            tr = load_tex(rough_path, True)
            rm = n.new('ShaderNodeMath'); rm.operation = 'MULTIPLY'
            rm.use_clamp = True
            links.new(tr.outputs[0], rm.inputs[0])
            rm.inputs[1].default_value = rough_mul
            links.new(rm.outputs[0], bsdf.inputs['Roughness'])
        else:
            bsdf.inputs['Roughness'].default_value = min(1.0, rough_mul)

        bump = n.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = bump_str
        bump.inputs['Distance'].default_value = 0.008
        bw = n.new('ShaderNodeRGBToBW')
        links.new(td.outputs[0], bw.inputs[0])
        links.new(bw.outputs[0], bump.inputs['Height'])
        links.new(bump.outputs[0], bsdf.inputs['Normal'])
    else:
        mul.inputs[0].default_value = (1.0, 1.0, 1.0)
        bsdf.inputs['Roughness'].default_value = min(1.0, rough_mul)
        fine = n.new('ShaderNodeTexNoise')
        fine.inputs['Scale'].default_value = 55.0
        fine.inputs['Detail'].default_value = 6.0
        links.new(coords.outputs['Object'], fine.inputs['Vector'])
        bump = n.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value = bump_str
        bump.inputs['Distance'].default_value = 0.004
        links.new(fine.outputs['Fac'], bump.inputs['Height'])
        links.new(bump.outputs[0], bsdf.inputs['Normal'])
    return m

# Build desert PBR palette from CC0 scanned textures
M = {
    'wood': make_pbr('DesertWood', f'{CC0}/bark_willow_02_diff.jpg', f'{CC0}/bark_willow_02_nor.jpg',
                     f'{CC0}/bark_willow_02_rough.jpg', (0.88, 0.74, 0.56), 0.95, 1.8, 0.65, sat=0.72),
    'firewood': make_pbr('Firewood', f'{CC0}/bark_willow_02_diff.jpg', f'{CC0}/bark_willow_02_nor.jpg',
                         f'{CC0}/bark_willow_02_rough.jpg', (0.72, 0.58, 0.44), 0.95, 2.2, 0.65, sat=0.80),
    'hide_roof': make_pbr('SunHide', f'{CC0}/brown_leather_diff.jpg', f'{CC0}/brown_leather_nor.jpg',
                          f'{CC0}/brown_leather_rough.jpg', (1.35, 1.12, 0.84), 0.88, 0.85, 0.45, sat=0.62),
    'hide_side': make_pbr('SideHide', f'{CC0}/brown_leather_diff.jpg', f'{CC0}/brown_leather_nor.jpg',
                          f'{CC0}/brown_leather_rough.jpg', (1.18, 0.96, 0.72), 0.86, 0.95, 0.45, sat=0.68),
    'pelt': make_pbr('Pelt', f'{CC0}/brown_leather_diff.jpg', f'{CC0}/brown_leather_nor.jpg',
                     f'{CC0}/brown_leather_rough.jpg', (0.95, 0.76, 0.55), 0.96, 1.5, 0.60, sat=0.75),
    'waterskin': make_pbr('Waterskin', f'{CC0}/brown_leather_diff.jpg', f'{CC0}/brown_leather_nor.jpg',
                          f'{CC0}/brown_leather_rough.jpg', (0.58, 0.36, 0.22), 0.58, 2.2, 0.35, sat=0.95),
    'sandstone': make_pbr('Sandstone', f'{CC0}/rock_boulder_dry_diff.jpg', f'{CC0}/rock_boulder_dry_nor.jpg',
                          f'{CC0}/rock_boulder_dry_rough.jpg', (1.18, 0.92, 0.64), 0.92, 1.4, 0.75, sat=0.88),
    'quern': make_pbr('QuernStone', f'{CC0}/rock_boulder_dry_diff.jpg', f'{CC0}/rock_boulder_dry_nor.jpg',
                      f'{CC0}/rock_boulder_dry_rough.jpg', (0.86, 0.78, 0.68), 0.82, 2.2, 0.55, sat=0.55),
    'hearthstone': make_pbr('HearthStone', f'{CC0}/rock_boulder_dry_diff.jpg', f'{CC0}/rock_boulder_dry_nor.jpg',
                            f'{CC0}/rock_boulder_dry_rough.jpg', (0.55, 0.45, 0.36), 0.94, 2.0, 0.70, sat=0.65),
    'charcoal': make_pbr('Charcoal', None, None, None, (0.04, 0.035, 0.032), 0.95, 1.0, 0.65),
    'ash': make_pbr('Ash', None, None, None, (0.28, 0.26, 0.24), 0.98, 1.0, 0.40),
    'cord': make_pbr('Cord', f'{CC0}/hessian_230_diff.jpg', f'{CC0}/hessian_230_nor.jpg',
                     f'{CC0}/hessian_230_rough.jpg', (0.82, 0.68, 0.48), 0.95, 6.0, 0.55, sat=0.85),
    'straw': make_pbr('Straw', f'{CC0}/hessian_230_diff.jpg', f'{CC0}/hessian_230_nor.jpg',
                      f'{CC0}/hessian_230_rough.jpg', (1.25, 1.02, 0.58), 0.92, 4.5, 0.40, sat=0.90),
    'egg': make_pbr('OstrichEgg', None, None, None, (0.78, 0.72, 0.58), 0.42, 1.0, 0.15),
    'flint': make_pbr('Flint', None, None, None, (0.16, 0.15, 0.14), 0.38, 1.0, 0.35),
    'sand': make_pbr('DesertSand', f'{TEX_ENV}/T_Coastal_Sand_Diff.jpg', f'{TEX_ENV}/T_Coastal_Sand_Norm.jpg',
                     f'{TEX_ENV}/T_Coastal_Sand_Rough.jpg', (1.10, 0.88, 0.62), 0.95, 0.55, 0.35, sat=0.85),
}

def pick_mat(name):
    if name.startswith(('Post', 'Beam', 'Raft', 'Fork', 'Spear')): return M['wood']
    if name.startswith('Wood'): return M['firewood']
    if name.startswith('Roof'): return M['hide_roof']
    if name.startswith(('SideSkin', 'Roll')): return M['hide_side']
    if name.startswith('Bed'): return M['pelt']
    if name.startswith('Skin'): return M['waterskin']
    if name.startswith(('Wall', 'Chink', 'Foot', 'Hold', 'Rubble', 'Nest')): return M['sandstone']
    if name.startswith(('Quern', 'Muller')): return M['quern']
    if name.startswith('Hearth'): return M['hearthstone']
    if name.startswith('Char'): return M['charcoal']
    if name.startswith('Ash'): return M['ash']
    if name.startswith(('Rope', 'Thong', 'Lace', 'Stopper')): return M['cord']
    if name.startswith('Straw'): return M['straw']
    if name.startswith('Egg'): return M['egg']
    if name.startswith('Point'): return M['flint']
    if name == 'Sand': return M['sand']
    return M['sandstone']

for o in bpy.data.objects:
    if o.type == 'MESH':
        o.data.materials.clear()
        o.data.materials.append(pick_mat(o.name))

# ---- Textured 4-view Cycles GPU preview (with sand ground)
sc = bpy.context.scene
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.58, 0.66, 0.78, 1.0)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.65
sun = bpy.data.lights.new("s", 'SUN'); sun.energy = 4.2; sun.angle = 0.025
sun.color = (1.0, 0.93, 0.82)
so = bpy.data.objects.new("s", sun); sc.collection.objects.link(so)
so.rotation_euler = (math.radians(48), 0, math.radians(-38))

cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam)
sc.collection.objects.link(co); sc.camera = co
sc.render.engine = 'CYCLES'; sc.cycles.samples = 48; sc.cycles.use_denoising = True
try:
    p = bpy.context.preferences.addons['cycles'].preferences
    p.compute_device_type = 'OPTIX'; p.get_devices()
    for d in p.devices: d.use = d.type == 'OPTIX'
    sc.cycles.device = 'GPU'
except Exception as e:
    print("CPU fallback", e)

sc.render.resolution_x, sc.render.resolution_y = 900, 700
VIEW = 1.18
for name, pos, tgt, lens in (
    ("front",  (0.8, -7.2, 1.7),  (0, 0, 1.3), 45),
    ("back",   (-4.5, 5.4, 2.6),  (0, 0, 1.2), 45),
    ("aerial", (3.2, -3.6, 6.6),  (0, 0, 0.8), 45),
    ("close",  (1.5, -3.3, 1.0),  (0.2, -1.4, 0.65), 40),
):
    pos_v, tgt_v = Vector(pos) * VIEW, Vector(tgt) * VIEW
    co.location = pos_v; cam.lens = lens
    co.rotation_euler = (tgt_v - pos_v).to_track_quat('-Z', 'Y').to_euler()
    sc.render.filepath = os.path.join(HERE, f"tex_{name}.png")
    bpy.ops.render.render(write_still=True)

sheet = np.zeros((1400, 1800, 4), np.float32)
for i, n in enumerate(['front', 'back', 'aerial', 'close']):
    im = bpy.data.images.load(os.path.join(HERE, f'tex_{n}.png'))
    px = np.empty(900 * 700 * 4, np.float32); im.pixels.foreach_get(px)
    y, x = (1 - i // 2) * 700, (i % 2) * 900
    sheet[y:y + 700, x:x + 900] = px.reshape(700, 900, 4)
s = bpy.data.images.new('tex_sheet', 1800, 1400, alpha=True)
s.pixels.foreach_set(sheet.ravel())
s.filepath_raw, s.file_format = os.path.join(HERE, 'tex_sheet.png'), 'PNG'
s.save()
print("TEX_PREVIEW_OK")

# ---- Remove preview-only Sand skirt, camera, lights, and join dwelling for UE5 export
for o in list(bpy.data.objects):
    if o.name == 'Sand' or o.type in ('CAMERA', 'LIGHT'):
        bpy.data.objects.remove(o, do_unlink=True)

meshes = [o for o in bpy.data.objects if o.type == 'MESH']
bpy.ops.object.select_all(action='DESELECT')
for o in meshes:
    o.select_set(True)
    bpy.context.view_layer.objects.active = o
    for mod in list(o.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)

bpy.ops.object.select_all(action='DESELECT')
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
bpy.ops.object.join()
hero = bpy.context.object
hero.name = 'SM_Prop_DesertDwelling'
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# Unique non-overlapping UVs
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.002)
bpy.ops.uv.pack_islands(margin=0.002)
bpy.ops.object.mode_set(mode='OBJECT')

# Bake 2048x2048 D, R, N (DirectX), AO
sc.cycles.samples = 24
SIZE = 2048
images = {}
for key, kind, is_data in (('D', 'DIFFUSE', False), ('R', 'ROUGHNESS', True), ('N', 'NORMAL', True), ('AO', 'AO', True)):
    img = bpy.data.images.new(f'T_DesertDwelling_{key}', SIZE, SIZE, alpha=False)
    if is_data:
        img.colorspace_settings.name = 'Non-Color'
    for m in hero.data.materials:
        node = m.node_tree.nodes.new('ShaderNodeTexImage')
        node.image = img
        m.node_tree.nodes.active = node
    extra = dict(pass_filter={'COLOR'}) if kind == 'DIFFUSE' else {}
    bpy.ops.object.bake(type=kind, margin=4, **extra)
    if key == 'N':
        px = np.empty(SIZE * SIZE * 4, np.float32)
        img.pixels.foreach_get(px)
        px[1::4] = 1.0 - px[1::4]  # OpenGL -> DirectX normal green flip
        img.pixels.foreach_set(px)
    img.filepath_raw = os.path.join(HERE, f'T_DesertDwelling_{key}.png')
    img.file_format = 'PNG'
    img.save()
    images[key] = img
    print(f"BAKED_{key}")

# Wire single baked PBR material for clean UE5 export
final = bpy.data.materials.new('M_DesertDwelling')
final.use_nodes = True
n, links = final.node_tree.nodes, final.node_tree.links
bsdf = n['Principled BSDF']
def add_t(key):
    t = n.new('ShaderNodeTexImage'); t.image = images[key]; return t
links.new(add_t('D').outputs[0], bsdf.inputs['Base Color'])
links.new(add_t('R').outputs[0], bsdf.inputs['Roughness'])
split, join, inv, nmap = n.new('ShaderNodeSeparateColor'), n.new('ShaderNodeCombineColor'), n.new('ShaderNodeInvert'), n.new('ShaderNodeNormalMap')
links.new(add_t('N').outputs[0], split.inputs[0]); links.new(split.outputs[1], inv.inputs['Color'])
links.new(split.outputs[0], join.inputs[0]); links.new(inv.outputs[0], join.inputs[1]); links.new(split.outputs[2], join.inputs[2])
links.new(join.outputs[0], nmap.inputs['Color']); links.new(nmap.outputs[0], bsdf.inputs['Normal'])
hero.data.materials.clear()
hero.data.materials.append(final)
for p in hero.data.polygons:
    p.material_index = 0

fbx_path = os.path.join(HERE, 'SM_Prop_DesertDwelling.fbx')
bpy.ops.export_scene.fbx(filepath=fbx_path, use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE')
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'Desert.blend'))
print("TRIS", sum(len(p.vertices) - 2 for p in hero.data.polygons))
print("DESERT_EXPORT_OK")
