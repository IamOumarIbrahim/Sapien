# import_humans_ue.py - imports ReviewAssets/Humans/Tribes/* as skeletal meshes into /Game/Characters/Tribes/<Name>
import unreal, os, glob
ROOT = "/home/oumar/Sapien/ReviewAssets/Humans/Tribes"
at = unreal.AssetToolsHelpers.get_asset_tools(); eal = unreal.EditorAssetLibrary; mel = unreal.MaterialEditingLibrary
MP = unreal.MaterialProperty
TINT = ((.16,.085,.04),(.09,.048,.025),(.04,.028,.022),(.022,.018,.016))
CC0 = ROOT + "/../hair_cc0"
TONE = {l.split()[0]: int(l.split()[4]) for l in open(ROOT + "/../roster.sh") if l.startswith(("Highland_", "Temperate_", "Coastal_"))}

def run(f, dst, name, opts=None):
    t = unreal.AssetImportTask(); t.filename = f; t.destination_path = dst; t.destination_name = name
    t.replace_existing = True; t.automated = True; t.save = True
    if opts: t.options = opts
    at.import_asset_tasks([t])

def material(dst, name):
    p = f"{dst}/{name}"
    if eal.does_asset_exist(p): eal.delete_asset(p)
    m = at.create_asset(name, dst, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("used_with_skeletal_mesh", True)
    return m

def node(m, cls, x, y, **props):
    e = mel.create_material_expression(m, cls, x, y)
    for k, v in props.items(): e.set_editor_property(k, v)
    return e

def flat(dst, name, rgb, rough):
    m = material(dst, name)
    c = node(m, unreal.MaterialExpressionConstant3Vector, -300, 0, constant=unreal.LinearColor(*rgb, 1))
    r = node(m, unreal.MaterialExpressionConstant, -300, 200, r=rough)
    mel.connect_material_property(c, "", MP.MP_BASE_COLOR); mel.connect_material_property(r, "", MP.MP_ROUGHNESS)
    mel.recompile_material(m); eal.save_loaded_asset(m); return m

def wind(m, amount):
    """World position offset: vertex colour R (how loose) x MPC_Weather.Wind x gusts. Centimetres."""
    mpc = eal.load_asset("/Game/Environment/Weather/MPC_Weather")
    vc = node(m, unreal.MaterialExpressionVertexColor, -900, 700)
    w = node(m, unreal.MaterialExpressionCollectionParameter, -900, 850, collection=mpc, parameter_name="Wind")
    wp = node(m, unreal.MaterialExpressionWorldPosition, -900, 950)
    t = node(m, unreal.MaterialExpressionTime, -900, 1050)
    c = node(m, unreal.MaterialExpressionCustom, -500, 800, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
             code="float ph=T*4.3+dot(WP,float3(.045,.031,.06)); float gust=.6+.4*sin(T*.9+WP.x*.004);\n"
                  "float push=max(W,0)*gust; float flap=sin(ph)+.4*sin(ph*2.3);\n"
                  "return float3(1,.35,0)*(L*L)*push*A*(.6+.5*flap) + float3(0,0,1)*(L*L)*push*A*.18*flap;")
    ins = []
    for n_ in ("L", "W", "WP", "T", "A"):
        i = unreal.CustomInput(); i.set_editor_property("input_name", n_); ins.append(i)
    c.set_editor_property("inputs", ins)
    amp = node(m, unreal.MaterialExpressionScalarParameter, -900, 1150, parameter_name="SwayCm", default_value=float(amount))
    for src, out, dst_pin in ((vc, "R", "L"), (w, "", "W"), (wp, "", "WP"), (t, "", "T"), (amp, "", "A")):
        mel.connect_material_expressions(src, out, c, dst_pin)
    mel.connect_material_property(c, "", MP.MP_WORLD_POSITION_OFFSET)

def hair_card(dst, name, kind, asset, tone):
    folder = {"Hair": "hair", "Eyebrows": "eyebrows", "Eyelashes": "eyelashes"}[kind]
    d = f"{CC0}/{folder}/{asset}"
    png = next(os.path.normpath(os.path.join(d, l.split()[1])) for l in open(f"{d}/{asset}.mhmat") if l.startswith("diffuseTexture"))
    tdst = "/Game/Characters/Tribes/Shared"; tn = "T_" + os.path.splitext(os.path.basename(png))[0]
    if not eal.does_asset_exist(f"{tdst}/{tn}"): run(png, tdst, tn)
    m = material(dst, name)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("opacity_mask_clip_value", .3)
    tx = node(m, unreal.MaterialExpressionTextureSample, -600, 0, texture=eal.load_asset(f"{tdst}/{tn}"))
    tint = node(m, unreal.MaterialExpressionConstant3Vector, -600, 250, constant=unreal.LinearColor(*[v * 1.0 for v in TINT[tone]], 1))
    mul = node(m, unreal.MaterialExpressionMultiply, -300, 100)
    mel.connect_material_expressions(tx, "RGB", mul, "A"); mel.connect_material_expressions(tint, "", mul, "B")
    rough = node(m, unreal.MaterialExpressionConstant, -300, 300, r=.55)
    mel.connect_material_property(mul, "", MP.MP_BASE_COLOR); mel.connect_material_property(tx, "A", MP.MP_OPACITY_MASK)
    mel.connect_material_property(rough, "", MP.MP_ROUGHNESS)
    if kind == "Hair": wind(m, 3.0)
    mel.recompile_material(m); eal.save_loaded_asset(m); return m

def baked(dst, n, part):
    m = material(dst, f"M_{n}_{part}")
    for i, (s, out, prop) in enumerate((("D", "RGB", MP.MP_BASE_COLOR), ("R", "R", MP.MP_ROUGHNESS), ("N", "RGB", MP.MP_NORMAL))):
        tn = f"T_{n}_{part}_{s}"
        run(f"{ROOT}/{n}/textures/{tn}.png", dst, tn)
        tx = eal.load_asset(f"{dst}/{tn}")
        if s != "D":
            tx.set_editor_property("srgb", False)
            tx.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if s == "N" else unreal.TextureCompressionSettings.TC_MASKS)
            eal.save_loaded_asset(tx)
        e = mel.create_material_expression(m, unreal.MaterialExpressionTextureSample, -400, i * 260); e.texture = tx
        if s != "D": e.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL if s == "N" else unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        mel.connect_material_property(e, out, prop)
    if part == "Attire":
        m.set_editor_property("two_sided", True); wind(m, 6.0)
    mel.recompile_material(m); eal.save_loaded_asset(m); return m

for d in sorted(glob.glob(ROOT + "/*_*")):
    n = os.path.basename(d); dst = f"/Game/Characters/Tribes/{n}"
    o = unreal.FbxImportUI(); o.import_mesh = True; o.import_as_skeletal = True; o.import_materials = False; o.import_textures = False
    o.import_animations = False; o.create_physics_asset = True
    o.mesh_type_to_import = unreal.FBXImportType.FBXIT_SKELETAL_MESH
    o.skeletal_mesh_import_data.set_editor_property("vertex_color_import_option", unreal.VertexColorImportOption.REPLACE)
    run(f"{d}/SK_{n}.fbx", dst, f"SK_{n}", o)
    sk = eal.load_asset(f"{dst}/SK_{n}")
    if not isinstance(sk, unreal.SkeletalMesh):
        unreal.log_error(f"SAPIEN_HUMAN FAIL {n}"); continue
    mats = {"Skin": baked(dst, n, "Skin"), "Attire": baked(dst, n, "Attire"),
            "Eye": flat(dst, f"M_{n}_Eye", (.035, .018, .008), .08)}
    slots = sk.get_editor_property("materials"); new = []
    for s in slots:
        slot = str(s.get_editor_property("material_slot_name"))
        parts = slot.split("_hair_")
        if len(parts) == 2:
            kind, asset = parts[1].split("_", 1); asset = asset.split(".")[0]
            s.set_editor_property("material_interface", hair_card(dst, f"M_{n}_{kind}", kind, asset, TONE[n]))
        else:
            key = next((k for k in mats if slot.split(".")[0].endswith(k)), None)
            if key: s.set_editor_property("material_interface", mats[key])
            else: unreal.log_error(f"SAPIEN_HUMAN {n} unmatched slot {slot}")
        new.append(s)
    sk.set_editor_property("materials", new); eal.save_loaded_asset(sk)
    try:
        unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem).regenerate_lod(sk, 4)
        eal.save_loaded_asset(sk)
    except Exception as ex:
        unreal.log_warning(f"SAPIEN_HUMAN {n} no LODs: {ex}")
    eal.save_directory(dst)
    b = sk.get_bounds(); e = b.box_extent; c = b.origin
    unreal.log_warning(f"SAPIEN_HUMAN {n} slots={len(new)} height_cm={2*e.z:.0f} min_z={c.z-e.z:.1f}")
