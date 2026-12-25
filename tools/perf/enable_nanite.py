# Turns on Nanite (with Preserve Area for foliage) for the meshes that had none.
import unreal
ar = unreal.AssetRegistryHelpers.get_asset_registry()
ar.scan_paths_synchronous(["/Game/Environment"], True)
base = "/Game/Environment/PropsRealistic/GameReady/"
trees = [base + "SM_Realistic_FirTree", base + "SM_Realistic_IslandTree"]
traces = ["/Game/Environment/Traces/SM_Trace_" + n for n in ("MammothRibcage", "FossilSlab", "Trackway", "GroundNest")]
out = open("/tmp/nanite.txt", "w")
for path in trees + traces:
    mesh = unreal.load_asset(path)
    ns = mesh.get_editor_property("nanite_settings")
    ns.set_editor_property("enabled", True)
    if path in trees:
        ns.set_editor_property("shape_preservation", unreal.NaniteShapePreservation.PRESERVE_AREA)
    mesh.set_editor_property("nanite_settings", ns)  # rebuilds the mesh
    for slot in mesh.get_editor_property("static_materials"):
        mat = slot.get_editor_property("material_interface").get_base_material()
        for flag in ("used_with_nanite", "used_with_instanced_static_meshes"):
            mat.set_editor_property(flag, True)
        unreal.MaterialEditingLibrary.recompile_material(mat)
        unreal.EditorAssetLibrary.save_loaded_asset(mat, False)
    unreal.EditorAssetLibrary.save_loaded_asset(mesh, False)
    out.write("%s nanite=%s\n" % (path, mesh.get_editor_property("nanite_settings").get_editor_property("enabled")))
