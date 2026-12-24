# Handoff: Sapien World Clock + Debug Panel

## Goal
Make the Slate debug panel (`SWorldDebugPanel`) actually change the real game's
world state (season / moon / weather / day-night) when the user clicks its
buttons.

## Design (adopted from Sonnet via CalixPI)
- Clock is a plain C++ `FSapienClock` struct (global, not a UE class) in
  `World/SapienClock.{h,cpp}`. Values match `data/world.json`:
  - Day = 15 min, Season = 1 hour, MoonCycle = 29.5 game days.
  - Temps/visibility/day-night/moon sky-light/tide from the json switches.
- `USapienClockSubsystem` (`World/SapienClockSubsystem.h`) is a
  `UTickableWorldSubsystem` that owns the clock and advances it each tick.
  Unreal auto-creates it; the panel binds to it via `GetGameInstance()->GetSubsystem`.
- `SWorldDebugPanel` (`World/SWorldDebugPanel.{h,cpp}`) is a Slate
  `SCompoundWidget` (`AddViewportWidgetForPlayer`, `IsFocusable(false)`,
  `SelfHitTestInvisible`, empty space passes clicks through, removed in
  `EndPlay`). Buttons use `OnClicked_Lambda` +
  `StaticEnum<TEnum>()->GetDisplayValueAsText()`.
- `ASapienPlayerController` toggles the panel with the Insert key and binds it
  to the real subsystem clock (not a standalone instance).
- Old buggy files deleted: `World.{h,cpp}`, `WorldDebugPanel.{h,cpp}`,
  `SapienPlayerState.{h,cpp}`.

## Biome/creature data (NEW, added later)
- Data is encoded as build-time C++ (no JSON loading, json files will be
  deleted). Files: `World/SapienBiomeTypes.h`, `World/SapienBiomeData.{h,cpp}`,
  `Tests/SapienBiomeDataTest.cpp`.
- 3 biomes (coastal, highland, inland), 28 unique creatures.
- `FSapienEntity` (Name/Role/Health/Biomes[]) + `FSapienBiome` (Name/Entities[]).
- Roles = `ESapienRole` enum. Health 0 = "no value".
- Build.cs: removed Json/JsonUtilities (nothing else used).

## Bugs fixed vs. the first (PlayerState) attempt
- Moon phase was driven by the 15-min day/night cycle, not the moon cycle.
- Time was clamped (stuck at night after 15 min) instead of wrapped.
- Day started at 00:00 instead of 06:00; visibility was weather+day additive
  instead of worse-of; clear now does not block direct sun.
- `FWorld` was a local class in World.cpp (invisible elsewhere) + `GENERATED_BODY()`
  on a plain struct + `World.h` clashed with `Engine/World.h`.

## Build status
- UE engine at `/home/oumar/UnrealEngine/Engine`.
- Build command:
  `/home/oumar/UnrealEngine/Engine/Binaries/Linux/UnrealEditor-Cmd -project=/home/oumar/Sapien/Prehistoric -command=Build -module=Sapien -batchmode -disablebenchmarks`
- Log at `/tmp/sapien_build.log` (buffered; flushes at checkpoints).
- A build is currently running. Monitor the log for "Build failed"/"Build
  succeeded" and any `error C` lines for the Sapien module. Generated headers
  land in `Build/GeneratedHeaders/Source/Sapien/`.
- NOTE: `data/` was moved from `/home/oumar/Sapien/data/` into the project root
  `/home/oumar/Sapien/Prehistoric/data/` so `FPaths::ProjectDir()/data/...`
  and Build.cs RuntimeDependencies resolve.

## Definition of done
- `UnrealEditor-Cmd ... -command=Build -module=Sapien` completes with no errors
  for the Sapien module.
- Test (manual): run the game, open the debug panel, click weather/moon/clock
  buttons and confirm the readouts and world state change.
