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


def add_water_ribbon(bm, pts, widths, thicknesses, seed_v=1):
    """Thin, continuous cascading water ribbon (NOT a solid cylindrical crystalline block!)."""
    rings = []
    segs = 10
    for k, (pt, w, th) in enumerate(zip(pts, widths, thicknesses)):
        tang = (pts[1] - pts[0]).normalized() if k == 0 else ((pts[-1] - pts[-2]).normalized() if k == len(pts) - 1 else (pts[k + 1] - pts[k - 1]).normalized())
        side = Vector((1.0, 0.0, 0.0))
        if abs(tang.dot(side)) > 0.85:
            side = Vector((0.0, 1.0, 0.0))
        u = tang.cross(side).normalized()  # Front-to-back thickness axis
        v = u.cross(tang).normalized()     # Left-to-right width axis
        ring = []
        ft = k / max(1, len(pts) - 1)
        for s in range(segs):
            a = math.tau * s / segs
            # Subtle vertical sheet flutings / cascading ripples
            rip = 1.0 + 0.14 * math.sin(a * 3.0 + ft * 9.0 + seed_v)
            off = v * (math.cos(a) * w * 0.5) + u * (math.sin(a) * th * 0.5 * rip)
            ring.append(bm.verts.new(pt + off))
        rings.append(ring)
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])


def add_lobed_oak_mass(bm, center, base_r, seed_v, spread_x=1.15, height_s=0.88):
    rng = random.Random(seed_v)
    for k in range(3):
        off_c = Vector((rng.uniform(-0.55, 0.55) * spread_x, rng.uniform(-0.55, 0.55), rng.uniform(-0.22, 0.44) * height_s)) * base_r
        r_sub = base_r * rng.uniform(0.55, 0.84)
        tbm = bmesh.new()
        bmesh.ops.create_icosphere(tbm, subdivisions=3, radius=1.0)
        n_off = Vector((rng.uniform(0, 30), rng.uniform(0, 30), rng.uniform(0, 30)))
        for v in tbm.verts:
            n = fbm(v.co * 1.48 + n_off, octaves=3)
            r_m = 0.88 + 0.46 * n
            z_s = v.co.z * (0.46 if v.co.z < 0 else 1.14)
            v.co = center + off_c + Vector((v.co.x * r_sub * spread_x * r_m, v.co.y * r_sub * r_m, z_s * r_sub * height_s * r_m))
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
        wob = 0.76 + 0.44 * abs(math.sin(a * 3.5 + seed_v))
        droop = rng.uniform(-0.38, 0.16)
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
# 1. VALLEYS (v5): Preserve winning layout; soften & vary ridge-to-channel transitions with natural erosion breaks!
# ============================================================
def build_valleys():
    nx, ny = 240, 220
    size_x, size_y = 240.0, 220.0
    H = np.zeros((ny, nx), dtype=np.float64)

    def v_cx(y):
        return 16.0 * math.sin(y * 0.024 + 0.3) - 6.0 * math.cos(y * 0.014)

    draws = [
        ((-98.0,  52.0), (-22.0,  22.0), 16.0, 14.5, (-22.0,  22.0, 1.0,  29.0, 9.2)),
        (( 96.0,  36.0), ( 22.0,   6.0), 15.0, 12.5, ( 22.0,   6.0, -1.0, 27.0, 8.6)),
        ((-92.0, -24.0), (-18.0, -40.0), 15.0, 12.0, (-18.0, -40.0, 1.0, 27.0, 8.0)),
    ]
    # Secondary natural erosion breaks cutting softly across bench risers
    erosion_breaks = [
        ((-64.0, -4.0), (-16.0, -12.0), 9.5, 4.2),
        (( 68.0, -28.0), ( 18.0, -34.0), 10.0, 4.5),
        (( 62.0,  62.0), ( 18.0,  54.0), 9.0, 4.0),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        cx = v_cx(y)
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Subtle organic warp on lateral distance so bench risers undulate naturally
            w_lat = 4.2 * fbm(Vector((x * 0.022, y * 0.022, 0.7)), octaves=2)
            if x < cx:
                ridge_x = cx - 78.0 + 7.5 * math.sin(y * 0.032)
                crest_h = 34.0 + 22.0 * math.exp(-((y - 48.0) / 42.0) ** 2) + 16.0 * math.exp(-((y + 42.0) / 44.0) ** 2)
            else:
                ridge_x = cx + 74.0 - 7.5 * math.cos(y * 0.030)
                crest_h = 26.0 + 16.0 * math.exp(-((y - 38.0) / 40.0) ** 2) + 15.0 * math.exp(-((y + 52.0) / 42.0) ** 2)

            d_fl = max(0.0, abs(x - cx) + w_lat)
            span = max(25.0, abs(ridge_x - cx))
            b1_w = 11.5 + 5.0 * math.sin(y * 0.035 + (0.0 if x < cx else 1.8))
            b2_w = 10.5 + 4.5 * math.cos(y * 0.030 + (1.0 if x < cx else 2.5))
            # Wider, softer riser ramps (varying 8.5-12.5m) so transitions aren't uniformly sharp!
            ramp1 = 9.5 + 2.5 * math.sin(y * 0.04 + 0.6)
            ramp2 = 10.5 + 2.5 * math.cos(y * 0.036 - 0.4)
            r1_start = 14.5
            r1_end = r1_start + ramp1
            r2_start = r1_end + b1_w
            r2_end = r2_start + ramp2
            up_start = r2_end + b2_w

            wall_inner = (2.0
                          + 6.8 * smoothstep(r1_start, r1_end, d_fl)
                          + 7.4 * smoothstep(r2_start, r2_end, d_fl)
                          + max(4.0, crest_h - 16.2) * (smoothstep(up_start, span, d_fl) ** 1.18))
            out_fade = 1.0 - smoothstep(span, span + 42.0, d_fl)
            h = 2.0 + (wall_inner - 2.0) * out_fade
            h += 3.2 * smoothstep(-95.0, 95.0, y) * (1.0 - smoothstep(14.0, 45.0, d_fl))

            for (ax, ay), (bx, by), gw, gd, (fx, fy, fdir, fr, fh) in draws:
                d, t = dist_seg(x, y, ax, ay, bx, by)
                if d < gw:
                    h -= gd * (1.0 - smoothstep(0.0, gw, d)) * smoothstep(0.0, 0.16, t) * (1.0 - smoothstep(0.78, 1.0, t))
                fdx = (x - fx) * fdir
                fdy = y - fy
                if fdx > -4.0 and fdx < fr:
                    fan_r = math.hypot(max(0.0, fdx), fdy)
                    ang_f = abs(math.atan2(fdy, max(0.5, fdx + 3.0)))
                    if fan_r < fr and ang_f < 0.80:
                        cone = fh * ((1.0 - fan_r / fr) ** 1.18) * (1.0 - smoothstep(0.45, 0.80, ang_f))
                        h = max(h, 2.0 + cone)

            for (ax, ay), (bx, by), ew, ed in erosion_breaks:
                d, t = dist_seg(x, y, ax, ay, bx, by)
                if d < ew:
                    h -= ed * (1.0 - smoothstep(0.0, ew, d)) * smoothstep(0.0, 0.2, t) * (1.0 - smoothstep(0.75, 1.0, t))

            d_st = abs(x - (cx + 5.0 * math.sin(y * 0.055)))
            if d_st < 5.5:
                h -= 1.45 * (1.0 - smoothstep(1.2, 5.2, d_st))

            h = max(0.0, h + 3.4 * fbm(Vector((x * 0.026, y * 0.026, 1.4)), octaves=3) * smoothstep(12.0, 32.0, h))
            H[j, i] = h

    H = smooth_outer_feather(H, margin=0.14)
    obj = heightmap_to_mesh("SM_Temperate_Valleys", H, size_x, size_y)
    crisp_shading(obj, sharp_deg=42.0)
    obj.data.materials.append(MAT_VALLEY)
    return obj, None


# ============================================================
# 2. FOREST (v5): Strong canopy silhouette variation (height, spread, asymmetric branching, mixed species)!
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

    # Diverse broadleaf trees: ancient wide-spreading oak, tall narrow beech/poplar, mid crooked oak, young sapling!
    # (tx, ty, height, trunk_r, spread_x, crown_h_scale, n_boughs, seed)
    broadleaf = [
        (-16.5,  5.5, 24.5, 0.96, 1.42, 0.78, 5, 11),  # Ancient wide-spreading patriarch oak
        ( 15.5,  6.5, 21.5, 0.70, 0.84, 1.22, 4, 22),  # Tall upright slender beech/ash silhouette
        (-18.0, -10.5, 14.5, 0.56, 1.15, 0.92, 3, 33), # Shorter young leaning oak
        ( 17.5, -9.5, 18.0, 0.72, 1.32, 0.82, 4, 44),  # Asymmetric wide-crowned mid oak
        ( -2.5, 16.5, 26.5, 0.92, 1.08, 1.06, 5, 55),  # Towering emergent canopy oak
        ( -9.5, 13.0, 12.8, 0.42, 0.78, 1.15, 3, 66),  # Sub-canopy young birch/sapling
    ]
    for tx, ty, th, tr, spx, chs, nb, sd in broadleaf:
        rng = random.Random(sd)
        z0 = gz(tx, ty)
        lx, ly = rng.uniform(-1.8, 1.8), rng.uniform(-1.6, 1.6)
        tr_h = th * rng.uniform(0.34, 0.44)
        pts = [Vector((tx, ty, z0 - 0.5)), Vector((tx + lx * 0.38, ty + ly * 0.38, z0 + tr_h * 0.44)),
               Vector((tx + lx, ty + ly, z0 + tr_h))]
        add_tube(bm, pts, [tr * 1.7, tr * 0.88, tr * 0.56], segs=9)
        for rb in range(5):
            ra = rb * (math.tau / 5.0) + rng.uniform(-0.28, 0.28)
            add_tube(bm, [Vector((tx + math.cos(ra) * tr * 0.3, ty + math.sin(ra) * tr * 0.3, z0 + 1.5)),
                          Vector((tx + math.cos(ra) * tr * 1.8, ty + math.sin(ra) * tr * 1.8, z0 + 0.35)),
                          Vector((tx + math.cos(ra) * tr * 3.2, ty + math.sin(ra) * tr * 3.2, z0 - 0.4))],
                     [tr * 0.42, tr * 0.24, tr * 0.10], segs=6)
        top_p = pts[-1]
        for kb in range(nb):
            ba = kb * (math.tau / nb) + rng.uniform(-0.45, 0.45)
            blen = th * rng.uniform(0.28, 0.48) * (0.85 + 0.22 * spx)
            b_end = top_p + Vector((math.cos(ba) * blen * 0.86, math.sin(ba) * blen * 0.86, blen * rng.uniform(0.45, 0.88) * chs))
            add_tube(bm, [top_p - Vector((0, 0, 0.6)), (top_p + b_end) * 0.5 + Vector((0, 0, 0.9)), b_end],
                     [tr * 0.42, tr * 0.25, tr * 0.12], segs=6)
            add_lobed_oak_mass(bm, b_end + Vector((0, 0, th * 0.04)), th * rng.uniform(0.17, 0.25), sd * 100 + kb, spread_x=spx, height_s=chs)
        add_lobed_oak_mass(bm, top_p + Vector((0, 0, th * 0.38 * chs)), th * 0.22, sd * 100 + 99, spread_x=spx * 0.95, height_s=chs)

    # 4 Conifers with staggered heights (18.5m to 29.5m) breaking up the upper skyline!
    for tx, ty, th, tr, sd in (
        (-22.5, 14.0, 29.5, 0.60, 201),
        ( 21.5, 14.5, 22.0, 0.48, 202),
        (  9.5, 18.5, 26.5, 0.56, 203),
        ( 24.0,  2.5, 18.5, 0.44, 204),
    ):
        z0 = gz(tx, ty)
        add_tube(bm, [Vector((tx, ty, z0 - 0.5)), Vector((tx, ty, z0 + th * 0.45)), Vector((tx, ty, z0 + th * 0.93))],
                 [tr * 1.3, tr * 0.58, 0.06], segs=8)
        for tier in range(11):
            ft = tier / 10.0
            tz = z0 + th * (0.13 + 0.75 * ft)
            rad = th * 0.21 * (1.0 - 0.83 * ft)
            sk_h = th * 0.16 * (1.0 - 0.42 * ft)
            add_conifer_skirt(bm, Vector((tx, ty, tz)), rad, sk_h, sd * 50 + tier)

    rng_s = random.Random(616)
    for k in range(16):
        a = math.tau * k / 16.0 + rng_s.uniform(-0.16, 0.16)
        if -1.95 < a < -1.15:
            continue
        r_sh = 11.2 + rng_s.uniform(-1.5, 2.4)
        bx, by = r_sh * math.cos(a), -3.0 + r_sh * math.sin(a) * 0.92
        sh_r = rng_s.uniform(1.3, 2.4)
        add_lobed_oak_mass(bm, Vector((bx, by, gz(bx, by) + sh_r * 0.85)), sh_r, 700 + k, spread_x=rng_s.uniform(0.9, 1.35))

    add_tube(bm, [Vector((-6.5, -5.0, gz(-6.5, -5.0) + 0.35)), Vector((-2.0, -3.8, gz(-2.0, -3.8) + 0.38)),
                  Vector((1.8, -4.5, gz(1.8, -4.5) + 0.24))], [0.48, 0.38, 0.25], segs=7)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=36.0)
    obj.data.materials.append(MAT_FOREST)
    return obj, None


# ============================================================
# 3. FERTILE LAND (v5 — PRIORITY 1 REWORK!):
# Unmistakable alluvial floodplain: deep meandering stream + blue water ribbon,
# raised natural levees, deep crescent oxbow lake w/ water & scroll-bar island,
# 3 stepped fertile benches + organic meadow hummocks & backslope rock outcrop!
# ============================================================
def build_fertile_land():
    nx, ny = 225, 190
    size_x, size_y = 118.0, 98.0
    H = np.zeros((ny, nx), dtype=np.float64)
    water_z = 2.05

    def stream_y(x):
        return -18.0 + 11.5 * math.sin(x * 0.056 + 0.45) + 4.5 * math.cos(x * 0.098 - 0.5)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # 3 clearly differentiated sweeping alluvial terrace benches!
            line1 =  4.0 + 15.0 * math.sin(x * 0.046 - 0.4)
            line2 = 25.0 - 12.0 * math.sin(x * 0.044 + 0.5) + 4.5 * math.cos(x * 0.026)
            h = 3.2 + 0.015 * (y + 44.0)
            h += 3.8 * smoothstep(line1 - 4.0, line1 + 4.0, y)
            h += 4.6 * smoothstep(line2 - 4.5, line2 + 4.5, y)
            # Rich fertile meadow micro-hummocks & subtle drainage swales (zero sterile flat plane!)
            h += 0.72 * fbm(Vector((x * 0.058, y * 0.058, 3.1)), octaves=3)
            h += 0.35 * fbm(Vector((x * 0.13, y * 0.13, 7.4)), octaves=2)

            # Pronounced meandering alluvial stream + prominent raised natural levees!
            sy = stream_y(x)
            dy_dx = 11.5 * 0.056 * math.cos(x * 0.056 + 0.45) - 4.5 * 0.098 * math.sin(x * 0.098 - 0.5)
            ds = abs(y - sy) / math.hypot(1.0, dy_dx)
            ch_w = 4.2 + 1.6 * math.sin(x * 0.08 + 1.1)
            if ds < ch_w * 3.0:
                # Carve deep stream channel down to z=0.6m (clearly below water_z=2.05m!)
                ch_m = 1.0 - smoothstep(ch_w * 0.55, ch_w * 1.18, ds)
                h = h * (1.0 - ch_m) + 0.65 * ch_m
                # Raised natural alluvial levee banks (+1.35m ridge flanking both sides of stream!)
                h += (1.35 + 0.32 * math.sin(x * 0.09)) * math.exp(-((ds - ch_w * 1.55) / 2.2) ** 2)

            # Deep, unmistakable crescent OXBOW LAKE (-16, +2, radius 15m) with raised central scroll-bar island!
            ox_dx, ox_dy = x + 16.0, y - 2.0
            ox_r = math.hypot(ox_dx, ox_dy)
            ox_a = math.atan2(ox_dy, ox_dx)
            if -0.35 < ox_a < math.pi + 0.35:
                d_ox = abs(ox_r - 15.0)
                end_t = smoothstep(-0.35, 0.38, ox_a) * (1.0 - smoothstep(math.pi - 0.38, math.pi + 0.35, ox_a))
                if d_ox < 7.0:
                    ox_m = (1.0 - smoothstep(2.4, 5.2, d_ox)) * end_t
                    h = h * (1.0 - ox_m) + 0.75 * ox_m
                    # Raised crescent outer rim around the oxbow scar
                    if ox_r > 15.0:
                        h += 1.25 * math.exp(-((d_ox - 5.6) / 1.8) ** 2) * end_t
            # Scroll-bar ridges inside the oxbow loop (classic floodplain geomorphology!)
            if ox_r < 11.5 and ox_dy > -4.0:
                h += 0.95 * math.sin(ox_r * 0.95) * (1.0 - smoothstep(7.5, 11.5, ox_r))

            # Secondary abandoned meander swale on the east bench (+24, +10)
            sw_dx, sw_dy = x - 24.0, y - 10.0
            sw_r = math.hypot(sw_dx, sw_dy)
            sw_a = math.atan2(sw_dy, sw_dx)
            if -math.pi * 0.85 < sw_a < 0.25:
                d_sw = abs(sw_r - 11.0)
                if d_sw < 4.5:
                    h -= 1.35 * (1.0 - smoothstep(1.2, 4.2, d_sw))

            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, margin=0.14)
    obj = heightmap_to_mesh("SM_Temperate_FertileLand", H, size_x, size_y)

    # Add a few grounded mossy field-edge boulders on the upper back bench to anchor scale
    bm = bmesh.new(); bm.from_mesh(obj.data)
    rng = random.Random(319)
    for bx, by, bs in ((-32.0, 26.0, 2.6), (-28.5, 28.0, 1.9), (26.0, 27.5, 2.8), (30.0, 25.0, 2.1)):
        ix = max(0, min(nx - 1, int((bx / size_x + 0.5) * (nx - 1))))
        iy = max(0, min(ny - 1, int((by / size_y + 0.5) * (ny - 1))))
        tbm = bmesh.new()
        make_cleaved_block(tbm, bs * 1.3, bs, bs * 0.65, rng.uniform(0, math.tau),
                           rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), bx, by, float(H[iy, ix]) + bs * 0.15, int(abs(bx) * 13))
        tm = bpy.data.meshes.new("_fb"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()

    crisp_shading(obj, sharp_deg=32.0)
    obj.data.materials.append(MAT_FERTILE)

    # Water plane strictly inside the sunken stream + oxbow lake footprint!
    wbm = bmesh.new()
    for i in range(nx - 1):
        x0 = (i / (nx - 1) - 0.5) * size_x
        x1 = ((i + 1) / (nx - 1) - 0.5) * size_x
        if abs(x0) > size_x * 0.42:
            continue
        s0, s1 = stream_y(x0), stream_y(x1)
        wbm.faces.new((wbm.verts.new((x0, s0 - 6.8, water_z)), wbm.verts.new((x1, s1 - 6.8, water_z)),
                       wbm.verts.new((x1, s1 + 6.8, water_z)), wbm.verts.new((x0, s0 + 6.8, water_z))))
    # Oxbow lake crescent water arc
    segs_ox = 28
    for k in range(segs_ox):
        a0 = 0.05 + (math.pi - 0.10) * (k / segs_ox)
        a1 = 0.05 + (math.pi - 0.10) * ((k + 1) / segs_ox)
        r_in, r_out = 10.8, 19.2
        wbm.faces.new((
            wbm.verts.new((-16.0 + r_in * math.cos(a0),  2.0 + r_in * math.sin(a0),  water_z)),
            wbm.verts.new((-16.0 + r_out * math.cos(a0), 2.0 + r_out * math.sin(a0), water_z)),
            wbm.verts.new((-16.0 + r_out * math.cos(a1), 2.0 + r_out * math.sin(a1), water_z)),
            wbm.verts.new((-16.0 + r_in * math.cos(a1),  2.0 + r_in * math.sin(a1),  water_z)),
        ))
    wm = bpy.data.meshes.new("_fertilewater"); wbm.to_mesh(wm); wbm.free()
    wobj = bpy.data.objects.new("_fertilewater", wm); bpy.context.collection.objects.link(wobj)
    wobj.data.materials.append(MAT_WATER)
    return obj, wobj


# ============================================================
# 4. RIVER (v5): Sharper outer cut-bank profile + subtle scroll-bar height variation along point bars!
# ============================================================
def build_river():
    nx, ny = 220, 165
    size_x, size_y = 135.0, 98.0
    H = np.zeros((ny, nx), dtype=np.float64)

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

            half_w = 6.8 + 2.6 * bend
            # Sharper, steeper outer cut-bank (1.5m horizontal rise -> dramatic cliff face!)
            bank_w = (1.45 if is_outer < 0 else 17.0) * bend + 6.5 * (1.0 - bend)
            bank_h = (6.35 if is_outer < 0 else 3.5) * bend + 4.0 * (1.0 - bend)

            if d_lat < half_w:
                shift = -0.38 * half_w * bend * (1.0 if curv > 0 else -1.0)
                ub = min(1.0, abs(dy - shift) / (half_w * 1.15))
                h = 0.25 + 1.10 * (ub ** 2.0)
            else:
                ub = (d_lat - half_w) / max(bank_w, 1.0)
                # Sharper shoulder on outer cut-bank
                prof_s = (smoothstep(0.0, 1.0, ub) ** 0.72) if is_outer < 0 else smoothstep(0.0, 1.0, ub)
                h = 1.35 + (bank_h - 1.35) * prof_s
                # Prominent crescent gravel point bar + subtle scroll-bar ridge undulation!
                if is_outer > 0 and bend > 0.25:
                    scroll = 1.0 + 0.26 * math.sin(ub * 11.0 + x * 0.06)
                    h += 1.25 * bend * scroll * math.exp(-((ub - 0.28) / 0.22) ** 2)
                h += 0.45 * fbm(Vector((x * 0.055, y * 0.055, 4.1)), octaves=3) * smoothstep(0.25, 1.0, ub)

            fy = 1.0 - quintic(0.72, 1.0, abs(y) / (size_y * 0.5))
            H[j, i] = max(0.0, h * fy)

    obj = heightmap_to_mesh("SM_Temperate_River", H, size_x, size_y)
    crisp_shading(obj, sharp_deg=28.0)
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
# 5. LAKES / PONDS (v5): More distinct shoreline elevation changes (rocky bluffs/berms around peninsulas & water edges)!
# ============================================================
def build_lakes_ponds():
    nx, ny = 220, 185
    size_x, size_y = 120.0, 100.0
    H = np.zeros((ny, nx), dtype=np.float64)
    water_z = 2.40

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # More distinct shoreline bluff & rolling lakeside knolls
            ground = (4.8
                      + 7.8 * smoothstep(2.0, 34.0, y) * smoothstep(20.0, -34.0, x)
                      + 3.6 * smoothstep(-35.0, -14.0, y) * smoothstep(-10.0, 38.0, x)
                      + 1.15 * fbm(Vector((x * 0.048, y * 0.048, 2.1)), octaves=3))

            wx = x + 10.5 * fbm(Vector((x * 0.042, y * 0.042, 1.3)), octaves=3)
            wy = y + 10.5 * fbm(Vector((x * 0.042 + 4.7, y * 0.042 - 2.3, 2.7)), octaves=3)

            dl = math.hypot((wx + 15.0) / 29.0, (wy + 2.0) / 18.0)
            dp = math.hypot((wx - 30.0) / 14.5, (wy - 5.0) / 10.5)
            d_link, _ = dist_seg(wx, wy, 19.0, 3.0, 6.0, -1.0)
            d_in, _   = dist_seg(wx, wy, 54.0, 18.0, 38.0, 9.0)
            d_out, _  = dist_seg(wx, wy, -34.0, -12.0, -56.0, -24.0)

            h = ground
            for d_b in (dl, dp):
                if d_b < 1.28:
                    # Steeper shoreline bank step (0.85..1.14) + low coastal berm right above the waterline!
                    bz = 0.40 + 1.50 * smoothstep(0.42, 0.72, d_b) + (ground - 1.90) * smoothstep(0.84, 1.14, d_b)
                    bz += 1.45 * math.exp(-((d_b - 1.12) / 0.10) ** 2) * (0.5 + 0.5 * math.sin(x * 0.09 + y * 0.07))
                    h = min(h, bz)
            for d_c in (d_link, d_in, d_out):
                if d_c < 4.5:
                    cz = 1.45 + (ground - 1.45) * smoothstep(1.6, 4.0, d_c)
                    h = min(h, cz)

            # Distinct elevated rocky peninsula headland with craggy spine rising 5.5m above the water!
            d_pen, t_pen = dist_seg(wx, wy, -2.0, 22.0, -12.0, -1.0)
            pen_w = 8.8 * ((1.0 - t_pen) ** 0.75) + 2.0
            if d_pen < pen_w * 1.35:
                pen_h = (7.8 * (1.0 - 0.42 * t_pen)) * (1.0 - smoothstep(pen_w * 0.25, pen_w * 1.22, d_pen))
                h = max(h, pen_h)

            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, margin=0.14)
    obj = heightmap_to_mesh("SM_Temperate_LakePond", H, size_x, size_y)
    crisp_shading(obj, sharp_deg=32.0)
    obj.data.materials.append(MAT_LAKE)

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, water_z))
    wobj = bpy.context.active_object
    wobj.scale = (size_x * 0.76, size_y * 0.68, 1.0)
    wobj.data.materials.append(MAT_WATER)
    return obj, wobj


# ============================================================
# 6. WATERFALL (v5 — PRIORITY 2 VISUAL REFINEMENT!):
# Thin, continuous cascading water RIBBONS with clear air-gap separation from the rock + plunge splash rings!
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

            l1 = 8.0 * smoothstep(-7.5, -4.5, wy)
            l2 = 11.0 * smoothstep(2.0, 4.8, wy + 2.2 * math.sin(x * 0.09))
            l3 = 10.0 * smoothstep(11.0, 13.8, wy - 1.8 * math.cos(x * 0.08))
            flank = (22.0 * asym_h * smoothstep(12.0, 21.0, abs(x + 2.0))
                     * smoothstep(-22.0, 6.0, wy) * (1.0 - smoothstep(28.0, 42.0, abs(x))))
            h = max(2.2 + (l1 + l2 + l3) * asym_h, 2.2 + flank)

            if y > 4.0:
                dc = abs((x + 2.0) - 2.0 * math.sin(y * 0.09))
                if dc < 8.0:
                    h -= 8.8 * (1.0 - smoothstep(2.8, 7.2, dc))

            wx_p = x + 3.5 * fbm(Vector((x * 0.09, y * 0.09, 1.5)), octaves=2)
            wy_p = y + 3.5 * fbm(Vector((x * 0.09 + 3.1, y * 0.09, 2.4)), octaves=2)
            d_pool = math.hypot((wx_p + 2.0) / 12.5, (wy_p + 11.0) / 10.0)
            if d_pool < 1.25:
                h = min(h, 0.35 + 2.1 * smoothstep(0.58, 1.18, d_pool))
            if y < -16.0:
                do = abs((x + 2.0) - 3.0 * math.sin((y + 16.0) * 0.11))
                if do < 7.0:
                    h = min(h, 0.65 + 1.8 * smoothstep(2.4, 6.4, do))

            h += 1.0 * math.sin(h * 1.1) * smoothstep(4.0, 12.0, h)
            h += 1.4 * (ridged_fbm(Vector((x * 0.08, y * 0.08, 3.1)), octaves=3) - 0.45) * smoothstep(4.0, 18.0, h)
            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, margin=0.14)
    obj = heightmap_to_closed_mesh("SM_Temperate_Waterfall", H, size_x, size_y, base_z=-3.5)

    # Deeper undercut grotto behind the falls so the water ribbons clearly separate from the dark rock behind!
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(-2.0, 2.0, 7.5))
    gro = bpy.context.active_object; gro.scale = (24.0, 13.5, 11.0)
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

    # THIN, CONTINUOUS CASCADING WATER RIBBONS (clear separation from undercut cliff, zero crystalline blocks!)
    wbm = bmesh.new()
    bmesh.ops.create_circle(wbm, cap_ends=True, segments=36, radius=13.5, matrix=Matrix.Translation((-2.0, -11.0, 1.50)))
    # Shallow thin feeder stream sheet gliding over the lip
    add_water_ribbon(wbm,
                     [Vector((-1.5, 32.0, 21.8)), Vector((-2.0, 22.0, 21.6)), Vector((-2.0, 13.5, 21.2))],
                     [5.2, 5.8, 6.4], [0.45, 0.45, 0.42], seed_v=10)
    # 3 thin, graceful, parabolic free-falling water ribbons arcing outward into the plunge pool!
    for idx_r, (x0, x1, w0, w1, arc_out) in enumerate((
        (-4.5, -6.2, 1.5, 2.6, 17.5),
        (-1.8, -1.6, 2.5, 3.8, 19.2),
        ( 1.2,  2.8, 1.2, 2.1, 16.8),
    )):
        pts, widths, thks = [], [], []
        for s in range(18):
            ft = s / 17.0
            px = x0 + (x1 - x0) * (ft ** 1.12) + 0.25 * math.sin(ft * 6.0 + idx_r)
            py = 13.5 - arc_out * (ft ** 0.65)   # Graceful parabolic projection clear of the cliff!
            pz = 21.2 - 19.8 * (ft ** 1.80)      # Smooth gravity drop into pool!
            pts.append(Vector((px, py, pz)))
            widths.append(w0 + (w1 - w0) * (ft ** 0.9))
            thks.append(0.38 - 0.14 * ft)        # Thin flowing sheet (0.38m -> 0.24m), NOT a chunky cylinder!
        add_water_ribbon(wbm, pts, widths, thks, seed_v=idx_r * 7 + 3)
        # Subtle concentric splash/ripple ring where ribbon impacts the plunge pool
        bmesh.ops.create_circle(wbm, cap_ends=True, segments=20, radius=w1 * 0.82,
                                matrix=Matrix.Translation((x1, 13.5 - arc_out, 1.58)))

    wm = bpy.data.meshes.new("_fwater"); wbm.to_mesh(wm); wbm.free()
    wobj = bpy.data.objects.new("_fwater", wm); bpy.context.collection.objects.link(wobj)
    for p in wm.polygons:
        p.use_smooth = True
    wobj.data.materials.append(MAT_WATER)
    return obj, wobj


# ============================================================
# 7. CAVES (v5): Varied overhanging ledges, jagged irregular cave-mouth edges, differentiated flanking rock formations!
# ============================================================
def build_caves():
    nx, ny = 185, 160
    size_x, size_y = 82.0, 70.0
    H = np.zeros((ny, nx), dtype=np.float64)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            front = smoothstep(-16.0, -3.5, y + 4.2 * math.sin(x * 0.09 + 0.3))
            back = 1.0 - smoothstep(10.0, 31.0, y)
            side = 1.0 - smoothstep(19.0, 36.0, abs(x))
            # Asymmetric stepped twin-crag summit silhouette (breaks up uniform mound!)
            twin_crag = (0.78 + 0.36 * math.exp(-((x + 11.0) / 13.0) ** 2)
                         + 0.24 * math.exp(-((x - 14.0) / 10.0) ** 2)
                         - 0.22 * math.exp(-((x - 2.0) / 7.5) ** 2))
            h = 27.5 * twin_crag * front * (0.20 + 0.80 * back) * (0.15 + 0.85 * side)
            h += 4.2 * fbm(Vector((x * 0.055, y * 0.055, 2.8)), octaves=3) * smoothstep(6.0, 18.0, h)
            if y < -10.0 and abs(x) < 13.0:
                h = min(h, 0.35 + 1.6 * smoothstep(7.0, 13.0, abs(x)))
            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, margin=0.14)
    obj = heightmap_to_closed_mesh("SM_Temperate_Caves", H, size_x, size_y, base_z=-4.0)

    # Jagged irregular cave mouth cutter (asymmetric jagged limestone teeth & stepped arch!)
    cutters = []
    cbm = bmesh.new()
    prof = [(-7.2, 0.1), (-6.4, 2.4), (-5.2, 4.6), (-4.4, 6.4), (-2.6, 8.2),
            (-0.8, 9.4), (1.0, 8.1), (2.4, 7.2), (4.4, 5.2), (5.8, 2.6), (5.6, 0.1)]
    fv = [cbm.verts.new((px - 2.0, -19.5, pz)) for px, pz in prof]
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

    # Differentiated flanking karst rock formations + grounded collapse talus
    bm = bmesh.new(); bm.from_mesh(obj.data)
    rng = random.Random(747)
    # 2 bold detached flanking karst outcrop pillars (breaks up uniform mound silhouette!)
    for ox, oy, oz, sx, sy, sz, sd in (
        (-25.0, -10.0, 4.8, 9.5, 7.5, 11.5, 901),
        ( 24.5,  -8.0, 3.8, 8.2, 6.8,  9.2, 902),
    ):
        tbm = bmesh.new()
        make_cleaved_block(tbm, sx, sy, sz, rng.uniform(-0.4, 0.4), rng.uniform(-0.18, 0.18), rng.uniform(-0.18, 0.18), ox, oy, oz, sd)
        tm = bpy.data.meshes.new("_ko"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)

    for k in range(22):
        side = -1.0 if k % 2 == 0 else 1.0
        bx = side * rng.uniform(5.8, 18.5) + (-2.0 if side < 0 else 0.0)
        by = rng.uniform(-16.5, -7.5)
        sz_b = rng.uniform(1.5, 3.7)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz_b * 1.35, sz_b, sz_b * 0.72, rng.uniform(0, math.tau),
                           rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35), bx, by, sz_b * 0.28, k * 31 + 13)
        tm = bpy.data.meshes.new("_cb"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bm.to_mesh(obj.data); bm.free()

    voxel_remesh_and_trim(obj, voxel_size=0.52, z_cut=-1.6, smooth_iters=0)

    def cave_disp(co, n):
        # Multiple staggered overhanging limestone bedding brows (at z=10.4m & z=17.2m) + jagged mouth edges!
        front_m = smoothstep(-18.5, -5.5, co.y) * (1.0 - smoothstep(-2.5, 3.0, co.y))
        ov1 = -2.6 * math.exp(-((co.z - 10.4) / 2.0) ** 2) * (0.65 + 0.55 * math.sin(co.x * 0.14 + 0.5))
        ov2 = -2.2 * math.exp(-((co.z - 17.2) / 2.4) ** 2) * (0.60 + 0.55 * math.cos(co.x * 0.11 - 0.8))
        crag = (ridged_fbm(co * 0.16 + Vector((2.5, 6.1, 1.8)), octaves=3) - 0.45) * 1.05
        return Vector((0.0, (ov1 + ov2) * front_m, 0.0)) + n * crag * (0.22 + 0.78 * (1.0 - abs(n.z))) * smoothstep(1.0, 4.2, co.z)

    displace_3d(obj, cave_disp)
    crisp_shading(obj, sharp_deg=25.0)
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
    ("SM_Temperate_Valleys",     build_valleys,      "v5_valleys",
     ( -14.0, -210.0,  62.0), (  0.0, -10.0, 18.0), 32.0, (  2.0, -68.0, 2.2), (0.0, 0.0, 350.0), 260.0),
    ("SM_Temperate_Forest",      build_forest,       "v5_forest",
     (  14.0,  -58.0,  16.0), (  0.0,   2.0, 10.0), 34.0, (  0.0,  -6.0, 0.8), (0.0, 0.0, 120.0),  74.0),
    ("SM_Temperate_FertileLand", build_fertile_land, "v5_fertile",
     (  24.0,  -92.0,  40.0), ( -2.0,   0.0,  3.2), 34.0, (  4.0, -28.0, 3.2), (0.0, 0.0, 178.0), 128.0),
    ("SM_Temperate_River",       build_river,        "v5_river",
     ( -48.0, -102.0,  44.0), (  0.0,   4.0,  2.5), 32.0, ( -4.0, -18.0, 3.8), (0.0, 0.0, 210.0), 148.0),
    ("SM_Temperate_LakePond",    build_lakes_ponds,  "v5_lake",
     (  18.0, -110.0,  56.0), (  0.0,   0.0,  2.5), 32.0, ( 12.0, -30.0, 4.7), (0.0, 0.0, 200.0), 136.0),
    ("SM_Temperate_Waterfall",   build_waterfall,    "v5_waterfall",
     (  22.0,  -94.0,  28.0), ( -2.0,   2.0, 12.0), 34.0, (  6.5, -26.0, 1.8), (0.0, 0.0, 165.0), 104.0),
    ("SM_Temperate_Caves",       build_caves,        "v5_caves",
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
