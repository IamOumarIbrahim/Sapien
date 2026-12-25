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


def heightmap_to_closed_mesh(name, H, size_x, size_y, base_z=-2.0):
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


def add_columnar_sea_stack(bm, cx, cy, water_z, radius, max_h, seed_v):
    """Clustered hexagonal/polygonal basalt columns of varied height + deep basal wave-cut notch (1.2m deep x 1.8m tall)!"""
    rng = random.Random(seed_v)
    # 1 central tall column + 9 surrounding clustered columns of staggered heights!
    cols = [(0.0, 0.0, radius * 0.42, max_h)]
    for k in range(9):
        a = k * (math.tau / 9.0) + rng.uniform(-0.22, 0.22)
        dist = radius * rng.uniform(0.35, 0.72)
        cr = radius * rng.uniform(0.26, 0.42)
        ch = max_h * rng.uniform(0.38, 0.92)
        cols.append((dist * math.cos(a), dist * math.sin(a), cr, ch))

    for idx_c, (ox, oy, cr, ch) in enumerate(cols):
        tbm = bmesh.new()
        segs = 6 + (idx_c % 2)  # Hexagonal / heptagonal basalt columns!
        ang0 = rng.uniform(0.0, math.tau)
        tilt_x = rng.uniform(-0.04, 0.04)
        tilt_y = rng.uniform(-0.04, 0.04)
        # Waterline notch strictly at water_z .. water_z + 1.8m (undercuts outer columns by ~1.2m!)
        z_levels = [
            (0.0,             1.18),
            (water_z - 0.5,   1.05),
            (water_z + 0.5,   0.70),  # Deep wave-cut basal notch!
            (water_z + 1.8,   0.76),  # Upper notch ceiling
            (water_z + 3.0,   1.04),  # Overhanging column shoulder
            (ch * 0.65,       0.98),
            (ch,              0.92),  # Flat fractured basalt cap
        ]
        rings = []
        for zl, sc in z_levels:
            ring = []
            for s in range(segs):
                a = ang0 + math.tau * s / segs
                px = cx + ox + math.cos(a) * cr * sc + zl * tilt_x
                py = cy + oy + math.sin(a) * cr * sc + zl * tilt_y
                # Slight angled fracture on top face
                pz = zl + (0.6 * math.sin(a + idx_c) if zl == ch else 0.0)
                ring.append(tbm.verts.new((px, py, pz)))
            rings.append(ring)
        for k in range(len(rings) - 1):
            r0, r1 = rings[k], rings[k + 1]
            for s in range(segs):
                sn = (s + 1) % segs
                tbm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
        tbm.faces.new(rings[-1])
        tbm.faces.new(rings[0][::-1])
        bmesh.ops.recalc_face_normals(tbm, faces=tbm.faces)
        tm = bpy.data.meshes.new("_col"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)


# ============================================================
# 1. OCEAN (v3):
# - Dominant 44m swell (1.8m crest-to-trough), all secondary waves <= 35% of dominant!
# - 3 angular stepped reef tiers (+0.4m, -0.2m, -1.0m relative to water_z) + two crisp 4m surge channels!
# - Clustered columnar basalt sea stacks with visible waterline wave-cut notches & grounded talus (ZERO stray slivers!)
# ============================================================
def build_ocean():
    nx, ny = 240, 210
    size_x, size_y = 160.0, 140.0
    Hw = np.zeros((ny, nx), dtype=np.float64)
    Hr = np.zeros((ny, nx), dtype=np.float64)
    water_z = 3.20

    # 1 dominant 44m swell (amp 0.90m => 1.8m crest-to-trough) + 4 smaller waves strictly <= 35% (<= 0.31m)!
    waves = [
        (44.0, 0.90,  16.0, 0.5),
        (26.0, 0.28,  52.0, 1.9),
        (18.5, 0.19, -28.0, 3.1),
        (12.0, 0.11,  78.0, 0.8),
        ( 8.0, 0.06, -64.0, 2.4),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Angular jagged reef coordinates
            wx = x + 6.5 * ridged_fbm(Vector((x * 0.035, y * 0.035, 1.2)), octaves=2) * 2.0 - 6.5
            wy = y + 6.5 * ridged_fbm(Vector((x * 0.035 + 4.1, y * 0.035 - 2.3, 2.5)), octaves=2) * 2.0 - 6.5

            # 3 crisp angular reef steps (+0.4m exposed, -0.2m awash, -1.0m outer bench) around curved reef arc!
            d_reef = math.hypot((wx + 6.0) / 48.0, (wy - 6.0) / 38.0)
            t1 = (water_z - 1.0) * (1.0 - smoothstep(0.98, 1.06, d_reef))             # -1.0m deep outer step
            t2 = (water_z - 0.2) * (1.0 - smoothstep(0.84, 0.90, d_reef))             # -0.2m mid shelf
            t3 = (water_z + 0.48) * (1.0 - smoothstep(0.68, 0.74, d_reef)) * smoothstep(0.46, 0.54, d_reef)  # +0.48m exposed rim!
            bed = max(0.5, max(t1, max(t2, t3)))

            # Two crisp 4m-wide surge channels cutting cleanly across the reef rim!
            dc1, _ = dist_seg(wx, wy, -18.0, -40.0, -6.0, 22.0)
            dc2, _ = dist_seg(wx, wy,  26.0, -32.0, 12.0, 18.0)
            ch_m = max(1.0 - smoothstep(1.8, 3.2, dc1), 1.0 - smoothstep(1.8, 3.2, dc2))
            bed = bed * (1.0 - ch_m) + (water_z - 1.6) * ch_m

            # Exposed angular rocky foreground reef bench for the 1.8m human (+4, -24)
            d_bench = math.hypot((wx - 4.0) / 13.0, (wy + 24.0) / 9.5)
            if d_bench < 1.15:
                bed = max(bed, (water_z + 0.75) * (1.0 - smoothstep(0.75, 1.02, d_bench)))
            Hr[j, i] = max(0.3, bed)

            # Damp waves over shallow reef steps
            depth = max(0.0, water_z - Hr[j, i])
            damp = smoothstep(0.15, 2.0, depth)
            w_sum = 0.0
            for wl, amp, ang_d, ph0 in waves:
                k = math.tau / wl
                ca, sa = math.cos(math.radians(ang_d)), math.sin(math.radians(ang_d))
                ph = k * (x * ca + y * sa) + ph0
                w_sum += amp * (math.sin(ph) + 0.22 * math.sin(2.0 * ph - 0.35))
            Hw[j, i] = water_z + w_sum * (0.20 + 0.80 * damp)

    obj = heightmap_to_closed_mesh("SM_Coastal_Ocean", Hr, size_x, size_y, base_z=-1.5)
    bm = bmesh.new(); bm.from_mesh(obj.data)

    # 2 Clustered columnar basalt sea stacks with visible waterline wave-cut notches!
    add_columnar_sea_stack(bm, -22.0, 14.0, water_z, 11.5, 21.5, 111)
    add_columnar_sea_stack(bm,  24.0, -4.0, water_z,  8.5, 14.0, 222)

    # Grounded blocky basalt talus piled around both stack bases
    rng = random.Random(101)
    for cx, cy, n_b, r_min, r_max in ((-22.0, 14.0, 14, 7.5, 15.5), (24.0, -4.0, 10, 6.0, 12.0)):
        for k in range(n_b):
            a = rng.uniform(0, math.tau)
            r = rng.uniform(r_min, r_max)
            bx, by = cx + r * math.cos(a), cy + r * math.sin(a)
            sz = rng.uniform(2.0, 4.2)
            tbm = bmesh.new()
            make_cleaved_block(tbm, sz * 1.3, sz, sz * 0.72, rng.uniform(0, math.tau),
                               rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), bx, by, water_z - 0.35, k * 19 + int(abs(cx)))
            tm = bpy.data.meshes.new("_ob"); tbm.to_mesh(tm); tbm.free()
            bm.from_mesh(tm); bpy.data.meshes.remove(tm)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=24.0)
    obj.data.materials.append(MAT_ROCK)

    wobj = heightmap_to_closed_mesh("_ocean_swells", Hw, size_x, size_y, base_z=-1.45)
    for p in wobj.data.polygons:
        p.use_smooth = True
    wobj.data.materials.append(MAT_OCEAN)
    return obj, wobj


# ============================================================
# 2. BEACH (v3):
# - Low realistic foredunes (2.5-4.0m) vs 14-18m stratified rocky headland ridges!
# - Wide 22m sloping beach in front of dunes + crisp berm step + 5 irregular beach cusps!
# - Clear 3m-wide, 0.65m-deep meandering stream reaching the sea + 3 walkable blowout passes (4m wide, <= 14 deg)!
# - Stratified cliffs down the full seaward wall (NO smooth iced-cake walls, ZERO seams!)
# ============================================================
def build_beach():
    nx, ny = 250, 210
    size_x, size_y = 144.0, 114.0
    H = np.zeros((ny, nx), dtype=np.float64)
    water_z = 2.0

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Crescent cove with 5 distinct uneven beach cusps along the waterline!
            cusps = 2.8 * math.sin(x * 0.22 + 0.4) + 1.6 * math.cos(x * 0.37 - 0.9)
            shore_y = -20.0 + 16.0 * ((x / 64.0) ** 2) + cusps
            d_land = y - shore_y

            if d_land < 0.0:
                h = max(0.3, water_z + 0.09 * d_land)
            else:
                # Wide 22m sloping foreshore (3.5 deg) -> CRISP visible tidal berm step at d_land = 16..20m!
                foreshore = water_z + 0.075 * min(d_land, 22.0)
                berm_step = 0.95 * smoothstep(15.5, 18.0, d_land) * (0.75 + 0.35 * math.sin(x * 0.08 + 0.5))
                # Low realistic foredune mounds (2.5-4.0m tall!) starting at d_land > 24m, separated by 3 wide walkable passes (<= 12 deg)!
                dune_m = smoothstep(23.0, 34.0, d_land)
                mounds = 0.0
                for mx, my, mrx, mry, mh in (
                    (-26.0, 32.0, 10.5, 13.0, 3.6),
                    ( -7.0, 30.0,  9.5, 12.0, 3.1),
                    ( 13.0, 34.0, 11.0, 13.5, 3.9),
                    ( 32.0, 31.0,  9.5, 12.0, 2.9),
                ):
                    dm = math.hypot((x - mx) / mrx, (y - my) / mry)
                    if dm < 1.2:
                        mounds += mh * ((1.0 - smoothstep(0.1, 1.15, dm)) ** 1.3)
                mounds *= (0.85 + 0.25 * fbm(Vector((x * 0.08, y * 0.08, 2.2)), octaves=2))
                h = foreshore + berm_step + dune_m * 1.1 + mounds

            # Clear 3.2m-wide, 0.75m-deep meandering freshwater stream cutting through the central pass (x ~ +3) all the way into the sea!
            st_x = 3.0 + 4.2 * math.sin(y * 0.08 + 0.3)
            d_st = abs(x - st_x)
            if d_st < 5.5 and y > shore_y - 8.0:
                st_m = 1.0 - smoothstep(1.4, 4.2, d_st)
                st_bed = water_z - 0.45 + 0.025 * max(0.0, y - shore_y)
                h = h * (1.0 - st_m) + min(h, st_bed) * st_m

            # WEST HEADLAND: 17m stratified rocky ridge running inland with stepped bedding ledges down its ENTIRE seaward face!
            d_wr, t_wr = dist_seg(x, y, -48.0, -14.0, -56.0, 50.0)
            wr_w = 11.5 + 8.5 * t_wr + 2.5 * fbm(Vector((x * 0.07, y * 0.07, 1.5)), octaves=2)
            if d_wr < wr_w * 1.55:
                plat = 2.60 * (1.0 - smoothstep(wr_w * 0.95, wr_w * 1.48, d_wr))
                cliff = (16.5 + 2.5 * t_wr) * (1.0 - smoothstep(wr_w * 0.30, wr_w * 0.92, d_wr))
                # Hard horizontal sedimentary ledges across the full cliff wall!
                strata = 1.3 * math.sin(cliff * 1.25) * smoothstep(3.0, 15.0, cliff)
                crag = 0.80 + 0.36 * ridged_fbm(Vector((x * 0.09, y * 0.09, 3.1)), octaves=3)
                h = max(h, max(plat, (cliff + strata) * crag))

            # EAST HEADLAND: 12.5m stratified rocky spur ridge running inland + tide-pool rock bench!
            d_er, t_er = dist_seg(x, y, 50.0, -12.0, 58.0, 48.0)
            er_w = 9.5 + 7.5 * t_er + 2.2 * fbm(Vector((x * 0.07, y * 0.07, 4.5)), octaves=2)
            if d_er < er_w * 1.55:
                plat_e = 2.55 * (1.0 - smoothstep(er_w * 0.90, er_w * 1.45, d_er))
                cliff_e = (12.0 + 2.2 * t_er) * (1.0 - smoothstep(er_w * 0.30, er_w * 0.88, d_er))
                strata_e = 1.0 * math.sin(cliff_e * 1.25) * smoothstep(3.0, 11.0, cliff_e)
                crag_e = 0.82 + 0.34 * ridged_fbm(Vector((x * 0.09, y * 0.09, 6.2)), octaves=3)
                h = max(h, max(plat_e, (cliff_e + strata_e) * crag_e))

            H[j, i] = max(0.0, h)

    obj = heightmap_to_closed_mesh("SM_Coastal_Beach", H, size_x, size_y, base_z=-1.5)

    bm = bmesh.new(); bm.from_mesh(obj.data)
    rng = random.Random(202)
    for cx, cy, cnt in ((-34.0, -10.0, 7), (-36.0, 6.0, 6), (38.0, -9.0, 6)):
        for k in range(cnt):
            bx, by = cx + rng.uniform(-5.0, 5.0), cy + rng.uniform(-5.0, 5.0)
            ix = max(0, min(nx - 1, int((bx / size_x + 0.5) * (nx - 1))))
            iy = max(0, min(ny - 1, int((by / size_y + 0.5) * (ny - 1))))
            sz = rng.uniform(1.6, 3.4)
            tbm = bmesh.new()
            make_cleaved_block(tbm, sz * 1.35, sz, sz * 0.72, rng.uniform(0, math.tau),
                               rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), bx, by, float(H[iy, ix]) - sz * 0.12, k * 29 + int(abs(cx)))
            tm = bpy.data.meshes.new("_bb"); tbm.to_mesh(tm); tbm.free()
            bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_SAND)

    Hw = np.full((24, 24), water_z, dtype=np.float64)
    wobj = heightmap_to_closed_mesh("_beach_water", Hw, size_x, size_y, base_z=-1.45)
    wobj.data.materials.append(MAT_WATER)
    return obj, wobj


# ============================================================
# 3. ISLANDS (v3):
# - DELETED the stray slab! True S-curved tombolo strictly between the two islands (10m neck, flaring into both shores, +0.85m crest)!
# - 230 deg curved barrier-reef arm tied to the west flank of the main island enclosing a unmistakable sheltered lagoon w/ 14m entrance pass!
# - Truncated tilted flat-topped mesa islet (NO dome with rock hat!)
# - Natural curved terraced sandy landing cove on main island!
# ============================================================
def build_islands():
    nx, ny = 250, 210
    size_x, size_y = 180.0, 150.0
    H = np.zeros((ny, nx), dtype=np.float64)
    water_z = 2.60

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            wx = x + 6.5 * fbm(Vector((x * 0.032, y * 0.032, 1.2)), octaves=3)
            wy = y + 6.5 * fbm(Vector((x * 0.032 + 4.1, y * 0.032 - 2.3, 2.5)), octaves=3)
            h = 0.5

            # 1. Main Island (-28, +14): Curved sheltered landing beach cove (>35% shore) + steep twin-peak windward spine + central saddle!
            d_main = math.hypot((wx + 28.0) / 42.0, (wy - 14.0) / 30.0)
            if d_main < 1.25:
                # Gently sloping curved sandy landing cove (NOT a flat disc!)
                slope_beach = 2.8 + 2.4 * smoothstep(-10.0, 14.0, wy) + 0.45 * fbm(Vector((x * 0.07, y * 0.07, 8.1)), octaves=2)
                bench = slope_beach * (1.0 - smoothstep(0.68, 1.12, d_main))
                d_ridge, t_r = dist_seg(wx, wy, -56.0, 16.0, -4.0, 30.0)
                saddle = 1.0 - 0.48 * math.exp(-((t_r - 0.52) / 0.16) ** 2)
                r_h = 23.0 * saddle * (1.0 - smoothstep(5.5, 21.0, d_ridge))
                r_h += 1.2 * math.sin(r_h * 1.0) * smoothstep(5.0, 15.0, r_h)
                r_h *= (0.78 + 0.36 * ridged_fbm(Vector((wx * 0.06, wy * 0.06, 3.3)), octaves=3))
                h = max(h, max(bench, r_h))

            # 2. 230-DEGREE ENCLOSED BARRIER-REEF ARM tied to west end of main island (-64, +6) wrapping south & east around lagoon!
            # Center (-26, -12), radius 39m; angle runs from +2.65 rad (tied to west main island!) counter-clockwise through -pi/2 to -0.15 rad (leaving 14m pass on east!)
            lag_dx, lag_dy = wx + 26.0, wy + 12.0
            lag_r = math.hypot(lag_dx, lag_dy)
            lag_a = math.atan2(lag_dy, lag_dx)
            # Map angle into continuous [0, 2pi) starting from +2.65 rad going counter-clockwise (increasing angle mod 2pi)
            arc_pos = (lag_a - 2.65) % math.tau  # 0 at west tie-in (+2.65), ~3.5 at south, ~4.0 rad (~230 deg) at east tip!
            if arc_pos < 3.95:
                d_spit = abs(lag_r - 39.0)
                end_t = (1.0 - smoothstep(3.60, 3.95, arc_pos))  # Tied solidly at arc_pos=0, tapers cleanly at entrance pass!
                if d_spit < 10.5:
                    spit_h = (5.4 + 2.2 * ridged_fbm(Vector((x * 0.08, y * 0.08, 5.1)), octaves=2)) * (1.0 - smoothstep(2.5, 9.5, d_spit)) * end_t
                    h = max(h, spit_h)

            # 3. Secondary TILTED FLAT-TOPPED MESA ISLET (+44, -4) with crisp cliff edges & sandy leeward toe!
            d_is2 = math.hypot((wx - 44.0) / 21.0, (wy + 4.0) / 17.0)
            if d_is2 < 1.25:
                bench2 = 3.7 * (1.0 - smoothstep(0.75, 1.15, d_is2))
                # Cleanly truncated tilted flat caprock (tilts slightly from 13.5m on NW to 10.5m on SE) with steep cliff edge!
                tilt_cap = 12.2 + 0.08 * (y + 4.0) - 0.06 * (x - 44.0)
                mesa2 = tilt_cap * (1.0 - smoothstep(0.62, 0.80, d_is2))
                h = max(h, max(bench2, mesa2))

            # 4. TRUE S-CURVED TOMBOLO SANDBAR strictly between (-2, +6) and (+27, -3) — ZERO stray slab!
            # Parameterize strictly along x in [-4, +30] with smooth S-curve y_tom(t) and flared ends!
            if -4.0 <= x <= 30.0:
                t_s = (x + 4.0) / 34.0
                y_tom = 6.0 - 9.0 * t_s + 5.5 * math.sin(t_s * math.tau)  # True S-curve!
                d_tom_s = abs(y - y_tom)
                # 10m wide at neck (half-width 5.0m), flaring gracefully to 18m at both island shores!
                flare = 1.0 + 1.1 * ((2.0 * t_s - 1.0) ** 4)
                hw = 5.0 * flare
                if d_tom_s < hw * 1.4:
                    # Smooth convex sandbar crest at +0.85m above water_z (= 3.45m)!
                    crest = water_z + 0.88 * (1.0 - smoothstep(hw * 0.35, hw * 1.25, d_tom_s))
                    h = max(h, crest)

            H[j, i] = max(0.3, h)

    obj = heightmap_to_closed_mesh("SM_Coastal_Islands", H, size_x, size_y, base_z=-1.5)
    bm = bmesh.new(); bm.from_mesh(obj.data)
    # 1 natural columnar basalt sea stack offshore to the northeast (+52, +30)
    add_columnar_sea_stack(bm, 52.0, 30.0, water_z, 6.8, 12.0, 333)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_ROCK)

    Hw = np.full((24, 24), water_z, dtype=np.float64)
    wobj = heightmap_to_closed_mesh("_islands_water", Hw, size_x, size_y, base_z=-1.45)
    wobj.data.materials.append(MAT_WATER)
    return obj, wobj


# ============================================================
# 4. DESERT (v3):
# - 4 TRUE PLAN-VIEW CRESCENT BARCHANS (concave leeward slip-faces + long sweeping downwind horns, 3 variants 2.8m / 4.5m / 6.2m, <= 10 deg rotation!)
# - ZERO serrated brinks, ZERO clam shells!
# - Irregular angular sandstone MESA with 4 crisp uneven ledges, 1.2m overhanging caprock lip, vertical joints & piled blocky talus below joints!
# ============================================================
def eval_true_barchan(x, y, cx, cy, R_out, height, wind_ang_deg=-45.0):
    """
    True plan-view crescent barchan dune:
    - Wind blows along +lx.
    - Outer windward boundary: circle centered at (0, 0) of radius R_out.
    - Inner concave leeward slip-face boundary: circle centered downwind at (+0.62*R_out, 0) of radius 0.78*R_out.
    - The two circles intersect cleanly to form TWO LONG POINTED DOWNWIND HORNS and a DEEP CONCAVE SLIP-FACE!
    """
    ca, sa = math.cos(math.radians(-wind_ang_deg)), math.sin(math.radians(-wind_ang_deg))
    lx = (x - cx) * ca - (y - cy) * sa
    ly = (x - cx) * sa + (y - cy) * ca

    r_out = math.hypot(lx, ly)
    if r_out >= R_out:
        return 0.0
    # Inner concave cutout circle shifted downwind (+lx)
    ox = 0.68 * R_out
    R_in = 0.80 * R_out
    r_in = math.hypot(lx - ox, ly)
    if r_in <= R_in:
        return 0.0

    # Signed distances inside the crescent: d_w from outer windward edge, d_s from inner concave slip-face edge!
    d_w = R_out - r_out        # > 0 inside
    d_s = r_in - R_in          # > 0 inside

    # Brink sits where gentle windward slope (tan 12 deg = 0.21) meets steep leeward slip-face (tan 33 deg = 0.65)!
    h_wind = d_w * 0.24
    h_slip = d_s * 0.66
    h_raw = min(h_wind, h_slip)
    # Normalize smoothly so peak height equals `height` while preserving exact razor brink & 33 deg concave slip-face!
    # Max possible h_raw occurs at ly=0 where d_w + d_s = R_out - (R_in - ox) = 0.88 * R_out
    max_raw = (0.88 * R_out) * (0.24 * 0.66) / (0.24 + 0.66)
    return min(height, h_raw * (height / max(max_raw, 1e-5)))


def build_desert():
    nx, ny = 300, 260
    size_x, size_y = 150.0, 130.0
    H = np.zeros((ny, nx), dtype=np.float64)

    # 4 true crescent barchans (3 distinct height variants: 3.0m, 4.6m, 6.4m, rotated within <= 10 deg of prevailing NW->SE wind!)
    barchans = [
        ( 18.0,  16.0, 27.0, 6.4, -48.0),  # Large hero barchan
        (-16.0, -14.0, 22.0, 4.8, -42.0),  # Mid barchan
        ( 30.0, -20.0, 18.5, 4.2, -50.0),  # Mid-east barchan
        (-44.0, -24.0, 14.5, 2.9, -44.0),  # Small foreground barchan
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            h = 1.2 + 0.25 * fbm(Vector((x * 0.025, y * 0.025, 1.4)), octaves=2)

            for bx, by, br, bh, bang in barchans:
                h = max(h, 1.2 + eval_true_barchan(x, y, bx, by, br, bh, bang))

            # Irregular angular stratified sandstone MESA (-34, +24) with 4 crisp uneven ledges + vertical joint notches!
            d_m1, _ = dist_seg(x, y, -52.0, 20.0, -22.0, 34.0)
            d_m2, _ = dist_seg(x, y, -26.0, 32.0, -12.0, 16.0)
            d_m = min(d_m1, d_m2) + 2.8 * fbm(Vector((x * 0.08, y * 0.08, 7.1)), octaves=3)
            if d_m < 26.0:
                # 4 distinct uneven sedimentary ledges stepping up from talus apron to flat hard caprock!
                l_apron = 6.5 * (1.0 - smoothstep(10.0, 25.0, d_m))
                l1 = 10.5 * (1.0 - smoothstep(8.2, 10.0, d_m))
                l2 = 15.2 * (1.0 - smoothstep(6.6,  8.0, d_m))
                l3 = 19.5 * (1.0 - smoothstep(5.0,  6.2, d_m))
                l4 = 23.0 * (1.0 - smoothstep(3.8,  4.8, d_m))  # Flat hard caprock top!
                mesa = max(l_apron, l1, l2, l3, l4)
                # 3 sharp vertical joint clefts carved into the mesa cliff rim
                for jx, jy in ((-40.0, 18.0), (-26.0, 20.0), (-15.0, 14.0)):
                    dj = math.hypot(x - jx, y - jy)
                    if dj < 3.5:
                        mesa -= 4.2 * (1.0 - smoothstep(0.6, 3.2, dj)) * smoothstep(6.0, 16.0, mesa)
                h = max(h, 1.2 + max(0.0, mesa))

            H[j, i] = max(0.0, h)

    obj = heightmap_to_closed_mesh("SM_Coastal_Desert", H, size_x, size_y, base_z=-1.5)

    # Add real 1.2m overhanging sandstone CAPROCK LIP around the top of the mesa (z > 21.5m)!
    bm = bmesh.new(); bm.from_mesh(obj.data); bm.normal_update()
    for v in bm.verts:
        if 20.5 < v.co.z < 24.5 and v.co.x < -4.0 and v.co.y > 6.0:
            n_xy = Vector((v.normal.x, v.normal.y, 0.0))
            if n_xy.length > 0.25:
                v.co += n_xy.normalized() * 1.25 * smoothstep(20.5, 22.8, v.co.z)

    # Pile blocky sandstone talus directly below the 3 vertical joint clefts!
    rng = random.Random(404)
    for jx, jy in ((-40.0, 12.0), (-26.0, 14.0), (-13.0, 10.0)):
        for k in range(6):
            bx, by = jx + rng.uniform(-3.8, 3.8), jy + rng.uniform(-3.8, 3.2)
            ix = max(0, min(nx - 1, int((bx / size_x + 0.5) * (nx - 1))))
            iy = max(0, min(ny - 1, int((by / size_y + 0.5) * (ny - 1))))
            sz = rng.uniform(1.6, 3.6)
            tbm = bmesh.new()
            make_cleaved_block(tbm, sz * 1.35, sz, sz * 0.70, rng.uniform(0, math.tau),
                               rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), bx, by, float(H[iy, ix]) - sz * 0.14, k * 37 + int(abs(jx)))
            tm = bpy.data.meshes.new("_db"); tbm.to_mesh(tm); tbm.free()
            bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=22.0)
    obj.data.materials.append(MAT_DESERT)
    return obj, None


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

bpy.ops.mesh.primitive_plane_add(size=2400.0, location=(0.0, 0.0, -1.52))
gnd = bpy.context.active_object
gnd.data.materials.append(make_clay_mat("Clay_Ground", (0.20, 0.22, 0.25), 0.95))

bpy.ops.object.camera_add(location=(0.0, -120.0, 50.0))
cam = bpy.context.active_object; cam.data.clip_end = 6000.0
bpy.context.scene.camera = cam

scene = bpy.context.scene
scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
scene.cycles.samples = 14; scene.cycles.use_denoising = True

human_obj = create_human_ref("Human_180cm", (0, 0, 0))

specs = [
    ("SM_Coastal_Ocean",   build_ocean,   "v3_ocean",
     (  28.0, -124.0,  42.0), (  0.0,   4.0,  6.0), 32.0, (  4.0, -24.0, 3.95), (0.0, 0.0, 260.0), 175.0),
    ("SM_Coastal_Beach",   build_beach,   "v3_beach",
     (  26.0, -108.0,  38.0), ( -2.0,   6.0,  4.0), 32.0, ( -8.0,  -8.0, 3.05), (0.0, 0.0, 220.0), 156.0),
    ("SM_Coastal_Islands", build_islands, "v3_islands",
     (  22.0, -152.0,  58.0), ( -2.0,  -2.0,  5.5), 32.0, ( 12.0,   1.0, 3.48), (0.0, 0.0, 290.0), 196.0),
    ("SM_Coastal_Desert",  build_desert,  "v3_desert",
     (  32.0, -122.0,  48.0), ( -4.0,   2.0,  5.0), 32.0, (  4.0, -34.0, 1.35), (0.0, 0.0, 240.0), 165.0),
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
    scene.render.resolution_x = 760; scene.render.resolution_y = 460
    cam.location = cloc
    cam.rotation_euler = (Vector(ctgt) - Vector(cloc)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}_hero.png")
    bpy.ops.render.render(write_still=True)

    # Full-size clear ortho top-down view (NOT tiny inset!)
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = oscale
    scene.render.resolution_x = 520; scene.render.resolution_y = 460
    cam.location = oloc; cam.rotation_euler = (0.0, 0.0, 0.0)
    scene.render.filepath = os.path.join(OUT_DIR, f"{stem}_top.png")
    bpy.ops.render.render(write_still=True)

    for o in (obj, extra_water):
        if o:
            md = o.data
            bpy.data.objects.remove(o, do_unlink=True); bpy.data.meshes.remove(md)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
print("COASTAL_V3_ALL_OK", flush=True)
