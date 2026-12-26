"""Builds MPC_Weather, the tree set, precipitation/ember and heat-haze materials.
Run with ArtSource/WorldFX/build_world_fx.sh (removes the old outputs first)."""
import unreal
from pathlib import Path

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
at = unreal.AssetToolsHelpers.get_asset_tools()
ART = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())) / "ArtSource" / "Trees"
TREE_DIR, FX_DIR = "/Game/Environment/Trees", "/Game/Environment/Weather"

# ---------------------------------------------------------------- parameter collection
mpc = at.create_asset("MPC_Weather", FX_DIR, unreal.MaterialParameterCollection, unreal.MaterialParameterCollectionFactoryNew())
params = []
for name, default in (("Wetness", 0), ("SnowCover", 0), ("Autumn", 0), ("Drought", 0), ("Wind", 1), ("Puddle", 0), ("Rain", 0)):
    p = unreal.CollectionScalarParameter()
    p.set_editor_property("parameter_name", name)
    p.set_editor_property("default_value", float(default))
    params.append(p)
mpc.set_editor_property("scalar_parameters", params)
eal.save_loaded_asset(mpc)

def node(mat, cls, **props):
    n = mel.create_material_expression(mat, cls, -600, 0)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n

def custom(mat, code, inputs, size):
    types = {1: unreal.CustomMaterialOutputType.CMOT_FLOAT1, 3: unreal.CustomMaterialOutputType.CMOT_FLOAT3}
    pins = []
    for name, _, _ in inputs:
        p = unreal.CustomInput(); p.set_editor_property("input_name", name); pins.append(p)
    n = node(mat, unreal.MaterialExpressionCustom, code=code, inputs=pins, output_type=types[size])
    for name, src, out in inputs:
        if not mel.connect_material_expressions(src, out, n, name):
            raise RuntimeError(f"cannot connect {name} in {mat.get_name()}")
    return n

def coll(mat, name):
    n = node(mat, unreal.MaterialExpressionCollectionParameter, collection=mpc)
    n.set_editor_property("parameter_name", name)
    return n

def scalar(mat, name, default):
    return node(mat, unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(default))

def out(src, prop):
    mel.connect_material_property(src, "", getattr(unreal.MaterialProperty, prop))

# ---------------------------------------------------------------- textures
def import_file(path, dest, name):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = str(path), dest, name
    t.automated, t.save, t.replace_existing = True, True, True
    at.import_asset_tasks([t])
    return eal.load_asset(f"{dest}/{name}")

tex = {}
for f in sorted((ART / "tex").iterdir()):
    a = import_file(f, TREE_DIR + "/Textures", "T_" + f.stem)
    if f.stem.endswith("_N"):
        a.set_editor_property("srgb", False)
        a.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
    elif f.stem.endswith("_R"):
        a.set_editor_property("srgb", False)
        a.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    if f.suffix == ".png":   # keep needles from thinning away in the distance
        a.set_editor_property("do_scale_mips_for_alpha_coverage", True)
        a.set_editor_property("alpha_coverage_thresholds", unreal.Vector4(0, 0, 0, 0.33))
    eal.save_loaded_asset(a)
    tex[f.stem] = a

def sample(mat, t, normal=False, linear=False):
    st = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL if normal else (
        unreal.MaterialSamplerType.SAMPLERTYPE_MASKS if linear else unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    return node(mat, unreal.MaterialExpressionTextureSample, texture=t, sampler_type=st)

def new_mat(name, folder):
    return at.create_asset(name, folder, unreal.Material, unreal.MaterialFactoryNew())

# snow lies on trees in the south-western highlands all year, and everywhere when it snows
SNOW = """
float2 m = P.xy * 0.01;
float region = smoothstep(-560.0, -820.0, m.x) * smoothstep(720.0, 480.0, m.y);
region = max(region, smoothstep(2600.0, 4800.0, P.z) * smoothstep(-250.0, -450.0, m.x));
float n = frac(sin(dot(floor(P.xyz/23.0), float3(12.9, 78.2, 37.7))) * 43758.5);
float patch = 0.5 + 0.5*sin(P.x*0.021 + sin(P.y*0.017)*2.0) * sin(P.z*0.031 + P.y*0.012);
float snow = saturate(max(region*0.8, Cover)) * smoothstep(0.25, 0.75, patch*0.8 + n*0.2 + max(region, Cover)*0.25);
"""

def leaf_material(stem, tint, autumn_tint):
    m = new_mat(f"M_Leaf_{stem.split('_')[1]}", TREE_DIR)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    m.set_editor_property("two_sided", True)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    m.set_editor_property("opacity_mask_clip_value", 0.33)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    s = sample(m, tex[stem])
    wp = node(m, unreal.MaterialExpressionWorldPosition)
    cover, autumn = coll(m, "SnowCover"), coll(m, "Autumn")
    rnd = node(m, unreal.MaterialExpressionPerInstanceRandom)
    colour = custom(m, SNOW + f"""
float3 c = C * float3({tint[0]}, {tint[1]}, {tint[2]}) * lerp(0.78, 1.15, R);
c = lerp(c, dot(c, float3(0.3,0.59,0.11)) * float3({autumn_tint[0]}, {autumn_tint[1]}, {autumn_tint[2]}), A * saturate(0.35 + R));
return lerp(c, float3(0.72, 0.76, 0.80), snow);
""", [("C", s, "RGB"), ("P", wp, ""), ("Cover", cover, ""), ("A", autumn, ""), ("R", rnd, "")], 3)
    sub = custom(m, "return C * float3(0.55, 0.65, 0.30);", [("C", colour, "")], 3)
    wind = coll(m, "Wind")
    time = node(m, unreal.MaterialExpressionTime)
    wpo = custom(m, """
float phase = P.x*0.004 + P.y*0.003 + P.z*0.006;
float gust = 0.6 + 0.4*sin(T*0.37 + P.x*0.0003);
return float3(sin(T*1.7 + phase), cos(T*1.3 + phase*1.4), 0.35*sin(T*2.9 + phase*2.0)) * 5.0 * W * gust;
""", [("P", wp, ""), ("T", time, ""), ("W", wind, "")], 3)
    out(colour, "MP_BASE_COLOR")
    out(sub, "MP_SUBSURFACE_COLOR")
    mel.connect_material_property(s, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
    out(node(m, unreal.MaterialExpressionConstant, r=0.85), "MP_ROUGHNESS")
    out(node(m, unreal.MaterialExpressionConstant, r=0.15), "MP_SPECULAR")
    out(wpo, "MP_WORLD_POSITION_OFFSET")
    mel.recompile_material(m); eal.save_loaded_asset(m)
    return m

def bark_material(kind):
    m = new_mat(f"M_Bark_{kind}", TREE_DIR)
    m.set_editor_property("used_with_instanced_static_meshes", True)
    d, n, r = sample(m, tex[f"Bark_{kind}_D"]), sample(m, tex[f"Bark_{kind}_N"], normal=True), sample(m, tex[f"Bark_{kind}_R"], linear=True)
    wp = node(m, unreal.MaterialExpressionWorldPosition)
    vn = node(m, unreal.MaterialExpressionVertexNormalWS)
    cover, wet = coll(m, "SnowCover"), coll(m, "Wetness")
    colour = custom(m, SNOW + """
float moss = smoothstep(0.5, 0.95, sin(P.z*0.008 + P.x*0.013)*sin(P.y*0.011 + P.z*0.005)*0.5+0.5) * smoothstep(900.0, 0.0, fmod(abs(P.z), 2000.0));
float3 c = lerp(C, C*float3(0.55, 0.85, 0.35), moss*0.6) * lerp(1.0, 0.55, Wet);
return lerp(c, float3(0.70, 0.74, 0.78), snow * smoothstep(0.15, 0.7, N.z));
""", [("C", d, "RGB"), ("P", wp, ""), ("N", vn, ""), ("Cover", cover, ""), ("Wet", wet, "")], 3)
    out(colour, "MP_BASE_COLOR")
    mel.connect_material_property(n, "RGB", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(r, "R", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(m); eal.save_loaded_asset(m)
    return m

mats = {
    "Bough_Fir": leaf_material("Bough_Fir", (0.85, 0.92, 0.80), (1.0, 1.0, 0.8)),
    "Bough_Spruce": leaf_material("Bough_Spruce", (0.80, 0.90, 0.92), (1.0, 1.0, 0.9)),
    "Bough_Cedar": leaf_material("Bough_Cedar", (0.90, 0.92, 0.70), (1.2, 1.0, 0.6)),
    "Bough_Pine": leaf_material("Bough_Pine", (0.92, 0.92, 0.75), (1.1, 1.0, 0.7)),
    "Spray_Alder": leaf_material("Spray_Alder", (0.95, 1.0, 0.85), (2.6, 1.6, 0.35)),
    "Spray_Maple": leaf_material("Spray_Maple", (0.90, 1.0, 0.80), (3.0, 1.0, 0.25)),
}
for k in ("Pine", "Cedar", "Fir", "Alder"):
    mats[f"Bark_{k}"] = bark_material(k)

# ---------------------------------------------------------------- meshes with LODs and trunk collision
TRUNK_R = {"DouglasFirA": 1.05, "DouglasFirB": 0.8, "RedCedar": 1.2, "Spruce": 0.46, "Pine": 0.5,
           "YoungFir": 0.14, "Alder": 0.34, "Maple": 0.30, "Snag": 0.6}
meshes = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
for name, radius in TRUNK_R.items():
    opts = unreal.FbxImportUI()
    opts.import_mesh, opts.import_as_skeletal = True, False
    opts.import_materials, opts.import_textures = False, False
    opts.mesh_type_to_import = unreal.FBXImportType.FBXIT_STATIC_MESH
    sm = opts.static_mesh_import_data
    sm.set_editor_property("combine_meshes", True)
    sm.set_editor_property("auto_generate_collision", False)
    sm.set_editor_property("generate_lightmap_u_vs", False)
    sm.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    sm.set_editor_property("build_nanite", False)
    t = unreal.AssetImportTask()
    t.filename = str(ART / "fbx" / f"SM_Tree_{name}_LOD0.fbx")
    t.destination_path, t.destination_name = TREE_DIR, f"SM_Tree_{name}"
    t.automated, t.save, t.replace_existing, t.options = True, True, True, opts
    at.import_asset_tasks([t])
    mesh = eal.load_asset(f"{TREE_DIR}/SM_Tree_{name}")
    for lod in (1, 2):
        meshes.import_lod(mesh, lod, str(ART / "fbx" / f"SM_Tree_{name}_LOD{lod}.fbx"))
    slots = mesh.get_editor_property("static_materials")
    for i, slot in enumerate(slots):
        key = str(slot.get_editor_property("imported_material_slot_name"))
        match = next((v for k, v in mats.items() if key.startswith(k)), None)
        if not match:
            raise RuntimeError(f"{name}: no material for slot {key}")
        mesh.set_material(i, match)
    meshes.set_lod_screen_sizes(mesh, [1.0, 0.45, 0.16])
    box = unreal.KBoxElem()
    height = mesh.get_bounds().box_extent.z * 2
    box.set_editor_property("center", unreal.Vector(0, 0, height * 0.25))
    for axis, v in (("x", radius * 170), ("y", radius * 170), ("z", height * 0.5)):
        box.set_editor_property(axis, v)
    body = mesh.get_editor_property("body_setup")
    agg = body.get_editor_property("agg_geom")
    agg.set_editor_property("box_elems", [box])
    body.set_editor_property("agg_geom", agg)
    eal.save_loaded_asset(mesh)
    e = mesh.get_bounds().box_extent
    unreal.log(f"SAPIEN_TREE {name} height_m={e.z*2/100:.1f} width_m={e.x*2/100:.1f} lods={meshes.get_lod_count(mesh)} mats={len(slots)}")

# ---------------------------------------------------------------- falling particles (rain, snow, ash, sand, embers)
FALL = """
float3 seed = float3(U1.x, U1.y, U2.x);
float3 B = float3(Box, Box, BoxZ);
float3 vel = float3(VX, VY, VZ);
float3 p = seed * B + vel * T * lerp(0.85, 1.15, frac(seed.x*7.13));
p += float3(sin(T*1.3 + seed.z*40.0), cos(T*1.1 + seed.x*40.0), 0) * Flutter;
float3 centre = Centre.xyz;
p = (frac((p - centre) / B + 0.5) - 0.5) * B + centre;
float3 axis = normalize(-vel + float3(0.001, 0.001, 0.002));
float3 toCam = normalize(Cam - p);
float3 right = normalize(cross(toCam, axis));
float3 up = normalize(cross(right, toCam));
float3 corner = right * (U0.x - 0.5) * W + lerp(up, axis, saturate(L/(W*2.0) - 0.5)) * (U0.y - 0.5) * L;
return p + corner - WP;
"""

def particle_material(name, additive):
    m = new_mat(name, FX_DIR)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE if additive else unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)
    u0 = node(m, unreal.MaterialExpressionTextureCoordinate, coordinate_index=0)
    u1 = node(m, unreal.MaterialExpressionTextureCoordinate, coordinate_index=1)
    u2 = node(m, unreal.MaterialExpressionTextureCoordinate, coordinate_index=2)
    wp = node(m, unreal.MaterialExpressionWorldPosition, world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
    cam = node(m, unreal.MaterialExpressionCameraPositionWS)
    time = node(m, unreal.MaterialExpressionTime)
    centre = node(m, unreal.MaterialExpressionVectorParameter, parameter_name="Centre")
    colour = node(m, unreal.MaterialExpressionVectorParameter, parameter_name="Color", default_value=unreal.LinearColor(1, 1, 1, 1))
    inputs = [("U0", u0, ""), ("U1", u1, ""), ("U2", u2, ""), ("WP", wp, ""), ("Cam", cam, ""), ("T", time, ""), ("Centre", centre, "")]
    for pname, d in (("Box", 3000), ("BoxZ", 2000), ("VX", 0), ("VY", 0), ("VZ", -900), ("W", 1), ("L", 40), ("Flutter", 0)):
        inputs.append((pname, scalar(m, pname, d), ""))
    out(custom(m, FALL, inputs, 3), "MP_WORLD_POSITION_OFFSET")
    out(colour, "MP_EMISSIVE_COLOR")
    op = custom(m, """
float2 d = U0*2.0 - 1.0;
float a = saturate(1.0 - dot(d, d));
float near = saturate((Depth - 60.0) / 200.0);
return a * O * near;
""", [("U0", u0, ""), ("O", scalar(m, "Opacity", 0.4), ""), ("Depth", node(m, unreal.MaterialExpressionPixelDepth), "")], 1)
    out(op, "MP_OPACITY")
    mel.recompile_material(m); eal.save_loaded_asset(m)

particle_material("M_Precipitation", False)
particle_material("M_Ember", True)

# ---------------------------------------------------------------- heat shimmer and mirage
m = new_mat("M_HeatHaze", FX_DIR)
m.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
m.set_editor_property("blendable_location", unreal.BlendableLocation.BL_SCENE_COLOR_AFTER_DOF)
scene = node(m, unreal.MaterialExpressionSceneTexture, scene_texture_id=unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
wpos = node(m, unreal.MaterialExpressionWorldPosition)
depth = node(m, unreal.MaterialExpressionSceneTexture, scene_texture_id=unreal.SceneTextureId.PPI_SCENE_DEPTH)
code = """
float2 uv = GetSceneTextureUV(Parameters);
float d = D.r;
float far = smoothstep(1200.0, 9000.0, d) * saturate(1.0 - (d - 60000.0)/40000.0);
float t = T;
float2 n = float2(sin(uv.y*420.0 - t*9.0 + sin(uv.x*55.0 + t*2.0)*2.0), sin(uv.x*310.0 + uv.y*180.0 - t*7.0));
float2 off = n * float2(0.0016, 0.0009) * Heat * far;
float3 c = SceneTextureLookup(uv + off, 14, false).rgb;
// mirage: a thin shining layer on distant flat ground seen at a grazing angle mirrors the sky above the horizon
float3 ray = WP - Cam;
float grazing = -ray.z / max(length(ray.xy), 1.0);
float band = smoothstep(0.045, 0.008, grazing) * smoothstep(-0.004, 0.006, grazing) * smoothstep(4000.0, 9000.0, d) * step(d, 80000.0);
if (band > 0.001) {
  float wob = sin(uv.x*140.0 + t*3.0)*0.004 + sin(uv.x*37.0 - t*1.7)*0.006;
  float3 refl = SceneTextureLookup(float2(uv.x + wob*0.4, uv.y - 0.05 - grazing*1.5 + wob*0.3), 14, false).rgb;
  c = lerp(c, refl * 1.08, band * Mirage * (0.65 + 0.35*sin(uv.x*90.0 + t*2.3)*sin(uv.y*700.0 - t*5.0)));
}
return c;
"""
n = custom(m, code, [("Scene", scene, "Color"), ("T", node(m, unreal.MaterialExpressionTime), ""), ("Cam", node(m, unreal.MaterialExpressionCameraPositionWS), ""), ("D", depth, "Color"), ("WP", wpos, ""), ("Heat", scalar(m, "Heat", 0), ""), ("Mirage", scalar(m, "Mirage", 0), "")], 3)
out(n, "MP_EMISSIVE_COLOR")
mel.recompile_material(m); eal.save_loaded_asset(m)
unreal.log("SAPIEN_WORLDFX_OK")
