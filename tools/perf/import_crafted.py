# Imports the hand-made props (ArtSource/CraftedProps) and makes scanned see-through leaves Nanite-safe.
import unreal, json
SRC = "/home/oumar/Sapien/Prehistoric/ArtSource/CraftedProps"
TEXD, MATD = "/Game/Environment/Crafted/Textures", "/Game/Environment/Crafted/Materials"
at = unreal.AssetToolsHelpers.get_asset_tools()
eal, mel = unreal.EditorAssetLibrary, unreal.MaterialEditingLibrary
out = open("/tmp/crafted.txt", "w")

def imp(path, dest, name):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = path, dest, name
    t.automated, t.replace_existing, t.save = True, True, True
    at.import_asset_tasks([t])
    return unreal.load_asset("%s/%s" % (dest, name))

tex = {}
for s in ("bone", "egg", "flint", "bark", "wood", "rock", "ash"):
    for kind in ("diff", "norm", "rough"):
        t = imp("%s/tex/%s_%s.jpg" % (SRC, s, kind), TEXD, "T_%s_%s" % (s, kind))
        if kind == "norm":
            t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            t.set_editor_property("flip_green_channel", True)   # sources are OpenGL, UE wants DirectX
        if kind != "diff":
            t.set_editor_property("srgb", False)
        eal.save_loaded_asset(t, False)
        tex[s, kind] = t

# one parent material, one instance per mesh slot
if eal.does_asset_exist(MATD + "/M_Crafted"):
    eal.delete_asset(MATD + "/M_Crafted")
m = at.create_asset("M_Crafted", MATD, unreal.Material, unreal.MaterialFactoryNew())
def node(cls, x, y, **props):
    n = mel.create_material_expression(m, cls, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n
uv = node(unreal.MaterialExpressionTextureCoordinate, -900, 0)
tile = node(unreal.MaterialExpressionScalarParameter, -900, 120, parameter_name="Tile", default_value=1.0)
tuv = node(unreal.MaterialExpressionMultiply, -720, 40)
mel.connect_material_expressions(uv, "", tuv, "A"); mel.connect_material_expressions(tile, "", tuv, "B")
S = unreal.MaterialSamplerType
samp = {}
for kind, y, st in (("diff", -250, S.SAMPLERTYPE_COLOR), ("norm", 100, S.SAMPLERTYPE_NORMAL), ("rough", 400, S.SAMPLERTYPE_LINEAR_COLOR)):
    n = node(unreal.MaterialExpressionTextureSampleParameter2D, -520, y, parameter_name=kind, texture=tex["bark", kind], sampler_type=st)
    mel.connect_material_expressions(tuv, "", n, "UVs")
    samp[kind] = n
tint = node(unreal.MaterialExpressionVectorParameter, -520, -420, parameter_name="Tint", default_value=unreal.LinearColor(1, 1, 1, 1))
col = node(unreal.MaterialExpressionMultiply, -250, -300)
mel.connect_material_expressions(samp["diff"], "RGB", col, "A"); mel.connect_material_expressions(tint, "", col, "B")
P = unreal.MaterialProperty
mel.connect_material_property(col, "", P.MP_BASE_COLOR)
mel.connect_material_property(samp["norm"], "RGB", P.MP_NORMAL)
mel.connect_material_property(samp["rough"], "R", P.MP_ROUGHNESS)
glow = node(unreal.MaterialExpressionScalarParameter, -520, 650, parameter_name="Emissive", default_value=0.0)
em = node(unreal.MaterialExpressionMultiply, -250, 600)
mel.connect_material_expressions(col, "", em, "A"); mel.connect_material_expressions(glow, "", em, "B")
mel.connect_material_property(em, "", P.MP_EMISSIVE_COLOR)
m.set_editor_property("used_with_nanite", True); m.set_editor_property("used_with_instanced_static_meshes", True)
mel.recompile_material(m); eal.save_loaded_asset(m, False)

info = json.load(open(SRC + "/materials.json"))
inst = {}
for name, d in info.items():
    path = "%s/MI_%s" % (MATD, name)
    mi = unreal.load_asset(path) if eal.does_asset_exist(path) else at.create_asset("MI_" + name, MATD, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    mel.set_material_instance_parent(mi, m)
    for kind in ("diff", "norm", "rough"):
        mel.set_material_instance_texture_parameter_value(mi, kind, tex[d["set"], kind])
    mel.set_material_instance_scalar_parameter_value(mi, "Tile", d["tile"])
    mel.set_material_instance_scalar_parameter_value(mi, "Emissive", d["emissive"])
    mel.set_material_instance_vector_parameter_value(mi, "Tint", unreal.LinearColor(*d["tint"], 1.0))
    eal.save_loaded_asset(mi, False)
    inst[name] = mi

for name, dest in (("SM_Trace_GroundNest", "/Game/Environment/Traces"), ("SM_Trace_MammothRibcage", "/Game/Environment/Traces"),
                   ("SM_Trace_FossilSlab", "/Game/Environment/Traces"), ("SM_Prop_CraftingTable", "/Game/Environment/Crafted"),
                   ("SM_Prop_Campfire", "/Game/Environment/Crafted")):
    if eal.does_asset_exist("%s/%s" % (dest, name)):
        eal.delete_asset("%s/%s" % (dest, name))
    mesh = imp("%s/%s.fbx" % (SRC, name), dest, name)
    slots = mesh.get_editor_property("static_materials")
    for i, slot in enumerate(slots):
        key = str(slot.get_editor_property("imported_material_slot_name"))
        if key not in inst:
            key = str(slot.get_editor_property("material_slot_name"))
        mesh.set_material(i, inst[key])
    ns = mesh.get_editor_property("nanite_settings"); ns.set_editor_property("enabled", True)
    mesh.set_editor_property("nanite_settings", ns)
    mesh.get_editor_property("body_setup").set_editor_property("collision_trace_flag", unreal.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    eal.save_loaded_asset(mesh, False)
    b = mesh.get_bounding_box()
    out.write("%s size=%s minz=%.1f slots=%d\n" % (name, [round(v) for v in (b.max - b.min).to_tuple()], b.min.z, len(slots)))

# Nanite cannot draw translucent materials: scanned leaves and blades are cut-outs, so make them masked.
ar = unreal.AssetRegistryHelpers.get_asset_registry()
ar.scan_paths_synchronous(["/Game/Environment/PropsRealistic"], True)
fixed = 0
for a in ar.get_assets_by_path("/Game/Environment/PropsRealistic", recursive=True):
    if str(a.asset_class_path.asset_name) != "StaticMesh":
        continue
    for slot in a.get_asset().get_editor_property("static_materials"):
        mat = slot.get_editor_property("material_interface")
        if isinstance(mat, unreal.MaterialInstanceConstant) and mat.get_blend_mode() == unreal.BlendMode.BLEND_TRANSLUCENT:
            o = mat.get_editor_property("base_property_overrides")
            o.set_editor_property("override_blend_mode", True); o.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
            o.set_editor_property("override_opacity_mask_clip_value", True); o.set_editor_property("opacity_mask_clip_value", 0.33)
            mat.set_editor_property("base_property_overrides", o)
            mel.update_material_instance(mat); eal.save_loaded_asset(mat, False); fixed += 1
out.write("masked %d\n" % fixed)

# Animated flame: additive, unlit, a soft teardrop broken up by rising noise.
if eal.does_asset_exist(MATD + "/M_Flame"):
    eal.delete_asset(MATD + "/M_Flame")
f = at.create_asset("M_Flame", MATD, unreal.Material, unreal.MaterialFactoryNew())
f.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
f.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
f.set_editor_property("two_sided", True)
uvf = mel.create_material_expression(f, unreal.MaterialExpressionTextureCoordinate, -800, 0)
time = mel.create_material_expression(f, unreal.MaterialExpressionTime, -800, 150)
code = mel.create_material_expression(f, unreal.MaterialExpressionCustom, -400, 0)
code.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
inputs = []
for n in ("UV", "T"):
    ci = unreal.CustomInput(); ci.set_editor_property("input_name", n); inputs.append(ci)
code.set_editor_property("inputs", inputs)
code.set_editor_property("code", """
float2 p = float2((UV.x - 0.5) * 2.0, 1.0 - UV.y);
float n = 0.0, a = 0.6;
float2 q = float2(p.x * 3.0, p.y * 3.0 - T * 3.2);
for (int i = 0; i < 3; i++) {
  float2 c = floor(q), f = frac(q); f = f * f * (3.0 - 2.0 * f);
  float4 h = frac(sin(float4(dot(c, float2(127.1, 311.7)), dot(c + float2(1,0), float2(127.1, 311.7)),
                            dot(c + float2(0,1), float2(127.1, 311.7)), dot(c + float2(1,1), float2(127.1, 311.7)))) * 43758.5453);
  n += a * lerp(lerp(h.x, h.y, f.x), lerp(h.z, h.w, f.x), f.y); q *= 2.1; a *= 0.5;
}
float x = p.x + (n - 0.55) * 0.9 * p.y;
float width = 0.75 * (1.0 - p.y) * smoothstep(0.0, 0.18, p.y) + 0.02;
float m = saturate(1.0 - abs(x) / width) * saturate(1.25 - p.y - (1.0 - n) * 0.8);
return (float3(1.0, 0.24, 0.02) * m * 14.0 + float3(1.0, 0.75, 0.25) * pow(m, 3.0) * 30.0);
""")
mel.connect_material_expressions(uvf, "", code, "UV"); mel.connect_material_expressions(time, "", code, "T")
mel.connect_material_property(code, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.recompile_material(f); eal.save_loaded_asset(f, False)
