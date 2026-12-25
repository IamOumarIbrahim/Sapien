import bpy
import bmesh
import math
import os
import random
import numpy as np
from mathutils import Vector, Matrix, noise

OUT_DIR = "/home/oumar/Sapien/Prehistoric/ArtSource/Highland"
os.makedirs(OUT_DIR, exist_ok=True)

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)


def make_clay_mat(name, color, roughness=0.78):
    mat = bpy.data.materials.new(name=name)
    mat.use_fake_user = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


MAT_ROCK = make_clay_mat("Clay_Rock", (0.50, 0.50, 0.52), 0.86)
MAT_CLIFF = make_clay_mat("Clay_Cliff", (0.46, 0.44, 0.42), 0.88)
MAT_ICE = make_clay_mat("Clay_Ice", (0.78, 0.84, 0.90), 0.30)
MAT_VOLCANO = make_clay_mat("Clay_Volcano", (0.35, 0.34, 0.36), 0.87)
MAT_GEYSER = make_clay_mat("Clay_Geyser", (0.68, 0.65, 0.60), 0.72)
MAT_HUMAN = make_clay_mat("Human_Scale_Ref", (0.98, 0.08, 0.06), 0.35)


def fbm(p, octaves=5, lacunarity=2.05, gain=0.5):
    amp, freq, total, norm = 0.5, 1.0, 0.0, 0.0
    for _ in range(octaves):
        total += amp * noise.noise(p * freq)
        norm += amp
        freq *= lacunarity
        amp *= gain
    return total / max(norm, 1e-6)


def ridged_fbm(p, octaves=5, lacunarity=2.12, gain=0.52):
    amp, freq, total, weight, norm = 0.5, 1.0, 0.0, 1.0, 0.0
    for _ in range(octaves):
        n = 1.0 - abs(noise.noise(p * freq))
        n = n * n * weight
        weight = max(0.0, min(1.0, n * 1.85))
        total += n * amp
        norm += amp
        freq *= lacunarity
        amp *= gain
    return total / max(norm, 1e-6)


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def dist_point_to_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-9:
        return math.hypot(px - ax, py - ay), 0.0
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy)), t


def run_erosion(H, cell_size_m, num_droplets=32000, thermal_iters=12, talus_deg=35.0, seed=42):
    ny, nx = H.shape
    H = H.astype(np.float64).copy()
    rng = np.random.default_rng(seed)

    batch = 2000
    inertia, sed_cap_f, min_slope = 0.28, 4.5, 0.01
    erode_s, dep_s, evap_s, grav = 0.26, 0.24, 0.024, 4.0
    for _ in range(max(1, num_droplets // batch)):
        px = rng.uniform(2.0, nx - 3.0, size=batch)
        py = rng.uniform(2.0, ny - 3.0, size=batch)
        dx = np.zeros(batch)
        dy = np.zeros(batch)
        vel = np.ones(batch)
        water = np.ones(batch)
        sed = np.zeros(batch)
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

            ndx = dx[idx] * inertia - gx * (1 - inertia)
            ndy = dy[idx] * inertia - gy * (1 - inertia)
            norm = np.hypot(ndx, ndy)
            zm = norm < 1e-6
            if np.any(zm):
                ang = rng.uniform(0.0, math.tau, size=np.sum(zm))
                ndx[zm], ndy[zm], norm[zm] = np.cos(ang), np.sin(ang), 1.0
            ndx /= norm
            ndy /= norm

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
            cap = np.maximum(-dh, min_slope) * vel[ki] * water[ki] * sed_cap_f
            dep = (sed[ki] > cap) | (dh > 0.0)
            amt = np.where(
                dep,
                np.where(dh > 0.0, np.minimum(dh, sed[ki]), (sed[ki] - cap) * dep_s),
                -np.minimum((cap - sed[ki]) * erode_s, -dh * 0.8),
            )
            np.add.at(H, (iyk, ixk), amt * (1 - fxk) * (1 - fyk))
            np.add.at(H, (iyk, ixk + 1), amt * fxk * (1 - fyk))
            np.add.at(H, (iyk + 1, ixk), amt * (1 - fxk) * fyk)
            np.add.at(H, (iyk + 1, ixk + 1), amt * fxk * fyk)
            np.clip(H, -6.0, 180.0, out=H)
            sed[ki] -= amt
            vel[ki] = np.sqrt(np.maximum(0.05, vel[ki] ** 2 - dh * grav))
            water[ki] *= (1.0 - evap_s)
            px[ki], py[ki], dx[ki], dy[ki] = nxk, nyk, ndx[inb], ndy[inb]

    max_dh = math.tan(math.radians(talus_deg)) * cell_size_m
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


def heightmap_to_closed_mesh(name, H, size_x, size_y, base_z=-4.0):
    ny, nx = H.shape
    bm = bmesh.new()
    top = [[None] * nx for _ in range(ny)]
    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            top[j][i] = bm.verts.new((x, y, float(H[j, i])))
    for j in range(ny - 1):
        for i in range(nx - 1):
            bm.faces.new((top[j][i], top[j][i + 1], top[j + 1][i + 1], top[j + 1][i]))
    border = (
        [top[0][i] for i in range(nx)]
        + [top[j][nx - 1] for j in range(1, ny)]
        + [top[ny - 1][i] for i in range(nx - 2, -1, -1)]
        + [top[j][0] for j in range(ny - 2, 0, -1)]
    )
    bot = [bm.verts.new((v.co.x, v.co.y, base_z)) for v in border]
    nb = len(border)
    for k in range(nb):
        kn = (k + 1) % nb
        bm.faces.new((border[k], bot[k], bot[kn], border[kn]))
    bm.faces.new(bot[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def voxel_remesh_and_trim(obj, voxel_size, z_cut=-1.0, smooth_iters=0):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    dx, dy, dz = obj.dimensions
    vol = max(1.0, dx * dy * dz)
    safe_voxel = max(voxel_size, (vol / 5_000_000.0) ** (1.0 / 3.0))
    print(f"  Remeshing {obj.name}: dims=({dx:.1f},{dy:.1f},{dz:.1f}), voxel={safe_voxel:.3f}", flush=True)
    rem = obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    rem.mode = 'VOXEL'
    rem.voxel_size = safe_voxel
    rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)
    if smooth_iters > 0:
        sm = obj.modifiers.new(name="Smooth", type='SMOOTH')
        sm.factor = 0.25
        sm.iterations = smooth_iters
        bpy.ops.object.modifier_apply(modifier=sm.name)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    to_del = [f for f in bm.faces if max(v.co.z for v in f.verts) < z_cut]
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context='FACES')
    unused = [v for v in bm.verts if not v.link_faces]
    if unused:
        bmesh.ops.delete(bm, geom=unused, context='VERTS')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()


def displace_3d(obj, fn):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    new_cos = [v.co + fn(v.co, v.normal) if v.co.z > -0.25 else v.co.copy() for v in bm.verts]
    for v, co in zip(bm.verts, new_cos):
        v.co = co
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()


def crisp_shading(obj, sharp_deg=28.0):
    mesh = obj.data
    for p in mesh.polygons:
        p.use_smooth = True
    bm = bmesh.new()
    bm.from_mesh(mesh)
    th = math.radians(sharp_deg)
    sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > th]
    if sharp:
        bmesh.ops.split_edges(bm, edges=sharp)
    bm.to_mesh(mesh)
    bm.free()


def make_cleaved_block(tbm, sx, sy, sz, rot_z, tilt_x, tilt_y, cx, cy, cz, seed_v):
    """Build a sharp planar-cleaved angular rock/ice block (NEVER a rounded snowball!)."""
    bmesh.ops.create_cube(tbm, size=1.0)
    bmesh.ops.subdivide_edges(tbm, edges=list(tbm.edges), cuts=2, use_grid_fill=True)
    # Apply 4 random planar bevel-cuts via vertex clamping along cleavage normals
    rng = random.Random(seed_v)
    planes = []
    for _ in range(4):
        n = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.7, 1))).normalized()
        d = rng.uniform(0.32, 0.56)
        planes.append((n, d))
    rot_m = Matrix.Rotation(rot_z, 3, 'Z') @ Matrix.Rotation(tilt_x, 3, 'X') @ Matrix.Rotation(tilt_y, 3, 'Y')
    for v in tbm.verts:
        p = v.co.copy()
        for n, d in planes:
            proj = p.dot(n)
            if proj > d:
                p -= n * (proj - d)
        p = Vector((p.x * sx, p.y * sy, p.z * sz))
        p = rot_m @ p
        v.co = Vector((p.x + cx, p.y + cy, p.z + cz))


# ============================================================
# 1. MOUNTAINS (240m x 200m x 105m):
#    - 4 bold radiating spurs (30-45m out) + deep 25m re-entrant valleys (NO oval disc!)
#    - Dramatic 50m wide, 25m deep glacial CIRQUE below main summit with 60° headwall
#      framed by 2 razor knife arêtes
#    - 3 branching trunk gullies (7-10m deep) with tributaries
#    - 3 broken 10-14m rocky cliff bands + 34° talus fans
#    - Zero CorrectiveSmooth so rock planes stay razor-sharp!
# ============================================================
def build_mountains():
    nx, ny = 210, 180
    size_x, size_y = 250.0, 210.0
    H = np.full((ny, nx), -2.5, dtype=np.float64)

    # 4 radiating primary ridge spurs from main summit (-18, 12) & east peak (46, 18)
    # Each spur: (ax, ay, bx, by, h_start, h_end, width_start, width_end)
    spurs = [
        (-18.0,  12.0, -108.0, -32.0, 104.0, 12.0, 44.0, 24.0),  # SW long alpine spur (45m out)
        (-18.0,  12.0,  -28.0, -88.0, 104.0, 10.0, 38.0, 22.0),  # S knife arête framing cirque!
        (-18.0,  12.0,   46.0,  18.0, 104.0, 76.0, 42.0, 38.0),  # Main high saddle ridge
        ( 46.0,  18.0,   32.0, -76.0,  76.0, 10.0, 36.0, 20.0),  # SE arête framing cirque!
        ( 46.0,  18.0,  112.0,  46.0,  76.0,  8.0, 38.0, 22.0),  # NE radiating spur
        (-18.0,  12.0,  -72.0,  82.0, 104.0, 10.0, 40.0, 22.0),  # NW buttress spur
    ]

    # 3 branching trunk gullies + tributaries carved explicitly!
    gullies = [
        # (ax, ay, bx, by, width, depth)
        ( -4.0, -14.0,  -2.0, -86.0, 11.0,  9.5),  # Main cirque outlet trunk gully
        (-20.0, -36.0,  -3.0, -55.0,  6.0,  5.0),  # Tributary 1
        ( 16.0, -32.0,   0.0, -58.0,  6.0,  5.0),  # Tributary 2
        (-45.0,  -8.0, -92.0, -68.0,  9.5,  8.0),  # West trunk gully
        (-62.0, -24.0, -74.0, -48.0,  5.5,  4.5),  # West tributary
        ( 58.0,  -2.0,  96.0, -62.0,  9.5,  8.0),  # East trunk gully
        ( 76.0, -18.0,  84.0, -42.0,  5.5,  4.5),  # East tributary
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x

            # Build massif strictly from radiating ridge spurs (STAR-SHAPED, NO OVAL DISC!)
            h = 0.0
            for ax, ay, bx, by, hs, he, ws, we in spurs:
                # Organic ridge meander
                wx = x + 6.0 * fbm(Vector((x * 0.025, y * 0.025, 1.4)), octaves=2)
                wy = y + 6.0 * fbm(Vector((x * 0.025 + 4.1, y * 0.025, 2.8)), octaves=2)
                d, t = dist_point_to_seg(wx, wy, ax, ay, bx, by)
                w = ws + (we - ws) * t
                if d < w * 1.45:
                    crest = hs + (he - hs) * (t ** 1.15)
                    # Sharp knife-edge arête cross-section!
                    u = d / w
                    prof = max(0.0, 1.0 - u) ** 1.35
                    sh = crest * prof
                    # Smooth-max join at summit & saddle
                    if h == 0.0:
                        h = sh
                    else:
                        k = 7.0
                        h = max(h, sh) + max(0.0, k - abs(h - sh)) ** 2 / (4.0 * k)

            if h <= 0.15:
                H[j, i] = -2.2
                continue

            # Carve ONE dramatic glacial CIRQUE bowl below main summit at (2, -24): 50m wide, 25m deep, 60° headwall!
            cx_c, cy_c = 2.0, -24.0
            dc = math.hypot((x - cx_c) / 26.0, (y - cy_c) / 24.0)
            if dc < 1.25:
                # Asymmetric cirque: steep headwall toward north (+Y), open outlet toward south (-Y)
                cirque_cut = 25.0 * ((1.0 - smoothstep(0.15, 1.18, dc)) ** 1.3)
                h = max(6.0, h - cirque_cut)

            # Carve 3 branching trunk gullies + tributaries
            for ax, ay, bx, by, gw, gd in gullies:
                d, t = dist_point_to_seg(x + 3.5 * fbm(Vector((x * 0.05, y * 0.05, 7.1)), octaves=2),
                                         y + 3.5 * fbm(Vector((x * 0.05, y * 0.05, 9.3)), octaves=2),
                                         ax, ay, bx, by)
                if d < gw:
                    cut = gd * (1.0 - smoothstep(0.0, gw, d)) * smoothstep(0.0, 0.18, t)
                    h = max(0.0, h - cut)

            # Add 3 broken rocky cliff bands (8-14m tall) stepping across the upper faces!
            for band_z, band_h in ((28.0, 9.0), (50.0, 11.0), (74.0, 10.0)):
                # Broken laterally so bands aren't artificial contour rings
                band_break = smoothstep(-0.15, 0.35, fbm(Vector((x * 0.03, y * 0.03, band_z)), octaves=2))
                bz = band_z + 4.0 * fbm(Vector((x * 0.02, y * 0.02, band_z + 3.0)), octaves=2)
                if abs(h - bz) < band_h:
                    u_b = (h - (bz - band_h)) / (2.0 * band_h)
                    step = (smoothstep(0.32, 0.62, u_b) - u_b) * band_h * 0.75 * band_break
                    h += step

            # Angular alpine rock ribs
            ridges = ridged_fbm(Vector((x * 0.032, y * 0.032, 0.8)), octaves=4)
            h = h * (0.84 + 0.26 * ridges)
            H[j, i] = -2.2 + (h + 2.2) * smoothstep(0.15, 4.5, h)

    # Hydraulic + thermal erosion (creates 34° talus fans below gullies & sharpens tributaries!)
    H = run_erosion(H, cell_size_m=size_x / nx, num_droplets=34000, thermal_iters=14, talus_deg=34.0, seed=19)

    # Feather strictly to -2.2 wherever height < 0.3 (keeps the star-spur silhouette!)
    H = np.where(H < 0.2, -2.2, H)

    obj = heightmap_to_closed_mesh("SM_Highland_Mountains", H, size_x, size_y, base_z=-4.5)
    voxel_remesh_and_trim(obj, voxel_size=1.50, z_cut=-1.0, smooth_iters=0)

    # Crisp angular rock-facet 3D displacement (eliminates any soft sand-pile look!)
    def mtn_disp(co, n):
        steep = 1.0 - abs(n.z)
        upper = smoothstep(6.0, 35.0, co.z)
        crag = ridged_fbm(co * 0.085 + Vector((2.1, 5.4, 1.3)), octaves=3) - 0.44
        fract = ridged_fbm(co * 0.19 + Vector((7.3, 1.1, 4.2)), octaves=2) - 0.45
        return n * (1.8 * crag + 0.75 * fract) * (0.30 + 0.70 * steep) * upper

    displace_3d(obj, mtn_disp)
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_ROCK)
    return obj


# ============================================================
# 2. CLIFFS (124m x 64m x 40m):
#    - 4 distinct geological bed units (massive 8m, thin weak recessed 3m shale,
#      massive 7m cap, mixed fractured top) — ZERO uniform stacked plates!
#    - UNMISTAKABLE true 7° bedding dip (14.7m rise across 120m!)
#    - 2 bold buttresses projecting 9-10m + 1 fresh 13x15m concave rockfall scar
#    - 2 conjugate joint sets at ±70° to bedding + 3 full-height chimneys
#    - Continuous 12m tall (18m run at 34°) talus apron peaking below chimneys
#      + cleaved angular rock blocks (1-5m) 35% buried!
# ============================================================
def build_cliffs():
    bm = bmesh.new()
    dip_tan = math.tan(math.radians(7.0))  # 14.7m rise across 120m!

    # 2 bold buttresses projecting 9-10m forward at x=-26 and x=+28 + deep recesses!
    def cliff_front_y(x):
        b1 = -9.5 * math.exp(-((x + 26.0) / 14.0) ** 2)
        b2 = -9.0 * math.exp(-((x - 28.0) / 15.0) ** 2)
        recess = 5.5 * math.exp(-((x - 2.0) / 12.0) ** 2)
        return -4.0 + b1 + b2 + recess + 2.5 * fbm(Vector((x * 0.04, 2.0, 0.0)), octaves=2)

    # 3 full-height vertical chimneys/gullies at x=-40, x=+2, x=+44
    chimneys = [-40.0, 2.0, 44.0]

    nx, nd, nz = 100, 22, 24
    xs = [-60.0 + 120.0 * (i / nx) for i in range(nx + 1)]
    rings = []
    for x in xs:
        end_t = 1.0 - smoothstep(44.0, 59.5, abs(x))
        # Crest height follows the 7° geological dip gently while tapering at ends
        crest_h = (32.0 + 0.35 * x * dip_tan) * (0.20 + 0.80 * end_t)
        crest_h += 3.2 * ridged_fbm(Vector((x * 0.06, 1.0, 0.0)), octaves=3) * end_t
        fy0 = cliff_front_y(x)
        by0 = fy0 + 28.0

        # Chimney indentation
        chim_cut = sum(5.2 * math.exp(-((x - cx) / 2.6) ** 2) for cx in chimneys)

        ring = []
        for kz in range(nz + 1):
            fz = kz / nz
            z = -2.5 + (crest_h + 2.5) * fz
            # True 7°-dipping bedding coordinate: rises 14.7m from x=-60 to x=+60!
            z_bed = z - x * dip_tan

            # 4 DISTINCT GEOLOGICAL BED UNITS (massive -> recessed weak shale -> massive -> mixed):
            if z_bed < 9.0:
                unit_y = -0.8                                # Unit 1: Massive 8-9m resistant base
            elif z_bed < 14.5:
                unit_y = +3.0 + 0.6 * math.sin(z_bed * 3.5)  # Unit 2: Weak thin shale recessed 3m!
            elif z_bed < 22.5:
                unit_y = -1.6                                # Unit 3: Massive 8m overhanging caprock!
            else:
                unit_y = +0.5 - 0.8 * math.sin(z_bed * 1.4)  # Unit 4: Mixed fractured upper beds

            # Fresh concave rockfall scar (~13m wide x 15m tall) at x=+18, z=14..29!
            scar_d = math.hypot((x - 18.0) / 7.5, (z - 21.0) / 8.0)
            scar_cut = 4.2 * max(0.0, 1.0 - scar_d * scar_d)

            ring.append(bm.verts.new((x, fy0 + (unit_y + chim_cut + scar_cut) * end_t, z)))

        # Notched, fractured plateau top sloping down at the back
        for kd in range(1, nd + 1):
            fd = kd / nd
            ty = fy0 + (by0 - fy0) * fd
            back_drop = (crest_h + 2.5) * (smoothstep(0.42, 1.0, fd) ** 1.15)
            notch = 2.8 * (ridged_fbm(Vector((x * 0.08, ty * 0.08, 3.1)), octaves=3) - 0.35) * (1.0 - smoothstep(0.65, 1.0, fd))
            ring.append(bm.verts.new((x, ty, max(-2.5, crest_h - back_drop + notch - chim_cut * 0.35 * (1.0 - fd)))))

        ring.append(bm.verts.new((x, by0, -4.0)))
        ring.append(bm.verts.new((x, fy0 + 2.0, -4.0)))
        rings.append(ring)

    nr = len(rings[0])
    for i in range(nx):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(nr):
            kn = (k + 1) % nr
            bm.faces.new((r0[k], r1[k], r1[kn], r0[kn]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])

    # Continuous 10-14m tall (16-21m run at 34°) TALUS WEDGE peaking below the 3 chimneys!
    t_nx, t_ny = 90, 18
    t_v = [[None] * (t_nx + 1) for _ in range(t_ny + 1)]
    for i in range(t_nx + 1):
        x = -58.0 + 116.0 * (i / t_nx)
        end_t = 1.0 - smoothstep(45.0, 58.0, abs(x))
        fy = cliff_front_y(x)
        # Talus cones peak right underneath the 3 gullies/chimneys!
        chim_boost = sum(4.8 * math.exp(-((x - cx) / 10.0) ** 2) for cx in chimneys)
        talus_h = (9.5 + chim_boost) * end_t
        talus_run = talus_h / math.tan(math.radians(34.0)) + 2.5
        for j in range(t_ny + 1):
            fj = j / t_ny
            y = (fy + 4.0) - fj * (talus_run + 4.0)
            z = -2.0 + (talus_h + 2.0) * ((1.0 - fj) ** 1.15)
            z += 0.95 * (ridged_fbm(Vector((x * 0.14, y * 0.14, 5.2)), octaves=3) - 0.38) * (1.0 - fj)
            t_v[j][i] = bm.verts.new((x, y, z))
    for j in range(t_ny):
        for i in range(t_nx):
            bm.faces.new((t_v[j][i], t_v[j][i + 1], t_v[j + 1][i + 1], t_v[j + 1][i]))
    tbr = ([t_v[0][i] for i in range(t_nx + 1)] + [t_v[j][t_nx] for j in range(1, t_ny + 1)]
           + [t_v[t_ny][i] for i in range(t_nx - 1, -1, -1)] + [t_v[j][0] for j in range(t_ny - 1, 0, -1)])
    tbb = [bm.verts.new((v.co.x, v.co.y, -4.0)) for v in tbr]
    for k in range(len(tbr)):
        kn = (k + 1) % len(tbr)
        bm.faces.new((tbr[k], tbb[k], tbb[kn], tbr[kn]))
    bm.faces.new(tbb[::-1])

    # Clustered CLEAVED ANGULAR ROCK BLOCKS (1-5m, mostly small, 35% buried in talus — NO blobs!)
    rng = random.Random(88)
    for idx_b in range(42):
        # Cluster near chimneys & rockfall scar
        anchor = rng.choice([-40.0, -18.0, 2.0, 18.0, 44.0])
        bx = max(-52.0, min(52.0, anchor + rng.uniform(-12.0, 12.0)))
        fy = cliff_front_y(bx)
        dist = rng.uniform(3.0, 18.5)
        by = fy - dist
        tal_z = max(0.0, 11.0 * max(0.0, 1.0 - dist / 20.0) ** 1.15)
        # Mostly small 1.2-2.5m blocks with a few 4-5.5m hero boulders
        sz_base = rng.choice([1.2, 1.5, 1.8, 2.2, 2.8, 4.2, 5.2])
        sx, sy, sz = sz_base * rng.uniform(0.85, 1.35), sz_base * rng.uniform(0.75, 1.2), sz_base * rng.uniform(0.6, 0.95)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sx, sy, sz, rng.uniform(0, math.tau), rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4),
                           bx, by, tal_z + sz * 0.12, idx_b * 17 + 3)
        tm = bpy.data.meshes.new("_blk")
        tbm.to_mesh(tm)
        tbm.free()
        bm.from_mesh(tm)
        bpy.data.meshes.remove(tm)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("SM_Highland_Cliffs")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("SM_Highland_Cliffs", mesh)
    bpy.context.collection.objects.link(obj)

    voxel_remesh_and_trim(obj, voxel_size=0.82, z_cut=-0.9, smooth_iters=0)

    # Carve conjugate joint sets at ±70° to the 7° dipping bedding + crisp fracture ledges!
    j1 = math.radians(7.0 + 70.0)
    j2 = math.radians(7.0 - 70.0)
    c1, s1, c2, s2 = math.cos(j1), math.sin(j1), math.cos(j2), math.sin(j2)

    def cliff_disp(co, n):
        z_bed = co.z - co.x * dip_tan
        # Sharp bedding-plane parting ONLY at the 4 unit boundaries (NOT repeating every meter!)
        unit_crack = 0.0
        for ub in (9.0, 14.5, 22.5, 27.0):
            unit_crack -= 1.35 * math.exp(-((z_bed - ub) / 0.55) ** 2)
        # Conjugate joints at ±70° spaced 7-13m!
        u1 = co.x * c1 + co.z * s1
        u2 = co.x * c2 + co.z * s2
        k1 = smoothstep(0.76, 0.97, abs(math.sin(u1 * 0.34 + 0.8 * fbm(co * 0.04, octaves=2))))
        k2 = smoothstep(0.78, 0.97, abs(math.sin(u2 * 0.28 + 0.8 * fbm(co * 0.04 + Vector((4, 1, 2)), octaves=2))))
        joint_cut = -1.25 * k1 - 0.95 * k2
        chip = 0.72 * (ridged_fbm(co * 0.22 + Vector((1.5, 4.2, 2.8)), octaves=3) - 0.44)
        w = smoothstep(2.0, 12.0, co.z) * (0.35 + 0.65 * (1.0 - abs(n.z)))
        return n * (unit_crack + joint_cut + chip) * (0.25 + 0.75 * w)

    displace_3d(obj, cliff_disp)
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_CLIFF)
    return obj


# ============================================================
# 3. GLACIER (150m x 72m x 40m):
#    - 8 DEEP BOWED TRANSVERSE CREVASSES (2-4m wide, 10-16m deep!) across the top!
#    - Tilted fractured 5-9m SERAC FIELD carved into the steepening icefall!
#    - Sheer 17m FRACTURED CALVING WALL (vertical calving scars, NO rounded tube!)
#    - Asymmetric 14m wide x 7m tall MELTWATER CAVE ARCH with 4m overhang & 20m depth!
#    - ZERO flat base lip; irregular 4-6m lateral moraines + clustered faceted ice slabs!
# ============================================================
def build_glacier():
    nx, ny = 200, 108
    size_x, size_y = 156.0, 76.0
    H = np.full((ny, nx), -2.5, dtype=np.float64)

    def cy_fn(x):
        return 8.0 * math.sin(x * 0.036) - 2.0 * math.cos(x * 0.020)

    # 8 explicit bowed transverse crevasses across the glacier top!
    crevasse_xs = [-42.0, -31.0, -21.0, -11.0, -1.0, 9.0, 20.0, 32.0]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            cy = cy_fn(x)
            dy = y - cy
            half_w = 24.0 - 2.5 * smoothstep(-45.0, 15.0, x) - 2.5 * smoothstep(35.0, 56.0, x)
            half_w += 2.2 * fbm(Vector((x * 0.05, 1.3, 0.0)), octaves=2)
            lat = abs(dy) / max(half_w, 1.0)

            back_taper = 1.0 - smoothstep(54.0, 74.0, -x)
            # Jagged planar calving terminus wall around x ≈ 52 (vertical calving scars!)
            snout_x = 52.0 - 0.012 * (dy * dy) + 3.8 * (ridged_fbm(Vector((y * 0.09, 2.3, 0.0)), octaves=2) - 0.45)
            # NEAR-VERTICAL calving drop (1.2m transition!)
            snout_wall = 1.0 - smoothstep(snout_x - 1.1, snout_x + 0.3, x)
            # Steep fractured side walls (NO flat lip!)
            side_wall = 1.0 - smoothstep(0.86, 1.00, lat)
            ice_mask = back_taper * snout_wall * side_wall

            if ice_mask > 1e-4:
                t_flow = max(0.0, min(1.0, (x + 68.0) / 120.0))
                # 38m head -> steep icefall -> 17m sheer calving face!
                base_h = 38.0 * (1.0 - 0.52 * (t_flow ** 0.90))
                base_h += 7.0 * (1.0 - smoothstep(-22.0, 2.0, x))
                # Flatter topped cross-section with steep glacial sides (NOT a round loaf!)
                cross = 1.0 - 0.22 * (min(1.0, lat) ** 2.4)
                h = base_h * cross

                # Bowed transverse crevasses (1.8-3.8m wide, 10-16m deep, bowing downglacier in center!)
                bowed_x = x - 0.028 * (dy * dy) + 2.4 * fbm(Vector((x * 0.04, y * 0.04, 1.9)), octaves=2)
                for idx_c, cx_c in enumerate(crevasse_xs):
                    cw = 1.6 + (idx_c % 3) * 0.75
                    dc = abs(bowed_x - cx_c)
                    if dc < cw * 1.4:
                        # Sharp-lipped deep V-trough!
                        depth = 11.5 + 4.5 * (1.0 if -26.0 < cx_c < 14.0 else 0.55)
                        # Slight lateral break so crevasses feel geologically fractured
                        br = 0.55 + 0.45 * smoothstep(-0.3, 0.3, fbm(Vector((y * 0.06, idx_c * 3.1, 0.0)), octaves=2))
                        cut = depth * (1.0 - smoothstep(0.0, cw * 1.2, dc)) * br
                        h -= cut
                    # Tilted jagged serac ridge lip right on the downstream edge of each icefall crevasse!
                    elif 0.0 < (bowed_x - cx_c) < 5.5 and -28.0 < cx_c < 18.0:
                        u_s = (bowed_x - cx_c) / 5.5
                        serac_boost = 4.2 * (1.0 - u_s) * ridged_fbm(Vector((y * 0.14, idx_c * 2.1, 0.5)), octaves=2)
                        h += serac_boost

                ice_h = -2.2 + (max(0.5, h) + 2.2) * ice_mask
            else:
                ice_h = -2.2

            # Irregular rocky lateral moraines (3.5-6.5m high) flanking the ice margins (NO extruded lip!)
            m_lat = abs(dy) - half_w
            if -1.5 < m_lat < 11.0 and x < snout_x + 4.0:
                m_prof = math.exp(-((m_lat - 3.5) / 3.4) ** 2)
                m_var = 0.55 + 0.65 * ridged_fbm(Vector((x * 0.06, y * 0.06, 8.1)), octaves=3)
                m_h = -2.2 + (6.2 * m_prof * m_var + 2.2) * back_taper * (1.0 - smoothstep(snout_x - 2.0, snout_x + 5.0, x))
            else:
                m_h = -2.2

            H[j, i] = max(ice_h, m_h)

    obj = heightmap_to_closed_mesh("SM_Highland_Glacier", H, size_x, size_y, base_z=-4.5)

    # Carve ASYMMETRIC MELTWATER ICE CAVE ARCH (14m wide x 7.5m tall, 4m overhang, 22m deep!)
    # Build an asymmetric arch cutter mesh
    cbm = bmesh.new()
    segs = 24
    front_v, back_v = [], []
    cy_snout = cy_fn(50.0) - 2.5
    for s in range(segs):
        a = math.pi * s / (segs - 1)  # 0 to pi arch
        # Asymmetric arch (higher on left, slanted right shoulder)
        ry = 7.2 * math.cos(a)
        rz = 7.4 * (math.sin(a) ** 0.85) * (1.0 + 0.16 * math.cos(a))
        front_v.append(cbm.verts.new((58.0, cy_snout + ry, rz)))
        back_v.append(cbm.verts.new((30.0, cy_snout + ry * 0.72 + 2.5, rz * 0.75)))
    # Add floor vertices below z=0
    front_v.append(cbm.verts.new((58.0, cy_snout - 7.2, -3.0)))
    front_v.append(cbm.verts.new((58.0, cy_snout + 7.2, -3.0)))
    back_v.append(cbm.verts.new((30.0, cy_snout - 5.2 + 2.5, -3.0)))
    back_v.append(cbm.verts.new((30.0, cy_snout + 5.2 + 2.5, -3.0)))
    nf = len(front_v)
    for k in range(nf):
        kn = (k + 1) % nf
        cbm.faces.new((front_v[k], front_v[kn], back_v[kn], back_v[k]))
    cbm.faces.new(front_v)
    cbm.faces.new(back_v[::-1])
    bmesh.ops.recalc_face_normals(cbm, faces=cbm.faces)
    cmesh = bpy.data.meshes.new("_cave")
    cbm.to_mesh(cmesh)
    cbm.free()
    cave_obj = bpy.data.objects.new("_cave", cmesh)
    bpy.context.collection.objects.link(cave_obj)

    # Undercut overhang cutter (4m deep undercut across the calving wall!)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(53.0, cy_fn(50.0), 1.6))
    over_obj = bpy.context.active_object
    over_obj.scale = (8.0, 44.0, 3.6)

    for cutter in (cave_obj, over_obj):
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bmod = obj.modifiers.new(name="IceCarve", type='BOOLEAN')
        bmod.operation = 'DIFFERENCE'
        bmod.object = cutter
        bmod.solver = 'FLOAT'
        try:
            bpy.ops.object.modifier_apply(modifier=bmod.name)
        except Exception:
            obj.modifiers.remove(bmod)
        bpy.data.objects.remove(cutter, do_unlink=True)

    # Cluster SHARP CLEAVED ANGULAR ICE SLABS (3-7m right under the calving face, smaller pieces farther out!)
    bm_ice = bmesh.new()
    bm_ice.from_mesh(obj.data)
    rng = random.Random(212)
    for k in range(22):
        # Larger slabs clustered tight under the calving wall (x=52..59), smaller farther out (x=60..72)
        if k < 10:
            cx = rng.uniform(52.5, 59.0)
            sz_b = rng.uniform(3.2, 6.8)
        else:
            cx = rng.uniform(58.0, 72.0)
            sz_b = rng.uniform(1.2, 3.2)
        cy = cy_fn(50.0) + rng.uniform(-19.0, 19.0)
        # Keep clear of the cave mouth center so the cave arch reads cleanly!
        if abs(cy - cy_snout) < 5.5 and cx < 61.0:
            cy += 8.5 if cy >= cy_snout else -8.5
        sx, sy, sz = sz_b * rng.uniform(0.7, 1.25), sz_b * rng.uniform(0.6, 1.15), sz_b * rng.uniform(0.55, 0.95)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sx, sy, sz, rng.uniform(0, math.tau), rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5),
                           cx, cy, sz * 0.28, k * 23 + 7)
        tm = bpy.data.meshes.new("_islab")
        tbm.to_mesh(tm)
        tbm.free()
        bm_ice.from_mesh(tm)
        bpy.data.meshes.remove(tm)

    bm_ice.to_mesh(obj.data)
    bm_ice.free()

    # ZERO smoothing after voxel remesh so every crevasse lip & calving scar stays RAZOR-SHARP!
    voxel_remesh_and_trim(obj, voxel_size=0.95, z_cut=-1.0, smooth_iters=0)

    def glacier_disp(co, n):
        steep = 1.0 - abs(n.z)
        # Sharp planar vertical calving scars on the snout & crisp ice foliation bands
        fol = math.sin(co.z * 1.1 + 0.09 * co.x + 1.2 * fbm(co * 0.06, octaves=2))
        facet = ridged_fbm(co * 0.15 + Vector((3.1, 6.2, 1.4)), octaves=3) - 0.46
        return n * (0.55 * fol * steep + 1.15 * facet) * smoothstep(0.4, 3.5, co.z)

    displace_3d(obj, glacier_disp)
    crisp_shading(obj, sharp_deg=22.0)
    obj.data.materials.append(MAT_ICE)
    return obj


# ============================================================
# 4. VOLCANO (210m x 210m x 76m):
#    - Classic concave 33° -> <9° stratovolcano profile
#    - WIDE 26m, DEEP 22m caldera breach feeding the longest lava flow!
#    - 3 UNMISTAKABLE raised-levee lava flows (10-15m wide, 3-4.5m levees,
#      6-8m thick bulbous lobed toes extending 20-30m PAST the cone base!)
#    - Prominent PARASITIC SIDE CONE (44m wide, 18m tall) breaking the silhouette!
#    - Varied barrancos (2-9m deep) with smooth un-eroded sectors between them!
# ============================================================
def build_volcano():
    nx, ny = 210, 210
    size_x, size_y = 225.0, 225.0
    H = np.full((ny, nx), -2.5, dtype=np.float64)

    rim_r = 21.0
    rim_h = 74.0
    cone_r = 78.0

    # 3 distinct raised-levee lava flows extending 20-30m PAST cone_r (breaking the ellipse!)
    flows = [
        # (start_ang, curve_amp, curve_freq, max_r, width, height)
        (-1.15,  0.14, 0.055, 106.0, 12.5, 6.8),  # Longest flow pouring right out of the 26m breach!
        (-2.15, -0.11, 0.050,  96.0, 10.5, 5.6),  # SW lobed lava tongue
        ( 0.15,  0.10, 0.052,  92.0,  9.5, 5.2),  # East flank lava lobe
    ]

    # Prominent parasitic cone on the EAST/RIGHT silhouette edge (+62, -12) — 44m wide, 22m tall!
    pcx, pcy, pcr, pch = 64.0, -14.0, 24.0, 22.0

    # Selected varied barranco gully angles (leaving smooth un-eroded sectors between them!)
    barrancos = [
        # (angle, width_rad, depth)
        (-0.35, 0.10, 8.5),
        (-1.65, 0.08, 6.0),
        (-2.75, 0.11, 9.0),
        ( 0.95, 0.09, 7.5),
        ( 1.95, 0.07, 4.5),
        ( 2.65, 0.10, 8.0),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            r = math.hypot(x, y)
            theta = math.atan2(y, x)
            r_scale = 1.0 + 0.06 * math.sin(2.0 * theta + 0.3) + 0.05 * math.cos(3.0 * theta - 0.7)
            r_eff = r / r_scale

            # Base stratovolcano cone
            cone_mask = 1.0 - smoothstep(cone_r * 0.76, cone_r, r_eff)
            if r_eff >= rim_r:
                t = min(1.0, (r_eff - rim_r) / (cone_r - rim_r))
                h = rim_h * ((1.0 - t) ** 1.90) * cone_mask
                # Varied barrancos (2-9m deep) with smooth sectors between!
                g_mask = smoothstep(rim_r + 2.0, rim_r + 14.0, r_eff) * (1.0 - smoothstep(cone_r * 0.72, cone_r * 0.96, r_eff))
                for ba, bw, bd in barrancos:
                    da = math.atan2(math.sin(theta - ba - 0.06 * math.sin(r_eff * 0.08)),
                                    math.cos(theta - ba - 0.06 * math.sin(r_eff * 0.08)))
                    if abs(da) < bw * 1.4:
                        h -= bd * (1.0 - smoothstep(0.0, bw * 1.2, abs(da))) * g_mask
            else:
                t_in = r_eff / rim_r
                crater = 42.0 + (rim_h - 42.0) * (t_in ** 2.5)
                inner = 42.0 + 13.0 * max(0.0, 1.0 - r_eff / 9.0) ** 1.4
                if r_eff < 2.8:
                    inner -= 4.5 * (1.0 - r_eff / 2.8)
                h = max(crater, inner)

            # Thick uneven caldera rim + WIDE 26m, DEEP 22m breach at theta = -1.15!
            rim_band = math.exp(-((r_eff - rim_r) / 6.5) ** 2)
            rim_undul = fbm(Vector((math.cos(theta) * 1.8, math.sin(theta) * 1.8, 3.3)), octaves=3) * 9.5
            d_br = math.atan2(math.sin(theta + 1.15), math.cos(theta + 1.15))
            breach = 23.0 * math.exp(-(d_br / 0.44) ** 2)  # ~26m wide at rim_r=21!
            h = max(0.0, h + (rim_undul - breach) * rim_band)

            # Prominent PARASITIC SIDE CONE breaking the right silhouette!
            rp = math.hypot(x - pcx, y - pcy)
            if rp < pcr * 1.15:
                pt = min(1.0, rp / (pcr * 1.15))
                ph = pch * ((1.0 - pt) ** 1.35)
                if rp < 5.0:
                    ph -= 6.5 * ((1.0 - rp / 5.0) ** 1.7)
                h = max(h, ph)

            # 3 BOLD RAISED-LEVEE LAVA FLOWS with 6-8m thick bulbous lobed snouts extending past base!
            if r > rim_r * 0.80:
                for f_ang, c_amp, c_freq, f_max, f_w, f_h in flows:
                    if r < f_max + 6.0:
                        ta = f_ang + c_amp * math.sin((r - rim_r) * c_freq)
                        da = math.atan2(math.sin(theta - ta), math.cos(theta - ta))
                        lat_m = abs(da) * r
                        # Bulbous widened lobed toe!
                        w_eff = f_w * (1.0 + 0.50 * smoothstep(f_max * 0.68, f_max, r))
                        if lat_m < w_eff * 0.72:
                            u = lat_m / (w_eff * 0.55)
                            # Raised cooled levee banks (3-4m high) + central lava channel + thick bulbous snout!
                            body = 1.0 - smoothstep(0.75, 1.18, u)
                            levee_ridge = 0.58 * math.exp(-((u - 0.78) / 0.22) ** 2)
                            # Steep bulbous toe drop-off at f_max
                            toe = 1.0 - smoothstep(f_max - 5.0, f_max + 1.5, r)
                            start = smoothstep(rim_r * 0.85, rim_r + 6.0, r)
                            # Extra thick snout lobe near terminus
                            snout_thick = 1.0 + 0.35 * smoothstep(f_max * 0.72, f_max - 3.0, r)
                            flow_add = f_h * snout_thick * (body * 0.78 + levee_ridge) * toe * start
                            h = max(h + flow_add * 0.75, flow_add * 1.15)

            H[j, i] = -2.2 + (h + 2.2) * smoothstep(0.15, 2.5, h)

    # Light hydraulic erosion to feather ash fans without erasing the bold lava levees!
    H = run_erosion(H, cell_size_m=size_x / nx, num_droplets=18000, thermal_iters=8, talus_deg=35.0, seed=105)
    H = np.where(H < 0.2, -2.2, H)

    obj = heightmap_to_closed_mesh("SM_Highland_Volcano", H, size_x, size_y, base_z=-4.5)
    voxel_remesh_and_trim(obj, voxel_size=1.45, z_cut=-1.0, smooth_iters=0)

    def volc_disp(co, n):
        crag = ridged_fbm(co * 0.11 + Vector((4.1, 2.3, 1.1)), octaves=3) - 0.45
        fine = ridged_fbm(co * 0.25 + Vector((1.2, 8.4, 3.7)), octaves=2) - 0.45
        w = smoothstep(1.5, 18.0, co.z) * (0.40 + 0.60 * (1.0 - abs(n.z)))
        return n * (1.25 * crag + 0.45 * fine) * w

    displace_3d(obj, volc_disp)
    crisp_shading(obj, sharp_deg=28.0)
    obj.data.materials.append(MAT_VOLCANO)
    return obj


# ============================================================
# 5. GEYSER (24m x 20m x 1.9m):
#    - ZERO floating detached plates!
#    - 16 OVERLAPPING SCALLOPED RIMSTONE POOLS (1.5-5m across) with
#      truly FLAT recessed floors and crisp 0.25-0.38m raised rims!
#    - Vent offset 4m uphill, SQUASHED knobby 1.4m sinter cone with
#      0.15-0.35m mineral knobs & irregular hollow throat!
#    - Crisp meandering RUNOFF CHANNEL (0.85m wide, 0.30m deep) from vent to edge!
# ============================================================
def build_geyser():
    nx, ny = 220, 190
    size_x, size_y = 26.0, 22.0
    H = np.full((ny, nx), -0.45, dtype=np.float64)

    # Vent offset 4m uphill at (-4.2, +2.6)
    vx, vy = -4.2, 2.6

    # 16 overlapping scalloped travertine rimstone pools cascading downhill!
    # Ordered from lowest (outer) to highest (near vent) so higher pools naturally overlap lower ones!
    pools = [
        # (cx, cy, rx, ry, ang, floor_z, rim_h)
        ( 7.6, -4.6, 2.4, 1.8, -0.3, 0.24, 0.26),
        ( 4.6, -5.8, 2.6, 1.9,  0.1, 0.28, 0.26),
        ( 0.8, -6.2, 2.5, 1.8,  0.3, 0.30, 0.26),
        (-3.0, -5.4, 2.3, 1.7,  0.5, 0.34, 0.26),
        ( 6.4, -2.0, 2.7, 2.0, -0.4, 0.44, 0.28),
        ( 3.0, -3.5, 2.9, 2.1, -0.1, 0.50, 0.30),
        (-0.8, -3.8, 2.8, 2.0,  0.2, 0.54, 0.30),
        (-4.5, -2.8, 2.5, 1.9,  0.6, 0.58, 0.28),
        ( 4.2,  0.4, 2.5, 1.8, -0.3, 0.68, 0.30),
        ( 1.2, -1.2, 3.0, 2.2,  0.0, 0.76, 0.32),
        (-2.2, -1.4, 2.7, 2.0,  0.4, 0.82, 0.32),
        (-6.2, -0.4, 2.2, 1.7,  0.7, 0.74, 0.28),
        ( 2.0,  1.8, 2.3, 1.7, -0.2, 0.92, 0.32),
        (-0.8,  0.8, 2.6, 1.9,  0.2, 1.02, 0.34),
        (-6.4,  2.2, 2.0, 1.6,  0.5, 0.96, 0.30),
        (-2.4,  1.4, 2.2, 1.7,  0.1, 1.16, 0.36),
    ]

    # Meandering runoff channel polyline from vent (-4.2, 2.6) to outer edge (+9.8, -5.8)
    ch_pts = [
        (-3.2,  2.0), (-1.2,  0.6), ( 0.8, -0.8), ( 2.6, -2.4),
        ( 4.8, -3.2), ( 7.0, -4.4), ( 9.8, -5.8),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Irregular organic feathered apron (NO circular disc, NO detached plates!)
            wx = x + 2.0 * fbm(Vector((x * 0.16, y * 0.16, 1.2)), octaves=3)
            wy = y + 1.8 * fbm(Vector((x * 0.16 + 3.5, y * 0.16 - 1.9, 2.4)), octaves=3)
            ex = ((wx - 0.4) / 11.4) ** 2 + ((wy + 1.0) / 8.8) ** 2
            mask = 1.0 - smoothstep(0.58, 0.98, ex)
            if mask <= 1e-4:
                H[j, i] = -0.40
                continue

            d_vent = math.hypot(x - vx, y - vy)
            h = 0.85 * max(0.0, 1.0 - d_vent / 14.0) ** 1.35

            # Stamp 16 overlapping scalloped rimstone pools (FLAT floors + crisp 0.25-0.36m raised lips!)
            for pcx, pcy, prx, pry, pang, fz, rh in pools:
                dx, dy = x - pcx, y - pcy
                ca, sa = math.cos(pang), math.sin(pang)
                lx = (dx * ca - dy * sa) / prx
                ly = (dx * sa + dy * ca) / pry
                pr = math.hypot(lx, ly)
                if pr < 1.32:
                    ap = math.atan2(ly, lx)
                    sc = 1.0 + 0.14 * math.sin(3.0 * ap + pcx) + 0.08 * math.cos(5.0 * ap - pcy)
                    pe = pr / sc
                    if pe < 1.18:
                        if pe < 0.84:
                            # Truly FLAT recessed pool water floor!
                            h = max(h, fz) if h < fz + 0.15 else h
                            if h < fz + 0.22:
                                h = fz
                        else:
                            # Crisp 0.26-0.36m tall, ~0.25m wide travertine rimstone dam wall!
                            rim = rh * math.exp(-((pe - 0.94) / 0.08) ** 2)
                            outer = 1.0 - smoothstep(0.96, 1.16, pe)
                            h = max(h, (fz + rim) * outer)

            # Carve crisp MEANDERING RUNOFF CHANNEL (0.85m wide, 0.30m deep) from vent to edge!
            min_cd = 99.0
            for k in range(len(ch_pts) - 1):
                cd, _ = dist_point_to_seg(x, y, ch_pts[k][0], ch_pts[k][1], ch_pts[k + 1][0], ch_pts[k + 1][1])
                if cd < min_cd:
                    min_cd = cd
            if min_cd < 0.95:
                ch_cut = 0.32 * (1.0 - smoothstep(0.18, 0.88, min_cd))
                h = max(0.05, h - ch_cut)

            # Squat, chunky, KNOBBY sinter cone (1.45m tall above apron, thick crusty lip & irregular throat!)
            if d_vent < 3.6:
                av = math.atan2(y - vy, x - vx)
                # Irregular oval/lobed vent opening
                v_rad = 0.62 * (1.0 + 0.20 * math.sin(2.0 * av + 0.7) + 0.12 * math.cos(3.0 * av))
                knob_r = 1.0 + 0.15 * math.sin(3.0 * av + 0.4) + 0.10 * math.cos(5.0 * av - 1.0)
                dv = d_vent / knob_r
                if dv >= v_rad:
                    tc = max(0.0, 1.0 - (dv - v_rad) / 2.4)
                    # Squat broad sinter dome (~1.45m above pool terrace, total ~2.5m)
                    cone = 1.15 + 1.45 * (tc ** 1.25)
                    # 0.15-0.35m knobby cauliflower geyserite blisters!
                    knobs = 0.32 * ridged_fbm(Vector((x * 1.6, y * 1.6, dv * 1.1)), octaves=3) * tc
                    h = max(h, cone + knobs)
                else:
                    # Deep irregular hollow vent throat!
                    tin = dv / max(v_rad, 0.1)
                    h = 0.25 + 2.30 * (tin ** 2.6)

            H[j, i] = -0.40 + (max(0.0, h) + 0.40) * mask

    obj = heightmap_to_closed_mesh("SM_Highland_Geyser", H, size_x, size_y, base_z=-1.0)
    voxel_remesh_and_trim(obj, voxel_size=0.16, z_cut=-0.25, smooth_iters=0)

    def geyser_disp(co, n):
        # Fine knobby mineral geyserite crust on cone & rimstone lips (keep pool floors flat!)
        steep = 1.0 - abs(n.z)
        crust = (ridged_fbm(co * 1.8 + Vector((2.1, 4.3, 1.7)), octaves=3) - 0.45) * 0.09
        return n * crust * (0.20 + 0.80 * steep) * smoothstep(0.10, 0.50, co.z)

    displace_3d(obj, geyser_disp)
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_GEYSER)
    return obj


def create_human_ref(name, loc):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.30, radius2=0.26, depth=1.46, matrix=Matrix.Translation((0, 0, 0.73)))
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.18, matrix=Matrix.Translation((0, 0, 1.63)))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.data.materials.append(MAT_HUMAN)
    return obj


# Studio lighting
bpy.ops.object.light_add(type='SUN', location=(140.0, -160.0, 150.0))
sun = bpy.context.active_object
sun.name = "KeySun"
sun.data.energy = 4.4
sun.data.angle = math.radians(1.8)
sun.rotation_euler = (math.radians(56.0), math.radians(10.0), math.radians(40.0))

world = bpy.context.scene.world
if not world:
    world = bpy.data.worlds.new("StudioWorld")
    bpy.context.scene.world = world
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
    bg.inputs["Strength"].default_value = 0.48

bpy.ops.mesh.primitive_plane_add(size=2000.0, location=(0.0, 0.0, 0.0))
gnd = bpy.context.active_object
gnd.name = "ShowcaseGround"
gnd.data.materials.append(make_clay_mat("Clay_Ground", (0.25, 0.26, 0.28), 0.95))

bpy.ops.object.camera_add(location=(0.0, -100.0, 50.0))
cam = bpy.context.active_object
cam.name = "InspectCamera"
cam.data.clip_end = 5000.0
bpy.context.scene.camera = cam

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 16
scene.cycles.use_denoising = True

human_obj = create_human_ref("Human_180cm", (0, 0, 0))

# Each landmark gets BOTH a 3/4 hero view (with 1.8m red human) AND a high/top view!
specs = [
    ("SM_Highland_Mountains", build_mountains, "v4_mountains",
     ( -18.0, -275.0,  76.0), (  0.0, -10.0, 36.0), 32.0, (  2.0, -98.0, 0.0),
     (  20.0,  -95.0, 260.0), (  0.0,   0.0, 20.0)),
    ("SM_Highland_Cliffs",    build_cliffs,    "v4_cliffs",
     ( -28.0, -126.0,  26.0), (  0.0,  -2.0, 16.0), 32.0, ( -4.0, -34.0, 0.0),
     (  10.0,  -65.0, 125.0), (  0.0,   0.0, 12.0)),
    ("SM_Highland_Glacier",   build_glacier,   "v4_glacier",
     ( 128.0,  -96.0,  42.0), (  6.0,   0.0, 13.0), 34.0, ( 65.0,  -6.0, 0.0),
     (  35.0,  -55.0, 175.0), (  0.0,   0.0, 10.0)),
    ("SM_Highland_Volcano",   build_volcano,   "v4_volcano",
     (  88.0, -235.0,  86.0), ( 12.0,  -8.0, 26.0), 32.0, ( 38.0, -108.0, 0.0),
     (  25.0,  -80.0, 265.0), ( 10.0,  -6.0, 15.0)),
    ("SM_Highland_Geyser",    build_geyser,    "v4_geyser",
     (  16.0,  -19.0,   7.5), (  0.2,  -0.6,  0.9), 34.0, (  6.0,  -9.5, 0.0),
     (   2.0,   -6.0,  28.0), (  0.2,  -0.8,  0.5)),
]

for name, builder, stem, cloc, ctgt, lens, hloc, tloc, ttgt in specs:
    obj = builder()
    obj.location = (0.0, 0.0, 0.0)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    fbx_path = os.path.join(OUT_DIR, f"{name}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=fbx_path,
        use_selection=True,
        global_scale=1.0,
        apply_scale_options='FBX_SCALE_ALL',
        object_types={'MESH'},
        use_mesh_modifiers=True,
        mesh_smooth_type='FACE',
        axis_forward='-Y',
        axis_up='Z',
    )
    print(f"Exported {fbx_path} ({len(obj.data.polygons)} polys)", flush=True)

    # 1) Hero 3/4 view with 1.8m human figure
    human_obj.location = hloc
    scene.render.resolution_x = 840
    scene.render.resolution_y = 520
    cam.location = cloc
    cam.rotation_euler = (Vector(ctgt) - Vector(cloc)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}_hero.png")
    bpy.ops.render.render(write_still=True)

    # 2) High/top-down view inset
    scene.render.resolution_x = 420
    scene.render.resolution_y = 260
    cam.location = tloc
    cam.rotation_euler = (Vector(ttgt) - Vector(tloc)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = 34.0
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}_top.png")
    bpy.ops.render.render(write_still=True)

    mesh_data = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(mesh_data)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
