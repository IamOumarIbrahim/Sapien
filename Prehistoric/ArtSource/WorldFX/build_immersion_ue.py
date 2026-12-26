"""Materials for ASapienImmersion (storm sky, soft particles, splashes, lens water) and the
Puddle/Rain weather parameters. Re-runnable: replaces its own materials."""
import unreal

eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary
at = unreal.AssetToolsHelpers.get_asset_tools()
FX = "/Game/Environment/Weather"

mpc = eal.load_asset(FX + "/MPC_Weather")
params = list(mpc.get_editor_property("scalar_parameters"))
have = {str(p.get_editor_property("parameter_name")) for p in params}
for name in ("Puddle", "Rain"):
    if name not in have:
        p = unreal.CollectionScalarParameter()
        p.set_editor_property("parameter_name", name)
        params.append(p)
mpc.set_editor_property("scalar_parameters", params)
eal.save_loaded_asset(mpc)

def node(m, cls, **props):
    n = mel.create_material_expression(m, cls, -600, 0)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n

def custom(m, code, inputs, size):
    types = {1: unreal.CustomMaterialOutputType.CMOT_FLOAT1, 3: unreal.CustomMaterialOutputType.CMOT_FLOAT3}
    pins = []
    for name, _, _ in inputs:
        p = unreal.CustomInput(); p.set_editor_property("input_name", name); pins.append(p)
    n = node(m, unreal.MaterialExpressionCustom, code=code, inputs=pins, output_type=types[size])
    for name, src, out in inputs:
        if not mel.connect_material_expressions(src, out, n, name):
            raise RuntimeError(f"cannot connect {name} in {m.get_name()}")
    return n

def scalar(m, name, default=0.0):
    return node(m, unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=float(default))

def vector(m, name):
    return node(m, unreal.MaterialExpressionVectorParameter, parameter_name=name)

def out(src, prop, pin=""):
    mel.connect_material_property(src, pin, getattr(unreal.MaterialProperty, prop))

def new(name, blend, post=False):
    path = f"{FX}/{name}"
    if eal.does_asset_exist(path):
        eal.delete_asset(path)
    m = at.create_asset(name, FX, unreal.Material, unreal.MaterialFactoryNew())
    if post:  # the domain alone: blend, shading and sidedness belong to surface materials
        m.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
        m.set_editor_property("blendable_location", unreal.BlendableLocation.BL_SCENE_COLOR_AFTER_DOF)
    else:
        m.set_editor_property("blend_mode", blend)
        m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        m.set_editor_property("two_sided", True)
    return m

def done(m):
    mel.recompile_material(m); eal.save_loaded_asset(m)

NOISE = """
struct NZ {
  static float H(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
  static float V(float2 p) { float2 i = floor(p), f = frac(p); f = f*f*f*(f*(f*6.0-15.0)+10.0);
    return lerp(lerp(H(i), H(i+float2(1,0)), f.x), lerp(H(i+float2(0,1)), H(i+1.0), f.x), f.y); }
  static float F(float2 p) { float a = 0.5, s = 0; for (int k = 0; k < 5; k++) { s += a*V(p); p = float2(p.x*1.71 - p.y*1.27, p.x*1.27 + p.y*1.71) + 7.1; a *= 0.5; } return s; }
};
"""

# ---- storm sky dome: overcast deck, lightning glow inside the cloud, rainbow opposite a low sun
m = new("M_StormSky", unreal.BlendMode.BLEND_TRANSLUCENT)
m.set_editor_property("use_translucency_vertex_fog", False)
wp = node(m, unreal.MaterialExpressionWorldPosition)
cam = node(m, unreal.MaterialExpressionCameraPositionWS)
t = node(m, unreal.MaterialExpressionTime)
base = [("WP", wp, ""), ("Cam", cam, ""), ("T", t, ""), ("Cover", scalar(m, "Cover"), ""), ("Wind", scalar(m, "Wind", 1), ""),
        ("Bow", scalar(m, "Rainbow"), ""), ("Sun", vector(m, "SunDir"), "")]
SKY = NOISE + """
float3 d = normalize(WP - Cam);
float2 uv = d.xy / (max(d.z, 0.0) + 0.18);
float2 drift = float2(1.0, 0.35) * T * 0.006 * Wind;
float n = NZ::F(uv*1.6 + drift + NZ::F(uv*3.1 - drift*1.7)*0.9);
n = saturate((n - 0.5)*1.25 + 0.5);
float deck = saturate(Cover*1.7 - 0.75 + n*0.9) * smoothstep(-0.02, 0.06, d.z);
// rainbow: 42 degree ring around the point opposite the sun, red outside; a faint second bow reversed
float ang = degrees(acos(clamp(dot(d, -normalize(Sun.xyz)), -1.0, 1.0)));
float u = (ang - 40.4) / 2.0, u2 = (53.5 - ang) / 2.6;
float3 bow = exp(-pow((u - float3(0.78, 0.52, 0.27))*3.6, 2.0)) * smoothstep(-0.35, 0.25, u) * smoothstep(1.35, 0.75, u);
bow += 0.07 * smoothstep(8.0, 0.0, 40.4 - ang) * step(ang, 40.6);   // the sky inside the bow is brighter
bow += 0.3 * saturate(1.5 - abs(u2*3.0 - float3(2.6, 1.6, 0.6))) * step(0, u2) * step(u2, 1);
float b = Bow * smoothstep(-0.01, 0.12, d.z);
"""
col = custom(m, SKY + """
float3 c = Tint.rgb * lerp(1.45, 0.45, smoothstep(0.35, 0.85, NZ::F(uv*2.7 + drift*2.0 + 4.0))) ;
c = lerp(c, Tint.rgb*1.25, smoothstep(0.25, 0.0, d.z));
float near = pow(saturate(dot(d, normalize(FlashDir.xyz))), 6.0);
c += Flash * float3(0.55, 0.62, 0.95) * (0.25 + 2.5*near) * (0.4 + n);
return lerp(bow*1.15 + Tint.rgb*0.35, c, saturate(deck / max(deck + b*0.3, 0.001)));
""", base + [("Tint", vector(m, "Tint"), ""), ("Flash", scalar(m, "Flash"), ""), ("FlashDir", vector(m, "FlashDir"), "")], 3)
op = custom(m, SKY + """float veil = 0.75 + 0.5*NZ::F(uv*2.2 + 3.0);
return saturate(max(deck, dot(bow, float3(0.34,0.34,0.34)) * b * veil * 0.6));""", base, 1)
out(col, "MP_EMISSIVE_COLOR"); out(op, "MP_OPACITY")
done(m)

# ---- soft particles built on the CPU: vertex colour is the tint; UV1.x picks the shape, UV1.y is a seed
def soft(name, blend):
    m = new(name, blend)
    u0 = node(m, unreal.MaterialExpressionTextureCoordinate, coordinate_index=0)
    u1 = node(m, unreal.MaterialExpressionTextureCoordinate, coordinate_index=1)
    vc = node(m, unreal.MaterialExpressionVertexColor)
    op = custom(m, NOISE + """
float2 d = U0*2.0 - 1.0;
float a;
if (U1.x < 0.5)      a = saturate(1.0 - dot(d,d)) * saturate(NZ::F(U0*3.0 + U1.y*31.0 + T*0.4)*2.2 - 0.45);  // vapour, dust
else if (U1.x < 1.5) { float w = 0.62*(1.0 - d.y*d.y) * (0.85 + 0.15*sin(d.y*19.0));                        // leaf
                       a = step(abs(d.x), w) * step(abs(d.y), 0.98); }
else if (U1.x < 2.5) a = smoothstep(1.0, 0.55, length(d*float2(1.5, 1.0)));                                 // petal
else if (U1.x > 3.5) { float wing = abs(d.x); float lead = 0.15 - 0.5*wing*wing;                             // bird
                       float wide = lerp(0.30, 0.04, wing) * (U1.y > 0.5 ? 1.5 : 1.0);
                       a = smoothstep(0.06, 0.0, abs(d.y - lead) - wide) * step(wing, 0.98);
                       a = max(a, smoothstep(1.0, 0.7, length(d*float2(9.0, 2.2)))); }
else                 a = pow(saturate(1.0 - length(d)), 2.0);                                               // glow
return a * A * saturate((Depth - 25.0)/60.0);
""", [("U0", u0, ""), ("U1", u1, ""), ("A", vc, "A"), ("T", node(m, unreal.MaterialExpressionTime), ""),
      ("Depth", node(m, unreal.MaterialExpressionPixelDepth), "")], 1)
    col = custom(m, """
float shade = 1.0;
if (U1.x > 0.5 && U1.x < 1.5) shade = (0.75 + 0.35*U0.y) * (abs(U0.x - 0.5) < 0.025 ? 0.55 : 1.0);
return C * shade;
""", [("C", vc, "RGB"), ("U0", u0, ""), ("U1", u1, "")], 3)
    out(col, "MP_EMISSIVE_COLOR"); out(op, "MP_OPACITY")
    done(m)

soft("M_Soft", unreal.BlendMode.BLEND_TRANSLUCENT)
soft("M_SoftGlow", unreal.BlendMode.BLEND_ADDITIVE)

# ---- rain splashes: flat quads on the ground, each running its own ring-and-droplet cycle
m = new("M_Splash", unreal.BlendMode.BLEND_TRANSLUCENT)
u0 = node(m, unreal.MaterialExpressionTextureCoordinate, coordinate_index=0)
u1 = node(m, unreal.MaterialExpressionTextureCoordinate, coordinate_index=1)
op = custom(m, """
float f = frac(T*2.4 + U1.x);
float on = step(U1.y, Amount);
float r = length(U0*2.0 - 1.0);
float ring = smoothstep(0.16, 0.0, abs(r - f*0.9)) * (1.0 - f);
float crown = smoothstep(0.3, 0.0, r) * saturate(1.0 - f*5.0);
return (ring*0.55 + crown) * on * Amount * 0.6;
""", [("U0", u0, ""), ("U1", u1, ""), ("T", node(m, unreal.MaterialExpressionTime), ""), ("Amount", scalar(m, "Amount"), "")], 1)
out(vector(m, "Color"), "MP_EMISSIVE_COLOR"); out(op, "MP_OPACITY")
done(m)

# ---- on the eye: running raindrops, frost creeping in from the edges, grit and ash
m = new("M_Lens", None, post=True)
scene = node(m, unreal.MaterialExpressionSceneTexture, scene_texture_id=unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
code = NOISE + """
float2 uv = GetSceneTextureUV(Parameters);
float2 s = ViewportUV;
float2 asp = float2(1.78, 1.0);
float2 off = 0; float rim = 0;
if (Drops > 0.01) for (int k = 0; k < 2; k++) {
  float cells = k == 0 ? 7.0 : 16.0;
  float2 q = s*asp*cells; q.y -= T * (k == 0 ? 0.25 : 0.08);
  float2 id = floor(q); float h = NZ::H(id + k*13.0);
  float life = frac(T*0.11 + h*7.0);
  if (h < Drops*0.45) {
    float2 c = frac(q) - 0.5 - (float2(NZ::H(id+3.0), NZ::H(id+9.0)) - 0.5)*0.55;
    float r = length(c * float2(1.0, 0.82));
    float m = smoothstep(0.2, 0.14, r) * smoothstep(1.0, 0.6, life);
    off += -c * m * 0.09 / cells * 4.0;
    rim += m * smoothstep(0.08, 0.19, r);
  }
}
// water running down the glass in thin wandering trails
if (Drops > 0.05) {
  float2 q = s*float2(26.0, 2.2); float col = floor(q.x);
  float h = NZ::H(float2(col, 7.0));
  float fall = frac(q.y*0.45 - T*(0.10 + 0.22*h) + h*9.0);
  float x = frac(q.x) - 0.5 + 0.18*sin(s.y*34.0 + h*40.0);
  float trail = step(1.0 - Drops*0.45, h) * smoothstep(0.16, 0.02, abs(x)) * smoothstep(0.55, 1.0, fall);
  off += float2(-x, 0.04) * trail * 0.035;
  rim += trail * 0.35;
}
float2 at = uv + off*View.BufferSizeAndInvSize.zw*View.ViewSizeAndInvSize.xy;
float3 c = SceneTextureLookup(at, 14, false).rgb;
c *= 1.0 + rim*0.25;
if (Mist > 0.01) {
  // condensation: a soft fogged ring at the edge of the glass, wiped where the water has run
  float fog = saturate(smoothstep(0.55, 1.35, length((s - 0.5)*float2(1.25, 1.0))*1.45 + (NZ::F(s*asp*7.0) - 0.5)*0.5) * Mist) * saturate(1.0 - rim*2.0);
  float3 blur = 0;
  for (int k = 0; k < 8; k++) { float a = k*0.785; blur += SceneTextureLookup(uv + float2(cos(a), sin(a))*View.ViewSizeAndInvSize.zw*View.ViewSizeAndInvSize.xy*View.BufferSizeAndInvSize.zw*7.0, 14, false).rgb; }
  c = lerp(c, blur/8.0*0.95 + 0.025*Lum, fog*0.85);
}
float edge = length((s - 0.5) * float2(1.25, 1.0)) * 1.45;
if (Frost > 0.01) {
  float n = NZ::F(s*asp*9.0) * 0.6 + NZ::F(s*asp*41.0) * 0.4;
  float f = smoothstep(0.0, 0.35, edge - 1.05 + Frost*0.42 + (n - 0.5)*0.75);
  float3 ice = float3(0.55, 0.66, 0.78) * (0.55 + 0.9*n) * max(Lum, 0.06);
  c = lerp(c, ice, f*0.85);
}
if (Grit > 0.01) {
  float v = smoothstep(0.55, 1.25, edge) * Grit;
  float speck = step(0.985, NZ::H(floor(s*asp*260.0) + floor(T*11.0)));
  c = lerp(c, GritColor.rgb*max(Lum, 0.05), v*0.6 + speck*Grit*0.35);
}
return c;
"""
n = custom(m, code, [("Scene", scene, "Color"), ("ViewportUV", node(m, unreal.MaterialExpressionScreenPosition), "ViewportUV"),
                     ("T", node(m, unreal.MaterialExpressionTime), ""), ("Drops", scalar(m, "Drops"), ""),
                     ("Frost", scalar(m, "Frost"), ""), ("Mist", scalar(m, "Mist"), ""), ("Grit", scalar(m, "Grit"), ""), ("Lum", scalar(m, "Lum", 1), ""),
                     ("GritColor", vector(m, "GritColor"), "")], 3)
out(n, "MP_EMISSIVE_COLOR")
done(m)
# ---- eclipse rays and diamond ring, drawn over the corona
m = new("M_CoronaRays", unreal.BlendMode.BLEND_ADDITIVE)
u0 = node(m, unreal.MaterialExpressionTextureCoordinate, coordinate_index=0)
col = custom(m, NOISE + """
float2 d = U0*2.0 - 1.0; float r = length(d); float a = atan2(d.y, d.x);
float2 ring = float2(cos(a), sin(a));
float rays = pow(NZ::F(ring*5.0 + T*0.12), 3.0)*2.2 + pow(NZ::F(ring*13.0 - T*0.31 + 4.0), 4.0)*2.0;
float limb = 0.125;
float body = rays * exp(-max(r - limb, 0.0)*5.5) * smoothstep(limb, limb + 0.02, r) * smoothstep(1.0, 0.6, r);
float2 p = d - float2(cos(0.7), sin(0.7))*limb;
float pulse = pow(0.5 + 0.5*sin(T*0.55), 4.0);
float gem = exp(-dot(p, p)*1800.0)*14.0 + exp(-abs(p.x)*160.0 - abs(p.y)*9.0)*2.0 + exp(-abs(p.y)*160.0 - abs(p.x)*9.0)*2.0;
return (float3(0.85, 0.90, 1.0)*body*1.6 + float3(1.0, 0.93, 0.82)*gem*pulse) * Amount;
""", [("U0", u0, ""), ("T", node(m, unreal.MaterialExpressionTime), ""), ("Amount", scalar(m, "Amount"), "")], 3)
out(col, "MP_EMISSIVE_COLOR")
done(m)

# ---- volcano ash: a rolling dark puff, lit orange from the crater while it is low
m = new("M_AshPlume", unreal.BlendMode.BLEND_TRANSLUCENT)
u0 = node(m, unreal.MaterialExpressionTextureCoordinate, coordinate_index=0)
base = [("U0", u0, ""), ("T", node(m, unreal.MaterialExpressionTime), ""), ("Seed", scalar(m, "Seed"), "")]
PUFF = NOISE + """
float2 d = U0*2.0 - 1.0;
float2 q = U0*3.2 + Seed;
float warp = NZ::F(q*1.7 - T*0.05);
float n = NZ::F(q*1.4 + warp*1.8 + float2(0.0, T*0.07));
"""
col = custom(m, PUFF + """
float lit = saturate(0.55 - d.y*0.3 + (n - 0.5)*2.0);
float3 c = lerp(float3(0.012, 0.010, 0.010), float3(0.16, 0.14, 0.13), lit) * Lum;
return c + float3(2.6, 0.55, 0.06) * Heat * smoothstep(0.35, 0.75, n);
""", base + [("Heat", scalar(m, "Heat"), ""), ("Lum", scalar(m, "Lum", 1), "")], 3)
op = custom(m, PUFF + "return saturate((1.0 - length(d) + (n - 0.5)*1.5)*2.2) * Opacity;", base + [("Opacity", scalar(m, "Opacity"), "")], 1)
out(col, "MP_EMISSIVE_COLOR"); out(op, "MP_OPACITY")
done(m)
unreal.log("SAPIEN_IMMERSION_OK")
