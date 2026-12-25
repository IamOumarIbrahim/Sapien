import unreal, os

SRC_DIR = "/home/oumar/Sapien/Prehistoric/ArtSource/Weapons"
TEX_DIR = os.path.join(SRC_DIR, "Textures")

WEAPONS = [
    ("SM_Weapon_ThrowingStone",     False),
    ("SM_Weapon_FireHardenedSpear", False),
    ("SM_Weapon_FlintSpear",        False),
    ("SM_Weapon_BoneSpear",         False),
    ("SM_Weapon_SelfBow",           False),
    ("SM_Weapon_FlintArrow",        False),
    ("SM_Weapon_PoisonArrow",       False),
    ("SM_Weapon_FireArrow",         True),
    ("SM_Weapon_Sling",             False),
]

at = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary

# 1. Import all 9 FBXs
mesh_tasks = []
for name, _ in WEAPONS:
    t = unreal.AssetImportTask()
    t.filename = os.path.join(SRC_DIR, f"{name}.fbx")
    t.destination_path = "/Game/Weapons"
    t.destination_name = name
    t.replace_existing = True
    t.automated = True
    t.save = True
    opts = unreal.FbxImportUI()
    opts.import_mesh = True
    opts.import_materials = False
    opts.import_textures = False
    opts.static_mesh_import_data.combine_meshes = True
    opts.static_mesh_import_data.auto_generate_collision = True
    t.options = opts
    mesh_tasks.append(t)

# 2. Import all 28 baked PBR PNGs
tex_tasks = []
for name, has_emit in WEAPONS:
    suffixes = ["BaseColor", "Roughness", "Normal"] + (["Emissive"] if has_emit else [])
    for suf in suffixes:
        tname = f"T_{name}_{suf}"
        t = unreal.AssetImportTask()
        t.filename = os.path.join(TEX_DIR, f"{tname}.png")
        t.destination_path = "/Game/Weapons/Textures"
        t.destination_name = tname
        t.replace_existing = True
        t.automated = True
        t.save = True
        tex_tasks.append(t)

at.import_asset_tasks(mesh_tasks + tex_tasks)

# 3. Configure linear/normal texture compression + build 9 PBR materials + assign to meshes
for name, has_emit in WEAPONS:
    t_diff = eal.load_asset(f"/Game/Weapons/Textures/T_{name}_BaseColor")
    t_rough = eal.load_asset(f"/Game/Weapons/Textures/T_{name}_Roughness")
    t_norm = eal.load_asset(f"/Game/Weapons/Textures/T_{name}_Normal")
    t_emit = eal.load_asset(f"/Game/Weapons/Textures/T_{name}_Emissive") if has_emit else None

    if t_rough:
        t_rough.set_editor_property("srgb", False)
        t_rough.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        eal.save_asset(t_rough.get_path_name())
    if t_norm:
        t_norm.set_editor_property("srgb", False)
        t_norm.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        eal.save_asset(t_norm.get_path_name())

    mat_name = f"M_{name}"
    mat_pkg = "/Game/Weapons/Materials"
    mat_full = f"{mat_pkg}/{mat_name}"
    if eal.does_asset_exist(mat_full):
        eal.delete_asset(mat_full)
    mat = at.create_asset(mat_name, mat_pkg, unreal.Material, unreal.MaterialFactoryNew())

    if t_diff:
        n_diff = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, -200)
        n_diff.texture = t_diff
        mel.connect_material_property(n_diff, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)

    if t_rough:
        n_rough = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, 40)
        n_rough.texture = t_rough
        n_rough.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        mel.connect_material_property(n_rough, "R", unreal.MaterialProperty.MP_ROUGHNESS)

    if t_norm:
        n_norm = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, 280)
        n_norm.texture = t_norm
        n_norm.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)
        mel.connect_material_property(n_norm, "RGB", unreal.MaterialProperty.MP_NORMAL)

    if t_emit:
        n_emit = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -380, 520)
        n_emit.texture = t_emit
        n_mul = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -140, 520)
        n_boost = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -320, 620)
        n_boost.r = 4.0
        mel.connect_material_expressions(n_emit, "RGB", n_mul, "A")
        mel.connect_material_expressions(n_boost, "", n_mul, "B")
        mel.connect_material_property(n_mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)

    eal.save_asset(mat_full)

    sm_path = f"/Game/Weapons/{name}"
    sm = eal.load_asset(sm_path)
    if sm:
        sm.set_material(0, mat)
        b = sm.get_bounding_box()
        sz = b.max - b.min
        eal.save_asset(sm_path)
        print(f"UE5_WEAPON_OK {name:28s}: size=({sz.x:.1f}, {sz.y:.1f}, {sz.z:.1f}) cm")

print("ALL_9_WEAPONS_UE5_IMPORTED")
