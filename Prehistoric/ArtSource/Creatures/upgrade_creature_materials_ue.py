"""Create M_CreatureFurSSS (subtle warm SSS + physical Fresnel grazing fur/hide rim sheen)
and reparent all rigged creature hide/fur MaterialInstanceConstants to it.
Safe to run with -nullrhi (materials compile cleanly on game load)."""
import unreal

tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary

CREATURES = (
    'Bear', 'Boar', 'Crocodile', 'Deer', 'Goose', 'Hare',
    'Hyena', 'Ibex', 'Lioness', 'Porcupine', 'Sabertooth', 'Wolf',
)
SKIP_WORDS = ('antler', 'ivory', 'quill', 'eye', 'horn', 'claw', 'tooth', 'teeth', 'saddle')
MASTER_DIR = '/Game/Animals/Rigged/Materials'
MASTER_NAME = 'M_CreatureFurSSS'
MASTER_PATH = f'{MASTER_DIR}/{MASTER_NAME}'

if eal.does_asset_exist(MASTER_PATH):
    eal.delete_asset(MASTER_PATH)

m = tools.create_asset(MASTER_NAME, MASTER_DIR, unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_SUBSURFACE)
m.set_editor_property('used_with_skeletal_mesh', True)

# DiffuseColorMap parameter (matches existing MaterialInstanceConstant parameter name)
tex = mel.create_material_expression(m, unreal.MaterialExpressionTextureSampleParameter2D, -900, 0)
tex.set_editor_property('parameter_name', 'DiffuseColorMap')

# Physical grazing Fresnel (exponent 4.5, F0 0.04) for natural fur/hide backlight separation
fres = mel.create_material_expression(m, unreal.MaterialExpressionFresnel, -900, 320)
fres.set_editor_property('exponent', 4.5)
fres.set_editor_property('base_reflect_fraction', 0.04)

# Subtle grazing rim lift: BaseColor = Diffuse + Fresnel * (Diffuse * 0.25 + warm_grazing)
rim_scale = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -900, 520)
rim_scale.set_editor_property('r', 0.22)
rim_mul_tex = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -640, 140)
mel.connect_material_expressions(tex, 'RGB', rim_mul_tex, 'A')
mel.connect_material_expressions(rim_scale, '', rim_mul_tex, 'B')

rim_add_warm = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -640, 320)
rim_add_warm.set_editor_property('constant', unreal.LinearColor(0.035, 0.028, 0.022, 1.0))
rim_color = mel.create_material_expression(m, unreal.MaterialExpressionAdd, -420, 200)
mel.connect_material_expressions(rim_mul_tex, '', rim_color, 'A')
mel.connect_material_expressions(rim_add_warm, '', rim_color, 'B')

rim_fres = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -240, 260)
mel.connect_material_expressions(rim_color, '', rim_fres, 'A')
mel.connect_material_expressions(fres, '', rim_fres, 'B')

final_base = mel.create_material_expression(m, unreal.MaterialExpressionAdd, -80, 40)
mel.connect_material_expressions(tex, 'RGB', final_base, 'A')
mel.connect_material_expressions(rim_fres, '', final_base, 'B')
mel.connect_material_property(final_base, '', unreal.MaterialProperty.MP_BASE_COLOR)

# Roughness: natural matte fur (0.84) with slightly smoother grazing hair-tip sheen (0.64)
r_front = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -480, 460)
r_front.set_editor_property('r', 0.84)
r_edge = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -480, 560)
r_edge.set_editor_property('r', 0.64)
r_lerp = mel.create_material_expression(m, unreal.MaterialExpressionLinearInterpolate, -240, 480)
mel.connect_material_expressions(r_front, '', r_lerp, 'A')
mel.connect_material_expressions(r_edge, '', r_lerp, 'B')
mel.connect_material_expressions(fres, '', r_lerp, 'Alpha')
mel.connect_material_property(r_lerp, '', unreal.MaterialProperty.MP_ROUGHNESS)

# Subsurface color: warm organic skin/ear scatter tinted by the creature's own hide texture
sss_tint = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -640, 680)
sss_tint.set_editor_property('constant', unreal.LinearColor(0.38, 0.14, 0.08, 1.0))
sss_mul = mel.create_material_expression(m, unreal.MaterialExpressionMultiply, -320, 680)
mel.connect_material_expressions(tex, 'RGB', sss_mul, 'A')
mel.connect_material_expressions(sss_tint, '', sss_mul, 'B')
mel.connect_material_property(sss_mul, '', unreal.MaterialProperty.MP_SUBSURFACE_COLOR)

# Subsurface opacity (scatter depth): subtle, realistic for thin skin/ears
sss_op = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -320, 840)
sss_op.set_editor_property('r', 0.35)
mel.connect_material_property(sss_op, '', unreal.MaterialProperty.MP_OPACITY)

eal.save_loaded_asset(m, only_if_is_dirty=False)
unreal.log_warning(f'CREATURE_MAT_SSS_FRESNEL created {MASTER_PATH}')

# Reparent all rigged creature hide/fur MaterialInstanceConstants to M_CreatureFurSSS
reparented = set()
for key in CREATURES:
    obj = unreal.load_asset(f'/Game/Animals/Rigged/{key}/SK_{key}')
    if not isinstance(obj, unreal.SkeletalMesh):
        continue
    for slot in obj.get_editor_property('materials'):
        mi = slot.get_editor_property('material_interface')
        if not isinstance(mi, unreal.MaterialInstanceConstant):
            continue
        p = mi.get_path_name()
        if p in reparented:
            continue
        if any(w in mi.get_name().lower() for w in SKIP_WORDS):
            continue
        mi.set_editor_property('parent', m)
        eal.save_loaded_asset(mi, only_if_is_dirty=False)
        reparented.add(p)
        unreal.log_warning(f'CREATURE_MAT_SSS_FRESNEL reparented {mi.get_name()} -> {MASTER_NAME}')

unreal.log_warning(f'CREATURE_MAT_SSS_FRESNEL done: {len(reparented)} creature materials upgraded')
