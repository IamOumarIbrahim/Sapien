"""Imports the cutscene parents and voices. Run with -run=pythonscript -AllowCommandletRendering."""
import unreal, os, glob
HERE = os.path.dirname(os.path.abspath(__file__))
unreal.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
tools, eal, mel = unreal.AssetToolsHelpers.get_asset_tools(), unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
ROOT = '/Game/Cinematics/Intro'

def node(m, cls, x, y, **props):
    n = mel.create_material_expression(m, cls, x, y)
    for k, v in props.items(): n.set_editor_property(k, v)
    return n

def texture(name, path=None, normal=False):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = path or f'{HERE}/tex/{name}.png', f'{ROOT}/Textures', name
    t.automated, t.save, t.replace_existing = True, True, True
    tools.import_asset_tasks([t])
    tex = unreal.load_asset(f'{ROOT}/Textures/{name}')
    if normal:
        tex.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP)
        tex.set_editor_property('srgb', False)
        eal.save_loaded_asset(tex)
    return tex


def material(name, tex=None, colour=(.5, .5, .5), tint=1.0, rough=.8, masked=False, glow=0.0, normal=None, sss=None, tile=1.0, spec=.3):
    """tex / normal: a name in tex/, or a Poly Haven stem in tex/ph."""
    m = tools.create_asset(name, f'{ROOT}/Materials', unreal.Material, unreal.MaterialFactoryNew())
    P = unreal.MaterialProperty

    def sample(source, x, y, is_normal=False):
        if source.startswith('PH:'):
            stem = source[3:] + ('_nor' if is_normal else '_diff')
            asset = texture('T_' + stem, f'{HERE}/tex/ph/{stem}.jpg', is_normal)
        else:
            asset = texture(source)
        n = node(m, unreal.MaterialExpressionTextureSample, x, y, texture=asset)
        if is_normal:
            n.set_editor_property('sampler_type', unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        if tile != 1.0:
            uv = node(m, unreal.MaterialExpressionTextureCoordinate, x - 250, y, u_tiling=tile, v_tiling=tile)
            mel.connect_material_expressions(uv, '', n, 'UVs')
        return n

    if tex:
        src = sample(tex, -700, 0)
        out = node(m, unreal.MaterialExpressionMultiply, -350, 0, const_b=tint)
        mel.connect_material_expressions(src, 'RGB', out, 'A')
    else:
        out = node(m, unreal.MaterialExpressionConstant3Vector, -350, 0, constant=unreal.LinearColor(*colour, 1))
    mel.connect_material_property(out, '', P.MP_BASE_COLOR)
    mel.connect_material_property(node(m, unreal.MaterialExpressionConstant, -300, 250, r=rough), '', P.MP_ROUGHNESS)
    mel.connect_material_property(node(m, unreal.MaterialExpressionConstant, -300, 320, r=spec), '', P.MP_SPECULAR)
    if normal:
        mel.connect_material_property(sample(normal, -700, 500, True), 'RGB', P.MP_NORMAL)
    if sss:
        m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_SUBSURFACE)
        mel.connect_material_property(node(m, unreal.MaterialExpressionConstant3Vector, -350, 650, constant=unreal.LinearColor(*sss, 1)), '', P.MP_SUBSURFACE_COLOR)
        mel.connect_material_property(node(m, unreal.MaterialExpressionConstant, -300, 750, r=.55), '', P.MP_OPACITY)
    if glow:
        e = node(m, unreal.MaterialExpressionConstant3Vector, -350, 400, constant=unreal.LinearColor(glow, glow * .28, glow * .03, 1))
        mel.connect_material_property(e, '', P.MP_EMISSIVE_COLOR)
        m.set_editor_property('used_with_instanced_static_meshes', True)
    if masked:
        m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_MASKED)
        m.set_editor_property('opacity_mask_clip_value', .3)
        mel.connect_material_property(src, 'A', P.MP_OPACITY_MASK)
    m.set_editor_property('two_sided', True); m.set_editor_property('used_with_skeletal_mesh', True)
    mel.recompile_material(m); eal.save_loaded_asset(m); return m


def effect(name, code, blend):
    """An unlit, see-through effect drawn by a few lines of HLSL: rgb is the light, a the cover."""
    m = tools.create_asset(name, f'{ROOT}/Materials', unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property('blend_mode', blend)
    m.set_editor_property('two_sided', True)
    uv = node(m, unreal.MaterialExpressionTextureCoordinate, -900, 0)
    time = node(m, unreal.MaterialExpressionTime, -900, 150)
    where = node(m, unreal.MaterialExpressionObjectPositionWS, -900, 300)
    custom = node(m, unreal.MaterialExpressionCustom, -500, 0)
    inputs = []
    for n in ('UV', 'T', 'P'):
        i = unreal.CustomInput(); i.set_editor_property('input_name', n); inputs.append(i)
    custom.set_editor_property('inputs', inputs)
    custom.set_editor_property('output_type', unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    custom.set_editor_property('code', NOISE + code)
    for src, pin in ((uv, 'UV'), (time, 'T'), (where, 'P')):
        mel.connect_material_expressions(src, '', custom, pin)
    for mask, prop, y in (('rgb', unreal.MaterialProperty.MP_EMISSIVE_COLOR, 0), ('a', unreal.MaterialProperty.MP_OPACITY, 200)):
        c = node(m, unreal.MaterialExpressionComponentMask, -200, y, r=mask == 'rgb', g=mask == 'rgb', b=mask == 'rgb', a=mask == 'a')
        mel.connect_material_expressions(custom, '', c, '')
        mel.connect_material_property(c, '', prop)
    mel.recompile_material(m); eal.save_loaded_asset(m); return m


NOISE = """struct N {
    float h(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
    float v(float2 p) { float2 i = floor(p), f = frac(p); f = f*f*(3-2*f);
        return lerp(lerp(h(i), h(i+float2(1,0)), f.x), lerp(h(i+float2(0,1)), h(i+1), f.x), f.y); }
    float f(float2 p) { return v(p)*.55 + v(p*2.1)*.3 + v(p*4.3)*.15; }
} n;
float seed = frac(dot(P, float3(.0137, .0291, .0173))) * 37;
"""
FIRE = """float h = 1 - UV.y;
float2 q = float2(UV.x * 3.5 + seed, h * 2.6 - T * 2.4);
float warp = n.f(q) - .5;
float x = abs(UV.x - .5 + warp * .34 * (h + .15)) * 2;
float body = saturate((1 - x / max(.05, 1 - h)) * 1.5) * saturate((n.f(q * 1.7 + 9) * 1.5 - h * .95));
body *= smoothstep(0, .12, h);
float3 col = lerp(float3(.9, .08, .005), float3(1, .42, .05), saturate(body * 1.8));
col = lerp(col, float3(1, .82, .4), saturate(body * 2.2 - 1.1));
return float4(col * body * 22, saturate(body * 2));"""
SMOKE = """float2 c = UV - .5;
float fall = saturate(1 - length(c) * 2);
float d = n.f(UV * 3.5 + float2(seed, seed + T * .22)) * n.f(UV * 7 - float2(T * .1, -T * .35));
float a = saturate(fall * fall * d * 2.6) * .55;
return float4(lerp(float3(.022, .028, .045), float3(.16, .06, .02), saturate(UV.y * 1.6 - .8)), a);"""


eal.delete_directory(ROOT)
mats = {'M_W_Skin': material('M_W_Skin', 'T_W_Skin', tint=.85, rough=.62, spec=.2, sss=(.25, .05, .025)),
        'M_M_Skin': material('M_M_Skin', 'T_M_Skin', tint=.75, rough=.55),
        'M_Eye': material('M_Eye', 'T_Eye', rough=.05, spec=.5), 'M_Brow': material('M_Brow', 'T_Brow', tint=.3, masked=True),
        'M_Lash': material('M_Lash', 'T_Lash', tint=.2, masked=True), 'M_Teeth': material('M_Teeth', 'T_Teeth', tint=.55, rough=.25),
        'M_W_Hair': material('M_W_Hair', 'T_Strand_Hair', rough=.42, spec=.25),
        'M_M_Hair': material('M_M_Hair', 'T_M_Hair', tint=.3, rough=.55, masked=True),
        'M_Hide': material('M_Hide', 'PH:brown_leather', tint=.6, rough=.82, normal='PH:brown_leather', tile=1.6),
        'M_FurCard': material('M_FurCard', 'T_Strand_Collar', rough=.7, spec=.15),
        'M_Rope': material('M_Rope', 'PH:hessian_230', tint=.7, rough=.95, normal='PH:hessian_230', tile=5.0),
        'M_IntroBlood': material('M_IntroBlood', colour=(.06, .001, .001), rough=.2),
        'M_Wool': material('M_Wool', 'T_Wool', tint=.8, rough=1.0, spec=0.0),
        'M_WoolCard': material('M_WoolCard', 'T_Strand_Wool', rough=.75, spec=.06),
        'M_Ivory': material('M_Ivory', 'T_Ivory', tint=.55, rough=.6, spec=.25),
        'M_BeastEye': material('M_BeastEye', colour=(.012, .006, .003), rough=.18, spec=.3),
        'M_Mud': material('M_Mud', 'PH:brown_mud_03', tint=.7, rough=.7, normal='PH:brown_mud_03', tile=7.0)}
m = mats['M_Mud']                 # projected onto the terrain, fading out at the edges
m.set_editor_property('material_domain', unreal.MaterialDomain.MD_DEFERRED_DECAL)
m.set_editor_property('blend_mode', unreal.BlendMode.BLEND_TRANSLUCENT)
uv = node(m, unreal.MaterialExpressionTextureCoordinate, -900, 900)
edge = node(m, unreal.MaterialExpressionCustom, -500, 900)
i = unreal.CustomInput(); i.set_editor_property('input_name', 'UV')
edge.set_editor_property('inputs', [i])
edge.set_editor_property('output_type', unreal.CustomMaterialOutputType.CMOT_FLOAT1)
edge.set_editor_property('code', 'float2 c = UV - .5; float w = sin(UV.x*23)*sin(UV.y*17)*.06 + sin(UV.x*7+UV.y*11)*.05; return saturate((.48 - length(c) + w) * 5);')
mel.connect_material_expressions(uv, '', edge, 'UV')
mel.connect_material_property(edge, '', unreal.MaterialProperty.MP_OPACITY)
mel.recompile_material(m); eal.save_loaded_asset(m)
mats['M_Ember'] = material('M_Ember', colour=(.02, .004, 0), glow=40.0)
effect('M_Fire', FIRE, unreal.BlendMode.BLEND_ADDITIVE)
effect('M_Haze', SMOKE, unreal.BlendMode.BLEND_TRANSLUCENT)
for name in ('Mother', 'Father', 'Mammoth'):
    dest = f'{ROOT}/{name}'
    ui = unreal.FbxImportUI()
    for k, v in (('import_mesh', True), ('import_as_skeletal', True), ('mesh_type_to_import', unreal.FBXImportType.FBXIT_SKELETAL_MESH),
                 ('import_animations', True), ('import_materials', False), ('import_textures', False), ('create_physics_asset', False)):
        ui.set_editor_property(k, v)
    t = unreal.AssetImportTask()
    for k, v in (('filename', f'{HERE}/FBX/SK_{name}.fbx'), ('destination_path', dest), ('destination_name', f'SK_{name}'),
                 ('automated', True), ('save', True), ('options', ui), ('replace_existing', True)):
        t.set_editor_property(k, v)
    tools.import_asset_tasks([t])
    mesh = unreal.load_asset(f'{dest}/SK_{name}')
    slots = mesh.get_editor_property('materials')
    for s in slots:
        s.set_editor_property('material_interface', mats[str(s.get_editor_property('imported_material_slot_name'))])
    mesh.set_editor_property('materials', slots)
    eal.save_directory(dest, only_if_is_dirty=False)
    for a in eal.list_assets(dest):
        o = unreal.load_asset(a)
        unreal.log(f'INTRO asset {a} {o.get_class().get_name()}')
        if isinstance(o, unreal.AnimSequence) and not a.split('.')[-1] == f'SK_{name}_Anim':
            eal.rename_asset(a.split('.')[0], f'{dest}/SK_{name}_Anim')
    unreal.log(f'INTRO {name} extent {mesh.get_bounds().box_extent}')

for wav in sorted(glob.glob(f'{HERE}/wav/S_intro_*.wav')):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = wav, '/Game/Audio/Intro', os.path.basename(wav)[:-4]
    t.automated, t.save, t.replace_existing = True, True, True
    tools.import_asset_tasks([t])
