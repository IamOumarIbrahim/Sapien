"""Composes bough / leaf-spray textures (RGBA) from the CC0 Poly Haven scans and fetches CC0 bark."""
import json, math, random, urllib.request
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter, ImageDraw

ROOT = Path(__file__).resolve().parent
SCAN = ROOT.parent / "RealisticProps"
TEX = ROOT / "tex"

def cut(path, boxes):
    im = Image.open(path).convert("RGB")
    a = np.asarray(im).astype(np.float32)
    alpha = np.clip((a.max(axis=2) - 14.0) * 14.0, 0, 255).astype(np.uint8)
    rgba = im.convert("RGBA"); rgba.putalpha(Image.fromarray(alpha))
    out = []
    for b in boxes:
        s = rgba.crop(tuple(int(v * im.width / 1000) for v in b))
        out.append(s.crop(s.getbbox()))
    return out

def paste(canvas, sprite, base, angle, length, shade):
    """Pastes a sprite whose stem is at its bottom centre; angle 0 points right (+x), CCW degrees."""
    k = length / sprite.height
    s = sprite.resize((max(2, int(sprite.width * k)), max(2, int(sprite.height * k))), Image.LANCZOS)
    a = np.asarray(s).astype(np.float32); a[..., :3] *= shade
    s = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")
    side = int(math.hypot(s.width, s.height)) * 2 + 4   # room for any rotation about the stem
    big = Image.new("RGBA", (side, side))
    big.paste(s, (big.width // 2 - s.width // 2, big.height // 2 - s.height), s)
    big = big.rotate(angle - 90, resample=Image.BICUBIC)
    canvas.alpha_composite(big, (int(base[0] - big.width / 2), int(base[1] - big.height / 2)))

def bleed(im):
    """Fills transparent texels with nearby colour so mips do not darken at the edges."""
    base = im.convert("RGB")
    a = np.asarray(im)[..., 3] > 40
    mean = np.asarray(base)[a].mean(axis=0)
    bg = Image.new("RGB", im.size, tuple(int(v) for v in mean))
    for r in (24, 8, 3):
        blur = np.asarray(Image.composite(base, bg, im.split()[3]).filter(ImageFilter.GaussianBlur(r)))
        bg = Image.fromarray(blur)
    out = Image.composite(base, bg, im.split()[3].point(lambda v: 255 if v > 100 else 0)).convert("RGBA")
    out.putalpha(im.split()[3])
    return out

def bough(name, sprites, seed, tint, droop, density, size):
    """A branch seen from above, stem at the left edge middle, growing to +x."""
    rng = random.Random(seed)
    W, H = 1024, 512
    c = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(c)
    d.line([(0, H // 2), (W * 0.9, H // 2)], fill=(58, 42, 28, 255), width=9)
    for layer, shade in enumerate((0.55, 0.78, 1.0)):
        n = int(density)
        for i in range(n):
            t = (i + rng.random()) / n
            x = 20 + t * W * 0.86
            side = 1 if (i + layer) % 2 else -1
            ang = side * rng.uniform(32, 68) - droop * t
            reach = size * (1.0 - 0.6 * t) * rng.uniform(0.75, 1.15)
            paste(c, rng.choice(sprites), (x, H / 2 + rng.uniform(-10, 10)), ang, reach, shade * rng.uniform(0.85, 1.1))
        paste(c, rng.choice(sprites), (W * 0.74, H / 2), rng.uniform(-6, 6), W * 0.25, shade)
    a = np.asarray(c).astype(np.float32); a[..., :3] *= np.array(tint)
    bleed(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA")).save(TEX / f"{name}.png")

def spray(name, leaves, seed, tints, count):
    rng = random.Random(seed)
    S = 1024
    c = Image.new("RGBA", (S, S))
    d = ImageDraw.Draw(c)
    for k in range(7):
        a = k / 7 * math.tau
        d.line([(S / 2, S / 2), (S / 2 + math.cos(a) * 330, S / 2 + math.sin(a) * 330)], fill=(64, 48, 32, 255), width=6)
    for i in range(count):
        r = math.sqrt(rng.random()) * 390; a = rng.random() * math.tau
        base = (S / 2 + math.cos(a) * r, S / 2 + math.sin(a) * r)
        leaf = np.asarray(rng.choice(leaves)).astype(np.float32).copy()
        leaf[..., :3] *= np.array(rng.choice(tints))
        leaf = Image.fromarray(np.clip(leaf, 0, 255).astype(np.uint8), "RGBA")
        paste(c, leaf, base, -math.degrees(a) + rng.uniform(-60, 60), rng.uniform(95, 140), 0.55 + 0.5 * i / count)
    bleed(c).save(TEX / f"{name}.png")

def bark(asset, name):
    req = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Sapien/1.0"}), timeout=60).read()
    files = json.loads(req(f"https://api.polyhaven.com/files/{asset}"))
    keys = {k.lower(): k for k in files}
    for key, suffix in (("diffuse", "D"), ("nor_dx", "N"), ("rough", "R")):
        out = TEX / f"{name}_{suffix}.jpg"
        if not out.exists():
            out.write_bytes(req(files[keys[key]]["1k"]["jpg"]["url"]))

tw = cut(SCAN / "fir_sapling_medium/textures/fir_sapling_medium_twigs_diff_1k.jpg",
         [(185, 40, 420, 310), (640, 40, 920, 360), (290, 390, 640, 780), (620, 440, 930, 830)])
bough("Bough_Fir", tw, 1, (1.0, 1.04, 0.92), 8, 26, 240)
bough("Bough_Spruce", tw, 2, (0.82, 0.95, 1.0), 2, 34, 200)
bough("Bough_Cedar", tw, 3, (1.18, 1.12, 0.72), 26, 30, 230)
bough("Bough_Pine", tw, 4, (1.05, 1.02, 0.82), -6, 18, 260)
lv = cut(SCAN / "island_tree_02/textures/island_tree_02_leaves_diff_1k.jpg",
         [(0, 10, 165, 420), (160, 10, 340, 420), (355, 30, 480, 390), (495, 40, 640, 380), (660, 10, 810, 430)])
spray("Spray_Alder", lv, 5, [(0.95, 1.0, 0.85), (0.82, 0.95, 0.8), (1.1, 1.08, 0.8)], 190)
spray("Spray_Maple", lv, 6, [(1.45, 0.95, 0.45), (1.6, 0.7, 0.35), (1.3, 1.1, 0.5)], 170)
for asset, name in (("pine_bark", "Bark_Pine"), ("japanese_cedar_bark", "Bark_Cedar"),
                    ("tree_bark_03", "Bark_Fir"), ("bark_platanus", "Bark_Alder")):
    bark(asset, name)
sheet = Image.new("RGB", (1536, 1024), (110, 120, 140))
for i, n in enumerate(["Bough_Fir", "Bough_Spruce", "Bough_Cedar", "Bough_Pine", "Spray_Alder", "Spray_Maple"]):
    im = Image.open(TEX / f"{n}.png"); im.thumbnail((512, 512))
    sheet.paste(im, ((i % 3) * 512, (i // 3) * 512), im)
sheet.save("/tmp/boughs.jpg")
