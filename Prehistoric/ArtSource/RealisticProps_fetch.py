import os, json, urllib.request
from concurrent.futures import ThreadPoolExecutor

OUT_ROOT = "/home/oumar/Sapien/Prehistoric/ArtSource/RealisticProps"
os.makedirs(OUT_ROOT, exist_ok=True)

ASSETS = [
    "fir_sapling_medium",
    "boulder_01",
    "dead_tree_trunk",
    "fern_02",
    "shrub_04",
    "island_tree_02",
    "quiver_tree_01",
    "coast_rocks_01",
    "grass_medium_01",
    "grass_medium_02",
    "grass_bermuda_01",
    "weed_plant_02",
    "dandelion_01",
    "flower_gazania",
    "flower_ursinia",
    "rock_moss_set_01",
    "rock_moss_set_02",
    "namaqualand_boulder_02",
    "namaqualand_stones_01",
    "rock_07",
    "rock_09",
    "stone_01",
    "tree_stump_01",
    "tree_stump_02",
    "dry_branches_medium_01",
    "root_cluster_01",
    "wild_rooibos_bush",
    "shrub_02",
    "shrub_03",
    "nettle_plant",
    "dead_quiver_trunk",
    "dead_tree_trunk_02",
]

def download_file(url, dest):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return
    req = urllib.request.Request(url, headers={"User-Agent": "SapienAssetScout/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
        while True:
            chunk = r.read(1024 * 256)
            if not chunk:
                break
            f.write(chunk)

def fetch_asset(asset_id):
    api_url = f"https://api.polyhaven.com/files/{asset_id}"
    req = urllib.request.Request(api_url, headers={"User-Agent": "SapienAssetScout/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))
    gltf_entry = data["gltf"]["1k"]["gltf"]
    asset_dir = os.path.join(OUT_ROOT, asset_id)
    os.makedirs(asset_dir, exist_ok=True)

    main_url = gltf_entry["url"]
    main_name = os.path.basename(main_url)
    tasks = [(main_url, os.path.join(asset_dir, main_name))]
    for rel_path, info in gltf_entry.get("include", {}).items():
        tasks.append((info["url"], os.path.join(asset_dir, rel_path)))

    with ThreadPoolExecutor(max_workers=6) as ex:
        list(ex.map(lambda p: download_file(p[0], p[1]), tasks))
    total_mb = sum(os.path.getsize(p[1]) for p in tasks if os.path.exists(p[1])) / 1e6
    print(f"OK {asset_id:22s}: {len(tasks):2d} files ({total_mb:6.2f} MB) -> {os.path.join(asset_dir, main_name)}")

with ThreadPoolExecutor(max_workers=4) as pool:
    list(pool.map(fetch_asset, ASSETS))
print("ALL_REALISTIC_PROPS_FETCHED")
