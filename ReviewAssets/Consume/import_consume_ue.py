# Imports the first-person arms, their two animations, materials and the eating/drinking sounds. Touches only its own assets.
import unreal, glob, os
ROOT = "/home/oumar/Sapien"; SRC = ROOT + "/ReviewAssets/Consume/out"; TRIBE = ROOT + "/ReviewAssets/Humans/Tribes/Temperate_Man_A/textures"
DST = "/Game/Characters/FPConsume"
at = unreal.AssetToolsHelpers.get_asset_tools(); eal = unreal.EditorAssetLibrary; mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
def run(f, dst, name, opts=None):
    t = unreal.AssetImportTask(); t.filename = f; t.destination_path = dst; t.destination_name = name
    t.replace_existing = True; t.automated = True; t.save = True
    if opts: t.options = opts
    at.import_asset_tasks([t])
    return unreal.load_asset(f"{dst}/{name}")
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
# to rebuild from scratch, remove Content/Characters/FPConsume while the editor is closed (deleting it here crashes the editor)

def options(mesh, skeleton=None):
    o = unreal.FbxImportUI(); o.import_materials = False; o.import_textures = False; o.create_physics_asset = False
    o.import_as_skeletal = True; o.import_mesh = mesh; o.import_animations = not mesh
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH if mesh else unreal.FBXImportType.FBXIT_ANIMATION
    if skeleton: o.skeleton = skeleton
    if mesh: o.skeletal_mesh_import_data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    return o
mesh = run(f"{SRC}/SK_FPConsume.fbx", DST, "SK_FPConsume", options(True))
assert mesh, "mesh import failed"
for clip in ("A_FP_Eat", "A_FP_Drink"):
    a = run(f"{SRC}/{clip}.fbx", DST, clip, options(False, mesh.skeleton))
    assert a, clip
    unreal.log(f"CONSUME {clip} length {a.get_editor_property('sequence_length')}")

def tex(path, name, kind):
    t = run(path, DST, name)
    if kind == "N":
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP); t.set_editor_property("srgb", False)
    if kind == "R":
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS); t.set_editor_property("srgb", False)
    eal.save_loaded_asset(t); return t
def material(name):
    m = at.create_asset(name, DST, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", True); return m
def pbr(name, prefix):
    m = material(name)
    for y, (kind, prop, out) in enumerate((("D", MP.MP_BASE_COLOR, "RGB"), ("N", MP.MP_NORMAL, "RGB"), ("R", MP.MP_ROUGHNESS, "R"))):
        t = tex(f"{prefix}_{kind}.png", f"{name.replace('M_', 'T_')}_{kind}", kind)
        e = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -400, y * 280)
        e.set_editor_property("texture", t)
        e.set_editor_property("sampler_type", {"D": unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, "N": unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, "R": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS}[kind])
        mel.connect_material_property(e, out, prop)
    mel.recompile_material(m); eal.save_loaded_asset(m); return m
mats = {"Skin": pbr("M_FP_Skin", f"{TRIBE}/T_Temperate_Man_A_Skin"), "Attire": pbr("M_FP_Attire", f"{TRIBE}/T_Temperate_Man_A_Attire"),
        "Meat": pbr("M_FP_Meat", f"{SRC}/T_FP_Meat")}
w = material("M_FP_Water"); w.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
w.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
w.set_editor_property("used_with_instanced_static_meshes", True)
for y, (val, prop) in enumerate((((.12, .18, .18), MP.MP_BASE_COLOR), (.04, MP.MP_ROUGHNESS), (.32, MP.MP_OPACITY), (.6, MP.MP_SPECULAR))):
    if isinstance(val, tuple):
        e = mel.create_material_expression(w, unreal.MaterialExpressionConstant3Vector, -300, y * 150); e.set_editor_property("constant", unreal.LinearColor(*val, 1))
    else:
        e = mel.create_material_expression(w, unreal.MaterialExpressionConstant, -300, y * 150); e.set_editor_property("r", val)
    mel.connect_material_property(e, "", prop)
mel.recompile_material(w); eal.save_loaded_asset(w); mats["Water"] = w

new = unreal.Array(unreal.SkeletalMaterial)
for s in mesh.get_editor_property("materials"):
    n = str(s.get_editor_property("material_slot_name"))
    key = next((k for k in mats if k in n), None)
    unreal.log(f"CONSUME slot {n} -> {key}")
    if key: s.set_editor_property("material_interface", mats[key])
    new.append(s)
mesh.set_editor_property("materials", new)
assert eal.save_loaded_asset(mesh, False), "mesh not saved"   # slot changes do not mark the mesh dirty
for a in eal.list_assets(DST): eal.save_asset(a)

tasks = []
for cue in ("eat_tear", "eat_chew", "swallow", "water_scoop", "drink_sip", "water_drip"):
    for wav in sorted(glob.glob(f"{ROOT}/Prehistoric/ArtSource/Audio/wav/S_{cue}_*.wav")):
        name = os.path.basename(wav)[:-4]
        assert run(wav, "/Game/Audio/SFX", name), name
unreal.log("CONSUME import done")
