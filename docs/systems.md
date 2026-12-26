# Systems

Components of each system. Add new ones under the system they belong to.

**Status** (from reading the source, not from playtesting): [x] in code, [~] partly in code, [ ] not found.
**(vX.Y)** is the roadmap version. **(unscheduled)** means the roadmap does not name it yet.

## World

### Season change (v1.6): multiple seasons, 1 hour each
- [x] World clock and season calculation (`World/SapienClock`, `SapienClockSubsystem`)
- [~] Seasonal effects: weather choice, body temperature, autumn visuals
- [ ] Seasonal food supply, plant growth, animal hibernation

### Day/night cycle (v0.7): 15 minutes per full cycle
- [x] Time of day and game hour
- [x] Sun, sky and stars (`SapienCelestialSky`)
- [~] Night effects: visibility, cold, animal activity
- [ ] Torch

### Moon cycle (unscheduled): full cycle over 4 game days
- [x] Phase calculation: new, waxing, full, waning
- [x] Moonlight strength
- [~] Tide level (value exists in the clock)

### Weather (unscheduled): rain, snow, sunny, cloudy, foggy
- [x] Weather selection by season, hour and region (`SapienWeatherFX`)
- [x] Visuals: rain, snow, clouds, fog, lightning, wet and snowy ground
- [x] Weather and ambient audio (`SapienAudioSubsystem`)
- [~] Gameplay effects: body temperature, snow slowing, sunburn risk, hearing range

### Natural disasters (unscheduled): eruptions, earthquakes, floods, droughts
- [x] Warning signs before the event (omens)
- [x] Visuals and sound: eruption, earthquake shake, flood and drought water levels, sandstorm, snowstorm
- [~] Damage and lasting effects on player, camp and resources

### Events (unscheduled): solar and lunar eclipse
- [~] Event types in the clock
- [ ] Gameplay and camp reactions

## Survival

### Hunger and drinking (v0.5, v1.1)
- [x] Food and thirst bars, drain by activity
- [x] Drink from fresh water; sea water refused
- [x] Damage when empty
- [x] HUD bars
- [ ] Dirty water and boiling

### Food: eating and food poisoning (v0.5, v1.1)
- [x] Eat from a carcass or berries, with first-person animation (`SapienConsumeComponent`)
- [~] Gut health (raw meat lowers it)
- [ ] Cooking, spoilage, food poisoning illness

### Healing: herbs, medicine and side effects (v1.1)
- [~] Slow recovery when fed, watered and resting
- [ ] Herb items, medicine recipes, treatments, side effects

### Injury: fall damage and animal attacks (v1.1)
- [x] Animal attack damage
- [ ] Fall damage
- [ ] Wound types (bleeding, broken bone) and lasting consequences
- [~] Death and recovery (placeholder: wake at camp)

### Hygiene: personal and camp cleaning (v1.1)
- [x] Hygiene bar; swimming cleans; low hygiene harms gut and sanity
- [ ] Washing items and actions
- [ ] Camp dirt level and cleaning

### Disposal: guts, waste and rot (v1.1)
- [ ] Waste items, rot timer, waste pits
- [ ] Scavengers and pests drawn to waste

### Clothing (v1.2)
- [ ] Equipment slots, warmth and protection values, wear and repair

### Tribal raids (unscheduled)
- [ ] Raid trigger, raider behaviour, camp defence, losses

## Gathering and production

### Gathering: food and materials (v0.2)
- [x] Pickup actor and interaction
- [x] Inventory: 25 slots, hotbar, encumbrance
- [ ] Item definitions (data instead of item name strings)
- [ ] Resource sources and regrowth

### Cutting and chopping (v1.2)
- [ ] Axe use, tree and log states, wood yields

### Animal processing: cleaning, butchering, hide making (v0.5, v1.2)
- [~] Carcass with limited meals
- [ ] Butchering with a knife, yields, hide drying and tanning

### Fishing (v1.5): food, materials, injury risk
- [ ] Hook and line, harpoon, net, trap; catch logic; spine injury

### Farming (v1.6)
- [ ] Seeds, plots, growth by season, harvest

### Brewing (v1.6)
- [ ] Ingredients, vessel, fermentation timer, effects

## Crafting

### Crafting and craftsmanship: tools, materials, quality (v0.3, v1.2)
- [~] Hand crafting (campfire, flint spear)
- [~] Crafting table actor
- [~] Campfire: warmth and recovery
- [ ] Recipe data, material quality, durability

### Weapons: spears, bows and arrows (v0.3, v1.3)
- [~] Flint spear: held mesh, light and heavy stab
- [x] Throwing sticks and flint
- [ ] Spear throw
- [~] Bow and arrows (meshes only, no shooting)

### Cloth making, simplified (v1.2)
- [ ] Fibre, thread, loom, cloth

### Camp improvement: defences against night stalkers (v0.9, v1.3)
- [~] Camp layout: shelters, racks, seats, fence (`SapienCamp`)
- [ ] Player building, traps, alarms, defence strength

## Combat and hunting

### Land combat: beasts and night stalkers (v0.4, v0.8)
- [x] Melee hit detection, damage, stamina cost
- [x] Creature states: idle, wander, graze, drink, rest, flee, chase, attack, dead (`SapienEntityActor`)
- [x] Wildlife spawning by habitat (`SapienWildlife`)
- [ ] Night stalker: stalking, fear of fire, learning

### Sea and shore hazards: stingrays, bull sharks, catfish (v1.5)
- [x] Swimming and underwater view
- [~] Species spawned in water habitats
- [ ] Hidden stingray sting, catfish spines, shark hunting the player

### Stealth (v1.3)
- [x] Crouch lowers detection
- [x] Double damage on an unaware target
- [ ] Scent, noise and light detection

### Group hunting with the camp (v1.4, v1.8)
- [ ] Companion AI, orders, shared kills

### Night hunting (v1.3)
- [~] Animals keep a daily activity rhythm
- [ ] Tracks and night-only prey

### Night attacks while the camp sleeps (v1.3)
- [ ] Sleep, watch, alarm, attack director

## Social

### Acceptance: deeds and tasks to join the camp (v1.4)
- [~] Guided opening up to finding the camp (`Tutorial/SapienTutorial`)
- [~] Tribe members (idle only)
- [ ] Task list and acceptance score

### Trust and betrayal (v1.4)
- [ ] Trust value per person, events that change it

### Relationships and group dynamics (v1.4)
- [ ] Person profiles, ties, moods, gatherings

### Gossip (v1.4)
- [ ] Witnessed events that spread between people

### Favours and lending (v1.4)
- [ ] Debt ledger, item loans, tally stick

### Punishment: solo night hunts (v1.4)
- [ ] Trigger rules, assigned hunt, return outcome

## Animals

### Dog: befriending and petting (v0.10)
- [~] Companion behaviour (uses a scaled wolf rig)
- [ ] Befriending, petting, growl warnings

### Crow (v1.3)
- [~] Entity definition and stats
- [ ] Gathers at carcasses and waste, warns of death

## Shared (needed by the systems above)
- [x] Menu and display settings (`UI/`)
- [x] Opening cutscene (`Cinematics/`)
- [~] Difficulty multiplier
- [ ] Save and load (v1.0)
