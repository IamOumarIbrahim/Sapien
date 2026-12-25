import os
import unreal

SRC_DIR = "/home/oumar/Sapien/Prehistoric/ArtSource/Temperate"
DEST_PATH = "/Game/Environment/Temperate"

NAMES = [
    "SM_Temperate_Valleys",
    "SM_Temperate_Forest",
    "SM_Temperate_FertileLand",
    "SM_Temperate_River",
    "SM_Temperate_LakePond",
    "SM_Temperate_Waterfall",
    "SM_Temperate_Caves",
]

tasks = []
for name in NAMES:
    fbx_path = os.path.join(SRC_DIR, f"{name}.fbx")
    if not os.path.isfile(fbx_path):
        raise RuntimeError(f"Missing FBX: {fbx_path}")
    task = unreal.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = DEST_PATH
    task.destination_name = name
    task.replace_existing = True
    task.automated = True
    task.save = True

    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_textures = False
    opts.import_materials = False
    opts.import_as_skeletal = False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = False
    opts.static_mesh_import_data.import_uniform_scale = 1.0
    task.options = opts
    tasks.append(task)

unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)

for name in NAMES:
    asset_path = f"{DEST_PATH}/{name}"
    mesh = unreal.EditorAssetLibrary.load_asset(asset_path)
    if not mesh:
        raise RuntimeError(f"Failed to load imported mesh: {asset_path}")
    body_setup = mesh.get_editor_property("body_setup")
    if body_setup:
        body_setup.set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    unreal.EditorAssetLibrary.save_asset(asset_path, only_if_is_dirty=False)
    unreal.log(f"Imported & saved {asset_path} (ComplexAsSimple collision)")

unreal.log("TEMPERATE_V5_IMPORT_OK")
