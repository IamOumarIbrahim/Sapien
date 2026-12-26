import os, sys
from PIL import Image, ImageDraw
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
shots = open(out + "/shots.txt").read().split()
sheet = Image.new("RGB", (480 * 5, 270 * ((len(shots) + 4) // 5))); d = ImageDraw.Draw(sheet)
for i, f in enumerate(shots):
    p = (i % 5 * 480, i // 5 * 270); sheet.paste(Image.open(f).convert("RGB"), p); d.text((p[0] + 6, p[1] + 6), os.path.basename(f)[2:-4], fill=(255, 255, 0))
sheet.save(out + "/review_sheet.png")
