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


MAT_ROCK   = make_clay_mat("Clay_Rock",   (0.50, 0.50, 0.52), 0.85)
MAT_SAND   = make_clay_mat("Clay_Sand",   (0.60, 0.57, 0.50), 0.86)
MAT_DESERT = make_clay_mat("Clay_Desert", (0.62, 0.56, 0.46), 0.88)
MAT_WATER  = make_clay_mat("Clay_Water",  (0.24, 0.40, 0.52), 0.14)
MAT_OCEAN  = make_clay_mat("Clay_Ocean",  (0.26, 0.42, 0.54), 0.18)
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


def smooth_outer_feather(H, margin=0.14):
    ny, nx = H.shape
    ys = np.linspace(-1.0, 1.0, ny)[:, None]
    xs = np.linspace(-1.0, 1.0, nx)[None, :]
    ty = np.clip((np.abs(ys) - (1.0 - margin)) / margin, 0.0, 1.0)
    tx = np.clip((np.abs(xs) - (1.0 - margin)) / margin, 0.0, 1.0)
    wy = 1.0 - ty * ty * ty * (ty * (ty * 6.0 - 15.0) + 10.0)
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


def crisp_shading(obj, sharp_deg=30.0):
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


# ============================================================
# 1. OCEAN: Directional Gerstner-style rolling swells, submerged reef shelf, jagged wave-cut sea stacks & surf surge!
# ============================================================
def build_ocean():
    nx, ny = 220, 190
    size_x, size_y = 160.0, 140.0
    # Sculpted ocean swell mesh (Gerstner-inspired asymmetric wave crests + cross-chop)
    Hw = np.zeros((ny, nx), dtype=np.float64)
    Hr = np.zeros((ny, nx), dtype=np.float64)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Primary directional ocean swell (angled ~20 deg) with sharpened Gerstner crests
            ph1 = (x * 0.14 + y * 0.36) + 1.8 * fbm(Vector((x * 0.02, y * 0.02, 1.1)), octaves=2)
            s1 = math.sin(ph1)
            w1 = 2.1 * (s1 + 0.36 * math.sin(2.0 * ph1 - 0.5))
            # Secondary diagonal cross-swell
            ph2 = (-x * 0.24 + y * 0.22) + 1.2 * fbm(Vector((x * 0.03, y * 0.03, 2.3)), octaves=2)
            w2 = 0.85 * (math.sin(ph2) + 0.25 * math.sin(2.0 * ph2))
            # Fine wind chop
            w3 = 0.42 * fbm(Vector((x * 0.12, y * 0.12, 3.7)), octaves=3)

            # Reef shoaling amplifies waves near the central reef bank
            d_reef = math.hypot((x + 12.0) / 48.0, (y - 6.0) / 36.0)
            shoal = 1.0 + 0.45 * (1.0 - smoothstep(0.3, 1.1, d_reef))
            Hw[j, i] = 3.2 + (w1 + w2 + w3) * shoal

            # Seabed & emerging wave-cut basalt sea stacks / reef skerries!
            bed = 0.2 + 2.2 * (1.0 - smoothstep(0.25, 1.05, d_reef))
            bed += 0.6 * fbm(Vector((x * 0.05, y * 0.05, 5.1)), octaves=3)
            # Stack 1: Dramatic tall jagged sea stack (-18, 12, 22m tall)
            ds1 = math.hypot((x + 18.0) / 11.5, (y - 12.0) / 9.5)
            if ds1 < 1.35:
                st1 = 22.0 * ((1.0 - smoothstep(0.15, 1.18, ds1)) ** 1.25)
                st1 *= (0.78 + 0.40 * ridged_fbm(Vector((x * 0.12, y * 0.12, 1.4)), octaves=3))
                bed = max(bed, st1)
            # Stack 2: Tilted companion skerry (+22, -8, 13m tall)
            ds2 = math.hypot((x - 22.0) / 9.0, (y + 8.0) / 7.5)
            if ds2 < 1.35:
                st2 = 13.5 * ((1.0 - smoothstep(0.12, 1.15, ds2)) ** 1.3)
                st2 *= (0.76 + 0.42 * ridged_fbm(Vector((x * 0.14, y * 0.14, 4.2)), octaves=3))
                bed = max(bed, st2)
            # Low surf-washed reef rocks (+2, -22, 6m)
            ds3 = math.hypot((x - 2.0) / 7.0, (y + 22.0) / 5.5)
            if ds3 < 1.25:
                bed = max(bed, 6.2 * (1.0 - smoothstep(0.1, 1.15, ds3)))
            Hr[j, i] = max(0.0, bed)

    Hr = smooth_outer_feather(Hr, margin=0.14)
    # Main exported static mesh = seabed + sea stacks + reef (water rendered as companion ocean swell)
    obj = heightmap_to_mesh("SM_Coastal_Ocean", Hr, size_x, size_y)
    # Add cleaved basalt buttress slabs around the sea stacks
    bm = bmesh.new(); bm.from_mesh(obj.data)
    rng = random.Random(101)
    for cx, cy, n_b, r_min, r_max in ((-18.0, 12.0, 10, 7.0, 15.0), (22.0, -8.0, 8, 5.5, 11.5)):
        for k in range(n_b):
            a = rng.uniform(0, math.tau)
            r = rng.uniform(r_min, r_max)
            bx, by = cx + r * math.cos(a), cy + r * math.sin(a)
            sz = rng.uniform(2.2, 5.0)
            tbm = bmesh.new()
            make_cleaved_block(tbm, sz * 1.3, sz, sz * 0.9, rng.uniform(0, math.tau),
                               rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), bx, by, 2.2 + sz * 0.25, k * 19 + int(abs(cx)))
            tm = bpy.data.meshes.new("_ob"); tbm.to_mesh(tm); tbm.free()
            bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=26.0)
    obj.data.materials.append(MAT_ROCK)

    wobj = heightmap_to_mesh("_ocean_swells", Hw, size_x * 0.94, size_y * 0.94)
    for p in wobj.data.polygons:
        p.use_smooth = True
    wobj.data.materials.append(MAT_OCEAN)
    return obj, wobj


# ============================================================
# 2. BEACH: Sweeping crescent sandy cove, gentle 3 deg foreshore, tidal berm, wind-sculpted backshore dunes & rocky flanking headland!
# ============================================================
def build_beach():
    nx, ny = 220, 185
    size_x, size_y = 140.0, 110.0
    H = np.zeros((ny, nx), dtype=np.float64)
    water_z = 2.0

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Curved crescent shoreline: sea on -Y (front), sandy beach & dunes rising toward +Y (back)
            shore_y = -12.0 + 18.0 * ((x / 60.0) ** 2) - 4.0 * math.sin(x * 0.05)
            d_land = y - shore_y  # <0 is sea, >0 is land

            if d_land < 0.0:
                # Gently sloping submerged sandy seabed
                h = max(0.2, water_z + 0.08 * d_land)
            else:
                # Foreshore (3-4 deg) -> distinct tidal berm at d_land ~ 14m -> undulating wind-blown backshore dunes!
                foreshore = water_z + 0.14 * min(d_land, 14.0)
                berm = 1.15 * math.exp(-((d_land - 15.0) / 5.5) ** 2)
                dune_m = smoothstep(16.0, 32.0, d_land)
                dunes = dune_m * (5.2 + 4.8 * (0.5 + 0.5 * fbm(Vector((x * 0.042, y * 0.042, 2.2)), octaves=3))
                                  + 1.4 * math.sin(x * 0.09 + y * 0.12 + 2.0 * fbm(Vector((x * 0.03, y * 0.03, 5.0)), octaves=2)))
                h = foreshore + berm + dunes

            # Dramatic rocky wave-cut headland framing the west flank (x < -28)
            if x < -20.0:
                d_hd = math.hypot((x + 48.0) / 28.0, (y - 6.0) / 36.0)
                if d_hd < 1.25:
                    hd_h = 19.5 * (1.0 - smoothstep(0.35, 1.15, d_hd))
                    hd_h *= (0.78 + 0.38 * ridged_fbm(Vector((x * 0.07, y * 0.07, 3.1)), octaves=3))
                    h = max(h, hd_h)

            # Low rocky tide-pool outcrop on the east point (x > +36, y ~ -8)
            d_ep = math.hypot((x - 46.0) / 18.0, (y + 4.0) / 16.0)
            if d_ep < 1.2:
                ep_h = 7.5 * (1.0 - smoothstep(0.3, 1.15, d_ep)) * (0.8 + 0.35 * ridged_fbm(Vector((x * 0.09, y * 0.09, 6.2)), octaves=2))
                h = max(h, ep_h)

            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, margin=0.12)
    obj = heightmap_to_mesh("SM_Coastal_Beach", H, size_x, size_y)

    # Scattered wave-tumbled coastal boulders along headland base & east tide-pools
    bm = bmesh.new(); bm.from_mesh(obj.data)
    rng = random.Random(202)
    for k in range(18):
        if k < 12:
            bx, by = rng.uniform(-42.0, -18.0), rng.uniform(-16.0, 12.0)
        else:
            bx, by = rng.uniform(32.0, 50.0), rng.uniform(-14.0, 8.0)
        ix = max(0, min(nx - 1, int((bx / size_x + 0.5) * (nx - 1))))
        iy = max(0, min(ny - 1, int((by / size_y + 0.5) * (ny - 1))))
        sz = rng.uniform(1.4, 3.4)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz * 1.35, sz, sz * 0.65, rng.uniform(0, math.tau),
                           rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), bx, by, float(H[iy, ix]) + sz * 0.15, k * 29 + 7)
        tm = bpy.data.meshes.new("_bb"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=32.0)
    obj.data.materials.append(MAT_SAND)

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, -24.0, water_z))
    wobj = bpy.context.active_object
    wobj.scale = (size_x * 0.90, size_y * 0.52, 1.0)
    wobj.data.materials.append(MAT_WATER)
    return obj, wobj


# ============================================================
# 3. ISLANDS: Prehistoric coastal archipelago — main ridged island w/ sheltered lagoon bay, secondary islet + curved sandbar tombolo, outer sea stacks!
# ============================================================
def build_islands():
    nx, ny = 240, 200
    size_x, size_y = 180.0, 150.0
    H = np.zeros((ny, nx), dtype=np.float64)
    water_z = 2.6

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            wx = x + 9.0 * fbm(Vector((x * 0.032, y * 0.032, 1.2)), octaves=3)
            wy = y + 9.0 * fbm(Vector((x * 0.032 + 4.1, y * 0.032 - 2.3, 2.5)), octaves=3)
            h = 0.4

            # 1. Main asymmetric ridged island (-24, +6) with steep windward north cliff & leeward sheltered sandy cove
            d_main = math.hypot((wx + 24.0) / 42.0, (wy - 6.0) / 30.0)
            if d_main < 1.25:
                # Sheltered crescent bay carved into south-east side of main island
                d_bay = math.hypot((wx + 8.0) / 17.0, (wy + 12.0) / 15.0)
                bay_cut = 1.0 - 0.88 * (1.0 - smoothstep(0.35, 1.05, d_bay))
                ridge_n = 0.72 + 0.52 * ridged_fbm(Vector((wx * 0.045, wy * 0.045, 3.3)), octaves=4)
                # Asymmetric peak shifted toward north-west windward cliff
                peak_shift = 1.0 + 0.35 * smoothstep(-10.0, 22.0, wy)
                im = 28.0 * ((1.0 - smoothstep(0.08, 1.15, d_main)) ** 1.35) * ridge_n * peak_shift * bay_cut
                h = max(h, im)

            # 2. Secondary twin islet (+38, -10)
            d_is2 = math.hypot((wx - 38.0) / 22.0, (wy + 10.0) / 17.0)
            if d_is2 < 1.25:
                r2 = 0.78 + 0.42 * ridged_fbm(Vector((wx * 0.06, wy * 0.06, 6.1)), octaves=3)
                h = max(h, 15.5 * ((1.0 - smoothstep(0.1, 1.15, d_is2)) ** 1.3) * r2)

            # 3. Curved low-tide sandbar / tombolo linking main island to secondary islet!
            d_tom, t_tom = dist_seg(x, y, -4.0, -4.0, 26.0, -9.0)
            tom_curve = abs((y + 6.5) - 6.0 * math.sin(t_tom * math.pi))
            if t_tom > 0.02 and t_tom < 0.98 and tom_curve < 8.0:
                tom_h = 3.65 * (1.0 - smoothstep(2.0, 7.5, tom_curve))
                h = max(h, tom_h)

            # 4. Outer rocky sea stack (+46, +26) & western skerry (-64, -22)
            for sx, sy, sr, sh_p in ((46.0, 26.0, 10.0, 14.0), (-64.0, -22.0, 8.5, 10.5)):
                ds = math.hypot((wx - sx) / sr, (wy - sy) / (sr * 0.82))
                if ds < 1.2:
                    h = max(h, sh_p * ((1.0 - smoothstep(0.1, 1.12, ds)) ** 1.25) * (0.8 + 0.35 * ridged_fbm(Vector((x * 0.1, y * 0.1, 8.2)), octaves=3)))

            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, margin=0.10)
    obj = heightmap_to_mesh("SM_Coastal_Islands", H, size_x, size_y)
    crisp_shading(obj, sharp_deg=28.0)
    obj.data.materials.append(MAT_ROCK)

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, water_z))
    wobj = bpy.context.active_object
    wobj.scale = (size_x * 0.94, size_y * 0.94, 1.0)
    wobj.data.materials.append(MAT_WATER)
    return obj, wobj


# ============================================================
# 4. DESERT: Razor-sharp sinuous barchan/transverse sand dunes (steep 33 deg slip-faces vs gentle windward slopes), wind-carved stratified sandstone yardangs/mesa, dry wadi!
# ============================================================
def build_desert():
    nx, ny = 240, 210
    size_x, size_y = 150.0, 130.0
    H = np.zeros((ny, nx), dtype=np.float64)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Sinuous domain-warped dune phase for sharp-crested asymmetric dunes!
            warp_y = y + 14.0 * math.sin(x * 0.042 + 0.5) + 8.5 * fbm(Vector((x * 0.024, y * 0.024, 1.7)), octaves=2)
            # Asymmetric sawtooth-like dune profile (gentle windward slope, SHARP 33 deg leeward slip-face!)
            def dune_wave(coord, period):
                u = (coord / period) % 1.0
                # Windward stoss slope: 0..0.72 rises smoothly; leeward slip-face: 0.72..1.0 drops steeply with razor crest!
                if u < 0.72:
                    t = u / 0.72
                    return (t ** 1.25)
                else:
                    t = (1.0 - u) / 0.28
                    return (t ** 1.05)

            d1 = dune_wave(warp_y + 12.0, 44.0) * 14.5
            d2 = dune_wave(warp_y * 0.85 - x * 0.35 + 22.0, 32.0) * 6.5
            # Modulate dune heights so they form distinct sweeping barchan ridges & interdune hollows
            env = 0.45 + 0.55 * (0.5 + 0.5 * fbm(Vector((x * 0.018, y * 0.018, 4.1)), octaves=3))
            h = 1.6 + (d1 * 0.78 + d2 * 0.45) * env

            # Subtle wind-ripple corrugations on gentle windward slopes
            h += 0.28 * math.sin(warp_y * 1.15 + x * 0.12)

            # Dry winding desert wadi / interdune depression running across foreground
            wadi_y = -24.0 + 10.0 * math.sin(x * 0.045 - 0.6)
            dw = abs(y - wadi_y)
            if dw < 10.0:
                h = h * smoothstep(2.5, 9.5, dw) + 1.1 * (1.0 - smoothstep(2.5, 9.5, dw))

            # Wind-carved stratified sandstone mesa / yardang outcrop emerging on the back-west (+22, -32)
            dy_m = math.hypot((x + 34.0) / 22.0, (y - 24.0) / 14.0)
            if dy_m < 1.25:
                mesa = 24.0 * (1.0 - smoothstep(0.42, 1.08, dy_m))
                # Hard horizontal sedimentary sandstone strata benches!
                mesa += 1.4 * math.sin(mesa * 0.95) * smoothstep(4.0, 14.0, mesa)
                mesa *= (0.85 + 0.28 * ridged_fbm(Vector((x * 0.08, y * 0.08, 7.2)), octaves=3))
                h = max(h, mesa)

            # Secondary wind-scoured yardang fin (+36, +18)
            dy_2 = math.hypot((x - 36.0) / 16.0, (y - 18.0) / 8.5)
            if dy_2 < 1.2:
                y2 = 14.5 * (1.0 - smoothstep(0.32, 1.05, dy_2))
                y2 += 0.9 * math.sin(y2 * 1.1) * smoothstep(3.0, 10.0, y2)
                h = max(h, y2)

            H[j, i] = max(0.0, h)

    H = smooth_outer_feather(H, margin=0.14)
    obj = heightmap_to_mesh("SM_Coastal_Desert", H, size_x, size_y)
    # Scatter wind-eroded sandstone talus blocks at the foot of the mesa
    bm = bmesh.new(); bm.from_mesh(obj.data)
    rng = random.Random(404)
    for k in range(12):
        bx, by = rng.uniform(-52.0, -16.0), rng.uniform(6.0, 22.0)
        ix = max(0, min(nx - 1, int((bx / size_x + 0.5) * (nx - 1))))
        iy = max(0, min(ny - 1, int((by / size_y + 0.5) * (ny - 1))))
        sz = rng.uniform(1.4, 3.2)
        tbm = bmesh.new()
        make_cleaved_block(tbm, sz * 1.4, sz, sz * 0.65, rng.uniform(0, math.tau),
                           rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), bx, by, float(H[iy, ix]) + sz * 0.15, k * 37 + 11)
        tm = bpy.data.meshes.new("_db"); tbm.to_mesh(tm); tbm.free()
        bm.from_mesh(tm); bpy.data.meshes.remove(tm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data); bm.free()
    crisp_shading(obj, sharp_deg=24.0)  # Crisp dune slip-face crests & sandstone strata!
    obj.data.materials.append(MAT_DESERT)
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
sun = bpy.context.active_object; sun.data.energy = 4.6; sun.data.angle = math.radians(1.4)
sun.rotation_euler = (math.radians(66.0), math.radians(14.0), math.radians(40.0))

world = bpy.context.scene.world or bpy.data.worlds.new("StudioWorld")
bpy.context.scene.world = world
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0); bg.inputs["Strength"].default_value = 0.45

bpy.ops.mesh.primitive_plane_add(size=2400.0, location=(0.0, 0.0, -0.05))
gnd = bpy.context.active_object
gnd.data.materials.append(make_clay_mat("Clay_Ground", (0.24, 0.26, 0.28), 0.95))

bpy.ops.object.camera_add(location=(0.0, -120.0, 50.0))
cam = bpy.context.active_object; cam.data.clip_end = 6000.0
bpy.context.scene.camera = cam

scene = bpy.context.scene
scene.render.engine = 'CYCLES'; scene.cycles.device = 'CPU'
scene.cycles.samples = 14; scene.cycles.use_denoising = True

human_obj = create_human_ref("Human_180cm", (0, 0, 0))

specs = [
    ("SM_Coastal_Ocean",   build_ocean,   "v1_ocean",
     (  28.0, -128.0,  42.0), (  0.0,   4.0,  6.0), 32.0, (  2.0, -22.0, 6.2), (0.0, 0.0, 260.0), 175.0),
    ("SM_Coastal_Beach",   build_beach,   "v1_beach",
     (  32.0, -112.0,  38.0), ( -4.0,   4.0,  4.0), 32.0, (  6.0,  -4.0, 3.2), (0.0, 0.0, 220.0), 152.0),
    ("SM_Coastal_Islands", build_islands, "v1_islands",
     (  24.0, -155.0,  58.0), (  0.0,   2.0,  6.0), 32.0, ( 10.0,  -6.0, 3.7), (0.0, 0.0, 290.0), 196.0),
    ("SM_Coastal_Desert",  build_desert,  "v1_desert",
     (  36.0, -126.0,  44.0), ( -2.0,   4.0,  6.5), 32.0, (  6.0, -24.0, 1.3), (0.0, 0.0, 240.0), 165.0),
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
print("COASTAL_V1_ALL_OK", flush=True)
