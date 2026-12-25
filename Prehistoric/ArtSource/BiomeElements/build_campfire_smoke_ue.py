"""Builds /Game/Environment/Crafted/Materials/M_CampfireSmoke for rising translucent campfire smoke."""
import unreal

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
at = unreal.AssetToolsHelpers.get_asset_tools()
MAT_DIR = "/Game/Environment/Crafted/Materials"
MAT_NAME = "M_CampfireSmoke"
MAT_PATH = f"{MAT_DIR}/{MAT_NAME}"
TEX_PATH = "/Game/Environment/Materials/Textures/T_Highland_Rock_Rough"

if eal.does_asset_exist(MAT_PATH):
    eal.delete_asset(MAT_PATH)

mat = at.create_asset(MAT_NAME, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
mat.set_editor_property("two_sided", True)

def node(cls, x=-600, y=0, **props):
    n = mel.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n

def link(src, dst, pin, out=""):
    if not mel.connect_material_expressions(src, out, dst, pin):
        raise RuntimeError(f"cannot connect {src.get_name()}.{out} -> {dst.get_name()}.{pin}")

def custom(code, inputs, size, x=-300, y=0):
    types = {1: unreal.CustomMaterialOutputType.CMOT_FLOAT1, 3: unreal.CustomMaterialOutputType.CMOT_FLOAT3}
    pins = []
    for name, _, _ in inputs:
        p = unreal.CustomInput()
        p.set_editor_property("input_name", name)
        pins.append(p)
    n = node(unreal.MaterialExpressionCustom, x=x, y=y, code=code, inputs=pins, output_type=types[size])
    for name, src, out in inputs:
        link(src, n, name, out)
    return n

uv = node(unreal.MaterialExpressionTextureCoordinate, x=-900, y=-150)
wpos = node(unreal.MaterialExpressionWorldPosition, x=-900, y=0)
opos = node(unreal.MaterialExpressionObjectPositionWS, x=-900, y=120)
time = node(unreal.MaterialExpressionTime, x=-900, y=240)
noise = node(
    unreal.MaterialExpressionTextureObject,
    x=-900,
    y=360,
    texture=eal.load_asset(TEX_PATH),
    sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
)

inputs = [("UV", uv, ""), ("P", wpos, ""), ("O", opos, ""), ("T", time, ""), ("NoiseTex", noise, "")]

# Rising wispy woodsmoke column: tight at the fire, widening and dissipating upward.
opacity = custom("""
float h = saturate((P.z - (O.z - 150.0)) / 300.0);
float sway = sin(h * 4.5 - T * 1.1) * 0.08 * h;
float dx = abs(UV.x - 0.5 + sway);
float width = lerp(0.16, 0.44, pow(h, 0.75));
float radial = 1.0 - smoothstep(width * 0.25, width, dx);
float vert = smoothstep(0.0, 0.14, h) * (1.0 - smoothstep(0.45, 1.0, h));
SamplerState S = View.MaterialTextureBilinearWrapedSampler;
float2 p1 = float2(UV.x * 1.6 + sin(T * 0.25) * 0.12, h * 1.8 - T * 0.22);
float2 p2 = float2(UV.x * 3.1 - cos(T * 0.19) * 0.15, h * 3.4 - T * 0.36);
float n1 = Texture2DSample(NoiseTex, S, p1).r;
float n2 = Texture2DSample(NoiseTex, S, p2).g;
float wisp = smoothstep(0.24, 0.78, n1 * 0.62 + n2 * 0.38);
return saturate(radial * vert * wisp * 0.48);
""", inputs, 1, x=-300, y=100)

color = custom("""
float h = saturate((P.z - (O.z - 150.0)) / 300.0);
return lerp(float3(0.32, 0.30, 0.28), float3(0.58, 0.58, 0.56), h);
""", [("P", wpos, ""), ("O", opos, "")], 3, x=-300, y=-140)

emissive = custom("""
float h = saturate((P.z - (O.z - 150.0)) / 300.0);
float glow = (1.0 - smoothstep(0.0, 0.26, h)) * (0.85 + 0.15 * sin(T * 7.0));
return float3(0.55, 0.20, 0.04) * glow;
""", [("P", wpos, ""), ("O", opos, ""), ("T", time, "")], 3, x=-300, y=-20)

rough = node(unreal.MaterialExpressionConstant, x=-300, y=240, r=0.95)

mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
mel.connect_material_property(emissive, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.connect_material_property(opacity, "", unreal.MaterialProperty.MP_OPACITY)
mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)

mel.recompile_material(mat)
eal.save_loaded_asset(mat)
print("CAMPFIRE_SMOKE_OK")
