# Imports the axe, spit and meat into /Game/Items. Meat gets Tint, Desat and Rough parameters for cooking.
import unreal, os
ROOT = os.path.dirname(os.path.abspath(__file__))
at = unreal.AssetToolsHelpers.get_asset_tools(); eal = unreal.EditorAssetLibrary; mel = unreal.MaterialEditingLibrary
P = unreal.MaterialProperty
for n in ("StoneAxe", "CookRack", "MeatSmall", "MeatMedium", "MeatLarge"):
    meat = n.startswith("Meat")
    dst = f"/Game/Items/{n}"; tasks = []
    def task(f, name, opts=None):
        t = unreal.AssetImportTask(); t.filename = f; t.destination_path = dst; t.destination_name = name
        t.replace_existing = True; t.automated = True; t.save = True
        if opts: t.options = opts
        tasks.append(t)
    o = unreal.FbxImportUI(); o.import_mesh = True; o.import_materials = False; o.import_textures = False; o.import_as_skeletal = False
    o.static_mesh_import_data.combine_meshes = True; o.static_mesh_import_data.auto_generate_collision = True
    task(f"{ROOT}/{n}/SM_Item_{n}.fbx", f"SM_Item_{n}", o)
    for s in ("D", "R", "N", "AO"): task(f"{ROOT}/{n}/textures/T_{n}_{s}.png", f"T_{n}_{s}")
    at.import_asset_tasks(tasks)
    mp = f"{dst}/M_{n}"
    mat = eal.load_asset(mp) if eal.does_asset_exist(mp) else at.create_asset(f"M_{n}", dst, unreal.Material, unreal.MaterialFactoryNew())
    mel.delete_all_material_expressions(mat)
    def node(cls, x, y): return mel.create_material_expression(mat, cls, x, y)
    tex = {}
    for i, s in enumerate(("D", "R", "N", "AO")):
        tx = eal.load_asset(f"{dst}/T_{n}_{s}")
        if s != "D":
            tx.set_editor_property("srgb", False)
            tx.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if s == "N" else unreal.TextureCompressionSettings.TC_MASKS)
            eal.save_loaded_asset(tx)
        e = node(unreal.MaterialExpressionTextureSample, -900, i * 260); e.texture = tx
        if s != "D": e.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL if s == "N" else unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        tex[s] = e
    mel.connect_material_property(tex["N"], "RGB", P.MP_NORMAL)
    mel.connect_material_property(tex["AO"], "R", P.MP_AMBIENT_OCCLUSION)
    if meat:
        desat = node(unreal.MaterialExpressionDesaturation, -500, 0)
        amount = node(unreal.MaterialExpressionScalarParameter, -700, 120); amount.set_editor_property("parameter_name", "Desat")
        mel.connect_material_expressions(tex["D"], "RGB", desat, "")
        mel.connect_material_expressions(amount, "", desat, "Fraction")
        tint = node(unreal.MaterialExpressionVectorParameter, -500, 180); tint.set_editor_property("parameter_name", "Tint")
        tint.set_editor_property("default_value", unreal.LinearColor(1, 1, 1, 1))
        mul = node(unreal.MaterialExpressionMultiply, -250, 0)
        mel.connect_material_expressions(desat, "", mul, "A"); mel.connect_material_expressions(tint, "", mul, "B")
        mel.connect_material_property(mul, "", P.MP_BASE_COLOR)
        rough = node(unreal.MaterialExpressionScalarParameter, -500, 420); rough.set_editor_property("parameter_name", "Rough")
        rough.set_editor_property("default_value", 0.35)
        mel.connect_material_property(rough, "", P.MP_ROUGHNESS)
    else:
        mel.connect_material_property(tex["D"], "RGB", P.MP_BASE_COLOR)
        mel.connect_material_property(tex["R"], "R", P.MP_ROUGHNESS)
    try: mel.recompile_material(mat)
    except RuntimeError: pass
    eal.save_loaded_asset(mat)
    sm = eal.load_asset(f"{dst}/SM_Item_{n}")
    sm.set_material(0, mat)
    if not meat:   # dynamic tinting stays on the plain render path
        ns = sm.get_editor_property("nanite_settings"); ns.enabled = True; sm.set_editor_property("nanite_settings", ns)
        mat.set_editor_property("used_with_nanite", True); eal.save_loaded_asset(mat)
    eal.save_loaded_asset(sm)
    b = sm.get_bounding_box(); z = b.max - b.min
    unreal.log_warning(f"SAPIEN_IMPORT {n} size_cm=({z.x:.1f},{z.y:.1f},{z.z:.1f}) min_z={b.min.z:.1f}")
