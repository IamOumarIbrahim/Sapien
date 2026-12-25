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
MAT_ICE = make_clay_mat("Clay_Ice", (0.78, 0.84, 0.90), 0.28)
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


def dist_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-9:
        return math.hypot(px - ax, py - ay), 0.0
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy)), t


def run_erosion(H, cell_size_m, num_droplets=26000, thermal_iters=10, talus_deg=34.5, seed=42):
    ny, nx = H.shape
    H = H.astype(np.float64).copy()
    rng = np.random.default_rng(seed)
    batch = 2000
    for _ in range(max(1, num_droplets // batch)):
        px = rng.uniform(2.0, nx - 3.0, size=batch)
        py = rng.uniform(2.0, ny - 3.0, size=batch)
        dx = np.zeros(batch); dy = np.zeros(batch)
        vel = np.ones(batch); water = np.ones(batch); sed = np.zeros(batch)
        alive = np.ones(batch, dtype=bool)
        for _step in range(42):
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
            cap = np.maximum(-dh, 0.01) * vel[ki] * water[ki] * 4.2
            dep = (sed[ki] > cap) | (dh > 0.0)
            amt = np.where(dep, np.where(dh > 0.0, np.minimum(dh, sed[ki]), (sed[ki] - cap) * 0.24),
                           -np.minimum((cap - sed[ki]) * 0.24, -dh * 0.8))
            np.add.at(H, (iyk, ixk), amt * (1 - fxk) * (1 - fyk))
            np.add.at(H, (iyk, ixk + 1), amt * fxk * (1 - fyk))
            np.add.at(H, (iyk + 1, ixk), amt * (1 - fxk) * fyk)
            np.add.at(H, (iyk + 1, ixk + 1), amt * fxk * fyk)
            np.clip(H, -6.0, 180.0, out=H)
            sed[ki] -= amt
            vel[ki] = np.sqrt(np.maximum(0.05, vel[ki] ** 2 - dh * 4.0))
            water[ki] *= 0.976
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


def heightmap_to_closed_mesh(name, H, size_x, size_y, base_z=-4.5):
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
    border = ([top[0][i] for i in range(nx)] + [top[j][nx - 1] for j in range(1, ny)]
              + [top[ny - 1][i] for i in range(nx - 2, -1, -1)] + [top[j][0] for j in range(ny - 2, 0, -1)])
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
    safe_voxel = max(voxel_size, (vol / 5_500_000.0) ** (1.0 / 3.0))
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
    new_cos = [v.co + fn(v.co, v.normal) if v.co.z > -0.2 else v.co.copy() for v in bm.verts]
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
    bmesh.ops.create_cube(tbm, size=1.0)
    bmesh.ops.subdivide_edges(tbm, edges=list(tbm.edges), cuts=2, use_grid_fill=True)
    rng = random.Random(seed_v)
    planes = [(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.6, 1))).normalized(),
               rng.uniform(0.30, 0.54)) for _ in range(5)]
    rot_m = Matrix.Rotation(rot_z, 3, 'Z') @ Matrix.Rotation(tilt_x, 3, 'X') @ Matrix.Rotation(tilt_y, 3, 'Y')
    for v in tbm.verts:
        p = v.co.copy()
        for n, d in planes:
            proj = p.dot(n)
            if proj > d:
                p -= n * (proj - d)
        p = rot_m @ Vector((p.x * sx, p.y * sy, p.z * sz))
        v.co = Vector((p.x + cx, p.y + cy, p.z + cz))


# ============================================================
# 1. MOUNTAINS:
#    - Unmistakable amphitheater CIRQUE BOWL (62° headwall, flat tarn floor,
#      raised moraine lip) framed by 2 clean knife arêtes!
#    - 3 UNEQUAL V-shaped branching trunk gullies with 2-4 tributaries each!
#    - 3 bold broken 8-12m rocky cliff-band steps (no faint contour lines!)
#    - Distinct 34° talus fan cones below each gully mouth, smooth feathered base!
# ============================================================
def build_mountains():
    nx, ny = 220, 190
    size_x, size_y = 260.0, 220.0
    H = np.full((ny, nx), -2.5, dtype=np.float64)

    # Asymmetric star-ridge skeleton (NO oval disc, NO matching parallel slots!)
    spurs = [
        (-22.0,  16.0, -112.0, -28.0, 108.0, 10.0, 46.0, 26.0),  # Long WSW alpine ridge
        (-22.0,  16.0,  -44.0, -86.0, 108.0,  8.0, 38.0, 22.0),  # West cirque-framing arête
        (-22.0,  16.0,   44.0,  22.0, 108.0, 82.0, 44.0, 40.0),  # High saddle ridge
        ( 44.0,  22.0,   28.0, -74.0,  82.0,  8.0, 36.0, 20.0),  # East cirque-framing arête
        ( 44.0,  22.0,  112.0,  36.0,  82.0,  6.0, 40.0, 22.0),  # ENE spur
        (-22.0,  16.0,  -56.0,  88.0, 108.0,  8.0, 42.0, 22.0),  # NNW buttress
    ]

    # 3 UNEQUAL V-shaped branching trunk gullies + 2-3 angled tributaries each!
    gullies = [
        # Trunk 1 (West major drainage — deep & wide)
        (-54.0,  -6.0, -82.0, -74.0, 13.0, 11.5),
        (-36.0, -22.0, -64.0, -34.0,  7.5,  6.5),
        (-78.0, -22.0, -70.0, -48.0,  7.0,  5.5),
        (-48.0, -48.0, -75.0, -60.0,  6.5,  5.0),
        # Trunk 2 (Central-East steep ravine — narrow & sharp)
        ( 38.0,  -4.0,  56.0, -66.0,  9.5,  9.0),
        ( 22.0, -26.0,  46.0, -34.0,  5.5,  5.0),
        ( 64.0, -18.0,  50.0, -44.0,  6.0,  5.0),
        # Trunk 3 (Far-East broad valley)
        ( 68.0,  14.0, 102.0, -38.0, 11.0,  8.5),
        ( 84.0,   4.0,  86.0, -16.0,  6.0,  4.5),
        ( 58.0,  -8.0,  82.0, -22.0,  5.5,  4.5),
    ]

    # Distinct 34° talus fan cones at the mouth of each trunk gully + cirque outlet
    talus_fans = [
        (-82.0, -74.0, 26.0, 13.0),
        ( -6.0, -76.0, 28.0, 14.0),
        ( 56.0, -66.0, 22.0, 11.0),
        (102.0, -38.0, 22.0, 10.0),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            h = 0.0
            for ax, ay, bx, by, hs, he, ws, we in spurs:
                wx = x + 5.0 * fbm(Vector((x * 0.022, y * 0.022, 1.4)), octaves=2)
                wy = y + 5.0 * fbm(Vector((x * 0.022 + 4.1, y * 0.022, 2.8)), octaves=2)
                d, t = dist_seg(wx, wy, ax, ay, bx, by)
                w = ws + (we - ws) * t
                if d < w * 1.4:
                    crest = hs + (he - hs) * (t ** 1.18)
                    prof = max(0.0, 1.0 - d / w) ** 1.38
                    sh = crest * prof
                    if h == 0.0:
                        h = sh
                    else:
                        k = 8.0
                        h = max(h, sh) + max(0.0, k - abs(h - sh)) ** 2 / (4.0 * k)

            # Add talus fans at gully mouths BEFORE cutting upper gullies
            for fx, fy, fr, fh in talus_fans:
                df = math.hypot(x - fx, y - fy)
                if df < fr:
                    h = max(h, fh * ((1.0 - df / fr) ** 1.25))

            if h <= 0.15:
                H[j, i] = -2.4
                continue

            # OPEN AMPHITHEATER GLACIAL CIRQUE BOWL centered at (-6, -28):
            # Steep 62° concave headwall (+Y), flatter tarn floor (z≈24m), raised moraine lip at mouth (-Y)!
            cx_c, cy_c = -6.0, -28.0
            dx_c = (x - cx_c) / 28.0
            dy_c = (y - cy_c) / 26.0
            dc = math.hypot(dx_c, dy_c)
            if dc < 1.35:
                # Flat tarn bowl floor at z=24m rising sharply up a 62° headwall at dc=0.65..1.15
                bowl_z = 24.0 + 58.0 * (smoothstep(0.55, 1.18, dc) ** 1.5)
                # Open mouth toward south (dy_c < -0.5)
                mouth_open = smoothstep(-0.35, -0.95, dy_c)
                bowl_z -= 12.0 * mouth_open * (1.0 - smoothstep(0.3, 1.0, abs(dx_c)))
                # Raised arcuate moraine lip right across the cirque mouth (dc ≈ 0.92, dy_c < -0.4)!
                lip = 5.5 * math.exp(-((dc - 0.92) / 0.14) ** 2) * smoothstep(-0.2, -0.7, dy_c)
                blend = 1.0 - smoothstep(0.75, 1.32, dc)
                h = h * (1.0 - blend) + min(h, bowl_z) * blend + lip

            # Carve 3 UNEQUAL V-SHAPED branching gullies + tributaries!
            for ax, ay, bx, by, gw, gd in gullies:
                d, t = dist_seg(x + 2.5 * fbm(Vector((x * 0.05, y * 0.05, 7.1)), octaves=2),
                                y + 2.5 * fbm(Vector((x * 0.05, y * 0.05, 9.3)), octaves=2),
                                ax, ay, bx, by)
                if d < gw:
                    # Sharp V-shaped incision (1 - d/gw, NOT rounded U-slot!)
                    v_cut = gd * max(0.0, 1.0 - d / gw) * smoothstep(0.0, 0.15, t) * (1.0 - smoothstep(0.85, 1.0, t))
                    h = max(0.0, h - v_cut)

            # 3 BOLD, BROKEN 8-12m cliff-band rock ledges (discontinuous patches, NOT contour rings!)
            for bx_p, by_p, br_p, bz_p, bh_p in (
                (-56.0, -24.0, 32.0, 36.0, 10.0),
                ( 24.0, -14.0, 28.0, 48.0, 11.0),
                (-16.0,  -4.0, 30.0, 68.0, 10.0),
            ):
                dp = math.hypot(x - bx_p, y - by_p)
                if dp < br_p and abs(h - bz_p) < bh_p:
                    pm = 1.0 - smoothstep(br_p * 0.5, br_p, dp)
                    ub = (h - (bz_p - bh_p)) / (2.0 * bh_p)
                    h += (smoothstep(0.38, 0.58, ub) - ub) * bh_p * 1.15 * pm

            ridges = ridged_fbm(Vector((x * 0.03, y * 0.03, 0.8)), octaves=4)
            h = h * (0.86 + 0.22 * ridges)
            H[j, i] = -2.4 + (h + 2.4) * smoothstep(0.2, 5.5, h)

    H = run_erosion(H, cell_size_m=size_x / nx, num_droplets=28000, thermal_iters=12, talus_deg=34.0, seed=23)
    # Smooth underground feather (ZERO serrated base edge!)
    H = np.where(H < 0.0, -2.4, H)

    obj = heightmap_to_closed_mesh("SM_Highland_Mountains", H, size_x, size_y, base_z=-5.0)
    voxel_remesh_and_trim(obj, voxel_size=1.55, z_cut=-1.0, smooth_iters=1)

    def mtn_disp(co, n):
        steep = 1.0 - abs(n.z)
        upper = smoothstep(8.0, 38.0, co.z)
        crag = ridged_fbm(co * 0.08 + Vector((2.1, 5.4, 1.3)), octaves=3) - 0.45
        return n * (1.45 * crag) * (0.25 + 0.75 * steep) * upper

    displace_3d(obj, mtn_disp)
    crisp_shading(obj, sharp_deg=28.0)
    obj.data.materials.append(MAT_ROCK)
    return obj


# ============================================================
# 2. CLIFFS:
#    - EXAGGERATED 4-unit geological bed hierarchy:
#        Unit 1 (bottom 9m): clean unbroken sandstone wall
#        Unit 2 (3.5m shale): DEEP 5m recessed continuous dark shadow slot!
#        Unit 3 (8.5m caprock): clean unbroken overhanging vertical cliff wall!
#        Unit 4 (top): blocky fractured crest!
#    - True 7° dip unmistakably visible (14.7m rise across 120m!)
#    - 3 bold full-height chimneys + crisp conjugate joints cutting THROUGH beds
#    - 3 overlapping 34° talus cones fed from chimneys/scar, grading from
#      fine scree at top to large cleaved blocks at toe (ZERO holes/black spots!)
# ============================================================
def build_cliffs():
    bm = bmesh.new()
    dip_tan = math.tan(math.radians(7.0))

    def cliff_front_y(x):
        b1 = -10.0 * math.exp(-((x + 28.0) / 14.0) ** 2)
        b2 =  -9.5 * math.exp(-((x - 28.0) / 15.0) ** 2)
        rec =  5.5 * math.exp(-((x - 0.0) / 12.0) ** 2)
        return -4.0 + b1 + b2 + rec

    chimneys = [-38.0, 0.0, 42.0]
    nx, nd, nz = 110, 22, 30
    xs = [-60.0 + 120.0 * (i / nx) for i in range(nx + 1)]
    rings = []
    for x in xs:
        end_t = 1.0 - smoothstep(45.0, 59.5, abs(x))
        crest_h = (32.0 + 0.45 * x * dip_tan) * (0.20 + 0.80 * end_t)
        crest_h += 2.5 * ridged_fbm(Vector((x * 0.055, 1.0, 0.0)), octaves=3) * end_t
        fy0 = cliff_front_y(x)
        by0 = fy0 + 30.0
        # 3 BOLD full-height vertical chimneys cutting 6.5m deep right through all beds!
        chim_cut = sum(6.5 * math.exp(-((x - cx) / 2.8) ** 2) for cx in chimneys)

        ring = []
        for kz in range(nz + 1):
            fz = kz / nz
            z = -2.5 + (crest_h + 2.5) * fz
            z_bed = z - x * dip_tan  # True 7° dip: rises 14.7m left-to-right!

            # EXAGGERATED 4-UNIT HIERARCHY:
            if z_bed < 9.5:
                unit_y = -1.2                                     # Unit 1: Clean massive 9.5m sandstone wall
            elif z_bed < 13.8:
                # Unit 2: DEEP 5m RECESSED WEAK SHALE SHADOW SLOT!
                u_s = (z_bed - 9.5) / 4.3
                slot = math.sin(u_s * math.pi)
                unit_y = -1.2 + 5.4 * (slot ** 0.55)
            elif z_bed < 22.5:
                unit_y = -2.2                                     # Unit 3: Clean massive 8.7m OVERHANGING caprock!
            else:
                # Unit 4: Blocky fractured upper beds recessed slightly back
                unit_y = +1.0 + 1.2 * math.sin(z_bed * 1.3)

            # Fresh concave rockfall scar at x=+18, z=15..29
            scar_d = math.hypot((x - 18.0) / 7.5, (z - 22.0) / 7.5)
            scar_cut = 4.0 * max(0.0, 1.0 - scar_d * scar_d)

            ring.append(bm.verts.new((x, fy0 + (unit_y + chim_cut + scar_cut) * end_t, z)))

        for kd in range(1, nd + 1):
            fd = kd / nd
            ty = fy0 + (by0 - fy0) * fd
            back_drop = (crest_h + 2.5) * (smoothstep(0.42, 1.0, fd) ** 1.15)
            notch = 2.4 * (ridged_fbm(Vector((x * 0.08, ty * 0.08, 3.1)), octaves=3) - 0.35) * (1.0 - smoothstep(0.65, 1.0, fd))
            ring.append(bm.verts.new((x, ty, max(-2.5, crest_h - back_drop + notch - chim_cut * 0.4 * (1.0 - fd)))))

        ring.append(bm.verts.new((x, by0, -4.5)))
        ring.append(bm.verts.new((x, fy0 + 2.0, -4.5)))
        rings.append(ring)

    nr = len(rings[0])
    for i in range(nx):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(nr):
            kn = (k + 1) % nr
            bm.faces.new((r0[k], r1[k], r1[kn], r0[kn]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])

    # 3 OVERLAPPING 34° TALUS CONES fed directly from the 3 chimneys + rockfall scar!
    cone_srcs = [(-38.0, 13.5), (0.0, 14.5), (18.0, 11.5), (42.0, 12.5)]
    t_nx, t_ny = 96, 20
    t_v = [[None] * (t_nx + 1) for _ in range(t_ny + 1)]
    for i in range(t_nx + 1):
        x = -58.0 + 116.0 * (i / t_nx)
        end_t = 1.0 - smoothstep(46.0, 58.0, abs(x))
        fy = cliff_front_y(x)
        # Overlapping conical talus heights peaking under each chimney/scar
        peak_h = 5.5
        for cx_s, ch_s in cone_srcs:
            d_c = abs(x - cx_s)
            peak_h = max(peak_h, ch_s * max(0.0, 1.0 - (d_c / 24.0) ** 1.4))
        peak_h *= end_t
        run = peak_h / math.tan(math.radians(34.0)) + 2.5
        for j in range(t_ny + 1):
            fj = j / t_ny
            y = (fy + 5.0) - fj * (run + 5.0)
            z = -2.2 + (peak_h + 2.2) * ((1.0 - fj) ** 1.08)
            # Fine scree near top, rougher near toe
            z += 0.55 * (ridged_fbm(Vector((x * 0.16, y * 0.16, 5.2)), octaves=2) - 0.4) * fj * (1.0 - fj)
            t_v[j][i] = bm.verts.new((x, y, z))
    for j in range(t_ny):
        for i in range(t_nx):
            bm.faces.new((t_v[j][i], t_v[j][i + 1], t_v[j + 1][i + 1], t_v[j + 1][i]))
    tbr = ([t_v[0][i] for i in range(t_nx + 1)] + [t_v[j][t_nx] for j in range(1, t_ny + 1)]
           + [t_v[t_ny][i] for i in range(t_nx - 1, -1, -1)] + [t_v[j][0] for j in range(t_ny - 1, 0, -1)])
    tbb = [bm.verts.new((v.co.x, v.co.y, -4.5)) for v in tbr]
    for k in range(len(tbr)):
        kn = (k + 1) % len(tbr)
        bm.faces.new((tbr[k], tbb[k], tbb[kn], tbr[kn]))
    bm.faces.new(tbb[::-1])

    # Graded cleaved angular blocks: smaller mid-slope, BIG blocks (3-5.5m) at the talus toe, 40% buried!
    rng = random.Random(91)
    for idx_b in range(36):
        cx_s, ch_s = rng.choice(cone_srcs)
        bx = max(-52.0, min(52.0, cx_s + rng.uniform(-14.0, 14.0)))
        fy = cliff_front_y(bx)
        run = ch_s / math.tan(math.radians(34.0)) + 2.0
        # Grade size by distance down the talus cone (gravity sorting!)
        frac_down = rng.uniform(0.45, 1.05)
        dist = frac_down * run
        by = fy - dist
        tal_z = max(0.0, ch_s * max(0.0, 1.0 - frac_down) ** 1.08)
        sz_b = (1.1 + 3.8 * smoothstep(0.50, 1.0, frac_down)) * rng.uniform(0.75, 1.15)
        sx, sy, sz = sz_b * rng.uniform(0.85, 1.3), sz_b * rng.uniform(0.75, 1.2), sz_b * rng.uniform(0.55, 0.9)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sx, sy, sz, rng.uniform(0, math.tau), rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35),
                           bx, by, tal_z + sz * 0.10, idx_b * 19 + 5)
        tm = bpy.data.meshes.new("_cb")
        tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("SM_Highland_Cliffs")
    bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new("SM_Highland_Cliffs", mesh)
    bpy.context.collection.objects.link(obj)

    voxel_remesh_and_trim(obj, voxel_size=0.80, z_cut=-0.9, smooth_iters=0)

    # Crisp conjugate joints at ±70° to bedding cutting cleanly THROUGH the massive beds!
    j1 = math.radians(7.0 + 70.0)
    j2 = math.radians(7.0 - 70.0)
    c1, s1, c2, s2 = math.cos(j1), math.sin(j1), math.cos(j2), math.sin(j2)

    def cliff_disp(co, n):
        z_bed = co.z - co.x * dip_tan
        u1 = co.x * c1 + co.z * s1
        u2 = co.x * c2 + co.z * s2
        # Crisp joint cracks cutting through the massive faces (no horizontal smearing!)
        k1 = smoothstep(0.82, 0.98, abs(math.sin(u1 * 0.32 + 0.5 * fbm(co * 0.03, octaves=2))))
        k2 = smoothstep(0.84, 0.98, abs(math.sin(u2 * 0.26 + 0.5 * fbm(co * 0.03 + Vector((3, 1, 2)), octaves=2))))
        # Keep massive Units 1 & 3 clean & planar; extra blocky fracture on Unit 4 top!
        unit4_w = smoothstep(21.5, 24.0, z_bed)
        block_top = (ridged_fbm(co * 0.20 + Vector((2.2, 1.3, 4.1)), octaves=2) - 0.45) * 1.1 * unit4_w
        fine = (ridged_fbm(co * 0.24 + Vector((1.5, 4.2, 2.8)), octaves=2) - 0.46) * 0.42
        w = smoothstep(3.0, 12.0, co.z) * (0.30 + 0.70 * (1.0 - abs(n.z)))
        return n * (-1.35 * k1 - 1.0 * k2 + block_top + fine) * (0.20 + 0.80 * w)

    displace_3d(obj, cliff_disp)
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_CLIFF)
    return obj


# ============================================================
# 3. GLACIER:
#    - ZERO horizontal side-wall stripes / ribbed loaf!
#    - IRREGULAR branching & dying-out bowed transverse crevasses (varying width/depth/spacing!)
#    - TRUE FLAT, NEAR-VERTICAL 17m PLANAR CALVING FACE (sliced cleanly with 3 cleavage planes!)
#    - Asymmetric 14x7.5m dark meltwater cave arch angled clearly toward camera!
#    - SEPARATE sharp-crested lateral moraine rubble ridges + piled angular ice slabs (0.8-5m)!
# ============================================================
def build_glacier():
    nx, ny = 210, 112
    size_x, size_y = 156.0, 78.0
    H = np.full((ny, nx), -2.5, dtype=np.float64)

    def cy_fn(x):
        return 7.5 * math.sin(x * 0.035) - 2.0 * math.cos(x * 0.020)

    # Irregular crevasses: (x_pos, width, depth, y_min_frac, y_max_frac, bow_factor)
    # Varying spacing, length, depth, and curve — some die out before margins, some fork!
    crevasses = [
        (-46.0, 2.8, 12.0, -0.85,  0.65, 0.024),
        (-33.0, 1.8,  9.5, -0.45,  0.90, 0.030),
        (-25.5, 3.6, 16.5, -0.92,  0.92, 0.028),  # Major icefall chasm
        (-16.0, 2.2, 13.0, -0.80,  0.25, 0.034),  # Dies out on +Y margin
        (-12.5, 2.0, 11.5, -0.15,  0.88, 0.022),  # Forks/offsets across center!
        ( -2.0, 3.4, 15.5, -0.90,  0.85, 0.026),
        (  9.5, 2.4, 11.0, -0.75,  0.40, 0.030),
        ( 23.0, 3.0, 13.5, -0.88,  0.88, 0.022),
        ( 35.5, 2.0,  9.0, -0.35,  0.82, 0.025),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            cy = cy_fn(x)
            dy = y - cy
            half_w = 23.5 - 2.5 * smoothstep(-45.0, 15.0, x) - 2.0 * smoothstep(35.0, 54.0, x)
            half_w += 2.0 * fbm(Vector((x * 0.045, 1.3, 0.0)), octaves=2)
            lat = abs(dy) / max(half_w, 1.0)
            signed_lat = dy / max(half_w, 1.0)

            back_taper = 1.0 - smoothstep(54.0, 74.0, -x)
            # Extend glacier cleanly past x=52 so our planar Boolean slicers carve a RAZOR-FLAT 17m calving face!
            snout_mask = 1.0 - smoothstep(56.0, 59.0, x)
            side_wall = 1.0 - smoothstep(0.88, 1.00, lat)
            ice_mask = back_taper * snout_mask * side_wall

            if ice_mask > 1e-4:
                t_flow = max(0.0, min(1.0, (x + 68.0) / 122.0))
                base_h = 37.0 * (1.0 - 0.50 * (t_flow ** 0.90))
                base_h += 7.0 * (1.0 - smoothstep(-24.0, 0.0, x))
                # Flat-topped glacial table cross-section
                h = base_h * (1.0 - 0.16 * (min(1.0, lat) ** 2.6))

                for idx_c, (cx_c, cw, cd, ymin_f, ymax_f, bow) in enumerate(crevasses):
                    if signed_lat > ymin_f - 0.15 and signed_lat < ymax_f + 0.15:
                        end_fade = smoothstep(ymin_f - 0.12, ymin_f + 0.12, signed_lat) * (1.0 - smoothstep(ymax_f - 0.12, ymax_f + 0.12, signed_lat))
                        bx = x - bow * (dy * dy) + 2.0 * fbm(Vector((x * 0.04, y * 0.04, idx_c * 1.7)), octaves=2)
                        dc = abs(bx - cx_c)
                        if dc < cw * 1.25:
                            h -= cd * max(0.0, 1.0 - dc / (cw * 1.15)) * end_fade
                        elif 0.0 < (bx - cx_c) < 5.0 and -28.0 < cx_c < 14.0:
                            # Tilted angular serac block rising on downstream lip!
                            h += 4.5 * (1.0 - (bx - cx_c) / 5.0) * end_fade * (0.4 + 0.6 * ridged_fbm(Vector((y * 0.15, idx_c, 0)), octaves=2))

                ice_h = -2.4 + (max(1.0, h) + 2.4) * ice_mask
            else:
                ice_h = -2.4

            # SEPARATE sharp-crested triangular lateral moraine rubble ridges (gap/trough between ice & moraine!)
            m_lat = abs(dy) - (half_w + 4.8)
            if abs(m_lat) < 5.5 and x < 50.0:
                # Sharp triangular ridge crest (1 - |d|/w), NOT a flat plinth!
                m_tri = max(0.0, 1.0 - abs(m_lat) / 5.2) ** 1.3
                m_var = 0.55 + 0.65 * ridged_fbm(Vector((x * 0.07, y * 0.07, 8.1)), octaves=3)
                m_h = -2.4 + (6.8 * m_tri * m_var + 2.4) * back_taper * (1.0 - smoothstep(42.0, 50.0, x))
            else:
                m_h = -2.4

            H[j, i] = max(ice_h, m_h)

    obj = heightmap_to_closed_mesh("SM_Highland_Glacier", H, size_x, size_y, base_z=-4.5)

    # Slice the snout with 3 ANGULAR PLANAR CALVING CUTTERS so the 17m terminus is a CRISP FRACTURED ICE WALL!
    cy_s = cy_fn(50.0)
    slice_specs = [
        ((58.0, cy_s - 14.0, 18.0), (14.0, 32.0, 48.0), (0.0, math.radians(-8.0), math.radians(-16.0))),
        ((59.5, cy_s +  2.0, 18.0), (14.0, 26.0, 48.0), (0.0, math.radians(-6.0), math.radians(  6.0))),
        ((57.0, cy_s + 18.0, 18.0), (14.0, 28.0, 48.0), (0.0, math.radians(-9.0), math.radians( 22.0))),
    ]
    cutters = []
    for loc, scl, rot in slice_specs:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
        c = bpy.context.active_object
        c.scale = scl
        cutters.append(c)

    # Asymmetric 14m wide x 7.5m tall MELTWATER ICE CAVE ARCH with 22m depth!
    cbm = bmesh.new()
    segs = 24
    fv, bv = [], []
    cy_cave = cy_s - 2.0
    for s in range(segs):
        a = math.pi * s / (segs - 1)
        ry = 7.2 * math.cos(a)
        rz = 7.6 * (math.sin(a) ** 0.82) * (1.0 + 0.18 * math.cos(a))
        fv.append(cbm.verts.new((60.0, cy_cave + ry, rz)))
        bv.append(cbm.verts.new((28.0, cy_cave + ry * 0.70 + 3.0, rz * 0.72)))
    fv.extend([cbm.verts.new((60.0, cy_cave - 7.2, -3.5)), cbm.verts.new((60.0, cy_cave + 7.2, -3.5))])
    bv.extend([cbm.verts.new((28.0, cy_cave - 5.0 + 3.0, -3.5)), cbm.verts.new((28.0, cy_cave + 5.0 + 3.0, -3.5))])
    nf = len(fv)
    for k in range(nf):
        kn = (k + 1) % nf
        cbm.faces.new((fv[k], fv[kn], bv[kn], bv[k]))
    cbm.faces.new(fv); cbm.faces.new(bv[::-1])
    bmesh.ops.recalc_face_normals(cbm, faces=cbm.faces)
    cmesh = bpy.data.meshes.new("_cave")
    cbm.to_mesh(cmesh); cbm.free()
    cave_obj = bpy.data.objects.new("_cave", cmesh)
    bpy.context.collection.objects.link(cave_obj)
    cutters.append(cave_obj)

    for cutter in cutters:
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

    # Pile SHARP CLEAVED ICE SLABS (0.8-5.5m) right under the calving face (ZERO stray specks!)
    bm_ice = bmesh.new()
    bm_ice.from_mesh(obj.data)
    rng = random.Random(225)
    for k in range(24):
        if k < 12:
            cx = rng.uniform(51.5, 57.5)
            sz_b = rng.uniform(3.0, 5.6)
        else:
            cx = rng.uniform(56.5, 64.0)
            sz_b = rng.uniform(1.0, 2.8)
        cy = cy_s + rng.uniform(-17.0, 17.0)
        if abs(cy - cy_cave) < 6.0 and cx < 59.0:
            cy += 9.5 if cy >= cy_cave else -9.5
        sx, sy, sz = sz_b * rng.uniform(0.75, 1.3), sz_b * rng.uniform(0.65, 1.15), sz_b * rng.uniform(0.5, 0.9)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sx, sy, sz, rng.uniform(0, math.tau), rng.uniform(-0.5, 0.5), rng.uniform(-0.5, 0.5),
                           cx, cy, sz * 0.25, k * 29 + 11)
        tm = bpy.data.meshes.new("_islab")
        tbm.to_mesh(tm); tbm.free()
        bm_ice.from_mesh(tm); bpy.data.meshes.remove(tm)

    bm_ice.to_mesh(obj.data); bm_ice.free()
    voxel_remesh_and_trim(obj, voxel_size=0.92, z_cut=-1.0, smooth_iters=0)

    # Pure angular crystalline fracture displacement (ZERO horizontal stripes!)
    def glacier_disp(co, n):
        facet = ridged_fbm(co * 0.14 + Vector((3.1, 6.2, 1.4)), octaves=3) - 0.46
        fine = ridged_fbm(co * 0.30 + Vector((7.4, 1.9, 5.2)), octaves=2) - 0.46
        return n * (1.05 * facet + 0.35 * fine) * smoothstep(0.5, 3.5, co.z)

    displace_3d(obj, glacier_disp)
    crisp_shading(obj, sharp_deg=20.0)
    obj.data.materials.append(MAT_ICE)
    return obj


# ============================================================
# 4. VOLCANO:
#    - Widened 28m horseshoe breach feeding an UNBROKEN raised-levee lava
#      channel continuously from INSIDE the crater down to its bulbous toe!
#    - Smoothly blended lava flow sources (ZERO extruded-slab look!)
#    - Prominent PARASITIC SIDE CONE (46m wide, 24m tall, visible crater)
#      placed on the right silhouette (+68, -6) so it breaks the outline!
#    - Varied barranco depths (2-10m) & irregular spacing!
# ============================================================
def build_volcano():
    nx, ny = 210, 210
    size_x, size_y = 235.0, 235.0
    H = np.full((ny, nx), -2.5, dtype=np.float64)

    rim_r = 21.5
    rim_h = 74.0
    cone_r = 80.0

    # 3 lava flows — primary flow starts INSIDE the caldera (r=12m) and pours UNBROKEN out the horseshoe breach!
    flows = [
        # (start_ang, curve_amp, curve_freq, start_r, max_r, width, height)
        (-1.18,  0.12, 0.050, 12.0, 108.0, 13.0, 6.2),  # Unbroken breach-to-toe lava channel!
        (-2.20, -0.10, 0.048, 32.0,  98.0, 11.0, 5.2),  # SW flank lava lobe (blended source at r=32m)
        ( 0.35,  0.10, 0.052, 36.0,  94.0, 10.0, 4.8),  # NE flank lava lobe
    ]

    # Parasitic cone placed high/out on the right silhouette (+68, -4) with a crisp crater!
    pcx, pcy, pcr, pch = 68.0, -4.0, 26.0, 25.0

    barrancos = [
        (-0.30, 0.11, 9.5),
        (-1.72, 0.07, 4.5),
        (-2.80, 0.12, 10.0),
        ( 1.05, 0.09, 7.5),
        ( 2.15, 0.06, 3.5),
        ( 2.85, 0.10, 8.5),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            r = math.hypot(x, y)
            theta = math.atan2(y, x)
            r_scale = 1.0 + 0.06 * math.sin(2.0 * theta + 0.3) + 0.05 * math.cos(3.0 * theta - 0.7)
            r_eff = r / r_scale

            cone_mask = 1.0 - smoothstep(cone_r * 0.74, cone_r, r_eff)
            if r_eff >= rim_r:
                t = min(1.0, (r_eff - rim_r) / (cone_r - rim_r))
                h = rim_h * ((1.0 - t) ** 1.88) * cone_mask
                g_mask = smoothstep(rim_r + 2.0, rim_r + 14.0, r_eff) * (1.0 - smoothstep(cone_r * 0.72, cone_r * 0.96, r_eff))
                for ba, bw, bd in barrancos:
                    da = math.atan2(math.sin(theta - ba - 0.06 * math.sin(r_eff * 0.08)),
                                    math.cos(theta - ba - 0.06 * math.sin(r_eff * 0.08)))
                    if abs(da) < bw * 1.4:
                        h -= bd * max(0.0, 1.0 - abs(da) / (bw * 1.25)) * g_mask
            else:
                t_in = r_eff / rim_r
                crater = 42.0 + (rim_h - 42.0) * (t_in ** 2.5)
                inner = 42.0 + 13.5 * max(0.0, 1.0 - r_eff / 9.0) ** 1.4
                if r_eff < 2.8:
                    inner -= 4.5 * (1.0 - r_eff / 2.8)
                h = max(crater, inner)

            # Wide 28m HORSESHOE breach at theta = -1.18!
            rim_band = math.exp(-((r_eff - rim_r) / 7.0) ** 2)
            rim_undul = fbm(Vector((math.cos(theta) * 1.8, math.sin(theta) * 1.8, 3.3)), octaves=3) * 9.0
            d_br = math.atan2(math.sin(theta + 1.18), math.cos(theta + 1.18))
            breach = 26.0 * math.exp(-(d_br / 0.48) ** 2)
            h = max(0.0, h + (rim_undul - breach) * rim_band)

            # Prominent PARASITIC CONE with clear crater breaking the right silhouette!
            rp = math.hypot(x - pcx, y - pcy)
            if rp < pcr * 1.15:
                pt = min(1.0, rp / (pcr * 1.15))
                ph = pch * ((1.0 - pt) ** 1.30)
                if rp < 6.2:
                    ph -= 8.5 * ((1.0 - rp / 6.2) ** 1.6)
                h = max(h, ph)

            # 3 UNBROKEN RAISED-LEVEE LAVA CHANNELS smoothly blended into the slope!
            for f_ang, c_amp, c_freq, f_start, f_max, f_w, f_h in flows:
                if r > f_start and r < f_max + 6.0:
                    ta = f_ang + c_amp * math.sin((r - rim_r) * c_freq)
                    da = math.atan2(math.sin(theta - ta), math.cos(theta - ta))
                    lat_m = abs(da) * r
                    w_eff = f_w * (1.0 + 0.48 * smoothstep(f_max * 0.68, f_max, r))
                    if lat_m < w_eff * 0.78:
                        u = lat_m / (w_eff * 0.56)
                        body = 1.0 - smoothstep(0.72, 1.22, u)
                        # Crisp raised cooled levee ridges along BOTH flanks with sunken lava channel between!
                        levee = 0.68 * math.exp(-((u - 0.78) / 0.20) ** 2)
                        channel_dip = -0.22 * math.exp(-(u / 0.35) ** 2)
                        toe = 1.0 - smoothstep(f_max - 5.5, f_max + 1.5, r)
                        start = smoothstep(f_start, f_start + 12.0, r)
                        snout = 1.0 + 0.35 * smoothstep(f_max * 0.72, f_max - 3.0, r)
                        flow_h = f_h * snout * (body * 0.70 + levee + channel_dip) * toe * start
                        # Smoothly add onto slope so it blends seamlessly (ZERO detached slab!)
                        h += max(0.0, flow_h)

            H[j, i] = -2.4 + (h + 2.4) * smoothstep(0.15, 2.5, h)

    H = run_erosion(H, cell_size_m=size_x / nx, num_droplets=16000, thermal_iters=7, talus_deg=35.0, seed=111)
    H = np.where(H < 0.0, -2.4, H)

    obj = heightmap_to_closed_mesh("SM_Highland_Volcano", H, size_x, size_y, base_z=-5.0)
    voxel_remesh_and_trim(obj, voxel_size=1.45, z_cut=-1.0, smooth_iters=0)

    def volc_disp(co, n):
        crag = ridged_fbm(co * 0.11 + Vector((4.1, 2.3, 1.1)), octaves=3) - 0.45
        fine = ridged_fbm(co * 0.24 + Vector((1.2, 8.4, 3.7)), octaves=2) - 0.45
        w = smoothstep(1.5, 18.0, co.z) * (0.40 + 0.60 * (1.0 - abs(n.z)))
        return n * (1.15 * crag + 0.40 * fine) * w

    displace_3d(obj, volc_disp)
    crisp_shading(obj, sharp_deg=28.0)
    obj.data.materials.append(MAT_VOLCANO)
    return obj


# ============================================================
# 5. GEYSER:
#    - GRADED pool sizes downslope: small crowded 1.1-1.8m pools near vent
#      -> medium 2.2-3.2m mid-tier -> broad 4.0-5.4m pools at outer edge!
#    - Dead-level flat pool floors + thin (0.20m), crisp, lobed raised rims!
#    - Truly SQUAT knobby sinter cone (~1.55m total above ground, BELOW the
#      1.8m human's eye level!) with bold 0.18-0.32m cauliflower knobs!
#    - Deeply legible 0.9m wide x 0.36m deep meandering RUNOFF CHANNEL!
#    - Broken organic lobate apron edge (ZERO circular disc, ZERO stray fragments!)
# ============================================================
def build_geyser():
    nx, ny = 240, 210
    size_x, size_y = 26.0, 22.0
    H = np.full((ny, nx), -0.45, dtype=np.float64)

    vx, vy = -4.5, 2.8

    # 17 GRADED overlapping pools: BROAD (4-5.4m) at outer edge -> MEDIUM -> SMALL crowded (1.2-1.8m) near vent!
    pools = [
        # Outer broad sweeping pools (4.0-5.4m wide!)
        ( 6.2, -4.6, 3.2, 2.3, -0.35, 0.18, 0.28),
        ( 0.8, -5.8, 3.4, 2.4,  0.15, 0.22, 0.28),
        (-4.8, -4.8, 2.9, 2.1,  0.45, 0.26, 0.26),
        ( 7.0, -0.8, 2.8, 2.0, -0.50, 0.30, 0.28),
        # Mid-tier medium pools (2.2-3.2m wide)
        ( 3.2, -2.6, 2.3, 1.7, -0.20, 0.44, 0.30),
        (-0.8, -3.2, 2.4, 1.8,  0.25, 0.48, 0.30),
        (-4.6, -2.0, 2.1, 1.6,  0.55, 0.52, 0.28),
        ( 4.0,  0.8, 2.1, 1.5, -0.30, 0.58, 0.30),
        ( 0.6, -0.8, 2.2, 1.6,  0.05, 0.64, 0.32),
        (-2.6, -0.8, 1.9, 1.4,  0.35, 0.70, 0.32),
        # Upper small crowded pools right around the offset vent (1.1-1.7m wide!)
        (-6.8,  0.6, 1.3, 1.0,  0.60, 0.74, 0.28),
        ( 1.2,  1.4, 1.4, 1.1, -0.15, 0.78, 0.30),
        (-1.2,  0.8, 1.3, 1.0,  0.20, 0.84, 0.32),
        (-3.2,  0.6, 1.2, 0.9,  0.40, 0.90, 0.32),
        (-6.6,  2.6, 1.2, 0.9,  0.30, 0.88, 0.30),
        (-2.2,  2.2, 1.1, 0.85, 0.00, 0.96, 0.32),
        (-3.6,  4.4, 1.1, 0.85,-0.25, 0.92, 0.30),
    ]

    # Prominent meandering runoff channel from vent (-3.6, 2.2) all the way to outer edge (+9.8, -5.8)!
    ch_pts = [
        (-3.5,  2.1), (-1.4,  0.9), ( 0.4, -0.4), ( 2.2, -2.0),
        ( 4.4, -2.8), ( 6.8, -4.2), ( 9.8, -5.8),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Lobate irregular apron (NO smooth disc!)
            ang_a = math.atan2(y + 1.0, x - 0.4)
            lobe_a = 1.0 + 0.18 * math.sin(3.0 * ang_a + 0.4) + 0.12 * math.cos(5.0 * ang_a - 0.9)
            rad_a = math.hypot((x - 0.4) / 11.0, (y + 1.0) / 8.5) / lobe_a
            mask = 1.0 - smoothstep(0.68, 0.98, rad_a)
            if mask <= 1e-4:
                H[j, i] = -0.40
                continue

            d_vent = math.hypot(x - vx, y - vy)
            h = 0.70 * max(0.0, 1.0 - d_vent / 14.5) ** 1.4

            # Stamp 17 graded overlapping pools: DEAD-LEVEL floors + THIN crisp raised rims!
            for pcx, pcy, prx, pry, pang, fz, rh in pools:
                dx, dy = x - pcx, y - pcy
                ca, sa = math.cos(pang), math.sin(pang)
                lx = (dx * ca - dy * sa) / prx
                ly = (dx * sa + dy * ca) / pry
                pr = math.hypot(lx, ly)
                if pr < 1.32:
                    ap = math.atan2(ly, lx)
                    sc = 1.0 + 0.15 * math.sin(3.0 * ap + pcx) + 0.09 * math.cos(5.0 * ap - pcy)
                    pe = pr / sc
                    if pe < 1.15:
                        if pe < 0.87:
                            # DEAD-LEVEL recessed pool floor!
                            h = fz if h < fz + 0.25 else h
                        else:
                            # THIN (0.20-0.25m), crisp, raised rimstone dam lip!
                            rim = rh * math.exp(-((pe - 0.94) / 0.055) ** 2)
                            outer = 1.0 - smoothstep(0.96, 1.14, pe)
                            h = max(h, (fz + rim) * outer)

            # Deeply legible meandering RUNOFF CHANNEL (0.9m wide, 0.36m deep) with raised sinter banks!
            min_cd = 99.0
            for k in range(len(ch_pts) - 1):
                cd, _ = dist_seg(x, y, ch_pts[k][0], ch_pts[k][1], ch_pts[k + 1][0], ch_pts[k + 1][1])
                if cd < min_cd:
                    min_cd = cd
            if min_cd < 1.25:
                ch_cut = 0.38 * (1.0 - smoothstep(0.20, 0.65, min_cd))
                ch_bank = 0.12 * math.exp(-((min_cd - 0.78) / 0.18) ** 2)
                h = max(0.04, h - ch_cut + ch_bank)

            # Truly SQUAT knobby sinter cone (~1.55m TOTAL height above ground — BELOW 1.8m human!)
            if d_vent < 3.2:
                av = math.atan2(y - vy, x - vx)
                v_rad = 0.58 * (1.0 + 0.22 * math.sin(2.0 * av + 0.7) + 0.14 * math.cos(3.0 * av))
                dv = d_vent / (1.0 + 0.16 * math.sin(3.0 * av + 0.4) + 0.10 * math.cos(5.0 * av - 1.0))
                if dv >= v_rad:
                    tc = max(0.0, 1.0 - (dv - v_rad) / 2.2)
                    # Total height capped at ~1.55m above ground!
                    cone = 0.92 + 0.62 * (tc ** 1.15)
                    # Bold 0.18-0.32m cauliflower geyserite knobs!
                    knobs = 0.28 * (ridged_fbm(Vector((x * 2.2, y * 2.2, dv * 1.4)), octaves=3) ** 1.3) * tc
                    h = max(h, cone + knobs)
                else:
                    tin = dv / max(v_rad, 0.1)
                    h = 0.18 + 1.38 * (tin ** 2.6)

            H[j, i] = -0.40 + (max(0.0, h) + 0.40) * mask

    obj = heightmap_to_closed_mesh("SM_Highland_Geyser", H, size_x, size_y, base_z=-1.0)
    voxel_remesh_and_trim(obj, voxel_size=0.14, z_cut=-0.22, smooth_iters=0)

    def geyser_disp(co, n):
        steep = 1.0 - abs(n.z)
        crust = (ridged_fbm(co * 2.0 + Vector((2.1, 4.3, 1.7)), octaves=3) - 0.45) * 0.08
        return n * crust * (0.12 + 0.88 * steep) * smoothstep(0.10, 0.45, co.z)

    displace_3d(obj, geyser_disp)
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_GEYSER)
    return obj


def create_human_ref(name, loc):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.30, radius2=0.26, depth=1.46, matrix=Matrix.Translation((0, 0, 0.73)))
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.18, matrix=Matrix.Translation((0, 0, 1.63)))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.data.materials.append(MAT_HUMAN)
    return obj


# Raking sunlight to reveal every gully, ledge, pool rim, and crevasse
bpy.ops.object.light_add(type='SUN', location=(140.0, -160.0, 130.0))
sun = bpy.context.active_object
sun.name = "KeySun"
sun.data.energy = 4.5
sun.data.angle = math.radians(1.6)
sun.rotation_euler = (math.radians(62.0), math.radians(12.0), math.radians(44.0))

world = bpy.context.scene.world
if not world:
    world = bpy.data.worlds.new("StudioWorld")
    bpy.context.scene.world = world
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
    bg.inputs["Strength"].default_value = 0.45

bpy.ops.mesh.primitive_plane_add(size=2200.0, location=(0.0, 0.0, 0.0))
gnd = bpy.context.active_object
gnd.name = "ShowcaseGround"
gnd.data.materials.append(make_clay_mat("Clay_Ground", (0.25, 0.26, 0.28), 0.95))

bpy.ops.object.camera_add(location=(0.0, -100.0, 50.0))
cam = bpy.context.active_object
cam.name = "InspectCamera"
cam.data.clip_end = 6000.0
bpy.context.scene.camera = cam

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 16
scene.cycles.use_denoising = True

human_obj = create_human_ref("Human_180cm", (0, 0, 0))

# Each asset gets: (1) 3/4 Hero view (with 1.8m human & 15% padding) + (2) TRUE ORTHOGRAPHIC top-down view!
specs = [
    ("SM_Highland_Mountains", build_mountains, "v5_mountains",
     ( -12.0, -295.0,  78.0), (  0.0, -10.0, 36.0), 32.0, ( -6.0, -102.0, 0.0),
     (   0.0,    0.0, 360.0), 275.0),
    ("SM_Highland_Cliffs",    build_cliffs,    "v5_cliffs",
     ( -22.0, -135.0,  26.0), (  0.0,  -2.0, 16.0), 32.0, (  0.0,  -36.0, 0.0),
     (   0.0,    2.0, 200.0), 140.0),
    ("SM_Highland_Glacier",   build_glacier,   "v5_glacier",
     # Angled toward the calving face & 14x7m meltwater cave arch!
     ( 142.0,  -68.0,  34.0), ( 10.0,   0.0, 14.0), 34.0, ( 63.0,   -3.0, 0.0),
     (   0.0,    0.0, 240.0), 175.0),
    ("SM_Highland_Volcano",   build_volcano,   "v5_volcano",
     (  55.0, -270.0,  92.0), ( 14.0,  -8.0, 26.0), 32.0, ( 32.0, -114.0, 0.0),
     (  10.0,   -4.0, 350.0), 255.0),
    ("SM_Highland_Geyser",    build_geyser,    "v5_geyser",
     (  16.0,  -19.5,   7.2), (  0.4,  -0.8,  0.7), 34.0, (  6.2,   -9.6, 0.0),
     (   0.4,   -0.8,  50.0),  28.0),
]

for name, builder, stem, cloc, ctgt, lens, hloc, oloc, oscale in specs:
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

    # 1) Hero 3/4 view with 1.8m red human
    human_obj.location = hloc
    cam.data.type = 'PERSP'
    scene.render.resolution_x = 840
    scene.render.resolution_y = 520
    cam.location = cloc
    cam.rotation_euler = (Vector(ctgt) - Vector(cloc)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}_hero.png")
    bpy.ops.render.render(write_still=True)

    # 2) TRUE ORTHOGRAPHIC top-down view (zero perspective clipping!)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = oscale
    scene.render.resolution_x = 420
    scene.render.resolution_y = 280
    cam.location = oloc
    cam.rotation_euler = (0.0, 0.0, 0.0)
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}_top.png")
    bpy.ops.render.render(write_still=True)

    mesh_data = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(mesh_data)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
