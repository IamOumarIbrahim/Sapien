#!/usr/bin/env python3
"""Breaths, drinking, thunder, landings and tension cues: cuts and layers into wav/S_<cue>_<i>.wav.
Run after fetch_survival_audio.py: uv run --with numpy python3 build_survival_audio.py"""
import pathlib, subprocess, wave
import numpy as np

HERE = pathlib.Path(__file__).parent
OUT = HERE / "wav"; OUT.mkdir(exist_ok=True)
SR = 48000
rng = np.random.default_rng(7)

def load(pattern, filters="highpass=f=40", ch=1):
    path = sorted((HERE / "raw").glob(pattern))[0]
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-af", filters, "-ac", str(ch), "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, ch).copy()

def filt(x, filters):
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-", "-af", filters,
                          "-f", "f32le", "-ar", str(SR), "-"], input=x.astype(np.float32).tobytes(), capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 1).copy()

def fade(x, a=0.008, b=0.08):
    a, b = min(int(a * SR), len(x) // 2), min(int(b * SR), len(x) // 2)
    x = x.copy()
    x[:a] *= np.linspace(0, 1, a)[:, None]; x[len(x) - b:] *= np.linspace(1, 0, b)[:, None] ** 2
    return x

def write(name, i, x, peak_db=-3.0):
    x = x * 10 ** (peak_db / 20) / (np.abs(x).max() + 1e-9)
    with wave.open(str(OUT / f"S_{name}_{i}.wav"), "wb") as f:
        f.setnchannels(x.shape[1]); f.setsampwidth(2); f.setframerate(SR); f.writeframes((x * 32767).astype("<i2").tobytes())

def segments(x, count, shortest, longest, floor=0.12, gap=0.12):
    """The loudest separate sounds, each starting right at its onset so it stays in step with the animation."""
    hop = SR // 100
    env = np.array([np.sqrt((x[i:i + hop] ** 2).mean()) for i in range(0, len(x) - hop, hop)])
    on = env > env.max() * floor
    found, start, quiet = [], None, 0
    for i, v in enumerate(list(on) + [False] * int(gap * 100 + 2)):
        if v:
            start, quiet = (i if start is None else start), 0
        elif start is not None:
            quiet += 1
            if quiet >= gap * 100:
                found.append((start, i - quiet + 1)); start = None
    good = [(s, e) for s, e in found if (e - s) / 100 >= shortest]
    good.sort(key=lambda p: -env[p[0]:p[1]].max())
    out = [fade(x[max(0, s - 1) * hop: min((e + 5) * hop, (s + int(longest * 100)) * hop)], 0.008, 0.12) for s, e in good[:count]]
    while len(out) < count:  # a steady recording: cut evenly spaced stretches instead
        n = int(min(longest, 1.4) * SR)
        at = int((len(x) - n) * (len(out) + 0.5) / count)
        out.append(fade(x[at: at + n], 0.15, 0.3))
    return out

def noise(seconds, lo, hi):
    return filt(rng.standard_normal((int(seconds * SR), 1)) * 0.3, f"highpass=f={lo},lowpass=f={hi},lowpass=f={hi}")

def decay(x, rate, attack=0.002):
    t = np.arange(len(x))[:, None] / SR
    return x / (np.abs(x).max() + 1e-9) * np.exp(-t * rate) * np.minimum(1, t / attack)

def tone(hz, seconds):
    return np.sin(2 * np.pi * hz * np.arange(int(seconds * SR)) / SR)[:, None]

def mix(seconds, *layers):
    out = np.zeros((int(seconds * SR), 1))
    for at, gain, x in layers:
        a = int(at * SR); n = min(len(x), len(out) - a)
        if n > 0: out[a:a + n] += x[:n] * gain / (np.abs(x).max() + 1e-9)
    return out

def build():
    # breaths: single breaths, so the game can vary pace, pitch and gain and nothing loops
    def breaths(name, src, filters, count=4, longest=1.6, peak=-4.0, tremble=0.0):
        for i, c in enumerate(segments(load(src, filters), count, 0.3, longest)):
            if tremble:
                c = c * (1 - tremble * (0.5 + 0.5 * tone(9 + i, len(c) / SR)[:len(c)]))
            write(name, i, c, peak)
    breaths("breath_calm", "surv_calm__336532.mp3", "highpass=f=90", peak=-8)
    breaths("breath_jog", "surv_pant__366077.mp3", "highpass=f=90", longest=1.3)
    breaths("breath_hard", "surv_pant__566400.mp3", "highpass=f=80", longest=1.1, peak=-2)
    breaths("breath_tired", "breath_tired__*.mp3", "highpass=f=80", longest=2.0)
    breaths("breath_pant", "surv_pant__566400.mp3", "highpass=f=200,atempo=1.15", longest=0.8)
    breaths("breath_hurt", "surv_calm__683653.mp3", "highpass=f=80", longest=1.8)
    breaths("breath_cold", "surv_calm__683653.mp3", "highpass=f=250", longest=1.6, tremble=0.7)
    breaths("breath_thin", "surv_pant__366077.mp3", "highpass=f=450,atempo=0.9", longest=1.5)
    breaths("breath_hold", "surv_calm__336532.mp3", "highpass=f=150,lowpass=f=2200", count=3, longest=0.9, peak=-12)
    for i, c in enumerate(segments(load("surv_chatter__706219.mp3", "highpass=f=200"), 2, 0.5, 1.5) +
                          segments(load("surv_chatter__641217.mp3", "highpass=f=200"), 2, 0.5, 1.5)):
        write("chatter", i, c, -5)
    # drinking: hands into water, a wet sip, one full swallow
    for i, c in enumerate(segments(load("surv_scoop__*.mp3", "highpass=f=90"), 3, 0.25, 0.9)):
        write("water_scoop", i, c, -4)
    for i, c in enumerate(segments(load("surv_sip__406691.mp3", "highpass=f=150"), 2, 0.2, 0.7, gap=0.08) +
                          segments(load("surv_sip__627922.mp3", "highpass=f=150"), 1, 0.2, 0.7, gap=0.08)):
        write("drink_sip", i, c, -3)
    for i, src in enumerate(["surv_swallow__368711.mp3", "surv_swallow__320139.mp3"]):
        write("swallow", i, segments(load(src, "highpass=f=60,bass=g=4"), 1, 0.08, 0.55, floor=0.25)[0], -4)

    # thunder: a tearing crack, then the roll pitched down over a sub-bass swell
    cracks = [load(f"surv_crack__{i}.mp3", "highpass=f=30") for i in ("840628", "534023", "721072")]
    roll = load("surv_roll__577315.mp3", "highpass=f=25,asetrate=48000*0.8,aresample=48000,bass=g=8:f=80")
    def onset(x):
        a = np.abs(x[:, 0]); return max(0, int(np.argmax(a > 0.45 * a.max())) - SR // 100)
    for i in range(5):
        c = cracks[i % 3]; c = c[onset(c):][: 7 * SR]
        snap = decay(noise(0.5, 900 + 250 * i, 11000), 14)
        sub = noise(8, 22, 75)
        t = np.arange(len(sub))[:, None] / SR
        sub = sub * np.minimum(1, t / 0.25) * np.exp(-t * 0.45) * (0.7 + 0.3 * np.sin(2 * np.pi * (0.8 + 0.2 * i) * t))
        at = int(rng.uniform(0, 8) * SR)
        x = mix(10, (0, 0.75, snap), (0.02, 1.0, fade(c, 0.001, 2.0)), (0.25 + 0.05 * i, 0.75, fade(roll[at: at + 9 * SR], 0.4, 3.0)), (0.1, 0.8, sub))
        write("thunder", i, fade(np.tanh(x * 1.4), 0.001, 2.5), -1)
    for i in range(3):
        at = (3 + 8 * i) * SR
        write("thunder_far", i, fade(filt(roll[at: at + 11 * SR], "lowpass=f=700,bass=g=6"), 0.8, 4.0), -4)

    for i in range(3):
        thud = decay(tone(52 + 6 * i, 0.5), 11)
        write("land_hard", i, mix(0.7, (0, 1.0, thud), (0, 0.8, decay(noise(0.3, 60, 1400), 22)), (0.012, 0.5, decay(noise(0.05, 1500, 6000), 90))), -2)
        write("land_soft", i, mix(0.8, (0, 1.0, decay(noise(0.6, 40, 380), 9, 0.02)), (0.02, 0.35, decay(noise(0.7, 500, 2500 + 300 * i), 7, 0.05))), -5)
    for i in range(2):
        write("water_slap", i, mix(1.0, (0, 1.0, decay(noise(0.3, 700, 9000), 24)), (0.01, 0.8, decay(noise(0.8, 80, 900), 7))), -2)

    t = np.arange(int(3.5 * SR))[:, None] / SR
    ring = (np.sin(2 * np.pi * 3650 * t) + 0.4 * np.sin(2 * np.pi * 3672 * t)) * np.minimum(1, t / 0.03) * np.exp(-t * 1.3)
    write("ear_ring", 0, fade(ring, 0.01, 0.8), -12)
    t = np.arange(12 * SR)[:, None] / SR  # whole cycles in 12 s, so the loop has no seam
    swell = 0.6 + 0.4 * np.sin(2 * np.pi * t / 6)
    drone = (np.sin(2 * np.pi * 41.5 * t) + np.sin(2 * np.pi * 43.0 * t) + 0.35 * np.sin(2 * np.pi * 87.0 * t)) * swell
    write("tension", 0, drone, -8)

    # daytime forest bed, replacing a recording that opened with a spoken Mandarin slate
    bed = load("bed_forest_day__474342.mp3", "highpass=f=60", 2)
    want, cross = 43 * SR, 3 * SR
    x = bed[SR: SR + want]
    a = np.linspace(0, np.pi / 2, cross)[:, None]
    x = np.concatenate([x[:cross] * np.sin(a) + x[-cross:] * np.cos(a), x[cross:-cross]])
    gain = 10 ** (-26 / 20) / (np.sqrt((x ** 2).mean()) + 1e-9)
    write("bed_forest_day", 0, x, 20 * np.log10(min(0.9, np.abs(x).max() * gain)))

if __name__ == "__main__":
    build()
    print("survival audio:", len(list(OUT.glob("*.wav"))), "files in wav/")
