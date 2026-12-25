"""Creates the underwater post-process material and makes the water sheet visible from below.
Run with -run=pythonscript -AllowCommandletRendering."""
import unreal
mel = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
DIR = '/Game/Environment/Materials'
path = DIR + '/M_Underwater'
if eal.does_asset_exist(path):
    m = unreal.load_asset(path); mel.delete_all_material_expressions(m)
else:
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset('M_Underwater', DIR, unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property('material_domain', unreal.MaterialDomain.MD_POST_PROCESS)

def node(cls, x, y, **props):
    n = mel.create_material_expression(m, cls, x, y)
    for k, v in props.items(): n.set_editor_property(k, v)
    return n

def custom(x, y, code, names, out):
    inputs = []
    for name in names:
        i = unreal.CustomInput(); i.set_editor_property('input_name', name); inputs.append(i)
    return node(unreal.MaterialExpressionCustom, x, y, code=code, inputs=inputs, output_type=out)

screen = node(unreal.MaterialExpressionScreenPosition, -1100, 0)
time = node(unreal.MaterialExpressionTime, -1100, 120)
wobble = custom(-850, 0, 'return UV + float2(sin(UV.y*38+T*2.1), cos(UV.x*31+T*1.7))*0.0035;', ['UV', 'T'], unreal.CustomMaterialOutputType.CMOT_FLOAT2)
mel.connect_material_expressions(screen, 'ViewportUV', wobble, 'UV'); mel.connect_material_expressions(time, '', wobble, 'T')
colour = node(unreal.MaterialExpressionSceneTexture, -600, 0, scene_texture_id=unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
mel.connect_material_expressions(wobble, '', colour, 'UVs')
depth = node(unreal.MaterialExpressionSceneTexture, -600, 200, scene_texture_id=unreal.SceneTextureId.PPI_SCENE_DEPTH)
world = node(unreal.MaterialExpressionWorldPosition, -600, 400)
light = node(unreal.MaterialExpressionScalarParameter, -600, 550, parameter_name='Light', default_value=1.0)
mix = custom(-200, 100, '''float f = 1 - exp(-D.r / 700);
float2 p = W.xy * 0.02;
float k = pow(abs(sin(p.x + sin(p.y*0.85 + T)) * sin(p.y*1.05 + sin(p.x*0.75 - T))), 6);
float3 near = C.rgb * float3(0.42, 0.78, 0.86) * (1 + k * 1.2 * L * (1 - f));
return lerp(near, float3(0.012, 0.085, 0.11) * L, f);''', ['C', 'D', 'W', 'T', 'L'], unreal.CustomMaterialOutputType.CMOT_FLOAT3)
for src, pin, dst in ((colour, 'Color', 'C'), (depth, 'Color', 'D'), (world, '', 'W'), (time, '', 'T'), (light, '', 'L')):
    mel.connect_material_expressions(src, pin, mix, dst)
mel.connect_material_property(mix, '', unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.recompile_material(m); eal.save_loaded_asset(m)

water = unreal.load_asset(DIR + '/M_Terrain_Water')
water.set_editor_property('two_sided', True)
mel.recompile_material(water); eal.save_loaded_asset(water)
unreal.log('UNDERWATER done')
