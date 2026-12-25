import unreal
ar = unreal.AssetRegistryHelpers.get_asset_registry()
OUT=open("/tmp/asset_stats.txt","w")
def log(s): OUT.write(s+"\n")
ar.scan_paths_synchronous(["/Game/Environment"], True)
for a in ar.get_assets_by_path("/Game/Environment", recursive=True):
    cls = str(a.asset_class_path.asset_name)
    if cls == "StaticMesh":
        m = a.get_asset()
        nl = m.get_num_lods()
        tris = [m.get_num_triangles(i) for i in range(nl)]
        ns = m.get_editor_property("nanite_settings").get_editor_property("enabled")
        mats = [s.get_editor_property("material_interface") for s in m.get_editor_property("static_materials")]
        log("MESH %s tris=%s nanite=%s mats=%s" % (a.package_name, tris, ns, [(x.get_name(), str(x.get_blend_mode()).split('.')[-1].split(':')[0], x.get_base_material().get_editor_property("two_sided")) for x in mats if x]))
    elif cls == "Texture2D":
        t = a.get_asset()
        log("TEX %s %dx%d vt=%s neverstream=%s" % (a.package_name, t.blueprint_get_size_x(), t.blueprint_get_size_y(), t.get_editor_property("virtual_texture_streaming"), t.get_editor_property("never_stream")))
