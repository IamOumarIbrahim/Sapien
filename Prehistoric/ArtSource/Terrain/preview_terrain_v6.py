"""Hillshade + splat preview of the terrain generator. Usage: python3 preview_terrain_v6.py dump.bin out.png"""
import sys, numpy as np
from PIL import Image
a = np.fromfile(sys.argv[1], dtype=np.float32).reshape(321, 961, 9)
h, w, rock, snow, ash, wet, sand, forest, ice = [a[..., i] for i in range(9)]
def lerp(c, col, m): return c + (np.array(col) - c) * m[..., None]
c = np.zeros((321, 961, 3)) + [112, 128, 70]
for col, m in ([48,80,42], forest), ([214,190,135], sand), ([125,115,105], rock), ([62,54,52], ash), ([80,70,50], wet), ([238,240,245], snow), ([180,215,235], ice):
    c = lerp(c, col, m)
gy, gx = np.gradient(h, 1.25)
n = np.dstack([-gx, -gy, np.ones_like(h)]); n /= np.linalg.norm(n, axis=2)[..., None]
l = np.array([-0.55, -0.5, 0.65]); l /= np.linalg.norm(l)
c = c * (0.35 + 0.85 * np.clip(n @ l, 0, 1))[..., None]
c = lerp(c, [40,95,150], ((w > -999) & (h < w)) * 0.85)
Image.fromarray(np.clip(c, 0, 255).astype(np.uint8)).resize((1920, 642), Image.LANCZOS).save(sys.argv[2])
print("height", h.min(), h.max())
