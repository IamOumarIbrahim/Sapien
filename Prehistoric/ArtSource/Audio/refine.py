#!/usr/bin/env python3
"""Second pass: replaces picks whose titles show they are wrong, with better queries."""
import json, re, time
from fetch_audio import search, PICKS
from sounds import SOUNDS

# Titles that betray a wrong or modern recording.
REJECT = re.compile(r"alien|dragon|dinosaur|creature|robot|duck|drumstick|cyclist|sneaker|boot|shoe|rigging|cats|"
                    r"with far away dog|heavy breath|synth|game|cartoon|monster|zombie|imitat|human.?made|toy|vocali[sz]|my voice", re.I)
EXTRA = {"wolf_growl": "dog|bark", "lion_call": "warthog|swine", "tiger_growl": "fantasy", "waterfall": "reservoir",
         "bed_rain": "chirp|bird", "crow": "dog"}
QUERIES = {
 "bed_wind_soft": ["wind grass", "gentle breeze nature", "wind field"],
 "bed_wind_trees": ["wind trees", "forest wind leaves", "leaves rustling wind"],
 "bed_rain": ["rain on leaves", "steady rain nature"],
 "waterfall": ["waterfall", "small waterfall nature"],
 "eruption": ["lava rumble", "deep rumble", "volcano"],
 "rockfall": ["rock fall", "rocks tumbling", "stones falling"],
 "deer_alarm": ["roe deer bark", "deer barking", "stag roar"],
 "wings": ["wings flapping", "bird take off"],
 "hare_squeal": ["rabbit distress", "rabbit squeal", "animal squeal"],
 "croc_call": ["alligator", "crocodile"],
 "crab_click": ["crab", "small clicks shell", "claws tapping"],
 "splash": ["water splash", "jump into water"],
 "surface_gasp": ["gasp male", "gasping breath", "inhale gasp"],
 "drown": ["drowning", "gurgle water"],
 "bubbles": ["underwater bubbles", "bubbles"],
 "breath_tired": ["tired breathing male", "breathing male", "exhausted breathing"],
 "shiver": ["shivering cold", "teeth chattering", "cold breathing"],
 "grunt_jump": ["male grunt effort", "male jump grunt", "effort voice male"],
 "land": ["landing thud", "body fall ground", "jump landing dirt"],
 "swing": ["whoosh stick", "swoosh swing", "whoosh"],
 "hit_flesh": ["flesh impact", "meat hit", "body hit punch"],
 "inventory": ["leather rustle", "bag rustle", "leather pouch"],
 "craft": ["wood knock", "carving wood", "sticks hitting"],
 "fire_start": ["fire ignite", "fire starting", "match fire whoosh"],
 "pickup": ["picking up sticks", "wood stick handling", "twigs handling"],
 "bear_call": ["bear grunt", "brown bear"],
 "bear_roar": ["bear roar angry", "bear"],
 "wolf_growl": ["wolf growl", "wolf snarl", "animal growl"],
 "lion_call": ["lion grunting", "lion"],
 "tiger_growl": ["tiger", "big cat growl"],
 "hyena_call": ["hyena"],
 "goose_call": ["goose honk", "geese"],
 "crow": ["crow caw"],
 "owl": ["tawny owl", "owl hoot"],
 "gull": ["seagull call", "gulls"],
 "lion_roar": ["lion roar"],
 "grunt_hurt": ["male pain grunt"],
 "step_grass": ["barefoot grass", "footsteps grass"],
 "step_leaves": ["footsteps leaves", "barefoot leaves"],
 "step_dirt": ["barefoot dirt", "footsteps dirt", "footsteps soil"],
 "step_rock": ["barefoot stone", "footsteps rock"],
 "step_sand": ["barefoot sand", "footsteps sand"],
 "step_snow": ["footsteps snow", "walking snow crunch"],
}
# Some words only betray footsteps; the sound may be fine elsewhere.
KEEP_BOOTS = {"step_snow"}

picks = json.loads(PICKS.read_text())

def bad(name, title):
    hit = REJECT.search(title)
    if hit and not (name in KEEP_BOOTS and hit.group(0).lower() in ("boot", "shoe")):
        return True
    return bool(name in EXTRA and re.search(EXTRA[name], title, re.I))

for name, (mode, n, query, lo, hi) in SOUNDS.items():
    want = 1 if mode in ("loop", "mono") else 3 if mode == "steps" else n
    good, seen = [], set()
    for r in picks.get(name, []):
        key = r["title"].lower()
        if not bad(name, r["title"]) and key not in seen:
            good.append(r); seen.add(key)
    if name == "waterfall":
        good = []
    for q in QUERIES.get(name, []):
        if len(good) >= want:
            break
        for r in search(q):
            key = r["title"].lower()
            if len(good) < want and lo * 0.6 <= r["dur"] <= hi and key not in seen and not bad(name, r["title"]):
                good.append(r); seen.add(key)
        time.sleep(3)
    picks[name] = good
    PICKS.write_text(json.dumps(picks, indent=1))
    if name in QUERIES:
        print(name, "|", " ; ".join(r["title"][:40] for r in good) or "NOTHING", flush=True)
