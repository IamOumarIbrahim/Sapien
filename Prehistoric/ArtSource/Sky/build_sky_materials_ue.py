import unreal
import os

SRC_DIR = "/home/oumar/Sapien/Prehistoric/ArtSource/Sky"
DEST_PATH = "/Game/Environment/Sky"

mel = unreal.MaterialEditingLibrary
at = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary

def import_tex(filename, asset_name, is_normal=False):
    task = unreal.AssetImportTask()
    task.filename = os.path.join(SRC_DIR, filename)
    task.destination_path = DEST_PATH
    task.destination_name = asset_name
    task.automated = True
    task.replace_existing = True
    task.save = True
    at.import_asset_tasks([task])
    t = unreal.load_asset(f"{DEST_PATH}/{asset_name}")
    if is_normal and t:
        t.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        t.set_editor_property("srgb", False)
    if t:
        eal.save_loaded_asset(t)
    return t

t_moon_alb = import_tex("T_Celestial_MoonAlbedo.png", "T_Celestial_MoonAlbedo", False)
t_moon_nrm = import_tex("T_Celestial_MoonNormal.png", "T_Celestial_MoonNormal", True)
t_stars    = import_tex("T_Celestial_StarmapNASA.png", "T_Celestial_StarmapNASA", False)
# Stars are one or two texels wide: no mips (they would fade out), no block-noisy BC1, always resident.
t_stars.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)
t_stars.set_editor_property("mip_gen_settings", unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
t_stars.set_editor_property("never_stream", True)
eal.save_loaded_asset(t_stars)
t_sun      = import_tex("T_Celestial_Sun.png",        "T_Celestial_Sun",        False)
t_corona   = import_tex("T_Celestial_Corona.png",     "T_Celestial_Corona",     False)
t_halo     = import_tex("T_Celestial_MoonHalo.png",   "T_Celestial_MoonHalo",   False)

def make_material(name):
    full = f"{DEST_PATH}/{name}"
    if eal.does_asset_exist(full):
        eal.delete_asset(full)
    mat = at.create_asset(name, DEST_PATH, unreal.Material, unreal.MaterialFactoryNew())
    mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    return mat

def add_const(mat, val, x, y):
    n = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, x, y)
    n.set_editor_property("r", float(val))
    return n

def add_scalar(mat, pname, val, x, y):
    n = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, x, y)
    n.set_editor_property("parameter_name", pname)
    n.set_editor_property("default_value", float(val))
    return n

def add_vec(mat, pname, rgba, x, y):
    n = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, x, y)
    n.set_editor_property("parameter_name", pname)
    n.set_editor_property("default_value", unreal.LinearColor(*rgba))
    return n

def add_op(mat, cls, a, b, x, y, a_out="", b_out=""):
    n = mel.create_material_expression(mat, cls, x, y)
    mel.connect_material_expressions(a, a_out, n, "A")
    mel.connect_material_expressions(b, b_out, n, "B")
    return n

# ==============================================================================
# 1. M_Celestial_Sun — Unlit warm granulation disc with crisp bloom
# ==============================================================================
m_sun = make_material("M_Celestial_Sun")
s_tex = mel.create_material_expression(m_sun, unreal.MaterialExpressionTextureSample, -420, 0)
s_tex.texture = t_sun
s_col = add_vec(m_sun, "SunColor", (1.0, 0.92, 0.78, 1.0), -420, 220)
s_int = add_scalar(m_sun, "SunIntensity", 12.0, -420, 400)
s_m1  = add_op(m_sun, unreal.MaterialExpressionMultiply, s_tex, s_col, -180, 80, "RGB", "")
s_m2  = add_op(m_sun, unreal.MaterialExpressionMultiply, s_m1, s_int, 20, 140)
mel.connect_material_property(s_m2, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
eal.save_loaded_asset(m_sun)

# ==============================================================================
# 2. M_Celestial_Moon — Single-angle phase terminator + 2K crater relief + Earthshine + Lunar Eclipse Umbra gradient
# ==============================================================================
m_moon = make_material("M_Celestial_Moon")

tex_alb = mel.create_material_expression(m_moon, unreal.MaterialExpressionTextureSample, -980, -320)
tex_alb.texture = t_moon_alb

tex_nrm = mel.create_material_expression(m_moon, unreal.MaterialExpressionTextureSample, -980, -40)
tex_nrm.texture = t_moon_nrm
tex_nrm.sampler_type = unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL

# Transform crater normal Tangent -> World, blend 30% with sphere VertexNormalWS (Ng)
nrm_ws = mel.create_material_expression(m_moon, unreal.MaterialExpressionTransform, -760, -40)
mel.connect_material_expressions(tex_nrm, "RGB", nrm_ws, "")

v_ng = mel.create_material_expression(m_moon, unreal.MaterialExpressionVertexNormalWS, -760, 120)

n_lerp = mel.create_material_expression(m_moon, unreal.MaterialExpressionLinearInterpolate, -560, 40)
n_lerp.set_editor_property("const_alpha", 0.30)
mel.connect_material_expressions(v_ng, "", n_lerp, "A")
mel.connect_material_expressions(nrm_ws, "", n_lerp, "B")

n_norm = mel.create_material_expression(m_moon, unreal.MaterialExpressionNormalize, -380, 40)
mel.connect_material_expressions(n_lerp, "", n_norm, "")

# PhaseLightDir = normalize(sin(Phi)*R - cos(Phi)*V), passed from C++
p_sdir = add_vec(m_moon, "SunDirWorld", (1.0, 0.0, 0.0, 0.0), -760, 280)
sdir_norm = mel.create_material_expression(m_moon, unreal.MaterialExpressionNormalize, -560, 280)
mel.connect_material_expressions(p_sdir, "", sdir_norm, "")

# Crisp yet natural lunar terminator driven by sphere normal Ng: smoothstep(-0.06, 0.13, dot(Ng, S))
dot_ng = add_op(m_moon, unreal.MaterialExpressionDotProduct, v_ng, sdir_norm, -380, 220)
lit_step = mel.create_material_expression(m_moon, unreal.MaterialExpressionSmoothStep, -200, 220)
c_min = add_const(m_moon, -0.06, -380, 340)
c_max = add_const(m_moon,  0.13, -380, 420)
mel.connect_material_expressions(c_min, "", lit_step, "Min")
mel.connect_material_expressions(c_max, "", lit_step, "Max")
mel.connect_material_expressions(dot_ng, "", lit_step, "Value")

# Crater shading: saturate(dot(N, S)) * 0.72 + 0.28
dot_n = add_op(m_moon, unreal.MaterialExpressionDotProduct, n_norm, sdir_norm, -200, 40)
sat_n = mel.create_material_expression(m_moon, unreal.MaterialExpressionSaturate, -40, 40)
mel.connect_material_expressions(dot_n, "", sat_n, "")
c_072 = add_const(m_moon, 0.72, -200, -60)
c_028 = add_const(m_moon, 0.28, -40, -60)
sh_m  = add_op(m_moon, unreal.MaterialExpressionMultiply, sat_n, c_072, 100, 20)
sh_a  = add_op(m_moon, unreal.MaterialExpressionAdd, sh_m, c_028, 220, 20)
lit_sh = add_op(m_moon, unreal.MaterialExpressionMultiply, lit_step, sh_a, 340, 120)

# Earthshine on dark hemisphere: (1 - lit) * Earthshine * CoolBlueTint
one_m = mel.create_material_expression(m_moon, unreal.MaterialExpressionOneMinus, -40, 260)
mel.connect_material_expressions(lit_step, "", one_m, "")
p_es = add_scalar(m_moon, "Earthshine", 0.025, -40, 360)
es_w = add_op(m_moon, unreal.MaterialExpressionMultiply, one_m, p_es, 120, 300)
es_col = add_vec(m_moon, "EarthshineTint", (0.55, 0.68, 0.95, 1.0), 120, 420)
es_rgb = add_op(m_moon, unreal.MaterialExpressionMultiply, es_w, es_col, 260, 340)

# Normal Moon Tint + Lunar Eclipse Umbra Gradient (deep umber core -> copper -> cool blue-grey edge)
p_tint  = add_vec(m_moon, "MoonTint", (0.96, 0.96, 0.94, 1.0), 120, -240)
p_umbra = add_scalar(m_moon, "UmbraAmount", 0.0, 120, -400)
p_uaxis = add_vec(m_moon, "UmbraAxis", (0.4, 0.8, 0.4, 0.0), -560, -480)
uaxis_n = mel.create_material_expression(m_moon, unreal.MaterialExpressionNormalize, -380, -480)
mel.connect_material_expressions(p_uaxis, "", uaxis_n, "")

# u = saturate(dot(Ng, UmbraAxis) * 0.5 + 0.5)
udot = add_op(m_moon, unreal.MaterialExpressionDotProduct, v_ng, uaxis_n, -220, -480)
c_half1 = add_const(m_moon, 0.5, -380, -380)
umul = add_op(m_moon, unreal.MaterialExpressionMultiply, udot, c_half1, -80, -480)
uadd = add_op(m_moon, unreal.MaterialExpressionAdd, umul, c_half1, 40, -480)
usat = mel.create_material_expression(m_moon, unreal.MaterialExpressionSaturate, 160, -480)
mel.connect_material_expressions(uadd, "", usat, "")

# Two-stop umbra gradient: deep umber-red core (0.14,0.012,0.003) -> glowing copper (0.78,0.14,0.022) -> blue-grey penumbral rim (0.44,0.50,0.65)
col_core   = add_vec(m_moon, "UmbraCoreColor", (0.14, 0.012, 0.003, 1.0), 160, -640)
col_copper = add_vec(m_moon, "UmbraCopperColor", (0.78, 0.14, 0.022, 1.0), 160, -780)
col_rim    = add_vec(m_moon, "UmbraRimColor", (0.44, 0.50, 0.65, 1.0), 320, -780)

c_upow = add_const(m_moon, 1.45, 160, -560)
usat_pow = mel.create_material_expression(m_moon, unreal.MaterialExpressionPower, 250, -520)
mel.connect_material_expressions(usat, "", usat_pow, "Base")
mel.connect_material_expressions(c_upow, "", usat_pow, "Exp")

u_lerp1 = mel.create_material_expression(m_moon, unreal.MaterialExpressionLinearInterpolate, 360, -560)
mel.connect_material_expressions(col_core, "", u_lerp1, "A")
mel.connect_material_expressions(col_copper, "", u_lerp1, "B")
mel.connect_material_expressions(usat_pow, "", u_lerp1, "Alpha")

# Narrow penumbral edge only for u > 0.80
rim_step = mel.create_material_expression(m_moon, unreal.MaterialExpressionSmoothStep, 340, -420)
c_r0 = add_const(m_moon, 0.80, 160, -340)
c_r1 = add_const(m_moon, 1.00, 160, -280)
mel.connect_material_expressions(c_r0, "", rim_step, "Min")
mel.connect_material_expressions(c_r1, "", rim_step, "Max")
mel.connect_material_expressions(usat, "", rim_step, "Value")

u_lerp2 = mel.create_material_expression(m_moon, unreal.MaterialExpressionLinearInterpolate, 500, -500)
mel.connect_material_expressions(u_lerp1, "", u_lerp2, "A")
mel.connect_material_expressions(col_rim, "", u_lerp2, "B")
mel.connect_material_expressions(rim_step, "", u_lerp2, "Alpha")

# Final tint = lerp(MoonTint, UmbraGradient, UmbraAmount)
final_tint = mel.create_material_expression(m_moon, unreal.MaterialExpressionLinearInterpolate, 500, -240)
mel.connect_material_expressions(p_tint, "", final_tint, "A")
mel.connect_material_expressions(u_lerp2, "", final_tint, "B")
mel.connect_material_expressions(p_umbra, "", final_tint, "Alpha")

# Combine: Albedo * (lit_sh * final_tint + es_rgb) * MoonEmissive
lit_col = add_op(m_moon, unreal.MaterialExpressionMultiply, lit_sh, final_tint, 620, 20)
tot_light = add_op(m_moon, unreal.MaterialExpressionAdd, lit_col, es_rgb, 760, 120)
alb_lit = add_op(m_moon, unreal.MaterialExpressionMultiply, tex_alb, tot_light, 900, 40, "RGB", "")
p_em = add_scalar(m_moon, "MoonEmissive", 1.05, 760, 260)
out_moon = add_op(m_moon, unreal.MaterialExpressionMultiply, alb_lit, p_em, 1040, 100)
mel.connect_material_property(out_moon, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
eal.save_loaded_asset(m_moon)

# ==============================================================================
# 3. M_Celestial_StarDome — 3D Starfield + Horizon Airmass Extinction + Zenith/Horizon Twilight Glow
# ==============================================================================
m_star = make_material("M_Celestial_StarDome")
m_star.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
m_star.set_editor_property("two_sided", True)

# Sample by view direction, not by the sphere's mesh UVs (those stretch and pinch the sky).
wpos = mel.create_material_expression(m_star, unreal.MaterialExpressionWorldPosition, -1400, -140)
lpos = mel.create_material_expression(m_star, unreal.MaterialExpressionTransformPosition, -1200, -140)
lpos.set_editor_property("transform_source_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_WORLD)
lpos.set_editor_property("transform_type", unreal.MaterialPositionTransformSource.TRANSFORMPOSSOURCE_LOCAL)
mel.connect_material_expressions(wpos, "", lpos, "")
tobj = mel.create_material_expression(m_star, unreal.MaterialExpressionTextureObject, -1200, 20)
tobj.set_editor_property("texture", t_stars)
st_tex = mel.create_material_expression(m_star, unreal.MaterialExpressionCustom, -900, -140)
inputs = []
for n in ("P", "Tex"):
    ci = unreal.CustomInput()
    ci.set_editor_property("input_name", n)
    inputs.append(ci)
st_tex.set_editor_property("inputs", inputs)
st_tex.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
# Map: equatorial, RA 0h in the middle, RA increasing to the left. Y is flipped for UE's left-handed axes.
st_tex.set_editor_property("code", """float3 d = normalize(P);
float2 uv = float2(frac(0.5 - atan2(-d.y, d.x) / 6.2831853), acos(clamp(d.z, -1.0, 1.0)) / 3.14159265);
float3 t = Texture2DSampleLevel(Tex, TexSampler, uv, 0).rgb;
// Keep the gaps between stars black; stars and the galaxy stay bright.
float3 c = t * t / (t + 0.010) * 3.2;
// glare: only the brightest stars spread a soft four-point glow
uint w, h; Tex.GetDimensions(w, h);
float2 px = 1.0 / float2(w, h);
float3 g = 0;
for (int k = 1; k <= 3; ++k) {
  float f = 0.22 / (k*k);
  g += f * max(Texture2DSampleLevel(Tex, TexSampler, uv + float2(px.x*k*1.4, 0), 0).rgb - 0.45, 0);
  g += f * max(Texture2DSampleLevel(Tex, TexSampler, uv - float2(px.x*k*1.4, 0), 0).rgb - 0.45, 0);
  g += f * max(Texture2DSampleLevel(Tex, TexSampler, uv + float2(0, px.y*k*1.4), 0).rgb - 0.45, 0);
  g += f * max(Texture2DSampleLevel(Tex, TexSampler, uv - float2(0, px.y*k*1.4), 0).rgb - 0.45, 0);
}
c += g * 2.2;
// stars shimmer, most near the horizon where the air is thickest
float seed = frac(sin(dot(floor(d*420.0), float3(12.9898, 78.233, 37.719))) * 43758.5453);
float amp = lerp(0.35, 0.06, saturate(d.z*2.0));
return c * (1.0 + amp * sin(View.GameTime * (2.0 + 5.0*seed) + seed*40.0));""")
mel.connect_material_expressions(lpos, "", st_tex, "P")
mel.connect_material_expressions(tobj, "", st_tex, "Tex")
st_int = add_scalar(m_star, "StarIntensity", 1.0, -720, 80)

# Direction Z from dome center using -VertexNormalWS (sphere normals point outward; for inner dome, Z = VertexNormalWS.Z)
v_norm = mel.create_material_expression(m_star, unreal.MaterialExpressionVertexNormalWS, -920, 260)
mask_z = mel.create_material_expression(m_star, unreal.MaterialExpressionComponentMask, -720, 260)
mask_z.set_editor_property("r", False)
mask_z.set_editor_property("g", False)
mask_z.set_editor_property("b", True)
mask_z.set_editor_property("a", False)
mel.connect_material_expressions(v_norm, "", mask_z, "")

# Smooth horizon airmass extinction: smoothstep(0.02, 0.24, Z) * 0.85 + 0.15 * smoothstep(0.0, 0.08, Z)
ext_step = mel.create_material_expression(m_star, unreal.MaterialExpressionSmoothStep, -480, 220)
c_e0 = add_const(m_star, 0.015, -720, 380)
c_e1 = add_const(m_star, 0.26,  -720, 460)
mel.connect_material_expressions(c_e0, "", ext_step, "Min")
mel.connect_material_expressions(c_e1, "", ext_step, "Max")
mel.connect_material_expressions(mask_z, "", ext_step, "Value")

st_m1 = add_op(m_star, unreal.MaterialExpressionMultiply, st_tex, st_int, -420, -40, "", "")
st_m2 = add_op(m_star, unreal.MaterialExpressionMultiply, st_m1, ext_step, -220, 20)

# Subtle atmospheric horizon glow (cool deep navy at night, 360-deg warm orange during Solar Eclipse Totality!)
# + twilight zenith glow (deep blue RGB(20,30,60) during Solar Eclipse Totality!)
z_sat = mel.create_material_expression(m_star, unreal.MaterialExpressionSaturate, -480, 420)
mel.connect_material_expressions(mask_z, "", z_sat, "")
z_inv = mel.create_material_expression(m_star, unreal.MaterialExpressionOneMinus, -320, 420)
mel.connect_material_expressions(z_sat, "", z_inv, "")
c_p5 = add_const(m_star, 5.0, -320, 520)
h_pow = mel.create_material_expression(m_star, unreal.MaterialExpressionPower, -160, 440)
mel.connect_material_expressions(z_inv, "", h_pow, "Base")
mel.connect_material_expressions(c_p5, "", h_pow, "Exp")

# Above-horizon mask so glow doesn't leak below ground
above_h = mel.create_material_expression(m_star, unreal.MaterialExpressionSmoothStep, -320, 620)
c_ah0 = add_const(m_star, -0.20, -480, 620)
c_ah1 = add_const(m_star, -0.06, -480, 700)
mel.connect_material_expressions(c_ah0, "", above_h, "Min")
mel.connect_material_expressions(c_ah1, "", above_h, "Max")
mel.connect_material_expressions(mask_z, "", above_h, "Value")

p_hglow = add_vec(m_star, "HorizonGlowColor", (0.012, 0.022, 0.045, 1.0), -160, 620)
p_zglow = add_vec(m_star, "ZenithGlowColor",  (0.002, 0.004, 0.010, 1.0), -160, 800)

h_band = add_op(m_star, unreal.MaterialExpressionMultiply, h_pow, p_hglow, 20, 480)
z_band = add_op(m_star, unreal.MaterialExpressionMultiply, z_sat, p_zglow, 20, 680)
sky_glow_raw = add_op(m_star, unreal.MaterialExpressionAdd, h_band, z_band, 160, 560)
sky_glow = add_op(m_star, unreal.MaterialExpressionMultiply, sky_glow_raw, above_h, 300, 560)

# Warm band on the horizon around the rising or setting sun
p_sun = add_vec(m_star, "SunDirWorld", (1.0, 0.0, 0.0, 0.0), -160, 980)
p_warm = add_vec(m_star, "SunGlowColor", (0.0, 0.0, 0.0, 1.0), -160, 1150)
band = mel.create_material_expression(m_star, unreal.MaterialExpressionCustom, 160, 1000)
pins = []
for n in ("N", "S", "C"):
    ci = unreal.CustomInput()
    ci.set_editor_property("input_name", n)
    pins.append(ci)
band.set_editor_property("inputs", pins)
band.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
band.set_editor_property("code", """float3 d = normalize(N);
float az = saturate(dot(normalize(d.xy + 1e-5), normalize(S.xy + 1e-5)) * 0.5 + 0.5);
float low = exp(-abs(d.z - 0.02) * 9.0) * smoothstep(-0.08, 0.0, d.z);
return C.rgb * low * pow(az, 4.0);""")
mel.connect_material_expressions(v_norm, "", band, "N")
mel.connect_material_expressions(p_sun, "", band, "S")
mel.connect_material_expressions(p_warm, "", band, "C")
glow_all = add_op(m_star, unreal.MaterialExpressionAdd, sky_glow, band, 320, 700)
st_final = add_op(m_star, unreal.MaterialExpressionAdd, st_m2, glow_all, 420, 160)
mel.connect_material_property(st_final, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
eal.save_loaded_asset(m_star)

# ==============================================================================
# 4. M_Celestial_Corona — Additive asymmetric multi-streamer corona + chromosphere + diamond ring
# ==============================================================================
m_cor = make_material("M_Celestial_Corona")
m_cor.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
m_cor.set_editor_property("two_sided", True)
c_tex = mel.create_material_expression(m_cor, unreal.MaterialExpressionTextureSample, -420, 0)
c_tex.texture = t_corona
c_int = add_scalar(m_cor, "CoronaIntensity", 3.5, -420, 220)
c_mul = add_op(m_cor, unreal.MaterialExpressionMultiply, c_tex, c_int, -140, 80, "RGB", "")
mel.connect_material_property(c_mul, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
eal.save_loaded_asset(m_cor)

# ==============================================================================
# 5. M_Celestial_MoonHalo — Additive soft atmospheric lunar scatter halo
# ==============================================================================
m_halo = make_material("M_Celestial_MoonHalo")
m_halo.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
m_halo.set_editor_property("two_sided", True)
h_tex = mel.create_material_expression(m_halo, unreal.MaterialExpressionTextureSample, -420, 0)
h_tex.texture = t_halo
h_col = add_vec(m_halo, "HaloColor", (0.72, 0.82, 1.0, 1.0), -420, 200)
h_int = add_scalar(m_halo, "HaloIntensity", 0.35, -420, 380)
h_m1  = add_op(m_halo, unreal.MaterialExpressionMultiply, h_tex, h_col, -180, 80, "RGB", "")
h_m2  = add_op(m_halo, unreal.MaterialExpressionMultiply, h_m1, h_int, 20, 160)
mel.connect_material_property(h_m2, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
eal.save_loaded_asset(m_halo)

print("SKY_MATERIALS_V3_OK")
