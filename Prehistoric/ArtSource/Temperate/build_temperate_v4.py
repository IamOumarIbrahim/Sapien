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
MAT_WATER   = make_clay_mat("Clay_Water",   (0.28, 0.42, 0.52), 0.14)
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
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new(name, mesh); bpy.context.collection.objects.link(obj)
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
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new(name, mesh); bpy.context.collection.objects.link(obj)
    return obj


def voxel_remesh_and_trim(obj, voxel_size, z_cut=-1.8, smooth_iters=0):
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
    new_cos = [v.co + fn(v.co, v.normal) if v.co.z > 0.3 else v.co.copy() for v in bm.verts]
    for v, co in zip(bm.verts, new_cos):
        v.co = co
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()


def crisp_shading(obj, sharp_deg=34.0):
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


def add_lobed_oak_mass(bm, center, base_r, seed_v):
    """Deeply lobed irregular oak crown cluster (3 overlapping offset sub-lobes + deep undercuts — ZERO mushroom caps!)."""
    rng = random.Random(seed_v)
    for k in range(3):
        off_c = Vector((rng.uniform(-0.55, 0.55), rng.uniform(-0.55, 0.55), rng.uniform(-0.22, 0.42))) * base_r
        r_sub = base_r * rng.uniform(0.55, 0.82)
        tbm = bmesh.new()
        bmesh.ops.create_icosphere(tbm, subdivisions=3, radius=1.0)
        n_off = Vector((rng.uniform(0, 30), rng.uniform(0, 30), rng.uniform(0, 30)))
        for v in tbm.verts:
            n = fbm(v.co * 1.45 + n_off, octaves=3)
            r_m = 0.90 + 0.44 * n
            # Deep undercut on bottom, billowing upper lobes
            z_s = v.co.z * (0.48 if v.co.z < 0 else 1.12)
            v.co = center + off_c + Vector((v.co.x * r_sub * 1.15 * r_m, v.co.y * r_sub * r_m, z_s * r_sub * 0.88 * r_m))
        tm = bpy.data.meshes.new("_ol"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)


def add_conifer_skirt(bm, center, rad, height, seed_v):
    tbm = bmesh.new()
    segs = 14
    top_v = tbm.verts.new(center + Vector((0, 0, height)))
    mid_ring, bot_ring = [], []
    rng = random.Random(seed_v)
    for s in range(segs):
        a = math.tau * s / segs
        wob = 0.78 + 0.42 * abs(math.sin(a * 3.5 + seed_v))
        droop = rng.uniform(-0.35, 0.15)
        mid_ring.append(tbm.verts.new(center + Vector((math.cos(a) * rad * 0.55, math.sin(a) * rad * 0.55, height * 0.45))))
        bot_ring.append(tbm.verts.new(center + Vector((math.cos(a) * rad * wob, math.sin(a) * rad * wob, droop))))
    bot_c = tbm.verts.new(center + Vector((0, 0, height * 0.10)))
    for s in range(segs):
        sn = (s + 1) % segs
        tbm.faces.new((top_v, mid_ring[s], mid_ring[sn]))
        tbm.faces.new((mid_ring[s], bot_ring[s], bot_ring[sn], mid_ring[sn]))
        tbm.faces.new((bot_c, bot_ring[sn], bot_ring[s]))
    bmesh.ops.recalc_face_normals(tbm, faces=tbm.faces)
    tm = bpy.data.meshes.new("_cs"); tbm.to_mesh(tm); tbm.free()
    bm.from_mesh(tm); bpy.data.meshes.remove(tm)


# ============================================================
# 1. VALLEYS: Clean smooth varying-width benches (ZERO sawtooth!), triangular debris cones burying lower bench, visible human!
# ============================================================
def build_valleys():
    nx, ny = 240, 220
    size_x, size_y = 240.0, 220.0
    H = np.zeros((ny, nx), dtype=np.float64)

    def v_cx(y):
        return 16.0 * math.sin(y * 0.024 + 0.3) - 6.0 * math.cos(y * 0.014)

    # 3 branching draws with triangular convex debris cones spreading from gully mouth & burying Bench 1!
    draws = [
        ((-98.0,  52.0), (-22.0,  22.0), 15.0, 14.0, (-22.0,  22.0, 1.0,  28.0, 9.5)),
        (( 96.0,  36.0), ( 22.0,   6.0), 14.0, 12.0, ( 22.0,   6.0, -1.0, 26.0, 8.8)),
        ((-92.0, -24.0), (-18.0, -40.0), 14.0, 11.5, (-18.0, -40.0, 1.0, 26.0, 8.2)),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        cx = v_cx(y)
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Smooth continuous asymmetric ridgelines (NO piecewise discontinuity or seam!)
            if x < cx:
                ridge_x = cx - 78.0 + 7.0 * math.sin(y * 0.032)
                crest_h = 34.0 + 22.0 * math.exp(-((y - 48.0) / 42.0) ** 2) + 16.0 * math.exp(-((y + 42.0) / 44.0) ** 2)
            else:
                ridge_x = cx + 74.0 - 7.0 * math.cos(y * 0.030)
                crest_h = 26.0 + 16.0 * math.exp(-((y - 38.0) / 40.0) ** 2) + 15.0 * math.exp(-((y + 52.0) / 42.0) ** 2)

            d_fl = abs(x - cx)
            span = max(25.0, abs(ridge_x - cx))
            # Varying bench widths (smoothly modulated by y so ZERO parallel ribbons!)
            b1_w = 11.0 + 4.5 * math.sin(y * 0.035 + (0.0 if x < cx else 1.8))
            b2_w = 10.0 + 4.0 * math.cos(y * 0.030 + (1.0 if x < cx else 2.5))
            r1_start = 15.0
            r1_end = r1_start + 7.5
            r2_start = r1_end + b1_w
            r2_end = r2_start + 8.0
            up_start = r2_end + b2_w

            # Smooth C2 rising wall -> clean rounded crest -> smooth outer backslope (ZERO seam!)
            wall_inner = (2.0
                          + 7.0 * smoothstep(r1_start, r1_end, d_fl)
                          + 7.5 * smoothstep(r2_start, r2_end, d_fl)
                          + max(4.0, crest_h - 16.5) * (smoothstep(up_start, span, d_fl) ** 1.15))
            out_fade = 1.0 - smoothstep(span, span + 42.0, d_fl)
            h = 2.0 + (wall_inner - 2.0) * out_fade
            h += 3.2 * smoothstep(-95.0, 95.0, y) * (1.0 - smoothstep(14.0, 45.0, d_fl))

            # Carve upper tributary gullies, then build triangular convex alluvial fans spreading onto the floor!
            for (ax, ay), (bx, by), gw, gd, (fx, fy, fdir, fr, fh) in draws:
                d, t = dist_seg(x, y, ax, ay, bx, by)
                if d < gw:
                    h -= gd * (1.0 - smoothstep(0.0, gw, d)) * smoothstep(0.0, 0.16, t) * (1.0 - smoothstep(0.80, 1.0, t))
                # Triangular fan cone spreading toward valley center (fdir = +1 for left bank, -1 for right bank)
                fdx = (x - fx) * fdir
                fdy = y - fy
                if fdx > -4.0 and fdx < fr:
                    fan_r = math.hypot(max(0.0, fdx), fdy)
                    ang_f = abs(math.atan2(fdy, max(0.5, fdx + 3.0)))
                    if fan_r < fr and ang_f < 0.78:
                        cone = fh * ((1.0 - fan_r / fr) ** 1.15) * (1.0 - smoothstep(0.45, 0.78, ang_f))
                        h = max(h, 2.0 + cone)

            # Natural meandering valley floor stream
            d_st = abs(x - (cx + 5.0 * math.sin(y * 0.055)))
            if d_st < 5.0:
                h -= 1.4 * (1.0 - smoothstep(1.2, 4.8, d_st))

            # Smooth 3D relief on upper slopes only (zero sawtooth on benches!)
            h = max(0.0, h + 3.2 * fbm(Vector((x * 0.026, y * 0.026, 1.4)), octaves=3) * smoothstep(16.0, 34.0, h))
            H[j, i] = h

    H = smooth_outer_feather(H, margin=0.14)
    obj = heightmap_to_mesh("SM_Temperate_Valleys", H, size_x, size_y)
    crisp_shading(obj, sharp_deg=38.0)
    obj.data.materials.append(MAT_VALLEY)
    return obj, None


# ============================================================
# 2. FOREST: Deeply lobed oak crowns (ZERO mushroom caps!), 40%-overlapped conifers hiding trunk, tall irregular shrubs!
# ============================================================
def build_forest():
    nx, ny = 120, 110
    size_x, size_y = 66.0, 60.0
    H = np.zeros((ny, nx), dtype=np.float64)
    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            h = 1.2 + 0.9 * fbm(Vector((x * 0.06, y * 0.06, 2.2)), octaves=3)
            dc = math.hypot(x / 12.0, (y + 3.0) / 11.0)
            h -= 0.5 * (1.0 - smoothstep(0.45, 1.1, dc))
            H[j, i] = max(0.0, h)
    H = smooth_outer_feather(H, margin=0.16)
    obj = heightmap_to_mesh("SM_Temperate_Forest", H, size_x, size_y)
    bm = bmesh.new(); bm.from_mesh(obj.data)

    def gz(x, y):
        ix = max(0, min(nx - 1, int((x / size_x + 0.5) * (nx - 1))))
        iy = max(0, min(ny - 1, int((y / size_y + 0.5) * (ny - 1))))
        return float(H[iy, ix])

    # 5 Mature Oaks with deeply lobed irregular crowns & deep undercuts (zero mushroom caps!)
    oaks = [(-16.0, 5.5, 22.0, 0.85, 11), (15.5, 6.5, 20.5, 0.78, 22), (-18.0, -10.5, 17.5, 0.68, 33),
            (17.0, -9.5, 18.0, 0.70, 44), (-2.0, 16.0, 23.5, 0.90, 55)]
    for tx, ty, th, tr, sd in oaks:
        rng = random.Random(sd)
        z0 = gz(tx, ty)
        lx, ly = rng.uniform(-1.3, 1.3), rng.uniform(-1.3, 1.3)
        tr_h = th * 0.38
        pts = [Vector((tx, ty, z0 - 0.5)), Vector((tx + lx * 0.35, ty + ly * 0.35, z0 + tr_h * 0.42)),
               Vector((tx + lx, ty + ly, z0 + tr_h))]
        add_tube(bm, pts, [tr * 1.65, tr * 0.88, tr * 0.58], segs=9)
        for rb in range(5):
            ra = rb * (math.tau / 5.0) + rng.uniform(-0.25, 0.25)
            add_tube(bm, [Vector((tx + math.cos(ra) * tr * 0.3, ty + math.sin(ra) * tr * 0.3, z0 + 1.5)),
                          Vector((tx + math.cos(ra) * tr * 1.8, ty + math.sin(ra) * tr * 1.8, z0 + 0.35)),
                          Vector((tx + math.cos(ra) * tr * 3.2, ty + math.sin(ra) * tr * 3.2, z0 - 0.4))],
                     [tr * 0.42, tr * 0.24, tr * 0.10], segs=6)
        top_p = pts[-1]
        for kb in range(4):
            ba = kb * (math.tau / 4.0) + rng.uniform(-0.4, 0.4)
            blen = th * rng.uniform(0.30, 0.44)
            b_end = top_p + Vector((math.cos(ba) * blen * 0.85, math.sin(ba) * blen * 0.85, blen * rng.uniform(0.52, 0.84)))
            add_tube(bm, [top_p - Vector((0, 0, 0.6)), (top_p + b_end) * 0.5 + Vector((0, 0, 0.8)), b_end],
                     [tr * 0.42, tr * 0.25, tr * 0.12], segs=6)
            add_lobed_oak_mass(bm, b_end + Vector((0, 0, th * 0.05)), th * rng.uniform(0.19, 0.26), sd * 100 + kb)
        add_lobed_oak_mass(bm, top_p + Vector((0, 0, th * 0.36)), th * 0.24, sd * 100 + 99)

    # 3 Tall Dense Conifers: 11 tightly overlapped skirts (45% overlap hiding trunk + seated spire top!)
    for tx, ty, th, tr, sd in ((-22.0, 14.0, 26.0, 0.55, 201), (21.5, 14.5, 24.0, 0.52, 202), (9.5, 18.5, 27.0, 0.58, 203)):
        z0 = gz(tx, ty)
        add_tube(bm, [Vector((tx, ty, z0 - 0.5)), Vector((tx, ty, z0 + th * 0.45)), Vector((tx, ty, z0 + th * 0.92))],
                 [tr * 1.3, tr * 0.58, 0.06], segs=8)
        for tier in range(11):
            ft = tier / 10.0
            tz = z0 + th * (0.14 + 0.74 * ft)
            rad = th * 0.22 * (1.0 - 0.82 * ft)
            sk_h = th * 0.16 * (1.0 - 0.42 * ft)  # Strong 45% vertical overlap!
            add_conifer_skirt(bm, Vector((tx, ty, tz)), rad, sk_h, sd * 50 + tier)

    # Taller irregular woodland shrubs (2.2-3.4m tall multi-lobed, NOT low round boulders!) around the 17m clearing
    rng_s = random.Random(616)
    for k in range(16):
        a = math.tau * k / 16.0 + rng_s.uniform(-0.15, 0.15)
        if -1.95 < a < -1.15:
            continue
        r_sh = 11.2 + rng_s.uniform(-1.5, 2.2)
        bx, by = r_sh * math.cos(a), -3.0 + r_sh * math.sin(a) * 0.92
        sh_r = rng_s.uniform(1.4, 2.3)
        add_lobed_oak_mass(bm, Vector((bx, by, gz(bx, by) + sh_r * 0.85)), sh_r, 700 + k)

    # Fallen log
    add_tube(bm, [Vector((-6.5, -5.0, gz(-6.5, -5.0) + 0.35)), Vector((-2.0, -3.8, gz(-2.0, -3.8) + 0.38)),
                  Vector((1.8, -4.5, gz(1.8, -4.5) + 0.24))], [0.48, 0.38, 0.25], segs=7)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=36.0)
    obj.data.materials.append(MAT_FOREST)
    return obj, None


# ============================================================
# 3. FERTILE LAND: 2x stronger pinch-and-lobe risers, variable-width stream, large shallow recessed oxbow w/ faint tails!
# ============================================================
def build_fertile_land():
    nx, ny = 220, 185
    size_x, size_y = 115.0, 96.0
    H = np.zeros((ny, nx), dtype=np.float64)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # 2x stronger pinch (x=-18) and broad sweeping lobe (x=+22)!
            line1 = 0.0 + 16.0 * math.sin(x * 0.044 - 0.4)
            line2 = 26.0 - 13.0 * math.sin(x * 0.042 + 0.5) + 4.0 * math.cos(x * 0.025)
            h = 1.8 + 0.014 * (y + 44.0)
            h += 3.4 * smoothstep(line1 - 4.5, line1 + 4.5, y)
            h += 3.8 * smoothstep(line2 - 5.0, line2 + 5.0, y)
            h += 0.35 * fbm(Vector((x * 0.055, y * 0.055, 3.1)), octaves=3)

            # Variable-width & variable-bank meandering stream
            sy = -19.0 + 9.0 * math.sin(x * 0.062 + 0.5)
            ds = abs(y - sy) / math.hypot(1.0, 9.0 * 0.062 * math.cos(x * 0.062 + 0.5))
            ch_w = 3.2 + 1.5 * math.sin(x * 0.09 + 1.1)  # Varies width organically!
            if ds < ch_w * 2.2:
                h -= 1.45 * (1.0 - smoothstep(ch_w * 0.45, ch_w * 1.15, ds))
                h += (0.35 + 0.18 * math.sin(x * 0.08)) * math.exp(-((ds - ch_w * 1.35) / 1.0) ** 2)

            # Large shallow recessed crescent oxbow (-18, -3, radius 13m) with faint silted tails pointing back to stream!
            ox_dx, ox_dy = x + 18.0, y + 3.0
            ox_r = math.hypot(ox_dx, ox_dy)
            ox_a = math.atan2(ox_dy, ox_dx)
            if -0.25 < ox_a < math.pi + 0.25:
                d_ox = abs(ox_r - 13.0)
                end_t = smoothstep(-0.25, 0.55, ox_a) * (1.0 - smoothstep(math.pi - 0.55, math.pi + 0.25, ox_a))
                if d_ox < 5.5:
                    h -= 1.15 * (1.0 - smoothstep(1.6, 4.4, d_ox)) * end_t

            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, margin=0.16)
    obj = heightmap_to_mesh("SM_Temperate_FertileLand", H, size_x, size_y)
    crisp_shading(obj, sharp_deg=34.0)
    obj.data.materials.append(MAT_FERTILE)
    return obj, None


# ============================================================
# 4. RIVER: Asymmetric non-sine meander (unequal bend radii, 30% wider at apexes), raised crescent point bars, rotated camera showing 4m cut bank!
# ============================================================
def build_river():
    nx, ny = 220, 165
    size_x, size_y = 135.0, 98.0
    H = np.zeros((ny, nx), dtype=np.float64)

    # Asymmetric compound meander (unequal bend radii & lengths — NOT a sine wave!)
    def r_cy(x):
        return 18.0 * math.sin(x * 0.048 + 0.4) + 7.5 * math.cos(x * 0.088 - 0.6)

    def r_curv(x):
        return -18.0 * (0.048 ** 2) * math.sin(x * 0.048 + 0.4) - 7.5 * (0.088 ** 2) * math.cos(x * 0.088 - 0.6)

    water_z = 1.60

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            cy = r_cy(x)
            dy = y - cy
            d_lat = abs(dy)
            curv = r_curv(x)
            is_outer = -1.0 if (dy * curv < 0) else 1.0
            bend = min(1.0, abs(curv) / 0.055)

            # 30% wider at bend apexes, narrower at crossings!
            half_w = 6.8 + 2.6 * bend
            bank_w = (2.2 if is_outer < 0 else 16.5) * bend + 6.5 * (1.0 - bend)
            bank_h = (5.8 if is_outer < 0 else 3.4) * bend + 4.0 * (1.0 - bend)

            if d_lat < half_w:
                shift = -0.38 * half_w * bend * (1.0 if curv > 0 else -1.0)
                ub = min(1.0, abs(dy - shift) / (half_w * 1.15))
                h = 0.25 + 1.10 * (ub ** 2.0)
            else:
                ub = (d_lat - half_w) / max(bank_w, 1.0)
                h = 1.35 + (bank_h - 1.35) * smoothstep(0.0, 1.0, ub)
                # Prominent raised crescent gravel point bar clearly emerging ABOVE water_z (1.60m -> 2.75m)!
                if is_outer > 0 and bend > 0.25:
                    h += 1.15 * bend * math.exp(-((ub - 0.28) / 0.20) ** 2)
                h += 0.45 * fbm(Vector((x * 0.055, y * 0.055, 4.1)), octaves=3) * smoothstep(0.25, 1.0, ub)

            fy = 1.0 - quintic(0.72, 1.0, abs(y) / (size_y * 0.5))
            H[j, i] = max(0.0, h * fy)

    obj = heightmap_to_mesh("SM_Temperate_River", H, size_x, size_y)
    crisp_shading(obj, sharp_deg=32.0)
    obj.data.materials.append(MAT_RIVER)

    wbm = bmesh.new()
    for i in range(nx - 1):
        x0 = (i / (nx - 1) - 0.5) * size_x
        x1 = ((i + 1) / (nx - 1) - 0.5) * size_x
        c0, c1 = r_cy(x0), r_cy(x1)
        wbm.faces.new((wbm.verts.new((x0, c0 - 11.5, water_z)), wbm.verts.new((x1, c1 - 11.5, water_z)),
                       wbm.verts.new((x1, c1 + 11.5, water_z)), wbm.verts.new((x0, c0 + 11.5, water_z))))
    wm = bpy.data.meshes.new("_rwater"); wbm.to_mesh(wm); wbm.free()
    wobj = bpy.data.objects.new("_rwater", wm); bpy.context.collection.objects.link(wobj)
    wobj.data.materials.append(MAT_WATER)
    return obj, wobj


# ============================================================
# 5. LAKES / PONDS: ONE continuous domain-warped organic shoreline (ZERO merged circles!), seated water below banks, natural tapered peninsula, human on dry shore!
# ============================================================
def build_lakes_ponds():
    nx, ny = 220, 185
    size_x, size_y = 120.0, 100.0
    H = np.zeros((ny, nx), dtype=np.float64)
    water_z = 2.40  # Seated cleanly 1.8m BELOW the 4.2m shoreline banks!

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            ground = 4.4 + 6.5 * smoothstep(4.0, 36.0, y) * smoothstep(18.0, -35.0, x)
            ground += 0.85 * fbm(Vector((x * 0.045, y * 0.045, 2.1)), octaves=3)

            # Domain-warped organic coordinates so the lake & pond are natural sinuous basins (ZERO circles!)
            wx = x + 10.5 * fbm(Vector((x * 0.042, y * 0.042, 1.3)), octaves=3)
            wy = y + 10.5 * fbm(Vector((x * 0.042 + 4.7, y * 0.042 - 2.3, 2.7)), octaves=3)

            # Main elongated organic lake + 1 natural tapered rocky headland jutting from north shore
            dl = math.hypot((wx + 15.0) / 29.0, (wy + 2.0) / 18.0)
            # Connected organic pond
            dp = math.hypot((wx - 30.0) / 14.5, (wy - 5.0) / 10.5)
            # Tapered meandering inlet, connecting creek, and outlet
            d_link, _ = dist_seg(wx, wy, 19.0, 3.0, 6.0, -1.0)
            d_in, _   = dist_seg(wx, wy, 54.0, 18.0, 38.0, 9.0)
            d_out, _  = dist_seg(wx, wy, -34.0, -12.0, -56.0, -24.0)

            h = ground
            for d_b in (dl, dp):
                if d_b < 1.25:
                    bz = 0.40 + 1.50 * smoothstep(0.42, 0.72, d_b) + (ground - 1.90) * smoothstep(0.82, 1.22, d_b)
                    h = min(h, bz)
            for d_c in (d_link, d_in, d_out):
                if d_c < 4.5:
                    cz = 1.45 + (ground - 1.45) * smoothstep(1.6, 4.2, d_c)
                    h = min(h, cz)

            # Naturally tapered rocky peninsula merging seamlessly into the north shore bluff (ZERO capsule slab!)
            d_pen, t_pen = dist_seg(wx, wy, -2.0, 22.0, -12.0, -1.0)
            pen_w = 8.5 * ((1.0 - t_pen) ** 0.75) + 1.8
            if d_pen < pen_w * 1.35:
                pen_h = (5.8 * (1.0 - 0.45 * t_pen)) * (1.0 - smoothstep(pen_w * 0.35, pen_w * 1.3, d_pen))
                h = max(h, pen_h)

            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, margin=0.14)
    obj = heightmap_to_mesh("SM_Temperate_LakePond", H, size_x, size_y)
    crisp_shading(obj, sharp_deg=34.0)
    obj.data.materials.append(MAT_LAKE)

    # Water plane sized strictly inside the sunken basin footprint (zero floating decal over rim!)
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, water_z))
    wobj = bpy.context.active_object
    wobj.scale = (size_x * 0.76, size_y * 0.68, 1.0)
    wobj.data.materials.append(MAT_WATER)
    return obj, wobj


# ============================================================
# 6. WATERFALL: Smooth parabolic arcing water sheet splitting into 3 uneven strands, hard strata cliff ledges, irregular boulder-ringed plunge basin!
# ============================================================
def build_waterfall():
    nx, ny = 200, 180
    size_x, size_y = 92.0, 80.0
    H = np.zeros((ny, nx), dtype=np.float64)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            asym_h = 1.18 - 0.32 * smoothstep(-18.0, 24.0, x)
            y_shift = -5.0 * smoothstep(-20.0, 24.0, x) + 6.0 * math.exp(-((x + 2.0) / 14.0) ** 2)
            wy = y + y_shift

            # 3 crisp HARD sedimentary rock benches
            l1 = 8.0 * smoothstep(-7.5, -4.5, wy)
            l2 = 11.0 * smoothstep(2.0, 4.8, wy + 2.2 * math.sin(x * 0.09))
            l3 = 10.0 * smoothstep(11.0, 13.8, wy - 1.8 * math.cos(x * 0.08))
            flank = (22.0 * asym_h * smoothstep(12.0, 21.0, abs(x + 2.0))
                     * smoothstep(-22.0, 6.0, wy) * (1.0 - smoothstep(28.0, 42.0, abs(x))))
            h = max(2.2 + (l1 + l2 + l3) * asym_h, 2.2 + flank)

            # Deep upper feeder stream leading visibly right to the notched cliff lip!
            if y > 4.0:
                dc = abs((x + 2.0) - 2.0 * math.sin(y * 0.09))
                if dc < 8.0:
                    h -= 8.8 * (1.0 - smoothstep(2.8, 7.2, dc))

            # Irregular domain-warped plunge pool basin (NOT a circle!) + open outflow
            wx_p = x + 3.5 * fbm(Vector((x * 0.09, y * 0.09, 1.5)), octaves=2)
            wy_p = y + 3.5 * fbm(Vector((x * 0.09 + 3.1, y * 0.09, 2.4)), octaves=2)
            d_pool = math.hypot((wx_p + 2.0) / 12.5, (wy_p + 11.0) / 10.0)
            if d_pool < 1.25:
                h = min(h, 0.35 + 2.1 * smoothstep(0.58, 1.18, d_pool))
            if y < -16.0:
                do = abs((x + 2.0) - 3.0 * math.sin((y + 16.0) * 0.11))
                if do < 7.0:
                    h = min(h, 0.65 + 1.8 * smoothstep(2.4, 6.4, do))

            # Crisp horizontal sedimentary strata breaks
            h += 1.0 * math.sin(h * 1.1) * smoothstep(4.0, 12.0, h)
            h += 1.4 * (ridged_fbm(Vector((x * 0.08, y * 0.08, 3.1)), octaves=3) - 0.45) * smoothstep(4.0, 18.0, h)
            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, margin=0.14)
    obj = heightmap_to_closed_mesh("SM_Temperate_Waterfall", H, size_x, size_y, base_z=-3.5)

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

    bm = bmesh.new(); bm.from_mesh(obj.data)
    rng = random.Random(646)
    for k in range(24):
        ang_b = rng.uniform(-math.pi * 0.92, -math.pi * 0.08)
        rb = rng.uniform(10.5, 16.0)
        bx, by = -2.0 + rb * math.cos(ang_b), -11.0 + rb * math.sin(ang_b) * 0.85
        if abs(bx + 2.0) < 4.2 and by < -17.0:
            continue
        sz_b = rng.uniform(1.6, 3.8)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz_b * 1.3, sz_b, sz_b * 0.72, rng.uniform(0, math.tau),
                           rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), bx, by, 1.3 + sz_b * 0.16, k * 23 + 21)
        tm = bpy.data.meshes.new("_wb"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bm.to_mesh(obj.data); bm.free()

    voxel_remesh_and_trim(obj, voxel_size=0.56, z_cut=-1.2, smooth_iters=0)
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_FALLS)

    # Smooth arcing parabolic water curtain splitting into 3 uneven organic strands (ZERO corrugated panel!)
    wbm = bmesh.new()
    # Plunge pool + upper feeder stream water surfaces
    bmesh.ops.create_circle(wbm, cap_ends=True, segments=32, radius=13.5, matrix=Matrix.Translation((-2.0, -11.0, 1.50)))
    # Upper feeder stream ribbon into the lip
    add_tube(wbm, [Vector((-1.5, 32.0, 21.8)), Vector((-2.0, 22.0, 21.6)), Vector((-2.0, 13.0, 21.2))], [2.8, 3.2, 3.5], segs=8)
    # 3 smooth widening parabolic plunging strands arcing outward from the lip into the plunge pool!
    for x0, x1, w0, w1 in ((-4.2, -5.8, 1.2, 2.0), (-1.8, -1.5, 1.8, 2.9), (0.8, 2.4, 0.9, 1.7)):
        pts, rads = [], []
        for s in range(12):
            ft = s / 11.0
            px = x0 + (x1 - x0) * (ft ** 1.1)
            py = 13.0 - 18.0 * (ft ** 0.72)  # Parabolic outward arc!
            pz = 21.2 - 19.8 * (ft ** 1.75)  # Gravity acceleration!
            pts.append(Vector((px, py, pz)))
            rads.append(w0 + (w1 - w0) * ft)
        add_tube(wbm, pts, rads, segs=10)
    wm = bpy.data.meshes.new("_fwater"); wbm.to_mesh(wm); wbm.free()
    wobj = bpy.data.objects.new("_fwater", wm); bpy.context.collection.objects.link(wobj)
    for p in wm.polygons:
        p.use_smooth = True
    wobj.data.materials.append(MAT_WATER)
    return obj, wobj


# ============================================================
# 7. CAVES: Integrated continuous limestone bedding brow (ZERO pasted lintel!), joint crack reaching SKYLINE, blended floor!
# ============================================================
def build_caves():
    nx, ny = 185, 160
    size_x, size_y = 82.0, 70.0
    H = np.zeros((ny, nx), dtype=np.float64)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            front = smoothstep(-16.0, -3.5, y + 3.5 * math.sin(x * 0.08))
            back = 1.0 - smoothstep(10.0, 31.0, y)
            side = 1.0 - smoothstep(19.0, 36.0, abs(x))
            h = 27.5 * front * (0.20 + 0.80 * back) * (0.15 + 0.85 * side)
            # Natural stepped karst summit (NO isolated dark sinkhole pit!)
            h += 3.8 * fbm(Vector((x * 0.055, y * 0.055, 2.8)), octaves=3) * smoothstep(6.0, 18.0, h)
            # Gentle walkable approach floor blending seamlessly into cavern interior
            if y < -10.0 and abs(x) < 13.0:
                h = min(h, 0.35 + 1.6 * smoothstep(7.0, 13.0, abs(x)))
            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, margin=0.14)
    obj = heightmap_to_closed_mesh("SM_Temperate_Caves", H, size_x, size_y, base_z=-4.0)

    # Boolean-carve ARCHED asymmetric cavern + FULL-HEIGHT vertical joint reaching the SKYLINE (z=30)!
    cutters = []
    cbm = bmesh.new()
    prof = [(-6.8, 0.1), (-6.0, 2.6), (-4.0, 6.0), (-1.2, 8.8), (1.8, 7.6), (4.6, 4.6), (5.6, 1.8), (5.4, 0.1)]
    fv = [cbm.verts.new((px - 2.0, -19.0, pz)) for px, pz in prof]
    mv = [cbm.verts.new((px * 1.08 - 0.8, -2.0, pz * 1.04)) for px, pz in prof]
    bv = [cbm.verts.new((px * 0.78 + 2.5, 14.0, pz * 0.78)) for px, pz in prof]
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

    # Full-height tapering vertical joint crack cutting ALL THE WAY UP TO THE SKYLINE (z=30m)!
    fbm_j = bmesh.new()
    jprof = [(-1.0, 0.1), (-0.8, 7.0), (-0.55, 15.0), (-0.25, 29.5), (0.25, 29.5), (0.60, 15.0), (0.90, 7.0), (1.15, 0.1)]
    jfv = [fbm_j.verts.new((13.0 + px, -18.0, pz)) for px, pz in jprof]
    jbv = [fbm_j.verts.new((15.2 + px * 0.7, 5.0, pz)) for px, pz in jprof]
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

    # Collapse talus pile firmly grounded at both jambs (ZERO pasted-on floating lintel!)
    bm = bmesh.new(); bm.from_mesh(obj.data)
    rng = random.Random(747)
    for k in range(20):
        side = -1.0 if k % 2 == 0 else 1.0
        bx = side * rng.uniform(5.6, 17.5) + (-2.0 if side < 0 else 0.0)
        by = rng.uniform(-16.0, -7.5)
        sz_b = rng.uniform(1.5, 3.6)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz_b * 1.35, sz_b, sz_b * 0.72, rng.uniform(0, math.tau),
                           rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), bx, by, sz_b * 0.28, k * 31 + 13)
        tm = bpy.data.meshes.new("_cb"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bm.to_mesh(obj.data); bm.free()

    voxel_remesh_and_trim(obj, voxel_size=0.52, z_cut=-1.6, smooth_iters=0)

    def cave_disp(co, n):
        # Continuous overhanging limestone bedding ledge integrated right into the cliff face!
        overhang = -1.8 * math.exp(-((co.z - 10.2) / 2.2) ** 2) * smoothstep(-18.0, -6.0, co.y) * (1.0 - smoothstep(-3.0, 2.0, co.y))
        crag = (ridged_fbm(co * 0.16 + Vector((2.5, 6.1, 1.8)), octaves=3) - 0.45) * 0.92
        return Vector((0.0, overhang, 0.0)) + n * crag * (0.20 + 0.80 * (1.0 - abs(n.z))) * smoothstep(1.2, 4.5, co.z)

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
sun = bpy.context.active_object; sun.data.energy = 4.6; sun.data.angle = math.radians(1.5)
sun.rotation_euler = (math.radians(65.0), math.radians(14.0), math.radians(42.0))

world = bpy.context.scene.world or bpy.data.worlds.new("StudioWorld")
bpy.context.scene.world = world
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0); bg.inputs["Strength"].default_value = 0.45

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
    ("SM_Temperate_Valleys",     build_valleys,      "v4_valleys",
     ( -14.0, -210.0,  62.0), (  0.0, -10.0, 18.0), 32.0, (  2.0, -68.0, 2.2), (0.0, 0.0, 350.0), 260.0),
    ("SM_Temperate_Forest",      build_forest,       "v4_forest",
     (  14.0,  -58.0,  16.0), (  0.0,   2.0, 10.0), 34.0, (  0.0,  -6.0, 0.8), (0.0, 0.0, 120.0),  74.0),
    ("SM_Temperate_FertileLand", build_fertile_land, "v4_fertile",
     (  28.0,  -95.0,  36.0), (  0.0,   0.0,  3.5), 34.0, (  6.0, -26.0, 1.8), (0.0, 0.0, 175.0), 126.0),
    # Rotated river camera to showcase the 4m outer cut-bank face AND crescent point bar!
    ("SM_Temperate_River",       build_river,        "v4_river",
     ( -48.0, -102.0,  44.0), (  0.0,   4.0,  2.5), 32.0, ( -4.0, -18.0, 3.8), (0.0, 0.0, 210.0), 148.0),
    # Human seated firmly on dry south shore!
    ("SM_Temperate_LakePond",    build_lakes_ponds,  "v4_lake",
     (  18.0, -110.0,  56.0), (  0.0,   0.0,  2.5), 32.0, ( 12.0, -30.0, 4.3), (0.0, 0.0, 200.0), 136.0),
    ("SM_Temperate_Waterfall",   build_waterfall,    "v4_waterfall",
     (  22.0,  -94.0,  28.0), ( -2.0,   2.0, 12.0), 34.0, (  6.5, -26.0, 1.8), (0.0, 0.0, 165.0), 104.0),
    ("SM_Temperate_Caves",       build_caves,        "v4_caves",
     ( -12.0,  -78.0,  15.5), (  0.0,  -2.0,  9.0), 34.0, ( -2.0, -16.5, 0.4), (0.0, 0.0, 145.0),  94.0),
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
            bpy.data.objects.remove(o, do_unlink=True); bpy.data.meshes.remove(md)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
