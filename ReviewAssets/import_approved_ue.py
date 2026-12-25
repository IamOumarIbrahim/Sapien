# import_approved_ue.py - imports approved review assets into /Game/Props/<Name>.  SAPIEN_ASSETS="HideTent,DryingRack"
import unreal, os
ROOT = "/home/oumar/Sapien/ReviewAssets"
at = unreal.AssetToolsHelpers.get_asset_tools(); eal = unreal.EditorAssetLibrary; mel = unreal.MaterialEditingLibrary
# entries: Name (my assets) or Name=CampLife/Folder
for entry in os.environ["SAPIEN_ASSETS"].split(","):
    n, _, camp = entry.partition("=")
    fbx = f"{ROOT}/{camp}/SM_{camp.split('/')[-1]}.fbx" if camp else f"{ROOT}/{n}/SM_Prop_{n}.fbx"
    tex = f"{ROOT}/{camp}/T_{camp.split('/')[-1]}" if camp else f"{ROOT}/{n}/textures/T_{n}"
    dst = f"/Game/Props/{n}"; tasks = []
    def task(f, name, opts=None):
        t = unreal.AssetImportTask(); t.filename = f; t.destination_path = dst; t.destination_name = name
        t.replace_existing = True; t.automated = True; t.save = True
        if opts: t.options = opts
        tasks.append(t)
    o = unreal.FbxImportUI(); o.import_mesh = True; o.import_materials = False; o.import_textures = False; o.import_as_skeletal = False
    o.static_mesh_import_data.combine_meshes = True; o.static_mesh_import_data.auto_generate_collision = False
    task(fbx, f"SM_Prop_{n}", o)
    for s in ("D", "R", "N", "AO"): task(f"{tex}_{s}.png", f"T_{n}_{s}")
    at.import_asset_tasks(tasks)
    mp = f"{dst}/M_{n}"
    if eal.does_asset_exist(mp): eal.delete_asset(mp)
    mat = at.create_asset(f"M_{n}", dst, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("used_with_nanite", True)
    for i, (s, out, prop) in enumerate((("D", "RGB", unreal.MaterialProperty.MP_BASE_COLOR), ("R", "R", unreal.MaterialProperty.MP_ROUGHNESS),
                                        ("N", "RGB", unreal.MaterialProperty.MP_NORMAL), ("AO", "R", unreal.MaterialProperty.MP_AMBIENT_OCCLUSION))):
        tx = eal.load_asset(f"{dst}/T_{n}_{s}")
        if s != "D":
            tx.set_editor_property("srgb", False)
            tx.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP if s == "N" else unreal.TextureCompressionSettings.TC_MASKS)
            eal.save_loaded_asset(tx)
        e = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -400, i*260); e.texture = tx
        if s != "D": e.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL if s == "N" else unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        mel.connect_material_property(e, out, prop)
    mel.recompile_material(mat); eal.save_loaded_asset(mat)
    sm = eal.load_asset(f"{dst}/SM_Prop_{n}")
    sm.set_material(0, mat)
    ns = sm.get_editor_property("nanite_settings"); ns.enabled = True; sm.set_editor_property("nanite_settings", ns)
    # walk-in shapes: collide with the real surface so the doorway stays open
    sm.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    eal.save_loaded_asset(sm)
    b = sm.get_bounding_box(); z = b.max - b.min
    unreal.log_warning(f"SAPIEN_IMPORT {n} size_cm=({z.x:.0f},{z.y:.0f},{z.z:.0f}) min_z={b.min.z:.1f}")
