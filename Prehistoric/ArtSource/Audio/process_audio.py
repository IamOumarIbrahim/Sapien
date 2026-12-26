#!/usr/bin/env python3
"""raw/*.mp3 -> wav/S_<name>_<i>.wav: seamless loops, trimmed one-shots, single footsteps, matched loudness.
Run: uv run --with numpy python3 process_audio.py"""
import json, subprocess, wave, pathlib
import numpy as np
from sounds import SOUNDS

HERE = pathlib.Path(__file__).parent
OUT = HERE / "wav"; OUT.mkdir(exist_ok=True)
SR = 48000
# Longest one-shot in seconds, where the default of 4 s would cut the sound short.
LONG = {"wolf_howl": 14, "thunder": 14, "eruption_boom": 10, "rockfall": 7, "lion_roar": 8, "bear_roar": 6, "hyena_call": 6,
        "tree_creak": 6, "croc_call": 6, "drown": 6, "surface_gasp": 2, "death": 4, "craft": 2.5, "fire_start": 4,
        "swing": 0.9, "hit_flesh": 0.9, "grunt_jump": 0.9, "grunt_hurt": 1.5, "pickup": 1.5, "inventory": 1.5}

def decode(path, channels, hp):
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-af", f"highpass=f={hp}", "-ac", str(channels),
                          "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True, stdin=subprocess.DEVNULL).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, channels).copy()

def envelope(x, ms=10):
    n = SR * ms // 1000
    m = np.abs(x).max(axis=1)[: len(x) // n * n].reshape(-1, n)
    return np.sqrt((m ** 2).mean(axis=1)), n

def fade(x, a, b):
    a, b = min(int(a * SR), len(x) // 2), min(int(b * SR), len(x) // 2)
    if a: x[:a] *= np.linspace(0, 1, a)[:, None]
    if b: x[-b:] *= np.linspace(1, 0, b)[:, None] ** 2
    return x

def events(x, gap=0.12):
    """(start, end) samples of the separate sounds in a recording, loudest first."""
    env, n = envelope(x)
    floor = np.percentile(env, 20)
    on = env > max(floor * 3, env.max() * 0.08)
    out, start, quiet = [], None, 0
    for i, v in enumerate(on):
        if v:
            start, quiet = (i if start is None else start), 0
        elif start is not None:
            quiet += 1
            if quiet * 0.01 >= gap:
                out.append((start * n, (i - quiet + 1) * n)); start = None
    if start is not None:
        out.append((start * n, len(on) * n))
    return sorted(out, key=lambda e: -env[e[0] // n: max(e[1] // n, e[0] // n + 1)].max())

def loop(x, seconds, cross):
    """The steadiest stretch of the recording, with its tail cross-faded into its head."""
    want = int((seconds + cross) * SR)
    if len(x) > want:
        env, n = envelope(x, 100)
        w = want // n
        starts = range(0, max(1, len(env) - w), 10)
        best = min(starts, key=lambda s: np.std(env[s:s + w]) / (np.mean(env[s:s + w]) + 1e-6))
        x = x[best * n: best * n + want]
    c = min(int(cross * SR), len(x) // 4)
    t = np.linspace(0, np.pi / 2, c)[:, None]
    head = x[:c] * np.sin(t) + x[-c:] * np.cos(t)
    return np.concatenate([head, x[c:-c]])

def level(x, rms_db=None, peak_db=-3.0):
    peak = np.abs(x).max() + 1e-9
    gain = 10 ** (peak_db / 20) / peak
    if rms_db is not None:
        gain = min(10 ** (rms_db / 20) / (np.sqrt((x ** 2).mean()) + 1e-9), 10 ** (-1 / 20) / np.percentile(np.abs(x), 99.95))
    return np.clip(x * gain, -0.97, 0.97)

def write(name, i, x):
    with wave.open(str(OUT / f"S_{name}_{i}.wav"), "wb") as f:
        f.setnchannels(x.shape[1]); f.setsampwidth(2); f.setframerate(SR)
        f.writeframes((x * 32767).astype("<i2").tobytes())

picks = json.loads((HERE / "picks.json").read_text())
for old in OUT.glob("*.wav"):
    old.unlink()
missing = []
for name, (mode, count, *_rest) in SOUNDS.items():
    files = [p for r in picks.get(name, []) if (p := HERE / "raw" / f"{name}__{r['id']}.mp3").exists()]
    if not files:
        missing.append(name); continue
    if mode in ("loop", "mono"):
        short = name.startswith(("breath", "heartbeat", "mosquito", "bees", "flies"))
        x = loop(decode(files[0], 2 if mode == "loop" else 1, 30), 12 if short else 40 if mode == "loop" else 24, 0.7 if short else 3)
        write(name, 0, level(x, -26 if mode == "loop" else -21))
        continue
    takes = []  # one list of clips per recording, so variants are spread over all of them
    for f in files:
        x = decode(f, 1, 70 if mode == "steps" else 40)
        clips = []
        if mode == "steps":
            longest = 1.1 if name == "swim_stroke" else 0.45
            for s, e in events(x, 0.25 if name == "swim_stroke" else 0.07)[2:]:  # skip the two loudest: usually knocks
                if (e - s) / SR >= 0.08:
                    s = max(0, s - int(0.01 * SR))
                    clips.append(fade(x[s: min(e + int(0.08 * SR), s + int(longest * SR))].copy(), 0.004, 0.08))
                if len(clips) == count: break
        else:
            longest = int(LONG.get(name, 4) * SR)
            for s, e in events(x, 0.6 if longest > 6 * SR else 0.2):
                if (e - s) / SR < 0.08: continue
                s = max(0, s - int(0.03 * SR))
                clips.append(fade(x[s: min(e + int(0.25 * SR), s + longest)].copy(), 0.008, min(1.5, longest / SR * 0.2)))
                if len(clips) == count: break
        takes.append(clips)
    out = [c for k in range(count) for t in takes if k < len(t) for c in [t[k]]][:count]
    if not out:
        missing.append(name); continue
    for i, clip in enumerate(out):
        write(name, i, level(clip, peak_db=-6.0 if mode == "steps" else -3.0))
print("wrote", len(list(OUT.glob('*.wav'))), "files; missing:", missing)

# eating and drinking cues are cut by their own script (this one empties wav/ first)
import runpy
runpy.run_path(str(HERE / "fetch_consume_audio.py"), run_name="__main__")

# survival cues (breaths, thunder, drinking, landings) replace the takes cut above
runpy.run_path(str(HERE / "build_survival_audio.py"), run_name="__main__")
