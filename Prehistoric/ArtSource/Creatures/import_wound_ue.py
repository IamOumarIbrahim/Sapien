"""Imports the deer wound meshes and builds their PBR material in /Game/Animals/Carcass."""
import unreal, os
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Carcass'); DEST = '/Game/Animals/Carcass'
unreal.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
tools = unreal.AssetToolsHelpers.get_asset_tools(); eal = unreal.EditorAssetLibrary; mel = unreal.MaterialEditingLibrary
def task(file, name, options=None):
    t = unreal.AssetImportTask()
    for k, v in (('filename', os.path.join(HERE, file)), ('destination_path', DEST), ('destination_name', name), ('automated', True), ('save', True), ('replace_existing', True)):
        t.set_editor_property(k, v)
    if options: t.set_editor_property('options', options)
    tools.import_asset_tasks([t]); return unreal.load_asset(f'{DEST}/{name}')
if eal.does_directory_exist(DEST): eal.delete_directory(DEST)
m = tools.create_asset('M_DeerWound', DEST, unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property('two_sided', True)
for i, (kind, prop) in enumerate((('Albedo', unreal.MaterialProperty.MP_BASE_COLOR), ('Roughness', unreal.MaterialProperty.MP_ROUGHNESS),
                                 ('Normal', unreal.MaterialProperty.MP_NORMAL), ('AO', unreal.MaterialProperty.MP_AMBIENT_OCCLUSION))):
    tex = task(f'T_DeerWound_{kind}.png', f'T_DeerWound_{kind}')
    node = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -400, i*260)
    if kind == 'Normal':
        tex.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_NORMALMAP); tex.set_editor_property('srgb', False)
        node.set_editor_property('sampler_type', unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
    elif kind != 'Albedo':
        tex.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_MASKS); tex.set_editor_property('srgb', False)
        node.set_editor_property('sampler_type', unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    node.set_editor_property('texture', tex); eal.save_loaded_asset(tex)
    mel.connect_material_property(node, 'RGB' if kind in ('Albedo', 'Normal') else 'R', prop)
try:
    mel.recompile_material(m)
except RuntimeError:   # -nullrhi: saved uncompiled, the game compiles it on first load
    unreal.log('CARCASS material saved without compiling')
eal.save_loaded_asset(m)
for name in ('SM_DeerWound_Full', 'SM_DeerWound_Empty'):
    ui = unreal.FbxImportUI()
    ui.set_editor_property('import_mesh', True); ui.set_editor_property('import_as_skeletal', False)
    ui.set_editor_property('mesh_type_to_import', unreal.FBXImportType.FBXIT_STATIC_MESH)
    ui.set_editor_property('import_materials', False); ui.set_editor_property('import_textures', False)
    mesh = task(f'{name}.fbx', name, ui)
    mesh.set_material(0, m); eal.save_loaded_asset(mesh)
    unreal.log(f'CARCASS {name} {mesh.get_bounds().origin} {mesh.get_bounds().box_extent}')
