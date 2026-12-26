#!/usr/bin/env python3
"""CC0 Freesound sources for the survival pass, saved as raw/surv_<key>__<id>.mp3."""
import time
import fetch_audio as F

SOURCES = {  # key: (search query, ids)
    "sip": ("sip water mouth", ["406691", "627922"]),
    "swallow": ("gulp water swallow", ["368711", "320139"]),
    "scoop": ("scooping water hands", ["454292"]),
    "chatter": ("teeth chattering", ["706219", "641217"]),
    "calm": ("male breathing calm", ["336532", "683653"]),
    "pant": ("male panting", ["566400", "366077"]),
    "crack": ("thunder crack close lightning", ["840628", "721072", "534023"]),
    "roll": ("thunder rolling long rumble", ["577315"]),
}

if __name__ == "__main__":
    for key, (query, ids) in SOURCES.items():
        found = F.search(query)
        for r in found:
            if r["id"] in ids:
                path = F.RAW / f"surv_{key}__{r['id']}.mp3"
                if not path.exists():
                    path.write_bytes(F.get(r["url"]))
                    time.sleep(2)
                print(key, r["id"], r["title"][:70], r["dur"])
        time.sleep(2)
