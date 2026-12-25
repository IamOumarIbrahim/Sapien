"""Builds M_Glare: a soft veiling glow (no streak lines or lens circles) for sun, moon and fires, plus the sandstorm's
brown dust curtain. Trees and terrain hide a source because the shader reads scene depth around it."""
import unreal
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
at = unreal.AssetToolsHelpers.get_asset_tools()
DIR = "/Game/Environment/Sky"
if eal.does_asset_exist(DIR + "/M_Glare"):
    eal.delete_asset(DIR + "/M_Glare")
m = at.create_asset("M_Glare", DIR, unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
m.set_editor_property("blendable_location", unreal.BlendableLocation.BL_SCENE_COLOR_AFTER_DOF)

def node(cls, **props):
    n = mel.create_material_expression(m, cls, -600, 0)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n

def scalar(name):
    return node(unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=0.0)

def vector(name):
    return node(unreal.MaterialExpressionVectorParameter, parameter_name=name, default_value=unreal.LinearColor(0, 0, 0, 0))

inputs = [
    ("Scene", node(unreal.MaterialExpressionSceneTexture, scene_texture_id=unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0), "Color"),
    ("Depth", node(unreal.MaterialExpressionSceneTexture, scene_texture_id=unreal.SceneTextureId.PPI_SCENE_DEPTH), "Color"),
    ("VP", node(unreal.MaterialExpressionScreenPosition), "ViewportUV"),
    ("Amount", scalar("Amount"), ""), ("Dust", scalar("Dust"), ""), ("DustLum", scalar("DustLum"), ""),
]
for i in range(4):
    # S: screen u, v, distance (cm), strength.  C: colour and size.  The alpha pin carries the 4th value.
    s, c = vector(f"S{i}"), vector(f"C{i}")
    inputs += [(f"S{i}", s, ""), (f"Sw{i}", s, "A"), (f"C{i}", c, ""), (f"Cw{i}", c, "A")]

CODE = """
float2 uv = GetSceneTextureUV(Parameters);
float2 toScene = uv / max(VP, float2(1e-4, 1e-4));
float aspect = View.ViewSizeAndInvSize.x * View.ViewSizeAndInvSize.w;
float3 c = SceneTextureLookup(uv, 14, false).rgb;
if (Dust > 0.001) {
  // airborne sand: everything takes a warm cast and fades into a brown curtain with distance
  float curtain = Dust * (0.12 + 0.82 * (1.0 - exp(-Depth.r / 3500.0)));
  float t = View.RealTime;
  float billow = 0.85 + 0.3 * sin(VP.x * 7.0 - t * 2.1 + sin(VP.y * 9.0 + t)) * sin(VP.y * 5.0 + VP.x * 3.0 - t * 1.3);
  c *= lerp(float3(1, 1, 1), float3(1.12, 0.82, 0.52), Dust);
  c = lerp(c, float3(0.40, 0.205, 0.072) * DustLum * billow, saturate(curtain));
}
float4 S[4] = { float4(S0.xy, S0.z, Sw0), float4(S1.xy, S1.z, Sw1), float4(S2.xy, S2.z, Sw2), float4(S3.xy, S3.z, Sw3) };
float4 K[4] = { float4(C0.rgb, Cw0), float4(C1.rgb, Cw1), float4(C2.rgb, Cw2), float4(C3.rgb, Cw3) };
float3 add = 0;
for (int i = 0; i < 4; ++i) {
  if (S[i].w <= 0.001 || Amount <= 0.001) continue;
  float size = max(K[i].w, 0.05);
  float vis = 0;
  for (int j = 0; j < 12; ++j) {
    float a = j * 2.39996;
    float r = 0.010 * size * sqrt((j + 0.5) / 12.0);
    float2 p = S[i].xy + float2(cos(a) / aspect, sin(a)) * r;
    if (any(p < 0.0) || any(p > 1.0)) { vis += 1.0; continue; }
    vis += SceneTextureLookup(p * toScene, 1, false).r > S[i].z * 0.92 - 60.0 ? 1.0 : 0.0;
  }
  vis /= 12.0;
  float2 d = (VP - S[i].xy) * float2(aspect, 1.0);
  float r = length(d) / size;
  float core = exp(-r * 24.0) * 1.1;
  float veil = exp(-r * 3.4) * 0.20;
  add += K[i].rgb * S[i].w * vis * (core + veil);
}
return c + add * Amount;
"""
pins = []
for name, _, _ in inputs:
    p = unreal.CustomInput(); p.set_editor_property("input_name", name); pins.append(p)
n = node(unreal.MaterialExpressionCustom, code=CODE, inputs=pins, output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3)
for name, src, out in inputs:
    if not mel.connect_material_expressions(src, out, n, name):
        raise RuntimeError("cannot connect " + name)
mel.connect_material_property(n, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
mel.recompile_material(m); eal.save_loaded_asset(m)
unreal.log("SAPIEN_GLARE_OK")
