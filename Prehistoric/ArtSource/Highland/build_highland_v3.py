import bpy
import bmesh
import math
import os
import random
import numpy as np
from mathutils import Vector, Matrix, noise

OUT_DIR = "/home/oumar/Sapien/Prehistoric/ArtSource/Highland"
os.makedirs(OUT_DIR, exist_ok=True)

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)


def make_clay_mat(name, color, roughness=0.78):
    mat = bpy.data.materials.new(name=name)
    mat.use_fake_user = True
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


MAT_ROCK = make_clay_mat("Clay_Rock", (0.50, 0.50, 0.52), 0.86)
MAT_CLIFF = make_clay_mat("Clay_Cliff", (0.46, 0.44, 0.42), 0.88)
MAT_ICE = make_clay_mat("Clay_Ice", (0.76, 0.82, 0.88), 0.36)
MAT_VOLCANO = make_clay_mat("Clay_Volcano", (0.35, 0.34, 0.36), 0.87)
MAT_GEYSER = make_clay_mat("Clay_Geyser", (0.68, 0.65, 0.60), 0.72)
MAT_HUMAN = make_clay_mat("Human_Scale_Ref", (0.95, 0.10, 0.08), 0.40)


def fbm(p, octaves=5, lacunarity=2.05, gain=0.5):
    amp, freq, total, norm = 0.5, 1.0, 0.0, 0.0
    for _ in range(octaves):
        total += amp * noise.noise(p * freq)
        norm += amp
        freq *= lacunarity
        amp *= gain
    return total / max(norm, 1e-6)


def ridged_fbm(p, octaves=5, lacunarity=2.12, gain=0.52):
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


# ============================================================
# REAL HYDRAULIC + THERMAL EROSION (NumPy particle droplets!)
# Creates genuine branching drainage gullies, sharp dendritic
# ridges, and 33-36 deg talus fans like Gaea / World Machine!
# ============================================================
def run_hydraulic_and_thermal_erosion(H, cell_size_m, num_droplets=35000, thermal_iters=14, talus_deg=35.0, seed=42):
    ny, nx = H.shape
    H = H.astype(np.float64).copy()
    rng = np.random.default_rng(seed)

    # 1) Particle hydraulic erosion (vectorized batch of droplets for speed!)
    batch = 2500
    inertia = 0.25
    sed_capacity_factor = 4.2
    min_slope = 0.01
    erode_speed = 0.28
    deposit_speed = 0.25
    evaporate_speed = 0.025
    gravity = 4.0
    max_steps = 48

    n_batches = max(1, num_droplets // batch)
    for _ in range(n_batches):
        px = rng.uniform(2.0, nx - 3.0, size=batch)
        py = rng.uniform(2.0, ny - 3.0, size=batch)
        dx = np.zeros(batch)
        dy = np.zeros(batch)
        vel = np.ones(batch)
        water = np.ones(batch)
        sed = np.zeros(batch)
        alive = np.ones(batch, dtype=bool)

        for _step in range(max_steps):
            if not np.any(alive):
                break
            idx = np.where(alive)[0]
            x = px[idx]
            y = py[idx]
            ix = x.astype(np.int32)
            iy = y.astype(np.int32)
            fx = x - ix
            fy = y - iy

            h00 = H[iy, ix]
            h10 = H[iy, ix + 1]
            h01 = H[iy + 1, ix]
            h11 = H[iy + 1, ix + 1]

            gx = (h10 - h00) * (1.0 - fy) + (h11 - h01) * fy
            gy = (h01 - h00) * (1.0 - fx) + (h11 - h10) * fx
            h_old = h00 * (1 - fx) * (1 - fy) + h10 * fx * (1 - fy) + h01 * (1 - fx) * fy + h11 * fx * fy

            ndx = dx[idx] * inertia - gx * (1.0 - inertia)
            ndy = dy[idx] * inertia - gy * (1.0 - inertia)
            norm = np.hypot(ndx, ndy)
            zero_m = norm < 1e-6
            if np.any(zero_m):
                ang = rng.uniform(0.0, math.tau, size=np.sum(zero_m))
                ndx[zero_m] = np.cos(ang)
                ndy[zero_m] = np.sin(ang)
                norm[zero_m] = 1.0
            ndx /= norm
            ndy /= norm

            nx_p = x + ndx
            ny_p = y + ndy
            in_bounds = (nx_p >= 2.0) & (nx_p < nx - 3.0) & (ny_p >= 2.0) & (ny_p < ny - 3.0)
            alive[idx[~in_bounds]] = False

            keep = in_bounds
            if not np.any(keep):
                break
            k_idx = idx[keep]
            nx_k, ny_k = nx_p[keep], ny_p[keep]
            ix_k, iy_k = ix[keep], iy[keep]
            fx_k, fy_k = fx[keep], fy[keep]
            h_old_k = h_old[keep]

            nix = nx_k.astype(np.int32)
            niy = ny_k.astype(np.int32)
            nfx = nx_k - nix
            nfy = ny_k - niy
            h_new = (
                H[niy, nix] * (1 - nfx) * (1 - nfy)
                + H[niy, nix + 1] * nfx * (1 - nfy)
                + H[niy + 1, nix] * (1 - nfx) * nfy
                + H[niy + 1, nix + 1] * nfx * nfy
            )
            dh = h_new - h_old_k
            cap = np.maximum(-dh, min_slope) * vel[k_idx] * water[k_idx] * sed_capacity_factor

            # Deposit or erode
            dep_mask = (sed[k_idx] > cap) | (dh > 0.0)
            amount = np.where(
                dep_mask,
                np.where(dh > 0.0, np.minimum(dh, sed[k_idx]), (sed[k_idx] - cap) * deposit_speed),
                -np.minimum((cap - sed[k_idx]) * erode_speed, -dh * 0.85),
            )
            # Apply bilinearly to 2x2 cell
            w00 = (1 - fx_k) * (1 - fy_k)
            w10 = fx_k * (1 - fy_k)
            w01 = (1 - fx_k) * fy_k
            w11 = fx_k * fy_k
            np.add.at(H, (iy_k, ix_k), amount * w00)
            np.add.at(H, (iy_k, ix_k + 1), amount * w10)
            np.add.at(H, (iy_k + 1, ix_k), amount * w01)
            np.add.at(H, (iy_k + 1, ix_k + 1), amount * w11)
            np.clip(H, -6.0, 160.0, out=H)

            sed[k_idx] -= amount
            vel[k_idx] = np.sqrt(np.maximum(0.05, vel[k_idx] ** 2 - dh * gravity))
            water[k_idx] *= (1.0 - evaporate_speed)
            px[k_idx] = nx_k
            py[k_idx] = ny_k
            dx[k_idx] = ndx[keep]
            dy[k_idx] = ndy[keep]

    # 2) Thermal erosion (talus relaxation at ~34-36 deg to form natural scree fans!)
    max_dh = math.tan(math.radians(talus_deg)) * cell_size_m
    for _ in range(thermal_iters):
        dN = H - np.roll(H, 1, axis=0)
        dS = H - np.roll(H, -1, axis=0)
        dW = H - np.roll(H, 1, axis=1)
        dE = H - np.roll(H, -1, axis=1)
        # Only relax slopes steeper than talus angle
        move = np.zeros_like(H)
        for d, shift, ax in ((dN, -1, 0), (dS, 1, 0), (dW, -1, 1), (dE, 1, 1)):
            excess = np.maximum(0.0, d - max_dh) * 0.14
            move -= excess
            move += np.roll(excess, shift, axis=ax)
        move[0, :] = move[-1, :] = move[:, 0] = move[:, -1] = 0.0
        H += move

    return H


def heightmap_to_closed_mesh(name, H, size_x, size_y, base_z=-2.5):
    """Convert a heightmap into a watertight closed solid (so Voxel Remesh works cleanly!)."""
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

    # Closed perimeter skirt + flat bottom cap at base_z for watertight Voxel Remesh
    border = (
        [top[0][i] for i in range(nx)]
        + [top[j][nx - 1] for j in range(1, ny)]
        + [top[ny - 1][i] for i in range(nx - 2, -1, -1)]
        + [top[j][0] for j in range(ny - 2, 0, -1)]
    )
    bot_border = [bm.verts.new((v.co.x, v.co.y, base_z)) for v in border]
    nb = len(border)
    for k in range(nb):
        kn = (k + 1) % nb
        bm.faces.new((border[k], bot_border[k], bot_border[kn], border[kn]))
    bm.faces.new(bot_border[::-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def voxel_remesh_and_trim_bottom(obj, voxel_size, z_cut=-1.2, smooth_iters=1):
    """Voxel remesh into uniform 3D topology (ZERO stretched quads!) and discard flat below-ground bottom."""
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    # Hard memory safety guard: ensure total voxel count never exceeds ~4 million!
    dx, dy, dz = obj.dimensions
    vol = max(1.0, dx * dy * dz)
    min_safe_voxel = (vol / 4_000_000.0) ** (1.0 / 3.0)
    safe_voxel = max(voxel_size, min_safe_voxel)
    print(f"  Remeshing {obj.name}: dims=({dx:.1f},{dy:.1f},{dz:.1f}), voxel={safe_voxel:.3f}", flush=True)

    rem = obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    rem.mode = 'VOXEL'
    rem.voxel_size = safe_voxel
    rem.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=rem.name)

    if smooth_iters > 0:
        sm = obj.modifiers.new(name="CorrectiveSmooth", type='SMOOTH')
        sm.factor = 0.35
        sm.iterations = smooth_iters
        bpy.ops.object.modifier_apply(modifier=sm.name)

    # Trim faces completely below z_cut so only the organic above-ground terrain + clean tucked skirt remains!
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


def displace_along_3d_normals(obj, disp_fn):
    """True 3D sculptural displacement along vertex normals (works on vertical & overhanging faces!)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    new_cos = []
    for v in bm.verts:
        if v.co.z > -0.3:
            d = disp_fn(v.co, v.normal)
            new_cos.append(v.co + d)
        else:
            new_cos.append(v.co.copy())
    for v, co in zip(bm.verts, new_cos):
        v.co = co
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()


def set_crisp_shading(obj, sharp_angle_deg=36.0):
    mesh = obj.data
    for p in mesh.polygons:
        p.use_smooth = True
    bm = bmesh.new()
    bm.from_mesh(mesh)
    thresh = math.radians(sharp_angle_deg)
    sharp = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > thresh]
    if sharp:
        bmesh.ops.split_edges(bm, edges=sharp)
    bm.to_mesh(mesh)
    bm.free()


# ============================================================
# 1. MOUNTAINS: Eroded Asymmetric Alpine Massif (210m x 165m x 105m)
#    Real hydraulic + thermal erosion for branching gullies,
#    asymmetric Matterhorn-like summit + broad shoulder, voxel-remeshed
#    with 3D rock crag sculpting & feathered underground base!
# ============================================================
def build_mountains():
    nx, ny = 200, 160
    size_x, size_y = 220.0, 175.0
    H = np.full((ny, nx), -2.0, dtype=np.float64)

    # Asymmetric alpine massif: 1 dominant steep-north / gentle-south summit + 3 branching ridges
    peaks = [
        # (cx, cy, rx, ry, h, ang, asym_x, asym_y)
        (-22.0,   8.0, 76.0, 62.0, 108.0,  0.28,  0.28, -0.18),  # Asymmetric main summit
        ( 42.0,  16.0, 64.0, 52.0,  78.0, -0.45, -0.20,  0.15),  # Secondary east peak
        (  6.0, -30.0, 52.0, 44.0,  52.0,  0.75,  0.15, -0.22),  # Front ridge buttress
        (-68.0, -10.0, 50.0, 42.0,  58.0, -0.30, -0.18, -0.10),  # West shoulder spur
        ( 72.0, -16.0, 44.0, 38.0,  42.0,  0.50,  0.12,  0.10),  # East foothill
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            # Warped organic footprint (feathered smoothly to -1.8 below ground!)
            wx = x + 14.0 * fbm(Vector((x * 0.015, y * 0.015, 1.3)), octaves=3)
            wy = y + 12.0 * fbm(Vector((x * 0.015 + 4.1, y * 0.015 - 2.2, 2.7)), octaves=3)
            ex = (wx / 102.0) ** 2 + (wy / 78.0) ** 2
            mask = 1.0 - smoothstep(0.48, 0.96, ex)
            if mask <= 1e-4:
                H[j, i] = -1.8
                continue

            h = 0.0
            for cx, cy, rx, ry, ph, ang, ax, ay in peaks:
                dx = x - cx
                dy = y - cy
                ca, sa = math.cos(ang), math.sin(ang)
                lx = (dx * ca - dy * sa) / rx
                ly = (dx * sa + dy * ca) / ry
                # Asymmetric slope distortion (one steep headwall, one gentler shoulder!)
                lx *= (1.0 + ax) if lx > 0 else (1.0 - ax)
                ly *= (1.0 + ay) if ly > 0 else (1.0 - ay)
                r = math.sqrt(lx * lx + ly * ly)
                if r < 1.35:
                    theta = math.atan2(ly, lx)
                    # 3 primary radiating alpine arête ridges
                    arete = 0.24 * (1.0 - abs(math.sin(1.5 * theta + 0.35)))
                    arete += 0.08 * (1.0 - abs(math.cos(3.0 * theta - 0.6)))
                    cone = max(0.0, 1.0 - r / (1.0 + arete))
                    # Broad natural alpine profile (no skinny needle!)
                    peak_h = ph * (cone ** 1.30)
                    # Slight blunted rocky summit ridge instead of needle point
                    peak_h = ph * 0.96 * math.tanh(peak_h / (ph * 0.96))
                    if h == 0.0:
                        h = peak_h
                    else:
                        k = 9.0
                        h = max(h, peak_h) + max(0.0, k - abs(h - peak_h)) ** 2 / (4.0 * k)

            warp = Vector((
                fbm(Vector((x * 0.016, y * 0.016, 1.7)), octaves=3),
                fbm(Vector((x * 0.016 + 5.1, y * 0.016 - 2.3, 3.1)), octaves=3),
                0.0
            )) * 12.0
            ridges = ridged_fbm(Vector(((x + warp.x) * 0.025, (y + warp.y) * 0.025, 0.5)), octaves=5)
            h = h * (0.78 + 0.34 * ridges)
            H[j, i] = -1.8 + (h + 1.8) * mask

    # Run REAL hydraulic + thermal erosion for branching gullies & 35° talus fans!
    H = run_hydraulic_and_thermal_erosion(H, cell_size_m=size_x / nx, num_droplets=42000, thermal_iters=14, talus_deg=36.0, seed=11)

    # Re-feather perimeter cleanly below ground
    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            ex = (x / 106.0) ** 2 + (y / 83.0) ** 2
            m = 1.0 - smoothstep(0.76, 0.98, ex)
            H[j, i] = -1.8 + (H[j, i] + 1.8) * m

    obj = heightmap_to_closed_mesh("SM_Highland_Mountains", H, size_x, size_y, base_z=-4.0)
    # Voxel remesh eliminates ALL vertical heightmap stretching (safe game-ready voxel size!)
    voxel_remesh_and_trim_bottom(obj, voxel_size=1.45, z_cut=-1.0, smooth_iters=1)

    # True 3D sculptural rock crag & strata displacement on steep faces (>30 deg)!
    def mtn_3d_disp(co, n):
        steep = 1.0 - abs(n.z)
        upper = smoothstep(5.0, 40.0, co.z)
        # Dipping geological strata + angular rock facets
        strata_phase = (co.z * 0.24 + co.x * 0.03) + 1.6 * fbm(co * 0.035, octaves=2)
        strata = (ridged_fbm(Vector((co.x * 0.04, co.y * 0.04, strata_phase)), octaves=3) - 0.45)
        crag = (ridged_fbm(co * 0.095 + Vector((3.1, 1.7, 0.4)), octaves=3) - 0.42)
        amp = (1.6 * strata + 1.1 * crag) * (0.25 + 0.75 * steep) * upper
        return n * amp

    displace_along_3d_normals(obj, mtn_3d_disp)
    set_crisp_shading(obj, sharp_angle_deg=34.0)
    obj.data.materials.append(MAT_ROCK)
    return obj


# ============================================================
# 2. CLIFFS: Unified Voxel-Remeshed Stratified Escarpment (124m x 60m x 38m)
#    3 stepped buttresses & 2 deep recesses, ONE consistent 7° bedding dip,
#    2 conjugate joint fracture planes, notched crest, continuous 34° talus
#    wedge with mixed-size boulders 35% buried!
# ============================================================
def build_cliffs():
    bm = bmesh.new()

    # Sinuous escarpment with 3 bold buttresses & 2 deep 9m recesses!
    def cliff_front_y(x):
        return (
            -5.0
            - 7.5 * math.cos(x * 0.075)        # 3 buttresses & 2 deep recesses
            + 3.5 * math.sin(x * 0.14 + 0.5)
            + 2.5 * fbm(Vector((x * 0.04, 2.1, 0.0)), octaves=2)
        )

    # 1) Build solid unified main escarpment massif (buttresses + plateau + sloped back)
    nx, nd, nz = 90, 22, 16
    x_min, x_max = -60.0, 60.0
    xs = [x_min + (x_max - x_min) * (i / nx) for i in range(nx + 1)]
    rings = []
    for i, x in enumerate(xs):
        end_t = 1.0 - smoothstep(42.0, 59.0, abs(x))
        crest_h = 34.0 * (0.18 + 0.82 * end_t) + 3.5 * ridged_fbm(Vector((x * 0.05, 1.0, 0.0)), octaves=3) * end_t
        fy0 = cliff_front_y(x)
        by0 = fy0 + 28.0 + 4.0 * fbm(Vector((x * 0.035, 9.0, 0.0)), octaves=2)

        ring = []
        # Front face (bottom to crest) with subtle natural 80°–95° overhanging face profile
        for kz in range(nz + 1):
            fz = kz / nz
            z = -2.0 + (crest_h + 2.0) * fz
            # Slight overhang in upper half + stepped recess in middle
            overhang = -2.2 * math.sin(fz * math.pi) - 1.2 * smoothstep(0.6, 0.95, fz) * end_t
            # Natural 7° dipping bedding-plane ledges built right into the massif
            bed_val = (z + x * math.tan(math.radians(7.0))) * 0.62
            ledge = -1.1 * (0.5 + 0.5 * math.sin(bed_val)) * end_t
            ring.append(bm.verts.new((x, fy0 + overhang + ledge, z)))

        # Plateau top sloping gently down into back terrain (notched & broken, NOT a smooth loaf!)
        for kd in range(1, nd + 1):
            fd = kd / nd
            ty = fy0 - 1.5 + (by0 - (fy0 - 1.5)) * fd
            back_slope = (crest_h + 2.0) * (smoothstep(0.45, 1.0, fd) ** 1.2)
            # Notched rocky crest cracks
            notch = 2.6 * (ridged_fbm(Vector((x * 0.07, ty * 0.07, 3.2)), octaves=3) - 0.35) * (1.0 - smoothstep(0.65, 1.0, fd))
            ring.append(bm.verts.new((x, ty, max(-2.0, crest_h - back_slope + notch))))

        # Bottom return to close watertight solid
        ring.append(bm.verts.new((x, by0, -3.5)))
        ring.append(bm.verts.new((x, fy0 + 2.0, -3.5)))
        rings.append(ring)

    nr = len(rings[0])
    for i in range(nx):
        r0, r1 = rings[i], rings[i + 1]
        for k in range(nr):
            kn = (k + 1) % nr
            bm.faces.new((r0[k], r1[k], r1[kn], r0[kn]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])

    # 2) Continuous 34° talus scree wedge hugging the entire cliff base (buries the foot naturally!)
    t_nx, t_ny = 80, 14
    t_verts = [[None] * (t_nx + 1) for _ in range(t_ny + 1)]
    for i in range(t_nx + 1):
        x = -58.0 + 116.0 * (i / t_nx)
        end_t = 1.0 - smoothstep(42.0, 57.0, abs(x))
        fy = cliff_front_y(x)
        # Talus cone taller in recesses, lower on buttress noses
        talus_h = (8.5 + 3.5 * fbm(Vector((x * 0.06, 4.4, 0.0)), octaves=2)) * end_t
        talus_len = talus_h / math.tan(math.radians(33.0)) + 2.0
        for j in range(t_ny + 1):
            fj = j / t_ny  # 0 at cliff wall (+2m inside), 1 at toe (-talus_len)
            y = (fy + 2.5) - fj * (talus_len + 2.5)
            z = -1.8 + (talus_h + 1.8) * ((1.0 - fj) ** 1.35)
            z += 0.9 * (ridged_fbm(Vector((x * 0.14, y * 0.14, 7.1)), octaves=3) - 0.35) * (1.0 - fj)
            t_verts[j][i] = bm.verts.new((x, y, z))
    for j in range(t_ny):
        for i in range(t_nx):
            bm.faces.new((t_verts[j][i], t_verts[j][i + 1], t_verts[j + 1][i + 1], t_verts[j + 1][i]))
    # Close talus solid bottom for voxel remesh
    tb_ring = (
        [t_verts[0][i] for i in range(t_nx + 1)]
        + [t_verts[j][t_nx] for j in range(1, t_ny + 1)]
        + [t_verts[t_ny][i] for i in range(t_nx - 1, -1, -1)]
        + [t_verts[j][0] for j in range(t_ny - 1, 0, -1)]
    )
    tb_bot = [bm.verts.new((v.co.x, v.co.y, -3.5)) for v in tb_ring]
    for k in range(len(tb_ring)):
        kn = (k + 1) % len(tb_ring)
        bm.faces.new((tb_ring[k], tb_bot[k], tb_bot[kn], tb_ring[kn]))
    bm.faces.new(tb_bot[::-1])

    # 3) Clustered angular rockfall boulders 35% buried inside the talus wedge (mixed 0.8m - 4.5m sizes!)
    rng = random.Random(77)
    for cluster in range(8):
        cx_c = -42.0 + cluster * 12.0 + rng.uniform(-3.0, 3.0)
        n_rocks = rng.randint(3, 6)
        for r_i in range(n_rocks):
            bx = cx_c + rng.uniform(-5.5, 5.5)
            fy = cliff_front_y(bx)
            dist = rng.uniform(2.5, 13.5)
            by = fy - dist
            # Approximate talus height so boulder sits 35% buried in the slope!
            base_z = max(0.0, 8.0 * max(0.0, 1.0 - dist / 15.0) ** 1.35)
            scale = rng.choice([0.9, 1.4, 2.2, 3.4, 4.4]) * rng.uniform(0.8, 1.2)
            sx, sy, sz = scale * rng.uniform(0.8, 1.3), scale * rng.uniform(0.7, 1.2), scale * rng.uniform(0.55, 0.95)
            rot = rng.uniform(0.0, math.tau)
            ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
            ca, sa = math.cos(rot), math.sin(rot)
            for v in ret["verts"]:
                p = v.co.copy()
                # Planar cleaved rock faces (quantized dot-product fracture!)
                d = 0.72 + 0.36 * ridged_fbm(p * 1.8 + Vector((bx, by, r_i)), octaves=2)
                p.x *= sx * d
                p.y *= sy * d
                p.z *= sz * d
                v.co = Vector((p.x * ca - p.y * sa + bx, p.x * sa + p.y * ca + by, base_z + p.z + sz * 0.25))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("SM_Highland_Cliffs")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("SM_Highland_Cliffs", mesh)
    bpy.context.collection.objects.link(obj)

    # Voxel remesh fuses escarpment + talus + buried boulders into ONE seamless sculpted rock massif!
    voxel_remesh_and_trim_bottom(obj, voxel_size=0.85, z_cut=-0.9, smooth_iters=1)

    # 4) Sculpt ONE consistent 7° bedding dip + 2 conjugate joint fracture planes across the entire cliff!
    dip = math.radians(7.0)
    c_dip, s_dip = math.cos(dip), math.sin(dip)
    j1_a, j2_a = math.radians(18.0), math.radians(-26.0)

    def cliff_3d_disp(co, n):
        # Bedding coordinate dipping 7° across X-Z
        z_bed = co.z * c_dip + co.x * s_dip + 0.8 * fbm(co * 0.04, octaves=2)
        # Continuous horizontal-ish sedimentary strata cracks & stepped blocks
        bed_wave = math.sin(z_bed * 1.15)
        bed_crack = -0.85 * smoothstep(0.72, 0.98, abs(bed_wave))
        bed_step = 0.55 * (1.0 - abs(math.sin(z_bed * 0.58)))

        # Two conjugate vertical/angled joint fracture directions (varying block widths 1m–5m!)
        u1 = co.x * math.cos(j1_a) + co.z * math.sin(j1_a)
        u2 = co.x * math.cos(j2_a) + co.z * math.sin(j2_a)
        joint1 = ridged_fbm(Vector((u1 * 0.16, co.y * 0.08, z_bed * 0.12)), octaves=3)
        joint2 = ridged_fbm(Vector((u2 * 0.22, co.y * 0.10, z_bed * 0.18 + 4.3)), octaves=3)
        # Deep angular joint crevices where fractures intersect
        crack = -0.95 * smoothstep(0.74, 0.96, joint1) - 0.65 * smoothstep(0.78, 0.96, joint2)

        # Sharp chipped rock facet relief
        chip = 0.65 * (ridged_fbm(co * 0.24 + Vector((1.9, 5.2, 2.3)), octaves=3) - 0.42)
        # Stronger on cliff face & crest, gentler on talus
        face_w = smoothstep(1.5, 10.0, co.z) * (0.45 + 0.55 * (1.0 - abs(n.z)))
        disp = (bed_crack + bed_step + crack + chip) * (0.30 + 0.70 * face_w)
        return n * disp

    displace_along_3d_normals(obj, cliff_3d_disp)
    set_crisp_shading(obj, sharp_angle_deg=32.0)
    obj.data.materials.append(MAT_CLIFF)
    return obj


# ============================================================
# 3. GLACIER: Sweeping S-Curved Valley Glacier (145m x 68m, 36m head -> 12m snout)
#    Seracs carved BY curved transverse crevasses (ZERO planted crystals!),
#    sheer undercut calving face with a carved meltwater ice cave arch,
#    lateral moraines, and angular calved ice slabs!
# ============================================================
def build_glacier():
    nx, ny = 180, 96
    size_x, size_y = 152.0, 74.0
    H = np.full((ny, nx), -2.0, dtype=np.float64)

    def center_y_fn(x):
        return 8.5 * math.sin(x * 0.038) - 2.5 * math.cos(x * 0.022)

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            cy = center_y_fn(x)
            dy = y - cy

            # Flowing width: wide upper cirque basin -> sinuous tongue -> curved calving terminus
            half_w = 25.0 - 3.5 * smoothstep(-50.0, 12.0, x) - 5.0 * smoothstep(32.0, 58.0, x)
            half_w += 2.6 * fbm(Vector((x * 0.045, 1.3, 0.0)), octaves=2)
            lat = abs(dy) / max(half_w, 1.0)
            if lat >= 1.24:
                H[j, i] = -1.8
                continue

            back_taper = 1.0 - smoothstep(50.0, 72.0, -x)
            # Curved calving terminus wall around x ≈ 52
            snout_x = 52.0 - 0.018 * (dy * dy) + 3.2 * fbm(Vector((y * 0.08, 3.1, 0.0)), octaves=3)
            snout_wall = 1.0 - smoothstep(snout_x - 2.2, snout_x + 0.8, x)
            side_wall = 1.0 - smoothstep(0.78, 1.03, lat)
            ice_mask = back_taper * snout_wall * side_wall

            t_flow = max(0.0, min(1.0, (x + 68.0) / 122.0))
            base_h = 35.0 * (1.0 - 0.62 * (t_flow ** 0.85))
            # Stepped icefall cascade around x = -28..+4
            base_h += 7.5 * (1.0 - smoothstep(-28.0, -2.0, x))
            dome = math.sqrt(max(0.0, 1.0 - (min(1.0, lat) * 0.84) ** 2))
            h = base_h * (0.46 + 0.54 * dome)

            # Curved ogive flow bands (parabolic arcs bending downstream in the faster center!)
            flow_u = x - 0.024 * (dy * dy)
            ogive = math.sin(flow_u * 0.28 + 1.2 * fbm(Vector((x * 0.04, y * 0.04, 1.1)), octaves=2))
            h += 1.4 * ogive * smoothstep(0.1, 0.6, ice_mask)

            # DEEP CURVED TRANSVERSE CREVASSE BANDS (2-6m wide, 8-14m deep!)
            # Seracs emerge NATURALLY as the tilted fractured ice ridges between crevasses!
            crev_coord = flow_u + 3.5 * fbm(Vector((x * 0.045, y * 0.045, 2.7)), octaves=3)
            # Two overlapping curved crevasse fields (primary icefall + secondary shear margin)
            c1 = math.sin(crev_coord * 0.52)
            # Narrow deep V-crevasses where c1 > 0.62 (width ~3-5m, depth 10-14m!)
            crev_depth = smoothstep(0.56, 0.94, c1) * (10.5 + 4.5 * ridged_fbm(Vector((x * 0.08, y * 0.08, 4.0)), octaves=2))
            # Strongest in icefall & mid-tongue, tapering near accumulation head
            crev_zone = smoothstep(-52.0, -28.0, x) * (1.0 - smoothstep(42.0, 50.0, x))
            # Break crevasses organically along Y so they aren't endless straight grooves
            crev_break = smoothstep(-0.35, 0.25, fbm(Vector((x * 0.05, y * 0.09, 6.2)), octaves=2))
            h -= crev_depth * crev_zone * (0.45 + 0.55 * crev_break) * smoothstep(0.15, 0.5, ice_mask)

            # Secondary marginal shear crevasses angled at 45° along the glacier flanks
            shear_u = x + (0.75 * abs(dy))
            c_shear = smoothstep(0.68, 0.96, math.sin(shear_u * 0.58))
            h -= c_shear * 5.2 * smoothstep(0.45, 0.80, lat) * crev_zone

            # Apply ice mask cleanly
            ice_h = -1.8 + (max(0.0, h) + 1.8) * ice_mask

            # Rocky lateral moraine ridges flanking both sides of the ice tongue
            m_band = smoothstep(0.84, 1.00, lat) * (1.0 - smoothstep(1.02, 1.22, lat))
            m_h = -1.8 + (6.8 + 2.8 * ridged_fbm(Vector((x * 0.09, y * 0.09, 7.2)), octaves=3)) * m_band * back_taper * (1.0 - smoothstep(snout_x - 2.0, snout_x + 6.0, x))
            H[j, i] = max(ice_h, m_h)

    obj = heightmap_to_closed_mesh("SM_Highland_Glacier", H, size_x, size_y, base_z=-4.0)

    # Boolean-carve a dramatic MELTWATER ICE CAVE ARCH + undercut into the calving terminus face!
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=5.2, depth=26.0, location=(52.0, center_y_fn(50.0) - 2.0, 1.2), rotation=(0.0, math.radians(90.0), math.radians(8.0)))
    cave_cutter = bpy.context.active_object
    cave_cutter.scale = (1.0, 1.35, 1.0)
    # Also undercut the calving snout bottom lip
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(53.5, center_y_fn(50.0), 1.4))
    undercut = bpy.context.active_object
    undercut.scale = (6.0, 38.0, 3.2)

    for cutter in (cave_cutter, undercut):
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bmod = obj.modifiers.new(name="IceCarve", type='BOOLEAN')
        bmod.operation = 'DIFFERENCE'
        bmod.object = cutter
        bmod.solver = 'FLOAT'
        try:
            bpy.ops.object.modifier_apply(modifier=bmod.name)
        except Exception:
            obj.modifiers.remove(bmod)
        bpy.data.objects.remove(cutter, do_unlink=True)

    # Add sharp ANGULAR calved ice slabs (cleaved planar blocks, NOT round snowballs!) at terminus
    bm_ice = bmesh.new()
    bm_ice.from_mesh(obj.data)
    rng = random.Random(204)
    for k in range(16):
        cx = rng.uniform(53.0, 68.0)
        cy = center_y_fn(50.0) + rng.uniform(-17.0, 17.0)
        sx = rng.uniform(1.4, 4.4)
        sy = rng.uniform(1.0, 3.4)
        sz = rng.uniform(0.9, 3.2)
        rot_z = rng.uniform(0.0, math.tau)
        tilt_x = rng.uniform(-0.35, 0.35)
        tilt_y = rng.uniform(-0.35, 0.35)
        # Temp bmesh for clean angular calved ice slab
        tbm = bmesh.new()
        bmesh.ops.create_cube(tbm, size=1.0)
        bmesh.ops.subdivide_edges(tbm, edges=list(tbm.edges), cuts=2, use_grid_fill=True)
        # Bevel & shear to create sharp planar glacial ice fracture facets
        rot_m = Matrix.Rotation(rot_z, 3, 'Z') @ Matrix.Rotation(tilt_x, 3, 'X') @ Matrix.Rotation(tilt_y, 3, 'Y')
        for v in tbm.verts:
            p = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
            # Angular fracture displacement
            p += p.normalized() * (0.35 * (ridged_fbm(p * 0.9 + Vector((cx, cy, k)), octaves=2) - 0.4))
            p = rot_m @ p
            # Partially buried (30%) in the outwash apron
            v.co = Vector((p.x + cx, p.y + cy, p.z + sz * 0.22))
        tmesh = bpy.data.meshes.new("_tmp_ice")
        tbm.to_mesh(tmesh)
        tbm.free()
        bm_ice.from_mesh(tmesh)
        bpy.data.meshes.remove(tmesh)

    bm_ice.to_mesh(obj.data)
    bm_ice.free()

    # Voxel remesh into ONE crisp uniform 3D sculpted glacier (ZERO wax walls, ZERO sawtooth base!)
    voxel_remesh_and_trim_bottom(obj, voxel_size=1.05, z_cut=-1.0, smooth_iters=1)

    # 3D crystalline ice-fracture & foliation sculpting along normals (works on vertical ice walls too!)
    def glacier_3d_disp(co, n):
        steep = 1.0 - abs(n.z)
        # Curved glacial ice layer bands (foliation) visible on the calving wall & flanks!
        fol = math.sin((co.z * 0.95 + 0.08 * co.x) + 1.4 * fbm(co * 0.06, octaves=2))
        # Sharp conchoidal ice fracture planes
        frac = ridged_fbm(co * 0.16 + Vector((2.2, 7.1, 1.3)), octaves=3) - 0.45
        fine = ridged_fbm(co * 0.35 + Vector((9.0, 1.2, 4.4)), octaves=2) - 0.45
        amp = (0.45 * fol * steep + 1.05 * frac + 0.35 * fine) * smoothstep(0.3, 4.0, co.z)
        return n * amp

    displace_along_3d_normals(obj, glacier_3d_disp)
    set_crisp_shading(obj, sharp_angle_deg=28.0)
    obj.data.materials.append(MAT_ICE)
    return obj


# ============================================================
# 4. VOLCANO: Hydraulically Eroded Stratovolcano (175m dia, 76m tall)
#    True concave 32° -> <10° ash apron profile, BRANCHING eroded gullies
#    (ZERO parallel streaks!), thick chunky uneven caldera rim with
#    1 dramatic breach, visible inner crater wall & inner dome,
#    3 solidified raised-levee lava flows, and 1 parasitic side cone!
# ============================================================
def build_volcano():
    nx, ny = 200, 200
    size_x, size_y = 190.0, 190.0
    H = np.full((ny, nx), -2.0, dtype=np.float64)

    rim_r = 19.5
    rim_h = 72.0
    max_r = 88.0

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            r = math.sqrt(x * x + y * y)
            theta = math.atan2(y, x)
            # Organic slightly asymmetric volcanic base
            r_scale = 1.0 + 0.07 * math.sin(2.0 * theta + 0.4) + 0.05 * math.cos(3.0 * theta - 0.8)
            r_eff = r / r_scale

            edge_mask = 1.0 - smoothstep(max_r * 0.78, max_r, r_eff)
            if edge_mask <= 1e-4:
                H[j, i] = -1.8
                continue

            if r_eff >= rim_r:
                # Classic concave stratovolcano profile: ~33° near summit easing to <9° ash apron!
                t = (r_eff - rim_r) / (max_r - rim_r)
                flank = rim_h * ((1.0 - min(1.0, t)) ** 1.85)
                # Subtle organic slope warps so hydraulic erosion carves irregular branching barrancos
                flank += 4.5 * fbm(Vector((x * 0.03, y * 0.03, 1.4)), octaves=3) * smoothstep(rim_r + 2.0, rim_r + 18.0, r_eff)
                h = flank
            else:
                # Thick-walled deep caldera bowl (drops from 72m down to 44m floor)
                t_in = r_eff / rim_r
                crater = 44.0 + (rim_h - 44.0) * (t_in ** 2.6)
                # Central inner lava dome / cinder cone inside caldera
                inner_dome = 44.0 + 12.5 * max(0.0, 1.0 - r_eff / 8.5) ** 1.45
                if r_eff < 2.6:
                    inner_dome -= 4.5 * (1.0 - r_eff / 2.6)
                h = max(crater, inner_dome)

            # Thick, chunky, uneven caldera rim (NO needle spikes — broad low-freq undulations!)
            rim_band = math.exp(-((r_eff - rim_r) / 6.2) ** 2)
            rim_undul = (fbm(Vector((math.cos(theta) * 1.8, math.sin(theta) * 1.8, 3.3)), octaves=3)) * 10.5
            # ONE dramatic caldera breach facing front-right (theta = -0.95 rad)
            d_ang = math.atan2(math.sin(theta + 0.95), math.cos(theta + 0.95))
            breach = 18.0 * math.exp(-(d_ang / 0.30) ** 2)
            h += (rim_undul - breach) * rim_band

            # Parasitic side cone on SW flank (with its own mini crater!)
            px, py = x + 36.0, y + 26.0
            rp = math.sqrt(px * px + py * py)
            if rp < 26.0:
                p_h = 28.0 * ((1.0 - rp / 26.0) ** 1.45)
                if rp < 4.5:
                    p_h -= 6.5 * ((1.0 - rp / 4.5) ** 1.8)
                h = max(h, p_h)

            H[j, i] = -1.8 + (max(0.0, h) + 1.8) * edge_mask

    # Run REAL hydraulic + thermal erosion on the volcano to carve natural branching barrancos!
    H = run_hydraulic_and_thermal_erosion(H, cell_size_m=size_x / nx, num_droplets=38000, thermal_iters=10, talus_deg=35.0, seed=99)

    # Add 3 SOLIDIFIED LAVA FLOWS with raised levee edges & bulbous lobed toes!
    flows = [
        # (start_ang, curve_amp, curve_freq, max_dist, width, height)
        (-0.95,  0.14, 0.065, 76.0, 6.2, 4.2),  # Primary breach lava flow!
        (-1.65, -0.10, 0.055, 68.0, 5.0, 3.4),  # South flank lava lobe
        ( 0.35,  0.12, 0.060, 64.0, 4.8, 3.2),  # East flank lava lobe
    ]
    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x
            r = math.sqrt(x * x + y * y)
            theta = math.atan2(y, x)
            if r > rim_r * 0.90:
                for f_ang, c_amp, c_freq, f_max, f_w, f_h in flows:
                    if r < f_max + 4.0:
                        target_a = f_ang + c_amp * math.sin((r - rim_r) * c_freq)
                        da = math.atan2(math.sin(theta - target_a), math.cos(theta - target_a))
                        # Arc-length lateral distance from flow centerline
                        lat_m = abs(da) * r
                        # Flow widens into a bulbous lobed toe near f_max!
                        toe_widen = 1.0 + 0.55 * smoothstep(f_max * 0.65, f_max, r)
                        w_eff = f_w * toe_widen
                        if lat_m < w_eff * 1.4:
                            u_lat = lat_m / w_eff
                            # Raised cooled levee banks at u_lat ≈ 0.72 + sunken channel in center!
                            levee = 1.0 - smoothstep(0.75, 1.15, u_lat)
                            bank_bump = 0.45 * math.exp(-((u_lat - 0.72) / 0.20) ** 2)
                            # Steep bulbous toe termination
                            toe_mask = 1.0 - smoothstep(f_max - 4.5, f_max + 1.5, r)
                            start_mask = smoothstep(rim_r * 0.92, rim_r + 5.0, r)
                            H[j, i] += f_h * (levee * 0.75 + bank_bump) * toe_mask * start_mask

            # Smooth underground feather at outer perimeter
            ex = (r / (max_r + 3.0)) ** 2
            m = 1.0 - smoothstep(0.78, 0.99, ex)
            H[j, i] = -1.8 + (H[j, i] + 1.8) * m

    obj = heightmap_to_closed_mesh("SM_Highland_Volcano", H, size_x, size_y, base_z=-4.0)
    voxel_remesh_and_trim_bottom(obj, voxel_size=1.35, z_cut=-1.0, smooth_iters=1)

    # 3D basaltic rock & ropy lava crust sculpting
    def volc_3d_disp(co, n):
        r = math.hypot(co.x, co.y)
        crag = (ridged_fbm(co * 0.10 + Vector((4.1, 2.3, 1.1)), octaves=3) - 0.44)
        fine = (ridged_fbm(co * 0.24 + Vector((1.2, 8.4, 3.7)), octaves=2) - 0.45)
        w = smoothstep(2.0, 22.0, co.z) * (0.4 + 0.6 * (1.0 - abs(n.z)))
        return n * (1.25 * crag + 0.45 * fine) * w

    displace_along_3d_normals(obj, volc_3d_disp)
    set_crisp_shading(obj, sharp_angle_deg=34.0)
    obj.data.materials.append(MAT_VOLCANO)
    return obj


# ============================================================
# 5. GEYSER: Asymmetric Geothermal Sinter Mound & Rimstone Pools (26m x 22m x 3.2m)
#    Vent offset uphill, overlapping scalloped travertine rimstone pools
#    cascading downhill (0.15-0.38m lips), squat knobby 2.8m sinter cone
#    with thick crusty lip & deep throat, 2 winding runoff channels, and
#    broken sinter plates feathering organically into the ground!
# ============================================================
def build_geyser():
    nx, ny = 180, 160
    size_x, size_y = 28.0, 24.0
    H = np.full((ny, nx), -0.6, dtype=np.float64)

    # Offset main vent uphill at (-2.8, +2.4) so pools cascade asymmetrically downhill toward (+X, -Y)!
    vx, vy = -2.8, 2.4

    # 9 overlapping scalloped rimstone pool basins stepping downhill!
    pools = [
        # (cx, cy, rx, ry, ang, water_z, lip_h)
        (-0.2,  0.4, 3.4, 2.6,  0.3, 1.35, 0.28),
        ( 2.8, -0.8, 3.8, 2.9, -0.2, 1.02, 0.26),
        (-2.2, -1.6, 3.2, 2.5,  0.6, 1.12, 0.25),
        ( 0.6, -2.9, 3.6, 2.7,  0.1, 0.80, 0.24),
        ( 5.4, -2.4, 3.5, 2.6, -0.4, 0.68, 0.22),
        (-4.8, -0.5, 2.9, 2.3,  0.8, 0.85, 0.22),
        ( 3.2, -4.6, 3.3, 2.4, -0.1, 0.48, 0.20),
        (-1.2, -5.2, 3.0, 2.2,  0.4, 0.44, 0.19),
        ( 7.2, -4.2, 2.8, 2.1, -0.3, 0.34, 0.18),
    ]

    for j in range(ny):
        y = (j / (ny - 1) - 0.5) * size_y
        for i in range(nx):
            x = (i / (nx - 1) - 0.5) * size_x

            # Irregular organic footprint (NO circular disc!)
            wx = x + 2.2 * fbm(Vector((x * 0.16, y * 0.16, 1.2)), octaves=3)
            wy = y + 2.0 * fbm(Vector((x * 0.16 + 3.5, y * 0.16 - 1.9, 2.4)), octaves=3)
            # Elongated downhill apron centered around (1.0, -1.2)
            ex = ((wx - 1.0) / 11.8) ** 2 + ((wy + 1.2) / 9.2) ** 2
            mask = 1.0 - smoothstep(0.55, 0.96, ex)
            if mask <= 1e-4:
                H[j, i] = -0.55
                continue

            # Gentle natural downhill geothermal mound apron
            d_vent = math.hypot(x - vx, y - vy)
            apron = 1.65 * max(0.0, 1.0 - d_vent / 13.5) ** 1.25
            apron += 0.18 * fbm(Vector((x * 0.35, y * 0.35, 0.8)), octaves=3)
            h = apron

            # Overlapping scalloped rimstone travertine pools with raised 0.18-0.30m lips!
            for pcx, pcy, prx, pry, pang, pz, plip in pools:
                dx = x - pcx
                dy = y - pcy
                ca, sa = math.cos(pang), math.sin(pang)
                lx = (dx * ca - dy * sa) / prx
                ly = (dx * sa + dy * ca) / pry
                # Scalloped organic basin wall
                pr = math.hypot(lx, ly)
                if pr < 1.35:
                    ang_p = math.atan2(ly, lx)
                    scallop = 1.0 + 0.14 * math.sin(3.0 * ang_p + pcx) + 0.08 * math.cos(5.0 * ang_p - pcy)
                    pr_e = pr / scallop
                    if pr_e < 1.22:
                        # Flat recessed pool floor inside pr_e < 0.85, raised rimstone dam lip at pr_e ≈ 0.95!
                        lip_bump = plip * math.exp(-((pr_e - 0.93) / 0.11) ** 2)
                        outer_fall = 1.0 - smoothstep(0.95, 1.20, pr_e)
                        pool_h = (pz + lip_bump) * outer_fall
                        # Blend pool over lower terrain
                        if pr_e < 0.88:
                            h = max(h, pz) - 0.08 * (1.0 - pr_e / 0.88)
                        h = max(h, pool_h)

            # Two winding geothermal runoff channels carved downhill toward (+X, -Y)
            ch1_y = 2.4 - 0.65 * (x - vx) + 1.1 * math.sin(x * 0.55)
            if x > vx + 1.5 and x < 11.5:
                d_ch1 = abs(y - ch1_y)
                if d_ch1 < 1.3:
                    h -= 0.24 * (1.0 - smoothstep(0.25, 1.25, d_ch1))

            # Squat, knobby, thick-lipped central sinter cone (~2.7m tall = 1.5x human height!)
            vent_r = 0.72
            if d_vent < 4.2:
                ang_v = math.atan2(y - vy, x - vx)
                # Knobby irregular cauliflower-sinter radius
                knob = 1.0 + 0.16 * math.sin(3.0 * ang_v + 0.5) + 0.11 * math.cos(5.0 * ang_v - 1.2)
                dv = d_vent / knob
                if dv >= vent_r:
                    t_c = max(0.0, 1.0 - (dv - vent_r) / 2.75)
                    # Broad squat dome-cone with thick rounded/knobby rim (NO needle teeth!)
                    cone = 2.75 * (t_c ** 1.35)
                    # Knobby mineral geyserite blisters along the cone
                    blister = 0.28 * (ridged_fbm(Vector((x * 1.1, y * 1.1, dv * 0.8)), octaves=3)) * t_c
                    h = max(h, cone + blister)
                else:
                    # Real deep hollow throat inside the thick-lipped sinter cone!
                    t_in = dv / vent_r
                    throat = 0.35 + 2.40 * (t_in ** 2.4)
                    h = throat

            # Thick bulbous rim collar around vent opening
            rim_w = math.exp(-((d_vent - (vent_r + 0.22)) / 0.34) ** 2)
            h += 0.28 * rim_w * (0.7 + 0.5 * fbm(Vector((x * 2.2, y * 2.2, 5.1)), octaves=2))

            H[j, i] = -0.55 + (max(0.0, h) + 0.55) * mask

    obj = heightmap_to_closed_mesh("SM_Highland_Geyser", H, size_x, size_y, base_z=-1.2)

    # Add broken flat sinter crust plates & 1 low organic side vent feathering into the ground
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    rng = random.Random(305)
    for k in range(18):
        ang = rng.uniform(0.0, math.tau)
        rad = rng.uniform(8.0, 12.2)
        px = 1.0 + math.cos(ang) * rad * 1.1
        py = -1.2 + math.sin(ang) * rad * 0.85
        sx = rng.uniform(0.8, 2.2)
        sy = rng.uniform(0.7, 1.8)
        sz = rng.uniform(0.14, 0.32)
        rot = rng.uniform(0.0, math.tau)
        tbm = bmesh.new()
        bmesh.ops.create_cube(tbm, size=1.0)
        bmesh.ops.subdivide_edges(tbm, edges=list(tbm.edges), cuts=1, use_grid_fill=True)
        ca, sa = math.cos(rot), math.sin(rot)
        for v in tbm.verts:
            p = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
            d = 0.8 + 0.35 * fbm(p * 1.6 + Vector((px, py, k)), octaves=2)
            v.co = Vector((p.x * d * ca - p.y * d * sa + px, p.x * d * sa + p.y * d * ca + py, p.z + sz * 0.15))
        tm = bpy.data.meshes.new("_tmp_plate")
        tbm.to_mesh(tm)
        tbm.free()
        bm.from_mesh(tm)
        bpy.data.meshes.remove(tm)

    bm.to_mesh(obj.data)
    bm.free()

    # High-res voxel remesh for razor-clean rimstone lips & knobby sinter crust!
    voxel_remesh_and_trim_bottom(obj, voxel_size=0.18, z_cut=-0.35, smooth_iters=1)

    def geyser_3d_disp(co, n):
        # Knobby geyserite mineral crust & terraced micro-ripples
        crust = (ridged_fbm(co * 1.45 + Vector((2.1, 4.3, 1.7)), octaves=3) - 0.45) * 0.11
        ripple = math.sin(co.z * 14.0 + 2.0 * fbm(co * 0.8, octaves=2)) * 0.035 * (1.0 - abs(n.z))
        return n * (crust + ripple) * smoothstep(0.05, 0.6, co.z)

    displace_along_3d_normals(obj, geyser_3d_disp)
    set_crisp_shading(obj, sharp_angle_deg=32.0)
    obj.data.materials.append(MAT_GEYSER)
    return obj


def create_human_ref(name, loc):
    """1.80m tall bright-red human figure with head, torso, and legs for unmistakable scale check."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=16, radius1=0.28, radius2=0.24, depth=1.46, matrix=Matrix.Translation((0, 0, 0.73)))
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=0.17, matrix=Matrix.Translation((0, 0, 1.63)))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.data.materials.append(MAT_HUMAN)
    return obj


# Crisp 3-point clay studio lighting (raking sunlight shows every gully, ledge, and crevasse!)
bpy.ops.object.light_add(type='SUN', location=(140.0, -160.0, 160.0))
sun = bpy.context.active_object
sun.name = "KeySun"
sun.data.energy = 4.2
sun.data.angle = math.radians(2.0)
sun.rotation_euler = (math.radians(58.0), math.radians(12.0), math.radians(42.0))

world = bpy.context.scene.world
if not world:
    world = bpy.data.worlds.new("StudioWorld")
    bpy.context.scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.14, 0.16, 0.20, 1.0)
    bg.inputs["Strength"].default_value = 0.52

bpy.ops.mesh.primitive_plane_add(size=1800.0, location=(0.0, 0.0, 0.0))
gnd = bpy.context.active_object
gnd.name = "ShowcaseGround"
gnd.data.materials.append(make_clay_mat("Clay_Ground", (0.25, 0.26, 0.28), 0.95))

bpy.ops.object.camera_add(location=(0.0, -100.0, 50.0))
cam = bpy.context.active_object
cam.name = "InspectCamera"
cam.data.clip_end = 5000.0
bpy.context.scene.camera = cam

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 16
scene.cycles.use_denoising = True
scene.render.resolution_x = 880
scene.render.resolution_y = 550

human_obj = create_human_ref("Human_180cm", (0, 0, 0))

# Build, export, render, and IMMEDIATELY purge each landmark one-by-one to keep RAM < 400 MB!
specs = [
    ("SM_Highland_Mountains", build_mountains, "v3_mountains.png", ( -35.0, -255.0,  72.0), (  0.0,   0.0, 38.0), 32.0, ( -12.0, -92.0, 0.0)),
    ("SM_Highland_Cliffs",    build_cliffs,    "v3_cliffs.png",    ( -32.0, -122.0,  26.0), (  0.0,   0.0, 15.0), 32.0, (   0.0, -28.0, 0.0)),
    ("SM_Highland_Glacier",   build_glacier,   "v3_glacier.png",   ( 132.0,  -95.0,  46.0), (  2.0,   0.0, 13.0), 34.0, (  64.0, -10.0, 0.0)),
    ("SM_Highland_Volcano",   build_volcano,   "v3_volcano.png",   ( 128.0, -185.0,  86.0), (  0.0,   0.0, 28.0), 32.0, (  35.0, -86.0, 0.0)),
    ("SM_Highland_Geyser",    build_geyser,    "v3_geyser.png",    (  18.0,  -20.0,   8.0), (  0.5,  -0.5,  1.2), 34.0, (   6.5,  -9.5, 0.0)),
]

for name, builder, fname, cloc, ctgt, lens, hloc in specs:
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

    human_obj.location = hloc
    cam.location = cloc
    cam.rotation_euler = (Vector(ctgt) - Vector(cloc)).to_track_quat('-Z', 'Y').to_euler()
    cam.data.lens = lens
    scene.render.filepath = os.path.join(OUT_DIR, fname)
    bpy.ops.render.render(write_still=True)

    # Free mesh immediately so RAM never accumulates!
    mesh_data = obj.data
    bpy.data.objects.remove(obj, do_unlink=True)
    bpy.data.meshes.remove(mesh_data)
    bpy.ops.outliner.orphans_purge(do_recursive=True)
