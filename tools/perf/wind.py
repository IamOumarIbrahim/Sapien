# Creates the missing insect material and adds a light wind to tree leaves and ground cover.
import unreal
eal, mel = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
at = unreal.AssetToolsHelpers.get_asset_tools()
ar = unreal.AssetRegistryHelpers.get_asset_registry()
ar.scan_paths_synchronous(["/Game/Environment/PropsRealistic", "/Game/Animals/Rigged"], True)
P = unreal.MaterialProperty
out = open("/tmp/wind.txt", "w")

def new_material(folder, name):
    path = "%s/%s" % (folder, name)
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    return at.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())

def node(m, cls, x, y, **props):
    n = mel.create_material_expression(m, cls, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n

def add_wind(m, amplitude, height):
    """Sways vertices sideways, more the higher they are above the instance's pivot."""
    pos = node(m, unreal.MaterialExpressionWorldPosition, -900, 700)
    local = node(m, unreal.MaterialExpressionLocalPosition, -900, 850)
    time = node(m, unreal.MaterialExpressionTime, -900, 1000)
    code = node(m, unreal.MaterialExpressionCustom, -550, 800, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    inputs = []
    for n in ("WP", "LP", "T"):
        ci = unreal.CustomInput(); ci.set_editor_property("input_name", n); inputs.append(ci)
    code.set_editor_property("inputs", inputs)
    code.set_editor_property("code", """
float h = saturate(LP.z / %f);
float phase = WP.x * 0.004 + WP.y * 0.003;
float gust = 0.65 + 0.35 * sin(T * 0.45 + phase * 0.6);
float sway = sin(T * 1.7 + phase) + 0.35 * sin(T * 4.3 + WP.x * 0.05 + WP.z * 0.04);
return float3(1.0, 0.45, 0.0) * sway * gust * h * %f;
""" % (height, amplitude))
    mel.connect_material_expressions(pos, "", code, "WP"); mel.connect_material_expressions(local, "", code, "LP")
    mel.connect_material_expressions(time, "", code, "T")
    mel.connect_material_property(code, "", P.MP_WORLD_POSITION_OFFSET)

# insects
insect = new_material("/Game/Animals/Rigged/Materials", "M_Insect")
c = node(insect, unreal.MaterialExpressionConstant3Vector, -300, 0, constant=unreal.LinearColor(0.015, 0.012, 0.008, 1))
mel.connect_material_property(c, "", P.MP_BASE_COLOR)
insect.set_editor_property("used_with_instanced_static_meshes", True)
mel.recompile_material(insect); eal.save_loaded_asset(insect, False)

# tree leaves: the material is ours, so the wind is added to it directly
for name in ("M_Realistic_FirTwigs", "M_Realistic_IslandLeaves"):
    m = unreal.load_asset("/Game/Environment/PropsRealistic/Materials/" + name)
    add_wind(m, 4.0, 250.0)
    mel.recompile_material(m); eal.save_loaded_asset(m, False)
    out.write("wind " + name + "\n")

# ground cover: the scans use the engine's glTF material, so they get their own parent with wind
folder = "/Game/Environment/Crafted/Materials"
grass = new_material(folder, "M_GrassWind")
grass.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
grass.set_editor_property("two_sided", True)
grass.set_editor_property("opacity_mask_clip_value", 0.33)
done = {}
for asset in ("grass_medium_01", "grass_medium_02", "weed_plant_02", "nettle_plant", "dandelion_01"):
    for a in ar.get_assets_by_path("/Game/Environment/PropsRealistic/" + asset, recursive=True):
        if str(a.asset_class_path.asset_name) != "StaticMesh":
            continue
        mesh = a.get_asset()
        for i, slot in enumerate(mesh.get_editor_property("static_materials")):
            mi = slot.get_editor_property("material_interface")
            if mi.get_name() not in done:
                tex = mel.get_material_instance_texture_parameter_value(mi, "BaseColorTexture") if isinstance(mi, unreal.MaterialInstanceConstant) else None
                if not tex:
                    continue
                if not done:
                    s = node(grass, unreal.MaterialExpressionTextureSampleParameter2D, -550, -100, parameter_name="Albedo", texture=tex)
                    tint = node(grass, unreal.MaterialExpressionVectorParameter, -550, 150, parameter_name="Tint", default_value=unreal.LinearColor(1.9, 1.75, 1.15, 1))
                    mul = node(grass, unreal.MaterialExpressionMultiply, -250, -50)
                    mel.connect_material_expressions(s, "RGB", mul, "A"); mel.connect_material_expressions(tint, "", mul, "B")
                    mel.connect_material_property(mul, "", P.MP_BASE_COLOR)
                    mel.connect_material_property(s, "A", P.MP_OPACITY_MASK)
                    rough = node(grass, unreal.MaterialExpressionConstant, -250, 200, r=0.85)
                    mel.connect_material_property(rough, "", P.MP_ROUGHNESS)
                    up = node(grass, unreal.MaterialExpressionConstant3Vector, -250, 320, constant=unreal.LinearColor(0, 0, 1, 1))
                    grass.set_editor_property("tangent_space_normal", False)  # lit like the ground, so blades never go black
                    mel.connect_material_property(up, "", P.MP_NORMAL)
                    add_wind(grass, 2.5, 18.0)
                    grass.set_editor_property("used_with_nanite", True)
                    grass.set_editor_property("used_with_instanced_static_meshes", True)
                    mel.recompile_material(grass); eal.save_loaded_asset(grass, False)
                ni_path = "%s/MI_Wind_%s" % (folder, mi.get_name())
                ni = unreal.load_asset(ni_path) if eal.does_asset_exist(ni_path) else at.create_asset("MI_Wind_" + mi.get_name(), folder, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
                mel.set_material_instance_parent(ni, grass)
                mel.set_material_instance_texture_parameter_value(ni, "Albedo", tex)
                eal.save_loaded_asset(ni, False)
                done[mi.get_name()] = ni
            mesh.set_material(i, done[mi.get_name()])
        eal.save_loaded_asset(mesh, False)
out.write("grass %s\n" % sorted(done))
