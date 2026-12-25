"""Builds M_Terrain_BiomeBlend and M_Terrain_Water, and fixes prop materials for instancing.

Surface weights come from SapienTerrainGen (C++):
  VertexColor R=rock G=snow B=ash A=wet, UV1 = (sand, forest floor), UV2.x = glacier ice, UV2.y = red desert.
Weather comes from MPC_Weather (ArtSource/WorldFX).
Run: ArtSource/BiomeElements/rebuild_terrain_materials.sh
"""
import unreal

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
at = unreal.AssetToolsHelpers.get_asset_tools()
MAT_DIR = "/Game/Environment/Materials"
TEX_DIR = MAT_DIR + "/Textures"


def open_material(name):
    path = f"{MAT_DIR}/{name}"
    if eal.does_asset_exist(path):
        # The game module holds these materials at startup, so they cannot be edited or deleted in place.
        raise RuntimeError(f"{path} already exists. Rebuild with ArtSource/BiomeElements/rebuild_terrain_materials.sh")
    mat = at.create_asset(name, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    return mat


class Graph:
    def __init__(self, mat):
        self.mat = mat

    def node(self, cls, **props):
        n = mel.create_material_expression(self.mat, cls, -800, 0)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def link(self, src, dst, pin, out=""):
        if not mel.connect_material_expressions(src, out, dst, pin):
            raise RuntimeError(f"cannot connect {src.get_name()}.{out} -> {dst.get_name()}.{pin}")

    def custom(self, code, inputs, size):
        """Custom HLSL node. inputs: list of (name, node, output pin)."""
        types = {1: unreal.CustomMaterialOutputType.CMOT_FLOAT1, 3: unreal.CustomMaterialOutputType.CMOT_FLOAT3}
        pins = []
        for name, _, _ in inputs:
            p = unreal.CustomInput()
            p.set_editor_property("input_name", name)
            pins.append(p)
        n = self.node(unreal.MaterialExpressionCustom, code=code, inputs=pins, output_type=types[size])
        for name, src, out in inputs:
            self.link(src, n, name, out)
        return n

    def texobj(self, name, normal=False, linear=False):
        kind = unreal.MaterialSamplerType.SAMPLERTYPE_COLOR
        if normal:
            kind = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL
        elif linear:
            kind = unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
        return self.node(unreal.MaterialExpressionTextureObject,
                         texture=eal.load_asset(f"{TEX_DIR}/{name}"), sampler_type=kind)


LAYERS = ["Temperate_Grass", "Temperate_ForestFloor", "Coastal_Sand",
          "Highland_Rock", "Highland_VolcanicAsh", "Highland_Snow"]
SHORT = ["Grass", "Floor", "Sand", "Rock", "Ash", "Snow"]

# Shared HLSL: layer weights with noisy, height-like break-up so borders are never straight ramps.
WEIGHTS = """
float2 wp = P.xy * 0.01;
float nA = Texture2DSampleGrad(NoiseTex, View.MaterialTextureBilinearWrapedSampler, wp/23.0, ddx(wp/23.0), ddy(wp/23.0)).g;
float nB = Texture2DSampleGrad(NoiseTex, View.MaterialTextureBilinearWrapedSampler, wp/6.7, ddx(wp/6.7), ddy(wp/6.7)).r;
float brk = saturate((nA*0.6 + nB*0.4 - 0.22) * 2.4) - 0.5;
#define SHARP(w) saturate((saturate(w) + brk*3.0*saturate(w)*(1.0-saturate(w)) - 0.5)*1.7 + 0.5)
float wRock = SHARP(VC.r), wSnow = SHARP(VC.g), wAsh = SHARP(VC.b), wWet = saturate(VA);
float wSand = SHARP(UV1.x), wFloor = SHARP(UV1.y), wIce = saturate(UV2.x), wDes = saturate(UV2.y);
// falling snow settles on flat ground first, in patches
float cover = saturate((Cover*1.35 - 0.35*nB) * smoothstep(0.55, 0.9, N.z) * 1.4);
float wet = max(wWet, Wetness*0.8);
"""


def build_terrain():
    mat = open_material("M_Terrain_BiomeBlend")
    mat.set_editor_property("tangent_space_normal", False)
    g = Graph(mat)

    wpos = g.node(unreal.MaterialExpressionWorldPosition)
    vnorm = g.node(unreal.MaterialExpressionVertexNormalWS)
    vc = g.node(unreal.MaterialExpressionVertexColor)
    uv1 = g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=1)
    uv2 = g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=2)
    noise = g.texobj("T_Highland_Rock_Rough", linear=True)
    common = [("P", wpos, ""), ("N", vnorm, ""), ("VC", vc, ""), ("VA", vc, "A"),
              ("UV1", uv1, ""), ("UV2", uv2, ""), ("NoiseTex", noise, "")]

    mpc = eal.load_asset("/Game/Environment/Weather/MPC_Weather")
    for pin, pname in (("Cover", "SnowCover"), ("Wetness", "Wetness"), ("Drought", "Drought")):
        param = g.node(unreal.MaterialExpressionCollectionParameter, collection=mpc)
        param.set_editor_property("parameter_name", pname)
        common.append((pin, param, ""))

    def textures(suffix, **kw):
        return [(f"{s}{suffix}", g.texobj(f"T_{l}_{suffix}", **kw), "") for l, s in zip(LAYERS, SHORT)]

    # Triplanar sample: no stretched texels on cliffs. Second, rotated, larger tap hides tiling.
    helpers = """
struct FT {
  static float4 Tri(Texture2D t, SamplerState s, float3 p, float3 b) {
    float4 c = 0;
    float3 dx = ddx(p), dy = ddy(p);
    if (b.x > 0.01) c += b.x * Texture2DSampleGrad(t, s, p.yz, dx.yz, dy.yz);
    if (b.y > 0.01) c += b.y * Texture2DSampleGrad(t, s, p.xz, dx.xz, dy.xz);
    if (b.z > 0.01) c += b.z * Texture2DSampleGrad(t, s, p.xy, dx.xy, dy.xy);
    return c;
  }
};
float3 bl = pow(abs(N), 6.0); bl /= (bl.x + bl.y + bl.z);
float3 pn = P * 0.01 / 5.0;
float3 pf = float3(pn.x*0.211 - pn.y*0.119, pn.x*0.119 + pn.y*0.211, pn.z*0.243);
SamplerState S = View.MaterialTextureBilinearWrapedSampler;
"""

    color = WEIGHTS + helpers + """
#define ALB(t) lerp(FT::Tri(t, S, pn, bl).rgb, FT::Tri(t, S, pf, bl).rgb, 0.45)
#define MUTE(v, k) lerp(dot(v, float3(0.3, 0.59, 0.11)).xxx, v, k)
// meadow drifts between greener and drier over tens of metres instead of one mustard tone
float dry = smoothstep(0.48, 0.76, Texture2DSample(NoiseTex, S, wp/61.0).r);
float3 c = MUTE(ALB(GrassDiff), 0.80) * lerp(float3(0.58, 0.90, 0.60), float3(0.80, 0.88, 0.74), dry);
c = lerp(c, dot(c, float3(0.3,0.59,0.11)) * float3(1.55, 1.2, 0.65), Drought*0.8);
// leaf litter: earthy brown, mottled with grass showing through
if (wFloor > 0.01) c = lerp(c, MUTE(ALB(FloorDiff), 0.42) * float3(0.56, 0.58, 0.52), wFloor * lerp(0.35, 0.85, nB));
if (wSand > 0.01) c = lerp(c, MUTE(ALB(SandDiff), 0.85) * float3(1.02, 0.98, 0.90), wSand);
c = lerp(c, c * lerp(float3(1.18, 0.80, 0.55), float3(1.05, 0.70, 0.50), nA), wDes * max(wSand, 0.6));
if (wAsh > 0.01) c = lerp(c, ALB(AshDiff) * float3(0.55, 0.52, 0.52), wAsh);
if (wRock > 0.01) {
  float3 r = ALB(RockDiff);
  // faint sedimentary banding, tilted and warped by noise
  float band = sin(P.z*0.01*2.1 + P.x*0.0009 + nA*9.0) * 0.5 + 0.5;
  r *= lerp(0.84, 1.10, band) * lerp(1.0, 0.55, wAsh);
  // desert sandstone: warm, strongly layered strata
  float strata = sin(P.z*0.01*1.3 + nA*5.0)*0.5 + 0.5 + 0.35*sin(P.z*0.01*4.1 + nB*3.0);
  r = lerp(r, r * lerp(float3(1.55, 0.78, 0.48), float3(1.25, 0.98, 0.72), saturate(strata)), wDes);
  c = lerp(c, r, wRock);
}
if (wSnow > 0.01) c = lerp(c, saturate(ALB(SnowDiff) * 1.12), wSnow);
if (wIce > 0.01) {
  float crev = smoothstep(0.80, 0.98, sin(P.x*0.01*0.9 + nA*14.0)) * smoothstep(0.35, 0.6, nB);
  float3 ice = lerp(float3(0.48, 0.63, 0.70), float3(0.80, 0.85, 0.87), nA);
  c = lerp(c, lerp(ice, float3(0.07, 0.19, 0.27), crev), wIce);
}
// a third, very large rotated tap breaks the visible tile grid from a distance
float far = dot(Texture2DSample(GrassDiff, S, float2(wp.x*0.8 - wp.y*0.6, wp.x*0.6 + wp.y*0.8)/47.0).rgb, float3(0.3, 0.59, 0.11));
c *= lerp(0.86, 1.14, saturate(far*4.0));
float macro = Texture2DSample(NoiseTex, S, wp/137.0).g;
c *= lerp(0.80, 1.18, saturate((macro - 0.25)*2.0));
if (cover > 0.001) c = lerp(c, saturate(ALB(SnowDiff) * 1.12), cover);
c *= lerp(1.0, 0.45, wet * (1.0 - max(wSnow, cover)));
return c;
"""
    normal = WEIGHTS + helpers + """
// whiteout triplanar normal mapping, output in world space
#define NRM(t, p2, dx2, dy2) UnpackNormalMap(Texture2DSampleGrad(t, S, p2, dx2, dy2)).xyz
float3 dx = ddx(pn), dy = ddy(pn);
float3 acc = 0;
float2 tz = 0, tx = 0, ty = 0;
#define ADD(tex, w) if (w > 0.01) { \\
  tz = lerp(tz, NRM(tex, pn.xy, dx.xy, dy.xy).xy, w); \\
  if (bl.x > 0.01) tx = lerp(tx, NRM(tex, pn.yz, dx.yz, dy.yz).xy, w); \\
  if (bl.y > 0.01) ty = lerp(ty, NRM(tex, pn.xz, dx.xz, dy.xz).xy, w); }
ADD(GrassNorm, 1.0) ADD(FloorNorm, wFloor) ADD(SandNorm, wSand) ADD(AshNorm, wAsh) ADD(RockNorm, wRock) ADD(SnowNorm, wSnow)
float k = lerp(1.0, 1.5, wRock) * lerp(1.0, 0.35, wIce);
tz *= k; tx *= k; ty *= k;
// large-scale rock relief on cliffs
float2 big = UnpackNormalMap(Texture2DSample(RockNorm, S, (abs(N.x) > abs(N.y) ? pn.yz : pn.xz) * 0.19)).xy * wRock * 0.8;
float3 wn = N;
wn += bl.z * float3(tz.x, tz.y, 0);
wn += bl.x * float3(0, tx.x + big.x, tx.y + big.y);
wn += bl.y * float3(ty.x + big.x, 0, ty.y + big.y);
return normalize(wn);
"""
    rough = WEIGHTS + helpers + """
#define RGH(t) FT::Tri(t, S, pn, bl).r
float r = RGH(GrassRough);
r = lerp(r, RGH(FloorRough), wFloor);
r = lerp(r, RGH(SandRough), wSand);
r = lerp(r, RGH(AshRough), wAsh);
r = lerp(r, RGH(RockRough), wRock);
r = max(r, 0.7);
r = lerp(r, 0.55, wSnow);
r = lerp(r, 0.22, wIce);
r = lerp(r, 0.55, cover);
// puddle sheen collects in flat ground while it rains
float puddle = Wetness * smoothstep(0.985, 0.999, N.z) * smoothstep(0.55, 0.75, nA);
return lerp(lerp(r, 0.28, wet * (1.0 - max(wSnow, cover))), 0.04, puddle * (1.0 - cover));
"""
    nc = g.custom(color, common + textures("Diff"), 3)
    nn = g.custom(normal, common + textures("Norm", normal=True), 3)
    nr = g.custom(rough, common + textures("Rough", linear=True), 1)
    mel.connect_material_property(nc, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(nn, "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(nr, "", unreal.MaterialProperty.MP_ROUGHNESS)
    spec = g.node(unreal.MaterialExpressionConstant, r=0.25)
    mel.connect_material_property(spec, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)


def build_water():
    mat = open_material("M_Terrain_Water")
    mat.set_editor_property("tangent_space_normal", False)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SINGLE_LAYER_WATER)
    g = Graph(mat)
    wpos = g.node(unreal.MaterialExpressionWorldPosition)
    vc = g.node(unreal.MaterialExpressionVertexColor)
    time = g.node(unreal.MaterialExpressionTime)
    nrm = g.texobj("T_Coastal_Sand_Norm", normal=True)
    inputs = [("P", wpos, ""), ("VC", vc, ""), ("T", time, ""), ("Nrm", nrm, "")]
    color = g.custom("""
float2 p = P.xy * 0.01;
float n = Texture2DSample(Nrm, View.MaterialTextureBilinearWrapedSampler, float2(p.x*0.35, p.y*0.35 + P.z*0.004) + T*float2(0.05, 0.5)).x;
float foam = saturate(VC.r*1.6) * saturate(0.55 + (n - 0.5)*2.5);
// the water itself has no surface colour: only foam does
return lerp(float3(0.004, 0.006, 0.006), float3(0.75, 0.80, 0.82), foam);
""", inputs, 3)
    normal = g.custom("""
float2 p = P.xy * 0.01;
SamplerState S = View.MaterialTextureBilinearWrapedSampler;
float2 a = UnpackNormalMap(Texture2DSample(Nrm, S, p/9.0 + T*float2(0.035, 0.012))).xy;
float2 b = UnpackNormalMap(Texture2DSample(Nrm, S, p/3.7 - T*float2(0.021, 0.047))).xy;
float2 s = (a*0.10 + b*0.07) * (1.0 + VC.r*4.0);
return normalize(float3(s, 1.0));
""", inputs, 3)
    rough = g.custom("return lerp(0.09, 0.6, saturate(VC.r*1.5));", [("VC", vc, "")], 1)
    mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(normal, "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    # Light absorbed and scattered per cm of water: clear shallows, green-brown depth.
    slw = g.node(unreal.MaterialExpressionSingleLayerWaterMaterialOutput)
    g.link(g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(0.0006, 0.0010, 0.0009, 0)), slw, "ScatteringCoefficients")
    g.link(g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(0.0062, 0.0026, 0.0027, 0)), slw, "AbsorptionCoefficients")
    g.link(g.node(unreal.MaterialExpressionConstant, r=0.2), slw, "PhaseG")
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)


def enable_instancing_on_props():
    """Without this usage flag instanced trees and rocks render with the grey default material."""
    for path in eal.list_assets("/Game/Environment/PropsRealistic") + eal.list_assets("/Game/Environment/Traces"):
        asset = eal.load_asset(path)
        if isinstance(asset, unreal.Material):
            asset.set_editor_property("used_with_instanced_static_meshes", True)
            mel.recompile_material(asset)
            eal.save_loaded_asset(asset)


build_terrain()
build_water()
enable_instancing_on_props()
print("TERRAIN_MATERIALS_OK")
