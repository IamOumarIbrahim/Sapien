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

## Audio (Freesound, CC0 1.0, HQ previews)

| Game sound | Freesound ID | Title |
|---|---|---|
| bed_forest_day | https://freesound.org/s/474342/ | forest-birds3a.WAV |
| surv_calm | https://freesound.org/s/336532/ | survival pass source |
| surv_calm | https://freesound.org/s/683653/ | survival pass source |
| surv_chatter | https://freesound.org/s/641217/ | survival pass source |
| surv_chatter | https://freesound.org/s/706219/ | survival pass source |
| surv_crack | https://freesound.org/s/534023/ | survival pass source |
| surv_crack | https://freesound.org/s/721072/ | survival pass source |
| surv_crack | https://freesound.org/s/840628/ | survival pass source |
| surv_pant | https://freesound.org/s/366077/ | survival pass source |
| surv_pant | https://freesound.org/s/566400/ | survival pass source |
| surv_roll | https://freesound.org/s/577315/ | survival pass source |
| surv_scoop | https://freesound.org/s/454292/ | survival pass source |
| surv_sip | https://freesound.org/s/406691/ | survival pass source |
| surv_sip | https://freesound.org/s/627922/ | survival pass source |
| surv_swallow | https://freesound.org/s/320139/ | survival pass source |
| surv_swallow | https://freesound.org/s/368711/ | survival pass source |
| bed_dawn | https://freesound.org/s/611453/ | Dawn chorus.wav |
| bed_night | https://freesound.org/s/436528/ | Night ambience with crickets |
| bed_meadow | https://freesound.org/s/810416/ | la vilaine summer meadow pm2 |
| bed_wind_soft | https://freesound.org/s/139337/ | Wind is blowing in the grass of a patagonian plain. Wind is blowing in the trees in background. (Tierra del fuego, Argentina).  |
| bed_wind_high | https://freesound.org/s/156414/ | Wind blowing into some cactus spine, on the top of the mountain, in the desert of Atacama (Chile). |
| bed_wind_trees | https://freesound.org/s/459981/ | Strong Wind |
| bed_coast | https://freesound.org/s/450634/ | waves ocean crash on beach nearby wide big metallic sound.flac |
| bed_rain | https://freesound.org/s/486272/ | R30-25a-Steady Heavy Rain.wav |
| bed_rain_heavy | https://freesound.org/s/581639/ | rain and thunder.m4a |
| bed_cicadas | https://freesound.org/s/502204/ | Cicadas and frogs - Antioquia Suroccidental - Bolombolo Colombia |
| bed_underwater | https://freesound.org/s/504641/ | Underwater Ambience |
| river | https://freesound.org/s/442478/ | Forest river flows over rocks.wav |
| waterfall | https://freesound.org/s/650699/ | Waterfall_Meraner_Höhenweg_01_160922.wav |
| lake | https://freesound.org/s/318064/ | Water_Lapping_River.wav |
| surf | https://freesound.org/s/705055/ | Waves crashing on rocks back and forth, loud sometimes |
| fire | https://freesound.org/s/588401/ | Campfire Close Crackling Sticks.mp3 |
| thunder | https://freesound.org/s/559804/ | Booming Thunder in Distance |
| thunder | https://freesound.org/s/613276/ | THunder_recorded_2021_Summer_02.wav |
| thunder | https://freesound.org/s/534023/ | Thunderclap |
| thunder | https://freesound.org/s/876040/ | May Thunder |
| thunder | https://freesound.org/s/477839/ | thunder5.ogg |
| quake | https://freesound.org/s/203281/ | EARTHQUAKE OR DISTANT SPACE SHUTTLE RUMBLE.WAV |
| eruption | https://freesound.org/s/883450/ | Lava Ambience |
| eruption_boom | https://freesound.org/s/879283/ | Distant Explosion |
| eruption_boom | https://freesound.org/s/581124/ | Distant Thunder 3 |
| flood | https://freesound.org/s/530169/ | Large Waterfall 2 (Loopable).wav |
| sandstorm | https://freesound.org/s/438877/ | G56-22-Sandstorm.wav |
| rockfall | https://freesound.org/s/567249/ | Bricks/Stones/Rocks/Gravel Falling |
| rockfall | https://freesound.org/s/567251/ | Stones Falling |
| rockfall | https://freesound.org/s/567250/ | Dropping Rocks |
| branch_snap | https://freesound.org/s/683793/ | Twigs Breaking |
| branch_snap | https://freesound.org/s/164472/ | Crack of branch 3.wav |
| branch_snap | https://freesound.org/s/354103/ | few small branches snapping, close up, high frequency,H6.wav |
| tree_creak | https://freesound.org/s/354104/ | splitting an old tree trunk, close up, one single crack, H6.wav |
| bird_call | https://freesound.org/s/848949/ | Songbirds - Blue-Gray Gnatcatcher, Single |
| crow | https://freesound.org/s/813115/ | Crow Caw |
| crow | https://freesound.org/s/741366/ | Hooded Crow: Cawing |
| crow | https://freesound.org/s/855095/ | Unusual Crow Caw Call 1 |
| crow | https://freesound.org/s/855096/ | Unusual Crow Caw Call 2 |
| raven | https://freesound.org/s/716962/ | Raven Croak or Crow Caw |
| owl | https://freesound.org/s/558396/ | owl_hooting_000102_0145S3 002-070 000-002 068-074.wav |
| owl | https://freesound.org/s/558398/ | owl_hooting_000102_0145S3 002-070 000-002 007-015.wav |
| owl | https://freesound.org/s/558397/ | owl_hooting_000102_0145S3 002-070 000-002 037-044.wav |
| owl | https://freesound.org/s/655380/ | Tawny Owl |
| eagle | https://freesound.org/s/697363/ | Eagle s.mp3 |
| gull | https://freesound.org/s/263786/ | Seagull single call |
| gull | https://freesound.org/s/479595/ | R01-71-Close up Seagull.wav |
| frog | https://freesound.org/s/354132/ | Frog croaking sound effect |
| frog | https://freesound.org/s/391520/ | Frogs croaking.wav |
| frog | https://freesound.org/s/377109/ | frog croak.wav |
| frog | https://freesound.org/s/716959/ | Frog Croak |
| wolf_howl | https://freesound.org/s/370360/ | Wolf Square Howl.aif |
| wolf_howl | https://freesound.org/s/143568/ | wolfs.wav |
| wolf_howl | https://freesound.org/s/380156/ | Howl_Echo.wav |
| wolf_howl | https://freesound.org/s/158780/ | wolves.wav |
| wolf_howl | https://freesound.org/s/472402/ | 22_Lobo_aullando.wav |
| mammoth_far | https://freesound.org/s/885934/ | elephant_trumpeting |
| mammoth_far | https://freesound.org/s/854137/ | Mastodon trumpet |
| mammoth_far | https://freesound.org/s/507467/ | Angry Elephant.aiff |
| boar_call | https://freesound.org/s/442907/ | Pig Grunt |
| boar_call | https://freesound.org/s/536746/ | Pig.ogg |
| boar_call | https://freesound.org/s/473519/ | Oink.mp3 |
| boar_hurt | https://freesound.org/s/71836/ | BREE BREE.wav |
| boar_hurt | https://freesound.org/s/233182/ | Pig - Multiple Snorts 3 (2 pigs) - 96kHz.wav |
| deer_call | https://freesound.org/s/696777/ | Deer_chucker_call_s |
| deer_alarm | https://freesound.org/s/696776/ | Deer_Bark_5_s |
| goat_call | https://freesound.org/s/581240/ | Single Goat Bleating 2x |
| goat_call | https://freesound.org/s/669872/ | bah bala oveja/baa bleat sheep.WAV |
| goat_call | https://freesound.org/s/683259/ | goat.mp3 |
| goat_call | https://freesound.org/s/677220/ | Nigerian Dwarf Buck Goat |
| wolf_growl | https://freesound.org/s/342204/ | Beast Snarling |
| wolf_growl | https://freesound.org/s/389653/ | growl 9.wav |
| wolf_growl | https://freesound.org/s/571386/ | large_animal_groan_growl.wav |
| wolf_growl | https://freesound.org/s/719670/ | Small animal growls |
| wolf_yelp | https://freesound.org/s/350593/ | Chihuahua Puppy Whine |
| dog_call | https://freesound.org/s/277058/ | Single Dog Bark |
| dog_call | https://freesound.org/s/625501/ | Animal Dog Bark And Growl 01.wav |
| dog_call | https://freesound.org/s/485961/ | Dog Barking Distance - 2.wav |
| dog_call | https://freesound.org/s/612858/ | Dog.wav |
| bear_call | https://freesound.org/s/763026/ | Bear Angry Growl |
| bear_call | https://freesound.org/s/771873/ | Growl |
| bear_call | https://freesound.org/s/856648/ | FFL-250 Sound effect |
| bear_roar | https://freesound.org/s/342204/ | Beast Snarling |
| bear_roar | https://freesound.org/s/763026/ | Bear Angry Growl |
| lion_call | https://freesound.org/s/699928/ | Lion Grunt.wav |
| lion_call | https://freesound.org/s/849186/ | Lobo Marino Grunendo - Growling Sea Lion |
| lion_call | https://freesound.org/s/270383/ | lion_growls.wav |
| lion_roar | https://freesound.org/s/611721/ | Big Lion Roar |
| lion_roar | https://freesound.org/s/567803/ | poujade_eva_2020_2021_RoarOfLion(son2).wav |
| lion_roar | https://freesound.org/s/420466/ | Roar.m4a |
| lion_roar | https://freesound.org/s/263115/ | Tiger Roar |
| tiger_growl | https://freesound.org/s/410343/ | Roar.wav |
| tiger_growl | https://freesound.org/s/676477/ | Beast Breath |
| tiger_growl | https://freesound.org/s/67357/ | Tiger.mp3 |
| tiger_growl | https://freesound.org/s/571288/ | tiger_roar.wav |
| hyena_call | https://freesound.org/s/680844/ | HyenaLaugh1.wav |
| hyena_call | https://freesound.org/s/681388/ | Hyena Moan 1 |
| goose_call | https://freesound.org/s/805297/ | goose honk |
| goose_call | https://freesound.org/s/740196/ | Goose Honks - Multiple |
| goose_call | https://freesound.org/s/160686/ | A squeaking goose |
| wings | https://freesound.org/s/395242/ | Wings flapping.mp3 |
| wings | https://freesound.org/s/561009/ | Light Wing Flap |
| wings | https://freesound.org/s/244982/ | Wing Flap (Flag Flapping) 5a |
| hare_squeal | https://freesound.org/s/233182/ | Pig - Multiple Snorts 3 (2 pigs) - 96kHz.wav |
| hare_squeal | https://freesound.org/s/233186/ | Pig - Multiple Breaths 1 - 96kHz.wav |
| porcupine_call | https://freesound.org/s/867551/ | Rodents - African Crested Porcupine; Rattling Quills, Close Perspective |
| croc_call | https://freesound.org/s/527844/ | Alligator Growls 02.wav |
| croc_call | https://freesound.org/s/825609/ | CrocodilianTypeGrowl |
| croc_call | https://freesound.org/s/511430/ | Tiny Croc Chirp |
| snake_hiss | https://freesound.org/s/553374/ | Snake Hiss |
| snake_hiss | https://freesound.org/s/343927/ | hiss2.wav |
| snake_hiss | https://freesound.org/s/578484/ | Hisss 2.m4a |
| snake_hiss | https://freesound.org/s/241562/ | hiss.wav |
| crab_click | https://freesound.org/s/761559/ | crab walking |
| crab_click | https://freesound.org/s/580511/ | Spider_Scuttle.wav |
| crab_click | https://freesound.org/s/738462/ | Percussion, Improv, Organic, Crab 5 |
| fish_splash | https://freesound.org/s/507092/ | Fish Jumping Splash 1.wav |
| bees | https://freesound.org/s/588533/ | Bee recorded individually / Johanna |
| flies | https://freesound.org/s/866635/ | Two flies buzzing in toilet on a hot day Pailhas France 2026-07-31 |
| mosquito | https://freesound.org/s/721485/ | Mosquito |
| step_grass | https://freesound.org/s/505833/ | Footsteps grass.wav |
| step_grass | https://freesound.org/s/854489/ | Isolated footstep sounds on extremely wet grass // Walking on wet grass w/ extremely wet rustling sounds |
| step_grass | https://freesound.org/s/392007/ | FOOTSTEPS DRY LEAVES.wav |
| step_leaves | https://freesound.org/s/398267/ | Walking on dry leaves and twigs.wav |
| step_leaves | https://freesound.org/s/553227/ | Walking through wet forest |
| step_leaves | https://freesound.org/s/264470/ | Footsteps Undergrowth 01 |
| step_dirt | https://freesound.org/s/524857/ | walking-dirtroadforest.wav |
| step_dirt | https://freesound.org/s/750797/ | Gravel Footsteps 1 |
| step_dirt | https://freesound.org/s/813621/ | Footsteps - Dirt, Grass, Ground, Nature |
| step_rock | https://freesound.org/s/565720/ | Footsteps Walking On Gravel Stones Medium Pace.wav |
| step_rock | https://freesound.org/s/377321/ | steps_fieldatm_walking.wav |
| step_sand | https://freesound.org/s/655366/ | walking in beach sand.wav |
| step_sand | https://freesound.org/s/528953/ | Walking on sand and gravel 2 |
| step_sand | https://freesound.org/s/244590/ | Gravel/Sand Walking 1 |
| step_snow | https://freesound.org/s/613849/ | Footsteps_Mountain_Boots_Snow_Walk_Mono.wav |
| step_snow | https://freesound.org/s/555234/ | FOLEY_SNOW FOOTSTEPS_STEREO_EQ BOOST_LIGHT COMPRESSION.wav |
| step_snow | https://freesound.org/s/420555/ | Footsteps_Snow_09.wav |
| step_water | https://freesound.org/s/861369/ | Splashing Footsteps Shallow Water |
| swim_stroke | https://freesound.org/s/438845/ | G54-26-Person Swimming.wav |
| splash | https://freesound.org/s/867461/ | Waboba Moon Ball Water Splash 6 |
| splash | https://freesound.org/s/390005/ | water splash- small |
| surface_gasp | https://freesound.org/s/509880/ | male_gasp.wav |
| surface_gasp | https://freesound.org/s/344407/ | Male Gasp 1.wav |
| surface_gasp | https://freesound.org/s/318077/ | Whimper_Gasp_1_Male |
| drown | https://freesound.org/s/695463/ | Drowning.wav |
| drown | https://freesound.org/s/654044/ | Man making drown noises |
| drown | https://freesound.org/s/725874/ | drowning |
| bubbles | https://freesound.org/s/539823/ | Bubbles 001.wav |
| bubbles | https://freesound.org/s/840042/ | Bubbles |
| breath_hard | https://freesound.org/s/456037/ | heavy breathing while running |
| breath_tired | https://freesound.org/s/320258/ | Rough Breathing.wav |
| shiver | https://freesound.org/s/761567/ | trembling cold |
| shiver | https://freesound.org/s/436785/ | shiver |
| heartbeat | https://freesound.org/s/249716/ | SLOW HEARTBEAT |
| stomach | https://freesound.org/s/447911/ | Growling stomach / Stomach rumbles |
| stomach | https://freesound.org/s/696025/ | Stomach Groaning |
| stomach | https://freesound.org/s/703168/ | fav.stomach.growl.mp3 |
| cough | https://freesound.org/s/743357/ | Dry Slow Double Cough |
| cough | https://freesound.org/s/146873/ | Male sick cough |
| yawn | https://freesound.org/s/272030/ | Male Yawn |
| yawn | https://freesound.org/s/240139/ | Yawn (Male) |
| grunt_jump | https://freesound.org/s/808215/ | jump_grunt_02 |
| grunt_jump | https://freesound.org/s/808216/ | jump_grunt_03 |
| grunt_jump | https://freesound.org/s/714591/ | A_Character_Effort09 |
| grunt_hurt | https://freesound.org/s/547209/ | Voice_AdultMale_PainGrunts_09.wav |
| grunt_hurt | https://freesound.org/s/464486/ | Male Grunting In Pain |
| grunt_hurt | https://freesound.org/s/874593/ | malegrunt03 |
| grunt_hurt | https://freesound.org/s/413186/ | male_hurt9.ogg |
| death | https://freesound.org/s/577032/ | MaleDeathSound13.wav |
| land | https://freesound.org/s/422753/ | Landing_Stone_1.wav |
| land | https://freesound.org/s/584293/ | Falling Thud |
| swing | https://freesound.org/s/855844/ | Whoosh - Long Bamboo stick - OS ST 13 |
| swing | https://freesound.org/s/59988/ | SWOSH-01 44.1kHz |
| swing | https://freesound.org/s/877976/ | Swish Swipe Short |
| swing | https://freesound.org/s/422513/ | Swinging staff whoosh (strong) 04.wav |
| hit_flesh | https://freesound.org/s/779805/ | Meaty Damage Impact |
| hit_flesh | https://freesound.org/s/734836/ | squelch_3 |
| hit_flesh | https://freesound.org/s/323525/ | Bloody Blade.wav |
| pickup | https://freesound.org/s/451942/ | wood plastic metal hit maybe broom stick handle roomy.flac |
| pickup | https://freesound.org/s/354103/ | few small branches snapping, close up, high frequency,H6.wav |
| inventory | https://freesound.org/s/595827/ | Bag Rustle.wav |
| craft | https://freesound.org/s/594389/ | Knocking on wood.wav |
| craft | https://freesound.org/s/584941/ | Knock_wood |
| craft | https://freesound.org/s/539973/ | Flint Strike |
| fire_start | https://freesound.org/s/260555/ | Basic Fire Whoosh 2 |
| fire_start | https://freesound.org/s/111331/ | flameclic.wav |
| fire_start | https://freesound.org/s/244926/ | fire-whoosh.wav |

## Night sky
- NASA SVS "Deep Star Maps 2020" (public domain, credit NASA/Goddard Space Flight Center Scientific Visualization Studio, Gaia DR2): https://svs.gsfc.nasa.gov/4851 (processed by `Sky/prepare_starmap.py`).

- Poly Haven `brown_mud_02` (CC0): T_Bank_Mud_*, mud on river banks. https://polyhaven.com/a/brown_mud_02
- Poly Haven `gravel_ground_01` (CC0): T_Bank_Gravel_*, gravel bars and patches. https://polyhaven.com/a/gravel_ground_01

## Eating and drinking sounds (Freesound, CC0 1.0)
Ids 151234, 234237, 398032, 403935, 627922, 845904, 850743: https://freesound.org/s/<id>/ , cut into takes by `Audio/fetch_consume_audio.py`.
