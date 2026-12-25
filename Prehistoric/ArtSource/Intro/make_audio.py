"""Cutscene voice and horror one-shots -> wav/S_intro_*.wav. Voice: Piper (PIPER_VOICE=model.onnx). """
import os, subprocess, sys, pathlib
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Audio"))
OUT = HERE / "wav"; OUT.mkdir(exist_ok=True)
VOICE = os.environ.get("PIPER_VOICE", "/tmp/piper/voice/en_US-amy-medium.onnx")

def ff(src, dst, filters):
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", str(src), "-af", filters, "-ac", "1", "-ar", "44100", str(dst)], check=True)

def say(name, text, pitch):
    raw = OUT / "raw.wav"
    subprocess.run([sys.executable, "-m", "piper", "-m", VOICE, "-f", str(raw), "--length-scale", "1.15", "--noise-scale", "1.0", "--", text], check=True)
    ff(raw, OUT / f"{name}.wav", f"asetrate=22050*{pitch},aresample=44100,atempo={1/pitch:.3f},acompressor=threshold=-22dB:ratio=6,"
       "volume=9dB,asoftclip=type=tanh,aecho=0.8:0.5:70|130:0.25|0.15,alimiter=limit=0.9")
    raw.unlink()

# Her voice: the ElevenLabs "Miranda" take supplied by the project owner (miranda.mp3).
for name, start, end in (("S_intro_run_0", 0.0, 1.1), ("S_intro_run_1", 0.0, 2.85), ("S_intro_scream_0", 3.7, 5.35)):
    ff(HERE / "miranda.mp3", OUT / f"{name}.wav", f"atrim={start}:{end},asetpts=PTS-STARTPTS,loudnorm=I=-14:TP=-1.5")

