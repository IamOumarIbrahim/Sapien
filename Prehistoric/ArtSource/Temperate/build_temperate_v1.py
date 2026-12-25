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


MAT_VALLEY  = make_clay_mat("Clay_Valley",  (0.50, 0.52, 0.48), 0.85)
MAT_FOREST  = make_clay_mat("Clay_Forest",  (0.46, 0.52, 0.44), 0.82)
MAT_FERTILE = make_clay_mat("Clay_Fertile", (0.54, 0.52, 0.46), 0.86)
MAT_RIVER   = make_clay_mat("Clay_River",   (0.48, 0.51, 0.53), 0.78)
MAT_LAKE    = make_clay_mat("Clay_Lake",    (0.47, 0.52, 0.55), 0.74)
MAT_WATER   = make_clay_mat("Clay_Water",   (0.62, 0.72, 0.78), 0.18)
MAT_FALLS   = make_clay_mat("Clay_Falls",   (0.46, 0.46, 0.48), 0.84)
MAT_CAVE    = make_clay_mat("Clay_Cave",    (0.52, 0.50, 0.46), 0.87)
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


def dist_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-9:
        return math.hypot(px - ax, py - ay), 0.0
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy)), t


def dist_polyline(px, py, pts):
    best_d = 1e9
    best_t = 0.0
    best_idx = 0
    for k in range(len(pts) - 1):
        d, t = dist_seg(px, py, pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1])
        if d < best_d:
            best_d = d
            best_t = (k + t) / max(1, len(pts) - 1)
            best_idx = k
    return best_d, best_t, best_idx


def run_erosion(H, cell_size_m, num_droplets=18000, thermal_iters=8, talus_deg=33.0, seed=42):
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
        for _step in range(38):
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
            cap = np.maximum(-dh, 0.01) * vel[ki] * water[ki] * 3.8
            dep = (sed[ki] > cap) | (dh > 0.0)
            amt = np.where(dep, np.where(dh > 0.0, np.minimum(dh, sed[ki]), (sed[ki] - cap) * 0.22),
                           -np.minimum((cap - sed[ki]) * 0.22, -dh * 0.75))
            np.add.at(H, (iyk, ixk), amt * (1 - fxk) * (1 - fyk))
            np.add.at(H, (iyk, ixk + 1), amt * fxk * (1 - fyk))
            np.add.at(H, (iyk + 1, ixk), amt * (1 - fxk) * fyk)
            np.add.at(H, (iyk + 1, ixk + 1), amt * fxk * fyk)
            np.clip(H, -8.0, 120.0, out=H)
            sed[ki] -= amt
            vel[ki] = np.sqrt(np.maximum(0.05, vel[ki] ** 2 - dh * 3.8))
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
# 1. VALLEYS (220m x 190m, ~52m flanking ridges, flat alluvial floor)
#    - Winding glacial-fluvial U-shaped valley trough with interlocking spurs
#    - Paired alluvial terrace benches stepping up the valley sides
#    - 4 tributary side-draws feeding fans onto the valley floor
#    - Shallow incised central valley stream channel
# ============================================================
def build_valleys():
    nx, ny = 210, 185
    size_x, size_y = 220.0, 190.0
    H = np.full((ny, nx), -2.2, dtype=np.float64)

    # Winding valley centerline from north-back (+Y) to south-front (-Y)
    def valley_cx(y):
        return 18.0 * math.sin(y * 0.032) - 8.0 * math.cos(y * 0.018)

    # 4 tributary side draws entering the main valley
    draws = [
        (-85.0,  42.0, -14.0,  18.0, 14.0, 13.0),
        ( 88.0,  26.0,  22.0,   4.0, 13.0, 12.0),
        (-82.0, -18.0, -10.0, -34.0, 12.0, 10.0),
        ( 80.0, -32.0,  14.0, -48.0, 12.0, 10.0),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        vcx = valley_cx(y)
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Organic outer envelope so it blends cleanly into ground (no square box!)
            ang = math.atan2(y, x)
            env_r = math.hypot(x / 102.0, y / 88.0) / (1.0 + 0.12 * math.sin(3 * ang + 0.5) + 0.08 * math.cos(2 * ang - 0.7))
            outer_mask = 1.0 - smoothstep(0.72, 0.98, env_r)
            if outer_mask <= 1e-4:
                H[j, i] = -2.2
                continue

            dx = abs(x - vcx)
            # Interlocking spurs along left and right valley walls
            spur_wave = 9.0 * math.sin(y * 0.055 + (0.0 if x > vcx else 2.2))
            floor_half = 17.0 + 3.5 * math.sin(y * 0.025)

            # Asymmetric valley wall heights (left wall taller ~50m, right wall ~42m)
            wall_max = 52.0 if x < vcx else 43.0
            wall_max *= (0.78 + 0.28 * smoothstep(-65.0, 55.0, y))

            # U-shaped trough -> stepped alluvial terrace bench -> upper slope -> rounded ridge crest
            u = max(0.0, (dx - floor_half + spur_wave * 0.35) / 56.0)
            # Alluvial terrace shelf around u=0.18..0.34
            base_wall = wall_max * (smoothstep(0.0, 0.95, u) ** 1.18)
            terrace = -3.8 * math.exp(-((u - 0.26) / 0.08) ** 2) * smoothstep(0.05, 0.20, u)
            # Outer slope drops cleanly back down toward perimeter
            h = (2.8 + base_wall + terrace)

            # Gentle longitudinal slope down the valley floor (+Y high -> -Y low)
            h += 4.5 * smoothstep(-80.0, 80.0, y) * (1.0 - smoothstep(0.0, 0.5, u))

            # Carve shallow meandering valley-floor stream
            stream_x = vcx + 5.0 * math.sin(y * 0.075)
            d_st = abs(x - stream_x)
            if d_st < 5.5:
                h -= 1.6 * (1.0 - smoothstep(1.2, 5.2, d_st))

            # Carve 4 tributary side-draws
            for ax, ay, bx, by, gw, gd in draws:
                d, t = dist_seg(x, y, ax, ay, bx, by)
                if d < gw:
                    h -= gd * max(0.0, 1.0 - d / gw) * smoothstep(0.0, 0.2, t) * (1.0 - smoothstep(0.82, 1.0, t))

            # Soft ridge-and-spur geological relief
            relief = ridged_fbm(Vector((x * 0.025, y * 0.025, 1.2)), octaves=4)
            h = max(0.2, h * (0.86 + 0.22 * relief))
            H[j, i] = -2.2 + (h + 2.2) * outer_mask

    H = run_erosion(H, cell_size_m=size_x / nx, num_droplets=22000, thermal_iters=10, talus_deg=31.0, seed=101)
    H = np.where(H < 0.0, -2.2, H)

    obj = heightmap_to_closed_mesh("SM_Temperate_Valleys", H, size_x, size_y, base_z=-4.5)
    voxel_remesh_and_trim(obj, voxel_size=1.35, z_cut=-0.9, smooth_iters=1)

    def val_disp(co, n):
        steep = 1.0 - abs(n.z)
        crag = ridged_fbm(co * 0.065 + Vector((1.7, 3.3, 2.1)), octaves=3) - 0.45
        return n * (0.95 * crag) * (0.2 + 0.8 * steep) * smoothstep(6.0, 26.0, co.z)

    displace_3d(obj, val_disp)
    crisp_shading(obj, sharp_deg=32.0)
    obj.data.materials.append(MAT_VALLEY)
    return obj


# ============================================================
# 2. FOREST (56m x 48m woodland grove — realistic human-scale 14-26m trees!)
#    - Rolling mossy forest floor with root-mound hummocks & mossy boulders
#    - 9 sculptural temperate broadleaf & conifer hero trees with buttress roots,
#      curved branching trunks, forked limbs, and irregular layered foliage crowns
#    - 1 fallen nurse log + forest undergrowth fern/shrub mounds
# ============================================================
def add_tube(bm, pts, radii, segs=8):
    rings = []
    for k, (pt, rad) in enumerate(zip(pts, radii)):
        if k == 0:
            tang = (pts[1] - pts[0]).normalized()
        elif k == len(pts) - 1:
            tang = (pts[-1] - pts[-2]).normalized()
        else:
            tang = (pts[k + 1] - pts[k - 1]).normalized()
        up = Vector((0, 0, 1)) if abs(tang.z) < 0.92 else Vector((1, 0, 0))
        u = tang.cross(up).normalized()
        v = tang.cross(u).normalized()
        ring = []
        for s in range(segs):
            a = math.tau * s / segs
            p = pt + (u * math.cos(a) + v * math.sin(a)) * rad
            ring.append(bm.verts.new(p))
        rings.append(ring)
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])


def add_canopy_cluster(bm, center, rx, ry, rz, seed_v):
    tbm = bmesh.new()
    bmesh.ops.create_icosphere(tbm, subdivisions=2, radius=1.0)
    rng = random.Random(seed_v)
    off = Vector((rng.uniform(0, 20), rng.uniform(0, 20), rng.uniform(0, 20)))
    for v in tbm.verts:
        n = fbm(v.co * 1.4 + off, octaves=3)
        # Flattened bottom, billowy irregular oak/beech foliage crown
        z_s = v.co.z * (0.65 if v.co.z < 0 else 1.05)
        r_m = 1.0 + 0.32 * n
        v.co = center + Vector((v.co.x * rx * r_m, v.co.y * ry * r_m, z_s * rz * r_m))
    tm = bpy.data.meshes.new("_can")
    tbm.to_mesh(tm); tbm.free()
    bm.from_mesh(tm); bpy.data.meshes.remove(tm)


def build_forest():
    # Rolling forest floor mound
    nx, ny = 120, 105
    size_x, size_y = 56.0, 48.0
    H = np.full((ny, nx), -1.2, dtype=np.float64)
    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            ang = math.atan2(y, x)
            er = math.hypot(x / 25.0, y / 21.0) / (1.0 + 0.14 * math.sin(3 * ang + 0.8) + 0.08 * math.cos(5 * ang))
            m = 1.0 - smoothstep(0.68, 0.98, er)
            if m <= 1e-4:
                continue
            h = 1.8 * (1.0 - smoothstep(0.0, 0.9, er)) + 1.4 * fbm(Vector((x * 0.07, y * 0.07, 1.5)), octaves=3)
            # Subtle woodland path winding past the human figure
            dp = abs(x - (4.0 * math.sin(y * 0.10) + 3.0))
            if dp < 2.2:
                h -= 0.45 * (1.0 - smoothstep(0.6, 2.2, dp))
            H[j, i] = -1.2 + (max(0.15, h) + 1.2) * m

    obj = heightmap_to_closed_mesh("SM_Temperate_Forest", H, size_x, size_y, base_z=-2.5)
    bm = bmesh.new()
    bm.from_mesh(obj.data)

    def ground_z(x, y):
        ix = max(0, min(nx - 1, int((x / size_x + 0.5) * (nx - 1))))
        iy = max(0, min(ny - 1, int((y / size_y + 0.5) * (ny - 1))))
        return max(0.0, float(H[iy, ix]))

    # 7 broadleaf temperate trees (oaks/beeches, 14-24m tall!) + 3 tall conifers (18-26m!)
    broadleaf = [
        (-8.5,  3.5, 22.0, 0.82, 11),
        ( 9.0,  5.5, 19.5, 0.72, 22),
        (-15.0,-4.5, 16.5, 0.62, 33),
        ( 13.5,-3.5, 17.0, 0.64, 44),
        ( -1.5, 9.5, 24.0, 0.88, 55),
        (-10.5,-9.5, 14.0, 0.52, 66),
        (  5.5,-9.0, 15.0, 0.56, 77),
    ]
    for tx, ty, th, tr, sd in broadleaf:
        rng = random.Random(sd)
        gz = ground_z(tx, ty)
        lean_x = rng.uniform(-1.2, 1.2)
        lean_y = rng.uniform(-1.2, 1.2)
        trunk_h = th * 0.48
        pts = [
            Vector((tx, ty, gz - 0.5)),
            Vector((tx + lean_x * 0.25, ty + lean_y * 0.25, gz + trunk_h * 0.35)),
            Vector((tx + lean_x * 0.65, ty + lean_y * 0.65, gz + trunk_h * 0.72)),
            Vector((tx + lean_x, ty + lean_y, gz + trunk_h)),
        ]
        rads = [tr * 1.45, tr * 0.92, tr * 0.76, tr * 0.58]
        add_tube(bm, pts, rads, segs=9)

        # 4 flared buttress roots gripping the soil
        for rb in range(4):
            ra = rb * (math.tau / 4.0) + rng.uniform(-0.3, 0.3)
            rpts = [
                Vector((tx + math.cos(ra) * tr * 0.4, ty + math.sin(ra) * tr * 0.4, gz + 1.5)),
                Vector((tx + math.cos(ra) * tr * 1.6, ty + math.sin(ra) * tr * 1.6, gz + 0.4)),
                Vector((tx + math.cos(ra) * tr * 2.8, ty + math.sin(ra) * tr * 2.8, gz - 0.4)),
            ]
            add_tube(bm, rpts, [tr * 0.42, tr * 0.28, tr * 0.14], segs=6)

        # 5-6 major primary boughs + layered billowing canopy clouds
        top_p = pts[-1]
        n_br = 5
        for kb in range(n_br):
            ba = kb * (math.tau / n_br) + rng.uniform(-0.35, 0.35)
            blen = th * rng.uniform(0.28, 0.40)
            b_end = top_p + Vector((math.cos(ba) * blen * 0.82, math.sin(ba) * blen * 0.82, blen * rng.uniform(0.55, 0.85)))
            b_mid = (top_p + b_end) * 0.5 + Vector((0, 0, rng.uniform(0.5, 1.5)))
            add_tube(bm, [top_p - Vector((0, 0, 0.8)), b_mid, b_end], [tr * 0.42, tr * 0.26, tr * 0.14], segs=6)
            cr = th * rng.uniform(0.18, 0.26)
            add_canopy_cluster(bm, b_end + Vector((0, 0, cr * 0.35)), cr * 1.25, cr * 1.15, cr * 0.85, sd * 100 + kb)
        # Crown apex cluster
        add_canopy_cluster(bm, top_p + Vector((0, 0, th * 0.34)), th * 0.26, th * 0.24, th * 0.19, sd * 100 + 99)

    # 3 tall temperate conifers (spruce/fir silhouettes with tiered whorls!)
    conifers = [(-17.5, 7.0, 24.5, 0.58, 101), (16.5, 8.5, 22.0, 0.54, 102), (1.0, 14.0, 26.0, 0.62, 103)]
    for tx, ty, th, tr, sd in conifers:
        gz = ground_z(tx, ty)
        add_tube(bm, [Vector((tx, ty, gz - 0.5)), Vector((tx, ty, gz + th * 0.5)), Vector((tx, ty, gz + th * 0.92))],
                 [tr * 1.2, tr * 0.65, tr * 0.14], segs=8)
        for tier in range(7):
            ft = tier / 6.0
            tz = gz + th * (0.24 + 0.72 * ft)
            rad = th * 0.22 * (1.0 - 0.78 * ft)
            add_canopy_cluster(bm, Vector((tx, ty, tz)), rad, rad, rad * 0.52, sd * 50 + tier)

    # Fallen nurse log + mossy woodland boulders
    add_tube(bm, [Vector((-5.5, -6.5, ground_z(-5.5, -6.5) + 0.35)),
                  Vector((-1.0, -5.8, ground_z(-1.0, -5.8) + 0.42)),
                  Vector(( 3.2, -6.4, ground_z( 3.2, -6.4) + 0.28))],
             [0.52, 0.44, 0.32], segs=8)

    rng_b = random.Random(303)
    for k in range(14):
        bx, by = rng_b.uniform(-18, 18), rng_b.uniform(-14, 12)
        bz = ground_z(bx, by)
        sz_b = rng_b.uniform(0.8, 2.2)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz_b * 1.2, sz_b, sz_b * 0.65, rng_b.uniform(0, math.tau),
                           rng_b.uniform(-0.3, 0.3), rng_b.uniform(-0.3, 0.3), bx, by, bz + sz_b * 0.15, k * 13 + 7)
        tm = bpy.data.meshes.new("_fb"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    voxel_remesh_and_trim(obj, voxel_size=0.36, z_cut=-0.6, smooth_iters=0)
    crisp_shading(obj, sharp_deg=34.0)
    obj.data.materials.append(MAT_FOREST)
    return obj


# ============================================================
# 3. FERTILE LAND (90m x 78m terraced alluvial meadowland)
#    - Gently rolling stepped alluvial river terraces (3 rich loam tiers)
#    - Braided shallow spring-fed streamlet/irrigation rills carving across
#    - Subtle natural soil contours, low stone-lined field/terrace risers, gentle knolls
# ============================================================
def build_fertile_land():
    nx, ny = 200, 175
    size_x, size_y = 90.0, 78.0
    H = np.full((ny, nx), -1.4, dtype=np.float64)

    # Meandering spring streamlet feeding the fertile floodplain
    rill_pts = [(-32.0, 22.0), (-16.0, 12.0), (-4.0, 2.0), (8.0, -6.0), (20.0, -16.0), (34.0, -24.0)]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            ang = math.atan2(y, x)
            er = math.hypot(x / 41.0, y / 35.0) / (1.0 + 0.13 * math.sin(3 * ang + 1.1) + 0.08 * math.cos(4 * ang - 0.4))
            m = 1.0 - smoothstep(0.70, 0.98, er)
            if m <= 1e-4:
                continue

            # Gentle sloped alluvial basin rising from SE (-Y,+X) to NW (+Y,-X)
            slope_u = (y * 0.65 - x * 0.45 + 36.0) / 72.0
            slope_u = max(0.0, min(1.0, slope_u))
            # 3 broad, gently curved agricultural/alluvial meadow terraces!
            warp = 0.08 * math.sin(x * 0.09 + y * 0.05) + 0.05 * fbm(Vector((x * 0.04, y * 0.04, 2.0)), octaves=2)
            su = slope_u + warp
            t1 = 2.6 * smoothstep(0.24, 0.34, su)
            t2 = 2.8 * smoothstep(0.52, 0.62, su)
            t3 = 2.6 * smoothstep(0.76, 0.86, su)
            h = 1.0 + t1 + t2 + t3

            # Soft rolling meadow knolls & subtle plowed/contoured loam ripples on the flat benches
            h += 0.9 * fbm(Vector((x * 0.05, y * 0.05, 5.1)), octaves=3)
            # Subtle contour-following furrows on the middle terrace
            if 0.35 < su < 0.74:
                h += 0.14 * math.sin(su * 110.0) * smoothstep(0.35, 0.42, su) * (1.0 - smoothstep(0.68, 0.74, su))

            # Carve shallow meandering spring rill with low grassy levees
            dr, _, _ = dist_polyline(x, y, rill_pts)
            if dr < 4.5:
                h -= 1.25 * (1.0 - smoothstep(0.9, 3.2, dr))
                h += 0.22 * math.exp(-((dr - 3.3) / 0.7) ** 2)

            H[j, i] = -1.4 + (max(0.1, h) + 1.4) * m

    H = run_erosion(H, cell_size_m=size_x / nx, num_droplets=10000, thermal_iters=6, talus_deg=28.0, seed=202)
    H = np.where(H < 0.0, -1.4, H)
    obj = heightmap_to_closed_mesh("SM_Temperate_FertileLand", H, size_x, size_y, base_z=-3.0)
    voxel_remesh_and_trim(obj, voxel_size=0.52, z_cut=-0.6, smooth_iters=1)
    crisp_shading(obj, sharp_deg=34.0)
    obj.data.materials.append(MAT_FERTILE)
    return obj


# ============================================================
# 4. RIVER (120m x 88m meandering S-curve river channel)
#    - Asymmetric meander bends: steep undercut outer CUT BANKS (3.5-5.5m)
#      vs. gently sloping inner POINT BARS (gravel/sand shoals)
#    - Stepped outer floodplain terraces & river cobbles/boulders along rapids
#    - Clean recessed water surface plane sitting inside the channel
# ============================================================
def build_river():
    nx, ny = 210, 160
    size_x, size_y = 120.0, 88.0
    H = np.full((ny, nx), -2.2, dtype=np.float64)

    # S-curve river centerline: y = A * sin(k * x)
    def river_cy(x):
        return 17.5 * math.sin(x * 0.062)

    def river_curv(x):
        # Second derivative sign tells which side is the outer cut bank!
        return -17.5 * (0.062 ** 2) * math.sin(x * 0.062)

    water_z = 1.45

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            ang = math.atan2(y, x)
            er = math.hypot(x / 56.0, y / 40.0) / (1.0 + 0.10 * math.sin(3 * ang + 0.3) + 0.06 * math.cos(2 * ang))
            m = 1.0 - smoothstep(0.74, 0.98, er)
            if m <= 1e-4:
                continue

            cy = river_cy(x)
            dy = y - cy
            d_lat = abs(dy)
            curv = river_curv(x)
            # Outer bend when dy * curv < 0!
            is_outer = -1.0 if (dy * curv < 0) else 1.0
            bend_mag = min(1.0, abs(curv) / 0.055)

            half_ch = 9.5 + 1.8 * math.sin(x * 0.09)
            # Outer bend: steep narrow cut bank; inner bend: wide gently sloping point bar!
            bank_w = (3.2 if is_outer < 0 else 10.5) * bend_mag + 6.0 * (1.0 - bend_mag)
            bank_h = (5.4 if is_outer < 0 else 3.4) * bend_mag + 4.2 * (1.0 - bend_mag)

            if d_lat < half_ch:
                # Asymmetric thalweg (deepest near outer cut bank!)
                shift = -0.35 * half_ch * bend_mag * (1.0 if curv > 0 else -1.0)
                u_bed = abs(dy - shift) / (half_ch * 1.15)
                bed_z = 0.25 + 1.45 * (min(1.0, u_bed) ** 1.8)
                h = bed_z
            else:
                u_b = (d_lat - half_ch) / max(bank_w, 1.0)
                h = 1.70 + (bank_h - 1.70) * smoothstep(0.0, 1.0, u_b)
                # Secondary floodplain terrace further back
                h += 2.2 * smoothstep(12.0, 22.0, d_lat - half_ch)

            # Slight downstream gradient from -X to +X
            h += 0.55 * (1.0 - smoothstep(-52.0, 52.0, x))
            h += 0.65 * fbm(Vector((x * 0.06, y * 0.06, 3.3)), octaves=3) * smoothstep(half_ch * 0.8, half_ch + 6.0, d_lat)
            H[j, i] = -2.2 + (max(0.05, h) + 2.2) * m

    H = run_erosion(H, cell_size_m=size_x / nx, num_droplets=12000, thermal_iters=6, talus_deg=34.0, seed=303)
    H = np.where(H < 0.0, -2.2, H)
    obj = heightmap_to_closed_mesh("SM_Temperate_River", H, size_x, size_y, base_z=-3.5)

    # Add river boulders along outer banks & riffle bar
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    rng = random.Random(404)
    for k in range(28):
        bx = rng.uniform(-44.0, 44.0)
        side = rng.choice([-1.0, 1.0])
        by = river_cy(bx) + side * rng.uniform(5.5, 11.5)
        sz_b = rng.uniform(0.9, 2.5)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz_b * 1.25, sz_b, sz_b * 0.65, rng.uniform(0, math.tau),
                           rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), bx, by, 1.45, k * 17 + 3)
        tm = bpy.data.meshes.new("_rb"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bm.to_mesh(obj.data); bm.free()

    voxel_remesh_and_trim(obj, voxel_size=0.68, z_cut=-0.7, smooth_iters=0)
    crisp_shading(obj, sharp_deg=30.0)
    obj.data.materials.append(MAT_RIVER)
    return obj


# ============================================================
# 5. LAKES / PONDS (110m x 92m main glacial lake + connected side pond)
#    - Multi-lobed natural lake basin with rocky peninsula & sheltered cove
#    - Connected smaller stepped pond linked by a short overflow channel
#    - Clear underwater littoral shelf -> deeper basin drop-off
#    - Flat sculpted shoreline bench & shoreline boulders
# ============================================================
def build_lakes_ponds():
    nx, ny = 200, 170
    size_x, size_y = 110.0, 92.0
    H = np.full((ny, nx), -2.0, dtype=np.float64)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            ang = math.atan2(y, x)
            er = math.hypot(x / 51.0, y / 42.0) / (1.0 + 0.12 * math.sin(3 * ang + 0.6) + 0.08 * math.cos(4 * ang - 0.5))
            m = 1.0 - smoothstep(0.72, 0.98, er)
            if m <= 1e-4:
                continue

            # Surrounding rolling basin rim (4.5-9.5m tall on north/west, lower open shore on south)
            rim_h = 5.2 + 4.2 * smoothstep(-25.0, 32.0, y) + 2.2 * fbm(Vector((x * 0.045, y * 0.045, 2.7)), octaves=3)

            # Main lake basin centered at (-10, 2) with a prominent rocky peninsula jutting from (+8, +12)
            al = math.atan2(y - 2.0, x + 10.0)
            lobe_l = 1.0 + 0.22 * math.sin(2 * al + 0.4) + 0.14 * math.cos(3 * al - 0.9)
            dl = math.hypot((x + 10.0) / 26.0, (y - 2.0) / 21.0) / lobe_l

            # Connected smaller pond at (+27, -11)
            ap = math.atan2(y + 11.0, x - 27.0)
            dp = math.hypot((x - 27.0) / 13.5, (y + 11.0) / 10.5) / (1.0 + 0.15 * math.sin(3 * ap))

            # Connecting stream channel between main lake (+10, -4) and pond (+17, -9)
            dc, _ = dist_seg(x, y, 8.0, -3.0, 19.0, -10.0)

            h = rim_h
            # Main lake carve: stepped littoral shelf (z=2.0m) -> deep basin (z=0.3m)
            if dl < 1.25:
                lake_z = 0.35 + 1.65 * smoothstep(0.45, 0.72, dl) + (rim_h - 2.0) * smoothstep(0.84, 1.22, dl)
                h = min(h, lake_z)
            # Pond carve (slightly higher stepped water basin!)
            if dp < 1.28:
                pond_z = 1.15 + 1.25 * smoothstep(0.50, 0.78, dp) + (rim_h - 2.4) * smoothstep(0.86, 1.24, dp)
                h = min(h, pond_z)
            # Overflow channel linking pond -> lake
            if dc < 4.2:
                ch_z = 1.55 + (rim_h - 1.55) * smoothstep(1.4, 4.0, dc)
                h = min(h, ch_z)

            # Rocky promontory peninsula jutting into the main lake from NE
            dpen = math.hypot((x - 3.0) / 8.5, (y - 11.0) / 7.5)
            if dpen < 1.15:
                h = max(h, 5.2 * (1.0 - smoothstep(0.35, 1.12, dpen)))

            H[j, i] = -2.0 + (max(0.1, h) + 2.0) * m

    H = run_erosion(H, cell_size_m=size_x / nx, num_droplets=10000, thermal_iters=6, talus_deg=32.0, seed=505)
    H = np.where(H < 0.0, -2.0, H)
    obj = heightmap_to_closed_mesh("SM_Temperate_LakePond", H, size_x, size_y, base_z=-3.5)

    # Shoreline boulders on peninsula & cove edges
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    rng = random.Random(515)
    for k in range(20):
        bx = rng.uniform(-28, 32); by = rng.uniform(-20, 22)
        ix = max(0, min(nx - 1, int((bx / size_x + 0.5) * (nx - 1))))
        iy = max(0, min(ny - 1, int((by / size_y + 0.5) * (ny - 1))))
        hz = float(H[iy, ix])
        if 1.6 < hz < 4.6:
            sz_b = rng.uniform(1.0, 2.6)
            tbm = bmesh.new()
            make_cleaved_block(tbm, sz_b * 1.2, sz_b, sz_b * 0.65, rng.uniform(0, math.tau),
                               rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), bx, by, hz + sz_b * 0.1, k * 19 + 1)
            tm = bpy.data.meshes.new("_lb"); tbm.to_mesh(tm); tbm.free()
            bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bm.to_mesh(obj.data); bm.free()

    voxel_remesh_and_trim(obj, voxel_size=0.65, z_cut=-0.7, smooth_iters=0)
    crisp_shading(obj, sharp_deg=30.0)
    obj.data.materials.append(MAT_LAKE)
    return obj


# ============================================================
# 6. WATERFALL (84m x 72m, 34m tall stepped amphitheater cliff)
#    - Upper stream notch feeding a twin-tiered waterfall cascade
#    - Undercut overhanging main lip (z=24m) dropping into a recessed
#      circular PLUNGE POOL amphitheater (z=0.5m) with rocky rim
#    - Sculpted falling water sheet + stepped cascade ledges + splash boulders
#    - Outflow stream channel exiting the plunge pool
# ============================================================
def build_waterfall():
    nx, ny = 185, 165
    size_x, size_y = 84.0, 72.0
    H = np.full((ny, nx), -2.2, dtype=np.float64)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            ang = math.atan2(y, x)
            er = math.hypot(x / 39.0, y / 33.0) / (1.0 + 0.12 * math.sin(3 * ang + 0.4) + 0.07 * math.cos(2 * ang))
            m = 1.0 - smoothstep(0.74, 0.98, er)
            if m <= 1e-4:
                continue

            # Horseshoe amphitheater cliff wall curving around plunge pool at (0, -8)
            d_pool = math.hypot(x / 15.0, (y + 8.0) / 13.0)
            # Cliff rises steeply behind y = +2 into a 32m upper plateau, and flanks the pool on left/right
            wall_y = y + 6.0 * math.exp(-(x / 14.0) ** 2)  # Recessed notch at center!
            # Two dramatic stepped rock tiers: lower bench at 14m, upper cliff at 31m
            tier1 = 14.5 * smoothstep(-6.0, 1.5, wall_y)
            tier2 = 17.5 * smoothstep(5.5, 12.5, wall_y)
            # Flanking amphitheater walls hugging the plunge pool
            flank = 19.0 * smoothstep(11.0, 22.0, abs(x)) * smoothstep(-22.0, 6.0, y) * (1.0 - smoothstep(26.0, 38.0, abs(x)))
            h = max(2.4 + tier1 + tier2, 2.4 + flank)

            # Upper river chute carved cleanly through the top plateau into the waterfall lip!
            if y > 4.0:
                ch_x = 2.5 * math.sin(y * 0.12)
                dc_u = abs(x - ch_x)
                if dc_u < 8.5:
                    h -= 5.8 * (1.0 - smoothstep(2.2, 7.8, dc_u))

            # Mid-tier cascade ledge & plunge pool bowl!
            if d_pool < 1.25:
                pool_z = 0.45 + 2.2 * smoothstep(0.65, 1.15, d_pool)
                h = min(h, pool_z)

            # Outflow stream exiting south (-Y) from the plunge pool
            if y < -14.0:
                out_x = 3.0 * math.sin((y + 14.0) * 0.14)
                do = abs(x - out_x)
                if do < 6.5:
                    h = min(h, 0.75 + 2.0 * smoothstep(2.0, 6.0, do))

            # Stratified horizontal rock steps
            h += 1.4 * math.sin(h * 0.75) * smoothstep(4.0, 12.0, h) * 0.45
            h += 1.6 * (ridged_fbm(Vector((x * 0.08, y * 0.08, 4.1)), octaves=3) - 0.45) * smoothstep(3.0, 16.0, h)
            H[j, i] = -2.2 + (max(0.15, h) + 2.2) * m

    H = run_erosion(H, cell_size_m=size_x / nx, num_droplets=10000, thermal_iters=6, talus_deg=38.0, seed=606)
    H = np.where(H < 0.0, -2.2, H)
    obj = heightmap_to_closed_mesh("SM_Temperate_Waterfall", H, size_x, size_y, base_z=-4.0)

    # Undercut grotto behind the main waterfall sheet via Boolean!
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=1.0, location=(0.0, 1.5, 6.5))
    gro = bpy.context.active_object
    gro.scale = (9.5, 6.5, 6.0)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bmod = obj.modifiers.new(name="Grotto", type='BOOLEAN')
    bmod.operation = 'DIFFERENCE'; bmod.object = gro; bmod.solver = 'FLOAT'
    try:
        bpy.ops.object.modifier_apply(modifier=bmod.name)
    except Exception:
        obj.modifiers.remove(bmod)
    bpy.data.objects.remove(gro, do_unlink=True)

    # Add wet-sculpted splash boulders around plunge pool & sculpted falling water ribbons!
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    rng = random.Random(616)
    for k in range(22):
        ang_b = rng.uniform(-math.pi * 0.9, -math.pi * 0.1)
        rb = rng.uniform(9.5, 16.5)
        bx, by = rb * math.cos(ang_b), -8.0 + rb * math.sin(ang_b) * 0.85
        if abs(bx) < 3.5 and by < -16.0:
            continue
        sz_b = rng.uniform(1.3, 3.4)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz_b * 1.2, sz_b, sz_b * 0.72, rng.uniform(0, math.tau),
                           rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), bx, by, 1.2 + sz_b * 0.2, k * 23 + 9)
        tm = bpy.data.meshes.new("_wb"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)

    # Sculpted falling water curtain (3 thick organic streams plunging from upper lip -> mid-ledge -> pool!)
    for sx_w, sw_w, z_top, y_top, y_bot in (
        (-2.2, 2.2, 26.0, 9.5, -2.5),
        ( 0.8, 2.8, 26.2, 9.5, -3.2),
        ( 3.6, 1.6, 25.5, 9.0, -2.0),
    ):
        wpts = []
        wrads = []
        for s in range(9):
            ft = s / 8.0
            wy = y_top + (y_bot - y_top) * (ft ** 0.72)
            wz = z_top * (1.0 - ft ** 1.65) + 0.6
            wx = sx_w + 0.45 * math.sin(ft * math.pi * 2.0)
            wpts.append(Vector((wx, wy, wz)))
            wrads.append(sw_w * (0.52 + 0.28 * ft))
        add_tube(bm, wpts, wrads, segs=8)

    bm.to_mesh(obj.data); bm.free()
    voxel_remesh_and_trim(obj, voxel_size=0.58, z_cut=-0.8, smooth_iters=0)

    def fall_disp(co, n):
        crag = ridged_fbm(co * 0.14 + Vector((3.2, 1.4, 5.1)), octaves=3) - 0.45
        return n * (0.75 * crag) * (0.25 + 0.75 * (1.0 - abs(n.z))) * smoothstep(2.0, 10.0, co.z)

    displace_3d(obj, fall_disp)
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_FALLS)
    return obj


# ============================================================
# 7. CAVES (76m x 64m karst limestone hill with 13m x 8.5m main cavern!)
#    - Layered limestone bluff / hillside with bold overhanging rock brow
#    - Deep dark main cave arch (13m wide x 8.5m tall x 28m deep chamber!)
#    - Secondary side fissure entrance + stalactite teeth on the upper arch lip
#    - Screes & cleaved collapse boulders flanking the cave mouth
# ============================================================
def build_caves():
    nx, ny = 175, 150
    size_x, size_y = 76.0, 64.0
    H = np.full((ny, nx), -2.2, dtype=np.float64)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            ang = math.atan2(y, x)
            er = math.hypot(x / 34.0, y / 28.0) / (1.0 + 0.14 * math.sin(3 * ang - 0.5) + 0.08 * math.cos(2 * ang + 0.8))
            m = 1.0 - smoothstep(0.70, 0.98, er)
            if m <= 1e-4:
                continue

            # Asymmetric limestone bluff rising sharply at y = -8..+4 to a 26m terraced karst crown
            front_steep = smoothstep(-14.0, -2.0, y + 3.0 * math.sin(x * 0.09))
            back_slope = 1.0 - smoothstep(8.0, 27.0, y)
            side_taper = 1.0 - smoothstep(18.0, 32.0, abs(x))
            h = 27.0 * front_steep * (0.25 + 0.75 * back_slope) * (0.18 + 0.82 * side_taper)
            # Layered karst limestone steps!
            h += 1.6 * math.sin(h * 0.55) * smoothstep(3.0, 12.0, h) * 0.5
            h += 2.4 * (ridged_fbm(Vector((x * 0.075, y * 0.075, 2.2)), octaves=3) - 0.42) * smoothstep(2.0, 10.0, h)
            # Keep a flat walkable approach apron in front of the cave mouth (y < -10)
            if y < -9.0 and abs(x) < 12.0:
                h = min(h, 1.2 + 2.0 * smoothstep(6.0, 12.0, abs(x)))
            H[j, i] = -2.2 + (max(0.15, h) + 2.2) * m

    H = run_erosion(H, cell_size_m=size_x / nx, num_droplets=8000, thermal_iters=5, talus_deg=37.0, seed=707)
    H = np.where(H < 0.0, -2.2, H)
    obj = heightmap_to_closed_mesh("SM_Temperate_Caves", H, size_x, size_y, base_z=-4.0)

    # Boolean-carve MAIN CAVERN (13m wide x 8.5m tall x 28m deep!) + secondary side fissure!
    cutters = []
    # Main cave tunnel arch
    cbm = bmesh.new()
    segs = 22
    fv, mv, bv = [], [], []
    for s in range(segs):
        a = math.pi * s / (segs - 1)
        rx = 6.8 * math.cos(a)
        rz = 8.4 * (math.sin(a) ** 0.78) * (1.0 + 0.16 * math.cos(a - 0.4))
        fv.append(cbm.verts.new((rx - 1.5, -18.0, rz)))
        mv.append(cbm.verts.new((rx * 1.15 - 0.5, -2.0, rz * 1.05)))
        bv.append(cbm.verts.new((rx * 0.85 + 2.5,  14.0, rz * 0.78)))
    for arr, yv, xoff, xs in ((fv, -18.0, -1.5, 6.8), (mv, -2.0, -0.5, 7.8), (bv, 14.0, 2.5, 5.8)):
        arr.extend([cbm.verts.new((-xs + xoff, yv, -2.5)), cbm.verts.new((xs + xoff, yv, -2.5))])
    nf = len(fv)
    for k in range(nf):
        kn = (k + 1) % nf
        cbm.faces.new((fv[k], fv[kn], mv[kn], mv[k]))
        cbm.faces.new((mv[k], mv[kn], bv[kn], bv[k]))
    cbm.faces.new(fv); cbm.faces.new(bv[::-1])
    bmesh.ops.recalc_face_normals(cbm, faces=cbm.faces)
    cm = bpy.data.meshes.new("_mcave"); cbm.to_mesh(cm); cbm.free()
    cobj = bpy.data.objects.new("_mcave", cm)
    bpy.context.collection.objects.link(cobj)
    cutters.append(cobj)

    # Secondary narrow karst fissure on the right bluff (+14, -10)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=2.6, depth=20.0, location=(14.5, -4.0, 3.8),
                                        rotation=(math.radians(90.0), 0.0, math.radians(-18.0)))
    fis = bpy.context.active_object
    fis.scale = (0.75, 1.8, 1.0)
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

    # Add overhanging limestone brow slabs, stalactite teeth on arch lip, and collapse boulders!
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    rng = random.Random(717)
    # Stalactite teeth hanging from upper cave arch lip
    for st_x, st_z, st_l in ((-4.2, 7.6, 1.8), (-1.6, 8.6, 2.3), (1.2, 8.2, 1.6), (3.4, 7.0, 1.4)):
        add_tube(bm, [Vector((st_x, -9.2, st_z + 0.6)), Vector((st_x, -9.4, st_z - st_l * 0.55)),
                      Vector((st_x, -9.5, st_z - st_l))], [0.55, 0.30, 0.08], segs=7)
    # Flanking collapse boulders
    for k in range(20):
        side = -1.0 if k % 2 == 0 else 1.0
        bx = side * rng.uniform(7.5, 22.0) + (-1.5 if side < 0 else 0.0)
        by = rng.uniform(-16.5, -6.0)
        sz_b = rng.uniform(1.4, 3.8)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz_b * 1.3, sz_b, sz_b * 0.72, rng.uniform(0, math.tau),
                           rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), bx, by, sz_b * 0.32, k * 29 + 5)
        tm = bpy.data.meshes.new("_cb"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)

    bm.to_mesh(obj.data); bm.free()
    voxel_remesh_and_trim(obj, voxel_size=0.52, z_cut=-0.7, smooth_iters=0)

    def cave_disp(co, n):
        # Keep cave floor flat & walkable, displace limestone cliff face & arch walls
        crag = ridged_fbm(co * 0.16 + Vector((2.5, 6.1, 1.8)), octaves=3) - 0.45
        return n * (0.78 * crag) * (0.20 + 0.80 * (1.0 - abs(n.z))) * smoothstep(1.2, 5.5, co.z)

    displace_3d(obj, cave_disp)
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_CAVE)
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


# Low raking sunlight for crisp shadow readability
bpy.ops.object.light_add(type='SUN', location=(140.0, -160.0, 110.0))
sun = bpy.context.active_object
sun.name = "KeySun"
sun.data.energy = 4.6
sun.data.angle = math.radians(1.5)
sun.rotation_euler = (math.radians(65.0), math.radians(14.0), math.radians(42.0))

world = bpy.context.scene.world
if not world:
    world = bpy.data.worlds.new("StudioWorld")
    bpy.context.scene.world = world
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
    bg.inputs["Strength"].default_value = 0.44

bpy.ops.mesh.primitive_plane_add(size=2400.0, location=(0.0, 0.0, 0.0))
gnd = bpy.context.active_object
gnd.name = "ShowcaseGround"
gnd.data.materials.append(make_clay_mat("Clay_Ground", (0.24, 0.26, 0.28), 0.95))

bpy.ops.object.camera_add(location=(0.0, -100.0, 50.0))
cam = bpy.context.active_object
cam.name = "InspectCamera"
cam.data.clip_end = 6000.0
bpy.context.scene.camera = cam

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 14
scene.cycles.use_denoising = True

human_obj = create_human_ref("Human_180cm", (0, 0, 0))

# (name, builder, stem, hero_cam_loc, hero_tgt, lens, human_loc, ortho_loc, ortho_scale)
specs = [
    ("SM_Temperate_Valleys",     build_valleys,      "v1_valleys",
     ( -18.0, -235.0,  72.0), (  0.0,   0.0, 18.0), 32.0, (  2.0, -78.0, 1.2),
     (   0.0,    0.0, 340.0), 245.0),
    ("SM_Temperate_Forest",      build_forest,       "v1_forest",
     (  18.0,  -62.0,  16.5), (  0.0,   0.0, 10.0), 34.0, (  3.5, -15.5, 0.4),
     (   0.0,    0.0, 120.0),  68.0),
    ("SM_Temperate_FertileLand", build_fertile_land, "v1_fertile",
     (  42.0,  -92.0,  32.0), (  0.0,   0.0,  4.0), 34.0, ( 10.0, -24.0, 1.1),
     (   0.0,    0.0, 160.0), 104.0),
    ("SM_Temperate_River",       build_river,        "v1_river",
     (  28.0, -118.0,  46.0), (  0.0,   0.0,  2.0), 32.0, ( 12.0, -22.0, 3.6),
     (   0.0,    0.0, 200.0), 135.0),
    ("SM_Temperate_LakePond",    build_lakes_ponds,  "v1_lake",
     (  22.0, -112.0,  46.0), (  2.0,  -2.0,  2.5), 32.0, (  8.0, -28.0, 3.0),
     (   0.0,    0.0, 190.0), 125.0),
    ("SM_Temperate_Waterfall",   build_waterfall,    "v1_waterfall",
     (  24.0,  -96.0,  28.0), (  0.0,   2.0, 12.5), 34.0, (  6.5, -24.0, 1.8),
     (   0.0,    0.0, 160.0),  98.0),
    ("SM_Temperate_Caves",       build_caves,        "v1_caves",
     ( -14.0,  -78.0,  16.0), (  0.0,  -2.0,  9.5), 34.0, ( -1.5, -16.5, 0.8),
     (   0.0,    0.0, 140.0),  88.0),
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
    scene.render.resolution_x = 760
    scene.render.resolution_y = 480
    cam.location = cloc
    cam.rotation_euler = (Vector(ctgt) - Vector(cloc)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}_hero.png")
    bpy.ops.render.render(write_still=True)

    # 2) TRUE ORTHOGRAPHIC top-down view (pure (0,0,0) rotation, zero tilt/clipping!)
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = oscale
    scene.render.resolution_x = 340
    scene.render.resolution_y = 240
    cam.location = oloc
    cam.rotation_euler = (0.0, 0.0, 0.0)
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}_top.png")
    bpy.ops.render.render(write_still=True)

    mesh_data = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(mesh_data)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
