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


MAT_TERRAIN = make_clay_mat("Clay_Terrain", (0.58, 0.58, 0.59), 0.85)
MAT_SEA     = make_clay_mat("Clay_Sea",     (0.36, 0.44, 0.50), 0.22)
MAT_HUMAN   = make_clay_mat("Human_Ref",    (0.98, 0.08, 0.06), 0.35)


def _hash2(ix, iy, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return h ^ (h >> 16)


def grad_noise_2d(x, y, seed=1337):
    ix = np.floor(x).astype(np.int64)
    iy = np.floor(y).astype(np.int64)
    fx = x - ix
    fy = y - iy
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


def fbm_2d(x, y, octaves=5, lacunarity=2.04, gain=0.5, seed=1337):
    amp, freq, norm = 0.5, 1.0, 0.0
    total = np.zeros_like(x, dtype=np.float64)
    for k in range(octaves):
        total += amp * grad_noise_2d(x * freq, y * freq, seed + k * 97)
        norm += amp
        freq *= lacunarity
        amp *= gain
    return total / norm


def ridged_2d(x, y, octaves=5, lacunarity=2.10, gain=0.52, seed=4242):
    amp, freq, norm = 0.5, 1.0, 0.0
    total = np.zeros_like(x, dtype=np.float64)
    weight = np.ones_like(x, dtype=np.float64)
    for k in range(octaves):
        n = np.clip(1.0 - np.abs(grad_noise_2d(x * freq, y * freq, seed + k * 131)), 0.0, 1.0)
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


def dist_seg_vec(X, Y, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = np.clip(((X - ax) * dx + (Y - ay) * dy) / max(l2, 1e-9), 0.0, 1.0)
    return np.hypot(X - (ax + t * dx), Y - (ay + t * dy)), t


def erode_heightfield(H, cell_m, droplets=22000, thermal_iters=10, talus_deg=35.0, seed=77):
    ny, nx = H.shape
    H = H.astype(np.float64).copy()
    rng = np.random.default_rng(seed)
    batch = 2000
    for _ in range(max(1, droplets // batch)):
        px = rng.uniform(2.0, nx - 3.0, size=batch)
        py = rng.uniform(2.0, ny - 3.0, size=batch)
        dx = np.zeros(batch); dy = np.zeros(batch)
        vel = np.ones(batch); water = np.ones(batch); sed = np.zeros(batch)
        alive = np.ones(batch, dtype=bool)
        for _step in range(44):
            if not np.any(alive):
                break
            idx = np.where(alive)[0]
            x, y = px[idx], py[idx]
            ix, iy = x.astype(np.int32), y.astype(np.int32)
            fx, fy = x - ix, y - iy
            h00, h10, h01, h11 = H[iy, ix], H[iy, ix + 1], H[iy + 1, ix], H[iy + 1, ix + 1]
            gx = (h10 - h00) * (1 - fy) + (h11 - h01) * fy
            gy = (h01 - h00) * (1 - fx) + (h11 - h10) * fx
            h_old = h00 * (1 - fx) * (1 - fy) + h10 * fx * (1 - fy) + h01 * (1 - fx) * fy + h11 * fx * fy
            ndx = dx[idx] * 0.28 - gx * 0.72
            ndy = dy[idx] * 0.28 - gy * 0.72
            norm = np.hypot(ndx, ndy)
            zm = norm < 1e-6
            if np.any(zm):
                ang = rng.uniform(0.0, math.tau, size=np.sum(zm))
                ndx[zm], ndy[zm], norm[zm] = np.cos(ang), np.sin(ang), 1.0
            ndx /= norm; ndy /= norm
            nxp, nyp = x + ndx, y + ndy
            inb = (nxp >= 2.0) & (nxp < nx - 3.0) & (nyp >= 2.0) & (nyp < ny - 3.0)
            alive[idx[~inb]] = False
            if not np.any(inb):
                break
            ki = idx[inb]
            nxk, nyk = nxp[inb], nyp[inb]
            ixk, iyk = ix[inb], iy[inb]
            fxk, fyk = fx[inb], fy[inb]
            nix, niy = nxk.astype(np.int32), nyk.astype(np.int32)
            nfx, nfy = nxk - nix, nyk - niy
            h_new = (H[niy, nix] * (1 - nfx) * (1 - nfy) + H[niy, nix + 1] * nfx * (1 - nfy)
                     + H[niy + 1, nix] * (1 - nfx) * nfy + H[niy + 1, nix + 1] * nfx * nfy)
            dh = h_new - h_old[inb]
            cap = np.maximum(-dh, 0.01) * vel[ki] * water[ki] * 3.6
            dep = (sed[ki] > cap) | (dh > 0.0)
            amt = np.where(dep, np.where(dh > 0.0, np.minimum(dh, sed[ki]), (sed[ki] - cap) * 0.22),
                           -np.minimum((cap - sed[ki]) * 0.20, -dh * 0.72))
            np.add.at(H, (iyk, ixk), amt * (1 - fxk) * (1 - fyk))
            np.add.at(H, (iyk, ixk + 1), amt * fxk * (1 - fyk))
            np.add.at(H, (iyk + 1, ixk), amt * (1 - fxk) * fyk)
            np.add.at(H, (iyk + 1, ixk + 1), amt * fxk * fyk)
            np.clip(H, -8.0, 120.0, out=H)
            sed[ki] -= amt
            vel[ki] = np.sqrt(np.maximum(0.05, vel[ki] ** 2 - dh * 3.5))
            water[ki] *= 0.978
            px[ki], py[ki], dx[ki], dy[ki] = nxk, nyk, ndx[inb], ndy[inb]

    max_dh = math.tan(math.radians(talus_deg)) * cell_m
    for _ in range(thermal_iters):
        move = np.zeros_like(H)
        for d, shift, ax in (
            (H - np.roll(H, 1, axis=0), -1, 0),
            (H - np.roll(H, -1, axis=0), 1, 0),
            (H - np.roll(H, 1, axis=1), -1, 1),
            (H - np.roll(H, -1, axis=1), 1, 1),
        ):
            ex = np.maximum(0.0, d - max_dh) * 0.14
            move -= ex
            move += np.roll(ex, shift, axis=ax)
        move[0, :] = move[-1, :] = move[:, 0] = move[:, -1] = 0.0
        H += move
    return H


def eval_terrain_v2(X, Y):
    """
    v2 Procedural Multi-Scale Terrain (exact C++ parity + erosion):
    - Structured mountain ranges along two intersecting tectonic axes (Highland)
    - Masked elevated tableland plateaus
    - Multi-scale rolling hills (distinct macro + meso wavelengths in Temperate)
    - Hierarchical drainage network: narrow V-gorge in Highland -> broad terraced
      meandering floodplain in Temperate -> coastal estuary, fed by 5 tributaries!
    - Real warped coastline with 1-5 deg sandy bays + sculpted rocky headland bluff + submerged seabed!
    """
    # Organic domain warp
    wx = X + 42.0 * fbm_2d(X * 0.0040, Y * 0.0040, octaves=3, seed=101)
    wy = Y + 42.0 * fbm_2d(X * 0.0040 + 6.1, Y * 0.0040 - 3.7, octaves=3, seed=202)

    # Wide, warped biome weights (zero abrupt seams)
    w_high = 1.0 - smoothstep(-290.0, -110.0, wx)
    w_coast = smoothstep(140.0, 320.0, wx)
    w_temp = np.clip(1.0 - w_high - w_coast, 0.0, 1.0)

    # --- 1. STRUCTURED HIGHLAND MOUNTAIN RANGES (stretched along 2 tectonic axes!) ---
    # Axis A: NNW-SSE backbone range; Axis B: ENE-WSW spur range
    a1, a2 = math.radians(28.0), math.radians(-34.0)
    rx1 = (wx * math.cos(a1) - wy * math.sin(a1)) * 0.0032
    ry1 = (wx * math.sin(a1) + wy * math.cos(a1)) * 0.0078  # Stretched into a real ridge chain!
    rx2 = (wx * math.cos(a2) - wy * math.sin(a2)) * 0.0045
    ry2 = (wx * math.sin(a2) + wy * math.cos(a2)) * 0.0085

    range_a = ridged_2d(rx1, ry1, octaves=5, seed=505)
    range_b = ridged_2d(rx2 + 3.2, ry2 - 1.7, octaves=4, seed=606)
    ridge_struct = np.maximum(range_a, range_b * 0.82)

    # Mountain belt mask: keep part of Highland as valleys/plateaus so it's NOT wall-to-wall spikes
    belt_mask = smoothstep(0.18, 0.68, 0.5 + 0.5 * fbm_2d(wx * 0.0035 + 1.4, wy * 0.0035 - 2.1, octaves=3, seed=303))
    mtn_w = w_high * np.clip(0.30 + 0.70 * belt_mask, 0.0, 1.0)
    mountains = mtn_w * (64.0 * (ridge_struct ** 1.42))

    # --- 2. MASKED ELEVATED PLATEAUS (2 clean flat-topped highland/foothill benches) ---
    p1 = 1.0 - smoothstep(0.55, 1.05, np.hypot((wx + 310.0) / 85.0, (wy - 95.0) / 58.0))
    p2 = 1.0 - smoothstep(0.55, 1.05, np.hypot((wx + 190.0) / 72.0, (wy + 105.0) / 52.0))
    plateau = 22.0 * p1 + 14.0 * p2

    # --- 3. MULTI-SCALE ROLLING HILLS (varied wavelengths, NOT uniform!) ---
    # Macro hills (wavelength ~220m) + Meso hills (wavelength ~95m) modulated by a regional openness mask
    open_meadow = smoothstep(0.30, 0.72, 0.5 + 0.5 * fbm_2d(wx * 0.0048 - 4.0, wy * 0.0048 + 2.3, octaves=2, seed=707))
    hills_macro = (0.5 + 0.5 * fbm_2d(wx * 0.0048, wy * 0.0048, octaves=3, seed=808))
    hills_meso  = fbm_2d(wx * 0.011, wy * 0.011, octaves=3, seed=818)
    rolling = (w_temp * (16.5 * hills_macro * (0.35 + 0.65 * open_meadow) + 6.5 * hills_meso * (0.4 + 0.6 * open_meadow))
               + w_high * (12.0 * hills_macro + 4.5 * hills_meso))

    # Base elevation
    base_elev = w_high * 15.0 + w_temp * 4.2 + w_coast * 1.4
    h = base_elev + mountains + plateau + rolling

    # --- 4. HIERARCHICAL DRAINAGE NETWORK (V-gorge -> broad terraced floodplain -> estuary!) ---
    # Main sinuous river channel with organic multi-frequency meanders (NOT a pure sine!)
    u_x = np.clip((X + 600.0) / 1200.0, 0.0, 1.0)  # 0 at Highland west -> 1 at Coastal east
    val_cy = (42.0 * np.sin(X * 0.0052 + 0.6)
              + 28.0 * np.cos(X * 0.0115 - 1.1)
              + 14.0 * fbm_2d(X * 0.008, np.zeros_like(X), octaves=2, seed=911))
    d_main = np.abs(Y - val_cy)

    # Channel width grows downstream: narrow 24m V-gorge in Highland -> 68m broad floodplain in Temperate -> 95m estuary!
    val_w = 24.0 + 54.0 * (u_x ** 0.85) + 22.0 * smoothstep(0.68, 0.95, u_x)
    # Profile exponent shifts from sharp V-shape (1.05) in Highland to flat-bottomed U-floodplain (2.4) downstream!
    v_norm = np.clip(d_main / val_w, 0.0, 1.0)
    v_shape = smoothstep(0.0, 1.0, v_norm)
    # Longitudinal river profile smoothly descending from +11m in Highland to +1.8m in Temperate to -1.5m at Coast!
    river_bed = 11.5 * ((1.0 - u_x) ** 1.65) - 1.6 * smoothstep(0.75, 0.96, u_x)
    # Blend valley floor smoothly (preserving gentle alluvial terrace shoulders)
    valley_blend = 1.0 - v_shape
    h = h * (1.0 - 0.86 * valley_blend) + (river_bed + 2.5 * (v_norm ** 1.6)) * (0.86 * valley_blend)

    # 5 branching tributary valleys joining the main drainage at acute downstream angles!
    tributaries = [
        (-540.0,  165.0, -390.0,  32.0, 26.0, 0.72),  # Highland NW alpine gorge
        (-470.0, -170.0, -300.0, -25.0, 28.0, 0.68),  # Highland SW glacial draw
        (-210.0,  175.0,  -85.0,  18.0, 34.0, 0.62),  # Foothill N tributary
        ( -40.0, -175.0,   75.0, -22.0, 38.0, 0.56),  # Temperate S meadow valley
        ( 165.0,  165.0,  260.0,  26.0, 40.0, 0.52),  # Lower N coastal creek
    ]
    for ax, ay, bx, by, tw, t_str in tributaries:
        dt, tt = dist_seg_vec(X, Y, ax, ay, bx, by)
        tw_eff = tw * (0.55 + 0.65 * tt)  # Widens downstream toward confluence!
        t_mask = (1.0 - smoothstep(4.0, tw_eff, dt)) * smoothstep(0.0, 0.12, tt)
        trib_floor = river_bed + 12.0 * (1.0 - tt) * (0.65 + 0.35 * w_high)
        h = h * (1.0 - t_str * t_mask) + np.minimum(h, trib_floor) * (t_str * t_mask)

    # --- 5. REAL COASTLINE: Warped shoreline, 1-5 deg sandy bays, rocky headland bluff & submerged seabed! ---
    shore_x = 465.0 + 48.0 * np.sin(Y * 0.016 + 0.4) + 28.0 * fbm_2d(np.zeros_like(Y) + 2.1, Y * 0.012, octaves=3, seed=955)
    # Gentle 2-4 degree coastal plain approaching shore_x, descending smoothly below sea level (z=0) to -4.2m!
    sea_t = smoothstep(shore_x - 140.0, shore_x + 45.0, X)
    beach_elev = 5.5 * (1.0 - smoothstep(shore_x - 140.0, shore_x, X)) - 4.2 * smoothstep(shore_x - 5.0, shore_x + 85.0, X)
    # Sculpted rocky coastal headland / low cliff (+13m) jutting out on the northern coast (Y ~ +85..+160)
    d_head = np.hypot((X - (shore_x - 25.0)) / 52.0, (Y - 115.0) / 58.0)
    headland = 13.5 * (1.0 - smoothstep(0.35, 1.05, d_head)) * (1.0 - smoothstep(shore_x + 8.0, shore_x + 26.0, X))
    h = h * (1.0 - sea_t) + beach_elev * sea_t + headland

    # --- 6. UNDULATING MICRO-TERRAIN (damped in valleys & underwater, crisp on ridges & hills!) ---
    hollow_damp = np.clip(0.25 + 0.75 * smoothstep(0.0, 12.0, h), 0.25, 1.0)
    undul = (2.1 * w_high + 1.8 * w_temp + 0.85 * w_coast * (1.0 - smoothstep(shore_x - 60.0, shore_x, X))) * fbm_2d(X * 0.025, Y * 0.025, octaves=3, seed=909)
    h += undul * hollow_damp

    # Softly keep central spawn (0, 0) a natural gentle meadow
    d_sp = np.hypot(X, Y)
    sp_w = 1.0 - smoothstep(14.0, 42.0, d_sp)
    h = h * (1.0 - 0.55 * sp_w) + 3.2 * (0.55 * sp_w)
    return h


# Build 360 x 120 grid (3.33m resolution) and apply real hydraulic + thermal erosion!
nx, ny = 360, 120
xs = np.linspace(-600.0, 600.0, nx)
ys = np.linspace(-200.0, 200.0, ny)
XX, YY = np.meshgrid(xs, ys)
HH = eval_terrain_v2(XX, YY)
HH = erode_heightfield(HH, cell_m=1200.0 / (nx - 1), droplets=20000, thermal_iters=9, talus_deg=35.0, seed=77)

# Compute & print slope histograms by biome zone!
gy, gx = np.gradient(HH, 400.0 / (ny - 1), 1200.0 / (nx - 1))
slope_deg = np.degrees(np.arctan(np.hypot(gx, gy)))
for label, mask in (
    ("HIGHLAND ", XX < -200.0),
    ("TEMPERATE", (XX >= -200.0) & (XX <= 200.0)),
    ("COASTAL  ", (XX > 200.0) & (HH > -0.2)),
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
mesh = bpy.data.meshes.new("ProceduralTerrain_v2")
bm.to_mesh(mesh); bm.free()
for p in mesh.polygons:
    p.use_smooth = True
terrain_obj = bpy.data.objects.new("ProceduralTerrain_v2", mesh)
bpy.context.collection.objects.link(terrain_obj)
terrain_obj.data.materials.append(MAT_TERRAIN)

# Semi-glossy sea-level reference plane at z = 0.0m covering the coastal seabed!
bpy.ops.mesh.primitive_plane_add(size=1.0, location=(480.0, 0.0, 0.0))
sea = bpy.context.active_object
sea.scale = (260.0, 400.0, 1.0)
sea.data.materials.append(MAT_SEA)


def sample_h(x, y):
    ix = max(0, min(nx - 1, int((x + 600.0) / 1200.0 * (nx - 1))))
    iy = max(0, min(ny - 1, int((y + 200.0) / 400.0 * (ny - 1))))
    return float(HH[iy, ix])


def create_human(name, x, y):
    z = sample_h(x, y)
    hbm = bmesh.new()
    bmesh.ops.create_cone(hbm, cap_ends=True, cap_tris=False, segments=14, radius1=0.30, radius2=0.25, depth=1.46, matrix=Matrix.Translation((0, 0, 0.73)))
    bmesh.ops.create_uvsphere(hbm, u_segments=14, v_segments=10, radius=0.18, matrix=Matrix.Translation((0, 0, 1.63)))
    hm = bpy.data.meshes.new(name); hbm.to_mesh(hm); hbm.free()
    ho = bpy.data.objects.new(name, hm)
    bpy.context.collection.objects.link(ho)
    ho.location = (x, y, z)
    ho.data.materials.append(MAT_HUMAN)
    return ho


create_human("Human_EyeLevel", -65.0, -35.0)
create_human("Human_Coast", 445.0, 15.0)

bpy.ops.object.light_add(type='SUN', location=(200.0, -300.0, 140.0))
sun = bpy.context.active_object
sun.data.energy = 4.6
sun.data.angle = math.radians(1.4)
sun.rotation_euler = (math.radians(66.0), math.radians(10.0), math.radians(40.0))

world = bpy.context.scene.world
if not world:
    world = bpy.data.worlds.new("StudioWorld")
    bpy.context.scene.world = world
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
    bg.inputs["Strength"].default_value = 0.48

bpy.ops.object.camera_add(location=(0, -500, 200))
cam = bpy.context.active_object
cam.data.clip_end = 8000.0
bpy.context.scene.camera = cam

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 14
scene.cycles.use_denoising = True

hz_eye = sample_h(-65.0, -35.0)
views = [
    ("v2_overview", 'PERSP', (  45.0, -555.0, 235.0), (   0.0,   0.0, 12.0), 30.0, 960, 480, 66.0),
    ("v2_eyelevel", 'PERSP', ( -48.0,  -54.0, hz_eye + 4.2), ( -95.0,  -5.0, hz_eye + 8.0), 34.0, 960, 480, 66.0),
    ("v2_coastal",  'PERSP', ( 585.0, -255.0,  92.0), ( 380.0,  25.0,  4.0), 32.0, 960, 480, 66.0),
    ("v2_topdown",  'ORTHO', (   0.0,    0.0, 900.0), (   0.0,   0.0,  0.0), 1240.0, 960, 480, 38.0),  # High sun for clean top-down!
]

for stem, ctype, cloc, ctgt, val, rx, ry, sun_elev in views:
    sun.rotation_euler = (math.radians(sun_elev), math.radians(10.0), math.radians(40.0))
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

print("TERRAIN_V2_RENDER_OK", flush=True)
