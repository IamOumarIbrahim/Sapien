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


def smooth_outer_feather(H, margin=0.12, base=0.0):
    ny, nx = H.shape
    ys = np.linspace(-1.0, 1.0, ny)[:, None]
    xs = np.linspace(-1.0, 1.0, nx)[None, :]
    ty = np.clip((np.abs(ys) - (1.0 - margin)) / margin, 0.0, 1.0)
    tx = np.clip((np.abs(xs) - (1.0 - margin)) / margin, 0.0, 1.0)
    wy = 1.0 - ty * ty * ty * (ty * (ty * 6.0 - 15.0) + 10.0)
    wx = 1.0 - tx * tx * tx * (tx * (tx * 6.0 - 15.0) + 10.0)
    return base + (H - base) * (wx * wy)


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


def heightmap_to_closed_mesh(name, H, size_x, size_y, base_z=-2.5):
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


def crisp_shading(obj, sharp_deg=28.0):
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


def add_jointed_sea_stack(bm, cx, cy, base_z, rx, ry, height, seed_v):
    """Near-vertical jointed basalt sea stack with flat broken top, basal wave-cut notch, and stepped ledges (ZERO cones!)."""
    tbm = bmesh.new()
    segs = 20
    rng = random.Random(seed_v)
    # Irregular angular polygonal cross-section (vertical joint facets)
    r_prof = [0.78 + 0.36 * abs(math.sin(k * 1.7 + seed_v)) + rng.uniform(-0.08, 0.08) for k in range(segs)]
    # Z levels with basal undercut notch at z=2.0..4.2m, near-vertical walls up to broken flat terrace top!
    levels = [
        (0.0,  1.22),  # Submerged base pedestal
        (2.0,  1.04),  # Waterline
        (3.4,  0.80),  # WAVE-CUT BASAL NOTCH (deep undercut!)
        (5.4,  1.02),  # Overhanging cliff brow above notch
        (height * 0.48, 0.96),
        (height * 0.78, 0.90),
        (height * 0.94, 0.84),
        (height,        0.74),  # Flat broken table top
    ]
    rings = []
    for lv_i, (zl, sc) in enumerate(levels):
        ring = []
        for s in range(segs):
            a = math.tau * s / segs
            # Vertical columnar joint cracks + stepped horizontal bedding
            j_off = 0.94 + 0.12 * math.sin(a * 5.0 + seed_v)
            z_var = 0.0
            if lv_i >= len(levels) - 2:
                # Stepped broken table-top plateau (higher on one side, fractured ledge on the other)
                z_var = height * 0.14 * math.sin(a + seed_v) + 0.5 * fbm(Vector((math.cos(a) * 2.0, math.sin(a) * 2.0, seed_v)), octaves=2)
            px = cx + math.cos(a) * rx * r_prof[s] * sc * j_off
            py = cy + math.sin(a) * ry * r_prof[s] * sc * j_off
            ring.append(tbm.verts.new((px, py, base_z + zl + z_var)))
        rings.append(ring)
    for k in range(len(rings) - 1):
        r0, r1 = rings[k], rings[k + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            tbm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
    # Cap broken top & base
    top_c = tbm.verts.new((cx, cy, base_z + height + 0.4))
    for s in range(segs):
        sn = (s + 1) % segs
        tbm.faces.new((rings[-1][s], rings[-1][sn], top_c))
    tbm.faces.new(rings[0][::-1])
    bmesh.ops.recalc_face_normals(tbm, faces=tbm.faces)
    tm = bpy.data.meshes.new("_stk"); tbm.to_mesh(tm); tbm.free()
    bm.from_mesh(tm); bpy.data.meshes.remove(tm)


# ============================================================
# 1. OCEAN (v2):
# - 1 dominant long swell (42m wavelength, ~1:24 steepness) + 4 non-orthogonal smaller waves (ZERO egg-carton!)
# - Stepped exposed reef shelf with surge channels damping waves over the reef!
# - Near-vertical jointed basalt sea stacks with flat broken tops, basal wave-cut notch, & grounded talus!
# - Sealed water skirt against seabed!
# ============================================================
def build_ocean():
    nx, ny = 240, 210
    size_x, size_y = 160.0, 140.0
    Hw = np.zeros((ny, nx), dtype=np.float64)
    Hr = np.zeros((ny, nx), dtype=np.float64)
    water_z = 3.20

    # Non-orthogonal directional wave spectrum: (wavelength_m, amp_m, angle_deg, phase_off)
    waves = [
        (44.0, 0.92,  18.0, 0.4),   # Dominant long ocean swell (H/L = 1.84 / 44 = 1:24!)
        (27.0, 0.34,  49.0, 1.9),   # Secondary oblique swell
        (19.0, 0.20, -24.0, 3.1),   # Cross-swell
        (12.5, 0.12,  73.0, 0.8),   # Short wind wave
        ( 8.2, 0.07, -61.0, 2.4),   # Surface chop
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            wx = x + 8.0 * fbm(Vector((x * 0.03, y * 0.03, 1.2)), octaves=2)
            wy = y + 8.0 * fbm(Vector((x * 0.03 + 3.7, y * 0.03 - 2.1, 2.4)), octaves=2)

            # Stepped curved reef shelf with exposed rim & 2 carved surge channels!
            d_reef = math.hypot((wx + 6.0) / 48.0, (wy - 8.0) / 36.0)
            # Outer stepped reef platform -> exposed rim at d_reef ~ 0.65..0.92 -> shallow back-reef flat!
            shelf = 0.4 + 2.1 * (1.0 - smoothstep(0.75, 1.15, d_reef))
            rim = 1.75 * math.exp(-((d_reef - 0.78) / 0.14) ** 2) * (0.65 + 0.55 * fbm(Vector((x * 0.07, y * 0.07, 4.1)), octaves=3))
            # 2 deep surge channels cutting through the reef rim!
            dc1, _ = dist_seg(wx, wy, -22.0, -32.0, -10.0, 18.0)
            dc2, _ = dist_seg(wx, wy,  26.0, -26.0,  14.0, 14.0)
            ch_cut = max(1.0 - smoothstep(3.5, 8.5, dc1), 1.0 - smoothstep(3.0, 7.5, dc2))
            bed = shelf + rim * (1.0 - 0.92 * ch_cut)
            # Flat walkable low-tide reef bench in foreground for the 1.8m human!
            d_bench = math.hypot((x - 4.0) / 14.0, (y + 24.0) / 10.0)
            if d_bench < 1.2:
                bed = max(bed, 3.85 * (1.0 - smoothstep(0.45, 1.15, d_bench)))
            Hr[j, i] = max(0.2, bed)

            # Damp waves smoothly over shallow reef shelf & exposed rim!
            depth = max(0.0, water_z - Hr[j, i])
            damp = smoothstep(0.15, 2.2, depth)
            w_sum = 0.0
            for wl, amp, ang_d, ph0 in waves:
                k = math.tau / wl
                ca, sa = math.cos(math.radians(ang_d)), math.sin(math.radians(ang_d))
                ph = k * (x * ca + y * sa) + ph0 + 0.5 * fbm(Vector((x * 0.015, y * 0.015, wl)), octaves=2)
                # Subtle trochoidal crest sharpening
                w_sum += amp * (math.sin(ph) + 0.22 * math.sin(2.0 * ph - 0.4))
            Hw[j, i] = water_z + w_sum * (0.25 + 0.75 * damp)

    obj = heightmap_to_closed_mesh("SM_Coastal_Ocean", Hr, size_x, size_y, base_z=-1.5)
    bm = bmesh.new(); bm.from_mesh(obj.data)

    # 2 Jointed basalt sea stacks with flat broken tops & basal wave-cut notches!
    add_jointed_sea_stack(bm, -22.0,  14.0, 0.8, 10.5, 8.0, 21.0, 111)
    add_jointed_sea_stack(bm,  24.0,  -4.0, 0.8,  8.0, 6.2, 13.5, 222)

    # Clustered half-buried talus boulders grounded firmly at the base of each stack
    rng = random.Random(101)
    for cx, cy, n_b, r_min, r_max in ((-22.0, 14.0, 12, 8.5, 16.0), (24.0, -4.0, 9, 6.5, 12.5)):
        for k in range(n_b):
            a = rng.uniform(0, math.tau)
            r = rng.uniform(r_min, r_max)
            bx, by = cx + r * math.cos(a), cy + r * math.sin(a)
            sz = rng.uniform(2.0, 4.4)
            tbm = bmesh.new()
            make_cleaved_block(tbm, sz * 1.35, sz, sz * 0.72, rng.uniform(0, math.tau),
                               rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), bx, by, 2.1, k * 19 + int(abs(cx)))
            tm = bpy.data.meshes.new("_ob"); tbm.to_mesh(tm); tbm.free()
            bm.from_mesh(tm); bpy.data.meshes.remove(tm)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_ROCK)

    # Sealed ocean swell volume (closed down to base_z=-1.5 so ZERO floating edge gap!)
    wobj = heightmap_to_closed_mesh("_ocean_swells", Hw, size_x, size_y, base_z=-1.45)
    for p in wobj.data.polygons:
        p.use_smooth = True
    wobj.data.materials.append(MAT_OCEAN)
    return obj, wobj


# ============================================================
# 2. BEACH (v2):
# - Elongated rocky headland RIDGES running inland with 75-85 deg seaward cliffs & wave-cut rock platforms!
# - Foredune broken into 4 distinct hummocky mounds with 3 clear walkable blowout passes!
# - Variable berm + uneven beach cusps + meandering stream outlet cutting to the sea!
# - Clustered boulders 1/3 to 1/2 buried (ZERO floating chips!) + sealed water!
# ============================================================
def build_beach():
    nx, ny = 240, 200
    size_x, size_y = 140.0, 110.0
    H = np.zeros((ny, nx), dtype=np.float64)
    water_z = 2.0

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Crescent cove shoreline with uneven beach cusps!
            cusps = 2.2 * math.sin(x * 0.16 + 0.6) + 1.4 * math.cos(x * 0.27 - 1.1)
            shore_y = -14.0 + 16.0 * ((x / 62.0) ** 2) + cusps
            d_land = y - shore_y

            if d_land < 0.0:
                h = max(0.3, water_z + 0.08 * d_land)
            else:
                foreshore = water_z + 0.13 * min(d_land, 13.0)
                # Variable-width & variable-height tidal berm (NOT an extruded groove!)
                berm_h = 1.25 * (0.55 + 0.55 * math.sin(x * 0.07 + 0.4))
                berm_pos = 13.5 + 3.2 * math.cos(x * 0.05)
                berm = berm_h * math.exp(-((d_land - berm_pos) / 4.8) ** 2)

                # Backshore foredunes broken into 4 distinct mounds with 3 walkable blowout passes (x=-16, +4, +24)!
                dune_base = smoothstep(16.0, 32.0, d_land) * 3.8
                mounds = 0.0
                for mx, my, mrx, mry, mh in (
                    (-26.0, 24.0, 11.0, 14.0, 7.2),
                    ( -6.0, 22.0, 10.5, 13.0, 6.8),
                    ( 14.0, 26.0, 11.5, 14.0, 7.6),
                    ( 34.0, 22.0, 10.0, 13.0, 6.2),
                ):
                    dm = math.hypot((x - mx) / mrx, (y - my) / mry)
                    if dm < 1.25:
                        mounds += mh * ((1.0 - smoothstep(0.1, 1.2, dm)) ** 1.25)
                mounds *= (0.85 + 0.30 * fbm(Vector((x * 0.07, y * 0.07, 2.2)), octaves=3))
                h = foreshore + berm + dune_base + mounds

            # Meandering freshwater stream outlet cutting through the east-central blowout pass (x ~ +4) to the sea!
            st_x = 4.0 + 4.5 * math.sin(y * 0.075 + 0.4)
            d_st = abs(x - st_x)
            if d_st < 6.5 and y > shore_y - 6.0:
                st_m = 1.0 - smoothstep(1.8, 6.0, d_st)
                h = h * (1.0 - st_m) + (water_z - 0.15 + 0.03 * max(0.0, y - shore_y)) * st_m

            # WEST HEADLAND: Elongated rocky ridge running inland (NOT a round dome!) with 75-85 deg seaward cliff & wave-cut rock platform!
            d_wr, t_wr = dist_seg(x, y, -46.0, -8.0, -56.0, 48.0)
            wr_w = 13.0 + 9.0 * t_wr + 3.0 * math.sin(y * 0.09)
            if d_wr < wr_w * 1.45:
                # Flat wave-cut rock platform at water level extending seaward
                plat = 2.65 * (1.0 - smoothstep(wr_w * 0.9, wr_w * 1.4, d_wr))
                # Steep cliff wall (0.55..0.95) rising to stratified rocky ridge spine
                cliff = (17.5 + 4.5 * t_wr) * (1.0 - smoothstep(wr_w * 0.45, wr_w * 0.92, d_wr))
                cliff += 1.1 * math.sin(cliff * 1.05) * smoothstep(4.0, 14.0, cliff)
                cliff *= (0.80 + 0.35 * ridged_fbm(Vector((x * 0.08, y * 0.08, 3.1)), octaves=3))
                h = max(h, max(plat, cliff))

            # EAST HEADLAND: Lower rocky spur ridge tying inland (+50, -6 -> +58, +46) + tide-pool rock bench!
            d_er, t_er = dist_seg(x, y, 48.0, -6.0, 56.0, 46.0)
            er_w = 10.5 + 7.5 * t_er
            if d_er < er_w * 1.45:
                plat_e = 2.55 * (1.0 - smoothstep(er_w * 0.85, er_w * 1.4, d_er))
                cliff_e = (10.5 + 3.5 * t_er) * (1.0 - smoothstep(er_w * 0.42, er_w * 0.88, d_er))
                cliff_e *= (0.80 + 0.35 * ridged_fbm(Vector((x * 0.09, y * 0.09, 6.2)), octaves=3))
                h = max(h, max(plat_e, cliff_e))

            H[j, i] = max(0.0, h)

    obj = heightmap_to_closed_mesh("SM_Coastal_Beach", H, size_x, size_y, base_z=-1.5)

    # Clustered boulders 1/3 to 1/2 buried firmly into the headland cliff bases & tide-pool platforms!
    bm = bmesh.new(); bm.from_mesh(obj.data)
    rng = random.Random(202)
    clusters = [(-33.0, -6.0, 7), (-35.0, 8.0, 6), (36.0, -5.0, 6)]
    for cx, cy, cnt in clusters:
        for k in range(cnt):
            bx, by = cx + rng.uniform(-5.5, 5.5), cy + rng.uniform(-5.0, 5.0)
            ix = max(0, min(nx - 1, int((bx / size_x + 0.5) * (nx - 1))))
            iy = max(0, min(ny - 1, int((by / size_y + 0.5) * (ny - 1))))
            sz = rng.uniform(1.6, 3.6)
            tbm = bmesh.new()
            # Center at gz - sz*0.05 so boulder is ~45% buried into the ground (ZERO floating!)
            make_cleaved_block(tbm, sz * 1.35, sz, sz * 0.72, rng.uniform(0, math.tau),
                               rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), bx, by, float(H[iy, ix]) - sz * 0.05, k * 29 + int(abs(cx)))
            tm = bpy.data.meshes.new("_bb"); tbm.to_mesh(tm); tbm.free()
            bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=28.0)
    obj.data.materials.append(MAT_SAND)

    # Sealed water volume
    Hw = np.full((24, 24), water_z, dtype=np.float64)
    wobj = heightmap_to_closed_mesh("_beach_water", Hw, size_x, size_y, base_z=-1.45)
    wobj.data.materials.append(MAT_WATER)
    return obj, wobj


# ============================================================
# 3. ISLANDS (v2):
# - True broken-ring lagoon archipelago (curved barrier spit enclosing a clear sheltered lagoon with 1 entrance pass!)
# - Unmistakable curved tombolo sandbar (10m wide, +1.1m above water) linking main island to secondary islet!
# - >35% walkable sandy beach / low landing bench on main island's sheltered side!
# - Asymmetric cliffed windward north-west face, eroded gullies, and walkable saddle (ZERO smooth iceberg cones!)
# ============================================================
def build_islands():
    nx, ny = 240, 200
    size_x, size_y = 180.0, 150.0
    H = np.zeros((ny, nx), dtype=np.float64)
    water_z = 2.60

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            wx = x + 7.5 * fbm(Vector((x * 0.032, y * 0.032, 1.2)), octaves=3)
            wy = y + 7.5 * fbm(Vector((x * 0.032 + 4.1, y * 0.032 - 2.3, 2.5)), octaves=3)
            h = 0.5

            # 1. Main Island (-28, +10): Broad walkable leeward landing bench (>35% shoreline) + steep cliffed windward NW spine + central saddle!
            d_main = math.hypot((wx + 28.0) / 44.0, (wy - 10.0) / 32.0)
            if d_main < 1.25:
                # Broad low walkable coastal bench / beach (z = 3.8..4.8m)
                bench = 4.2 * (1.0 - smoothstep(0.65, 1.12, d_main))
                # Steep terraced windward ridge on the north-west half (y > +8 or x < -32)
                d_ridge, t_r = dist_seg(wx, wy, -56.0, 14.0, -6.0, 28.0)
                # Central walkable saddle dip around t_r ~ 0.52!
                saddle = 1.0 - 0.48 * math.exp(-((t_r - 0.52) / 0.16) ** 2)
                r_h = 23.5 * saddle * (1.0 - smoothstep(6.0, 22.0, d_ridge))
                # Horizontal geological strata ledges & eroded gullies
                r_h += 1.2 * math.sin(r_h * 0.95) * smoothstep(5.0, 15.0, r_h)
                r_h *= (0.78 + 0.38 * ridged_fbm(Vector((wx * 0.06, wy * 0.06, 3.3)), octaves=3))
                h = max(h, max(bench, r_h))

            # 2. Curved Barrier-Reef Spit wrapping around south-east (-26, -34 -> +14, -26) creating an ENCLOSED LAGOON with entrance pass!
            lag_dx, lag_dy = wx + 10.0, wy + 8.0
            lag_r = math.hypot(lag_dx, lag_dy)
            lag_a = math.atan2(lag_dy, lag_dx)  # -pi..-0.25 wraps south-west to south-east!
            if -2.55 < lag_a < -0.45:
                d_spit = abs(lag_r - 36.0)
                end_t = smoothstep(-2.55, -2.15, lag_a) * (1.0 - smoothstep(-0.85, -0.45, lag_a))
                if d_spit < 9.5:
                    spit_h = (5.2 + 2.5 * ridged_fbm(Vector((x * 0.08, y * 0.08, 5.1)), octaves=2)) * (1.0 - smoothstep(2.5, 8.8, d_spit)) * end_t
                    h = max(h, spit_h)

            # 3. Secondary Flat-Topped Rocky Islet (+44, -6) with landing shelf
            d_is2 = math.hypot((wx - 44.0) / 22.0, (wy + 6.0) / 18.0)
            if d_is2 < 1.25:
                bench2 = 3.9 * (1.0 - smoothstep(0.60, 1.12, d_is2))
                top2 = 13.5 * (1.0 - smoothstep(0.32, 0.78, d_is2)) * (0.82 + 0.32 * ridged_fbm(Vector((wx * 0.07, wy * 0.07, 6.1)), octaves=3))
                h = max(h, max(bench2, top2))

            # 4. CLEAR, UNMISTAKABLE CURVED TOMBOLO SANDBAR (10m wide, +1.25m above water_z=2.60 -> z=3.85m!) linking Main Island to Islet 2!
            d_tom, t_tom = dist_seg(x, y, -2.0, 2.0, 32.0, -5.0)
            tom_y_off = 5.5 * math.sin(t_tom * math.pi)
            d_tom_c = abs((y - (2.0 + t_tom * (-7.0))) - tom_y_off)
            if -0.05 < t_tom < 1.05 and d_tom_c < 9.0:
                tom_h = 3.90 * (1.0 - smoothstep(4.0, 8.5, d_tom_c))
                h = max(h, tom_h)

            H[j, i] = max(0.3, h)

    obj = heightmap_to_closed_mesh("SM_Coastal_Islands", H, size_x, size_y, base_z=-1.5)
    bm = bmesh.new(); bm.from_mesh(obj.data)
    # 1 natural jointed offshore sea stack on the windward north-east flank (not uniform pegs!)
    add_jointed_sea_stack(bm, 48.0, 28.0, 0.6, 7.5, 5.8, 12.5, 333)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_ROCK)

    Hw = np.full((24, 24), water_z, dtype=np.float64)
    wobj = heightmap_to_closed_mesh("_islands_water", Hw, size_x, size_y, base_z=-1.45)
    wobj.data.materials.append(MAT_WATER)
    return obj, wobj


# ============================================================
# 4. DESERT (v2):
# - 4 TRUE CRESCENT BARCHAN DUNES on flat hard desert pavement (reg) with 10-14 deg windward stoss, RAZOR brink, 33 deg leeward slip-face, and downwind horns!
# - ZERO oversized mesh ripples! Clean smooth sand!
# - Irregular angular stratified sandstone MESA with hard caprock rim, stepped ledges, vertical joints & grounded talus apron (ZERO buckets/plugs!)
# - ZERO mesh seams!
# ============================================================
def eval_barchan(x, y, cx, cy, span, height, wind_ang_deg=20.0):
    """True crescent barchan dune: wind blows along +local_x, horns point downwind (+local_x), steep 33 deg concave slip-face on leeward side!"""
    ca, sa = math.cos(math.radians(-wind_ang_deg)), math.sin(math.radians(-wind_ang_deg))
    lx = (x - cx) * ca - (y - cy) * sa
    ly = (x - cx) * sa + (y - cy) * ca
    # Normalize lateral coordinate u in [-1, 1] across the dune wings
    u = ly / (span * 0.5)
    if abs(u) >= 1.0:
        return 0.0
    # Crescent brink curves downwind (+lx) toward the two pointed horns!
    brink_x = span * 0.34 * (u * u) - span * 0.08
    # Height along the crescent crest tapers smoothly to 0 at the horn tips
    crest_h = height * ((1.0 - u * u) ** 1.15)
    if crest_h <= 0.02:
        return 0.0
    # Windward stoss slope (lx < brink_x): gentle ~12 deg slope (~4.5 * crest_h horizontal run)
    if lx <= brink_x:
        run_w = max(4.0, crest_h * 4.2 + span * 0.14 * (1.0 - u * u))
        d = brink_x - lx
        if d >= run_w:
            return 0.0
        t = 1.0 - d / run_w
        return crest_h * (t ** 1.35)
    else:
        # Leeward slip-face (lx > brink_x): SHARP 33 deg angle of repose (tan(33 deg) = 0.65)!
        run_s = crest_h / 0.65
        d = lx - brink_x
        if d >= run_s:
            return 0.0
        return crest_h * (1.0 - d / run_s)


def build_desert():
    nx, ny = 260, 220
    size_x, size_y = 150.0, 130.0
    H = np.zeros((ny, nx), dtype=np.float64)

    # 4 distinct crescent barchan dunes of varying sizes (wind blowing from NW -> SE so slip-faces & horns face the hero camera!)
    barchans = [
        (-16.0, -16.0, 42.0, 10.5, -55.0),
        ( 28.0, -24.0, 34.0,  8.2, -52.0),
        ( 22.0,  16.0, 48.0, 12.0, -58.0),
        (-42.0, -26.0, 26.0,  6.2, -50.0),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Flat hard desert pavement (reg) between the dunes so their crescent silhouettes pop!
            h = 1.2 + 0.35 * fbm(Vector((x * 0.025, y * 0.025, 1.4)), octaves=2)

            # Superimpose the 4 true crescent barchan dunes (max preserves razor-sharp brinks!)
            for bx, by, bspan, bh, bang in barchans:
                h = max(h, 1.2 + eval_barchan(x, y, bx, by, bspan, bh, bang))

            # Irregular angular stratified sandstone MESA on back-west (-34, +24) with hard caprock, stepped ledges & talus apron!
            # Elongated irregular L-shaped angular footprint (NOT a round bucket!)
            d_m1, _ = dist_seg(x, y, -50.0, 18.0, -22.0, 32.0)
            d_m2, _ = dist_seg(x, y, -26.0, 30.0, -12.0, 18.0)
            d_m = min(d_m1, d_m2) + 3.2 * fbm(Vector((x * 0.08, y * 0.08, 7.1)), octaves=3)
            if d_m < 24.0:
                # Sweeping 28 deg talus apron (d_m 10..24) + steep stepped cliff (d_m 5..10) + flat hard caprock (d_m < 5)!
                apron = 8.5 * (1.0 - smoothstep(8.0, 23.0, d_m))
                cliff = 22.5 * (1.0 - smoothstep(4.5, 10.5, d_m))
                # Hard horizontal sedimentary caprock & stepped benches
                mesa = max(apron, cliff)
                mesa += 1.35 * math.sin(mesa * 1.15) * smoothstep(6.0, 18.0, mesa)
                # Vertical joint notches carved into the cliff rim
                joint = 1.0 - 0.16 * (1.0 - ridged_fbm(Vector((x * 0.14, y * 0.14, 9.2)), octaves=2)) * smoothstep(8.0, 18.0, mesa)
                h = max(h, 1.2 + mesa * joint)

            H[j, i] = max(0.0, h)

    obj = heightmap_to_closed_mesh("SM_Coastal_Desert", H, size_x, size_y, base_z=-1.5)

    # Clustered half-buried sandstone talus blocks grounded firmly on the mesa apron!
    bm = bmesh.new(); bm.from_mesh(obj.data)
    rng = random.Random(404)
    for k in range(14):
        bx, by = rng.uniform(-52.0, -12.0), rng.uniform(6.0, 20.0)
        ix = max(0, min(nx - 1, int((bx / size_x + 0.5) * (nx - 1))))
        iy = max(0, min(ny - 1, int((by / size_y + 0.5) * (ny - 1))))
        sz = rng.uniform(1.6, 3.4)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz * 1.4, sz, sz * 0.65, rng.uniform(0, math.tau),
                           rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), bx, by, float(H[iy, ix]) - sz * 0.08, k * 37 + 11)
        tm = bpy.data.meshes.new("_db"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=22.0)  # Razor-sharp barchan brinks & mesa caprock ledges!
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
    ("SM_Coastal_Ocean",   build_ocean,   "v2_ocean",
     (  28.0, -126.0,  42.0), (  0.0,   4.0,  6.0), 32.0, (  4.0, -24.0, 3.85), (0.0, 0.0, 260.0), 175.0),
    ("SM_Coastal_Beach",   build_beach,   "v2_beach",
     (  28.0, -108.0,  38.0), ( -2.0,   4.0,  4.0), 32.0, ( -4.0,  -4.0, 3.55), (0.0, 0.0, 220.0), 152.0),
    ("SM_Coastal_Islands", build_islands, "v2_islands",
     (  22.0, -150.0,  58.0), (  0.0,   0.0,  5.5), 32.0, ( 14.0,  -1.0, 3.90), (0.0, 0.0, 290.0), 196.0),
    ("SM_Coastal_Desert",  build_desert,  "v2_desert",
     (  32.0, -122.0,  46.0), ( -4.0,   2.0,  5.5), 32.0, (  4.0, -34.0, 1.35), (0.0, 0.0, 240.0), 165.0),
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
    scene.render.resolution_x = 800; scene.render.resolution_y = 500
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
print("COASTAL_V2_ALL_OK", flush=True)
