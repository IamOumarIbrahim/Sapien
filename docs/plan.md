# Release Plan: Sapien

## Goal

Turn the current Unreal Engine prototype into a polished, complete first-person prehistoric survival thriller. Work in small pushes. Each push adds exactly three items and ends with a playable Linux build. Keep the existing $0, Linux-first and six-month learning-project limits. A premium-quality release means a coherent, stable and well-presented game, not the content volume of a large studio production.

## What exists now

This assessment is based on the tracked project files and docs in this repository, not a verified editor or packaged-build playthrough.

- The design describes a solo survival story: survive alone, find and earn acceptance at a camp, then defend it from a night threat. The scope docs also propose many additional systems, creatures, biomes and an infinite world.
- Unreal C++ source includes a first-person character with movement, survival values, interaction, attacks and inventory controls; pickup, campfire, crafting-table and entity actors; a world clock; biome/world code; and horror and shooter template code. Source presence does not confirm that every feature is configured, reachable or complete in game.
- Tracked assets include realistic biome props and terrain source work, sky assets, weapons, animal assets and mannequin/template content. The weapon meshes are imported. `SapienEntityTypes.h` has 28 entity definitions, but 13 have no mesh mapping and use colored-sphere fallback according to `docs/misssing.md`.
- `Prehistoric/Content/Maps` has only a README. The content tree has no tracked `.umap` level. The project file exists at `Prehistoric/Sapien.uproject`.
- The docs describe far more than the current evidenced playable slice. The version roadmap starts with movement and pickups, then gathering, spear, boar, survival, forest, night and camp. Current implementation notes and recent commits point to some prototype systems already being present, but there is no evidence here of a complete packaged, player-ready loop.
- There is a mismatch between the overview’s 10-hour infinite-world goal and the stated six-month, no-budget learning project. Resolve this by proving one short, replayable vertical slice first, then expand only if the slice is fun and stable.

## Biggest gaps

1. **A reliable playable path:** no tracked game map or demonstrated packaged build; setup, start, objective and ending need to work from a clean launch.
2. **A finished core loop:** gathering, crafting, food, fire, hunting, night pressure and camp defense need to connect into an understandable short experience.
3. **Player feedback and presentation:** animation, sound, readable UI, onboarding, story delivery and interaction feedback need a consistent quality bar.
4. **Production readiness:** saves, settings, accessibility, performance budgets, asset licensing/credits, Linux packaging and regression checks need explicit release gates.
5. **Scope discipline:** the large future systems list is not a first-release checklist. Seasons, disasters, social simulation, many species, water hazards and infinite terrain should wait until the vertical slice is proven.

## Push plan

A push is one small commit-sized increment. Keep all three items focused enough to implement and review together. Each push should leave the project compiling and the relevant path manually playable. Where a push is too large, split it into more pushes with three smaller items each.

### Push 1: Establish the game path

1. Create one authored test level in `Content/Maps` with a clear spawn and a small playable route.
2. Set the project’s default game mode, pawn and map so a clean launch enters that level.
3. Add a minimal start screen with New Game, Continue disabled until saves exist, and Quit.

**Done when:** the Linux development build launches directly into the level and the player can move, look and restart.

### Push 2: Make interaction legible

1. Add a centered interaction prompt with target name and action.
2. Add pickup feedback for item name and quantity.
3. Add a compact HUD for health, stamina, hunger and current hotbar slot, using existing values where available.

**Done when:** a first-time player can identify and collect a nearby item without a debug panel.

### Push 3: Prove gathering and inventory

1. Place three resources in the level: stick, stone and plant fibre.
2. Make the inventory show item names, counts and capacity clearly.
3. Add a readable full-inventory message and a way to discard one selected item.

**Done when:** the player can collect, inspect, manage and recover from a full inventory.

### Push 4: Complete the first craft

1. Add a wooden spear recipe using gathered resources.
2. Show recipe requirements and missing materials in the crafting UI.
3. Add craft success feedback and put the result into inventory or the hotbar.

**Done when:** the player can gather the recipe, craft once and equip the spear without developer help.

### Push 5: Make the spear satisfying

1. Add a reliable close-range hit window and clear hit/miss feedback.
2. Add a simple attack animation and recovery timing.
3. Add one target dummy with health and a clear defeat state.

**Done when:** repeated attacks feel consistent and do not consume resources or damage targets on a miss.

### Push 6: Add the first hunt

1. Add one boar with idle, wander, flee and charge behavior.
2. Add readable detection cues through movement, sound and distance.
3. Add a simple harvest interaction that yields a small set of food and materials.

**Done when:** a new player can find, hunt and harvest the boar in a short test session.

### Push 7: Close the food loop

1. Add raw meat and a cooking interaction at the campfire.
2. Make fire state and cooking progress visible and interruptible.
3. Let cooked food restore hunger with a clear result message.

**Done when:** the player can hunt, cook and eat, and can tell why uncooked or burnt food differs.

### Push 8: Add a small survival pressure

1. Add drinking water and one simple water source.
2. Add hunger and thirst warnings before their effects become severe.
3. Add one low-cost consequence for neglect, with recovery through food or water.

**Done when:** survival values create a clear choice without overwhelming the player with meters.

### Push 9: Build one atmospheric forest

1. Author one compact forest route using existing terrain and environment assets.
2. Add a controlled day-to-night transition and readable visibility settings.
3. Add layered forest ambience and localized fire audio.

**Done when:** the route is navigable in both lighting states and runs within the agreed minimum hardware budget.

### Push 10: Deliver the night threat

1. Add one night creature with a small, testable stalk/approach/attack/retreat state flow.
2. Make light and player preparation affect its approach in a predictable way.
3. Add one defendable shelter or camp boundary with a clear survive-until-dawn objective.

**Done when:** the player understands the threat, can prepare, and can win or lose fairly.

### Push 11: Teach and frame the slice

1. Add a short playable opening that establishes the character and immediate goal.
2. Add contextual prompts for gathering, crafting, cooking and defense.
3. Add a clear ending and restart path for the slice.

**Done when:** a first-time player can complete the slice without reading design docs or developer notes.

### Push 12: Save and settings

1. Save and restore player location, inventory, survival state and world time.
2. Add graphics, audio and input settings with safe defaults.
3. Add keyboard/mouse rebinding and a controller path with matching prompts.

**Done when:** restarting the game restores a valid state and settings survive a restart.

### Push 13: Accessibility and usability

1. Add subtitles and captions for important dialogue and gameplay sounds.
2. Add text size, contrast and camera motion options.
3. Add difficulty controls for survival drain and threat pressure.

**Done when:** settings are usable in-game and accessibility options do not break the core encounter.

### Push 14: Content and art pass

1. Replace prototype placeholder meshes on the slice’s critical path with a consistent player, creature and interactable set.
2. Add tailored animations and impact, footstep and interaction effects.
3. Audit every shipped asset’s source and license, then prepare a credits screen.

**Done when:** the full slice reads as one intentional game and shipped asset credits are complete.

### Push 15: Performance and stability

1. Profile the full slice on the target Linux hardware and set frame-time and memory budgets.
2. Add scalable graphics options and fix the largest measured bottlenecks.
3. Fix crashes, blockers and repeatable progression bugs found in a clean playthrough.

**Done when:** the packaged build meets the agreed target on the target machine through a full slice playthrough.

### Push 16: Release candidate

1. Package a clean Linux build with version information and a tested install/launch path.
2. Run first-time-player playtests and fix the highest-impact confusion or difficulty issues.
3. Prepare store/build notes, known-issues list and final save compatibility check.

**Done when:** a tester can install, launch, finish, save and relaunch the game without developer intervention.

## Release gate

Call the first release ready only when the complete slice works from a clean Linux install, saves restore correctly, the player can finish without external instructions, accessibility and settings are reachable, no known blocker remains, and the build meets its measured performance target. Keep the first release small and polished. Move seasons, large-scale world expansion, social simulation, broad animal rosters and extra survival subsystems to a later plan unless they directly improve the proven slice.

## Current references

- Project docs: [`overview.md`](overview.md), [`systems.md`](systems.md), [`progression.md`](progression.md), [`roadmap.md`](roadmap.md), [`ideas.md`](ideas.md), [`monolith.md`](monolith.md), [`misssing.md`](misssing.md).
- Unreal Engine 5.7 is available today; treat an engine upgrade as a separate compatibility decision and validate project plugins and Linux packaging before moving versions. [Epic Games: Unreal Engine 5.7 is now available](https://www.unrealengine.com/news/unreal-engine-5-7-is-now-available)
- Controller support and readable controls matter if targeting handheld PC compatibility. [Steamworks compatibility review](https://partner.steamgames.com/doc/steamhardware/compat)
- Plan accessibility with player testing and a range of options, rather than as a final polish task. [IGDA Game Accessibility SIG: How](https://igda-gasig.org/how/)

