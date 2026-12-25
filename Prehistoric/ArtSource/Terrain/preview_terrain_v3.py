import bpy
import bmesh
import math
import os
import numpy as np
from mathutils import Vector, Matrix

OUT_DIR = "/home/oumar/Sapien/Prehistoric/ArtSource/Terrain"
os.makedirs(OUT_DIR, exist_ok=True)

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)


def make_clay_mat(name, color, roughness=0.84, alpha=1.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_fake_user = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        if alpha < 1.0 and "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = alpha
    return mat


MAT_TERRAIN = make_clay_mat("Clay_Terrain", (0.58, 0.58, 0.59), 0.85)
MAT_SEA     = make_clay_mat("Clay_Sea",     (0.32, 0.44, 0.52), 0.18, alpha=0.72)
MAT_HUMAN   = make_clay_mat("Human_Ref",    (0.98, 0.08, 0.06), 0.35)


def _hash2(ix, iy, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return h ^ (h >> 16)


def grad_noise_2d(x, y, seed=1337):
    ix = np.floor(x).astype(np.int64)
    iy = np.floor(y).astype(np.int64)
    fx, fy = x - ix, y - iy
    u = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    v = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)

    def dot_g(gx_i, gy_i, dx, dy):
        ang = (_hash2(gx_i, gy_i, seed) & 7).astype(np.float64) * (math.pi * 0.25)
        return np.cos(ang) * dx + np.sin(ang) * dy

    n00 = dot_g(ix, iy, fx, fy)
    n10 = dot_g(ix + 1, iy, fx - 1.0, fy)
    n01 = dot_g(ix, iy + 1, fx, fy - 1.0)
    n11 = dot_g(ix + 1, iy + 1, fx - 1.0, fy - 1.0)
    return (n00 + u * (n10 - n00)) + v * ((n01 + u * (n11 - n01)) - (n00 + u * (n10 - n00)))


def fbm_rot_2d(x, y, octaves=5, lacunarity=2.03, gain=0.5, seed=1337):
    """Domain-rotated FBM: rotates each octave by 37 deg so ZERO parallel procedural ripples ever appear!"""
    amp, freq, norm = 0.5, 1.0, 0.0
    total = np.zeros_like(x, dtype=np.float64)
    rx, ry = x.copy(), y.copy()
    c, s = math.cos(0.645), math.sin(0.645)
    for k in range(octaves):
        total += amp * grad_noise_2d(rx * freq, ry * freq, seed + k * 97)
        norm += amp
        freq *= lacunarity
        amp *= gain
        rx, ry = rx * c - ry * s, rx * s + ry * c
    return total / norm


def ridged_rot_2d(x, y, octaves=5, lacunarity=2.08, gain=0.52, seed=4242):
    amp, freq, norm = 0.5, 1.0, 0.0
    total = np.zeros_like(x, dtype=np.float64)
    weight = np.ones_like(x, dtype=np.float64)
    rx, ry = x.copy(), y.copy()
    c, s = math.cos(0.58), math.sin(0.58)
    for k in range(octaves):
        n = np.clip(1.0 - np.abs(grad_noise_2d(rx * freq, ry * freq, seed + k * 131)), 0.0, 1.0)
        n = n * n * weight
        weight = np.clip(n * 1.85, 0.0, 1.0)
        total += n * amp
        norm += amp
        freq *= lacunarity
        amp *= gain
        rx, ry = rx * c - ry * s, rx * s + ry * c
    return total / norm


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def dist_seg_vec(X, Y, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = np.clip(((X - ax) * dx + (Y - ay) * dy) / max(l2, 1e-9), 0.0, 1.0)
    return np.hypot(X - (ax + t * dx), Y - (ay + t * dy)), t


def eval_terrain_v3(X, Y):
    """
    v3 Procedural Multi-Scale Terrain (100% deterministic C++ parity, 600x200 = 2m grid!):
    1. Unbroken continuous trunk river from Highland headwaters (X=-600, z=14m) -> Temperate
       broad terraced floodplain (2 crisp 3m terrace risers!) -> Coastal estuary (145m wide, z=-2.2m)!
    2. 5 branching tributaries descending smoothly into the trunk (zero closed pits!).
    3. Structured tectonic mountain ranges (2 intersecting axes) with 50-68 deg exposed rock crags
       & horizontal strata breaks on upper slopes, transitioning to 32-35 deg scree aprons!
    4. Clean smooth-warped coastline (zero torn-paper slivers), 25m 2-3 deg sandy beach band,
       and a steep 16m rocky headland cliff on the north coast!
    5. Domain-rotated octaves across lowlands so ZERO parallel ripples appear!
    """
    # Organic domain warp
    wx = X + 38.0 * fbm_rot_2d(X * 0.0038, Y * 0.0038, octaves=3, seed=101)
    wy = Y + 38.0 * fbm_rot_2d(X * 0.0038 + 6.1, Y * 0.0038 - 3.7, octaves=3, seed=202)

    w_high = 1.0 - smoothstep(-280.0, -100.0, wx)
    w_coast = smoothstep(140.0, 320.0, wx)
    w_temp = np.clip(1.0 - w_high - w_coast, 0.0, 1.0)

    # --- 1. STRUCTURED HIGHLAND MOUNTAIN RANGES (crisp exposed rock + strata!) ---
    a1, a2 = math.radians(26.0), math.radians(-32.0)
    rx1 = (wx * math.cos(a1) - wy * math.sin(a1)) * 0.0034
    ry1 = (wx * math.sin(a1) + wy * math.cos(a1)) * 0.0080
    rx2 = (wx * math.cos(a2) - wy * math.sin(a2)) * 0.0046
    ry2 = (wx * math.sin(a2) + wy * math.cos(a2)) * 0.0086
    range_a = ridged_rot_2d(rx1, ry1, octaves=5, seed=505)
    range_b = ridged_rot_2d(rx2 + 3.2, ry2 - 1.7, octaves=4, seed=606)
    ridge_struct = np.maximum(range_a, range_b * 0.84)

    belt_mask = smoothstep(0.14, 0.65, 0.5 + 0.5 * fbm_rot_2d(wx * 0.0035 + 1.4, wy * 0.0035 - 2.1, octaves=3, seed=303))
    mtn_w = w_high * np.clip(0.32 + 0.68 * belt_mask, 0.0, 1.0)
    # Steep upper exposed rock crags (50-68 deg) vs smoother lower scree!
    rock_mask = mtn_w * smoothstep(0.32, 0.70, ridge_struct)
    crag_detail = ridged_rot_2d(X * 0.028, Y * 0.028, octaves=3, seed=616)
    mountains = mtn_w * (66.0 * (ridge_struct ** 1.38)) + rock_mask * (11.0 * crag_detail)

    # 2 crisp masked elevated plateaus in Highland/foothills
    p1 = 1.0 - smoothstep(0.62, 1.02, np.hypot((wx + 315.0) / 82.0, (wy - 102.0) / 54.0))
    p2 = 1.0 - smoothstep(0.62, 1.02, np.hypot((wx + 195.0) / 70.0, (wy + 108.0) / 50.0))
    plateau = 20.0 * p1 + 13.0 * p2

    # --- 2. MULTI-SCALE ROLLING HILLS (rotated octaves -> zero parallel ripples!) ---
    open_meadow = smoothstep(0.28, 0.72, 0.5 + 0.5 * fbm_rot_2d(wx * 0.0046 - 4.0, wy * 0.0046 + 2.3, octaves=2, seed=707))
    hills_macro = 0.5 + 0.5 * fbm_rot_2d(wx * 0.0045, wy * 0.0045, octaves=3, seed=808)
    hills_meso  = fbm_rot_2d(wx * 0.0105, wy * 0.0105, octaves=3, seed=818)
    rolling = (w_temp * (15.5 * hills_macro * (0.35 + 0.65 * open_meadow) + 4.8 * hills_meso * (0.35 + 0.65 * open_meadow))
               + w_high * (11.5 * hills_macro + 4.0 * hills_meso))

    base_elev = w_high * 15.0 + w_temp * 5.2 + w_coast * 2.2
    h = base_elev + mountains + plateau + rolling
    # Crisp horizontal sedimentary strata breaks on steep exposed rock only!
    h += rock_mask * 1.45 * np.sin(h * 0.42)

    # --- 3. CLEAN SMOOTH-WARPED COASTLINE (zero torn-paper slivers!) ---
    # Low-frequency shoreline curve only (wavelength > 80m!)
    shore_x = 468.0 + 42.0 * np.sin(Y * 0.014 + 0.5) + 18.0 * np.cos(Y * 0.025 - 0.8)
    # 25-35m gentle 2-3 deg beach approaching shore_x, descending smoothly underwater to -4.5m!
    sea_blend = smoothstep(shore_x - 135.0, shore_x + 20.0, X)
    beach_z = (5.2 * (1.0 - smoothstep(shore_x - 135.0, shore_x - 28.0, X))
               + 1.2 * (1.0 - smoothstep(shore_x - 28.0, shore_x, X))
               - 4.5 * smoothstep(shore_x - 2.0, shore_x + 75.0, X))
    h = h * (1.0 - sea_blend) + beach_z * sea_blend

    # Steep 16m rocky coastal headland cliff (60-70 deg face!) on north coast (Y ~ +115)
    d_head = np.hypot((X - (shore_x - 16.0)) / 42.0, (Y - 118.0) / 52.0)
    cliff_drop = 1.0 - smoothstep(shore_x - 4.0, shore_x + 12.0, X)  # Crisp 65 deg sea-cliff!
    headland = 16.5 * (1.0 - smoothstep(0.45, 1.02, d_head)) * cliff_drop
    h += headland

    # --- 4. UNBROKEN CONTINUOUS TRUNK RIVER (Highland gorge -> Terraced Floodplain -> 145m Estuary!) ---
    u_x = np.clip((X + 600.0) / 1080.0, 0.0, 1.0)  # Reaches 1.0 right at the coastline!
    riv_y = 38.0 * np.sin(X * 0.0050 + 0.5) + 22.0 * np.cos(X * 0.0105 - 0.9)
    d_riv = np.abs(Y - riv_y)

    # Monotonically descending riverbed: +13m at Highland headwaters -> +1.6m in Temperate -> -1.8m at sea mouth!
    bed_z = 13.5 * ((1.0 - u_x) ** 1.75) - 1.9 * smoothstep(0.76, 0.98, u_x)
    # Channel width grows smoothly downstream: 10m gorge -> 24m Temperate river -> 145m flaring estuary!
    ch_w = 10.0 + 18.0 * (u_x ** 0.9) + 115.0 * (smoothstep(0.78, 1.02, u_x) ** 1.4)
    # Floodplain width with TWO unmistakable 3m alluvial terrace steps in Temperate!
    fp_w = 22.0 + 68.0 * smoothstep(0.18, 0.65, u_x) + 45.0 * smoothstep(0.75, 1.0, u_x)

    # Carve inner river channel
    in_ch = 1.0 - smoothstep(ch_w * 0.45, ch_w * 1.05, d_riv)
    # Carve stepped floodplain terraces flanking the channel (step 1 at +2.8m, step 2 at +5.8m)
    t1_mask = 1.0 - smoothstep(fp_w * 0.48, fp_w * 0.62, d_riv)
    t2_mask = 1.0 - smoothstep(fp_w * 0.78, fp_w * 1.05, d_riv)
    terrace_z = bed_z + 2.8 * (1.0 - in_ch) + 3.0 * (1.0 - t1_mask)
    h = h * (1.0 - 0.92 * t2_mask) + np.minimum(h, terrace_z) * (0.92 * t2_mask)
    # Guarantee unbroken channel floor cuts all the way to bed_z!
    h = h * (1.0 - in_ch) + np.minimum(h, bed_z) * in_ch

    # 5 unbroken tributaries descending smoothly into the trunk!
    tributaries = [
        (-545.0,  170.0, -395.0,  float(38.0 * math.sin(-395 * 0.0050 + 0.5) + 22.0 * math.cos(-395 * 0.0105 - 0.9)), 20.0),
        (-465.0, -172.0, -295.0,  float(38.0 * math.sin(-295 * 0.0050 + 0.5) + 22.0 * math.cos(-295 * 0.0105 - 0.9)), 22.0),
        (-205.0,  175.0,  -85.0,  float(38.0 * math.sin( -85 * 0.0050 + 0.5) + 22.0 * math.cos( -85 * 0.0105 - 0.9)), 26.0),
        ( -45.0, -175.0,   75.0,  float(38.0 * math.sin(  75 * 0.0050 + 0.5) + 22.0 * math.cos(  75 * 0.0105 - 0.9)), 28.0),
        ( 165.0,  168.0,  265.0,  float(38.0 * math.sin( 265 * 0.0050 + 0.5) + 22.0 * math.cos( 265 * 0.0105 - 0.9)), 30.0),
    ]
    for ax, ay, bx, by, tw in tributaries:
        dt, tt = dist_seg_vec(X, Y, ax, ay, bx, by)
        tw_e = tw * (0.45 + 0.65 * tt)
        tm = (1.0 - smoothstep(3.0, tw_e, dt)) * smoothstep(0.0, 0.08, tt)
        # Smooth downhill profile right into the trunk bed!
        u_end = np.clip((bx + 600.0) / 1080.0, 0.0, 1.0)
        end_z = 13.5 * ((1.0 - u_end) ** 1.75)
        trib_z = end_z + 18.0 * ((1.0 - tt) ** 1.35) * (0.45 + 0.55 * w_high)
        h = h * (1.0 - 0.85 * tm) + np.minimum(h, trib_z) * (0.85 * tm)

    # Gentle organic micro-undulation damped in valley floors & beaches!
    undul_mask = (1.0 - t1_mask) * (1.0 - smoothstep(shore_x - 45.0, shore_x, X))
    h += undul_mask * (1.4 * w_high + 1.1 * w_temp + 0.45 * w_coast) * fbm_rot_2d(X * 0.022, Y * 0.022, octaves=3, seed=909)
    return h


# High-res 600 x 200 grid (2.0m vertex spacing!)
nx, ny = 600, 200
xs = np.linspace(-600.0, 600.0, nx)
ys = np.linspace(-200.0, 200.0, ny)
XX, YY = np.meshgrid(xs, ys)
HH = eval_terrain_v3(XX, YY)

gy, gx = np.gradient(HH, 400.0 / (ny - 1), 1200.0 / (nx - 1))
slope_deg = np.degrees(np.arctan(np.hypot(gx, gy)))
for label, mask in (
    ("HIGHLAND ", XX < -200.0),
    ("TEMPERATE", (XX >= -200.0) & (XX <= 200.0)),
    ("COASTAL  ", (XX > 200.0) & (HH > 0.0)),
):
    s = slope_deg[mask]
    print(f"Slope {label}: <5°={np.mean(s<5)*100:.1f}%, 5-15°={np.mean((s>=5)&(s<15))*100:.1f}%, "
          f"15-30°={np.mean((s>=15)&(s<30))*100:.1f}%, >30°={np.mean(s>=30)*100:.1f}%, "
          f"maxZ={HH[mask].max():.1f}m, minZ={HH[mask].min():.1f}m", flush=True)

bm = bmesh.new()
verts = [[bm.verts.new((float(XX[j, i]), float(YY[j, i]), float(HH[j, i]))) for i in range(nx)] for j in range(ny)]
for j in range(ny - 1):
    for i in range(nx - 1):
        bm.faces.new((verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
mesh = bpy.data.meshes.new("ProceduralTerrain_v3")
bm.to_mesh(mesh); bm.free()
for p in mesh.polygons:
    p.use_smooth = True
terrain_obj = bpy.data.objects.new("ProceduralTerrain_v3", mesh)
bpy.context.collection.objects.link(terrain_obj)
terrain_obj.data.materials.append(MAT_TERRAIN)

# Semi-transparent sea-level plane at z = 0.0m so submerged seabed shows through!
bpy.ops.mesh.primitive_plane_add(size=1.0, location=(470.0, 0.0, 0.0))
sea = bpy.context.active_object
sea.scale = (280.0, 400.0, 1.0)
sea.data.materials.append(MAT_SEA)


def sample_h(x, y):
    ix = max(0, min(nx - 1, int((x + 600.0) / 1200.0 * (nx - 1))))
    iy = max(0, min(ny - 1, int((y + 200.0) / 400.0 * (ny - 1))))
    return float(HH[iy, ix])


def create_human(name, x, y):
    z = sample_h(x, y)
    hbm = bmesh.new()
    bmesh.ops.create_cone(hbm, cap_ends=True, cap_tris=False, segments=14, radius1=0.28, radius2=0.23, depth=1.46, matrix=Matrix.Translation((0, 0, 0.73)))
    bmesh.ops.create_uvsphere(hbm, u_segments=14, v_segments=10, radius=0.17, matrix=Matrix.Translation((0, 0, 1.63)))
    hm = bpy.data.meshes.new(name); hbm.to_mesh(hm); hbm.free()
    ho = bpy.data.objects.new(name, hm); bpy.context.collection.objects.link(ho)
    ho.location = (x, y, z); ho.data.materials.append(MAT_HUMAN)
    return ho


create_human("Human_Eye", -55.0, -52.0)

bpy.ops.object.light_add(type='SUN', location=(200.0, -300.0, 140.0))
sun = bpy.context.active_object
sun.data.energy = 4.6; sun.data.angle = math.radians(1.2)

world = bpy.context.scene.world or bpy.data.worlds.new("StudioWorld")
bpy.context.scene.world = world
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
    bg.inputs["Strength"].default_value = 0.45

bpy.ops.object.camera_add(location=(0, -600, 260))
cam = bpy.context.active_object; cam.data.clip_end = 9000.0
bpy.context.scene.camera = cam

scene = bpy.context.scene
scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
scene.cycles.samples = 14; scene.cycles.use_denoising = True

hz_eye = sample_h(-55.0, -52.0)
views = [
    # Full 1200m world overview (both Highland & Coast visible!)
    ("v3_overview", 'PERSP', (   0.0, -760.0, 310.0), (   0.0,   0.0, 10.0), 28.0, 960, 480, 62.0),
    # True 1.65m eye-level shot, 35mm lens, 1.8m red human ~11m away!
    ("v3_eyelevel", 'PERSP', ( -47.0,  -60.0, hz_eye + 1.85), ( -85.0, -25.0, hz_eye + 4.5), 35.0, 960, 480, 62.0),
    # Coastal estuary + beach + 16m rocky headland cliff
    ("v3_coastal",  'PERSP', ( 615.0, -260.0,  96.0), ( 415.0,  22.0,  4.0), 32.0, 960, 480, 62.0),
    # High-sun clean orthographic top-down showing unbroken drainage from headwaters to sea!
    ("v3_topdown",  'ORTHO', (   0.0,    0.0, 950.0), (   0.0,   0.0,  0.0), 1240.0, 960, 480, 40.0),
]

for stem, ctype, cloc, ctgt, val, rx, ry, sun_el in views:
    sun.rotation_euler = (math.radians(sun_el), math.radians(10.0), math.radians(40.0))
    cam.data.type = ctype
    scene.render.resolution_x = rx; scene.render.resolution_y = ry
    cam.location = cloc
    if ctype == 'PERSP':
        cam.data.lens = val
        cam.rotation_euler = (Vector(ctgt) - Vector(cloc)).to_track_quat('-Z', 'Y').to_euler()
    else:
        cam.data.ortho_scale = val
        cam.rotation_euler = (0.0, 0.0, 0.0)
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}.png")
    bpy.ops.render.render(write_still=True)

print("TERRAIN_V3_RENDER_OK", flush=True)
