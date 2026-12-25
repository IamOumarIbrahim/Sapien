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


def make_clay_mat(name, color, roughness=0.84):
    mat = bpy.data.materials.new(name=name)
    mat.use_fake_user = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


MAT_TERRAIN = make_clay_mat("Clay_Terrain", (0.56, 0.56, 0.57), 0.85)
MAT_HUMAN = make_clay_mat("Human_Ref", (0.98, 0.08, 0.06), 0.35)


# ============================================================
# Vectorized deterministic 2D Gradient Noise (exact match to C++)
# Coordinates in meters: X in [-600, +600], Y in [-200, +200]
# ============================================================
def _hash2(ix, iy, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return h


def grad_noise_2d(x, y, seed=1337):
    ix = np.floor(x).astype(np.int64)
    iy = np.floor(y).astype(np.int64)
    fx = x - ix
    fy = y - iy
    # Quintic fade: 6t^5 - 15t^4 + 10t^3 (C2 continuous, zero ridge artifacts)
    u = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    v = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)

    def dot_g(gx_i, gy_i, dx, dy):
        h = _hash2(gx_i, gy_i, seed) & 7
        # 8 unit-ish gradient directions
        ang = h.astype(np.float64) * (math.pi * 0.25)
        return np.cos(ang) * dx + np.sin(ang) * dy

    n00 = dot_g(ix,     iy,     fx,       fy)
    n10 = dot_g(ix + 1, iy,     fx - 1.0, fy)
    n01 = dot_g(ix,     iy + 1, fx,       fy - 1.0)
    n11 = dot_g(ix + 1, iy + 1, fx - 1.0, fy - 1.0)

    nx0 = n00 + u * (n10 - n00)
    nx1 = n01 + u * (n11 - n01)
    return nx0 + v * (nx1 - nx0)


def fbm_2d(x, y, octaves=5, lacunarity=2.04, gain=0.5, seed=1337):
    amp, freq = 0.5, 1.0
    total = np.zeros_like(x, dtype=np.float64)
    norm = 0.0
    for k in range(octaves):
        total += amp * grad_noise_2d(x * freq, y * freq, seed + k * 97)
        norm += amp
        freq *= lacunarity
        amp *= gain
    return total / norm


def ridged_2d(x, y, octaves=4, lacunarity=2.10, gain=0.52, seed=4242):
    amp, freq = 0.5, 1.0
    total = np.zeros_like(x, dtype=np.float64)
    weight = np.ones_like(x, dtype=np.float64)
    norm = 0.0
    for k in range(octaves):
        n = 1.0 - np.abs(grad_noise_2d(x * freq, y * freq, seed + k * 131))
        n = np.clip(n, 0.0, 1.0)
        n = n * n * weight
        weight = np.clip(n * 1.85, 0.0, 1.0)
        total += n * amp
        norm += amp
        freq *= lacunarity
        amp *= gain
    return total / norm


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def eval_terrain_height_m(X, Y):
    """
    Multi-scale procedural terrain heightfield (in meters).
    World spans X in [-600, +600] m (Highland [-600,-200], Temperate/Inland [-200,+200], Coastal [+200,+600]),
    Y in [-200, +200] m.
    """
    # 1. Domain warp so all hills, ridges, and valleys flow organically
    wx = X + 38.0 * fbm_2d(X * 0.0045, Y * 0.0045, octaves=3, seed=101)
    wy = Y + 38.0 * fbm_2d(X * 0.0045 + 7.3, Y * 0.0045 - 4.1, octaves=3, seed=202)

    # 2. Smooth biome weights (wide 120m transitions so zero sudden jumps!)
    w_high = 1.0 - smoothstep(-270.0, -130.0, wx)
    w_coast = smoothstep(130.0, 290.0, wx)
    w_temp = np.clip(1.0 - w_high - w_coast, 0.0, 1.0)

    # 3. Macro landform mask: separates flatlands/meadows vs rolling hills vs mountainous belts
    #    (Ensures the entire world is NOT mountainous!)
    mtn_belt = smoothstep(0.10, 0.62, 0.5 + 0.5 * fbm_2d(wx * 0.0038 + 2.1, wy * 0.0038 - 1.4, octaves=3, seed=303))
    # Push strongest mountain ridges toward Highland flanks & northern/southern rims
    rim_boost = smoothstep(70.0, 185.0, np.abs(wy))
    high_mtn_mask = w_high * np.clip(0.35 + 0.65 * mtn_belt + 0.35 * rim_boost, 0.0, 1.0)

    # Elevated plateau shelf in parts of Highland & upper Temperate
    plateau_raw = 0.5 + 0.5 * fbm_2d(wx * 0.0042 - 5.2, wy * 0.0042 + 3.1, octaves=3, seed=404)
    plateau_step = smoothstep(0.42, 0.64, plateau_raw) * 14.0 * (0.75 * w_high + 0.35 * w_temp)

    # 4. Base elevation envelope across biomes
    base_elev = w_high * 14.0 + w_temp * 4.5 + w_coast * 0.8

    # 5. Mountainous regions: crisp multi-octave ridged multifractal peaks & irregular spurs
    ridges_macro = ridged_2d(wx * 0.0052, wy * 0.0052, octaves=5, seed=505)
    ridges_detail = ridged_2d(X * 0.014, Y * 0.014, octaves=3, seed=606)
    mountains = high_mtn_mask * (58.0 * (ridges_macro ** 1.35) + 12.0 * ridges_detail * ridges_macro)
    # Also add a few scenic hill-ridges in northern Temperate
    temp_hills_mask = w_temp * smoothstep(0.28, 0.72, 0.5 + 0.5 * fbm_2d(wx * 0.0055 - 1.8, wy * 0.0055 + 2.9, octaves=2, seed=707))
    mountains += temp_hills_mask * 22.0 * (ridges_macro ** 1.45)

    # 6. Rolling hills: broad smooth multi-octave FBM (gentle-to-moderate slopes)
    hills_fbm = fbm_2d(wx * 0.0085, wy * 0.0085, octaves=4, seed=808)
    rolling_hills = (w_high * 14.0 + w_temp * 13.5 + w_coast * 6.5 * (1.0 - smoothstep(260.0, 520.0, wx))) * hills_fbm

    # 7. Undulating terrain: small-to-medium elevation changes across flatter areas
    undulation = (2.6 * w_high + 2.2 * w_temp + 1.1 * w_coast) * fbm_2d(X * 0.026, Y * 0.026, octaves=3, seed=909)
    micro_crag = (1.1 * high_mtn_mask + 0.45 * w_temp + 0.25 * w_coast) * fbm_2d(X * 0.065, Y * 0.065, octaves=2, seed=1010)

    h = base_elev + plateau_step + mountains + rolling_hills + undulation + micro_crag

    # 8. Valleys & depressions: a sweeping sinuous main valley from Highland -> Temperate -> Coastal estuary
    val_cy = 52.0 * np.sin(X * 0.0065 + 0.4) + 22.0 * np.cos(X * 0.013 - 0.8)
    d_val = np.abs(Y - val_cy)
    val_w = 55.0 + 18.0 * np.sin(X * 0.009)
    val_t = 1.0 - smoothstep(14.0, val_w, d_val)
    # Deeply carve the valley floor relative to surrounding heights, leaving gentle alluvial terraces
    val_floor = 6.5 * w_high + 0.5 * w_temp - 1.2 * w_coast
    h = h * (1.0 - 0.78 * val_t) + val_floor * (0.78 * val_t)

    # Secondary tributary valley in Highland & depression basin in Temperate
    d_trib1 = np.abs((X + 340.0) * 0.65 - (Y - 60.0) * 0.76)
    t1 = (1.0 - smoothstep(10.0, 42.0, d_trib1)) * smoothstep(-480.0, -240.0, X) * smoothstep(-20.0, 140.0, Y)
    h -= 12.0 * t1 * w_high

    d_basin = np.hypot((X - 75.0) / 68.0, (Y + 70.0) / 52.0)
    h -= 5.5 * (1.0 - smoothstep(0.35, 1.05, d_basin)) * w_temp

    # 9. Coastal gentle descent to sea level near X = +520..+600
    coast_drop = smoothstep(360.0, 580.0, X)
    h = h * (1.0 - 0.72 * coast_drop) + (-0.8) * (0.72 * coast_drop)

    # 10. Softly level immediate central spawn (0, 0) within 25m radius so player starts on natural gentle meadow
    d_spawn = np.hypot(X, Y)
    sp_w = 1.0 - smoothstep(12.0, 38.0, d_spawn)
    h = h * (1.0 - sp_w * 0.65) + 3.0 * (sp_w * 0.65)

    return h


# Build 360 x 120 grid (3.33m vertex spacing across 1200m x 400m!)
nx, ny = 360, 120
xs = np.linspace(-600.0, 600.0, nx)
ys = np.linspace(-200.0, 200.0, ny)
XX, YY = np.meshgrid(xs, ys)
HH = eval_terrain_height_m(XX, YY)

print(f"Terrain stats: min={HH.min():.2f}m, max={HH.max():.2f}m, mean={HH.mean():.2f}m, std={HH.std():.2f}m", flush=True)

bm = bmesh.new()
verts = [[bm.verts.new((float(XX[j, i]), float(YY[j, i]), float(HH[j, i]))) for i in range(nx)] for j in range(ny)]
for j in range(ny - 1):
    for i in range(nx - 1):
        bm.faces.new((verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
mesh = bpy.data.meshes.new("ProceduralTerrain_v1")
bm.to_mesh(mesh); bm.free()
for p in mesh.polygons:
    p.use_smooth = True
terrain_obj = bpy.data.objects.new("ProceduralTerrain_v1", mesh)
bpy.context.collection.objects.link(terrain_obj)
terrain_obj.data.materials.append(MAT_TERRAIN)


def create_human(name, x, y):
    z = float(eval_terrain_height_m(np.array([x]), np.array([y]))[0])
    hbm = bmesh.new()
    bmesh.ops.create_cone(hbm, cap_ends=True, cap_tris=False, segments=14, radius1=0.32, radius2=0.26, depth=1.46, matrix=Matrix.Translation((0, 0, 0.73)))
    bmesh.ops.create_uvsphere(hbm, u_segments=14, v_segments=10, radius=0.18, matrix=Matrix.Translation((0, 0, 1.63)))
    hm = bpy.data.meshes.new(name); hbm.to_mesh(hm); hbm.free()
    ho = bpy.data.objects.new(name, hm)
    bpy.context.collection.objects.link(ho)
    ho.location = (x, y, z)
    ho.data.materials.append(MAT_HUMAN)
    return ho


create_human("Human_Center", 0.0, 0.0)
create_human("Human_Highland", -380.0, -20.0)
create_human("Human_Coastal", 340.0, -10.0)

# Low raking sunlight to reveal every ridge, valley, terrace, and rolling hill!
bpy.ops.object.light_add(type='SUN', location=(200.0, -300.0, 140.0))
sun = bpy.context.active_object
sun.data.energy = 4.6
sun.data.angle = math.radians(1.2)
sun.rotation_euler = (math.radians(70.0), math.radians(10.0), math.radians(38.0))

world = bpy.context.scene.world
if not world:
    world = bpy.data.worlds.new("StudioWorld")
    bpy.context.scene.world = world
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
    bg.inputs["Strength"].default_value = 0.42

bpy.ops.object.camera_add(location=(0, -500, 200))
cam = bpy.context.active_object
cam.data.clip_end = 8000.0
bpy.context.scene.camera = cam

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 14
scene.cycles.use_denoising = True

views = [
    ("v1_overview",  'PERSP', (  40.0, -560.0, 225.0), (   0.0,   0.0, 14.0), 30.0, 960, 480),
    ("v1_highland",  'PERSP', (-260.0, -260.0, 105.0), (-410.0,  20.0, 24.0), 32.0, 960, 480),
    ("v1_temperate", 'PERSP', (  95.0, -245.0,  72.0), ( -10.0,  15.0,  8.0), 32.0, 960, 480),
    ("v1_topdown",   'ORTHO', (   0.0,    0.0, 900.0), (   0.0,   0.0,  0.0), 1240.0, 960, 480),
]

for stem, ctype, cloc, ctgt, val, rx, ry in views:
    cam.data.type = ctype
    scene.render.resolution_x = rx
    scene.render.resolution_y = ry
    cam.location = cloc
    if ctype == 'PERSP':
        cam.data.lens = val
        cam.rotation_euler = (Vector(ctgt) - Vector(cloc)).to_track_quat('-Z', 'Y').to_euler()
    else:
        cam.data.ortho_scale = val
        cam.rotation_euler = (0.0, 0.0, 0.0)
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}.png")
    bpy.ops.render.render(write_still=True)

print("TERRAIN_V1_RENDER_OK", flush=True)
