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

# 4. Build World-Aligned Master Multi-Biome PBR Terrain Material (M_Terrain_BiomeBlend)
mat_dir = "/Game/Environment/Materials"
mat_name = "M_Terrain_BiomeBlend"
full_mat = f"{mat_dir}/{mat_name}"
if eal.does_asset_exist(full_mat):
    eal.delete_asset(full_mat)
mat = at.create_asset(mat_name, mat_dir, unreal.Material, unreal.MaterialFactoryNew())

def const(val, x, y):
    n = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, x, y)
    n.set_editor_property("r", float(val))
    return n

def op(cls, a, b, x, y, a_out="", b_out=""):
    n = mel.create_material_expression(mat, cls, x, y)
    mel.connect_material_expressions(a, a_out, n, "A")
    mel.connect_material_expressions(b, b_out, n, "B")
    return n

def lerp(a, b, alpha, x, y, a_out="", b_out=""):
    n = mel.create_material_expression(mat, unreal.MaterialExpressionLinearInterpolate, x, y)
    mel.connect_material_expressions(a, a_out, n, "A")
    mel.connect_material_expressions(b, b_out, n, "B")
    mel.connect_material_expressions(alpha, "", n, "Alpha")
    return n

def sstep(vmin, vmax, val, x, y):
    n = mel.create_material_expression(mat, unreal.MaterialExpressionSmoothStep, x, y)
    mel.connect_material_expressions(const(vmin, x-160, y-40), "", n, "Min")
    mel.connect_material_expressions(const(vmax, x-160, y+40), "", n, "Max")
    mel.connect_material_expressions(val, "", n, "Value")
    return n

def mask(src, r, g, b, x, y):
    n = mel.create_material_expression(mat, unreal.MaterialExpressionComponentMask, x, y)
    n.set_editor_property("r", r); n.set_editor_property("g", g); n.set_editor_property("b", b); n.set_editor_property("a", False)
    mel.connect_material_expressions(src, "", n, "")
    return n

# World position & normal
wpos = mel.create_material_expression(mat, unreal.MaterialExpressionWorldPosition, -1800, 0)
wx   = mask(wpos, True,  False, False, -1600, -200)
wy   = mask(wpos, False, True,  False, -1600, -100)
wz   = mask(wpos, False, False, True,  -1600,    0)
wxy  = mask(wpos, True,  True,  False, -1600,  140)

wnrm = mel.create_material_expression(mat, unreal.MaterialExpressionVertexNormalWS, -1800, 320)
wnz  = mask(wnrm, False, False, True, -1600, 320)

# Dual-scale world-aligned UVs (near crisp 8.5 m + macro 34 m anti-tiling!)
uv_near = op(unreal.MaterialExpressionDivide, wxy, const(850.0,  -1500, 220), -1360, 140)
uv_far  = op(unreal.MaterialExpressionDivide, wxy, const(3400.0, -1500, 280), -1360, 240)

def sample_pbr(prefix, y_row):
    d1 = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -1100, y_row)
    d1.texture = T[prefix]["diff"]
    mel.connect_material_expressions(uv_near, "", d1, "UVs")
    d2 = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -1100, y_row+160)
    d2.texture = T[prefix]["diff"]
    mel.connect_material_expressions(uv_far, "", d2, "UVs")
    diff = lerp(d1, d2, const(0.32, -980, y_row+220), -860, y_row+60, "RGB", "RGB")

    n1 = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -1100, y_row+320)
    n1.texture = T[prefix]["norm"]
    n1.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
    mel.connect_material_expressions(uv_near, "", n1, "UVs")

    r1 = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -1100, y_row+480)
    r1.texture = T[prefix]["rough"]
    r1.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    mel.connect_material_expressions(uv_near, "", r1, "UVs")
    return diff, n1, r1

d_snow,  n_snow,  r_snow  = sample_pbr("Highland_Snow",         -1800)
d_rock,  n_rock,  r_rock  = sample_pbr("Highland_Rock",         -1100)
d_ash,   n_ash,   r_ash   = sample_pbr("Highland_VolcanicAsh",   -400)
d_grass, n_grass, r_grass = sample_pbr("Temperate_Grass",         300)
d_floor, n_floor, r_floor = sample_pbr("Temperate_ForestFloor",  1000)
d_sand,  n_sand,  r_sand  = sample_pbr("Coastal_Sand",           1700)

# Masks:
# 1. Steep rock slope mask (slopes steeper than ~32 deg get crisp rock face!)
m_steep = mel.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -900, -2100)
mel.connect_material_expressions(sstep(0.62, 0.86, wnz, -1120, -2100), "", m_steep, "")

# 2. Highland snow elevation mask (above Z = 2200 cm / 22 m)
m_snow = sstep(2000.0, 3800.0, wz, -1120, -2260)

# 3. Volcanic ash/basalt radial zone around HL_Volcano (-48000, +9800, radius 16000 cm)
vx = op(unreal.MaterialExpressionSubtract, wx, const(-48000.0, -1420, -2420), -1280, -2420)
vy = op(unreal.MaterialExpressionSubtract, wy, const(  9800.0, -1420, -2340), -1280, -2340)
vdist2 = op(unreal.MaterialExpressionAdd,
            op(unreal.MaterialExpressionMultiply, vx, vx, -1120, -2440),
            op(unreal.MaterialExpressionMultiply, vy, vy, -1120, -2360), -980, -2400)
m_volc_inv = sstep(9000.0*9000.0, 18500.0*18500.0, vdist2, -820, -2400)
m_volc = mel.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -640, -2400)
mel.connect_material_expressions(m_volc_inv, "", m_volc, "")

# 4. Temperate valley/forest-floor low-elevation mask (Z < 1400 cm)
m_low_inv = sstep(500.0, 1700.0, wz, -1120, -1950)
m_low = mel.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -900, -1950)
mel.connect_material_expressions(m_low_inv, "", m_low, "")

# 5. Biome X transitions: Highland (X < -18000) -> Temperate (-18000..+18000) -> Coastal (X > +18000)
m_high_inv = sstep(-24000.0, -11000.0, wx, -1120, -2560)
m_high = mel.create_material_expression(mat, unreal.MaterialExpressionOneMinus, -900, -2560)
mel.connect_material_expressions(m_high_inv, "", m_high, "")
m_coast = sstep(14000.0, 29000.0, wx, -1120, -2680)

def blend_channel(c_snow, c_rock, c_ash, c_grass, c_floor, c_sand, y_base, out_pin=""):
    # Highland: rock + snow on high peaks + volcanic ash near volcano
    hl1 = lerp(c_rock, c_snow, m_snow, -420, y_base, out_pin, out_pin)
    hl2 = lerp(hl1, c_ash, m_volc, -220, y_base, "", out_pin)
    # Temperate: rolling grass + rich forest floor in lowlands + rock on steep cliffs
    tm1 = lerp(c_grass, c_floor, m_low, -420, y_base+200, out_pin, out_pin)
    tm2 = lerp(tm1, c_rock, m_steep, -220, y_base+200, "", out_pin)
    # Coastal: warm beach/dune sand + rock on steep sea cliffs
    cs1 = lerp(c_sand, c_rock, m_steep, -220, y_base+400, out_pin, out_pin)
    # Combine biomes cleanly across X
    ht  = lerp(tm2, hl2, m_high,  40, y_base+100)
    all_b = lerp(ht, cs1, m_coast, 260, y_base+200)
    return all_b

final_diff  = blend_channel(d_snow, d_rock, d_ash, d_grass, d_floor, d_sand, -600, "")
final_norm  = blend_channel(n_snow, n_rock, n_ash, n_grass, n_floor, n_sand,  200, "RGB")
final_rough = blend_channel(r_snow, r_rock, r_ash, r_grass, r_floor, r_sand, 1000, "R")

mel.connect_material_property(final_diff,  "", unreal.MaterialProperty.MP_BASE_COLOR)
mel.connect_material_property(final_norm,  "", unreal.MaterialProperty.MP_NORMAL)
mel.connect_material_property(final_rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
eal.save_loaded_asset(mat)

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
