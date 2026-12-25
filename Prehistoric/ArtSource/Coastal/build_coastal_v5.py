import bpy
import bmesh
import math
import os
import random
import numpy as np
from mathutils import Vector, Matrix, noise

OUT_DIR = "/home/oumar/Sapien/Prehistoric/ArtSource/Coastal"
os.makedirs(OUT_DIR, exist_ok=True)

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)


def make_clay_mat(name, color, roughness=0.80):
    mat = bpy.data.materials.new(name=name)
    mat.use_fake_user = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


MAT_ROCK   = make_clay_mat("Clay_Rock",   (0.48, 0.48, 0.50), 0.85)
MAT_SAND   = make_clay_mat("Clay_Sand",   (0.61, 0.58, 0.50), 0.86)
MAT_DESERT = make_clay_mat("Clay_Desert", (0.63, 0.57, 0.47), 0.88)
MAT_WATER  = make_clay_mat("Clay_Water",  (0.24, 0.40, 0.52), 0.14)
MAT_OCEAN  = make_clay_mat("Clay_Ocean",  (0.25, 0.41, 0.54), 0.16)
MAT_HUMAN  = make_clay_mat("Human_Scale", (0.98, 0.08, 0.06), 0.35)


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


def dist_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-9:
        return math.hypot(px - ax, py - ay), 0.0
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy)), t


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


def crisp_shading(obj, sharp_deg=26.0):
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
               rng.uniform(0.32, 0.54)) for _ in range(5)]
    rot_m = Matrix.Rotation(rot_z, 3, 'Z') @ Matrix.Rotation(tilt_x, 3, 'X') @ Matrix.Rotation(tilt_y, 3, 'Y')
    for v in tbm.verts:
        p = v.co.copy()
        for n, d in planes:
            proj = p.dot(n)
            if proj > d:
                p -= n * (proj - d)
        p = rot_m @ Vector((p.x * sx, p.y * sy, p.z * sz))
        v.co = Vector((p.x + cx, p.y + cy, p.z + cz))


def add_dense_columnar_stack(bm, cx, cy, water_z, radius, max_h, n_cols=34, seed_v=111, peak_off=(2.5, 1.0), add_fallen=True):
    """Dense hexagonal basalt columns with off-center spire, deep silhouette wave-cut notch & fallen horizontal columns at base!"""
    rng = random.Random(seed_v)
    cols = []
    spacing = 1.62
    for gx in range(-6, 7):
        for gy in range(-6, 7):
            ox = (gx + 0.5 * (gy & 1)) * spacing + rng.uniform(-0.22, 0.22)
            oy = gy * spacing * 0.866 + rng.uniform(-0.22, 0.22)
            nd = math.hypot(ox / radius, oy / (radius * 0.78))
            if nd > 1.05:
                continue
            if nd > 0.62 and rng.random() < 0.24:
                continue
            cr = rng.uniform(0.82, 1.32)
            # Off-center tallest spire!
            d_pk = math.hypot(ox - peak_off[0], oy - peak_off[1]) / max(radius * 1.15, 1.0)
            ch = max_h * max(0.28, (1.0 - 0.68 * (d_pk ** 1.25))) * rng.uniform(0.76, 1.06)
            ch = max(water_z + 2.5, ch)
            is_outer = nd > 0.48
            lean = rng.uniform(0.08, 0.16) if (is_outer and rng.random() < 0.20) else rng.uniform(-0.02, 0.02)
            cols.append((ox, oy, cr, ch, is_outer, lean))
    rng.shuffle(cols)
    cols = cols[:n_cols]

    for idx_c, (ox, oy, cr, ch, is_outer, lean) in enumerate(cols):
        tbm = bmesh.new()
        segs = 6
        ang0 = rng.uniform(0.0, math.tau)
        rad_len = max(0.1, math.hypot(ox, oy))
        in_x, in_y = -ox / rad_len, -oy / rad_len
        notch_pull = 1.45 if is_outer else 0.0
        lean_x = (ox / rad_len) * lean
        lean_y = (oy / rad_len) * lean

        z_levels = [
            (0.0,           1.12, 0.0),
            (water_z - 0.4, 1.02, 0.0),
            (water_z + 0.7, 0.76, notch_pull),
            (water_z + 2.1, 0.82, notch_pull * 0.88),
            (water_z + 3.4, 1.05, 0.0),
            (ch * 0.72,     0.98, 0.0),
            (ch,            0.94, 0.0),
        ]
        rings = []
        for zl, sc, pull in z_levels:
            ring = []
            for s in range(segs):
                a = ang0 + math.tau * s / segs
                px = cx + ox + in_x * pull + math.cos(a) * cr * sc + (zl - water_z) * lean_x
                py = cy + oy + in_y * pull + math.sin(a) * cr * sc + (zl - water_z) * lean_y
                pz = zl + (0.45 * math.sin(a + idx_c) if zl == ch else 0.0)
                ring.append(tbm.verts.new((px, py, pz)))
            rings.append(ring)
        for k in range(len(rings) - 1):
            r0, r1 = rings[k], rings[k + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                tbm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
        tbm.faces.new(rings[-1]); tbm.faces.new(rings[0][::-1])
        bmesh.ops.recalc_face_normals(tbm, faces=tbm.faces)
        tm = bpy.data.meshes.new("_col"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)

    # 4 fallen horizontal broken hexagonal basalt columns lying at the stack base!
    if add_fallen:
        for fk in range(4):
            fa = rng.uniform(0, math.tau)
            fr = radius * rng.uniform(0.95, 1.45)
            fx, fy = cx + fr * math.cos(fa), cy + fr * math.sin(fa)
            flen = rng.uniform(4.5, 7.5)
            frad = rng.uniform(0.75, 1.15)
            tbm = bmesh.new()
            bmesh.ops.create_cone(tbm, cap_ends=True, cap_tris=False, segments=6, radius1=frad, radius2=frad * 0.94, depth=flen)
            rot = Matrix.Rotation(rng.uniform(0, math.tau), 4, 'Z') @ Matrix.Rotation(math.radians(rng.uniform(76.0, 94.0)), 4, 'X')
            bmesh.ops.transform(tbm, matrix=Matrix.Translation((fx, fy, water_z + 0.15)) @ rot, verts=tbm.verts)
            tm = bpy.data.meshes.new("_fcol"); tbm.to_mesh(tm); tbm.free()
            bm.from_mesh(tm); bpy.data.meshes.remove(tm)


# ============================================================
# 1. OCEAN (v5):
# - Irregular jagged stepped foreground rock shelf (0.4-0.8m steps, recessed tide pools, ragged edges — ZERO oval disc!)
# - Broken 6-cluster rocky reef arch with real open water gaps (ZERO continuous ring!)
# - Unequal columnar basalt stacks (24m off-center spire vs 12.5m companion) + 4 fallen horizontal columns!
# - 3 crossing domain-warped swell directions killing parallel wave bands!
# ============================================================
def build_ocean():
    nx, ny = 250, 220
    size_x, size_y = 160.0, 140.0
    Hw = np.zeros((ny, nx), dtype=np.float64)
    Hr = np.zeros((ny, nx), dtype=np.float64)
    water_z = 3.20

    # 3 truly crossing swell directions (18 deg, 78 deg, -42 deg) with uneven wavelengths & amplitudes!
    waves = [
        (46.0, 0.72,  18.0, 0.5),
        (31.0, 0.44,  78.0, 1.8),
        (21.5, 0.28, -42.0, 3.2),
        (13.0, 0.14, 126.0, 0.9),
        ( 8.5, 0.08, -82.0, 2.5),
    ]

    # 6 discrete uneven reef clusters replacing the continuous ring!
    reef_clusters = [
        (-42.0,  -2.0, 13.0,  9.0, 1.15),
        (-32.0,  28.0, 11.0,  8.5, 0.95),
        ( -4.0,  36.0, 15.0,  9.5, 1.25),
        ( 28.0,  26.0, 10.5,  8.0, 0.85),
        ( 38.0, -14.0, 12.5,  9.0, 1.10),
        (-28.0, -24.0, 10.0,  7.5, 0.75),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            wx = x + 8.5 * fbm(Vector((x * 0.045, y * 0.045, 1.2)), octaves=3)
            wy = y + 8.5 * fbm(Vector((x * 0.045 + 4.1, y * 0.045 - 2.3, 2.5)), octaves=3)
            bed = 0.5

            # 6 broken jagged reef clusters with real open water gaps between them!
            for rcx, rcy, rrx, rry, rh in reef_clusters:
                dr = math.hypot((wx - rcx) / rrx, (wy - rcy) / rry)
                if dr < 1.35:
                    # Stepped broken rocky cluster
                    t_out = (water_z - 0.6) * (1.0 - smoothstep(0.88, 1.30, dr))
                    t_top = (water_z + rh * (0.7 + 0.5 * ridged_fbm(Vector((x * 0.09, y * 0.09, rcx)), octaves=2))) * (1.0 - smoothstep(0.55, 0.88, dr))
                    bed = max(bed, max(t_out, t_top))

            # Irregular jagged stepped foreground rock shelf (ZERO oval disc!): 0.5m ledges + 2 recessed tide pools!
            d_sh1, _ = dist_seg(wx, wy, -10.0, -26.0, 14.0, -21.0)
            d_sh2, _ = dist_seg(wx, wy,  10.0, -22.0, 18.0, -34.0)
            d_sh = min(d_sh1, d_sh2) + 2.8 * (ridged_fbm(Vector((x * 0.11, y * 0.11, 6.2)), octaves=3) - 0.4)
            if d_sh < 14.0:
                # 3 jagged rock ledges (+0.4m, +1.0m, +1.65m above water)
                s1 = (water_z + 0.45) * (1.0 - smoothstep(9.5, 13.0, d_sh))
                s2 = (water_z + 1.05) * (1.0 - smoothstep(6.2,  8.8, d_sh))
                s3 = (water_z + 1.65) * (1.0 - smoothstep(3.2,  5.5, d_sh))
                shelf_h = max(s1, max(s2, s3))
                # 2 recessed coastal tide pools carved into the rock shelf!
                for tpx, tpy, tpr in ((-3.5, -24.5, 3.2), (9.5, -27.5, 2.8)):
                    dtp = math.hypot(x - tpx, y - tpy)
                    if dtp < tpr:
                        shelf_h -= 1.25 * (1.0 - smoothstep(tpr * 0.45, tpr, dtp))
                bed = max(bed, shelf_h)

            Hr[j, i] = max(0.3, bed)

            # Non-striped crossing ocean swells with domain warp!
            depth = max(0.0, water_z - Hr[j, i])
            damp = smoothstep(0.2, 2.2, depth)
            sw_x = x + 14.0 * fbm(Vector((x * 0.024, y * 0.024, 7.1)), octaves=2)
            sw_y = y + 14.0 * fbm(Vector((x * 0.024 + 3.2, y * 0.024 - 4.1, 8.3)), octaves=2)
            w_sum = 0.0
            for wl, amp, ang_d, ph0 in waves:
                k = math.tau / wl
                ca, sa = math.cos(math.radians(ang_d)), math.sin(math.radians(ang_d))
                ph = k * (sw_x * ca + sw_y * sa) + ph0
                w_sum += amp * (math.sin(ph) + 0.18 * math.sin(2.0 * ph - 0.35))
            ex = smoothstep(0.76, 1.0, abs(x) / (size_x * 0.5))
            ey = smoothstep(0.76, 1.0, abs(y) / (size_y * 0.5))
            Hw[j, i] = water_z + w_sum * (0.18 + 0.82 * damp) * (1.0 - ex) * (1.0 - ey)

    obj = heightmap_to_mesh("SM_Coastal_Ocean", Hr, size_x, size_y)
    bm = bmesh.new(); bm.from_mesh(obj.data)

    # Clearly unequal basalt stacks (24.5m towering spire vs 12.5m lower companion) + 4 fallen horizontal columns!
    add_dense_columnar_stack(bm, -22.0, 14.0, water_z, 9.8, 24.5, n_cols=36, seed_v=111, peak_off=(3.2, 1.8), add_fallen=True)
    add_dense_columnar_stack(bm,  24.0, -4.0, water_z, 6.6, 12.5, n_cols=22, seed_v=222, peak_off=(-2.0, -1.2), add_fallen=True)

    rng = random.Random(101)
    for rcx, rcy, _, _, _ in reef_clusters:
        for k in range(5):
            bx, by = rcx + rng.uniform(-7.0, 7.0), rcy + rng.uniform(-5.5, 5.5)
            sz = rng.uniform(1.8, 3.8)
            tbm = bmesh.new()
            make_cleaved_block(tbm, sz * 1.35, sz, sz * 0.65, rng.uniform(0, math.tau),
                               rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), bx, by, water_z + 0.05, k * 41 + int(abs(rcx)))
            tm = bpy.data.meshes.new("_rb"); tbm.to_mesh(tm); tbm.free()
            bm.from_mesh(tm); bpy.data.meshes.remove(tm)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=24.0)
    obj.data.materials.append(MAT_ROCK)

    wobj = heightmap_to_mesh("_ocean_swells", Hw, size_x, size_y)
    for p in wobj.data.polygons:
        p.use_smooth = True
    wobj.data.materials.append(MAT_OCEAN)
    return obj, wobj, water_z


# ============================================================
# 2. BEACH (v5):
# - Hinterland extends past EVERY camera frustum (ZERO cut-off inland slab edge!)
# - Natural West headland strata (varied thickness/dip, 2 collapsed talus sections, NO smooth plinth lip!)
# - Trumpet/V-shaped blowouts with raised lobes of spilled sand (NOT slots!)
# - Unmistakably readable braided stream with cut banks, visible central sandbar island & delta mouth!
# - Fractured irregular rock on East spur (NO cubes!)
# ============================================================
def build_beach():
    nx, ny = 280, 240
    size_x, size_y = 180.0, 160.0  # Extended hinterland past every camera frustum!
    H = np.zeros((ny, nx), dtype=np.float64)
    water_z = 2.0

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            cusps = 2.6 * math.sin(x * 0.21 + 0.4) + 1.5 * math.cos(x * 0.36 - 0.8)
            shore_y = -24.0 + 18.0 * (((x - 6.0) / 72.0) ** 2) + cusps
            d_land = y - shore_y

            if d_land < 0.0:
                h = max(0.3, water_z + 0.08 * d_land)
            else:
                foreshore = water_z + 0.075 * min(d_land, 22.0)
                berm_step = 0.85 * smoothstep(14.0, 17.0, d_land) * (0.75 + 0.35 * math.sin(x * 0.07 + 0.5))

                # Rolling vegetated-style hinterland bluffs rising smoothly behind the foredunes (no flat cut-off!)
                hinter = smoothstep(38.0, 78.0, d_land) * (5.5 + 3.8 * (0.5 + 0.5 * fbm(Vector((x * 0.025, y * 0.025, 9.1)), octaves=3)))
                # Broken foredune ridge (3.8m) sliced by 3 TRUMPET-SHAPED blowouts with raised depositional sand lobes downwind!
                ridge_env = smoothstep(20.0, 30.0, d_land) * (1.0 - smoothstep(42.0, 56.0, d_land) * 0.55)
                dune_h = (3.8 + 1.1 * fbm(Vector((x * 0.06, y * 0.06, 2.2)), octaves=3)) * ridge_env
                for bx_p, bw_sea, bw_land in ((-20.0, 10.5, 4.5), (5.0, 12.0, 5.5), (26.0, 9.5, 4.0)):
                    # Trumpet flares wide seaward, narrows inland, and spills a raised sand lobe behind it!
                    t_tr = smoothstep(18.0, 44.0, d_land)
                    bw = bw_sea * (1.0 - t_tr) + bw_land * t_tr
                    dv = abs(x - (bx_p + 2.5 * math.sin(y * 0.05)))
                    v_cut = 1.0 - smoothstep(1.2, bw, dv)
                    dune_h *= (1.0 - 0.88 * v_cut)
                    # Raised parabolic sand lobe spilled inland behind each blowout!
                    d_lobe = math.hypot((x - bx_p) / (bw_land * 2.2), (d_land - 46.0) / 10.0)
                    if d_lobe < 1.2:
                        dune_h += 2.2 * (1.0 - smoothstep(0.2, 1.15, d_lobe))
                h = foreshore + berm_step + dune_h + hinter

            # CLEARLY READABLE BRAIDED STREAM with crisp cut banks, raised central sandbar island & flaring delta mouth!
            st_main = 5.0 + 3.8 * math.sin(y * 0.065 + 0.3)
            # Braids around a visible central sandbar island between y=-18 and y=+8
            braid_w = 5.8 * math.sin(smoothstep(-22.0, 14.0, y) * math.pi)
            d_b1 = abs(x - (st_main - braid_w))
            d_b2 = abs(x - (st_main + braid_w * 0.9))
            d_st = min(d_b1, d_b2)
            ch_w = 3.2 + 2.8 * (1.0 - smoothstep(-26.0, -8.0, y))  # Flaring delta mouth into the sea!
            if d_st < ch_w * 1.4 and y > shore_y - 10.0:
                st_m = 1.0 - smoothstep(ch_w * 0.45, ch_w * 1.15, d_st)
                st_bed = water_z - 0.35 + 0.022 * max(0.0, y - shore_y)
                h = h * (1.0 - st_m) + min(h, st_bed) * st_m

            # WEST HEADLAND (21m): Natural varied-dip strata ledges with 2 COLLAPSED TALUS SECTIONS & NO smooth plinth lip!
            d_wr, t_wr = dist_seg(x, y, -48.0, -24.0, -68.0, 74.0)
            wr_w = 10.5 + 14.0 * t_wr + 3.5 * fbm(Vector((x * 0.07, y * 0.07, 1.5)), octaves=2)
            if d_wr < wr_w * 1.45:
                # 2 collapsed cliff sections at t_wr ~ 0.25 and 0.62 slump into gentler scree slopes!
                col_m = max(math.exp(-((t_wr - 0.24) / 0.09) ** 2), math.exp(-((t_wr - 0.60) / 0.10) ** 2))
                edge_in = wr_w * (0.25 - 0.15 * col_m)
                edge_out = wr_w * (0.95 + 0.38 * col_m)
                u_c = 1.0 - smoothstep(edge_in, edge_out, d_wr)
                # Irregular dipping geological strata (NO uniform masonry!)
                dip = 0.06 * y + 2.2 * fbm(Vector((x * 0.05, y * 0.05, 8.2)), octaves=2)
                raw_h = (20.5 + 3.0 * t_wr) * u_c
                bed_step = 4.2 + 0.8 * math.sin(y * 0.08)
                bi = math.floor((raw_h + dip) / bed_step)
                bf = ((raw_h + dip) / bed_step) - bi
                cliff = max(0.0, (bi + smoothstep(0.20, 0.68, bf)) * bed_step - dip) * smoothstep(0.0, 0.18, u_c)
                cliff *= (0.84 + 0.28 * ridged_fbm(Vector((x * 0.08, y * 0.08, 3.1)), octaves=3))
                h = max(h, cliff)

            # EAST HEADLAND (9.5m): Lower broken rocky spur (+52, -4 -> +68, +72) with fractured natural slopes
            d_er, t_er = dist_seg(x, y, 52.0, -4.0, 68.0, 72.0)
            er_w = 8.5 + 10.0 * t_er + 3.0 * fbm(Vector((x * 0.08, y * 0.08, 4.5)), octaves=2)
            if d_er < er_w * 1.40:
                u_e = 1.0 - smoothstep(er_w * 0.22, er_w * 1.08, d_er)
                cliff_e = (9.8 + 3.5 * t_er) * u_e * (0.80 + 0.36 * ridged_fbm(Vector((x * 0.09, y * 0.09, 6.2)), octaves=3))
                h = max(h, cliff_e)

            H[j, i] = max(0.0, h)

    obj = heightmap_to_mesh("SM_Coastal_Beach", H, size_x, size_y)
    bm = bmesh.new(); bm.from_mesh(obj.data)
    # Detached columnar sea stack off the East spur
    add_dense_columnar_stack(bm, 52.0, -24.0, water_z, 5.2, 10.8, n_cols=16, seed_v=414, peak_off=(1.2, 0.5), add_fallen=False)

    # Irregular fractured talus burying the West cliff toe & East spur (NO cubes!)
    rng = random.Random(202)
    for cx, cy, cnt, r_sp in ((-35.0, -14.0, 10, 6.5), (-39.0, 8.0, 9, 6.5), (43.0, -6.0, 9, 6.0)):
        for k in range(cnt):
            bx, by = cx + rng.uniform(-r_sp, r_sp), cy + rng.uniform(-r_sp, r_sp)
            ix = max(0, min(nx - 1, int((bx / size_x + 0.5) * (nx - 1))))
            iy = max(0, min(ny - 1, int((by / size_y + 0.5) * (ny - 1))))
            sz = rng.uniform(1.4, 3.6)
            tbm = bmesh.new()
            make_cleaved_block(tbm, sz * rng.uniform(1.1, 1.6), sz * rng.uniform(0.8, 1.2), sz * rng.uniform(0.5, 0.85),
                               rng.uniform(0, math.tau), rng.uniform(-0.35, 0.35), rng.uniform(-0.35, 0.35),
                               bx, by, float(H[iy, ix]) - sz * 0.18, k * 29 + int(abs(cx)))
            tm = bpy.data.meshes.new("_bb"); tbm.to_mesh(tm); tbm.free()
            bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_SAND)
    return obj, None, water_z


# ============================================================
# 3. ISLANDS (v5):
# - RAZOR-SMOOTH WIDE GENTLY-SLOPED TOMBOLO (300x250 mesh, ZERO sawtooth teeth, ZERO black slit!)
# - Reef arm broken into 5 SEPARATE jagged rocky barrier islets with REAL OPEN WATER GAPS + unmistakable 26m entrance pass!
# - Secondary islet reshaped with irregular bays/buttresses & ENTIRE SE face slumping smoothly into a talus ramp reaching the water!
# - Main peak with 3 crisp radial ridgelines & eroded gullies running down to the shore!
# ============================================================
def build_islands():
    nx, ny = 300, 250
    size_x, size_y = 180.0, 150.0
    H = np.zeros((ny, nx), dtype=np.float64)
    water_z = 2.60

    # 5 completely separate jagged barrier reef islets around the lagoon (real open water gaps, dominant 26m pass on SE!)
    reef_islets = [
        (-65.0,  -4.0, 10.5,  8.5, 4.6, 0.3),
        (-58.0, -28.0, 12.0,  7.5, 4.2, 0.9),
        (-36.0, -44.0, 14.0,  7.2, 4.8, -0.2),
        (-10.0, -46.0, 11.5,  6.8, 3.9, 0.2),
        ( 10.0, -34.0,  8.5,  6.2, 3.8, -0.7),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            wx = x + 6.5 * fbm(Vector((x * 0.032, y * 0.032, 1.2)), octaves=3)
            wy = y + 6.5 * fbm(Vector((x * 0.032 + 4.1, y * 0.032 - 2.3, 2.5)), octaves=3)
            h = 0.4

            # 1. Main Island (-28, +14): Dominant 26m peak + 3 radial ridgelines & eroded gullies running to the shore!
            d_main = math.hypot((wx + 28.0) / 42.0, (wy - 14.0) / 30.0)
            if d_main < 1.25:
                slope_beach = 2.75 + 2.5 * smoothstep(-10.0, 16.0, wy) + 0.45 * fbm(Vector((x * 0.07, y * 0.07, 8.1)), octaves=2)
                bench = slope_beach * (1.0 - smoothstep(0.68, 1.15, d_main))
                # Dominant peak at (-40, +22) with 3 radial spur ridges & carved gullies between them!
                px_m, py_m = wx + 40.0, wy - 22.0
                r_pk = math.hypot(px_m, py_m)
                ang_pk = math.atan2(py_m, px_m)
                # 3 radial ridgelines (east, southwest, northwest) + deep eroded gullies between them!
                radial = 0.72 + 0.36 * math.cos(3.0 * ang_pk - 0.5)
                r_h = 26.5 * ((1.0 - smoothstep(2.0, 38.0, r_pk)) ** 1.35) * radial
                r_h += 1.0 * math.sin(r_h * 1.0) * smoothstep(5.0, 16.0, r_h)
                r_h *= (0.82 + 0.32 * ridged_fbm(Vector((wx * 0.06, wy * 0.06, 3.3)), octaves=3))
                h = max(h, max(bench, r_h))

            # 2. 5 SEPARATE jagged rocky barrier islets enclosing the lagoon (REAL open water gaps, dominant 26m SE entrance pass!)
            for rix, riy, rrx, rry, rih, rot_r in reef_islets:
                ca, sa = math.cos(rot_r), math.sin(rot_r)
                lx = (wx - rix) * ca - (wy - riy) * sa
                ly = (wx - rix) * sa + (wy - riy) * ca
                dr = math.hypot(lx / rrx, ly / rry)
                if dr < 1.25:
                    ih = rih * (1.0 - smoothstep(0.25, 1.15, dr)) * (0.78 + 0.42 * ridged_fbm(Vector((x * 0.10, y * 0.10, rix)), octaves=3))
                    h = max(h, ih)

            # 3. Reshaped Secondary Islet (+44, -4): Irregular bays & rocky buttresses + ENTIRE SE face slumping into talus ramp to water!
            dx2, dy2 = wx - 44.0, wy + 4.0
            ang2 = math.atan2(dy2, dx2)
            # Bays and rocky buttresses modulating the islet radius!
            bay_mod = 1.0 + 0.24 * math.sin(ang2 * 3.0 + 0.6) + 0.14 * math.cos(ang2 * 5.0 - 0.8)
            d_is2 = math.hypot(dx2 / (21.0 * bay_mod), dy2 / (17.5 * bay_mod))
            if d_is2 < 1.30:
                # 10 deg tilted caprock on NW, ENTIRE SE face (dx2 - dy2 > -4) slumping smoothly down to water_z!
                tilt_cap = max(3.5, 12.8 + 0.18 * (dy2 - dx2 * 0.75))
                se_slump = smoothstep(-6.0, 14.0, dx2 - dy2 * 0.85)
                e_in = 0.56 * (1.0 - 0.85 * se_slump)
                e_out = 0.82 + 0.42 * se_slump
                mesa2 = tilt_cap * (1.0 - smoothstep(e_in, e_out, d_is2))
                h = max(h, mesa2)

            # 4. RAZOR-SMOOTH WIDE GENTLY-SLOPED S-CURVE TOMBOLO (ZERO sawtooth teeth, ZERO black slit!)
            if -6.0 <= x <= 32.0:
                t_s = (x + 6.0) / 38.0
                y_tom = 6.0 - 9.0 * t_s + 5.0 * math.sin(t_s * math.tau)
                d_tom_s = abs(y - y_tom)
                # Wide smooth gentle sand slope (16m half-width tapering smoothly well below water_z -> zero jagged waterline!)
                flare = 1.0 + 0.9 * ((2.0 * t_s - 1.0) ** 4)
                hw = 15.0 * flare
                if d_tom_s < hw:
                    u_t = d_tom_s / hw
                    # Smooth cosine-bell cross-section: +0.92m above water at crest, sloping smoothly to -1.2m below water!
                    crest = (water_z - 1.2) + 2.12 * (0.5 * (1.0 + math.cos(u_t * math.pi)))
                    h = max(h, crest)

            H[j, i] = max(0.3, h)

    obj = heightmap_to_mesh("SM_Coastal_Islands", H, size_x, size_y)
    bm = bmesh.new(); bm.from_mesh(obj.data)
    # Blocky talus apron tumbling down the collapsed SE face of the reshaped islet right into the water!
    rng = random.Random(303)
    for k in range(18):
        bx, by = rng.uniform(42.0, 62.0), rng.uniform(-20.0, -2.0)
        ix = max(0, min(nx - 1, int((bx / size_x + 0.5) * (nx - 1))))
        iy = max(0, min(ny - 1, int((by / size_y + 0.5) * (ny - 1))))
        sz = rng.uniform(1.4, 3.3)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz * 1.35, sz, sz * 0.68, rng.uniform(0, math.tau),
                           rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), bx, by, float(H[iy, ix]) - sz * 0.16, k * 23 + 11)
        tm = bpy.data.meshes.new("_ib"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_ROCK)
    return obj, None, water_z


# ============================================================
# 4. DESERT (v5):
# - WILDLY VARIED non-cloned barchan sizes/horns + unmistakable merged compound double-crescent barchanoid!
# - Smooth anti-aliased brinks (ZERO stair-stepping!) + gentle low sand-sheet drifts between dunes!
# - Asymmetric eroded mesa (NO stacked drums/uniform fluting!) with a WIDE WALKABLE 7m CANYON GULLY & sweeping graded talus fan!
# ============================================================
def eval_smooth_barchan(x, y, cx, cy, R_out, height, wind_ang_deg=-45.0, horn_skew=0.22, slip_tan=0.66):
    ca, sa = math.cos(math.radians(-wind_ang_deg)), math.sin(math.radians(-wind_ang_deg))
    lx = (x - cx) * ca - (y - cy) * sa
    ly = (x - cx) * sa + (y - cy) * ca

    ly_s = ly * (1.0 + horn_skew if ly > 0 else 1.0 - horn_skew * 0.65)
    r_out = math.hypot(lx, ly_s)
    if r_out >= R_out:
        return 0.0
    ox = (0.68 + 0.06 * horn_skew) * R_out
    R_in = 0.80 * R_out
    r_in = math.hypot(lx - ox, ly_s - horn_skew * 0.16 * R_out)
    if r_in <= R_in:
        return 0.0

    d_w = R_out - r_out
    d_s = r_in - R_in
    h_wind = d_w * 0.20
    h_slip = d_s * slip_tan
    # Smooth min (polynomial k=0.45) keeps the brink razor-crisp while completely eliminating grid stair-stepping!
    k_sm = 0.45
    h_diff = max(k_sm - abs(h_wind - h_slip), 0.0) / k_sm
    h_raw = min(h_wind, h_slip) - h_diff * h_diff * k_sm * 0.25
    max_raw = (0.88 * R_out) * (0.20 * slip_tan) / (0.20 + slip_tan)
    return max(0.0, min(height, h_raw * (height / max(max_raw, 1e-5))))


def build_desert():
    nx, ny = 320, 280
    size_x, size_y = 160.0, 140.0
    H = np.zeros((ny, nx), dtype=np.float64)

    # Wildly varied sizes (13m to 35m), asymmetric horn skews, and an unmistakable merged compound barchanoid pair!
    barchans = [
        ( 18.0,  14.0, 35.0, 7.6, -46.0,  0.28),  # Giant hero barchan (compound pair A)
        ( 38.0,  -8.0, 24.0, 5.4, -44.0, -0.22),  # Merged compound pair B (overlaps A cleanly!)
        (-22.0, -22.0, 22.0, 4.4, -48.0, -0.30),  # Long-horned asymmetric mid barchan
        (-50.0,  -8.0, 13.0, 2.4, -45.0,  0.20),  # Small fast-moving foreground barchan
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Subtle low sand-sheet drift relief between dunes
            h = 1.2 + 0.42 * fbm(Vector((x * 0.022, y * 0.022, 1.4)), octaves=3)

            for bx, by, br, bh, bang, sk in barchans:
                h = max(h, 1.2 + eval_smooth_barchan(x, y, bx, by, br, bh, bang, horn_skew=sk))

            # Asymmetric jagged sandstone MESA (NO rounded U-plan, NO stacked drums!) + WIDE WALKABLE 7m CANYON GULLY!
            d_m1, _ = dist_seg(x, y, -56.0, 26.0, -18.0, 38.0)
            d_m2, _ = dist_seg(x, y, -32.0, 34.0, -16.0, 14.0)
            d_m = min(d_m1, d_m2) + 4.2 * fbm(Vector((x * 0.065, y * 0.065, 7.1)), octaves=3)
            if d_m < 30.0:
                lv = 2.2 * fbm(Vector((x * 0.09, y * 0.09, 3.3)), octaves=2)
                l_apron = 7.2 * (1.0 - smoothstep(10.5, 29.0, d_m))
                l1 = 11.5 * (1.0 - smoothstep(8.0 + lv * 0.7, 10.6 + lv * 0.7, d_m))
                l2 = 17.5 * (1.0 - smoothstep(5.5 - lv * 0.6,  7.8 - lv * 0.6, d_m))
                l3 = 23.2 * (1.0 - smoothstep(3.2 + lv * 0.4,  4.8 + lv * 0.4, d_m))
                mesa = max(l_apron, l1, l2, l3)

                # WIDE WALKABLE 7m CANYON GULLY slicing cleanly through the center of the mesa (-34, 10 -> -30, 36)!
                d_gully, t_g = dist_seg(x, y, -34.0, 8.0, -29.0, 38.0)
                if d_gully < 8.5:
                    g_cut = 1.0 - smoothstep(2.8, 7.5, d_gully)
                    g_floor = 2.2 + 9.5 * t_g  # Gentle walkable ~18 deg canyon ramp climbing into the mesa!
                    mesa = mesa * (1.0 - g_cut) + min(mesa, g_floor) * g_cut
                h = max(h, 1.2 + max(0.0, mesa))

            ex = smoothstep(0.84, 1.0, abs(x) / (size_x * 0.5))
            ey = smoothstep(0.84, 1.0, abs(y) / (size_y * 0.5))
            H[j, i] = 1.2 + (h - 1.2) * (1.0 - ex) * (1.0 - ey)

    obj = heightmap_to_mesh("SM_Coastal_Desert", H, size_x, size_y)

    # Irregular overhanging caprock lip (broken completely across the central canyon gully!)
    bm = bmesh.new(); bm.from_mesh(obj.data); bm.normal_update()
    for v in bm.verts:
        if 20.5 < v.co.z < 24.5 and v.co.x < -4.0 and v.co.y > 8.0:
            n_xy = Vector((v.normal.x, v.normal.y, 0.0))
            if n_xy.length > 0.25:
                v.co += n_xy.normalized() * 1.15 * smoothstep(20.5, 22.8, v.co.z)

    # Sweeping graded talus fan spilling out of the walkable canyon gully mouth + cliff base!
    rng = random.Random(404)
    for jx, jy, cnt in ((-34.0, 12.0, 24), (-48.0, 16.0, 14), (-16.0, 12.0, 14)):
        for k in range(cnt):
            fan_d = rng.uniform(0.0, 16.0)
            fan_a = rng.uniform(-math.pi * 0.85, -math.pi * 0.15)
            bx = jx + fan_d * math.cos(fan_a) * 1.05
            by = jy + fan_d * math.sin(fan_a)
            ix = max(0, min(nx - 1, int((bx / size_x + 0.5) * (nx - 1))))
            iy = max(0, min(ny - 1, int((by / size_y + 0.5) * (ny - 1))))
            sz = (3.2 - 2.2 * (fan_d / 16.0)) * rng.uniform(0.75, 1.25)
            tbm = bmesh.new()
            make_cleaved_block(tbm, sz * 1.35, sz, sz * 0.68, rng.uniform(0, math.tau),
                               rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), bx, by, float(H[iy, ix]) - sz * 0.15, k * 37 + int(abs(jx)))
            tm = bpy.data.meshes.new("_db"); tbm.to_mesh(tm); tbm.free()
            bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=24.0)
    obj.data.materials.append(MAT_DESERT)
    return obj, None, None


def create_human_ref(name, loc):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.34, radius2=0.28, depth=1.46, matrix=Matrix.Translation((0, 0, 0.73)))
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.20, matrix=Matrix.Translation((0, 0, 1.63)))
    mesh = bpy.data.meshes.new(name); bm.to_mesh(mesh); bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj); obj.location = loc; obj.data.materials.append(MAT_HUMAN)
    return obj


bpy.ops.object.light_add(type='SUN', location=(140.0, -160.0, 110.0))
sun = bpy.context.active_object; sun.data.energy = 4.6; sun.data.angle = math.radians(1.3)
sun.rotation_euler = (math.radians(66.0), math.radians(14.0), math.radians(40.0))

world = bpy.context.scene.world or bpy.data.worlds.new("StudioWorld")
bpy.context.scene.world = world
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0); bg.inputs["Strength"].default_value = 0.45

bpy.ops.mesh.primitive_plane_add(size=3600.0, location=(0.0, 0.0, 1.19))
horizon_desert = bpy.context.active_object
horizon_desert.data.materials.append(MAT_DESERT)

bpy.ops.mesh.primitive_plane_add(size=3600.0, location=(0.0, 0.0, 2.0))
horizon_water = bpy.context.active_object
horizon_water.data.materials.append(MAT_WATER)

bpy.ops.object.camera_add(location=(0.0, -120.0, 50.0))
cam = bpy.context.active_object; cam.data.clip_end = 6000.0
bpy.context.scene.camera = cam

scene = bpy.context.scene
scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
scene.cycles.samples = 14; scene.cycles.use_denoising = True

human_obj = create_human_ref("Human_180cm", (0, 0, 0))

specs = [
    ("SM_Coastal_Ocean",   build_ocean,   "v5_ocean",
     (  28.0, -120.0,  40.0), (  0.0,   4.0,  6.0), 32.0, (  2.0, -23.0, 4.85),
     (   9.0,  -29.0,   6.6), (-14.0,  10.0,  9.5), (0.0, 0.0, 260.0), 172.0),
    ("SM_Coastal_Beach",   build_beach,   "v5_beach",
     (  24.0, -108.0,  36.0), ( -2.0,  10.0,  4.5), 34.0, ( -8.0, -10.0, 3.05),
     (  -1.0,  -17.0,   4.8), (-24.0,  12.0,  7.5), (0.0, -4.0, 220.0), 144.0),
    ("SM_Coastal_Islands", build_islands, "v5_islands",
     (  22.0, -150.0,  56.0), ( -2.0,  -2.0,  5.5), 32.0, ( 12.0,   1.0, 3.50),
     (  19.0,   -5.0,   5.3), (-26.0,  18.0, 11.0), (0.0, 0.0, 290.0), 192.0),
    ("SM_Coastal_Desert",  build_desert,  "v5_desert",
     (  32.0, -120.0,  46.0), ( -4.0,   2.0,  5.0), 32.0, (  4.0, -34.0, 1.35),
     (  10.0,  -41.0,   3.1), (-26.0,  16.0, 10.0), (0.0, 0.0, 240.0), 156.0),
]

for name, builder, stem, cloc, ctgt, lens, hloc, eloc, etgt, oloc, oscale in specs:
    obj, extra_water, wz = builder()
    obj.location = (0.0, 0.0, 0.0)

    if wz is not None:
        horizon_water.hide_render = False
        horizon_water.location.z = wz - 0.02 if extra_water else wz
        horizon_desert.hide_render = True
    else:
        horizon_water.hide_render = True
        horizon_desert.hide_render = False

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
    scene.render.resolution_x = 680; scene.render.resolution_y = 420
    cam.location = cloc
    cam.rotation_euler = (Vector(ctgt) - Vector(cloc)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}_hero.png")
    bpy.ops.render.render(write_still=True)

    scene.render.resolution_x = 460; scene.render.resolution_y = 420
    cam.location = eloc
    cam.rotation_euler = (Vector(etgt) - Vector(eloc)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = 30.0
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}_eye.png")
    bpy.ops.render.render(write_still=True)

    cam.data.type = 'ORTHO'; cam.data.ortho_scale = oscale
    scene.render.resolution_x = 460; scene.render.resolution_y = 420
    cam.location = oloc; cam.rotation_euler = (0.0, 0.0, 0.0)
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}_top.png")
    bpy.ops.render.render(write_still=True)

    for o in (obj, extra_water):
        if o:
            md = o.data
            bpy.data.objects.remove(o, do_unlink=True); bpy.data.meshes.remove(md)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
print("COASTAL_V5_ALL_OK", flush=True)
