# Imports the first-person arm rig, its clips, textures and materials. Run with the editor closed:
#   UnrealEditor-Cmd Sapien.uproject -run=pythonscript -script=import_fp_ue.py
import unreal, glob, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
OUT = ROOT + "/ReviewAssets/FirstPerson/out"; TRIBE = ROOT + "/ReviewAssets/Humans/Tribes/Temperate_Man_A/textures"
CC0 = ROOT + "/ReviewAssets/cc0"; DST = "/Game/Characters/FPArms"
at = unreal.AssetToolsHelpers.get_asset_tools(); eal = unreal.EditorAssetLibrary; mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")

def run(f, name, opts=None, dst=DST):
    t = unreal.AssetImportTask(); t.filename = f; t.destination_path = dst; t.destination_name = name
    t.replace_existing = True; t.automated = True; t.save = True
    if opts: t.options = opts
    at.import_asset_tasks([t])
    return unreal.load_asset(f"{dst}/{name}")
def options(mesh, skeleton=None):
    o = unreal.FbxImportUI(); o.import_materials = False; o.import_textures = False; o.create_physics_asset = False
    o.import_as_skeletal = True; o.import_mesh = mesh; o.import_animations = not mesh
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH if mesh else unreal.FBXImportType.FBXIT_ANIMATION
    if skeleton: o.skeleton = skeleton
    if mesh: o.skeletal_mesh_import_data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    return o

only_materials = bool(os.environ.get("FP_MATERIALS_ONLY"))
mesh = unreal.load_asset(f"{DST}/SK_FPArms") if only_materials else run(f"{OUT}/SK_FPArms.fbx", "SK_FPArms", options(True))
assert mesh, "mesh import failed"
if not only_materials:
    clips = sorted(glob.glob(f"{OUT}/A_FP_*.fbx"))
    for f in clips:
        name = os.path.basename(f)[:-4]
        assert run(f, name, options(False, mesh.skeleton)), name
    unreal.log(f"FPARMS imported {len(clips)} clips")

def tex(path, name, kind, flip=False):
    t = run(path, name)
    if kind == "N":
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP); t.set_editor_property("srgb", False)
        t.set_editor_property("flip_green_channel", flip)
    if kind == "R":
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS); t.set_editor_property("srgb", False)
    eal.save_loaded_asset(t); return t

def material(name):
    path = f"{DST}/{name}"
    m = unreal.load_asset(path) if eal.does_asset_exist(path) else at.create_asset(name, DST, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(m)
    m.set_editor_property("used_with_skeletal_mesh", True); return m
def node(m, cls, x, y, **props):
    e = mel.create_material_expression(m, cls, x, y)
    for k, v in props.items(): e.set_editor_property(k, v)
    return e
def sample(m, t, kind, y):
    return node(m, unreal.MaterialExpressionTextureSample, -900, y, texture=t, sampler_type={
        "D": unreal.MaterialSamplerType.SAMPLERTYPE_COLOR, "N": unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,
        "R": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS}[kind])
def const(m, v, y, x=-600): return node(m, unreal.MaterialExpressionConstant, x, y, r=v)
def done(m):
    mel.recompile_material(m); eal.save_loaded_asset(m); return m

def pbr(name, d, n, r, tint=None, rough=0.7):
    m = material(name)
    color = sample(m, d, "D", 0); out = (color, "RGB")
    if tint:
        c = node(m, unreal.MaterialExpressionConstant3Vector, -600, 120, constant=unreal.LinearColor(*tint, 1))
        mul = node(m, unreal.MaterialExpressionMultiply, -350, 0)
        mel.connect_material_expressions(color, "RGB", mul, "A"); mel.connect_material_expressions(c, "", mul, "B"); out = (mul, "")
    mel.connect_material_property(out[0], out[1], MP.MP_BASE_COLOR)
    if n: mel.connect_material_property(sample(m, n, "N", 300), "RGB", MP.MP_NORMAL)
    if r: mel.connect_material_property(sample(m, r, "R", 600), "R", MP.MP_ROUGHNESS)
    else: mel.connect_material_property(const(m, rough, 600), "", MP.MP_ROUGHNESS)
    return done(m)
def flat(name, rgb, rough):
    m = material(name)
    mel.connect_material_property(node(m, unreal.MaterialExpressionConstant3Vector, -400, 0, constant=unreal.LinearColor(*rgb, 1)), "", MP.MP_BASE_COLOR)
    mel.connect_material_property(const(m, rough, 200), "", MP.MP_ROUGHNESS)
    return done(m)

# ---------- skin: subsurface profile, grazing sheen from skin oil and sweat, wetness from water ----------
def skin():
    prof_path = f"{DST}/SSP_FPSkin"
    prof = unreal.load_asset(prof_path) if eal.does_asset_exist(prof_path) else at.create_asset("SSP_FPSkin", DST, unreal.SubsurfaceProfile, unreal.SubsurfaceProfileFactory())
    # brown skin, finger-sized geometry: a short, restrained red scatter (the engine default floods hands red)
    st = prof.get_editor_property("settings")
    C = unreal.LinearColor
    for k, v in (("surface_albedo", C(.42, .24, .16, 1)), ("mean_free_path_color", C(1.0, .42, .25, 1)),
                 ("mean_free_path_distance", .55), ("world_unit_scale", .1), ("tint", C(1, 1, 1, 1)),
                 ("boundary_color_bleed", C(.6, .4, .32, 1)), ("enable_burley", True),
                 ("transmission_tint_color", C(.6, .22, .14, 1))):
        try: st.set_editor_property(k, v)
        except Exception as ex: unreal.log_warning(f"FPARMS profile {k}: {ex}")
    prof.set_editor_property("settings", st)
    eal.save_loaded_asset(prof)
    d = tex(f"{TRIBE}/T_Temperate_Man_A_Skin_D.png", "T_FPArms_Skin_D", "D")
    n = tex(f"{TRIBE}/T_Temperate_Man_A_Skin_N.png", "T_FPArms_Skin_N", "N")
    r = tex(f"{TRIBE}/T_Temperate_Man_A_Skin_R.png", "T_FPArms_Skin_R", "R")
    m = material("M_FPArms_Skin")
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SUBSURFACE_PROFILE)
    m.set_editor_property("subsurface_profile", prof)
    color = sample(m, d, "D", -200); rough = sample(m, r, "R", 300)
    mel.connect_material_property(sample(m, n, "N", 100), "RGB", MP.MP_NORMAL)
    wet = node(m, unreal.MaterialExpressionScalarParameter, -900, 520, parameter_name="Wetness", default_value=0.08)
    fres = node(m, unreal.MaterialExpressionFresnel, -900, 700, exponent=4.0, base_reflect_fraction=0.02)
    def mul(a, ao, k, y):
        e = node(m, unreal.MaterialExpressionMultiply, -500, y, const_b=k); mel.connect_material_expressions(a, ao, e, "A"); return e
    def binary(cls, a, b, y):
        e = node(m, cls, -300, y); mel.connect_material_expressions(a, "", e, "A"); mel.connect_material_expressions(b, "", e, "B"); return e
    # wet skin is darker
    dark = node(m, unreal.MaterialExpressionLinearInterpolate, -300, -200, const_a=1.0, const_b=0.78)
    mel.connect_material_expressions(wet, "", dark, "Alpha")
    base = node(m, unreal.MaterialExpressionMultiply, -100, -200)
    mel.connect_material_expressions(color, "RGB", base, "A"); mel.connect_material_expressions(dark, "", base, "B")
    mel.connect_material_property(base, "", MP.MP_BASE_COLOR)
    # smoother at grazing angles (oil), smoother everywhere when wet
    sheen = binary(unreal.MaterialExpressionAdd, mul(fres, "", 0.16, 700), mul(wet, "", 0.28, 520), 600)
    sub = node(m, unreal.MaterialExpressionSubtract, -150, 350)
    mel.connect_material_expressions(rough, "R", sub, "A"); mel.connect_material_expressions(sheen, "", sub, "B")
    sat = node(m, unreal.MaterialExpressionSaturate, 0, 350); mel.connect_material_expressions(sub, "", sat, "")
    mel.connect_material_property(sat, "", MP.MP_ROUGHNESS)
    spec = node(m, unreal.MaterialExpressionAdd, -100, 750, const_b=0.35)
    mel.connect_material_expressions(binary(unreal.MaterialExpressionAdd, mul(fres, "", 0.14, 850), mul(wet, "", 0.15, 950), 850), "", spec, "A")
    mel.connect_material_property(spec, "", MP.MP_SPECULAR)
    mel.connect_material_property(const(m, 0.4, 1000), "", MP.MP_OPACITY)
    return done(m)

mats = {"Skin": skin()}
att = [tex(f"{TRIBE}/T_Temperate_Man_A_Attire_{k}.png", f"T_FPArms_Attire_{k}", k) for k in "DNR"]
mats["Attire"] = pbr("M_FPArms_Attire", *att)

def cc0(stem, label):
    return [tex(f"{CC0}/{stem}_diff.jpg", f"T_FPI_{label}_D", "D"), tex(f"{CC0}/{stem}_nor.jpg", f"T_FPI_{label}_N", "N", True),
            tex(f"{CC0}/{stem}_rough.jpg", f"T_FPI_{label}_R", "R")]
wood, rock, leather = cc0("bark_willow_02", "Wood"), cc0("rock_boulder_dry", "Flint"), cc0("brown_leather", "Leather")
mats["FPI_Wood"] = pbr("M_FPI_Wood", *wood, tint=(.95, .75, .55))
mats["FPI_Flint"] = pbr("M_FPI_Flint", *rock, tint=(.34, .33, .34))
mats["FPI_Wrap"] = pbr("M_FPI_Wrap", *leather, tint=(.9, .7, .5))
mats["FPI_Hide"] = pbr("M_FPI_Hide", *leather, tint=(1.0, .55, .42))
mats["FPI_Char"] = flat("M_FPI_Char", (.02, .012, .008), .85)
mats["FPI_Berry"] = flat("M_FPI_Berry", (.11, .004, .02), .25)
mats["FPI_Guts"] = flat("M_FPI_Guts", (.20, .022, .02), .42)
mats["FPI_Fat"] = flat("M_FPI_Fat", (.42, .24, .17), .38)
mats["FPI_Blood"] = flat("M_FPI_Blood", (.09, .004, .004), .2)
for w in ("BoneSpear", "FireArrow", "FireHardenedSpear", "FlintArrow", "FlintSpear", "PoisonArrow", "SelfBow", "Sling", "ThrowingStone"):
    t = [unreal.load_asset(f"/Game/Weapons/Textures/T_SM_Weapon_{w}_{k}") for k in ("BaseColor", "Normal", "Roughness")]
    assert all(t), w
    m = material(f"M_FPI_{w}")
    # reuse the world weapon textures exactly as they are set up
    for k, (asset, prop, out) in enumerate(zip(t, (MP.MP_BASE_COLOR, MP.MP_NORMAL, MP.MP_ROUGHNESS), ("RGB", "RGB", "R"))):
        e = node(m, unreal.MaterialExpressionTextureSample, -500, k * 300, texture=asset)
        if asset.get_editor_property("compression_settings") == unreal.TextureCompressionSettings.TC_NORMALMAP:
            st = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        elif asset.get_editor_property("compression_settings") == unreal.TextureCompressionSettings.TC_MASKS:
            st = unreal.MaterialSamplerType.SAMPLERTYPE_MASKS
        elif asset.get_editor_property("compression_settings") == unreal.TextureCompressionSettings.TC_GRAYSCALE:
            st = unreal.MaterialSamplerType.SAMPLERTYPE_GRAYSCALE if asset.get_editor_property("srgb") else unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE
        else:
            st = unreal.MaterialSamplerType.SAMPLERTYPE_COLOR if asset.get_editor_property("srgb") else unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        e.set_editor_property("sampler_type", st)
        mel.connect_material_property(e, out, prop)
    mats[f"FPI_{w}"] = done(m)
knife = [unreal.load_asset(f"/Game/Props/FlintKnife/T_FlintKnife_{k}") for k in "DNR"]
mats["FPI_FlintKnife"] = pbr("M_FPI_FlintKnife", *knife)

new = unreal.Array(unreal.SkeletalMaterial)
for s in mesh.get_editor_property("materials"):
    n = str(s.get_editor_property("material_slot_name"))
    key = next((k for k in sorted(mats, key=len, reverse=True) if k in n), None)
    unreal.log(f"FPARMS slot {n} -> {key}")
    if key: s.set_editor_property("material_interface", mats[key])
    new.append(s)
mesh.set_editor_property("materials", new)
assert eal.save_loaded_asset(mesh, False), "mesh not saved"

# the eating and drinking arms get the same skin
consume = unreal.load_asset("/Game/Characters/FPConsume/SK_FPConsume")
new = unreal.Array(unreal.SkeletalMaterial)
for s in consume.get_editor_property("materials"):
    if "Skin" in str(s.get_editor_property("material_slot_name")): s.set_editor_property("material_interface", mats["Skin"])
    new.append(s)
consume.set_editor_property("materials", new)
eal.save_loaded_asset(consume, False)
for a in eal.list_assets(DST): eal.save_asset(a)
unreal.log("FPARMS import done")
