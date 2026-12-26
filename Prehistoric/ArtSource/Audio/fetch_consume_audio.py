#!/usr/bin/env python3
"""Downloads and slices the CC0 Freesound takes for eating and drinking into wav/S_<cue>_<i>.wav."""
import pathlib, subprocess, sys, time, numpy as np, wave
import fetch_audio as F
HERE = pathlib.Path(__file__).parent
# cue: (length s, takes, [(freesound id, search query)], peak)
CUES = {"eat_tear": (0.7, 3, [("234237", "meat rip"), ("30931", "flesh tear")], .7),
        "eat_chew": (0.45, 4, [("234237", "meat rip")], .45),
        "swallow": (0.6, 2, [("151234", "swallow gulp throat"), ("403935", "swallow gulp throat")], .5),
        "water_scoop": (0.9, 3, [("398032", "hand water splash small"), ("845904", "hand water splash small")], .6),
        "drink_sip": (1.0, 3, [("555626", "drinking water"), ("627922", "slurp water drinking")], .55),
        "water_drip": (0.8, 3, [("850743", "dripping water"), ("257349", "water drops")], .4)}
SR = 48000

def load(sid, query):
    path = HERE / "raw" / f"consume__{sid}.mp3"
    if not path.exists():
        hit = [r for r in F.search(query) if r["id"] == sid]
        if not hit:
            print("NOT FOUND", sid); return None
        path.write_bytes(F.get(hit[0]["url"])); time.sleep(3)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()

for cue, (length, takes, sources, peak) in CUES.items():
    clips = []
    for sid, q in sources:
        a = load(sid, q)
        if a is None: continue
        n, hop = int(length * SR), SR // 100
        env = np.array([np.sqrt(np.mean(a[i:i + hop] ** 2)) for i in range(0, max(len(a) - hop, 1), hop)])
        used = []
        # loudest non-overlapping onsets first
        for k in np.argsort(env)[::-1]:
            start = max(0, k * hop - SR // 20)
            while start > 0 and env[start // hop] > 0.15 * env[k] and k * hop - start < n // 3: start -= hop
            if all(abs(start - u) > n for u in used):
                used.append(start); c = a[start:start + n].copy()
                if cue == "eat_chew" and len(used) <= 3: continue   # the loudest are the tears
                clips.append(c)
            if len(clips) >= takes: break
        if len(clips) >= takes: break
    for i, c in enumerate(clips[:takes]):
        fade_in, fade_out = min(len(c), SR // 200), min(len(c), SR // 8)
        c[:fade_in] *= np.linspace(0, 1, fade_in); c[-fade_out:] *= np.linspace(1, 0, fade_out)
        c *= peak / max(np.abs(c).max(), 1e-4)
        with wave.open(str(HERE / "wav" / f"S_{cue}_{i}.wav"), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((c * 32767).astype(np.int16).tobytes())
    print(cue, len(clips[:takes]), "takes")
