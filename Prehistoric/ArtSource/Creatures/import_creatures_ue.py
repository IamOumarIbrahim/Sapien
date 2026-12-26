"""Headless import of the rigged creatures into /Game/Animals/Rigged.
Run with -AllowCommandletRendering (not -NullRHI): new materials have to compile."""
import unreal, os
HERE = os.path.dirname(os.path.abspath(__file__))
unreal.SystemLibrary.execute_console_command(None, 'Interchange.FeatureFlags.Import.FBX 0')
tools = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
PACK = '/Game/Animals/Raw/Realistic_Animated_Pack/'
NEW = '/Game/Animals/Rigged/Materials'

def flat(name, rgb, rough):
    path = f'{NEW}/{name}'
    if eal.does_asset_exist(path): return unreal.load_asset(path)
    m = tools.create_asset(name, NEW, unreal.Material, unreal.MaterialFactoryNew())
    c = mel.create_material_expression(m, unreal.MaterialExpressionConstant3Vector, -300, 0); c.set_editor_property('constant', unreal.LinearColor(*rgb, 1))
    r = mel.create_material_expression(m, unreal.MaterialExpressionConstant, -300, 200); r.set_editor_property('r', rough)
    mel.connect_material_property(c, '', unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(r, '', unreal.MaterialProperty.MP_ROUGHNESS)
    m.set_editor_property('used_with_skeletal_mesh', True)
    mel.recompile_material(m); eal.save_loaded_asset(m); return m

made = {'M_Quill': flat('M_Quill', (.045, .032, .02), .45), 'M_Ivory': flat('M_Ivory', (.55, .46, .3), .35)}
insect = flat('M_Insect', (.015, .012, .008), .35)
if not insect.get_editor_property('used_with_instanced_static_meshes'):
    insect.set_editor_property('used_with_instanced_static_meshes', True); mel.recompile_material(insect); eal.save_loaded_asset(insect)

for f in sorted(os.listdir(os.path.join(HERE, 'FBX'))):
    key = f[3:-4]; dest = f'/Game/Animals/Rigged/{key}'
    # CREATURES=Deer,Wolf imports only those. Delete their Content folders first, or animations are skipped.
    if os.environ.get('CREATURES') and key not in os.environ['CREATURES'].split(','): continue
    if eal.does_directory_exist(dest): eal.delete_directory(dest)
    ui = unreal.FbxImportUI()
    ui.set_editor_property('import_mesh', True); ui.set_editor_property('import_as_skeletal', True)
    ui.set_editor_property('mesh_type_to_import', unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    ui.set_editor_property('import_animations', True); ui.set_editor_property('import_materials', False); ui.set_editor_property('import_textures', False)
    ui.set_editor_property('create_physics_asset', True)
    ui.skeletal_mesh_import_data.set_editor_property('normal_import_method', unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    t = unreal.AssetImportTask()
    for k, v in (('filename', os.path.join(HERE, 'FBX', f)), ('destination_path', dest), ('destination_name', f'SK_{key}'),
                 ('automated', True), ('save', True), ('options', ui), ('replace_existing', True)): t.set_editor_property(k, v)
    tools.import_asset_tasks([t])
    mesh = unreal.load_asset(f'{dest}/SK_{key}')
    mats = mesh.get_editor_property('materials'); out = []
    for m in mats:
        slot = str(m.get_editor_property('imported_material_slot_name'))
        asset = made.get(slot) or unreal.load_asset(PACK + slot.replace('.', '_'))
        if asset:
            m.set_editor_property('material_interface', asset)
            base = asset.get_base_material()
            if not base.get_editor_property('used_with_skeletal_mesh'):
                base.set_editor_property('used_with_skeletal_mesh', True); mel.recompile_material(base); eal.save_loaded_asset(base)
        out.append(m); unreal.log(f'CREATURE {key} slot {slot} -> {asset.get_name() if asset else None}')
    mesh.set_editor_property('materials', out)
    eal.save_directory(dest, only_if_is_dirty=False)
    b = mesh.get_bounds()
    unreal.log(f'CREATURE {key} extent {b.box_extent} origin {b.origin}')
    for a in eal.list_assets(dest):
        o = unreal.load_asset(a)
        eal.save_loaded_asset(o, only_if_is_dirty=False)
        if isinstance(o, unreal.AnimSequence): unreal.log(f'CREATURE anim {o.get_name()} {o.get_play_length():.2f}')

for p in ['/Game/Animals/Raw/Anaconda/source/Anaconda_1_0', '/Game/Animals/Raw/Crab/source/Crab_1_0', '/Game/Animals/Raw/BullTrout/source/BullTrout1',
          '/Game/Animals/Raw/Megalodon/source/meg_recreateion', '/Game/Animals/Raw/Manta/source/MANTA2']:
    m = unreal.load_asset(p); b = m.get_bounds()
    unreal.log(f'CREATURE raw {m.get_name()} extent {b.box_extent} origin {b.origin} mats ' +
               str([x.get_editor_property('material_interface').get_name() if x.get_editor_property('material_interface') else None for x in m.get_editor_property('materials')]))
