import unreal
import os

at = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary

def import_fbx(src_path, dest_dir, asset_name):
    task = unreal.AssetImportTask()
    task.filename = src_path
    task.destination_path = dest_dir
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = True
    opts.import_textures = False
    opts.import_as_skeletal = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = True
    opts.static_mesh_import_data.build_nanite = False
    task.options = opts
    at.import_asset_tasks([task])

# 1. Import 4 Coastal v5 FBXs
coastal_src = "/home/oumar/Sapien/Prehistoric/ArtSource/Coastal"
for name in ["SM_Coastal_Ocean", "SM_Coastal_Beach", "SM_Coastal_Islands", "SM_Coastal_Desert"]:
    import_fbx(os.path.join(coastal_src, f"{name}.fbx"), "/Game/Environment/Coastal", name)

# 2. Import 12 Biome Props + 4 Prehistoric Traces
props_src = "/home/oumar/Sapien/Prehistoric/ArtSource/BiomeElements"
prop_names = [
    "SM_Prop_BasaltColumn", "SM_Prop_TalusBoulder", "SM_Prop_FumaroleVent", "SM_Prop_AlpineConifer",
    "SM_Prop_FallenLog", "SM_Prop_FernCluster", "SM_Prop_MushroomPatch", "SM_Prop_BerryBush",
    "SM_Prop_SeaStack", "SM_Prop_CoastalTree", "SM_Prop_DuneGrass", "SM_Prop_Driftwood",
]
trace_names = [
    "SM_Trace_MammothRibcage", "SM_Trace_FossilSlab", "SM_Trace_Trackway", "SM_Trace_GroundNest",
]
for name in prop_names:
    import_fbx(os.path.join(props_src, f"{name}.fbx"), "/Game/Environment/Props", name)
for name in trace_names:
    import_fbx(os.path.join(props_src, f"{name}.fbx"), "/Game/Environment/Traces", name)

# 3. Import 18 CC0 2K Poly Haven PBR Textures
tex_src = "/home/oumar/Sapien/Prehistoric/ArtSource/CC0_Textures"
tex_dest = "/Game/Environment/Materials/Textures"

def import_tex(fname, aname, kind="diff"):
    task = unreal.AssetImportTask()
    task.filename = os.path.join(tex_src, fname)
    task.destination_path = tex_dest
    task.destination_name = aname
    task.automated = True
    task.replace_existing = True
    task.save = True
    at.import_asset_tasks([task])
    t = unreal.load_asset(f"{tex_dest}/{aname}")
    if t:
        if kind == "norm":
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            t.set_editor_property("srgb", False)
        elif kind == "rough":
            t.set_editor_property("srgb", False)
        eal.save_loaded_asset(t)
    return t

prefixes = [
    "Highland_Snow", "Highland_Rock", "Highland_VolcanicAsh",
    "Temperate_Grass", "Temperate_ForestFloor", "Coastal_Sand",
]
T = {}
for p in prefixes:
    T[p] = {
        "diff":  import_tex(f"T_{p}_Diff.jpg",  f"T_{p}_Diff",  "diff"),
        "norm":  import_tex(f"T_{p}_Norm.jpg",  f"T_{p}_Norm",  "norm"),
        "rough": import_tex(f"T_{p}_Rough.jpg", f"T_{p}_Rough", "rough"),
    }

# 4. Terrain + water master materials (kept in their own script so they can be rebuilt alone)
mat_dir = "/Game/Environment/Materials"
import runpy
runpy.run_path(os.path.join(props_src, "build_terrain_materials_ue.py"))

# 5. Also create 6 single-biome PBR materials for landmarks (M_Biome_Snow, M_Biome_Rock, etc.)
for p in prefixes:
    sname = f"M_Biome_{p}"
    sfull = f"{mat_dir}/{sname}"
    if eal.does_asset_exist(sfull):
        eal.delete_asset(sfull)
    sm = at.create_asset(sname, mat_dir, unreal.Material, unreal.MaterialFactoryNew())
    swp = mel.create_material_expression(sm, unreal.MaterialExpressionWorldPosition, -720, 0)
    smk = mel.create_material_expression(sm, unreal.MaterialExpressionComponentMask, -540, 0)
    smk.set_editor_property("r", True); smk.set_editor_property("g", True); smk.set_editor_property("b", False); smk.set_editor_property("a", False)
    mel.connect_material_expressions(swp, "", smk, "")
    sc  = mel.create_material_expression(sm, unreal.MaterialExpressionConstant, -540, 120)
    sc.set_editor_property("r", 900.0)
    suv = mel.create_material_expression(sm, unreal.MaterialExpressionDivide, -380, 40)
    mel.connect_material_expressions(smk, "", suv, "A")
    mel.connect_material_expressions(sc, "", suv, "B")

    sd = mel.create_material_expression(sm, unreal.MaterialExpressionTextureSample, -180, -160)
    sd.texture = T[p]["diff"]
    mel.connect_material_expressions(suv, "", sd, "UVs")
    sn = mel.create_material_expression(sm, unreal.MaterialExpressionTextureSample, -180, 60)
    sn.texture = T[p]["norm"]
    sn.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
    mel.connect_material_expressions(suv, "", sn, "UVs")
    sr = mel.create_material_expression(sm, unreal.MaterialExpressionTextureSample, -180, 280)
    sr.texture = T[p]["rough"]
    sr.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    mel.connect_material_expressions(suv, "", sr, "UVs")

    mel.connect_material_property(sd, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(sn, "RGB", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(sr, "R",   unreal.MaterialProperty.MP_ROUGHNESS)
    eal.save_loaded_asset(sm)

print("BIOME_ASSETS_AND_PBR_MATERIALS_OK")
