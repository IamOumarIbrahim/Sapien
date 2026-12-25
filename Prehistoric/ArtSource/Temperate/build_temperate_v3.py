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
MAT_RIVER   = make_clay_mat("Clay_River",   (0.49, 0.52, 0.54), 0.80)
MAT_LAKE    = make_clay_mat("Clay_Lake",    (0.48, 0.53, 0.55), 0.80)
MAT_WATER   = make_clay_mat("Clay_Water",   (0.30, 0.42, 0.50), 0.16)
MAT_FALLS   = make_clay_mat("Clay_Falls",   (0.47, 0.47, 0.49), 0.84)
MAT_CAVE    = make_clay_mat("Clay_Cave",    (0.53, 0.51, 0.47), 0.87)
MAT_HUMAN   = make_clay_mat("Human_Scale",  (0.98, 0.08, 0.06), 0.35)


def fbm(p, octaves=4, lacunarity=2.03, gain=0.5):
    amp, freq, total, norm = 0.5, 1.0, 0.0, 0.0
    c, s = math.cos(0.63), math.sin(0.63)
    q = p.copy()
    for _ in range(octaves):
        total += amp * noise.noise(q * freq)
        norm += amp
        freq *= lacunarity
        amp *= gain
        q = Vector((q.x * c - q.y * s, q.x * s + q.y * c, q.z))
    return total / max(norm, 1e-6)


def ridged_fbm(p, octaves=4, lacunarity=2.10, gain=0.52):
    amp, freq, total, weight, norm = 0.5, 1.0, 0.0, 1.0, 0.0
    c, s = math.cos(0.57), math.sin(0.57)
    q = p.copy()
    for _ in range(octaves):
        n = 1.0 - abs(noise.noise(q * freq))
        n = n * n * weight
        weight = max(0.0, min(1.0, n * 1.85))
        total += n * amp
        norm += amp
        freq *= lacunarity
        amp *= gain
        q = Vector((q.x * c - q.y * s, q.x * s + q.y * c, q.z))
    return total / max(norm, 1e-6)


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def quintic(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def dist_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-9:
        return math.hypot(px - ax, py - ay), 0.0
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy)), t


def smooth_outer_feather(H, margin=0.18, keep_x_open=False):
    ny, nx = H.shape
    ys = np.linspace(-1.0, 1.0, ny)[:, None]
    xs = np.linspace(-1.0, 1.0, nx)[None, :]
    ty = np.clip((np.abs(ys) - (1.0 - margin)) / margin, 0.0, 1.0)
    wy = 1.0 - ty * ty * ty * (ty * (ty * 6.0 - 15.0) + 10.0)
    if keep_x_open:
        return H * wy
    tx = np.clip((np.abs(xs) - (1.0 - margin)) / margin, 0.0, 1.0)
    wx = 1.0 - tx * tx * tx * (tx * (tx * 6.0 - 15.0) + 10.0)
    return H * (wx * wy)


def heightmap_to_mesh(name, H, size_x, size_y):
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


def voxel_remesh_and_trim(obj, voxel_size, z_cut=-1.2, smooth_iters=0):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    dx, dy, dz = obj.dimensions
    safe_voxel = max(voxel_size, (max(1.0, dx * dy * dz) / 5_000_000.0) ** (1.0 / 3.0))
    print(f"  Remeshing {obj.name}: dims=({dx:.1f},{dy:.1f},{dz:.1f}), voxel={safe_voxel:.3f}", flush=True)
    rem = obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    rem.mode = 'VOXEL'; rem.voxel_size = safe_voxel; rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)
    if smooth_iters > 0:
        sm = obj.modifiers.new(name="Smooth", type='SMOOTH')
        sm.factor = 0.25; sm.iterations = smooth_iters
        bpy.ops.object.modifier_apply(modifier=sm.name)
    bm = bmesh.new(); bm.from_mesh(obj.data)
    to_del = [f for f in bm.faces if max(v.co.z for v in f.verts) < z_cut]
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context='FACES')
    unused = [v for v in bm.verts if not v.link_faces]
    if unused:
        bmesh.ops.delete(bm, geom=unused, context='VERTS')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()


def displace_3d(obj, fn):
    bm = bmesh.new(); bm.from_mesh(obj.data); bm.normal_update()
    new_cos = [v.co + fn(v.co, v.normal) if v.co.z > 0.2 else v.co.copy() for v in bm.verts]
    for v, co in zip(bm.verts, new_cos):
        v.co = co
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()


def crisp_shading(obj, sharp_deg=32.0):
    mesh = obj.data
    for p in mesh.polygons:
        p.use_smooth = True
    bm = bmesh.new(); bm.from_mesh(mesh)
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


def add_organic_canopy(bm, center, rx, ry, rz, seed_v):
    """Large organic irregular oak foliage mass (subdiv 3 smooth billow, NOT faceted pebble!)."""
    tbm = bmesh.new()
    bmesh.ops.create_icosphere(tbm, subdivisions=3, radius=1.0)
    rng = random.Random(seed_v)
    off = Vector((rng.uniform(0, 30), rng.uniform(0, 30), rng.uniform(0, 30)))
    for v in tbm.verts:
        n1 = fbm(v.co * 1.15 + off, octaves=3)
        n2 = fbm(v.co * 2.6 + off * 1.7, octaves=2)
        r_m = 0.95 + 0.34 * n1 + 0.14 * n2
        z_s = v.co.z * (0.55 if v.co.z < 0 else 1.05)
        v.co = center + Vector((v.co.x * rx * r_m, v.co.y * ry * r_m, z_s * rz * r_m))
    tm = bpy.data.meshes.new("_oc"); tbm.to_mesh(tm); tbm.free()
    bm.from_mesh(tm); bpy.data.meshes.remove(tm)


def add_conifer_skirt(bm, center, rad, height, seed_v):
    """Overlapping drooping conical conifer bough skirt with jagged droop tips (zero flat discs!)."""
    tbm = bmesh.new()
    segs = 14
    top_v = tbm.verts.new(center + Vector((0, 0, height)))
    mid_ring, bot_ring = [], []
    rng = random.Random(seed_v)
    for s in range(segs):
        a = math.tau * s / segs
        wob = 0.80 + 0.40 * abs(math.sin(a * 3.5 + seed_v))
        droop = rng.uniform(-0.25, 0.25)
        mid_ring.append(tbm.verts.new(center + Vector((math.cos(a) * rad * 0.52, math.sin(a) * rad * 0.52, height * 0.48))))
        bot_ring.append(tbm.verts.new(center + Vector((math.cos(a) * rad * wob, math.sin(a) * rad * wob, droop))))
    bot_c = tbm.verts.new(center + Vector((0, 0, height * 0.15)))
    for s in range(segs):
        sn = (s + 1) % segs
        tbm.faces.new((top_v, mid_ring[s], mid_ring[sn]))
        tbm.faces.new((mid_ring[s], bot_ring[s], bot_ring[sn], mid_ring[sn]))
        tbm.faces.new((bot_c, bot_ring[sn], bot_ring[s]))
    bmesh.ops.recalc_face_normals(tbm, faces=tbm.faces)
    tm = bpy.data.meshes.new("_cs"); tbm.to_mesh(tm); tbm.free()
    bm.from_mesh(tm); bpy.data.meshes.remove(tm)


# ============================================================
# 1. VALLEYS: 2 crisp FLAT 10m alluvial terrace benches along >75% of valley + 4 proud convex debris fans!
# ============================================================
def build_valleys():
    nx, ny = 220, 200
    size_x, size_y = 240.0, 220.0
    H = np.zeros((ny, nx), dtype=np.float64)

    def v_cx(y):
        return 18.0 * math.sin(y * 0.025 + 0.3) - 6.0 * math.cos(y * 0.015)

    draws = [
        ((-98.0,  55.0), (-26.0,  22.0), 14.0, 14.0, (-22.0,  22.0, 24.0, 7.5)),
        (( 96.0,  40.0), ( 26.0,   8.0), 13.0, 12.0, ( 22.0,   8.0, 22.0, 6.8)),
        ((-94.0, -16.0), (-20.0, -34.0), 13.0, 11.5, (-16.0, -34.0, 22.0, 6.5)),
        (( 92.0, -30.0), ( 22.0, -52.0), 13.0, 11.0, ( 18.0, -52.0, 20.0, 6.0)),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        cx = v_cx(y)
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            if x < cx:
                ridge_x = cx - 78.0 + 8.0 * math.sin(y * 0.036)
                crest_h = max(32.0, 56.0 * math.exp(-((y - 52.0) / 36.0) ** 2)
                              + 48.0 * math.exp(-((y + 4.0) / 32.0) ** 2)
                              + 50.0 * math.exp(-((y + 60.0) / 34.0) ** 2))
            else:
                ridge_x = cx + 74.0 - 8.0 * math.cos(y * 0.032)
                crest_h = max(25.0, 41.0 * math.exp(-((y - 44.0) / 34.0) ** 2)
                              + 35.0 * math.exp(-((y + 12.0) / 30.0) ** 2)
                              + 43.0 * math.exp(-((y + 64.0) / 34.0) ** 2))

            d_fl = abs(x - cx)
            span = abs(ridge_x - cx)
            if d_fl < span:
                # Piecewise-stepped profile: flat valley floor (0-16m) -> riser 1 -> FLAT 11m Bench 1 (20-31m)
                # -> riser 2 -> FLAT 10m Bench 2 (37-47m) -> upper mountain wall to crest!
                if d_fl < 16.0:
                    h = 2.0
                elif d_fl < 32.0:
                    h = 2.0 + 7.5 * smoothstep(16.0, 21.0, d_fl)
                elif d_fl < 49.0:
                    h = 9.5 + 8.0 * smoothstep(32.0, 38.0, d_fl)
                else:
                    u_up = (d_fl - 49.0) / max(1.0, span - 49.0)
                    h = 17.5 + max(4.0, crest_h - 17.5) * (smoothstep(0.0, 1.0, u_up) ** 1.15)
            else:
                u_out = abs(x - ridge_x) / 42.0
                h = 2.0 + crest_h * (1.0 - smoothstep(0.0, 1.0, u_out))

            h += 3.5 * smoothstep(-95.0, 95.0, y) * (1.0 - smoothstep(14.0, 45.0, d_fl))

            # Proud convex debris fans + carved draws
            for (ax, ay), (bx, by), gw, gd, (fx, fy, fr, fh) in draws:
                df = math.hypot(x - fx, y - fy)
                if df < fr:
                    h = max(h, 2.0 + fh * ((1.0 - df / fr) ** 1.15))
                d, t = dist_seg(x, y, ax, ay, bx, by)
                if d < gw:
                    h -= gd * max(0.0, 1.0 - d / gw) * smoothstep(0.0, 0.14, t) * (1.0 - smoothstep(0.84, 1.0, t))

            # Valley stream
            d_st = abs(x - (cx + 5.0 * math.sin(y * 0.06)))
            if d_st < 5.0:
                h -= 1.6 * (1.0 - smoothstep(1.2, 4.8, d_st))

            rel = fbm(Vector((x * 0.028, y * 0.028, 1.4)), octaves=3)
            # Keep terrace benches crisp (less noise on flat treads, more crag on upper slopes!)
            h = max(0.0, h + rel * 3.8 * smoothstep(16.0, 32.0, h))
            H[j, i] = h

    H = smooth_outer_feather(H, margin=0.14)
    obj = heightmap_to_mesh("SM_Temperate_Valleys", H, size_x, size_y)
    crisp_shading(obj, sharp_deg=34.0)
    obj.data.materials.append(MAT_VALLEY)
    return obj, None


# ============================================================
# 2. FOREST: Open 17m clearing ringed by dense shrubs, 3-5 LARGE organic oak masses w/ entering branches, drooping conical conifers!
# ============================================================
def build_forest():
    nx, ny = 120, 110
    size_x, size_y = 64.0, 58.0
    H = np.zeros((ny, nx), dtype=np.float64)
    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            h = 1.2 + 0.95 * fbm(Vector((x * 0.06, y * 0.06, 2.2)), octaves=3)
            dc = math.hypot(x / 11.5, (y + 3.0) / 10.5)
            h -= 0.55 * (1.0 - smoothstep(0.45, 1.1, dc))
            H[j, i] = max(0.0, h)
    H = smooth_outer_feather(H, margin=0.16)
    obj = heightmap_to_mesh("SM_Temperate_Forest", H, size_x, size_y)
    bm = bmesh.new(); bm.from_mesh(obj.data)

    def gz(x, y):
        ix = max(0, min(nx - 1, int((x / size_x + 0.5) * (nx - 1))))
        iy = max(0, min(ny - 1, int((y / size_y + 0.5) * (ny - 1))))
        return float(H[iy, ix])

    # 5 Mature Oaks positioned outside the 17m central clearing (radius > 11.5m from (0,-3))
    oaks = [(-15.5, 5.5, 22.0, 0.85, 11), (15.0, 6.5, 20.5, 0.78, 22), (-17.5, -10.5, 17.5, 0.68, 33),
            (16.5, -9.5, 18.0, 0.70, 44), (-2.0, 15.5, 23.5, 0.90, 55)]
    for tx, ty, th, tr, sd in oaks:
        rng = random.Random(sd)
        z0 = gz(tx, ty)
        lx, ly = rng.uniform(-1.4, 1.4), rng.uniform(-1.4, 1.4)
        tr_h = th * 0.40
        pts = [Vector((tx, ty, z0 - 0.5)), Vector((tx + lx * 0.35, ty + ly * 0.35, z0 + tr_h * 0.4)),
               Vector((tx + lx, ty + ly, z0 + tr_h))]
        add_tube(bm, pts, [tr * 1.6, tr * 0.88, tr * 0.58], segs=9)
        for rb in range(5):
            ra = rb * (math.tau / 5.0) + rng.uniform(-0.25, 0.25)
            add_tube(bm, [Vector((tx + math.cos(ra) * tr * 0.3, ty + math.sin(ra) * tr * 0.3, z0 + 1.5)),
                          Vector((tx + math.cos(ra) * tr * 1.8, ty + math.sin(ra) * tr * 1.8, z0 + 0.35)),
                          Vector((tx + math.cos(ra) * tr * 3.2, ty + math.sin(ra) * tr * 3.2, z0 - 0.4))],
                     [tr * 0.42, tr * 0.24, tr * 0.10], segs=6)
        top_p = pts[-1]
        # 4 large irregular billowing canopy masses with primary limbs visibly entering them!
        for kb in range(4):
            ba = kb * (math.tau / 4.0) + rng.uniform(-0.35, 0.35)
            blen = th * rng.uniform(0.32, 0.42)
            b_end = top_p + Vector((math.cos(ba) * blen * 0.85, math.sin(ba) * blen * 0.85, blen * rng.uniform(0.55, 0.82)))
            add_tube(bm, [top_p - Vector((0, 0, 0.6)), (top_p + b_end) * 0.5 + Vector((0, 0, 0.8)), b_end],
                     [tr * 0.42, tr * 0.25, tr * 0.12], segs=6)
            cr = th * rng.uniform(0.18, 0.23)
            add_organic_canopy(bm, b_end + Vector((0, 0, cr * 0.25)), cr * 1.25, cr * 1.15, cr * 0.82, sd * 100 + kb)
        add_organic_canopy(bm, top_p + Vector((0, 0, th * 0.38)), th * 0.23, th * 0.21, th * 0.17, sd * 100 + 99)

    # 3 Tall Drooping Spire Conifers (overlapping conical bough skirts + pointed leader — ZERO detached discs!)
    for tx, ty, th, tr, sd in ((-21.0, 14.0, 26.0, 0.55, 201), (20.5, 14.5, 24.0, 0.52, 202), (9.5, 18.0, 27.0, 0.58, 203)):
        z0 = gz(tx, ty)
        add_tube(bm, [Vector((tx, ty, z0 - 0.5)), Vector((tx, ty, z0 + th * 0.5)), Vector((tx, ty, z0 + th * 0.96))],
                 [tr * 1.3, tr * 0.58, 0.06], segs=8)
        for tier in range(7):
            ft = tier / 6.0
            tz = z0 + th * (0.18 + 0.68 * ft)
            rad = th * 0.23 * (1.0 - 0.78 * ft)
            add_conifer_skirt(bm, Vector((tx, ty, tz)), rad, th * 0.18 * (1.0 - 0.5 * ft), sd * 50 + tier)

    # Dense shrub ring bordering the 17m central clearing (clearly readable in top-down!)
    for k in range(22):
        a = math.tau * k / 22.0 + 0.12 * math.sin(k * 2.3)
        r_sh = 10.2 + 2.4 * math.sin(k * 1.9)
        if -1.9 < a < -1.1:  # Leave front entry path open for the viewer!
            continue
        bx, by = r_sh * math.cos(a), -3.0 + r_sh * math.sin(a) * 0.92
        add_organic_canopy(bm, Vector((bx, by, gz(bx, by) + 0.75)), 1.6, 1.4, 1.05, 600 + k)

    # Fallen log & 2 stumps inside clearing edge
    add_tube(bm, [Vector((-6.5, -5.0, gz(-6.5, -5.0) + 0.35)), Vector((-2.0, -3.8, gz(-2.0, -3.8) + 0.38)),
                  Vector((1.8, -4.5, gz(1.8, -4.5) + 0.24))], [0.48, 0.38, 0.25], segs=7)
    for stx, sty, sr in ((5.5, -4.2, 0.52), (-5.2, 2.5, 0.48)):
        z0 = gz(stx, sty)
        add_tube(bm, [Vector((stx, sty, z0 - 0.3)), Vector((stx, sty, z0 + 0.95))], [sr * 1.3, sr * 0.9], segs=8)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=34.0)
    obj.data.materials.append(MAT_FOREST)
    return obj, None


# ============================================================
# 3. FERTILE LAND: Non-parallel terrace risers (1 pinch + 1 broad lobe), SMOOTH spline meandering stream + detached crescent oxbow!
# ============================================================
def build_fertile_land():
    nx, ny = 220, 185
    size_x, size_y = 110.0, 92.0
    H = np.zeros((ny, nx), dtype=np.float64)

    # Smooth continuous spline stream (y(x) = -14 + 9*sin(x*0.075), bend radius ~20m >> 3x channel width!)
    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Non-parallel risers: pinch narrow near x=-15, broad sweeping lobe near x=+18!
            line1 = 2.0 + 11.0 * math.sin(x * 0.042 - 0.3)
            line2 = 24.0 - 8.5 * math.sin(x * 0.045 + 0.5) + 4.0 * math.cos(x * 0.025)
            h = 1.8 + 0.015 * (y + 42.0)
            h += 3.2 * smoothstep(line1 - 4.5, line1 + 4.5, y)
            h += 3.6 * smoothstep(line2 - 4.8, line2 + 4.8, y)
            h += 0.30 * fbm(Vector((x * 0.05, y * 0.05, 3.1)), octaves=3)

            # Smooth sinusoidal meandering stream (ZERO mitred zigzag!)
            sy = -16.0 + 8.5 * math.sin(x * 0.068 + 0.4)
            ds = abs(y - sy) / math.hypot(1.0, 8.5 * 0.068 * math.cos(x * 0.068 + 0.4))
            if ds < 6.5:
                h -= 1.45 * (1.0 - smoothstep(1.5, 4.0, ds))
                h += 0.38 * math.exp(-((ds - 4.6) / 0.9) ** 2)

            # Separate unmistakable CRESCENT OXBOW loop centered at (-14, -4), radius 9m, opening south!
            ox_dx, ox_dy = x + 14.0, y + 4.0
            ox_r = math.hypot(ox_dx, ox_dy)
            ox_a = math.atan2(ox_dy, ox_dx)
            if 0.15 < ox_a < math.pi - 0.15:
                d_ox = abs(ox_r - 9.0)
                end_t = smoothstep(0.15, 0.55, ox_a) * (1.0 - smoothstep(math.pi - 0.55, math.pi - 0.15, ox_a))
                if d_ox < 4.2:
                    h -= 1.25 * (1.0 - smoothstep(1.1, 3.2, d_ox)) * end_t

            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, margin=0.16)
    obj = heightmap_to_mesh("SM_Temperate_FertileLand", H, size_x, size_y)
    crisp_shading(obj, sharp_deg=34.0)
    obj.data.materials.append(MAT_FERTILE)
    return obj, None


# ============================================================
# 4. RIVER: Deep 4m outer cut banks, 6-8° crescent point bars, clean water surface plane, ZERO fluted edge!
# ============================================================
def build_river():
    nx, ny = 220, 165
    size_x, size_y = 130.0, 96.0
    H = np.zeros((ny, nx), dtype=np.float64)

    def r_cy(x):
        return 19.5 * math.sin(x * 0.052)

    def r_curv(x):
        return -19.5 * (0.052 ** 2) * math.sin(x * 0.052)

    water_z = 1.65

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            cy = r_cy(x)
            dy = y - cy
            d_lat = abs(dy)
            curv = r_curv(x)
            is_outer = -1.0 if (dy * curv < 0) else 1.0
            bend = min(1.0, abs(curv) / 0.045)

            half_w = 8.2 + 1.2 * math.sin(x * 0.07)
            bank_w = (2.8 if is_outer < 0 else 15.0) * bend + 7.0 * (1.0 - bend)
            bank_h = (5.4 if is_outer < 0 else 3.2) * bend + 4.0 * (1.0 - bend)

            if d_lat < half_w:
                shift = -0.36 * half_w * bend * (1.0 if curv > 0 else -1.0)
                ub = min(1.0, abs(dy - shift) / (half_w * 1.15))
                h = 0.25 + 1.15 * (ub ** 2.0)
            else:
                ub = (d_lat - half_w) / max(bank_w, 1.0)
                h = 1.40 + (bank_h - 1.40) * smoothstep(0.0, 1.0, ub)
                # Raised crescent gravel point-bar ridge on inner bends!
                if is_outer > 0 and bend > 0.3:
                    h += 0.55 * bend * math.exp(-((ub - 0.32) / 0.18) ** 2)
                h += 0.40 * fbm(Vector((x * 0.055, y * 0.055, 4.1)), octaves=3) * smoothstep(0.25, 1.0, ub)

            # Smooth zero-slope outer Y feathering (zero fluted wall!)
            fy = 1.0 - quintic(0.72, 1.0, abs(y) / (size_y * 0.5))
            H[j, i] = max(0.0, h * fy)

    obj = heightmap_to_mesh("SM_Temperate_River", H, size_x, size_y)
    crisp_shading(obj, sharp_deg=32.0)
    obj.data.materials.append(MAT_RIVER)

    # Flat clay water plane seated strictly inside the carved river channel (proves the meander!)
    wbm = bmesh.new()
    for i in range(nx - 1):
        x0 = (i / (nx - 1) - 0.5) * size_x
        x1 = ((i + 1) / (nx - 1) - 0.5) * size_x
        c0, c1 = r_cy(x0), r_cy(x1)
        v0 = wbm.verts.new((x0, c0 - 11.5, water_z))
        v1 = wbm.verts.new((x1, c1 - 11.5, water_z))
        v2 = wbm.verts.new((x1, c1 + 11.5, water_z))
        v3 = wbm.verts.new((x0, c0 + 11.5, water_z))
        wbm.faces.new((v0, v1, v2, v3))
    wm = bpy.data.meshes.new("_rwater"); wbm.to_mesh(wm); wbm.free()
    wobj = bpy.data.objects.new("_rwater", wm); bpy.context.collection.objects.link(wobj)
    wobj.data.materials.append(MAT_WATER)
    return obj, wobj


# ============================================================
# 5. LAKES / PONDS: Sunken 3.5m basin below level shore, 2 DEEP coves, 18m peninsula, FLAT WATER PLANE, clear inlet/link/outlet!
# ============================================================
def build_lakes_ponds():
    nx, ny = 210, 175
    size_x, size_y = 118.0, 98.0
    H = np.zeros((ny, nx), dtype=np.float64)
    water_z = 2.65

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Flat natural shore at 4.0m rising smoothly to ONE steeper bluff on NW (10.5m)
            ground = 4.2 + 6.2 * smoothstep(2.0, 34.0, y) * smoothstep(18.0, -35.0, x)
            ground += 0.75 * fbm(Vector((x * 0.045, y * 0.045, 2.1)), octaves=3)

            # Main lake basin centered at (-14, -2) + 2 deep carved coves!
            dl = math.hypot((x + 14.0) / 26.0, (y + 2.0) / 20.0)
            dcove1 = math.hypot((x + 34.0) / 11.0, (y - 12.0) / 9.0)   # NW deep cove
            dcove2 = math.hypot((x + 2.0)  / 10.5, (y + 20.0) / 9.5)   # South deep cove
            # Connected pond at (+29, +4)
            dp = math.hypot((x - 29.0) / 14.0, (y - 4.0) / 11.0)
            # Bold 4.5m wide channels: inlet -> pond -> link -> lake -> outlet!
            d_link, _ = dist_seg(x, y, 18.0, 3.0, 6.0, -1.0)
            d_in, _   = dist_seg(x, y, 52.0, 18.0, 38.0, 9.0)
            d_out, _  = dist_seg(x, y, -32.0, -14.0, -54.0, -26.0)

            h = ground
            for d_b in (dl, dcove1, dcove2, dp):
                if d_b < 1.25:
                    bz = 0.45 + 1.65 * smoothstep(0.45, 0.72, d_b) + (ground - 2.10) * smoothstep(0.84, 1.22, d_b)
                    h = min(h, bz)
            for d_c in (d_link, d_in, d_out):
                if d_c < 5.0:
                    cz = 1.60 + (ground - 1.60) * smoothstep(1.8, 4.8, d_c)
                    h = min(h, cz)

            # Prominent 18m LONG rocky peninsula jutting southwest into the main lake!
            d_pen, t_pen = dist_seg(x, y, -2.0, 15.0, -11.0, 0.0)
            pen_w = 5.5 * (1.0 - 0.45 * t_pen)
            if d_pen < pen_w * 1.4:
                h = max(h, 4.8 * (1.0 - smoothstep(pen_w * 0.45, pen_w * 1.35, d_pen)))

            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, margin=0.14)
    obj = heightmap_to_mesh("SM_Temperate_LakePond", H, size_x, size_y)
    crisp_shading(obj, sharp_deg=32.0)
    obj.data.materials.append(MAT_LAKE)

    # Flat clay water plane at z=water_z proving the coves, 18m peninsula, pond & channels!
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, water_z))
    wobj = bpy.context.active_object
    wobj.scale = (size_x * 0.80, size_y * 0.74, 1.0)
    wobj.data.materials.append(MAT_WATER)
    return obj, wobj


# ============================================================
# 6. WATERFALL: ASYMMETRIC natural cliff (left 35% taller, right stepped back), 1 clean waterfall drop (ZERO temple pillars!), 3 uneven horizontal beds, plunge pool w/ water plane!
# ============================================================
def build_waterfall():
    nx, ny = 195, 175
    size_x, size_y = 90.0, 78.0
    H = np.zeros((ny, nx), dtype=np.float64)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # ASYMMETRIC cliff heights: Left wall rises to 33m & juts forward; Right wall is 23m & recessed back!
            asym_h = 1.15 - 0.30 * smoothstep(-18.0, 22.0, x)
            y_shift = -4.5 * smoothstep(-20.0, 24.0, x) + 6.5 * math.exp(-((x + 2.0) / 14.0) ** 2)
            wy = y + y_shift

            # 3 irregular varying-thickness horizontal sedimentary ledges!
            l1 = 7.5 * smoothstep(-7.0, -3.0, wy)
            l2 = 11.5 * smoothstep(2.0, 5.5, wy + 2.0 * math.sin(x * 0.09))
            l3 = 9.5 * smoothstep(11.0, 14.5, wy - 1.5 * math.cos(x * 0.08))
            flank = (21.0 * asym_h * smoothstep(12.0, 22.0, abs(x + 2.0))
                     * smoothstep(-22.0, 6.0, wy) * (1.0 - smoothstep(28.0, 42.0, abs(x))))
            h = max(2.2 + (l1 + l2 + l3) * asym_h, 2.2 + flank)

            # Single dominant asymmetric waterfall lip notch + upper feeder stream at x=-2!
            if y > 4.0:
                dc = abs((x + 2.0) - 2.2 * math.sin(y * 0.09))
                if dc < 8.0:
                    h -= 8.0 * (1.0 - smoothstep(2.5, 7.2, dc))

            # Clean 19m wide plunge pool bowl at (-2, -11) + open outflow stream!
            d_pool = math.hypot((x + 2.0) / 11.5, (y + 11.0) / 10.5)
            if d_pool < 1.25:
                h = min(h, 0.35 + 2.2 * smoothstep(0.62, 1.18, d_pool))
            if y < -16.0:
                do = abs((x + 2.0) - 3.0 * math.sin((y + 16.0) * 0.11))
                if do < 7.0:
                    h = min(h, 0.70 + 1.8 * smoothstep(2.4, 6.4, do))

            h += 1.2 * (ridged_fbm(Vector((x * 0.065, y * 0.065, 3.1)), octaves=3) - 0.45) * smoothstep(4.0, 18.0, h)
            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, margin=0.14)
    obj = heightmap_to_closed_mesh("SM_Temperate_Waterfall", H, size_x, size_y, base_z=-3.5)

    # ONE continuous wide horizontal undercut recessed behind the falls
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-2.0, 1.0, 5.5))
    gro = bpy.context.active_object; gro.scale = (24.0, 10.5, 6.2)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True); bpy.context.view_layer.objects.active = obj
    bmod = obj.modifiers.new(name="Undercut", type='BOOLEAN')
    bmod.operation = 'DIFFERENCE'; bmod.object = gro; bmod.solver = 'FLOAT'
    try:
        bpy.ops.object.modifier_apply(modifier=bmod.name)
    except Exception:
        obj.modifiers.remove(bmod)
    bpy.data.objects.remove(gro, do_unlink=True)

    # Angular splash boulders ringing the plunge pool (no thick temple pillars!)
    bm = bmesh.new(); bm.from_mesh(obj.data)
    rng = random.Random(636)
    for k in range(22):
        ang_b = rng.uniform(-math.pi * 0.90, -math.pi * 0.10)
        rb = rng.uniform(10.0, 15.0)
        bx, by = -2.0 + rb * math.cos(ang_b), -11.0 + rb * math.sin(ang_b) * 0.85
        if abs(bx + 2.0) < 4.0 and by < -17.0:
            continue
        sz_b = rng.uniform(1.4, 3.5)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz_b * 1.25, sz_b, sz_b * 0.70, rng.uniform(0, math.tau),
                           rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), bx, by, 1.3 + sz_b * 0.15, k * 23 + 17)
        tm = bpy.data.meshes.new("_wb"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bm.to_mesh(obj.data); bm.free()

    voxel_remesh_and_trim(obj, voxel_size=0.56, z_cut=-1.0, smooth_iters=0)
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_FALLS)

    # Clean water plane for plunge pool + falling water ribbon sheet (separate glossy water material!)
    wbm = bmesh.new()
    # Plunge pool & outflow water surface at z=1.55
    bmesh.ops.create_circle(wbm, cap_ends=True, segments=28, radius=13.0, matrix=Matrix.Translation((-2.0, -11.0, 1.55)))
    # Falling water sheet curving smoothly from upper lip (-2, 11, 21.5) into plunge pool (-2, -4, 1.5)
    for k_w in range(5):
        ox = -5.0 + k_w * 1.5
        pts = [Vector((ox, 12.5, 22.0)), Vector((ox, 7.0, 18.5)), Vector((ox, 2.5, 11.5)), Vector((ox, -1.8, 5.5)), Vector((ox, -4.5, 1.4))]
        add_tube(wbm, pts, [0.95, 1.05, 1.15, 1.25, 1.45], segs=7)
    wm = bpy.data.meshes.new("_fwater"); wbm.to_mesh(wm); wbm.free()
    wobj = bpy.data.objects.new("_fwater", wm); bpy.context.collection.objects.link(wobj)
    wobj.data.materials.append(MAT_WATER)
    return obj, wobj


# ============================================================
# 7. CAVES: Arched/collapsed asymmetric mouth (NOT rectangular!), full-height tapering joint fissure, solid floor (ZERO top-down void!), broken upper mass!
# ============================================================
def build_caves():
    nx, ny = 180, 155
    size_x, size_y = 82.0, 70.0
    H = np.zeros((ny, nx), dtype=np.float64)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            front = smoothstep(-15.0, -3.0, y + 3.5 * math.sin(x * 0.08))
            back = 1.0 - smoothstep(10.0, 31.0, y)
            side = 1.0 - smoothstep(19.0, 36.0, abs(x))
            h = 27.0 * front * (0.20 + 0.80 * back) * (0.15 + 0.85 * side)
            # Natural irregular karst dome (ZERO uniform contour banding!)
            h += 3.8 * fbm(Vector((x * 0.055, y * 0.055, 2.8)), octaves=3) * smoothstep(6.0, 18.0, h)
            dsink = math.hypot((x - 4.0) / 7.0, (y - 9.0) / 6.0)
            if dsink < 1.2:
                h -= 5.2 * (1.0 - smoothstep(0.3, 1.15, dsink))
            if y < -10.0 and abs(x) < 13.0:
                h = min(h, 0.8 + 1.6 * smoothstep(7.0, 13.0, abs(x)))
            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, margin=0.14)
    obj = heightmap_to_closed_mesh("SM_Temperate_Caves", H, size_x, size_y, base_z=-4.0)

    # Boolean-carve ARCHED asymmetric cavern (sloping roof & angled jambs!) + FULL-HEIGHT tapering vertical joint!
    cutters = []
    cbm = bmesh.new()
    prof = [(-6.8, -0.5), (-6.2, 2.4), (-4.2, 5.8), (-1.2, 8.8), (1.8, 7.6), (4.6, 4.8), (5.8, 1.8), (5.6, -0.5)]
    fv = [cbm.verts.new((px - 2.0, -19.0, pz)) for px, pz in prof]
    mv = [cbm.verts.new((px * 1.10 - 0.8, -2.0, pz * 1.05)) for px, pz in prof]
    bv = [cbm.verts.new((px * 0.80 + 2.5, 14.0, pz * 0.78)) for px, pz in prof]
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

    # Full-height tapering vertical joint crack from brow (z=18) all the way to ground (z=-0.5)!
    fbm_j = bmesh.new()
    jprof = [(-0.9, -0.5), (-0.7, 5.0), (-0.45, 11.0), (-0.15, 17.5), (0.15, 17.5), (0.55, 11.0), (0.85, 5.0), (1.1, -0.5)]
    jfv = [fbm_j.verts.new((13.5 + px, -18.0, pz)) for px, pz in jprof]
    jbv = [fbm_j.verts.new((15.5 + px * 0.7, 4.0, pz)) for px, pz in jprof]
    nj = len(jprof)
    for k in range(nj):
        kn = (k + 1) % nj
        fbm_j.faces.new((jfv[k], jfv[kn], jbv[kn], jbv[k]))
    fbm_j.faces.new(jfv); fbm_j.faces.new(jbv[::-1])
    bmesh.ops.recalc_face_normals(fbm_j, faces=fbm_j.faces)
    jm = bpy.data.meshes.new("_joint"); fbm_j.to_mesh(jm); fbm_j.free()
    jobj = bpy.data.objects.new("_joint", jm); bpy.context.collection.objects.link(jobj)
    cutters.append(jobj)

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

    # Heavy cantilevered brow + collapsed breakdown blocks framing the arched mouth!
    bm = bmesh.new(); bm.from_mesh(obj.data)
    rng = random.Random(737)
    for bx, by, bz, sx, sy, sz, rz in (
        (-5.5, -10.5, 8.8, 7.5, 6.5, 3.2, 0.14),
        ( 0.5, -11.2, 9.8, 8.5, 7.0, 3.6, -0.06),
        ( 5.6, -10.0, 7.2, 6.5, 6.0, 3.0, -0.18),
    ):
        tbm = bmesh.new()
        make_cleaved_block(tbm, sx, sy, sz, rz, rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), bx, by, bz, int(abs(bx * 100) + 11))
        tm = bpy.data.meshes.new("_brow"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    for k in range(22):
        side = -1.0 if k % 2 == 0 else 1.0
        bx = side * rng.uniform(5.8, 19.0) + (-2.0 if side < 0 else 0.0)
        by = rng.uniform(-16.5, -6.5)
        sz_b = rng.uniform(1.6, 4.0)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz_b * 1.35, sz_b, sz_b * 0.72, rng.uniform(0, math.tau),
                           rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), bx, by, sz_b * 0.30, k * 31 + 9)
        tm = bpy.data.meshes.new("_cb"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bm.to_mesh(obj.data); bm.free()

    # Keep z_cut=-1.8 so the cave floor NEVER gets clipped into a black void!
    voxel_remesh_and_trim(obj, voxel_size=0.54, z_cut=-1.8, smooth_iters=0)

    def cave_disp(co, n):
        crag = (ridged_fbm(co * 0.16 + Vector((2.5, 6.1, 1.8)), octaves=3) - 0.45) * 0.90
        return n * crag * (0.20 + 0.80 * (1.0 - abs(n.z))) * smoothstep(1.2, 4.5, co.z)

    displace_3d(obj, cave_disp)
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_CAVE)
    return obj, None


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

bpy.ops.mesh.primitive_plane_add(size=2400.0, location=(0.0, 0.0, -0.05))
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
    ("SM_Temperate_Valleys",     build_valleys,      "v3_valleys",
     ( -18.0, -235.0,  78.0), (  0.0,   0.0, 18.0), 32.0, (  2.0, -45.0, 2.2), (0.0, 0.0, 350.0), 260.0),
    ("SM_Temperate_Forest",      build_forest,       "v3_forest",
     (  14.0,  -58.0,  16.0), (  0.0,   2.0, 10.0), 34.0, (  0.0,  -6.0, 0.8), (0.0, 0.0, 120.0),  72.0),
    ("SM_Temperate_FertileLand", build_fertile_land, "v3_fertile",
     (  28.0,  -95.0,  36.0), (  0.0,   0.0,  3.5), 34.0, (  6.0, -24.0, 1.8), (0.0, 0.0, 170.0), 122.0),
    ("SM_Temperate_River",       build_river,        "v3_river",
     (  20.0, -112.0,  58.0), (  0.0,   0.0,  2.0), 32.0, (  8.0, -22.0, 3.6), (0.0, 0.0, 210.0), 146.0),
    ("SM_Temperate_LakePond",    build_lakes_ponds,  "v3_lake",
     (  18.0, -108.0,  56.0), (  0.0,   0.0,  2.5), 32.0, (  4.0, -26.0, 4.1), (0.0, 0.0, 200.0), 134.0),
    ("SM_Temperate_Waterfall",   build_waterfall,    "v3_waterfall",
     (  22.0,  -94.0,  28.0), ( -2.0,   2.0, 12.0), 34.0, (  5.5, -24.0, 1.8), (0.0, 0.0, 165.0), 104.0),
    ("SM_Temperate_Caves",       build_caves,        "v3_caves",
     ( -12.0,  -78.0,  15.5), (  0.0,  -2.0,  9.0), 34.0, ( -2.0, -16.5, 0.8), (0.0, 0.0, 145.0),  94.0),
]

for name, builder, stem, cloc, ctgt, lens, hloc, oloc, oscale in specs:
    obj, extra_water = builder()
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

    for o in (obj, extra_water):
        if o:
            md = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.meshes.remove(md)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
