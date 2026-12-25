#!/usr/bin/env python3
"""Download curated CC0 2K PBR terrain textures directly from Poly Haven's official public API."""
import os
import json
import urllib.request

OUT_DIR = "/home/oumar/Sapien/Prehistoric/ArtSource/CC0_Textures"
os.makedirs(OUT_DIR, exist_ok=True)

ASSETS = [
    ("snow_02",           "Highland_Snow"),
    ("rock_face_03",      "Highland_Rock"),
    ("burned_ground_01",  "Highland_VolcanicAsh"),
    ("aerial_grass_rock", "Temperate_Grass"),
    ("forest_floor",      "Temperate_ForestFloor"),
    ("coast_sand_02",     "Coastal_Sand"),
    ("brown_mud_02",      "Bank_Mud"),
    ("gravel_ground_01",  "Bank_Gravel"),
]

HEADERS = {"User-Agent": "SapienUE5/1.0"}

def fetch_json(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())

def download_file(url, dest):
    if os.path.exists(dest) and os.path.getsize(dest) > 10000:
        return False
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as f:
        f.write(r.read())
    return True

for asset_id, prefix in ASSETS:
    data = fetch_json(f"https://api.polyhaven.com/files/{asset_id}")
    for map_key, suffix in [("Diffuse", "Diff"), ("nor_dx", "Norm"), ("Rough", "Rough")]:
        node = data.get(map_key)
        if not node and map_key == "nor_dx":
            node = data.get("nor_gl")
        if not node:
            print(f"WARN: {asset_id} missing {map_key}")
            continue
        res_node = node.get("2k") or node.get("1k")
        fmt_node = res_node.get("jpg") or res_node.get("png")
        url = fmt_node["url"]
        ext = "jpg" if "jpg" in url.lower() else "png"
        dest = os.path.join(OUT_DIR, f"T_{prefix}_{suffix}.{ext}")
        did = download_file(url, dest)
        print(f"{'DL' if did else 'OK'} {os.path.basename(dest)} ({os.path.getsize(dest)//1024} KB)")

print("CC0_TEXTURES_OK")
