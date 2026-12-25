#!/usr/bin/env python3
"""
Generate high-definition Sky v4 procedural astronomical textures for UE5:
  1. T_Celestial_MoonAlbedo.png (2048x1024) — authentic irregular interconnected lunar maria (NO golf-ball blobs), Apennine rim highlands, crisp Tycho/Copernicus ejecta rays, 3-tier crater relief
  2. T_Celestial_MoonNormal.png (2048x1024) — sharp high-contrast Sobel normal map for crisp terminator relief
  3. T_Celestial_Starfield.png  (4096x2048) — 3D-direction prehistoric night sky with warm bright Sagittarius Galactic Core + organically fragmented multi-scale Great Rift + 8,200 power-law spectral stars
  4. T_Celestial_Sun.png        (512x512)   — solar granulation & limb darkening
  5. T_Celestial_Corona.png     (1024x1024) — crisp r^-3 asymmetric multi-streamer corona + thin pink chromosphere + diamond ring (pure black interior!)
  6. T_Celestial_MoonHalo.png   (512x512)   — smooth atmospheric lunar scatter halo
"""
import os
import math
import numpy as np
from PIL import Image

OUT_DIR = "/home/oumar/Sapien/Prehistoric/ArtSource/Sky"
os.makedirs(OUT_DIR, exist_ok=True)


def fbm_2d(u, v, octaves=5, seed=0):
    rng = np.random.default_rng(seed)
    res = np.zeros_like(u, dtype=np.float32)
    amp = 0.5
    freq = 1.0
    norm = 0.0
    one = np.uint32(1)
    for k in range(octaves):
        ang = rng.uniform(0, 2 * np.pi)
        ca, sa = math.cos(ang), math.sin(ang)
        uu = (u * ca - v * sa) * freq + rng.uniform(0, 10)
        vv = (u * sa + v * ca) * freq + rng.uniform(0, 10)
        ix = np.floor(uu).astype(np.uint32)
        iy = np.floor(vv).astype(np.uint32)
        fx = uu - np.floor(uu)
        fy = vv - np.floor(vv)
        fx = fx * fx * (3.0 - 2.0 * fx)
        fy = fy * fy * (3.0 - 2.0 * fy)
        s_u32 = np.uint32(((seed + k * 71) * 1442695041) & 0xFFFFFFFF)

        def h(x, y):
            n = x * np.uint32(374761393) + y * np.uint32(668265263) + s_u32
            n = (n ^ (n >> np.uint32(13))) * np.uint32(1274126177)
            return ((n ^ (n >> np.uint32(16))) & np.uint32(0xFFFF)).astype(np.float32) / 65535.0

        n00 = h(ix, iy)
        n10 = h(ix + one, iy)
        n01 = h(ix, iy + one)
        n11 = h(ix + one, iy + one)
        nx0 = n00 + fx * (n10 - n00)
        nx1 = n01 + fx * (n11 - n01)
        res += amp * (nx0 + fy * (nx1 - nx0))
        norm += amp
        amp *= 0.52
        freq *= 2.05
    return res / max(norm, 1e-6)


def fbm_3d_dir(dx, dy, dz, octaves=4, seed=42):
    """Fast deterministic 3D value-noise FBM on unit-sphere directions (zero UV seams or stretching)."""
    res = np.zeros_like(dx, dtype=np.float32)
    amp = 0.5
    freq = 1.0
    norm = 0.0
    one = np.uint32(1)
    for k in range(octaves):
        s = seed + k * 197
        px = dx * freq + (k * 3.17)
        py = dy * freq - (k * 2.41)
        pz = dz * freq + (k * 1.73)
        ix = np.floor(px).astype(np.uint32)
        iy = np.floor(py).astype(np.uint32)
        iz = np.floor(pz).astype(np.uint32)
        fx = px - np.floor(px)
        fy = py - np.floor(py)
        fz = pz - np.floor(pz)
        fx = fx * fx * (3.0 - 2.0 * fx)
        fy = fy * fy * (3.0 - 2.0 * fy)
        fz = fz * fz * (3.0 - 2.0 * fz)
        s_u32 = np.uint32((s * 1442695041) & 0xFFFFFFFF)

        def h3(x, y, z):
            n = x * np.uint32(374761393) + y * np.uint32(668265263) + z * np.uint32(2147483647) + s_u32
            n = (n ^ (n >> np.uint32(13))) * np.uint32(1274126177)
            return ((n ^ (n >> np.uint32(16))) & np.uint32(0xFFFF)).astype(np.float32) / 65535.0

        c000 = h3(ix,       iy,       iz)
        c100 = h3(ix + one, iy,       iz)
        c010 = h3(ix,       iy + one, iz)
        c110 = h3(ix + one, iy + one, iz)
        c001 = h3(ix,       iy,       iz + one)
        c101 = h3(ix + one, iy,       iz + one)
        c011 = h3(ix,       iy + one, iz + one)
        c111 = h3(ix + one, iy + one, iz + one)

        c00 = c000 + fx * (c100 - c000)
        c10 = c010 + fx * (c110 - c010)
        c01 = c001 + fx * (c101 - c001)
        c11 = c011 + fx * (c111 - c011)
        c0 = c00 + fy * (c10 - c00)
        c1 = c01 + fy * (c11 - c01)
        res += amp * (c0 + fz * (c1 - c0))
        norm += amp
        amp *= 0.52
        freq *= 2.07
    return res / max(norm, 1e-6)


def generate_moon():
    """2048x1024 realistic lunar surface with organically warped interconnected maria, mountain rims, bright ejecta rays & crisp craters."""
    W, H = 2048, 1024
    lon = np.linspace(-np.pi, np.pi, W, endpoint=False, dtype=np.float32)
    lat = np.linspace(np.pi * 0.5, -np.pi * 0.5, H, dtype=np.float32)
    LON, LAT = np.meshgrid(lon, lat)
    dx = np.cos(LAT) * np.cos(LON)
    dy = np.cos(LAT) * np.sin(LON)
    dz = np.sin(LAT)

    # Domain-warped 3D coordinates for natural geological irregularity (zero circular blobs!)
    wx = fbm_3d_dir(dx * 2.6, dy * 2.6, dz * 2.6, octaves=4, seed=11) - 0.5
    wy = fbm_3d_dir(dx * 2.6 + 4.1, dy * 2.6 - 2.3, dz * 2.6 + 1.7, octaves=4, seed=19) - 0.5
    wz = fbm_3d_dir(dx * 2.6 - 1.9, dy * 2.6 + 3.5, dz * 2.6 - 2.8, octaves=4, seed=23) - 0.5
    ddx = dx + wx * 0.48
    ddy = dy + wy * 0.48
    ddz = dz + wz * 0.48
    dnorm = np.sqrt(ddx*ddx + ddy*ddy + ddz*ddz + 1e-8)
    ddx /= dnorm; ddy /= dnorm; ddz /= dnorm

    macro = fbm_3d_dir(ddx * 3.2, ddy * 3.2, ddz * 3.2, octaves=5, seed=31)
    meso  = fbm_3d_dir(dx * 11.0, dy * 11.0, dz * 11.0, octaves=4, seed=47)
    micro = fbm_3d_dir(dx * 34.0, dy * 34.0, dz * 34.0, octaves=3, seed=61)
    ridged = 1.0 - np.abs(fbm_3d_dir(ddx * 5.8, ddy * 5.8, ddz * 5.8, octaves=4, seed=83) * 2.0 - 1.0)

    # Interconnected basaltic maria field (continuous noise-driven sea flooded across northern/western basins,
    # NOT isolated round dots!)
    # Near-side lunar hemisphere bias (lon near 0, slightly northern/western)
    nearside = np.clip(dx * 0.85 - dy * 0.35 + dz * 0.25 + 0.35, 0.0, 1.0)
    sea_noise = fbm_3d_dir(ddx * 2.1, ddy * 2.1, ddz * 2.1, octaves=5, seed=107)
    sea_detail = fbm_3d_dir(ddx * 6.5, ddy * 6.5, ddz * 6.5, octaves=4, seed=131)
    # Soft natural flooding threshold with bays, peninsulas, and subtle albedo variation inside the maria
    mare_field = sea_noise * 0.72 + sea_detail * 0.28 + nearside * 0.24 - 0.56
    mare_mask = np.clip(mare_field / 0.26, 0.0, 1.0)
    mare_mask = mare_mask * mare_mask * (3.0 - 2.0 * mare_mask)

    # Highland mountain chains (Montes Apenninus / Alps) bordering the maria edges
    edge_band = np.exp(-((mare_mask - 0.35) / 0.18) ** 2) * (ridged ** 1.8)

    # Natural lunar albedo: subtle textured basalt maria (0.34-0.52) vs bright dusty highlands (0.66-0.90)
    mare_albedo = 0.36 + 0.14 * sea_detail + 0.08 * meso + 0.04 * micro
    high_albedo = 0.68 + 0.16 * macro + 0.11 * meso + 0.06 * micro + 0.10 * edge_band
    albedo = high_albedo * (1.0 - mare_mask * 0.88) + mare_albedo * (mare_mask * 0.88)

    height = (0.58 + (macro - 0.5) * 0.26 + (meso - 0.5) * 0.14 + (micro - 0.5) * 0.07
              + edge_band * 0.22 - mare_mask * 0.28)

    # 3-tier crisp impact craters (concentrated heavily in highlands, sparser in younger maria)
    rng = np.random.default_rng(777)
    tiers = [
        (26,  0.055, 0.135, 0.28, True),
        (140, 0.020, 0.056, 0.18, False),
        (560, 0.008, 0.020, 0.10, False),
    ]
    for count, rmin, rmax, hamp, has_peak in tiers:
        u = rng.uniform(-1.0, 1.0, count)
        phi = rng.uniform(-np.pi, np.pi, count)
        sr = np.sqrt(1.0 - u * u)
        cxs, cys, czs = sr * np.cos(phi), sr * np.sin(phi), u
        rads = rng.uniform(rmin, rmax, count)
        for cx, cy, cz, rad in zip(cxs, cys, czs, rads):
            cos_dot = dx * cx + dy * cy + dz * cz
            cos_thresh = math.cos(min(rad * 2.5, 1.4))
            mask = cos_dot > cos_thresh
            if not np.any(mask):
                continue
            ang = np.arccos(np.clip(cos_dot[mask], -1.0, 1.0))
            r = ang / rad
            bowl = np.where(r < 1.0, -(1.0 - r * r) * 0.88, 0.0)
            rim = np.exp(-((r - 1.02) / 0.18) ** 2) * 0.46
            peak = np.exp(-(r / 0.16) ** 2) * 0.26 if has_peak else 0.0
            dh = (bowl + rim + peak) * hamp
            height[mask] += dh
            # Bright pulverized rim ejecta + subtle floor darkening
            albedo[mask] += rim * 0.18 * (hamp / 0.18) + bowl * 0.04 * (hamp / 0.18)

    # Prominent bright Tycho / Copernicus / Kepler ejecta ray systems (clearly readable at 3x zoom!)
    ray_craters = [
        (-12, -41, 0.042, 0.82, 13, 0.26),  # Tycho (long southern rays)
        (-22,  11, 0.040, 0.58, 11, 0.22),  # Copernicus
        ( 38, -26, 0.032, 0.42,  9, 0.18),  # Stevinus
        (-36,   7, 0.026, 0.34,  8, 0.16),  # Kepler
    ]
    for rlon_d, rlat_d, rad, ray_len, n_rays, strength in ray_craters:
        rlon, rlat = math.radians(rlon_d), math.radians(rlat_d)
        cx = math.cos(rlat) * math.cos(rlon)
        cy = math.cos(rlat) * math.sin(rlon)
        cz = math.sin(rlat)
        up = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        t1 = np.cross(up, [cx, cy, cz]); t1 /= np.linalg.norm(t1)
        t2 = np.cross([cx, cy, cz], t1)
        ang = np.arccos(np.clip(dx * cx + dy * cy + dz * cz, -1.0, 1.0))
        mask = ang < ray_len
        vx = dx[mask] - cx; vy = dy[mask] - cy; vz = dz[mask] - cz
        az = np.arctan2(vx * t2[0] + vy * t2[1] + vz * t2[2],
                        vx * t1[0] + vy * t1[1] + vz * t1[2])
        ray_pat = (0.5 + 0.5 * np.cos(az * n_rays + 2.1 * np.sin(az * 3.0) + 0.9 * np.cos(az * 7.0))) ** 5
        ray_fall = np.exp(-ang[mask] / (ray_len * 0.46)) * np.clip((ang[mask] - rad * 0.35) / (rad * 0.7), 0.0, 1.0)
        core_bright = np.exp(-((ang[mask] - rad * 0.85) / (rad * 0.40)) ** 2) * 0.34
        albedo[mask] += (ray_pat * ray_fall * strength + core_bright)

    albedo = np.clip(albedo, 0.24, 0.96)
    # Subtle natural color variation (warm-grey highlands, slightly cooler basalt maria)
    r_ch = np.clip(albedo * (1.01 - 0.04 * mare_mask), 0.0, 1.0)
    g_ch = np.clip(albedo * (1.00 - 0.02 * mare_mask), 0.0, 1.0)
    b_ch = np.clip(albedo * (0.95 + 0.05 * mare_mask), 0.0, 1.0)
    rgb = np.stack([r_ch, g_ch, b_ch], axis=-1)
    Image.fromarray((rgb * 255.0).astype(np.uint8)).save(os.path.join(OUT_DIR, "T_Celestial_MoonAlbedo.png"))

    # Crisp Sobel normal map (stronger relief along the terminator!)
    gx = np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)
    gy = np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)
    strength = 6.2
    nx = -gx * strength
    ny = -gy * strength
    nz = np.ones_like(height, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-8)
    nrgb = np.stack([nx * inv_len * 0.5 + 0.5, ny * inv_len * 0.5 + 0.5, nz * inv_len * 0.5 + 0.5], axis=-1)
    Image.fromarray((np.clip(nrgb, 0.0, 1.0) * 255.0).astype(np.uint8)).save(os.path.join(OUT_DIR, "T_Celestial_MoonNormal.png"))


def generate_starfield():
    """4096x2048 3D-direction prehistoric night sky: warm bright Sagittarius Galactic Core + organically fragmented Great Rift + 8,200 spectral stars."""
    W, H = 4096, 2048
    lon = np.linspace(-np.pi, np.pi, W, endpoint=False, dtype=np.float32)
    lat = np.linspace(np.pi * 0.5, -np.pi * 0.5, H, dtype=np.float32)
    LON, LAT = np.meshgrid(lon, lat)
    dx = np.cos(LAT) * np.cos(LON)
    dy = np.cos(LAT) * np.sin(LON)
    dz = np.sin(LAT)

    gal_pole = np.array([0.24, -0.58, 0.78], dtype=np.float32)
    gal_pole /= np.linalg.norm(gal_pole)
    gal_center = np.array([0.62, 0.68, 0.39], dtype=np.float32)
    gal_center = gal_center - np.dot(gal_center, gal_pole) * gal_pole
    gal_center /= np.linalg.norm(gal_center)

    # Multi-scale 3D turbulence to warp the Milky Way & fragment the Great Rift organically (ZERO parallel stripes!)
    warp_a = fbm_3d_dir(dx * 3.8, dy * 3.8, dz * 3.8, octaves=4, seed=101) - 0.5
    warp_b = fbm_3d_dir(dx * 9.5 + 2.1, dy * 9.5 - 3.4, dz * 9.5 + 1.2, octaves=4, seed=151) - 0.5
    cloud_macro = fbm_3d_dir(dx * 5.0 + warp_a * 0.9, dy * 5.0 - warp_a * 0.7, dz * 5.0 + warp_b * 0.5, octaves=5, seed=203)
    cloud_fine  = fbm_3d_dir(dx * 15.0 + warp_b * 1.1, dy * 15.0 + warp_a * 0.8, dz * 15.0 - warp_b * 0.9, octaves=4, seed=257)
    dust_clumps = fbm_3d_dir(dx * 11.5 - 1.7, dy * 11.5 + 4.2, dz * 11.5 - 2.3, octaves=5, seed=311)

    b_raw = np.arcsin(np.clip(dx * gal_pole[0] + dy * gal_pole[1] + dz * gal_pole[2], -1.0, 1.0))
    b = b_raw + warp_a * 0.085 + warp_b * 0.032

    core_dot = np.clip(dx * gal_center[0] + dy * gal_center[1] + dz * gal_center[2], 0.0, 1.0)
    core = core_dot ** 3.8
    anti_core = np.clip(-(dx * gal_center[0] + dy * gal_center[1] + dz * gal_center[2]), 0.0, 1.0) ** 2.0

    # Rich bulging Sagittarius Core + organic star clouds
    width = 0.13 + 0.15 * core
    band = np.exp(-((b / width) ** 2)) * (0.30 + 1.15 * core + 0.10 * anti_core)

    # Fragmented, asymmetric Great Rift + secondary dark nebulae (Pipe / Coal Sack pockets)
    rift_center = b_raw + warp_a * 0.14 + warp_b * 0.055
    rift_env = np.exp(-((rift_center / (0.048 + 0.035 * dust_clumps)) ** 2))
    rift_mask = np.clip((dust_clumps * 0.65 + cloud_fine * 0.35 - 0.34) / 0.30, 0.0, 1.0)
    rift_mask = rift_mask * rift_mask * (3.0 - 2.0 * rift_mask)
    rift = 1.0 - 0.86 * rift_env * rift_mask * (0.35 + 0.65 * core_dot)

    mw_lum = band * (0.30 + 1.35 * cloud_macro) * (0.62 + 0.65 * cloud_fine) * rift

    # Distinct warm golden-amber Galactic Core transitioning to cool dusty silver-blue outer spiral arms
    mw_r = mw_lum * (0.19 + 0.34 * core)
    mw_g = mw_lum * (0.21 + 0.23 * core)
    mw_b = mw_lum * (0.29 + 0.08 * core)

    # Pure deep neutral-black space background
    img = np.zeros((H, W, 3), dtype=np.float32)
    img[:, :, 0] = 0.0022 + mw_r * 0.56
    img[:, :, 1] = 0.0028 + mw_g * 0.56
    img[:, :, 2] = 0.0046 + mw_b * 0.56

    # 8,200 power-law spectral stars (aspect-corrected 3D angular PSF, zero stretching!)
    rng = np.random.default_rng(2026)
    num_stars = 8200
    n_mw = int(num_stars * 0.38)
    n_iso = num_stars - n_mw

    u_iso = rng.uniform(-1.0, 1.0, n_iso)
    phi_iso = rng.uniform(-np.pi, np.pi, n_iso)
    sr_iso = np.sqrt(1.0 - u_iso * u_iso)
    sx_iso, sy_iso, sz_iso = sr_iso * np.cos(phi_iso), sr_iso * np.sin(phi_iso), u_iso

    gal_u = np.cross(gal_pole, gal_center)
    az_mw = rng.uniform(-np.pi, np.pi, n_mw)
    b_mw = rng.normal(0.0, 0.14, n_mw)
    cb_mw = np.cos(b_mw)
    sb_mw = np.sin(b_mw)
    sx_mw = cb_mw * (np.cos(az_mw) * gal_center[0] + np.sin(az_mw) * gal_u[0]) + sb_mw * gal_pole[0]
    sy_mw = cb_mw * (np.cos(az_mw) * gal_center[1] + np.sin(az_mw) * gal_u[1]) + sb_mw * gal_pole[1]
    sz_mw = cb_mw * (np.cos(az_mw) * gal_center[2] + np.sin(az_mw) * gal_u[2]) + sb_mw * gal_pole[2]

    sx = np.concatenate([sx_iso, sx_mw])
    sy = np.concatenate([sy_iso, sy_mw])
    sz = np.concatenate([sz_iso, sz_mw])

    spec_palette = np.array([
        [0.72, 0.84, 1.00],
        [0.88, 0.93, 1.00],
        [1.00, 0.99, 0.96],
        [1.00, 0.93, 0.80],
        [1.00, 0.80, 0.58],
        [1.00, 0.68, 0.48],
    ], dtype=np.float32)
    spec_probs = [0.14, 0.24, 0.28, 0.18, 0.11, 0.05]
    spec_idx = rng.choice(len(spec_palette), size=num_stars, p=spec_probs)

    p = rng.uniform(0.0, 1.0, num_stars)
    bright = np.where(p < 0.84, rng.uniform(0.14, 0.42, num_stars),
             np.where(p < 0.965, rng.uniform(0.45, 0.88, num_stars),
                      rng.uniform(0.95, 1.55, num_stars)))
    ang_sigma = np.where(p < 0.84, 0.00120, np.where(p < 0.965, 0.00175, 0.00275))

    for i in range(num_stars):
        slat = math.asin(max(-0.9999, min(0.9999, float(sz[i]))))
        slon = math.atan2(float(sy[i]), float(sx[i]))
        cy = int((0.5 - slat / np.pi) * (H - 1))
        cx = int(((slon + np.pi) / (2.0 * np.pi)) * W) % W
        sig = float(ang_sigma[i])
        rad_y = max(2, int(math.ceil(sig * 3.8 * H / np.pi)))
        cos_lat = max(0.08, math.cos(slat))
        rad_x = max(2, int(math.ceil(rad_y / cos_lat)))
        y0 = max(0, cy - rad_y)
        y1 = min(H, cy + rad_y + 1)
        xs = (np.arange(cx - rad_x, cx + rad_x + 1) % W)
        ys = np.arange(y0, y1)
        if len(ys) == 0:
            continue
        YY, XX = np.meshgrid(ys, xs, indexing="ij")
        dot = dx[YY, XX] * sx[i] + dy[YY, XX] * sy[i] + dz[YY, XX] * sz[i]
        ang2 = 2.0 * np.maximum(0.0, 1.0 - dot)
        psf = np.exp(-ang2 / (2.0 * sig * sig)) * float(bright[i])
        col = spec_palette[spec_idx[i]]
        img[YY, XX, 0] += psf * col[0]
        img[YY, XX, 1] += psf * col[1]
        img[YY, XX, 2] += psf * col[2]

    dither = (rng.uniform(-0.5, 0.5, img.shape) + rng.uniform(-0.5, 0.5, img.shape)) / 255.0
    img = np.clip(img + dither, 0.0, 1.0)
    Image.fromarray((img * 255.0).astype(np.uint8)).save(os.path.join(OUT_DIR, "T_Celestial_Starfield.png"))


def generate_sun():
    W = 512
    u = np.linspace(-1.0, 1.0, W, dtype=np.float32)
    U, V = np.meshgrid(u, u)
    r = np.sqrt(U * U + V * V)
    gran = fbm_2d(U * 10.0, V * 10.0, octaves=5, seed=313)
    limb = np.clip(1.0 - 0.35 * (r ** 2.2), 0.55, 1.0)
    val = np.clip((0.86 + 0.24 * gran) * limb, 0.0, 1.0)
    rgb = np.stack([val, val * 0.94, val * 0.80], axis=-1)
    Image.fromarray((rgb * 255.0).astype(np.uint8)).save(os.path.join(OUT_DIR, "T_Celestial_Sun.png"))


def generate_corona():
    """Asymmetric multi-streamer r^-3 Solar Corona + thin pink chromosphere + diamond ring + PURE BLACK interior."""
    W = 1024
    u = np.linspace(-1.0, 1.0, W, dtype=np.float32)
    U, V = np.meshgrid(u, u)
    r = np.sqrt(U * U + V * V)
    ang = np.arctan2(V, U)

    # Exact Moon limb radius in corona UV space (MoonScale 36.1 / CoronaScale 180 = 0.200)
    r_limb = 0.200
    dr = np.maximum(r - r_limb, 0.001)

    edge_fade = np.clip(1.0 - np.clip((r - 0.52) / 0.40, 0.0, 1.0), 0.0, 1.0)
    edge_fade = edge_fade * edge_fade * (3.0 - 2.0 * edge_fade)
    # Hard clean occultation inside Moon disc so interior is 100% pure black!
    outside_disc = np.clip((r - r_limb) / 0.008, 0.0, 1.0)

    # Crisp r^-3 inner corona
    base_corona = (0.036 / (dr + 0.036)) ** 2.8

    # 3 asymmetric long coronal streamers + delicate polar plumes
    streamer_angles = [0.22, 3.02, -2.42]
    streamer_widths = [0.30, 0.24, 0.36]
    streamer_lens   = [1.45, 1.18, 0.82]
    streamers = np.zeros_like(r)
    for sa, sw, sl in zip(streamer_angles, streamer_widths, streamer_lens):
        da = np.arctan2(np.sin(ang - sa), np.cos(ang - sa))
        w_eff = sw / (1.0 + dr * 2.5)
        s = np.exp(-((da / w_eff) ** 2)) * ((0.10 / (dr + 0.10)) ** (2.2 / sl))
        streamers += s * 0.78

    wisps = 0.72 + 0.48 * np.sin(ang * 21.0 + 1.4 * np.sin(ang * 5.0)) * np.exp(-dr * 3.5)
    wisps += 0.22 * np.cos(ang * 39.0 - dr * 4.5) * np.exp(-dr * 5.5)
    polar_plumes = (np.sin(ang) ** 4) * (0.55 + 0.45 * np.cos(ang * 46.0)) * np.exp(-dr * 8.0) * 0.42

    corona = (base_corona * 0.85 + streamers * 0.68 + polar_plumes) * np.clip(wisps, 0.35, 1.45) * outside_disc * edge_fade

    # Thin pink-magenta chromosphere rim hugging just outside the lunar silhouette
    chromo = np.exp(-(((r - (r_limb + 0.009)) / 0.010) ** 2)) * 0.90 * outside_disc * edge_fade

    # Crisp Diamond-Ring flare at upper-right limb (angle = 0.65 rad)
    dr_ang = 0.65
    dx_f = U - math.cos(dr_ang) * (r_limb + 0.007)
    dy_f = V - math.sin(dr_ang) * (r_limb + 0.007)
    dist_f = np.sqrt(dx_f * dx_f + dy_f * dy_f)
    diamond = np.exp(-dist_f / 0.018) * 1.15 + np.exp(-dist_f / 0.058) * 0.32
    spike1 = np.exp(-np.abs(dx_f * 0.82 + dy_f * 0.57) / 0.0038) * np.exp(-dist_f / 0.13) * 0.52
    spike2 = np.exp(-np.abs(-dx_f * 0.57 + dy_f * 0.82) / 0.0038) * np.exp(-dist_f / 0.13) * 0.52
    flare = (diamond + spike1 + spike2) * outside_disc * edge_fade

    cr = np.clip(corona * 0.95 + chromo * 1.00 + flare * 1.00, 0.0, 1.0)
    cg = np.clip(corona * 0.98 + chromo * 0.24 + flare * 0.96, 0.0, 1.0)
    cb = np.clip(corona * 1.05 + chromo * 0.52 + flare * 0.88, 0.0, 1.0)
    rgb = np.stack([cr, cg, cb], axis=-1)
    Image.fromarray((rgb * 255.0).astype(np.uint8)).save(os.path.join(OUT_DIR, "T_Celestial_Corona.png"))


def generate_moon_halo():
    W = 512
    u = np.linspace(-1.0, 1.0, W, dtype=np.float32)
    U, V = np.meshgrid(u, u)
    r = np.sqrt(U * U + V * V)
    edge_fade = np.clip(1.0 - np.clip((r - 0.50) / 0.44, 0.0, 1.0), 0.0, 1.0)
    edge_fade = edge_fade * edge_fade * (3.0 - 2.0 * edge_fade)
    halo = (np.exp(-r * 5.2) * 0.72 + np.exp(-r * 2.1) * 0.28) * edge_fade
    rgb = np.stack([halo * 0.80, halo * 0.88, halo * 1.00], axis=-1)
    Image.fromarray((np.clip(rgb, 0.0, 1.0) * 255.0).astype(np.uint8)).save(os.path.join(OUT_DIR, "T_Celestial_MoonHalo.png"))


if __name__ == "__main__":
    generate_moon()
    generate_starfield()
    generate_sun()
    generate_corona()
    generate_moon_halo()
    print("SKY_TEXTURES_V4_OK")
