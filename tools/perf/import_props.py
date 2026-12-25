# Imports the Poly Haven glTF scans that are not in the project yet and writes their stats.
import unreal, os, glob
SRC = "/home/oumar/Sapien/Prehistoric/ArtSource/RealisticProps"
DST = "/Game/Environment/PropsRealistic"
at = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
for gltf in sorted(glob.glob(SRC + "/*/*_1k.gltf")):
    name = os.path.basename(os.path.dirname(gltf))
    if eal.does_directory_exist("%s/%s" % (DST, name)):
        continue
    t = unreal.AssetImportTask()
    t.filename, t.destination_path = gltf, "%s/%s" % (DST, name)
    t.automated, t.replace_existing, t.save = True, True, True
    at.import_asset_tasks([t])
    eal.save_directory("%s/%s" % (DST, name), False, True)
ar = unreal.AssetRegistryHelpers.get_asset_registry()
ar.scan_paths_synchronous([DST], True)
out = open("/tmp/props.txt", "w")
for a in ar.get_assets_by_path(DST, recursive=True):
    if str(a.asset_class_path.asset_name) != "StaticMesh":
        continue
    m = a.get_asset()
    b = m.get_bounding_box()
    s, mats = b.max - b.min, [x.get_editor_property("material_interface") for x in m.get_editor_property("static_materials")]
    out.write("%s tris=%d size=%.0f,%.0f,%.0f minz=%.0f nanite=%s blend=%s\n" % (
        a.package_name, m.get_num_triangles(0), s.x, s.y, s.z, b.min.z,
        m.get_editor_property("nanite_settings").get_editor_property("enabled"),
        ",".join(str(x.get_blend_mode()).split(".")[-1].split(":")[0] for x in mats if x)))
