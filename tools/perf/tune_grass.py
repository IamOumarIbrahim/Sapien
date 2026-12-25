# Keeps thin grass blades from vanishing at a distance and lifts their colour towards the terrain's.
import unreal
eal, mel = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
ar = unreal.AssetRegistryHelpers.get_asset_registry()
ar.scan_paths_synchronous(["/Game/Environment/PropsRealistic"], True)
out = open("/tmp/grass.txt", "w")
for folder in ("grass_medium_01", "grass_medium_02", "weed_plant_02", "nettle_plant", "dandelion_01", "flower_gazania", "flower_ursinia", "shrub_03"):
    done = set()
    for a in ar.get_assets_by_path("/Game/Environment/PropsRealistic/" + folder, recursive=True):
        if str(a.asset_class_path.asset_name) != "StaticMesh":
            continue
        mesh = a.get_asset()
        ns = mesh.get_editor_property("nanite_settings")
        ns.set_editor_property("enabled", True)
        ns.set_editor_property("shape_preservation", unreal.NaniteShapePreservation.PRESERVE_AREA)
        mesh.set_editor_property("nanite_settings", ns)
        eal.save_loaded_asset(mesh, False)
        for slot in mesh.get_editor_property("static_materials"):
            mi = slot.get_editor_property("material_interface")
            if not isinstance(mi, unreal.MaterialInstanceConstant) or mi.get_name() in done:
                continue
            done.add(mi.get_name())
            names = [str(n) for n in mel.get_vector_parameter_names(mi)]
            key = next((n for n in names if "BaseColor" in n), None)
            if key:
                mel.set_material_instance_vector_parameter_value(mi, key, unreal.LinearColor(1.9, 1.75, 1.15, 1.0))
            mel.update_material_instance(mi); eal.save_loaded_asset(mi, False)
            out.write("%s %s %s\n" % (folder, mi.get_name(), names))
