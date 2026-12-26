"""Builds M_Terrain_BiomeBlend and M_Terrain_Water, and fixes prop materials for instancing.

Surface weights come from SapienTerrainGen (C++):
  VertexColor R=rock G=snow B=ash A=wet, UV1 = (sand, forest floor), UV2.x = glacier ice, UV2.y = red desert,
  UV3.x = beaten earth (camps and trails), UV3.y = nearby water level in metres (caustics).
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
          "Highland_Rock", "Highland_VolcanicAsh", "Highland_Snow", "Bank_Mud", "Bank_Gravel"]
SHORT = ["Grass", "Floor", "Sand", "Rock", "Ash", "Snow", "Mud", "Gravel"]

# Shared HLSL: layer weights with noisy, height-like break-up so borders are never straight ramps.
WEIGHTS = """
float2 wp = P.xy * 0.01;
float nA = Texture2DSampleGrad(NoiseTex, View.MaterialTextureBilinearWrapedSampler, wp/23.0, ddx(wp/23.0), ddy(wp/23.0)).g;
float nB = Texture2DSampleGrad(NoiseTex, View.MaterialTextureBilinearWrapedSampler, wp/6.7, ddx(wp/6.7), ddy(wp/6.7)).r;
float brk = saturate((nA*0.6 + nB*0.4 - 0.22) * 2.4) - 0.5;
#define SHARP(w) saturate((saturate(w) + brk*3.0*saturate(w)*(1.0-saturate(w)) - 0.5)*1.7 + 0.5)
float wRock = SHARP(VC.r), wSnow = SHARP(VC.g), wAsh = SHARP(VC.b), wWet = saturate(VA);
float wSand = SHARP(UV1.x), wFloor = SHARP(UV1.y), wIce = saturate(UV2.x), wDes = saturate(UV2.y);
// UV0.x = how hollow the ground is (0.5 flat, 1 deep dip, 0 sharp ridge), from the terrain grid
float hollow = UV0.x * 2.0 - 1.0;
// snow drifts into dips and lies deeper up high; ridges are scoured and steep faces shed it
float depth = Cover * (0.85 + 1.0*smoothstep(1200.0, 4500.0, P.z) + 1.1*hollow);
float cover = smoothstep(0.0, 0.35, depth*1.5 - 0.25 - 0.55*nB - 0.25*nA) * smoothstep(0.55, 0.88, N.z);
// puddles fill the lowest flat spots first and spread as the rain goes on
float pwet = Puddle * (0.55 + 1.6*saturate(hollow) + 0.9*(nA - 0.5) + 0.5*(nB - 0.5));
float puddle = smoothstep(0.42, 0.56, pwet) * smoothstep(0.975, 0.997, N.z) * (1.0 - cover);
float wet = max(wWet, Wetness*0.8);
// banks: mud and gravel share the waterside in patches; gravel and mud patches also break up open ground
float nG = Texture2DSampleGrad(NoiseTex, View.MaterialTextureBilinearWrapedSampler, wp/13.0, ddx(wp/13.0), ddy(wp/13.0)).r;
float nH = Texture2DSampleGrad(NoiseTex, View.MaterialTextureBilinearWrapedSampler, wp/47.0, ddx(wp/47.0), ddy(wp/47.0)).g;
float open = (1.0 - wRock) * (1.0 - wSnow) * (1.0 - wSand) * (1.0 - wAsh) * (1.0 - wIce);
float bank = smoothstep(0.08, 0.55, wWet + brk*0.5);
float flatG = smoothstep(0.93, 0.99, N.z);
float wMud = saturate(max(bank * smoothstep(0.42, 0.56, nG), flatG * smoothstep(0.66, 0.76, nH + brk*0.15) * 0.85)) * open;
float wGrav = saturate(max(bank * (1.0 - smoothstep(0.42, 0.56, nG)), smoothstep(0.68, 0.78, nG*0.5 + (1.0-nH)*0.5 + brk*0.2) * 0.9)) * open;
// footprints pressed into snow or soft ground, painted by the game into a window around the player
float2 tuv = (P.xy - TrackRect.xy) * TrackRect.z;
float inWin = step(0.0, tuv.x) * step(tuv.x, 1.0) * step(0.0, tuv.y) * step(tuv.y, 1.0);
float soft = saturate(cover + max(Wetness*0.55, wMud*0.5));
float print = Texture2DSampleLevel(Tracks, TracksSampler, tuv, 0).r * inWin * soft;
"""


# Close-range relief shared by colour, normal and roughness: stones, grit, cracks and small height shifts.
# Procedural, so it never repeats; it fades out by pixel size before it can shimmer, and lies under snow and water.
DETAIL = """
struct FD {
  static float4 H(float2 i) { float4 q = frac(i.xyxy * float4(0.1031, 0.1030, 0.0973, 0.1099)); q += dot(q, q.wzxy + 33.33); return frac((q.xxyz + q.yzzw) * q.zywx); }
  // value noise in x, its gradient in yz
  static float3 V(float2 p) {
    float2 i = floor(p), f = frac(p), u = f*f*(3.0 - 2.0*f), du = 6.0*f*(1.0 - f);
    float a = H(i).x, b = H(i + float2(1,0)).x, c = H(i + float2(0,1)).x, d = H(i + float2(1,1)).x;
    return float3(a + (b-a)*u.x + (c-a)*u.y + (a-b-c+d)*u.x*u.y, du * (float2(b-a, c-a) + (a-b-c+d)*u.yx));
  }
  // one angular, half-buried stone per cell at most: slope in xy, coverage in z, shade in w
  static float4 Stone(float2 p, float amount) {
    float2 i = floor(p); float4 h = H(i), h2 = H(i + 71.7);
    if (h2.x > amount) return 0;
    float r = 0.17 + 0.21*h.z*h.z;
    float2 d = frac(p) - 0.5 - (h.xy - 0.5)*(0.86 - 2.0*r);
    float a = h2.y*6.2832; float2 ax = float2(cos(a), sin(a)), ay = float2(-ax.y, ax.x);
    float2 l = float2(dot(d, ax), dot(d, ay) * (1.0 + 0.6*h2.z)) / r;
    // chipped, faceted outline and a rough top, so none of them reads as a round disc
    float3 n1 = V(l*1.9 + h.xy*31.0), n2 = V(l*1.9 + h.zw*57.0);
    l += (float2(n1.x, n2.x) - 0.5) * 0.65;
    float t = lerp(length(l), max(abs(l.x), abs(l.y)) + 0.35*min(abs(l.x), abs(l.y)), 0.65);
    float inside = smoothstep(1.0, 0.68, t);
    float2 out2 = ax*l.x + ay*l.y*(1.0 + 0.6*h2.z);
    float2 g = -out2 * (0.5 + 1.1*smoothstep(0.45, 1.0, t)) + (n1.yz + n2.yz) * 0.35;
    return float4(g * step(t, 1.0), inside, saturate(h.w*0.75 + n1.x*0.4 - 0.05));
  }
  // distance to the nearest border between irregular plates
  static float Crack(float2 p) {
    float2 i = floor(p), f = frac(p); float a = 8.0, b = 8.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
      float2 o = float2(x, y); float d = length(o + H(i + o).xy - f);
      if (d < a) { b = a; a = d; } else b = min(b, d);
    }
    return b - a;
  }
};
float px = max(length(fwidth(P.xy)), 0.001);   // centimetres per pixel
float flatK = smoothstep(0.72, 0.9, N.z);
float bare = (1.0 - cover) * (1.0 - wSnow) * (1.0 - wIce) * (1.0 - puddle);
float3 wob = FD::V(P.xy/9.0), wob2 = FD::V(P.xy/9.0 + 37.1);
float2 warp = float2(wob.x, wob2.x) - 0.5;
float stones = 0.16 + 0.04*wFloor - 0.08*wSand + 0.22*wRock + 0.40*wAsh + 0.70*wGrav - 0.06*wMud;
stones = saturate(stones * (0.3 + 1.4*nB)) * flatK * bare;
float4 cobble = FD::Stone(P.xy/19.0 + warp*0.35, stones*0.8);
float4 grit = FD::Stone(P.xy/5.5 + warp*0.55 + 19.3, saturate(stones*1.6 + 0.12*bare*flatK));
cobble.xyz *= saturate((5.0 - px)/3.0);
grit.xyz *= saturate((1.8 - px)/1.2);
float stone = max(cobble.z, grit.z);
float tone = cobble.z > grit.z ? cobble.w : grit.w;
float2 slope = cobble.z > 0.01 ? cobble.xy : grit.xy;
// cracks open in drying mud, parched ground and bare rock
float dryK = saturate(max(wMud*(1.0 - wet), max(Drought, wDes*(1.0 - wSand))) + 0.55*wRock) * smoothstep(0.35, 0.6, nA + 0.15) * flatK * bare;
float crack = 0;
if (dryK > 0.01 && px < 3.0) crack = (1.0 - smoothstep(0.0, 0.055 + px/34.0, FD::Crack(P.xy/34.0 + warp*0.5))) * dryK * saturate((3.0 - px)/1.5) * (1.0 - stone);
// gentle humps and hollows a few centimetres high
float2 hump = (FD::V(P.xy/47.0).yz * 0.16 + FD::V(P.xy/16.0 + 5.2).yz * 0.11) * flatK * bare * saturate((14.0 - px)/10.0) * (1.0 - 0.6*wSand);
float grainK = (1.0 - cover) * (1.0 - puddle) * (1.0 - wIce) * saturate((2.5 - px)/1.8);
"""


def import_bank_textures():
    src = unreal.Paths.project_dir() + "ArtSource/CC0_Textures"
    for name in ("Bank_Mud", "Bank_Gravel"):
        for suffix in ("Diff", "Norm", "Rough"):
            asset = f"T_{name}_{suffix}"
            if eal.does_asset_exist(f"{TEX_DIR}/{asset}"):
                continue
            task = unreal.AssetImportTask()
            task.filename = f"{src}/{asset}.jpg"
            task.destination_path, task.destination_name = TEX_DIR, asset
            task.automated, task.save = True, True
            at.import_asset_tasks([task])
            tex = eal.load_asset(f"{TEX_DIR}/{asset}")
            if suffix == "Norm":
                tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
                tex.set_editor_property("srgb", False)
            elif suffix == "Rough":
                tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_DEFAULT)
                tex.set_editor_property("srgb", False)
            eal.save_loaded_asset(tex)


def build_terrain():
    mat = open_material("M_Terrain_BiomeBlend")
    mat.set_editor_property("tangent_space_normal", False)
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_SUBSURFACE)
    g = Graph(mat)

    wpos = g.node(unreal.MaterialExpressionWorldPosition)
    vnorm = g.node(unreal.MaterialExpressionVertexNormalWS)
    vc = g.node(unreal.MaterialExpressionVertexColor)
    uv0 = g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=0)
    uv1 = g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=1)
    uv2 = g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=2)
    uv3 = g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=3)
    cam = g.node(unreal.MaterialExpressionCameraPositionWS)
    noise = g.texobj("T_Highland_Rock_Rough", linear=True)
    common = [("UV0", uv0, ""), ("P", wpos, ""), ("N", vnorm, ""), ("VC", vc, ""), ("VA", vc, "A"),
              ("UV1", uv1, ""), ("UV2", uv2, ""), ("UV3", uv3, ""), ("NoiseTex", noise, "")]

    mpc = eal.load_asset("/Game/Environment/Weather/MPC_Weather")
    for pin, pname in (("Cover", "SnowCover"), ("Wetness", "Wetness"), ("Drought", "Drought"), ("Puddle", "Puddle"), ("Rain", "Rain")):
        param = g.node(unreal.MaterialExpressionCollectionParameter, collection=mpc)
        param.set_editor_property("parameter_name", pname)
        common.append((pin, param, ""))

    tracks = g.node(unreal.MaterialExpressionTextureObjectParameter, parameter_name="Tracks",
                    texture=unreal.load_asset("/Engine/EngineResources/Black"),
                    sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    rect = g.node(unreal.MaterialExpressionVectorParameter, parameter_name="TrackRect", default_value=unreal.LinearColor(0, 0, 0, 0))
    common += [("Tracks", tracks, ""), ("TrackRect", rect, "RGBA")]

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

    color = WEIGHTS + helpers + DETAIL + """
#define ALB(t) lerp(FT::Tri(t, S, pn, bl).rgb, FT::Tri(t, S, pf, bl).rgb, 0.45)
#define MUTE(v, k) lerp(dot(v, float3(0.3, 0.59, 0.11)).xxx, v, k)
// meadow drifts between greener and drier over tens of metres instead of one mustard tone
float dry = smoothstep(0.48, 0.76, Texture2DSample(NoiseTex, S, wp/61.0).r);
float3 c = MUTE(ALB(GrassDiff), 0.80) * lerp(float3(0.58, 0.90, 0.60), float3(0.80, 0.88, 0.74), dry);
c = lerp(c, dot(c, float3(0.3,0.59,0.11)) * float3(1.55, 1.2, 0.65), Drought*0.8);
// leaf litter: earthy brown, mottled with grass showing through
if (wFloor > 0.01) c = lerp(c, MUTE(ALB(FloorDiff), 0.42) * float3(0.56, 0.58, 0.52), wFloor * lerp(0.35, 0.85, nB));
if (wGrav > 0.01) c = lerp(c, ALB(GravelDiff) * 0.85, wGrav);
if (wMud > 0.01) c = lerp(c, ALB(MudDiff) * 0.8, wMud);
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
// close-up grain: the gravel scan divided by its own average, so it adds texture but no blotches or baked shade
float3 grain = FT::Tri(GravelDiff, S, P*0.01/1.1, bl).rgb;
float mean = dot(Texture2DSampleLevel(GravelDiff, S, float2(0.5, 0.5), 16.0).rgb, float3(0.3, 0.59, 0.11));
c *= lerp(1.0, clamp(dot(grain, float3(0.3, 0.59, 0.11)) / max(mean, 0.01), 0.55, 1.6), grainK * (0.4 - 0.2*wSand));
// stones take the soil's colour with their own mineral speckle and a dirty contact edge
float3 pebble = lerp(dot(c, float3(0.3, 0.59, 0.11)) * float3(1.08, 1.0, 0.9), c, 0.65) * lerp(0.75, 1.45, tone*tone);
float speck = dot(FT::Tri(RockDiff, S, P*0.01/0.45, bl).rgb, float3(0.3, 0.59, 0.11));
speck /= max(dot(Texture2DSampleLevel(RockDiff, S, float2(0.5, 0.5), 16.0).rgb, float3(0.3, 0.59, 0.11)), 0.01);
pebble *= lerp(1.0, clamp(speck, 0.55, 1.6), 0.75);
c = lerp(c, pebble, smoothstep(0.25, 0.85, stone));
c *= 1.0 - 0.35*saturate(4.0*stone*(1.0 - stone));
c *= 1.0 - 0.55*crack;
if (cover > 0.001) c = lerp(c, saturate(ALB(SnowDiff) * 1.12), cover);
c *= lerp(1.0, 0.45, wet * (1.0 - max(wSnow, cover)));
// muddy standing water, and compacted shaded snow or churned earth inside a print
c = lerp(c, c*0.35 + float3(0.018, 0.013, 0.008), puddle);
c *= lerp(float3(1.0,1.0,1.0), lerp(float3(0.55,0.50,0.45), float3(0.62,0.69,0.80), cover), print);
// beaten earth: packed brown soil with trampled litter, paler in the middle of the path
float trail = saturate(UV3.x + brk*0.5*UV3.x*(1.0 - UV3.x)) * (1.0 - wSnow*0.6);
if (trail > 0.01) {
  float3 earth = lerp(ALB(MudDiff) * float3(1.25, 1.08, 0.88), float3(0.20, 0.14, 0.085), 0.35) * lerp(0.82, 1.18, nB);
  earth = lerp(earth, c*0.75 + float3(0.10, 0.08, 0.055)*wSand, wSand);
  c = lerp(c, earth * lerp(1.0, 0.55, wet), trail*0.92);
}
// caustics: sunlight focused by the ripples on the bed of shallow water. They brighten the albedo,
// so they appear only where the sun really arrives and follow its strength and colour.
float deep = UV3.y*100.0 - P.z;
if (deep > 1.0 && deep < 320.0 && px < 12.0) {
  float2 q = P.xy/48.0;
  float2 q1 = q + 0.45*float2(sin(q.y*1.7 + Time*1.1), cos(q.x*1.3 + Time*0.9));
  float2 q2 = q*1.37 + 7.3 + 0.4*float2(cos(q.y*1.1 - Time*0.8), sin(q.x*1.9 - Time*1.2));
  float l1 = 1.0 - smoothstep(0.0, 0.28, FD::Crack(q1 + Time*0.07));
  float l2 = 1.0 - smoothstep(0.0, 0.28, FD::Crack(q2 - Time*0.06));
  float ca = l1*l1 + l2*l2 + 2.5*l1*l2;
  float fade = smoothstep(1.0, 10.0, deep) * exp(-deep/130.0) * saturate((12.0 - px)/8.0) * smoothstep(0.6, 0.85, N.z);
  c *= 1.0 + (ca*1.15 - 0.22) * fade;
}
return c;
"""
    normal = WEIGHTS + helpers + DETAIL + """
// whiteout triplanar normal mapping, output in world space
#define NRM(t, p2, dx2, dy2) UnpackNormalMap(Texture2DSampleGrad(t, S, p2, dx2, dy2)).xyz
float3 dx = ddx(pn), dy = ddy(pn);
float3 acc = 0;
float2 tz = 0, tx = 0, ty = 0;
#define ADD(tex, w) if (w > 0.01) { \\
  tz = lerp(tz, NRM(tex, pn.xy, dx.xy, dy.xy).xy, w); \\
  if (bl.x > 0.01) tx = lerp(tx, NRM(tex, pn.yz, dx.yz, dy.yz).xy, w); \\
  if (bl.y > 0.01) ty = lerp(ty, NRM(tex, pn.xz, dx.xz, dy.xz).xy, w); }
ADD(GrassNorm, 1.0) ADD(FloorNorm, wFloor) ADD(SandNorm, wSand) ADD(AshNorm, wAsh) ADD(RockNorm, wRock) ADD(SnowNorm, wSnow) ADD(GravelNorm, wGrav) ADD(MudNorm, wMud)
float k = lerp(1.0, 1.5, wRock) * lerp(1.0, 0.35, wIce);
tz *= k; tx *= k; ty *= k;
// large-scale rock relief on cliffs
float2 big = UnpackNormalMap(Texture2DSample(RockNorm, S, (abs(N.x) > abs(N.y) ? pn.yz : pn.xz) * 0.19)).xy * wRock * 0.8;
float3 wn = N;
wn += bl.z * float3(tz.x, tz.y, 0);
wn += bl.x * float3(0, tx.x + big.x, tx.y + big.y);
wn += bl.y * float3(ty.x + big.x, 0, ty.y + big.y);
wn = normalize(wn);
// tiled detail overlay, about a metre across
float3 q = P*0.01/1.1, qx = ddx(q), qy = ddy(q);
float gk = grainK * (1.0 - 0.6*wSand) * 0.7;
if (gk > 0.01) {
  float2 gz = NRM(GravelNorm, q.xy, qx.xy, qy.xy).xy * gk;
  wn += bl.z * float3(gz, 0);
  if (bl.x > 0.01) wn += bl.x * gk * float3(0, NRM(GravelNorm, q.yz, qx.yz, qy.yz).xy);
  if (bl.y > 0.01) { float2 gy = NRM(GravelNorm, q.xz, qx.xz, qy.xz).xy * gk; wn += bl.y * float3(gy.x, 0, gy.y); }
}
// crack walls tip inwards, stones bulge out, the ground rolls a little
float2 sx = ddx(P.xy), sy = ddy(P.xy);
float det = sx.x*sy.y - sx.y*sy.x;
float2 cg = abs(det) > 0.000001 ? float2(sy.y*ddx(crack) - sx.y*ddy(crack), sx.x*ddy(crack) - sy.x*ddx(crack)) / det : float2(0, 0);
wn.xy += -slope*min(stone*3.0, 1.0) - hump + clamp(cg*1.2, -0.8, 0.8);
wn = normalize(wn);
// fresh snow smooths the ground under it
wn = normalize(lerp(wn, N, cover*0.55));
if (inWin > 0.5 && soft > 0.01) {
  float e = 1.5/1024.0;
  float hx = Texture2DSampleLevel(Tracks, TracksSampler, tuv + float2(e,0), 0).r - Texture2DSampleLevel(Tracks, TracksSampler, tuv - float2(e,0), 0).r;
  float hy = Texture2DSampleLevel(Tracks, TracksSampler, tuv + float2(0,e), 0).r - Texture2DSampleLevel(Tracks, TracksSampler, tuv - float2(0,e), 0).r;
  wn = normalize(wn + float3(hx, hy, 0) * 1.6 * soft);
}
// micro-crystals: a few centimetre-sized facets of snow and ice tilt their own way and flash in the sun
float snowy = saturate(max(max(wSnow, cover), wIce));
float2 gc = floor(P.xy/1.6);
float4 gh = FD::H(gc);
float glint = step(0.965, gh.x) * snowy * saturate((3.5 - px)/2.0);
wn = normalize(wn + float3(gh.yz - 0.5, 0) * 0.9 * glint);
if (puddle > 0.001) {
  // still water lies flat; raindrops ring it
  float2 rip = 0;
  if (Rain > 0.01) for (int k = 0; k < 2; k++) {
    float2 q = P.xy/22.0 + k*17.3; float2 id = floor(q);
    float h = frac(sin(dot(id, float2(127.1, 311.7)))*43758.5);
    float t = frac(Time*1.3 + h);
    float2 d = frac(q) - 0.5 - (float2(h, frac(h*71.3)) - 0.5)*0.4;
    float r = length(d);
    rip += normalize(d + 0.0001) * sin((r - t*0.5)*55.0) * smoothstep(0.08, 0.0, abs(r - t*0.5)) * (1.0 - t) * Rain;
  }
  wn = normalize(lerp(wn, float3(rip*0.35, 1.0), puddle));
}
return wn;
"""
    rough = WEIGHTS + helpers + DETAIL + """
#define RGH(t) FT::Tri(t, S, pn, bl).r
float r = RGH(GrassRough);
r = lerp(r, RGH(FloorRough), wFloor);
r = lerp(r, RGH(SandRough), wSand);
r = lerp(r, RGH(AshRough), wAsh);
r = lerp(r, RGH(RockRough), wRock);
r = lerp(r, RGH(GravelRough), wGrav);
r = max(r, 0.7);
r = lerp(r, RGH(MudRough) * 0.6, wMud);
r = lerp(r, 0.55, wSnow);
r = lerp(r, 0.22, wIce);
r = lerp(r, r*0.86, stone);
r = lerp(r, 0.95, crack);
r = lerp(r, 0.55, cover);
r = lerp(r, 0.28, wet * (1.0 - max(wSnow, cover)));
r = lerp(r, 0.75, print);
// old snow is glazed, wet sand near the water line holds a film
r = lerp(r, 0.42, saturate(max(wSnow, cover)) * (1.0 - print));
float shore = wSand * saturate(1.0 - (P.z - max(UV3.y*100.0, -500.0))/70.0) * step(-500.0, UV3.y);
r = lerp(r, 0.16, max(shore, wSand*wet*0.8));
r = lerp(r, 0.25, saturate(1.0 - (P.z - UV3.y*100.0)/35.0) * step(-500.0, UV3.y) * (1.0 - wSand) * (1.0 - wSnow));
// micro-crystals: a few centimetre-sized facets of snow and ice tilt their own way and flash in the sun
float snowy = saturate(max(max(wSnow, cover), wIce));
float2 gc = floor(P.xy/1.6);
float4 gh = FD::H(gc);
float glint = step(0.965, gh.x) * snowy * saturate((3.5 - px)/2.0);
r = lerp(r, 0.09, glint);
// grazing sheen: smooth-ish films look smoother the flatter the view
float graze = pow(1.0 - saturate(dot(N, normalize(Cam - P))), 4.0);
r *= 1.0 - 0.45*graze*saturate(max(max(snowy, wet), shore));
return lerp(r, 0.03, puddle);
"""
    time = g.node(unreal.MaterialExpressionTime)
    nc = g.custom(color, common + [("Time", time, "")] + textures("Diff"), 3)
    nn = g.custom(normal, common + [("Time", time, "")] + textures("Norm", normal=True), 3)
    nr = g.custom(rough, common + [("Cam", cam, "")] + textures("Rough", linear=True), 1)
    mel.connect_material_property(nc, "", unreal.MaterialProperty.MP_BASE_COLOR)
    spec = g.custom("""
float wet = saturate(max(VA, Wetness*0.8));
float snow = saturate(max(VC.g, Cover));
float shore = saturate(UV1.x) * saturate(1.0 - (P.z - UV3.y*100.0)/70.0) * step(-500.0, UV3.y);
return lerp(lerp(0.25, 0.45, snow), 0.55, max(wet, max(shore, saturate(UV2.x))));""",
        [(n_, s_, o_) for n_, s_, o_ in common if n_ in ("P", "VC", "VA", "UV1", "UV2", "UV3", "Wetness", "Cover")], 1)
    # light carried through snow: backlit drifts and ridges glow warm
    sss = g.custom("""
float s = saturate(max(VC.g, Cover*smoothstep(0.55, 0.88, N.z)));
return float3(0.80, 0.66, 0.52) * s;""", [(n_, s_, o_) for n_, s_, o_ in common if n_ in ("N", "VC", "Cover")], 3)
    opacity = g.node(unreal.MaterialExpressionConstant, r=0.35)
    mel.connect_material_property(sss, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    mel.connect_material_property(opacity, "", unreal.MaterialProperty.MP_OPACITY)
    mel.connect_material_property(nn, "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(nr, "", unreal.MaterialProperty.MP_ROUGHNESS)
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
    inputs = [("P", wpos, ""), ("VC", vc, ""), ("T", time, "")]
    # Smooth analytic ripples (gradient noise with exact derivatives), carried along by the river flow
    # in two cross-fading phases. No texture, so there is no grain and no tiling.
    waves = """
struct FW {
  static float2 H(float2 i) { float3 q = frac(i.xyx * float3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33); return frac((q.xx + q.yz) * q.zy) * 2.0 - 1.0; }
  static float2 D(float2 p) {
    float2 i = floor(p), f = frac(p);
    float2 u = f*f*f*(f*(f*6.0-15.0)+10.0), du = 30.0*f*f*(f*(f-2.0)+1.0);
    float2 ga = H(i), gb = H(i+float2(1,0)), gc = H(i+float2(0,1)), gd = H(i+float2(1,1));
    float a = dot(ga, f), b = dot(gb, f-float2(1,0)), c = dot(gc, f-float2(0,1)), d = dot(gd, f-float2(1,1));
    return ga + u.x*(gb-ga) + u.y*(gc-ga) + u.x*u.y*(ga-gb-gc+gd) + du * (u.yx*(a-b-c+d) + float2(b,c) - a);
  }
};
float2 p = P.xy * 0.01;
// falls are steep: no drifting ripples there, the offsets would smear into stripes
float2 flow = (VC.gb * 2.0 - 1.0) * saturate(1.0 - VC.r*4.0);
float2 s = 0;
for (int k = 0; k < 2; ++k) {
  float ph = frac(T*0.25 + k*0.5), w = 1.0 - abs(ph*2.0 - 1.0);
  float2 q = p - flow * (ph - 0.5) * 4.8 + k*17.3;
  // fine ripples fade with distance so far water stays calm instead of sparkling
  float px = length(fwidth(p));
  s += w * 0.030 * FW::D(q/2.9 + T*float2(0.09, 0.05));
  s += w * 0.022 * FW::D(q/1.13 - T*float2(0.11, 0.17)) * saturate(1.0 - px*1.6);
  s += w * 0.012 * FW::D(q/0.43 + T*float2(-0.31, 0.23)) * saturate(1.0 - px*4.0);
  s += 0.5 * 0.014 * FW::D(p/9.7 + T*float2(0.05, -0.04));
}
s *= (1.0 + length(flow)*0.8) * (1.0 - 0.7*saturate(VC.r*3.0));
"""
    color = g.custom(waves + """
// falling water: long soft streaks that run downward
float2 fall = float2((p.x + p.y)*2.3, P.z*0.01*0.55 + T*3.2);
float n = VC.r > 0.02 ? FW::D(fall).x + 0.5*FW::D(fall*float2(2.7, 1.9)).y : FW::D(p*1.7 - flow*T*1.5).x;
float foam = saturate(VC.r*1.6) * saturate(0.65 + n*0.45);
return lerp(float3(0.004, 0.006, 0.006), float3(0.75, 0.80, 0.82), foam);
""", inputs, 3)
    normal = g.custom(waves + "return normalize(float3(-s, 1.0));", inputs, 3)
    rough = g.custom("return lerp(0.035, 0.6, saturate(VC.r*1.5));", [("VC", vc, "")], 1)
    mel.connect_material_property(color, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(normal, "", unreal.MaterialProperty.MP_NORMAL)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    # Light absorbed and scattered per cm of water: clear shallows, green-brown depth.
    slw = g.node(unreal.MaterialExpressionSingleLayerWaterMaterialOutput)
    g.link(g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(0.00012, 0.00022, 0.00020, 0)), slw, "ScatteringCoefficients")
    g.link(g.node(unreal.MaterialExpressionConstant3Vector, constant=unreal.LinearColor(0.0036, 0.0013, 0.0014, 0)), slw, "AbsorptionCoefficients")
    g.link(g.node(unreal.MaterialExpressionConstant, r=0.2), slw, "PhaseG")
    mel.recompile_material(mat)
    eal.save_loaded_asset(mat)


def build_foliage():
    """M_Foliage_SSS: the game gives it each scanned plant's own colour texture at run time."""
    path = f"{MAT_DIR}/M_Foliage_SSS"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    mat = at.create_asset("M_Foliage_SSS", MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mat.set_editor_property("two_sided", True)
    mat.set_editor_property("used_with_instanced_static_meshes", True)
    mat.set_editor_property("used_with_nanite", True)
    g = Graph(mat)
    tex = g.node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name="Diff",
                 texture=unreal.load_asset("/Game/Environment/PropsRealistic/grass_medium_01/grass_medium_01_1k/Textures/grass_medium_01_diff-grass_medium_01_alpha"))
    rnd = g.node(unreal.MaterialExpressionPerInstanceRandom)
    col = g.custom("return T * lerp(float3(0.78, 0.92, 0.66), float3(1.08, 1.04, 0.86), R);", [("T", tex, "RGB"), ("R", rnd, "")], 3)
    trans = g.custom("return C * float3(1.25, 1.1, 0.45);", [("C", col, "")], 3)
    mel.connect_material_property(col, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(trans, "", unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    mel.connect_material_property(tex, "A", unreal.MaterialProperty.MP_OPACITY_MASK)
    mel.connect_material_property(g.node(unreal.MaterialExpressionConstant, r=0.62), "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(g.node(unreal.MaterialExpressionConstant, r=0.3), "", unreal.MaterialProperty.MP_SPECULAR)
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


import_bank_textures()
build_terrain()
build_water()
build_foliage()
enable_instancing_on_props()
print("TERRAIN_MATERIALS_OK")
