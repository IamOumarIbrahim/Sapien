# Sapien — Biome-Specific Elements, Prehistoric Traces & CC0 Resource Manifest

## 1. Integrated CC0 PBR Terrain Textures (Downloaded via Poly Haven Official API)
All textures below are **CC0 1.0 Universal (Public Domain)** from [Poly Haven](https://polyhaven.com/textures/ground-terrain), imported into `/Game/Environment/Materials/`:

| Biome | Asset ID | UE5 Texture Prefix | Usage | License |
| :--- | :--- | :--- | :--- | :---: |
| **Highland** | `snow_02` | `T_Highland_Snow_*` | Alpine snowfields, glaciers, high passes | CC0 |
| **Highland** | `rock_face_03` | `T_Highland_Rock_*` | Ridgelines, cliffs, scree slopes, talus | CC0 |
| **Highland** | `burned_ground_01` | `T_Highland_VolcanicAsh_*` | Volcano flanks, basalt fields, lava tubes, fumaroles | CC0 |
| **Temperate** | `aerial_grass_rock` | `T_Temperate_Grass_*` | Rolling hills, floodplains, meadows | CC0 |
| **Temperate** | `forest_floor` | `T_Temperate_ForestFloor_*` | Layered forest canopy, leaf litter, wetlands, riverbanks | CC0 |
| **Coastal** | `coast_sand_02` | `T_Coastal_Sand_*` | Beaches, dunes, coves, tidal flats | CC0 |

## 2. Integrated 3D Biome Landmarks, Props & Prehistoric Traces
### Landmarks (`/Game/Environment/{Highland,Temperate,Coastal}/`)
- **Highland (5)**: `SM_Highland_Mountains`, `SM_Highland_Volcano`, `SM_Highland_Glacier`, `SM_Highland_Cliffs`, `SM_Highland_Geyser`
- **Temperate (7)**: `SM_Temperate_Valleys`, `SM_Temperate_Waterfall`, `SM_Temperate_LakePond`, `SM_Temperate_Forest`, `SM_Temperate_River`, `SM_Temperate_Caves`, `SM_Temperate_FertileLand`
- **Coastal (4)**: `SM_Coastal_Ocean`, `SM_Coastal_Beach`, `SM_Coastal_Islands`, `SM_Coastal_Desert`

### Instanced Biome-Specific Props (`/Game/Environment/Props/`)
- **Highland**: `SM_Prop_BasaltColumn`, `SM_Prop_TalusBoulder`, `SM_Prop_FumaroleVent`, `SM_Prop_AlpineConifer`
- **Temperate**: `SM_Prop_FallenLog`, `SM_Prop_FernCluster`, `SM_Prop_MushroomPatch`, `SM_Prop_BerryBush`
- **Coastal**: `SM_Prop_SeaStack`, `SM_Prop_CoastalTree` (inspired by Poly Haven `island_tree_02`), `SM_Prop_DuneGrass`, `SM_Prop_Driftwood`

### Prehistoric Traces (`/Game/Environment/Traces/` — Pleistocene Ecosystem)
- `SM_Trace_MammothRibcage`: Megafauna ribcage & tusk carcass / predator feeding ground
- `SM_Trace_FossilSlab`: Embedded ammonite fossil rock outcrop
- `SM_Trace_Trackway`: Embossed megafauna footprint trail along migration routes & riverbanks
- `SM_Trace_GroundNest`: Woven twig/earth ground nest with eggs

## 3. Verified External Expansion Resources & Attribution Registry
| Source | URL | Coverage | License | Attribution Required? |
| :--- | :--- | :--- | :--- | :---: |
| **Poly Haven Terrain & Models** | https://polyhaven.com/textures/ground-terrain & https://polyhaven.com/a/island_tree_02 | Ground PBR maps, coastal island tree, nature scans | CC0 | No |
| **ambientCG Rocks / Sand / Ground** | https://ambientcg.com/?q=rock | Rock, sand, mud, snow, bark PBR materials | CC0 | No |
| **Quaternius Simple Nature Pack** | https://quaternius.com/packs/simplenature.html | Stylized trees, grass, rocks, bushes | CC0 | No |
| **Quaternius Ultimate Stylized Nature** | https://quaternius.com/packs/ultimatestylizednature.html | 60+ nature assets with normal maps | CC0 | No |
| **Sketchfab Smilodon Skull Scan** | https://sketchfab.com/3d-models/saber-toothed-tiger-cat-ice-age-smilodon-5737f1c39e184a2da1c581b9fab7ec46 | Prehistoric Ice-Age Smilodon skull trace | **CC Attribution (CC-BY)** | **YES — credit author in game credits if imported** |

## Realistic Photogrammetry 3D Props (Poly Haven — CC0, Integrated)

All low-poly placeholder props (`SM_Prop_*`) were removed and replaced with real Poly Haven CC0 photogrammetry 3D models mapped to `docs/monolith.md` biomes, imported under `/Game/Environment/PropsRealistic/`:

| Biome (`monolith.md`) | Poly Haven Asset ID | License | UE5 Asset Path |
|---|---|---|---|
| Highland (Alpine Conifer) | `fir_sapling_medium` | CC0 | `/Game/Environment/PropsRealistic/GameReady/SM_Realistic_FirTree` |
| Highland (Talus Boulder) | `boulder_01` | CC0 | `/Game/Environment/PropsRealistic/boulder_01/boulder_01_1k/StaticMeshes/boulder_01_1k` |
| Temperate (Woodland Tree) | `island_tree_02` | CC0 | `/Game/Environment/PropsRealistic/GameReady/SM_Realistic_IslandTree` |
| Temperate (Fallen Log) | `dead_tree_trunk` | CC0 | `/Game/Environment/PropsRealistic/dead_tree_trunk/dead_tree_trunk_1k/StaticMeshes/dead_tree_trunk_1k` |
| Temperate (Forest Fern) | `fern_02` | CC0 | `/Game/Environment/PropsRealistic/fern_02/fern_02_1k/StaticMeshes/fern_02_b` |
| Temperate (Woodland Shrub) | `shrub_04` | CC0 | `/Game/Environment/PropsRealistic/shrub_04/shrub_04_1k/StaticMeshes/shrub_04_1k` |
| Coastal (Island Tree) | `island_tree_02` | CC0 | `/Game/Environment/PropsRealistic/GameReady/SM_Realistic_IslandTree` |
| Coastal (Desert Flora) | `quiver_tree_01` | CC0 | `/Game/Environment/PropsRealistic/quiver_tree_01/quiver_tree_01_1k/StaticMeshes/quiver_tree_01_1k` |
| Coastal (Shore Rocks) | `coast_rocks_01` | CC0 | `/Game/Environment/PropsRealistic/coast_rocks_01/coast_rocks_01_1k/StaticMeshes/coast_rocks_01_1k` |
| Coastal (Driftwood) | `dead_tree_trunk` | CC0 | `/Game/Environment/PropsRealistic/dead_tree_trunk/dead_tree_trunk_1k/StaticMeshes/dead_tree_trunk_1k` |

Comparison sheet: `Prehistoric/ArtSource/BiomeElements/realistic_props_comparison.png`.
