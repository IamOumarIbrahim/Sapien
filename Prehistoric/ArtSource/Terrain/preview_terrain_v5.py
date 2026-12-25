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
MAT_SEA     = make_clay_mat("Clay_Sea",     (0.28, 0.42, 0.52), 0.16, alpha=0.72)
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


def erode_heightfield(H, cell_m, droplets=36000, thermal_iters=9, talus_deg=34.0, seed=88):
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
        for _step in range(52):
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
            cap = np.maximum(-dh, 0.01) * vel[ki] * water[ki] * 4.0
            dep = (sed[ki] > cap) | (dh > 0.0)
            amt = np.where(dep, np.where(dh > 0.0, np.minimum(dh, sed[ki]), (sed[ki] - cap) * 0.24),
                           -np.minimum((cap - sed[ki]) * 0.22, -dh * 0.72))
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


def eval_terrain_v5(X, Y):
    """
    v5 Procedural Multi-Scale Terrain:
    - Multi-angle domain-warped ridges (breaks up directional repetition!)
    - Rich intermediate foothill crags & mid-frequency talus detail (no inflated smooth slopes!)
    - Irregular domain-warped organic coastline with rocky coves & spits
    - Unbroken meandering trunk river + organically warped tributaries + hydraulic/thermal erosion
    """
    wx = X + 42.0 * fbm_rot_2d(X * 0.0038, Y * 0.0038, octaves=3, seed=101)
    wy = Y + 42.0 * fbm_rot_2d(X * 0.0038 + 6.1, Y * 0.0038 - 3.7, octaves=3, seed=202)
    # Secondary mid-scale warp for breaking up directional ridge patterns
    mx = wx + 18.0 * fbm_rot_2d(X * 0.011 + 2.3, Y * 0.011 - 1.9, octaves=2, seed=711)
    my = wy + 18.0 * fbm_rot_2d(X * 0.011 - 4.1, Y * 0.011 + 3.4, octaves=2, seed=712)

    w_high = 1.0 - smoothstep(-320.0, -135.0, wx)
    w_foot = smoothstep(-330.0, -175.0, wx) * (1.0 - smoothstep(-60.0, 85.0, wx))
    w_coast = smoothstep(150.0, 340.0, wx)
    w_temp = np.clip(1.0 - w_high - w_coast, 0.0, 1.0)

    # 3 intersecting tectonic ridge orientations (breaks up directional parallel ridging!)
    a1, a2, a3 = math.radians(26.0), math.radians(-34.0), math.radians(74.0)
    r1 = ridged_rot_2d((mx * math.cos(a1) - my * math.sin(a1)) * 0.0036, (mx * math.sin(a1) + my * math.cos(a1)) * 0.0068, octaves=5, seed=505)
    r2 = ridged_rot_2d((mx * math.cos(a2) - my * math.sin(a2)) * 0.0046 + 3.2, (mx * math.sin(a2) + my * math.cos(a2)) * 0.0074 - 1.7, octaves=4, seed=606)
    r3 = ridged_rot_2d((mx * math.cos(a3) - my * math.sin(a3)) * 0.0052 - 2.1, (mx * math.sin(a3) + my * math.cos(a3)) * 0.0064 + 4.3, octaves=4, seed=617)
    ridge = np.maximum(r1, np.maximum(r2 * 0.86, r3 * 0.72))

    belt = smoothstep(0.14, 0.68, 0.5 + 0.5 * fbm_rot_2d(wx * 0.0035 + 1.4, wy * 0.0035 - 2.1, octaves=3, seed=303))
    mtn_w = w_high * np.clip(0.32 + 0.68 * belt, 0.0, 1.0) + w_foot * 0.48 * belt
    mountains = mtn_w * (65.0 * (ridge ** 1.36))

    # Rich rolling hills + intermediate foothill spurs (stronger meso-scale variation!)
    hills_macro = 0.5 + 0.5 * fbm_rot_2d(wx * 0.0044, wy * 0.0044, octaves=4, seed=808)
    hills_meso  = fbm_rot_2d(mx * 0.012, my * 0.012, octaves=4, seed=818)
    foot_crags  = ridged_rot_2d(mx * 0.018, my * 0.018, octaves=3, seed=829)
    rolling = (w_temp * (16.5 * hills_macro + 6.8 * hills_meso + 3.2 * foot_crags)
               + w_foot * (15.0 * hills_macro + 6.2 * hills_meso + 6.5 * foot_crags)
               + w_high * (10.0 * hills_macro + 4.2 * hills_meso + 4.8 * foot_crags)
               + w_coast * (7.2 * hills_macro + 2.8 * hills_meso + 1.6 * foot_crags))

    h = (w_high * 14.0 + w_temp * 5.8 + w_coast * 2.5) + mountains + rolling

    # Organic domain-warped coastline with irregular rocky coves, spits, and natural beach transitions!
    shore_warp = (28.0 * fbm_rot_2d(X * 0.008 + 1.2, Y * 0.008 - 0.7, octaves=3, seed=641)
                  + 11.0 * fbm_rot_2d(X * 0.025, Y * 0.025, octaves=2, seed=642))
    shore_x = 468.0 + 40.0 * np.sin(Y * 0.015 + 0.5) + 18.0 * np.cos(Y * 0.026 - 0.8) + shore_warp
    sea_blend = smoothstep(shore_x - 135.0, shore_x + 28.0, X)
    beach_z = (5.2 * (1.0 - smoothstep(shore_x - 135.0, shore_x - 28.0, X))
               + 1.3 * (1.0 - smoothstep(shore_x - 28.0, shore_x, X))
               - 4.6 * smoothstep(shore_x - 2.0, shore_x + 78.0, X)
               + 0.75 * fbm_rot_2d(X * 0.032, Y * 0.032, octaves=3, seed=648) * (1.0 - smoothstep(shore_x - 5.0, shore_x + 20.0, X)))
    h = h * (1.0 - sea_blend) + beach_z * sea_blend

    # Fractured 19m rocky coastal headland cliff on north coast (Y ~ +118)
    d_head = np.hypot((mx - (shore_x - 18.0)) / 40.0, (my - 118.0) / 50.0)
    cliff_drop = 1.0 - smoothstep(shore_x - 7.0, shore_x + 6.0, X)
    head_crag = 0.75 + 0.42 * ridged_rot_2d(X * 0.032, Y * 0.032, octaves=3, seed=655)
    h += 19.0 * (1.0 - smoothstep(0.50, 1.0, d_head)) * cliff_drop * head_crag

    # Unbroken meandering trunk river + organically warped tributaries
    u_x = np.clip((X + 600.0) / 1080.0, 0.0, 1.0)
    riv_y = 36.0 * np.sin(X * 0.0052 + 0.5) + 24.0 * np.cos(X * 0.0112 - 0.9)
    d_riv = np.abs(Y - riv_y)

    bed_z = 11.5 * ((1.0 - u_x) ** 1.65) - 1.9 * smoothstep(0.75, 0.98, u_x)
    ch_w = 9.0 + 14.0 * (u_x ** 0.95) + 75.0 * (smoothstep(0.80, 1.02, u_x) ** 1.5)
    fp_noise = 1.0 + 0.45 * fbm_rot_2d(X * 0.009, Y * 0.009, octaves=2, seed=922)
    fp_w = (22.0 + 58.0 * smoothstep(0.20, 0.65, u_x)) * fp_noise

    in_ch = 1.0 - smoothstep(ch_w * 0.45, ch_w * 1.05, d_riv)
    fp_mask = 1.0 - smoothstep(fp_w * 0.55, fp_w * 1.05, d_riv)
    fp_z = bed_z + 3.2 + 2.2 * smoothstep(fp_w * 0.35, fp_w * 0.95, d_riv)
    h = h * (1.0 - 0.85 * fp_mask) + np.minimum(h, fp_z) * (0.85 * fp_mask)
    h = h * (1.0 - in_ch) + np.minimum(h, bed_z) * in_ch

    tx_w = X + 26.0 * fbm_rot_2d(X * 0.012, Y * 0.012, octaves=2, seed=941)
    ty_w = Y + 26.0 * fbm_rot_2d(X * 0.012 + 4.3, Y * 0.012 - 2.7, octaves=2, seed=942)
    tributaries = [
        (-540.0,  168.0, -395.0, float(36.0 * math.sin(-395 * 0.0052 + 0.5) + 24.0 * math.cos(-395 * 0.0112 - 0.9)), 20.0),
        (-465.0, -170.0, -295.0, float(36.0 * math.sin(-295 * 0.0052 + 0.5) + 24.0 * math.cos(-295 * 0.0112 - 0.9)), 22.0),
        (-210.0,  172.0,  -85.0, float(36.0 * math.sin( -85 * 0.0052 + 0.5) + 24.0 * math.cos( -85 * 0.0112 - 0.9)), 25.0),
        ( -40.0, -172.0,   75.0, float(36.0 * math.sin(  75 * 0.0052 + 0.5) + 24.0 * math.cos(  75 * 0.0112 - 0.9)), 26.0),
    ]
    for ax, ay, bx, by, tw in tributaries:
        dt, tt = dist_seg_vec(tx_w, ty_w, ax, ay, bx, by)
        tw_e = tw * (0.45 + 0.65 * tt)
        tm = (1.0 - smoothstep(3.0, tw_e, dt)) * smoothstep(0.0, 0.08, tt)
        u_end = np.clip((bx + 600.0) / 1080.0, 0.0, 1.0)
        end_z = 11.5 * ((1.0 - u_end) ** 1.65)
        trib_z = end_z + 18.0 * ((1.0 - tt) ** 1.35) * (0.45 + 0.55 * w_high)
        h = h * (1.0 - 0.80 * tm) + np.minimum(h, trib_z) * (0.80 * tm)

    # Crisp mid-to-high frequency micro-relief so eye-level slopes have natural grit & rocky ledges!
    micro = (fbm_rot_2d(X * 0.028, Y * 0.028, octaves=3, seed=909)
             + 0.45 * (ridged_rot_2d(X * 0.048, Y * 0.048, octaves=2, seed=919) - 0.42))
    h += (1.0 - in_ch) * (2.4 * w_high + 2.0 * w_temp + 0.9 * w_coast) * micro
    return h


nx, ny = 480, 160
xs = np.linspace(-600.0, 600.0, nx)
ys = np.linspace(-200.0, 200.0, ny)
XX, YY = np.meshgrid(xs, ys)
HH = eval_terrain_v5(XX, YY)
HH = erode_heightfield(HH, cell_m=1200.0 / (nx - 1), droplets=36000, thermal_iters=9, talus_deg=34.0, seed=88)

bm = bmesh.new()
verts = [[bm.verts.new((float(XX[j, i]), float(YY[j, i]), float(HH[j, i]))) for i in range(nx)] for j in range(ny)]
for j in range(ny - 1):
    for i in range(nx - 1):
        bm.faces.new((verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i]))
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
mesh = bpy.data.meshes.new("ProceduralTerrain_v5")
bm.to_mesh(mesh); bm.free()
for p in mesh.polygons:
    p.use_smooth = True
terrain_obj = bpy.data.objects.new("ProceduralTerrain_v5", mesh)
bpy.context.collection.objects.link(terrain_obj)
terrain_obj.data.materials.append(MAT_TERRAIN)

# River water ribbon + sea level plane
wbm = bmesh.new()
for i in range(nx - 1):
    x0, x1 = float(xs[i]), float(xs[i + 1])
    if x0 > 490.0:
        break
    u0, u1 = max(0.0, min(1.0, (x0 + 600.0) / 1080.0)), max(0.0, min(1.0, (x1 + 600.0) / 1080.0))
    y0 = 36.0 * math.sin(x0 * 0.0052 + 0.5) + 24.0 * math.cos(x0 * 0.0112 - 0.9)
    y1 = 36.0 * math.sin(x1 * 0.0052 + 0.5) + 24.0 * math.cos(x1 * 0.0112 - 0.9)
    z0 = max(0.0, 11.5 * ((1.0 - u0) ** 1.65) + 1.1)
    z1 = max(0.0, 11.5 * ((1.0 - u1) ** 1.65) + 1.1)
    w0 = 8.0 + 16.0 * (u0 ** 0.95) + 42.0 * (max(0.0, (u0 - 0.80) / 0.20) ** 1.5)
    w1 = 8.0 + 16.0 * (u1 ** 0.95) + 42.0 * (max(0.0, (u1 - 0.80) / 0.20) ** 1.5)
    wbm.faces.new((wbm.verts.new((x0, y0 - w0, z0)), wbm.verts.new((x1, y1 - w1, z1)),
                   wbm.verts.new((x1, y1 + w1, z1)), wbm.verts.new((x0, y0 + w0, z0))))
wm = bpy.data.meshes.new("RiverWater"); wbm.to_mesh(wm); wbm.free()
wobj = bpy.data.objects.new("RiverWater", wm); bpy.context.collection.objects.link(wobj)
wobj.data.materials.append(MAT_SEA)

bpy.ops.mesh.primitive_plane_add(size=1.0, location=(470.0, 0.0, 0.0))
sea = bpy.context.active_object; sea.scale = (280.0, 400.0, 1.0); sea.data.materials.append(MAT_SEA)


def sample_h(x, y):
    ix = max(0, min(nx - 1, int((x + 600.0) / 1200.0 * (nx - 1))))
    iy = max(0, min(ny - 1, int((y + 200.0) / 400.0 * (ny - 1))))
    return float(HH[iy, ix])


hbm = bmesh.new()
bmesh.ops.create_cone(hbm, cap_ends=True, cap_tris=False, segments=14, radius1=0.30, radius2=0.25, depth=1.46, matrix=Matrix.Translation((0, 0, 0.73)))
bmesh.ops.create_uvsphere(hbm, u_segments=14, v_segments=10, radius=0.18, matrix=Matrix.Translation((0, 0, 1.63)))
hm = bpy.data.meshes.new("Human_Eye"); hbm.to_mesh(hm); hbm.free()
ho = bpy.data.objects.new("Human_Eye", hm); bpy.context.collection.objects.link(ho)
hx, hy = -42.0, -18.0
hz = sample_h(hx, hy)
ho.location = (hx, hy, hz); ho.data.materials.append(MAT_HUMAN)

bpy.ops.object.light_add(type='SUN', location=(200.0, -300.0, 140.0))
sun = bpy.context.active_object; sun.data.energy = 4.6; sun.data.angle = math.radians(1.2)

world = bpy.context.scene.world or bpy.data.worlds.new("StudioWorld")
bpy.context.scene.world = world
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0); bg.inputs["Strength"].default_value = 0.45

bpy.ops.object.camera_add(location=(0, -760, 310))
cam = bpy.context.active_object; cam.data.clip_end = 9000.0
bpy.context.scene.camera = cam

scene = bpy.context.scene
scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
scene.cycles.samples = 14; scene.cycles.use_denoising = True

# Frame the 1.8m red human clearly in the foreground of Panel 2 (unobstructed!)
cam_eye_x, cam_eye_y = hx + 6.5, hy - 6.0
cam_eye_z = max(sample_h(cam_eye_x, cam_eye_y), hz) + 2.6
views = [
    ("v5_overview", 'PERSP', (  0.0, -760.0, 310.0), (   0.0,  0.0, 12.0), 28.0, 960, 480, 64.0),
    ("v5_eyelevel", 'PERSP', (cam_eye_x, cam_eye_y, cam_eye_z), (hx - 10.0, hy + 10.0, hz + 1.2), 34.0, 960, 480, 64.0),
    ("v5_coastal",  'PERSP', (615.0, -255.0,  96.0), ( 415.0, 22.0,  4.0), 32.0, 960, 480, 64.0),
    ("v5_topdown",  'ORTHO', (  0.0,    0.0, 950.0), (   0.0,  0.0,  0.0), 1240.0, 960, 480, 64.0),
]

for stem, ctype, cloc, ctgt, val, rx, ry, sun_el in views:
    sun.rotation_euler = (math.radians(sun_el), math.radians(10.0), math.radians(40.0))
    cam.data.type = ctype; scene.render.resolution_x = rx; scene.render.resolution_y = ry; cam.location = cloc
    if ctype == 'PERSP':
        cam.data.lens = val
        cam.rotation_euler = (Vector(ctgt) - Vector(cloc)).to_track_quat('-Z', 'Y').to_euler()
    else:
        cam.data.ortho_scale = val; cam.rotation_euler = (0.0, 0.0, 0.0)
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}.png")
    bpy.ops.render.render(write_still=True)

print("TERRAIN_V5_RENDER_OK", flush=True)
