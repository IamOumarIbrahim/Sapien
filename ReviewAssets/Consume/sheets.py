import os, json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from PIL import Image, ImageDraw
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
for act in ("eat", "drink"):
    s = Image.new("RGB", (2560, 1800)); d = ImageDraw.Draw(s)
    for r, st in enumerate(("1lines", "2skeleton", "3silhouette", "4clay", "5pbr")):
        for i in range(4): s.paste(Image.open(f"{OUT}/r_{act}_{st}_{i}.png").convert("RGB"), (i * 640, r * 360))
        d.text((8, r * 360 + 8), st[1:], fill=(255, 200, 0))
    s.save(f"{OUT}/stages_{act}.png")
tr = json.load(open(f"{OUT}/tracks.json"))
fig, ax = plt.subplots(3, 2, figsize=(14, 8), sharex="col")
for c, act in enumerate(("eat", "drink")):
    p = np.array([w for w, _, _ in tr[act]["wrist"]]); t = np.arange(len(p)) / 60
    v = np.gradient(p, 1 / 60, axis=0); a = np.gradient(v, 1 / 60, axis=0)
    for r, (y, lab) in enumerate(((np.linalg.norm(p - p[0], axis=1), "right wrist travel / m"), (np.linalg.norm(v, axis=1), "speed / m/s"), (np.linalg.norm(a, axis=1), "acceleration / m/s²"))):
        ax[r, c].plot(t, y, "k", lw=1.2); ax[r, c].grid(True); ax[r, c].set_ylabel(lab, style="italic")
    ax[0, c].set_title(act); ax[2, c].set_xlabel("time / s", style="italic")
    print(act, "peak speed %.2f m/s, peak acc %.2f m/s2" % (np.linalg.norm(v, axis=1).max(), np.linalg.norm(a, axis=1).max()))
plt.tight_layout(); plt.savefig(f"{OUT}/motion_graphs.png", dpi=130)
