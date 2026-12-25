import bpy
import bmesh
import math
import os
import random
import numpy as np
from mathutils import Vector, Matrix, noise

OUT_DIR = "/home/oumar/Sapien/Prehistoric/ArtSource/Temperate"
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


MAT_VALLEY  = make_clay_mat("Clay_Valley",  (0.52, 0.54, 0.50), 0.85)
MAT_FOREST  = make_clay_mat("Clay_Forest",  (0.46, 0.53, 0.45), 0.82)
MAT_FERTILE = make_clay_mat("Clay_Fertile", (0.55, 0.53, 0.47), 0.86)
MAT_RIVER   = make_clay_mat("Clay_River",   (0.49, 0.52, 0.54), 0.78)
MAT_LAKE    = make_clay_mat("Clay_Lake",    (0.48, 0.53, 0.56), 0.75)
MAT_FALLS   = make_clay_mat("Clay_Falls",   (0.47, 0.47, 0.49), 0.84)
MAT_CAVE    = make_clay_mat("Clay_Cave",    (0.53, 0.51, 0.47), 0.87)
MAT_HUMAN   = make_clay_mat("Human_Scale",  (0.98, 0.08, 0.06), 0.35)


def fbm(p, octaves=4, lacunarity=2.05, gain=0.5):
    amp, freq, total, norm = 0.5, 1.0, 0.0, 0.0
    for _ in range(octaves):
        total += amp * noise.noise(p * freq)
        norm += amp
        freq *= lacunarity
        amp *= gain
    return total / max(norm, 1e-6)


def ridged_fbm(p, octaves=4, lacunarity=2.12, gain=0.52):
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


def quintic_feather(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def dist_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-9:
        return math.hypot(px - ax, py - ay), 0.0
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy)), t


def dist_polyline(px, py, pts):
    best_d, best_t = 1e9, 0.0
    for k in range(len(pts) - 1):
        d, t = dist_seg(px, py, pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1])
        if d < best_d:
            best_d = d
            best_t = (k + t) / max(1, len(pts) - 1)
    return best_d, best_t


def run_erosion(H, cell_size_m, num_droplets=16000, thermal_iters=8, talus_deg=32.0, seed=42):
    ny, nx = H.shape
    H = H.astype(np.float64).copy()
    rng = np.random.default_rng(seed)
    batch = 2000
    for _ in range(max(1, num_droplets // batch)):
        px = rng.uniform(3.0, nx - 4.0, size=batch)
        py = rng.uniform(3.0, ny - 4.0, size=batch)
        dx = np.zeros(batch); dy = np.zeros(batch)
        vel = np.ones(batch); water = np.ones(batch); sed = np.zeros(batch)
        alive = np.ones(batch, dtype=bool)
        for _step in range(36):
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
            inb = (nxp >= 3.0) & (nxp < nx - 4.0) & (nyp >= 3.0) & (nyp < ny - 4.0)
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
            cap = np.maximum(-dh, 0.01) * vel[ki] * water[ki] * 3.5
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


def smooth_outer_feather(H, size_x, size_y, margin_frac=0.16):
    """Feathers outer 16-20% to ZERO slope cleanly so there is NEVER a comb-like skirt!"""
    ny, nx = H.shape
    ys = np.linspace(-1.0, 1.0, ny)[:, None]
    xs = np.linspace(-1.0, 1.0, nx)[None, :]
    # Elongated rectangular-organic feather (breaks circular island look!)
    d_edge = np.maximum(np.abs(xs), np.abs(ys))
    t = np.clip((d_edge - (1.0 - margin_frac)) / margin_frac, 0.0, 1.0)
    w = 1.0 - t * t * t * (t * (t * 6.0 - 15.0) + 10.0)
    return H * w


def heightmap_to_mesh(name, H, size_x, size_y):
    """Clean single-surface high-res terrain mesh with zero bottom-trim holes or loose shells!"""
    ny, nx = H.shape
    bm = bmesh.new()
    verts = [[bm.verts.new(((i / (nx - 1) - 0.5) * size_x, (j / (ny - 1) - 0.5) * size_y, float(H[j, i])))
              for i in range(nx)] for j in range(ny)]
    for j in range(ny - 1):
        for i in range(nx - 1):
            bm.faces.new((verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def heightmap_to_closed_mesh(name, H, size_x, size_y, base_z=-4.5):
    ny, nx = H.shape
    bm = bmesh.new()
    top = [[bm.verts.new(((i / (nx - 1) - 0.5) * size_x, (j / (ny - 1) - 0.5) * size_y, float(H[j, i])))
            for i in range(nx)] for j in range(ny)]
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
    bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def voxel_remesh_and_trim(obj, voxel_size, z_cut=-0.9, smooth_iters=0):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    dx, dy, dz = obj.dimensions
    vol = max(1.0, dx * dy * dz)
    safe_voxel = max(voxel_size, (vol / 5_000_000.0) ** (1.0 / 3.0))
    print(f"  Remeshing {obj.name}: dims=({dx:.1f},{dy:.1f},{dz:.1f}), voxel={safe_voxel:.3f}", flush=True)
    rem = obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    rem.mode = 'VOXEL'; rem.voxel_size = safe_voxel; rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)
    if smooth_iters > 0:
        sm = obj.modifiers.new(name="Smooth", type='SMOOTH')
        sm.factor = 0.25; sm.iterations = smooth_iters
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
    bm.to_mesh(obj.data); bm.free()


def displace_3d(obj, fn):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    new_cos = [v.co + fn(v.co, v.normal) if v.co.z > 0.1 else v.co.copy() for v in bm.verts]
    for v, co in zip(bm.verts, new_cos):
        v.co = co
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()


def crisp_shading(obj, sharp_deg=30.0):
    mesh = obj.data
    for p in mesh.polygons:
        p.use_smooth = True
    bm = bmesh.new()
    bm.from_mesh(mesh)
    th = math.radians(sharp_deg)
    sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > th]
    if sharp:
        bmesh.ops.split_edges(bm, edges=sharp)
    bm.to_mesh(mesh); bm.free()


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


def add_tube(bm, pts, radii, segs=8):
    rings = []
    for k, (pt, rad) in enumerate(zip(pts, radii)):
        tang = (pts[1] - pts[0]).normalized() if k == 0 else ((pts[-1] - pts[-2]).normalized() if k == len(pts) - 1 else (pts[k + 1] - pts[k - 1]).normalized())
        up = Vector((0, 0, 1)) if abs(tang.z) < 0.92 else Vector((1, 0, 0))
        u = tang.cross(up).normalized()
        v = tang.cross(u).normalized()
        rings.append([bm.verts.new(pt + (u * math.cos(math.tau * s / segs) + v * math.sin(math.tau * s / segs)) * rad) for s in range(segs)])
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])


def add_foliage_tuft(bm, center, rx, ry, rz, seed_v):
    tbm = bmesh.new()
    bmesh.ops.create_icosphere(tbm, subdivisions=2, radius=1.0)
    rng = random.Random(seed_v)
    off = Vector((rng.uniform(0, 30), rng.uniform(0, 30), rng.uniform(0, 30)))
    for v in tbm.verts:
        n = ridged_fbm(v.co * 1.6 + off, octaves=3) - 0.35
        r_m = 0.88 + 0.42 * n
        z_s = v.co.z * (0.58 if v.co.z < 0 else 1.05)
        v.co = center + Vector((v.co.x * rx * r_m, v.co.y * ry * r_m, z_s * rz * r_m))
    tm = bpy.data.meshes.new("_ft"); tbm.to_mesh(tm); tbm.free()
    bm.from_mesh(tm); bpy.data.meshes.remove(tm)


# ============================================================
# 1. VALLEYS (240m x 220m continuous asymmetric ridgelines + 3 terraces + 4 branching draws w/ fans)
# ============================================================
def build_valleys():
    nx, ny = 220, 200
    size_x, size_y = 240.0, 220.0
    H = np.zeros((ny, nx), dtype=np.float64)

    def v_cx(y):
        return 20.0 * math.sin(y * 0.026 + 0.3) - 8.0 * math.cos(y * 0.015)

    # 4 branching tributary draws + debris fans at their mouths!
    draws = [
        ((-98.0,  58.0), (-26.0,  22.0), 15.0, 14.0, (-22.0,  20.0, 22.0, 6.2)),
        (( 96.0,  42.0), ( 28.0,  10.0), 14.0, 12.0, ( 24.0,   8.0, 20.0, 5.5)),
        ((-94.0, -14.0), (-18.0, -34.0), 13.0, 11.0, (-15.0, -36.0, 19.0, 5.2)),
        (( 92.0, -28.0), ( 22.0, -52.0), 13.0, 10.5, ( 18.0, -54.0, 18.0, 4.8)),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        cx = v_cx(y)
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Continuous asymmetric ridgelines running almost full length of Y!
            # Left ridge: 3 uneven summits (54m, 44m, 48m) with saddles; Right ridge: lower (38m, 34m, 41m)
            if x < cx:
                ridge_x = cx - 74.0 + 10.0 * math.sin(y * 0.038)
                summits = (54.0 * math.exp(-((y - 52.0) / 36.0) ** 2)
                           + 46.0 * math.exp(-((y + 4.0) / 32.0) ** 2)
                           + 49.0 * math.exp(-((y + 62.0) / 34.0) ** 2))
                crest_h = max(28.0, summits)
            else:
                ridge_x = cx + 70.0 - 9.0 * math.cos(y * 0.034)
                summits = (39.0 * math.exp(-((y - 44.0) / 34.0) ** 2)
                           + 34.0 * math.exp(-((y + 12.0) / 30.0) ** 2)
                           + 42.0 * math.exp(-((y + 66.0) / 34.0) ** 2))
                crest_h = max(22.0, summits)

            d_floor = abs(x - cx)
            d_ridge = abs(x - ridge_x)
            # Profile rises from flat valley floor (d_floor < 18m) up to ridge crest, then slopes down outer back!
            if d_floor < abs(ridge_x - cx):
                u = max(0.0, (d_floor - 16.0) / max(1.0, abs(ridge_x - cx) - 16.0))
                # 2 unmistakable continuous alluvial terraces stepping up the valley walls!
                t_wall = crest_h * (smoothstep(0.0, 1.0, u) ** 1.12)
                bench1 = -4.2 * math.exp(-((u - 0.22) / 0.055) ** 2) * smoothstep(0.06, 0.16, u)
                bench2 = -3.8 * math.exp(-((u - 0.48) / 0.055) ** 2) * smoothstep(0.32, 0.42, u)
                h = 2.2 + t_wall + bench1 + bench2
            else:
                # Smooth outer backslope dropping to zero
                u_out = d_ridge / 44.0
                h = 2.2 + crest_h * (1.0 - smoothstep(0.0, 1.0, u_out))

            # Gentle longitudinal slope (+Y -> -Y)
            h += 3.8 * smoothstep(-95.0, 95.0, y) * (1.0 - smoothstep(12.0, 50.0, d_floor))

            # Add debris fans at tributary mouths, then carve tributary draws!
            for (ax, ay), (bx, by), gw, gd, (fx, fy, fr, fh) in draws:
                df = math.hypot(x - fx, y - fy)
                if df < fr:
                    h = max(h, 2.2 + fh * ((1.0 - df / fr) ** 1.2))
                d, t = dist_seg(x, y, ax, ay, bx, by)
                if d < gw:
                    h -= gd * max(0.0, 1.0 - d / gw) * smoothstep(0.0, 0.15, t) * (1.0 - smoothstep(0.84, 1.0, t))

            # Incised central meandering valley stream
            st_x = cx + 5.5 * math.sin(y * 0.065)
            d_st = abs(x - st_x)
            if d_st < 5.5:
                h -= 1.8 * (1.0 - smoothstep(1.2, 5.2, d_st))

            rel = ridged_fbm(Vector((x * 0.024, y * 0.024, 1.4)), octaves=4)
            h = max(0.0, h * (0.87 + 0.20 * rel))
            H[j, i] = h

    H = run_erosion(H, cell_size_m=size_x / nx, num_droplets=18000, thermal_iters=9, talus_deg=32.0, seed=111)
    H = smooth_outer_feather(H, size_x, size_y, margin_frac=0.16)
    obj = heightmap_to_mesh("SM_Temperate_Valleys", H, size_x, size_y)
    crisp_shading(obj, sharp_deg=34.0)
    obj.data.materials.append(MAT_VALLEY)
    return obj


# ============================================================
# 2. FOREST (58m x 52m clearing grove: 3 distinct species, SEPARATE sky-gapped clumps, saplings, shrubs, stumps, logs!)
# ============================================================
def build_forest():
    nx, ny = 120, 110
    size_x, size_y = 58.0, 52.0
    H = np.zeros((ny, nx), dtype=np.float64)
    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            h = 1.4 + 1.1 * fbm(Vector((x * 0.065, y * 0.065, 2.2)), octaves=3)
            # Gentle sunken clearing in the center-front (x=0, y=-5) where the human stands!
            dc = math.hypot(x / 10.5, (y + 5.0) / 9.5)
            h -= 0.7 * (1.0 - smoothstep(0.4, 1.1, dc))
            H[j, i] = max(0.0, h)
    H = smooth_outer_feather(H, size_x, size_y, margin_frac=0.18)
    obj = heightmap_to_mesh("SM_Temperate_Forest", H, size_x, size_y)
    bm = bmesh.new()
    bm.from_mesh(obj.data)

    def gz(x, y):
        ix = max(0, min(nx - 1, int((x / size_x + 0.5) * (nx - 1))))
        iy = max(0, min(ny - 1, int((y / size_y + 0.5) * (ny - 1))))
        return float(H[iy, ix])

    # Species 1: 5 Gnarled Temperate Oaks clustered around the clearing — wide forked boughs + SEPARATE sky-gapped foliage tufts!
    oaks = [(-12.5, 4.5, 21.0, 0.78, 11), (12.0, 6.0, 19.5, 0.72, 22), (-16.0, -7.5, 16.5, 0.62, 33),
            (14.5, -6.0, 17.5, 0.65, 44), (-2.0, 13.5, 23.0, 0.85, 55)]
    for tx, ty, th, tr, sd in oaks:
        rng = random.Random(sd)
        z0 = gz(tx, ty)
        lx, ly = rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5)
        th_tr = th * 0.42
        pts = [Vector((tx, ty, z0 - 0.5)),
               Vector((tx + lx * 0.3, ty + ly * 0.3, z0 + th_tr * 0.38)),
               Vector((tx + lx * 0.75, ty + ly * 0.75, z0 + th_tr * 0.72)),
               Vector((tx + lx, ty + ly, z0 + th_tr))]
        add_tube(bm, pts, [tr * 1.55, tr * 0.90, tr * 0.72, tr * 0.52], segs=9)
        for rb in range(5):
            ra = rb * (math.tau / 5.0) + rng.uniform(-0.25, 0.25)
            add_tube(bm, [Vector((tx + math.cos(ra) * tr * 0.35, ty + math.sin(ra) * tr * 0.35, z0 + 1.4)),
                          Vector((tx + math.cos(ra) * tr * 1.7, ty + math.sin(ra) * tr * 1.7, z0 + 0.35)),
                          Vector((tx + math.cos(ra) * tr * 3.0, ty + math.sin(ra) * tr * 3.0, z0 - 0.4))],
                     [tr * 0.40, tr * 0.25, tr * 0.10], segs=6)
        top_p = pts[-1]
        for kb in range(5):
            ba = kb * (math.tau / 5.0) + rng.uniform(-0.3, 0.3)
            blen = th * rng.uniform(0.32, 0.44)
            b_mid = top_p + Vector((math.cos(ba) * blen * 0.45, math.sin(ba) * blen * 0.45, blen * 0.38))
            b_end = top_p + Vector((math.cos(ba) * blen * 0.92, math.sin(ba) * blen * 0.92, blen * rng.uniform(0.58, 0.86)))
            add_tube(bm, [top_p - Vector((0, 0, 0.6)), b_mid, b_end], [tr * 0.38, tr * 0.23, tr * 0.11], segs=6)
            # Forked sub-branch with its OWN separate foliage tuft -> clear sky gaps!
            sub_a = ba + rng.choice([-0.55, 0.55])
            sub_end = b_mid + Vector((math.cos(sub_a) * blen * 0.42, math.sin(sub_a) * blen * 0.42, blen * 0.42))
            add_tube(bm, [b_mid, sub_end], [tr * 0.20, tr * 0.09], segs=5)
            cr = th * rng.uniform(0.11, 0.15)  # Smaller distinct clumps = sky gaps!
            add_foliage_tuft(bm, b_end + Vector((0, 0, cr * 0.3)), cr * 1.3, cr * 1.15, cr * 0.78, sd * 100 + kb)
            add_foliage_tuft(bm, sub_end + Vector((0, 0, cr * 0.25)), cr * 0.95, cr * 0.9, cr * 0.65, sd * 100 + kb + 50)
        # Crown top tuft
        add_foliage_tuft(bm, top_p + Vector((0, 0, th * 0.42)), th * 0.16, th * 0.15, th * 0.12, sd * 100 + 99)

    # Species 2: 3 Tall Spire Conifers (spruce/pine with distinct separated whorl branches!)
    for tx, ty, th, tr, sd in ((-19.5, 11.5, 25.0, 0.54, 201), (18.5, 12.0, 23.0, 0.50, 202), (5.5, 16.5, 26.5, 0.56, 203)):
        z0 = gz(tx, ty)
        add_tube(bm, [Vector((tx, ty, z0 - 0.5)), Vector((tx, ty, z0 + th * 0.5)), Vector((tx, ty, z0 + th * 0.94))],
                 [tr * 1.25, tr * 0.60, tr * 0.10], segs=8)
        for tier in range(8):
            ft = tier / 7.0
            tz = z0 + th * (0.22 + 0.72 * ft)
            rad = th * 0.20 * (1.0 - 0.80 * ft)
            for wb in range(4):
                wa = wb * (math.pi * 0.5) + tier * 0.7
                add_foliage_tuft(bm, Vector((tx + math.cos(wa) * rad * 0.55, ty + math.sin(wa) * rad * 0.55, tz)),
                                 rad * 0.62, rad * 0.55, rad * 0.34, sd * 100 + tier * 7 + wb)

    # Species 3: 4 Slender Saplings (5-9m) + 12 Understory Shrubs + 2 Fallen Logs + 3 Stumps!
    rng_u = random.Random(404)
    for sx, sy, sh, sd in ((-7.5, -10.5, 7.5, 301), (8.0, -11.0, 8.2, 302), (-10.0, 12.0, 6.8, 303), (10.5, 0.5, 6.2, 304)):
        z0 = gz(sx, sy)
        add_tube(bm, [Vector((sx, sy, z0 - 0.3)), Vector((sx + 0.4, sy - 0.3, z0 + sh * 0.55)), Vector((sx + 0.8, sy - 0.5, z0 + sh * 0.85))],
                 [0.20, 0.13, 0.06], segs=6)
        add_foliage_tuft(bm, Vector((sx + 0.8, sy - 0.5, z0 + sh * 0.88)), 1.5, 1.4, 1.1, sd)
    for k in range(14):
        bx = rng_u.uniform(-18, 18); by = rng_u.uniform(-13, 14)
        if math.hypot(bx, by + 5.0) < 5.5:
            continue
        add_foliage_tuft(bm, Vector((bx, by, gz(bx, by) + 0.6)), rng_u.uniform(0.9, 1.8), rng_u.uniform(0.9, 1.7), rng_u.uniform(0.65, 1.2), 500 + k)
    # 2 Fallen logs & 3 Mossy stumps around the clearing
    for lp, lr in (
        ([Vector((-6.5, -4.5, gz(-6.5, -4.5) + 0.35)), Vector((-2.5, -3.2, gz(-2.5, -3.2) + 0.38)), Vector((1.2, -3.8, gz(1.2, -3.8) + 0.25))], [0.46, 0.38, 0.26]),
        ([Vector((5.5, -7.5, gz(5.5, -7.5) + 0.30)), Vector((9.5, -9.2, gz(9.5, -9.2) + 0.26))], [0.38, 0.28]),
    ):
        add_tube(bm, lp, lr, segs=7)
    for stx, sty, strad in ((-4.8, -8.2, 0.55), (5.2, -3.0, 0.48), (-8.5, 1.0, 0.52)):
        z0 = gz(stx, sty)
        add_tube(bm, [Vector((stx, sty, z0 - 0.3)), Vector((stx, sty, z0 + 0.95))], [strad * 1.25, strad * 0.9], segs=8)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=34.0)
    obj.data.materials.append(MAT_FOREST)
    return obj


# ============================================================
# 3. FERTILE LAND (105m x 88m TRUE 0-3 deg floodplain + 2 crisp 2.8-3.6m terraces + deep meandering stream + oxbow!)
# ============================================================
def build_fertile_land():
    nx, ny = 210, 180
    size_x, size_y = 105.0, 88.0
    H = np.zeros((ny, nx), dtype=np.float64)

    # Main meandering stream across the flat lower floodplain (hero-visible!)
    rill = [(-44.0, -8.0), (-26.0, -14.0), (-10.0, -6.0), (6.0, -16.0), (24.0, -10.0), (44.0, -20.0)]
    # Abandoned oxbow loop curving north of the middle bend!
    oxbow = [(-12.0, -6.5), (-8.0, 4.5), (2.0, 7.0), (9.0, -1.5), (6.5, -14.0)]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Flat 0-3 deg floodplain in front (y < 4), stepping up cleanly to 2 crisp alluvial terraces (risers 3.0m & 3.4m)!
            line1 = 4.0 + 7.5 * math.sin(x * 0.055 + 0.4)
            line2 = 22.0 + 6.5 * math.cos(x * 0.050 - 0.6)
            h = 1.6 + 0.018 * (y + 40.0)  # Gentle 1-degree natural floodplain slope
            h += 3.1 * smoothstep(line1 - 3.5, line1 + 3.5, y)  # Crisp Terrace 1 riser!
            h += 3.5 * smoothstep(line2 - 3.8, line2 + 3.8, y)  # Crisp Terrace 2 riser!
            # Subtle natural loam undulations (kept gentle so floodplain stays 0-3 deg!)
            h += 0.35 * fbm(Vector((x * 0.055, y * 0.055, 3.1)), octaves=3)

            # Deeply readable meandering stream with raised natural levees!
            dr, _ = dist_polyline(x, y, rill)
            if dr < 6.8:
                h -= 1.45 * (1.0 - smoothstep(1.6, 4.4, dr))
                h += 0.42 * math.exp(-((dr - 5.0) / 0.95) ** 2)

            # Abandoned oxbow scar (shallower, smooth curved channel!)
            do, _ = dist_polyline(x, y, oxbow)
            if do < 4.8:
                h -= 0.85 * (1.0 - smoothstep(1.2, 3.4, do))

            H[j, i] = max(0.0, h)

    H = run_erosion(H, cell_size_m=size_x / nx, num_droplets=7000, thermal_iters=5, talus_deg=28.0, seed=212)
    H = smooth_outer_feather(H, size_x, size_y, margin_frac=0.16)
    obj = heightmap_to_mesh("SM_Temperate_FertileLand", H, size_x, size_y)
    crisp_shading(obj, sharp_deg=34.0)
    obj.data.materials.append(MAT_FERTILE)
    return obj


# ============================================================
# 4. RIVER (130m x 96m UNBROKEN edge-to-edge 15m wide x 3.5m deep meander, steep cut banks, gentle point bars, ZERO floating pieces!)
# ============================================================
def build_river():
    nx, ny = 220, 165
    size_x, size_y = 130.0, 96.0
    H = np.zeros((ny, nx), dtype=np.float64)

    def r_cy(x):
        return 19.0 * math.sin(x * 0.054)

    def r_curv(x):
        return -19.0 * (0.054 ** 2) * math.sin(x * 0.054)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            cy = r_cy(x)
            dy = y - cy
            d_lat = abs(dy)
            curv = r_curv(x)
            is_outer = -1.0 if (dy * curv < 0) else 1.0
            bend = min(1.0, abs(curv) / 0.048)

            half_w = 7.8 + 1.4 * math.sin(x * 0.08)  # ~15.6m total channel width!
            # Outer cut bank: steep 2.6m horizontal run -> 4.2m height (~58 deg!)
            # Inner point bar: gentle 13m sloping gravel bar -> 3.0m height (~12 deg!)
            bank_w = (2.6 if is_outer < 0 else 13.0) * bend + 6.5 * (1.0 - bend)
            bank_h = (4.6 if is_outer < 0 else 3.2) * bend + 3.8 * (1.0 - bend)

            if d_lat < half_w:
                shift = -0.38 * half_w * bend * (1.0 if curv > 0 else -1.0)
                ub = min(1.0, abs(dy - shift) / (half_w * 1.15))
                h = 0.20 + 0.95 * (ub ** 2.0)  # Deep 3.5m incised riverbed!
            else:
                ub = (d_lat - half_w) / max(bank_w, 1.0)
                h = 1.15 + (bank_h - 1.15) * smoothstep(0.0, 1.0, ub)
                # Gentle floodplain backslope feathering smoothly down to outer edges (no plateau!)
                h += 0.55 * fbm(Vector((x * 0.06, y * 0.06, 4.1)), octaves=3) * smoothstep(0.2, 1.0, ub)

            # Feather Y edges smoothly while keeping X channel open edge-to-edge!
            fy = 1.0 - quintic_feather(0.76, 1.0, abs(y) / (size_y * 0.5))
            fx = 1.0 - 0.35 * quintic_feather(0.84, 1.0, abs(x) / (size_x * 0.5))
            H[j, i] = max(0.0, h * fy * fx)

    H = run_erosion(H, cell_size_m=size_x / nx, num_droplets=9000, thermal_iters=5, talus_deg=38.0, seed=313)
    obj = heightmap_to_mesh("SM_Temperate_River", H, size_x, size_y)

    # Embedded river boulders firmly seated along point bars & outer bends (zero floating!)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    rng = random.Random(414)
    for k in range(22):
        bx = rng.uniform(-48.0, 48.0)
        side = rng.choice([-1.0, 1.0])
        by = r_cy(bx) + side * rng.uniform(5.8, 9.2)
        ix = max(0, min(nx - 1, int((bx / size_x + 0.5) * (nx - 1))))
        iy = max(0, min(ny - 1, int((by / size_y + 0.5) * (ny - 1))))
        bz = float(H[iy, ix])
        sz_b = rng.uniform(0.9, 2.2)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz_b * 1.2, sz_b, sz_b * 0.6, rng.uniform(0, math.tau),
                           rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), bx, by, bz + sz_b * 0.08, k * 19 + 7)
        tm = bpy.data.meshes.new("_rb"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=30.0)
    obj.data.materials.append(MAT_RIVER)
    return obj


# ============================================================
# 5. LAKES / PONDS (115m x 96m NO crater rim! Natural sunken basin, coves, peninsula, ONE steeper north bluff, inlet + pond link + outlet!)
# ============================================================
def build_lakes_ponds():
    nx, ny = 210, 175
    size_x, size_y = 115.0, 96.0
    H = np.zeros((ny, nx), dtype=np.float64)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Natural gently sloping terrain: low flat south shore (3.2m) rising to ONE steeper north bluff (9.5m)!
            ground = 3.4 + 5.8 * smoothstep(-10.0, 34.0, y) * (1.0 - smoothstep(28.0, 54.0, abs(x)))
            ground += 1.2 * fbm(Vector((x * 0.045, y * 0.045, 2.1)), octaves=3)

            # Irregular multi-lobed main lake basin at (-12, -2) with sheltered coves!
            al = math.atan2(y + 2.0, x + 12.0)
            lobe = 1.0 + 0.26 * math.sin(2 * al + 0.5) + 0.16 * math.cos(3 * al - 1.0) + 0.10 * math.sin(5 * al)
            dl = math.hypot((x + 12.0) / 25.0, (y + 2.0) / 19.0) / lobe

            # Connected higher pond at (+27, +6)
            ap = math.atan2(y - 6.0, x - 27.0)
            dp = math.hypot((x - 27.0) / 13.0, (y - 6.0) / 10.0) / (1.0 + 0.18 * math.sin(3 * ap + 0.4))

            # Clear sloping connecting channel (pond -> lake), plus inlet (+48,+18 -> pond) and outlet (lake -> -52,-22)!
            d_link, t_link = dist_seg(x, y, 20.0, 4.0, 6.0, -1.0)
            d_in, t_in     = dist_seg(x, y, 52.0, 20.0, 34.0, 10.0)
            d_out, t_out   = dist_seg(x, y, -28.0, -14.0, -54.0, -28.0)

            h = ground
            if dl < 1.28:
                # Shallow littoral shelf (1.6m) -> deep basin (0.2m), zero raised crater rim!
                lz = 0.20 + 1.45 * smoothstep(0.45, 0.72, dl) + (ground - 1.65) * smoothstep(0.84, 1.25, dl)
                h = min(h, lz)
            if dp < 1.28:
                pz = 1.35 + 1.15 * smoothstep(0.48, 0.75, dp) + (ground - 2.50) * smoothstep(0.86, 1.25, dp)
                h = min(h, pz)
            if d_link < 4.5:
                cz = (2.1 - 0.6 * t_link) + (ground - 1.8) * smoothstep(1.5, 4.3, d_link)
                h = min(h, cz)
            if d_in < 4.0:
                iz = (2.8 - 0.6 * t_in) + (ground - 2.4) * smoothstep(1.3, 3.8, d_in)
                h = min(h, iz)
            if d_out < 4.8:
                oz = (1.4 - 0.5 * t_out) + (ground - 1.2) * smoothstep(1.6, 4.5, d_out)
                h = min(h, oz)

            # Rocky peninsula jutting into the lake from north-center (-2, +11)
            dpen = math.hypot((x + 2.0) / 7.5, (y - 10.5) / 6.5)
            if dpen < 1.15:
                h = max(h, 4.6 * (1.0 - smoothstep(0.35, 1.12, dpen)))

            H[j, i] = max(0.0, h)

    H = run_erosion(H, cell_size_m=size_x / nx, num_droplets=7000, thermal_iters=5, talus_deg=31.0, seed=515)
    H = smooth_outer_feather(H, size_x, size_y, margin_frac=0.16)
    obj = heightmap_to_mesh("SM_Temperate_LakePond", H, size_x, size_y)
    crisp_shading(obj, sharp_deg=32.0)
    obj.data.materials.append(MAT_LAKE)
    return obj


# ============================================================
# 6. WATERFALL (88m x 76m: 1 dominant cliff-lip notch + feeder channel, 3 horizontal undercut ledges, 18m plunge pool + boulders + outflow!)
# ============================================================
def build_waterfall():
    nx, ny = 195, 175
    size_x, size_y = 88.0, 76.0
    H = np.zeros((ny, nx), dtype=np.float64)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # 3 crisp HORIZONTAL sedimentary rock tiers (8m, 18m, 29m) curving in a horseshoe around the 18m plunge pool!
            d_pool = math.hypot(x / 11.0, (y + 10.0) / 10.0)
            wy = y + 7.0 * math.exp(-(x / 15.0) ** 2)
            t1 = 8.5 * smoothstep(-6.0, -1.5, wy)
            t2 = 10.0 * smoothstep(2.5, 6.5, wy)
            t3 = 11.0 * smoothstep(10.5, 14.5, wy)
            flank = 22.0 * smoothstep(12.0, 22.0, abs(x)) * smoothstep(-22.0, 8.0, y) * (1.0 - smoothstep(28.0, 40.0, abs(x)))
            h = max(2.2 + t1 + t2 + t3, 2.2 + flank)

            # ONE dominant deep notch + upper feeder river channel feeding directly into the lip!
            if y > 4.0:
                ch_x = 1.8 * math.sin(y * 0.10)
                dc = abs(x - ch_x)
                if dc < 7.5:
                    h -= 7.2 * (1.0 - smoothstep(2.2, 6.8, dc))

            # Clean 18m wide circular PLUNGE POOL bowl at (0, -10)
            if d_pool < 1.25:
                h = min(h, 0.35 + 2.0 * smoothstep(0.62, 1.15, d_pool))

            # Clear outflow stream exiting south (-Y)
            if y < -16.0:
                do = abs(x - 2.5 * math.sin((y + 16.0) * 0.12))
                if do < 6.8:
                    h = min(h, 0.65 + 1.8 * smoothstep(2.2, 6.2, do))

            # Crisp HORIZONTAL bedding breaks (ZERO vertical wax fluting!)
            bed = 0.85 * math.sin(h * 1.15) * smoothstep(3.0, 10.0, h)
            h += bed + 1.1 * (ridged_fbm(Vector((x * 0.06, y * 0.06, 2.3)), octaves=2) - 0.45) * smoothstep(4.0, 16.0, h)
            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, size_x, size_y, margin_frac=0.14)
    obj = heightmap_to_closed_mesh("SM_Temperate_Waterfall", H, size_x, size_y, base_z=-3.5)

    # Undercut recessed grotto under the middle & lower waterfall ledges
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 1.5, 5.2))
    gro = bpy.context.active_object; gro.scale = (16.0, 10.0, 6.5)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bmod = obj.modifiers.new(name="Undercut", type='BOOLEAN')
    bmod.operation = 'DIFFERENCE'; bmod.object = gro; bmod.solver = 'FLOAT'
    try:
        bpy.ops.object.modifier_apply(modifier=bmod.name)
    except Exception:
        obj.modifiers.remove(bmod)
    bpy.data.objects.remove(gro, do_unlink=True)

    # Angular splash boulders ringing the plunge pool + clean stepped falling water sheet!
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    rng = random.Random(626)
    for k in range(20):
        ang_b = rng.uniform(-math.pi * 0.88, -math.pi * 0.12)
        rb = rng.uniform(9.5, 14.5)
        bx, by = rb * math.cos(ang_b), -10.0 + rb * math.sin(ang_b) * 0.85
        if abs(bx) < 3.6 and by < -17.0:
            continue
        sz_b = rng.uniform(1.5, 3.6)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz_b * 1.25, sz_b, sz_b * 0.72, rng.uniform(0, math.tau),
                           rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), bx, by, 1.2 + sz_b * 0.18, k * 23 + 11)
        tm = bpy.data.meshes.new("_wb"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)

    # Stepped falling water ribbons (upper lip -> mid ledge -> plunge pool)
    for sx_w, sw_w in ((-1.8, 1.8), (0.6, 2.3), (2.8, 1.4)):
        pts = [Vector((sx_w, 12.0, 23.0)), Vector((sx_w, 7.5, 19.0)), Vector((sx_w, 4.0, 12.0)),
               Vector((sx_w, 0.5, 7.5)), Vector((sx_w, -2.5, 0.8))]
        add_tube(bm, pts, [sw_w * 0.55, sw_w * 0.60, sw_w * 0.68, sw_w * 0.72, sw_w * 0.82], segs=8)

    bm.to_mesh(obj.data); bm.free()
    voxel_remesh_and_trim(obj, voxel_size=0.56, z_cut=-0.6, smooth_iters=0)
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_FALLS)
    return obj


# ============================================================
# 7. CAVES (80m x 68m: ASYMMETRIC fractured karst mouth, heavy overhanging brow, narrow vertical joint fissure, karst sinkhole summit!)
# ============================================================
def build_caves():
    nx, ny = 180, 155
    size_x, size_y = 80.0, 68.0
    H = np.zeros((ny, nx), dtype=np.float64)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Asymmetric terraced limestone hill rising steeply at front, rolling back
            front = smoothstep(-15.0, -3.0, y + 3.5 * math.sin(x * 0.08))
            back = 1.0 - smoothstep(10.0, 30.0, y)
            side = 1.0 - smoothstep(18.0, 35.0, abs(x))
            h = 26.5 * front * (0.20 + 0.80 * back) * (0.15 + 0.85 * side)
            # Break up flat summit with karst ledges + a recessed summit sinkhole at (+4, +8)!
            h += 3.5 * math.sin(x * 0.09 + 0.6) * smoothstep(8.0, 22.0, h)
            dsink = math.hypot((x - 4.0) / 7.5, (y - 8.0) / 6.5)
            if dsink < 1.2:
                h -= 5.5 * (1.0 - smoothstep(0.3, 1.15, dsink))
            # Horizontal limestone bedding steps!
            h += 1.2 * math.sin(h * 0.85) * smoothstep(3.0, 10.0, h)
            if y < -10.0 and abs(x) < 13.0:
                h = min(h, 1.0 + 1.8 * smoothstep(7.0, 13.0, abs(x)))
            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, size_x, size_y, margin_frac=0.14)
    obj = heightmap_to_closed_mesh("SM_Temperate_Caves", H, size_x, size_y, base_z=-3.5)

    # Boolean-carve ASYMMETRIC fractured main cave + NARROW vertical joint fissure (NOT an oval hole!)
    cutters = []
    cbm = bmesh.new()
    # Irregular angular asymmetric cave arch profile (slanted left roof, stepped right jamb!)
    prof = [(-7.2, -2.0), (-7.0, 3.2), (-5.2, 6.4), (-1.8, 8.6), (2.4, 7.8), (5.5, 5.2), (6.4, 2.2), (6.2, -2.0)]
    fv = [cbm.verts.new((px - 2.0, -19.0, pz)) for px, pz in prof]
    mv = [cbm.verts.new((px * 1.12 - 0.8, -2.0, pz * 1.04)) for px, pz in prof]
    bv = [cbm.verts.new((px * 0.82 + 2.5, 14.0, pz * 0.78)) for px, pz in prof]
    np_ = len(prof)
    for k in range(np_):
        kn = (k + 1) % np_
        cbm.faces.new((fv[k], fv[kn], mv[kn], mv[k]))
        cbm.faces.new((mv[k], mv[kn], bv[kn], bv[k]))
    cbm.faces.new(fv); cbm.faces.new(bv[::-1])
    bmesh.ops.recalc_face_normals(cbm, faces=cbm.faces)
    cm = bpy.data.meshes.new("_acave"); cbm.to_mesh(cm); cbm.free()
    cobj = bpy.data.objects.new("_acave", cm); bpy.context.collection.objects.link(cobj)
    cutters.append(cobj)

    # Narrow angled vertical joint fissure on right bluff (+13.5, -5)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(13.5, -5.0, 6.0), rotation=(0.0, math.radians(14.0), math.radians(-16.0)))
    fis = bpy.context.active_object; fis.scale = (1.6, 20.0, 12.0)
    cutters.append(fis)

    for cutter in cutters:
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True); bpy.context.view_layer.objects.active = obj
        bmod = obj.modifiers.new(name="CaveCarve", type='BOOLEAN')
        bmod.operation = 'DIFFERENCE'; bmod.object = cutter; bmod.solver = 'FLOAT'
        try:
            bpy.ops.object.modifier_apply(modifier=bmod.name)
        except Exception:
            obj.modifiers.remove(bmod)
        bpy.data.objects.remove(cutter, do_unlink=True)

    # Heavy overhanging fractured limestone brow slabs + breakdown boulders at jambs + varied irregular stalactites!
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    rng = random.Random(727)
    # 3 heavy cantilevered overhanging limestone brow blocks jutting out over the cave mouth!
    for bx, by, bz, sx, sy, sz, rz in (
        (-5.5, -10.5, 8.8, 7.5, 6.5, 3.2, 0.12),
        ( 0.5, -11.2, 9.6, 8.5, 7.0, 3.6, -0.08),
        ( 5.8, -10.0, 7.4, 6.5, 6.0, 3.0, -0.18),
    ):
        tbm = bmesh.new()
        make_cleaved_block(tbm, sx, sy, sz, rz, rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), bx, by, bz, int(abs(bx * 100) + 7))
        tm = bpy.data.meshes.new("_brow"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)

    # Irregular breakdown blocks framing fractured jambs
    for k in range(22):
        side = -1.0 if k % 2 == 0 else 1.0
        bx = side * rng.uniform(6.2, 20.0) + (-2.0 if side < 0 else 0.0)
        by = rng.uniform(-16.5, -6.5)
        sz_b = rng.uniform(1.6, 4.2)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz_b * 1.35, sz_b, sz_b * 0.72, rng.uniform(0, math.tau),
                           rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), bx, by, sz_b * 0.30, k * 31 + 3)
        tm = bpy.data.meshes.new("_cb"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)

    bm.to_mesh(obj.data); bm.free()
    voxel_remesh_and_trim(obj, voxel_size=0.52, z_cut=-0.6, smooth_iters=0)

    def cave_disp(co, n):
        # Horizontal limestone strata + angular karst fracture (zero boolean smoothness!)
        strata = 0.42 * math.sin(co.z * 1.35)
        crag = (ridged_fbm(co * 0.18 + Vector((2.5, 6.1, 1.8)), octaves=3) - 0.45) * 0.92
        return n * (strata + crag) * (0.18 + 0.82 * (1.0 - abs(n.z))) * smoothstep(1.2, 4.5, co.z)

    displace_3d(obj, cave_disp)
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_CAVE)
    return obj


def create_human_ref(name, loc):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.30, radius2=0.26, depth=1.46, matrix=Matrix.Translation((0, 0, 0.73)))
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.18, matrix=Matrix.Translation((0, 0, 1.63)))
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj); obj.location = loc; obj.data.materials.append(MAT_HUMAN)
    return obj


bpy.ops.object.light_add(type='SUN', location=(140.0, -160.0, 110.0))
sun = bpy.context.active_object
sun.data.energy = 4.6; sun.data.angle = math.radians(1.5)
sun.rotation_euler = (math.radians(65.0), math.radians(14.0), math.radians(42.0))

world = bpy.context.scene.world or bpy.data.worlds.new("StudioWorld")
bpy.context.scene.world = world
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
    bg.inputs["Strength"].default_value = 0.45

bpy.ops.mesh.primitive_plane_add(size=2400.0, location=(0.0, 0.0, 0.0))
gnd = bpy.context.active_object
gnd.data.materials.append(make_clay_mat("Clay_Ground", (0.24, 0.26, 0.28), 0.95))

bpy.ops.object.camera_add(location=(0.0, -100.0, 50.0))
cam = bpy.context.active_object; cam.data.clip_end = 6000.0
bpy.context.scene.camera = cam

scene = bpy.context.scene
scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
scene.cycles.samples = 14; scene.cycles.use_denoising = True

human_obj = create_human_ref("Human_180cm", (0, 0, 0))

specs = [
    ("SM_Temperate_Valleys",     build_valleys,      "v2_valleys",
     ( -18.0, -245.0,  76.0), (  0.0,   0.0, 18.0), 32.0, (  2.0, -74.0, 1.8), (0.0, 0.0, 350.0), 260.0),
    ("SM_Temperate_Forest",      build_forest,       "v2_forest",
     (  14.0,  -56.0,  15.0), (  0.0,   2.0, 10.0), 34.0, (  0.0,  -9.0, 0.8), (0.0, 0.0, 120.0),  68.0),
    ("SM_Temperate_FertileLand", build_fertile_land, "v2_fertile",
     (  32.0,  -95.0,  34.0), (  0.0,   0.0,  3.5), 34.0, (  6.0, -24.0, 1.7), (0.0, 0.0, 170.0), 118.0),
    ("SM_Temperate_River",       build_river,        "v2_river",
     (  24.0, -122.0,  48.0), (  0.0,   0.0,  2.0), 32.0, (  8.0, -20.0, 3.2), (0.0, 0.0, 210.0), 146.0),
    ("SM_Temperate_LakePond",    build_lakes_ponds,  "v2_lake",
     (  22.0, -114.0,  48.0), (  2.0,   0.0,  2.5), 32.0, (  4.0, -26.0, 3.0), (0.0, 0.0, 200.0), 132.0),
    ("SM_Temperate_Waterfall",   build_waterfall,    "v2_waterfall",
     (  22.0,  -96.0,  28.0), (  0.0,   2.0, 12.0), 34.0, (  5.5, -24.0, 1.8), (0.0, 0.0, 165.0), 102.0),
    ("SM_Temperate_Caves",       build_caves,        "v2_caves",
     ( -12.0,  -78.0,  15.5), (  0.0,  -2.0,  9.0), 34.0, ( -2.0, -16.5, 0.8), (0.0, 0.0, 145.0),  92.0),
]

for name, builder, stem, cloc, ctgt, lens, hloc, oloc, oscale in specs:
    obj = builder()
    obj.location = (0.0, 0.0, 0.0)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    fbx_path = os.path.join(OUT_DIR, f"{name}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=fbx_path, use_selection=True, global_scale=1.0,
        apply_scale_options='FBX_SCALE_ALL', object_types={'MESH'},
        use_mesh_modifiers=True, mesh_smooth_type='FACE', axis_forward='-Y', axis_up='Z',
    )
    print(f"Exported {fbx_path} ({len(obj.data.polygons)} polys)", flush=True)

    human_obj.location = hloc
    cam.data.type = 'PERSP'
    scene.render.resolution_x = 760; scene.render.resolution_y = 480
    cam.location = cloc
    cam.rotation_euler = (Vector(ctgt) - Vector(cloc)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}_hero.png")
    bpy.ops.render.render(write_still=True)

    cam.data.type = 'ORTHO'; cam.data.ortho_scale = oscale
    scene.render.resolution_x = 340; scene.render.resolution_y = 240
    cam.location = oloc; cam.rotation_euler = (0.0, 0.0, 0.0)
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}_top.png")
    bpy.ops.render.render(write_still=True)

    md = obj.data
    bpy.data.objects.remove(obj, do_unlink=True); bpy.data.meshes.remove(md)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
