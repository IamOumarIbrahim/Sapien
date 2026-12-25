"""Headless UE5 importer for baked Dwelling props: imports FBX + D/R/N(DirectX)/AO and wires M_<Name>."""
import os, sys, unreal

NAME = os.environ.get("SAPIEN_DWELLING_NAME", "DesertDwelling")
SRC_DIR = os.environ.get("SAPIEN_DWELLING_SRC", "/home/oumar/Sapien/ReviewAssets/Dwellings/Desert")
DEST = f"/Game/Props/{NAME}"

at = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary

def imp_tex(path, asset_name, kind):
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = DEST
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    at.import_asset_tasks([task])
    t = unreal.load_asset(f"{DEST}/{asset_name}")
    if kind == "N":
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("srgb", False)
    elif kind in ("R", "AO"):
        t.set_editor_property("srgb", False)
    eal.save_loaded_asset(t, False)
    return t

tex = {}
for k in ("D", "R", "N", "AO"):
    tex[k] = imp_tex(os.path.join(SRC_DIR, f"T_{NAME}_{k}.png"), f"T_{NAME}_{k}", k)

mat_path = f"{DEST}/M_{NAME}"
if eal.does_asset_exist(mat_path):
    eal.delete_asset(mat_path)
mat = at.create_asset(f"M_{NAME}", DEST, unreal.Material, unreal.MaterialFactoryNew())

S = unreal.MaterialSamplerType
P = unreal.MaterialProperty
def samp(k, y, st):
    n = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -480, y)
    n.texture = tex[k]
    n.sampler_type = st
    return n

td = samp("D", -260, S.SAMPLERTYPE_COLOR)
tr = samp("R",   40, S.SAMPLERTYPE_LINEAR_COLOR)
tn = samp("N",  320, S.SAMPLERTYPE_NORMAL)
tao = samp("AO", 600, S.SAMPLERTYPE_LINEAR_COLOR)

mel.connect_material_property(td, "RGB", P.MP_BASE_COLOR)
mel.connect_material_property(tr, "R", P.MP_ROUGHNESS)
mel.connect_material_property(tn, "RGB", P.MP_NORMAL)
mel.connect_material_property(tao, "R", P.MP_AMBIENT_OCCLUSION)
mat.set_editor_property("used_with_nanite", True)
mat.set_editor_property("used_with_instanced_static_meshes", True)
eal.save_loaded_asset(mat, False)

mesh_name = f"SM_Prop_{NAME}"
mesh_path = f"{DEST}/{mesh_name}"
if eal.does_asset_exist(mesh_path):
    eal.delete_asset(mesh_path)

opts = unreal.FbxImportUI()
opts.import_mesh = True
opts.import_textures = False
opts.import_materials = False
opts.import_as_skeletal = False
opts.static_mesh_import_data.combine_meshes = True
opts.static_mesh_import_data.auto_generate_collision = False

task = unreal.AssetImportTask()
task.filename = os.path.join(SRC_DIR, f"{mesh_name}.fbx")
task.destination_path = DEST
task.destination_name = mesh_name
task.automated = True
task.replace_existing = True
task.save = True
task.options = opts
at.import_asset_tasks([task])

mesh = unreal.load_asset(mesh_path)
for i in range(len(mesh.get_editor_property("static_materials"))):
    mesh.set_material(i, mat)
ns = mesh.get_editor_property("nanite_settings")
ns.set_editor_property("enabled", True)
mesh.set_editor_property("nanite_settings", ns)
mesh.get_editor_property("body_setup").set_editor_property(
    "collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE
)
eal.save_loaded_asset(mesh, False)
b = mesh.get_bounding_box()
print(f"DWELLING_IMPORT_OK {mesh_path} size={[round(v,1) for v in (b.max - b.min).to_tuple()]} minz={b.min.z:.1f}")
