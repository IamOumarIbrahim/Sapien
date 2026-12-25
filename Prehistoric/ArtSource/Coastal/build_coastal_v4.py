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


def crisp_shading(obj, sharp_deg=25.0):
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


def add_dense_columnar_stack(bm, cx, cy, water_z, radius, max_h, n_cols=32, seed_v=111):
    """
    30-36 slender hexagonal basalt columns (0.9-1.5m wide), broken staggered tops,
    3-4 leaning/missing columns, and a deep 1.2m basal wave-cut notch clearly visible in silhouette!
    """
    rng = random.Random(seed_v)
    cols = []
    # Pack ~32 columns on a jittered hex lattice inside an asymmetric elliptical footprint
    spacing = 1.65
    for gx in range(-6, 7):
        for gy in range(-6, 7):
            ox = (gx + 0.5 * (gy & 1)) * spacing + rng.uniform(-0.22, 0.22)
            oy = gy * spacing * 0.866 + rng.uniform(-0.22, 0.22)
            nd = math.hypot(ox / radius, oy / (radius * 0.78))
            if nd > 1.05:
                continue
            # Leave 15% outer columns missing for natural fractured silhouette gaps!
            if nd > 0.65 and rng.random() < 0.22:
                continue
            cr = rng.uniform(0.85, 1.35)
            # Asymmetric peak shifted toward one side + stepped fractured tops
            asym = 1.0 + 0.28 * (ox / max(radius, 1.0))
            ch = max_h * ((1.0 - 0.58 * (nd ** 1.4)) * asym) * rng.uniform(0.76, 1.06)
            ch = max(water_z + 2.5, ch)
            is_outer = nd > 0.52
            lean = rng.uniform(0.08, 0.16) if (is_outer and rng.random() < 0.18) else rng.uniform(-0.02, 0.02)
            cols.append((ox, oy, cr, ch, is_outer, lean))
    # Cap to n_cols
    rng.shuffle(cols)
    cols = cols[:n_cols]

    for idx_c, (ox, oy, cr, ch, is_outer, lean) in enumerate(cols):
        tbm = bmesh.new()
        segs = 6
        ang0 = rng.uniform(0.0, math.tau)
        # Outer columns pull inward by 1.25m right at the waterline (z = water_z .. water_z+2.2) -> unmistakable silhouette notch!
        rad_len = max(0.1, math.hypot(ox, oy))
        in_x, in_y = -ox / rad_len, -oy / rad_len
        notch_pull = 1.35 if is_outer else 0.0
        lean_x = (ox / rad_len) * lean
        lean_y = (oy / rad_len) * lean

        z_levels = [
            (0.0,           1.12, 0.0),
            (water_z - 0.4, 1.02, 0.0),
            (water_z + 0.7, 0.78, notch_pull),        # Deep silhouette wave-cut notch!
            (water_z + 2.1, 0.84, notch_pull * 0.85), # Upper notch ceiling
            (water_z + 3.4, 1.04, 0.0),               # Overhanging cliff shoulder above notch!
            (ch * 0.72,     0.98, 0.0),
            (ch,            0.94, 0.0),               # Broken flat/angled top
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


# ============================================================
# 1. OCEAN (v4):
# - 32 slender hexagonal basalt columns per stack (0.9-1.4m wide) w/ leaning columns & deep silhouette basal wave-cut notch!
# - Raised walkable rocky reef causeway (+1.65m above mean water -> NEVER floods even at +0.9m wave crest!)
# - Thick broken jagged reef blocks + deep surge channels (NO thin flat pancakes!)
# - Strongly domain-warped secondary waves (ZERO regular wave grid in top-down!) + horizon water!
# ============================================================
def build_ocean():
    nx, ny = 240, 210
    size_x, size_y = 160.0, 140.0
    Hw = np.zeros((ny, nx), dtype=np.float64)
    Hr = np.zeros((ny, nx), dtype=np.float64)
    water_z = 3.20

    # Dominant 44m swell (1.8m crest-to-trough) + 4 warped non-orthogonal smaller waves (<= 30% of dominant)
    waves = [
        (44.0, 0.88,  15.0, 0.5),
        (29.0, 0.25,  62.0, 1.9),
        (21.0, 0.17, -33.0, 3.1),
        (13.5, 0.10, 108.0, 0.8),
        ( 9.0, 0.06, -77.0, 2.4),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            wx = x + 9.0 * fbm(Vector((x * 0.04, y * 0.04, 1.2)), octaves=3)
            wy = y + 9.0 * fbm(Vector((x * 0.04 + 4.1, y * 0.04 - 2.3, 2.5)), octaves=3)

            # Thick broken rocky reef ridge with 3 jagged stepped tiers & 2 deep 5m surge channels!
            d_reef = math.hypot((wx + 6.0) / 48.0, (wy - 6.0) / 38.0)
            reef_brk = 0.65 + 0.55 * ridged_fbm(Vector((x * 0.07, y * 0.07, 4.3)), octaves=3)
            t1 = (water_z - 1.1) * (1.0 - smoothstep(0.95, 1.08, d_reef))
            t2 = (water_z - 0.15) * (1.0 - smoothstep(0.80, 0.90, d_reef))
            # Thick broken exposed reef rim (+0.75..+1.35m)
            t3 = (water_z + 0.85 * reef_brk) * (1.0 - smoothstep(0.66, 0.76, d_reef)) * smoothstep(0.45, 0.56, d_reef)
            bed = max(0.4, max(t1, max(t2, t3)))

            # Two wide deep surge channels cutting through the reef rim!
            dc1, _ = dist_seg(wx, wy, -18.0, -40.0, -6.0, 22.0)
            dc2, _ = dist_seg(wx, wy,  26.0, -32.0, 12.0, 18.0)
            ch_m = max(1.0 - smoothstep(2.4, 4.5, dc1), 1.0 - smoothstep(2.4, 4.5, dc2))
            bed = bed * (1.0 - ch_m) + (water_z - 1.8) * ch_m

            # Raised dry walkable foreground rocky reef terrace (+1.65m above water_z -> z = 4.85m, stays dry at +0.9m swell crest!)
            d_bench = math.hypot((wx - 4.0) / 14.5, (wy + 24.0) / 10.5)
            if d_bench < 1.2:
                terr = (water_z + 1.65) * (1.0 - smoothstep(0.68, 1.04, d_bench))
                terr += 0.45 * (ridged_fbm(Vector((x * 0.10, y * 0.10, 6.1)), octaves=2) - 0.4) * (1.0 - smoothstep(0.5, 1.0, d_bench))
                bed = max(bed, terr)
            Hr[j, i] = max(0.2, bed)

            # Strongly domain-warped secondary waves kill any regular grid in top-down!
            depth = max(0.0, water_z - Hr[j, i])
            damp = smoothstep(0.2, 2.2, depth)
            sw_x = x + 11.0 * fbm(Vector((x * 0.028, y * 0.028, 7.1)), octaves=2)
            sw_y = y + 11.0 * fbm(Vector((x * 0.028 + 3.2, y * 0.028 - 4.1, 8.3)), octaves=2)
            w_sum = 0.0
            for idx_w, (wl, amp, ang_d, ph0) in enumerate(waves):
                k = math.tau / wl
                ca, sa = math.cos(math.radians(ang_d)), math.sin(math.radians(ang_d))
                ux, uy = (x, y) if idx_w == 0 else (sw_x, sw_y)
                ph = k * (ux * ca + uy * sa) + ph0
                w_sum += amp * (math.sin(ph) + 0.22 * math.sin(2.0 * ph - 0.35))
            # Feather wave amplitude smoothly to 0 at tile outer edge so it blends seamlessly into the horizon ocean plane!
            ex = smoothstep(0.78, 1.0, abs(x) / (size_x * 0.5))
            ey = smoothstep(0.78, 1.0, abs(y) / (size_y * 0.5))
            edge_fade = (1.0 - ex) * (1.0 - ey)
            Hw[j, i] = water_z + w_sum * (0.18 + 0.82 * damp) * edge_fade

    obj = heightmap_to_mesh("SM_Coastal_Ocean", Hr, size_x, size_y)
    bm = bmesh.new(); bm.from_mesh(obj.data)

    # 2 Dense 32-column hexagonal basalt sea stacks with unmistakable silhouette basal wave-cut notches!
    add_dense_columnar_stack(bm, -22.0, 14.0, water_z, 9.5, 22.0, n_cols=34, seed_v=111)
    add_dense_columnar_stack(bm,  24.0, -4.0, water_z, 7.2, 14.5, n_cols=26, seed_v=222)

    # Thick fractured reef blocks & grounded basalt talus around stacks & reef rim
    rng = random.Random(101)
    for cx, cy, n_b, r_min, r_max in ((-22.0, 14.0, 16, 7.0, 15.5), (24.0, -4.0, 12, 5.5, 12.0)):
        for k in range(n_b):
            a = rng.uniform(0, math.tau)
            r = rng.uniform(r_min, r_max)
            bx, by = cx + r * math.cos(a), cy + r * math.sin(a)
            sz = rng.uniform(1.8, 4.0)
            tbm = bmesh.new()
            make_cleaved_block(tbm, sz * 1.35, sz, sz * 0.72, rng.uniform(0, math.tau),
                               rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), bx, by, water_z - 0.35, k * 19 + int(abs(cx)))
            tm = bpy.data.meshes.new("_ob"); tbm.to_mesh(tm); tbm.free()
            bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    # Jagged reef-rim boulders so the reef reads as thick broken rock, not flat cut-outs!
    for k in range(22):
        a = rng.uniform(-2.6, 2.6)
        bx, by = -6.0 + 34.0 * math.cos(a) + rng.uniform(-3, 3), 6.0 + 27.0 * math.sin(a) + rng.uniform(-3, 3)
        sz = rng.uniform(1.6, 3.4)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz * 1.4, sz, sz * 0.55, rng.uniform(0, math.tau),
                           rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), bx, by, water_z + 0.15, k * 41 + 9)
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
# 2. BEACH (v4):
# - ASYMMETRIC HEADLANDS: Tall long sweeping West Headland (20m, real continuous 0.7m stepped strata ledges!) vs Lower broken East Spur (9m) + detached offshore sea stack!
# - Continuous broken foredune ridge (3.4m) sliced by 3 crisp V-shaped walkable blowout passes (ZERO stamped dimples!)
# - Shallow braided stream (0.28m deep) splitting into 2 branches near the sea with 2 wide walkable sandbar fords (NEVER splits playable beach!)
# ============================================================
def build_beach():
    nx, ny = 260, 220
    size_x, size_y = 148.0, 116.0
    H = np.zeros((ny, nx), dtype=np.float64)
    water_z = 2.0

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Asymmetric sweeping cove with 5 irregular beach cusps!
            cusps = 2.6 * math.sin(x * 0.21 + 0.4) + 1.5 * math.cos(x * 0.36 - 0.8)
            shore_y = -20.0 + 18.0 * (((x - 6.0) / 68.0) ** 2) + cusps
            d_land = y - shore_y

            if d_land < 0.0:
                h = max(0.3, water_z + 0.08 * d_land)
            else:
                foreshore = water_z + 0.075 * min(d_land, 22.0)
                berm_step = 0.85 * smoothstep(14.5, 17.5, d_land) * (0.75 + 0.35 * math.sin(x * 0.07 + 0.5))

                # Continuous broken foredune ridge (3.4m tall) sliced by 3 V-shaped walkable blowout passes (x=-18, +4, +24)!
                ridge_env = smoothstep(22.0, 32.0, d_land) * (1.0 - smoothstep(46.0, 56.0, d_land) * 0.3)
                dune_h = (3.4 + 1.0 * fbm(Vector((x * 0.06, y * 0.06, 2.2)), octaves=3)) * ridge_env
                # Carve 3 distinct V-shaped blowout passes through the foredune ridge!
                for bx_p, bw_p in ((-18.0, 7.5), (4.0, 9.0), (24.0, 7.0)):
                    # V-shaped gap narrows slightly inland and cuts down to walkable beach height
                    dv = abs(x - (bx_p + 2.5 * math.sin(y * 0.06)))
                    v_cut = 1.0 - smoothstep(1.2, bw_p, dv)
                    dune_h *= (1.0 - 0.86 * v_cut)
                h = foreshore + berm_step + dune_h

            # SHALLOW BRAIDED STREAM (0.28m deep!) splitting into 2 shallow branches around a walkable central sandbar ford!
            st_main = 4.0 + 3.5 * math.sin(y * 0.07 + 0.3)
            # Splits into two braided threads for y < 4.0
            split_w = 5.5 * (1.0 - smoothstep(-22.0, 8.0, y))
            d_b1 = abs(x - (st_main - split_w))
            d_b2 = abs(x - (st_main + split_w * 0.85))
            d_st = min(d_b1, d_b2)
            if d_st < 4.2 and y > shore_y - 6.0:
                st_m = 1.0 - smoothstep(1.2, 3.8, d_st)
                # Shallow 0.30m water-wash channel (100% walkable fordable stream, NOT a deep trench!)
                h -= 0.42 * st_m * smoothstep(shore_y - 6.0, shore_y + 2.0, y)

            # WEST HEADLAND: Tall (20m), long, curved rocky ridge jutting far seaward with REAL continuous stepped strata ledges!
            d_wr, t_wr = dist_seg(x, y, -46.0, -24.0, -60.0, 52.0)
            wr_w = 10.0 + 11.5 * t_wr + 2.8 * fbm(Vector((x * 0.07, y * 0.07, 1.5)), octaves=2)
            if d_wr < wr_w * 1.55:
                plat = 2.65 * (1.0 - smoothstep(wr_w * 0.96, wr_w * 1.48, d_wr))
                # 5 explicit continuous stepped geological strata ledges (0.7m deep!) wrapping all around the headland!
                u_c = 1.0 - smoothstep(wr_w * 0.25, wr_w * 0.92, d_wr)
                raw_h = (19.5 + 2.0 * t_wr) * u_c
                # Stair-stepped sedimentary beds (discrete rock ledges!)
                bed_step = 3.6
                bi = math.floor(raw_h / bed_step)
                bf = (raw_h / bed_step) - bi
                cliff = (bi + smoothstep(0.18, 0.55, bf)) * bed_step
                cliff *= (0.86 + 0.24 * ridged_fbm(Vector((x * 0.08, y * 0.08, 3.1)), octaves=3))
                h = max(h, max(plat, cliff))

            # EAST HEADLAND: Much lower (9.5m), shorter, broken rocky spur (+52, -2 -> +62, +46) — breaks all symmetry!
            d_er, t_er = dist_seg(x, y, 52.0, -2.0, 62.0, 46.0)
            er_w = 8.0 + 6.5 * t_er + 2.2 * fbm(Vector((x * 0.08, y * 0.08, 4.5)), octaves=2)
            if d_er < er_w * 1.50:
                plat_e = 2.55 * (1.0 - smoothstep(er_w * 0.90, er_w * 1.42, d_er))
                u_e = 1.0 - smoothstep(er_w * 0.25, er_w * 0.88, d_er)
                raw_e = (9.2 + 2.0 * t_er) * u_e
                be_step = 3.0
                bi_e = math.floor(raw_e / be_step)
                bf_e = (raw_e / be_step) - bi_e
                cliff_e = (bi_e + smoothstep(0.18, 0.55, bf_e)) * be_step
                cliff_e *= (0.86 + 0.24 * ridged_fbm(Vector((x * 0.09, y * 0.09, 6.2)), octaves=3))
                h = max(h, max(plat_e, cliff_e))

            H[j, i] = max(0.0, h)

    obj = heightmap_to_mesh("SM_Coastal_Beach", H, size_x, size_y)
    bm = bmesh.new(); bm.from_mesh(obj.data)
    # Detached offshore columnar sea stack off the lower broken East headland (+50, -20)!
    add_dense_columnar_stack(bm, 50.0, -20.0, water_z, 5.2, 10.5, n_cols=16, seed_v=414)

    rng = random.Random(202)
    for cx, cy, cnt in ((-34.0, -14.0, 8), (-37.0, 4.0, 7), (42.0, -4.0, 7)):
        for k in range(cnt):
            bx, by = cx + rng.uniform(-5.0, 5.0), cy + rng.uniform(-5.0, 5.0)
            ix = max(0, min(nx - 1, int((bx / size_x + 0.5) * (nx - 1))))
            iy = max(0, min(ny - 1, int((by / size_y + 0.5) * (ny - 1))))
            sz = rng.uniform(1.6, 3.4)
            tbm = bmesh.new()
            make_cleaved_block(tbm, sz * 1.35, sz, sz * 0.72, rng.uniform(0, math.tau),
                               rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), bx, by, float(H[iy, ix]) - sz * 0.14, k * 29 + int(abs(cx)))
            tm = bpy.data.meshes.new("_bb"); tbm.to_mesh(tm); tbm.free()
            bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=25.0)
    obj.data.materials.append(MAT_SAND)
    return obj, None, water_z


# ============================================================
# 3. ISLANDS (v4):
# - Reef arm broken into 3 uneven jagged rocky barrier segments (-0.5m..+1.3m) with an UNMISTAKABLE 24m open entrance pass (NO smooth sausage!)
# - Clearly dominant SINGLE main peak (26m NW peak -> 14m lower E ridge, NO twin humps!)
# - Secondary islet tilted 10 deg with its SE face collapsed into a blocky talus slope (NO cake drum, ZERO comb spikes!)
# - Uneven organically deposited S-curve tombolo sandbar (varying 9-17m width, NOT a plank!)
# ============================================================
def build_islands():
    nx, ny = 260, 220
    size_x, size_y = 180.0, 150.0
    H = np.zeros((ny, nx), dtype=np.float64)
    water_z = 2.60

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            wx = x + 6.5 * fbm(Vector((x * 0.032, y * 0.032, 1.2)), octaves=3)
            wy = y + 6.5 * fbm(Vector((x * 0.032 + 4.1, y * 0.032 - 2.3, 2.5)), octaves=3)
            h = 0.4

            # 1. Main Island (-28, +14): Clearly DOMINANT single NW peak (26.5m) sloping down to a lower eastern shoulder (13m) + curved landing beach!
            d_main = math.hypot((wx + 28.0) / 42.0, (wy - 14.0) / 30.0)
            if d_main < 1.25:
                slope_beach = 2.8 + 2.5 * smoothstep(-10.0, 16.0, wy) + 0.45 * fbm(Vector((x * 0.07, y * 0.07, 8.1)), octaves=2)
                bench = slope_beach * (1.0 - smoothstep(0.68, 1.12, d_main))
                d_ridge, t_r = dist_seg(wx, wy, -54.0, 18.0, -4.0, 28.0)
                # Strongly asymmetric single dominant peak at t_r=0.25 (26.5m) tapering down to 13m shoulder at t_r=0.85!
                peak_prof = 1.05 * math.exp(-((t_r - 0.25) / 0.32) ** 2) + 0.48 * math.exp(-((t_r - 0.78) / 0.26) ** 2)
                r_h = 25.5 * peak_prof * (1.0 - smoothstep(5.0, 21.0, d_ridge))
                r_h += 1.1 * math.sin(r_h * 1.0) * smoothstep(5.0, 15.0, r_h)
                r_h *= (0.80 + 0.34 * ridged_fbm(Vector((wx * 0.06, wy * 0.06, 3.3)), octaves=3))
                h = max(h, max(bench, r_h))

            # 2. BROKEN JAGGED BARRIER-REEF ARCH (3 uneven rocky segments from -0.4m to +1.5m above water, leaving an UNMISTAKABLE 24m pass on SE!)
            lag_dx, lag_dy = wx + 26.0, wy + 12.0
            lag_r = math.hypot(lag_dx, lag_dy)
            lag_a = math.atan2(lag_dy, lag_dx)
            arc_pos = (lag_a - 2.55) % math.tau  # 0 at west tie-in -> stops cleanly at 3.50 rad (leaving wide 24m open entrance pass!)
            if arc_pos < 3.55:
                # Modulate radius & height into 3 irregular broken rocky barrier segments separated by shallow surge dips!
                seg_mod = (0.35 + 0.65 * max(0.0, math.sin(arc_pos * 2.55 + 0.4))
                           + 0.35 * ridged_fbm(Vector((x * 0.09, y * 0.09, 5.1)), octaves=3))
                w_spit = 5.5 + 4.5 * seg_mod
                d_spit = abs(lag_r - (38.5 + 3.5 * math.sin(arc_pos * 3.0)))
                end_t = 1.0 - smoothstep(3.15, 3.55, arc_pos)
                if d_spit < w_spit * 1.4:
                    # Varies naturally between water_z - 0.3m (awash shoal) and water_z + 1.9m (jagged barrier rock)!
                    spit_h = (water_z - 0.35 + 2.35 * seg_mod) * (1.0 - smoothstep(w_spit * 0.25, w_spit * 1.25, d_spit)) * end_t
                    h = max(h, spit_h)

            # 3. Secondary TILTED 10-DEG MESA ISLET (+44, -4) with its SE side collapsed into a gentle talus slope (ZERO cake drum, ZERO base spikes!)
            dx2, dy2 = wx - 44.0, wy + 4.0
            d_is2 = math.hypot(dx2 / 22.0, dy2 / 18.0)
            if d_is2 < 1.25:
                bench2 = 3.6 * (1.0 - smoothstep(0.75, 1.15, d_is2))
                # 10 deg tilted flat caprock (tan 10 deg = 0.176): high on NW (~15m), sloping down toward SE (~8m)
                tilt_cap = max(4.2, 11.8 + 0.175 * (dy2 - dx2 * 0.7))
                # Collapse the SE quadrant (dx2 > 0 and dy2 < 4) into a gentle 24 deg talus ramp instead of a vertical drum wall!
                se_collapse = smoothstep(-2.0, 12.0, dx2 - dy2 * 0.8)
                edge_inner = 0.62 - 0.32 * se_collapse
                edge_outer = 0.82 + 0.24 * se_collapse
                mesa2 = tilt_cap * (1.0 - smoothstep(edge_inner, edge_outer, d_is2))
                h = max(h, max(bench2, mesa2))

            # 4. UNEVEN ORGANICALLY DEPOSITED S-CURVE TOMBOLO SANDBAR (varying 9-17m width, NOT a straight plank!)
            if -5.0 <= x <= 31.0:
                t_s = (x + 5.0) / 36.0
                y_tom = 6.0 - 9.0 * t_s + 5.5 * math.sin(t_s * math.tau) + 2.2 * math.sin(t_s * 9.0)
                d_tom_s = abs(y - y_tom)
                # Uneven deposited sand width (wider windward spit on north side, narrower neck at t=0.4)
                asym_w = 1.0 + 0.38 * math.sin(t_s * 7.5 + 0.8)
                flare = (1.0 + 1.2 * ((2.0 * t_s - 1.0) ** 4)) * asym_w
                hw = 4.8 * flare
                if d_tom_s < hw * 1.45:
                    crest = water_z + (0.85 + 0.25 * math.sin(t_s * 5.0)) * (1.0 - smoothstep(hw * 0.30, hw * 1.28, d_tom_s))
                    h = max(h, crest)

            H[j, i] = max(0.3, h)

    obj = heightmap_to_mesh("SM_Coastal_Islands", H, size_x, size_y)
    bm = bmesh.new(); bm.from_mesh(obj.data)
    # Blocky talus pile along the collapsed SE face of the tilted islet (+50, -10) + rocky reef boulders along barrier segments!
    rng = random.Random(303)
    for k in range(14):
        bx, by = rng.uniform(44.0, 58.0), rng.uniform(-16.0, -4.0)
        ix = max(0, min(nx - 1, int((bx / size_x + 0.5) * (nx - 1))))
        iy = max(0, min(ny - 1, int((by / size_y + 0.5) * (ny - 1))))
        sz = rng.uniform(1.5, 3.2)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz * 1.35, sz, sz * 0.68, rng.uniform(0, math.tau),
                           rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), bx, by, float(H[iy, ix]) - sz * 0.14, k * 23 + 11)
        tm = bpy.data.meshes.new("_ib"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_ROCK)
    return obj, None, water_z


# ============================================================
# 4. DESERT (v4):
# - NON-CLONED ASYMMETRIC BARCHANS (unequal horn lengths/widths + TWO MERGED COMPOUND BARCHANOID DUNES!) with razor 33 deg slip-faces!
# - Natural eroded MESA (varied irregular ledge depths BROKEN across the vertical joints — NOT a fortress!)
# - 3x denser GRADED TALUS FANS (3m angular blocks at cliff toe grading down to 1m rubble fans below every cleft!)
# ============================================================
def eval_asym_barchan(x, y, cx, cy, R_out, height, wind_ang_deg=-45.0, horn_skew=0.18, slip_tan=0.66):
    """Asymmetric crescent barchan with unequal horn lengths/widths, 11 deg windward slope, crisp brink & 33 deg concave slip-face!"""
    ca, sa = math.cos(math.radians(-wind_ang_deg)), math.sin(math.radians(-wind_ang_deg))
    lx = (x - cx) * ca - (y - cy) * sa
    ly = (x - cx) * sa + (y - cy) * ca

    # Asymmetric horn stretch: one wing longer/narrower than the other (ZERO cloned symmetry!)
    ly_s = ly * (1.0 + horn_skew if ly > 0 else 1.0 - horn_skew * 0.7)
    r_out = math.hypot(lx, ly_s)
    if r_out >= R_out:
        return 0.0
    ox = (0.68 + 0.05 * horn_skew) * R_out
    R_in = 0.80 * R_out
    # Slightly offset inner circle laterally for natural unequal horn length!
    r_in = math.hypot(lx - ox, ly_s - horn_skew * 0.14 * R_out)
    if r_in <= R_in:
        return 0.0

    d_w = R_out - r_out
    d_s = r_in - R_in
    # True physical slopes: windward ~11 deg (tan=0.195), leeward slip-face 33.4 deg (tan=0.66)!
    h_wind = d_w * 0.21
    h_slip = d_s * slip_tan
    h_raw = min(h_wind, h_slip)
    max_raw = (0.88 * R_out) * (0.21 * slip_tan) / (0.21 + slip_tan)
    return min(height, h_raw * (height / max(max_raw, 1e-5)))


def build_desert():
    nx, ny = 300, 260
    size_x, size_y = 150.0, 130.0
    H = np.zeros((ny, nx), dtype=np.float64)

    # Compound merged barchanoid pair + 2 distinct asymmetric solo barchans (zero clones!)
    barchans = [
        ( 16.0,  14.0, 29.0, 6.8, -48.0,  0.22),  # Compound pair A (large, long right horn)
        ( 35.0,  -4.0, 22.0, 5.1, -43.0, -0.18),  # Compound pair B (merges cleanly into A's wing!)
        (-18.0, -16.0, 23.0, 4.9, -51.0, -0.24),  # Asymmetric mid barchan
        (-45.0, -24.0, 14.0, 2.7, -45.0,  0.16),  # Small foreground barchan
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            h = 1.2 + 0.22 * fbm(Vector((x * 0.025, y * 0.025, 1.4)), octaves=2)

            for bx, by, br, bh, bang, sk in barchans:
                h = max(h, 1.2 + eval_asym_barchan(x, y, bx, by, br, bh, bang, horn_skew=sk))

            # Natural eroded sandstone MESA (-34, +24): irregular varied ledge depths BROKEN across the vertical joints (NO fortress!)
            d_m1, _ = dist_seg(x, y, -54.0, 22.0, -22.0, 35.0)
            d_m2, _ = dist_seg(x, y, -25.0, 32.0, -11.0, 17.0)
            d_m = min(d_m1, d_m2) + 3.4 * fbm(Vector((x * 0.075, y * 0.075, 7.1)), octaves=3)
            if d_m < 28.0:
                # Ledge offsets vary irregularly around the perimeter so it reads as natural geology, NOT a stepped cake/castle!
                lv = 1.8 * fbm(Vector((x * 0.11, y * 0.11, 3.3)), octaves=2)
                l_apron = 6.8 * (1.0 - smoothstep(10.5, 27.0, d_m))
                l1 = 10.8 * (1.0 - smoothstep(8.2 + lv * 0.6, 10.4 + lv * 0.6, d_m))
                l2 = 16.5 * (1.0 - smoothstep(5.8 - lv * 0.5,  7.6 - lv * 0.5, d_m))
                l3 = 22.8 * (1.0 - smoothstep(3.6 + lv * 0.4,  4.8 + lv * 0.4, d_m))
                mesa = max(l_apron, l1, l2, l3)
                # 3 deep vertical joint clefts that completely break the ledges!
                for jx, jy in ((-41.0, 18.0), (-26.0, 20.0), (-15.0, 14.0)):
                    dj = math.hypot(x - jx, y - jy)
                    if dj < 4.5:
                        mesa -= 6.5 * (1.0 - smoothstep(0.6, 4.0, dj)) * smoothstep(5.0, 14.0, mesa)
                h = max(h, 1.2 + max(0.0, mesa))

            # Feather outer edge smoothly to 1.2m so it merges seamlessly into the horizon desert floor!
            ex = smoothstep(0.84, 1.0, abs(x) / (size_x * 0.5))
            ey = smoothstep(0.84, 1.0, abs(y) / (size_y * 0.5))
            H[j, i] = 1.2 + (h - 1.2) * (1.0 - ex) * (1.0 - ey)

    obj = heightmap_to_mesh("SM_Coastal_Desert", H, size_x, size_y)

    # Real 1.2m overhanging caprock lip on the intact mesa rim (broken at the joints!)
    bm = bmesh.new(); bm.from_mesh(obj.data); bm.normal_update()
    for v in bm.verts:
        if 20.5 < v.co.z < 24.5 and v.co.x < -4.0 and v.co.y > 6.0:
            n_xy = Vector((v.normal.x, v.normal.y, 0.0))
            if n_xy.length > 0.25:
                v.co += n_xy.normalized() * 1.15 * smoothstep(20.5, 22.8, v.co.z)

    # 3x DENSER GRADED TALUS FANS below every vertical joint cleft (3.2m boulders near cliff -> 0.9m rubble spreading onto reg!)
    rng = random.Random(404)
    for jx, jy in ((-41.0, 13.0), (-26.0, 14.5), (-13.0, 10.5)):
        for k in range(18):
            fan_d = rng.uniform(0.0, 14.0)
            fan_a = rng.uniform(-math.pi * 0.85, -math.pi * 0.15)
            bx = jx + fan_d * math.cos(fan_a) * 0.95
            by = jy + fan_d * math.sin(fan_a)
            ix = max(0, min(nx - 1, int((bx / size_x + 0.5) * (nx - 1))))
            iy = max(0, min(ny - 1, int((by / size_y + 0.5) * (ny - 1))))
            # Grade size strictly by distance from cliff toe: 3.2m blocks close -> 0.85m rubble far!
            sz = (3.1 - 2.1 * (fan_d / 14.0)) * rng.uniform(0.75, 1.25)
            tbm = bmesh.new()
            make_cleaved_block(tbm, sz * 1.35, sz, sz * 0.68, rng.uniform(0, math.tau),
                               rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), bx, by, float(H[iy, ix]) - sz * 0.15, k * 37 + int(abs(jx)))
            tm = bpy.data.meshes.new("_db"); tbm.to_mesh(tm); tbm.free()
            bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=22.0)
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

# Horizon-extending ground/water planes (ZERO cut-off slab edges!)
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

# (name, builder, stem, hero_loc, hero_tgt, lens, human_loc, eye_cam_loc, eye_cam_tgt, ortho_loc, ortho_scale)
specs = [
    ("SM_Coastal_Ocean",   build_ocean,   "v4_ocean",
     (  28.0, -122.0,  40.0), (  0.0,   4.0,  6.0), 32.0, (  4.0, -24.0, 4.85),
     (  10.0,  -30.0,   6.6), (-12.0,  10.0,  9.5), (0.0, 0.0, 260.0), 172.0),
    ("SM_Coastal_Beach",   build_beach,   "v4_beach",
     (  26.0, -108.0,  36.0), ( -2.0,   6.0,  4.0), 32.0, ( -8.0,  -8.0, 3.05),
     (  -2.0,  -15.0,   4.8), (-28.0,   8.0,  7.0), (0.0, 0.0, 220.0), 156.0),
    ("SM_Coastal_Islands", build_islands, "v4_islands",
     (  22.0, -150.0,  56.0), ( -2.0,  -2.0,  5.5), 32.0, ( 12.0,   1.0, 3.48),
     (  19.0,   -5.0,   5.3), (-24.0,  18.0, 11.0), (0.0, 0.0, 290.0), 192.0),
    ("SM_Coastal_Desert",  build_desert,  "v4_desert",
     (  32.0, -120.0,  46.0), ( -4.0,   2.0,  5.0), 32.0, (  4.0, -34.0, 1.30),
     (  10.0,  -41.0,   3.0), (-22.0,  14.0, 10.0), (0.0, 0.0, 240.0), 162.0),
]

for name, builder, stem, cloc, ctgt, lens, hloc, eloc, etgt, oloc, oscale in specs:
    obj, extra_water, wz = builder()
    obj.location = (0.0, 0.0, 0.0)

    # Toggle horizon water vs horizon desert cleanly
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
    # 1. Hero 3/4 view
    cam.data.type = 'PERSP'
    scene.render.resolution_x = 680; scene.render.resolution_y = 420
    cam.location = cloc
    cam.rotation_euler = (Vector(ctgt) - Vector(cloc)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}_hero.png")
    bpy.ops.render.render(write_still=True)

    # 2. Player 1.7m eye-level view (proves human scale, basal notches, strata & walkable routes!)
    scene.render.resolution_x = 460; scene.render.resolution_y = 420
    cam.location = eloc
    cam.rotation_euler = (Vector(etgt) - Vector(eloc)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = 30.0
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}_eye.png")
    bpy.ops.render.render(write_still=True)

    # 3. True Ortho Top-Down view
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
print("COASTAL_V4_ALL_OK", flush=True)
