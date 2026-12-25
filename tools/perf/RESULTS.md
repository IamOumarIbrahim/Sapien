# Performance pass (2026-12-25)

RTX 4060, 1600x900 window, `UnrealEditor -game`, VSync off. Morning, clear weather.

| View | Before FPS | After FPS | After 1% low |
|---|---|---|---|
| spawn_east | 1.7 | 113 | 88 |
| spawn_west | 1.6 | 121 | 86 |
| temperate_forest | 1.5 | 122 | 71 |
| highland | 2.2 | 131 | 102 |
| coastal | 6.0 | 125 | 98 |
| walk_route | 1.1 | 108 | 69 |
| overview | 1.3 | 127 | 98 |
| spawn_night | not run | 137 | 110 |

"Before" measured 8 s per view. "After" measured 10 s in total (1.25 s per view).

## What changed
- Fir (380k triangles) and island tree (750k triangles) now use Nanite with Preserve Area. So do the four traces.
- Sun and moon shadows turn in 0.25 degree steps, so shadow pages stay cached. A dark light casts no shadow.
- Terrain is 48 chunks instead of 6, so off-screen ground is culled.
- Render Distance (Low, Medium, High, Epic) in the title and pause menus culls scattered props.

The changes were measured together, not one by one.

## Run it
    tools/perf/build.sh
    tools/perf/bench.sh mylabel -BenchSeconds=10          # all views
    tools/perf/bench.sh mylabel -BenchViews=3 -RenderDistance=0

Results go to `Prehistoric/Saved/Benchmark/<label>/`.
