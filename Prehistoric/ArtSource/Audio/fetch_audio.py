#!/usr/bin/env python3
"""Downloads the CC0 source recordings listed in sounds.py from Freesound (HQ previews).
picks.json records what was chosen, so a re-run downloads exactly the same files."""
import html, json, re, sys, time, urllib.error, urllib.parse, urllib.request, pathlib, concurrent.futures as cf
from sounds import SOUNDS

HERE = pathlib.Path(__file__).parent
RAW = HERE / "raw"; RAW.mkdir(exist_ok=True)
PICKS = HERE / "picks.json"
BAD = re.compile(r"synth|synthes|cartoon|8.?bit|game|processed|fake|werewolf|ghost|monster|zombie|music|drone|car |traffic|church|city|human imitat|imitation|toy", re.I)

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(8):
        try:
            return urllib.request.urlopen(req, timeout=60).read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or attempt == 7:
                raise
            time.sleep(min(int(e.headers.get("Retry-After") or 0) or 15 * (attempt + 1), 120))

def search(query):
    q = urllib.parse.urlencode({"q": query, "f": 'license:"Creative Commons 0"'})
    page = get(f"https://freesound.org/search/?{q}").decode()
    out = []
    for block in page.split('data-sound-id="')[1:]:
        sid = block.split('"', 1)[0]
        attr = lambda k: (re.search(k + r'="([^"]*)"', block) or [None, ""])[1]
        url, title, dur = attr("data-mp3"), html.unescape(attr("data-title")), attr("data-duration")
        if url and dur and not any(r["id"] == sid for r in out):
            out.append({"id": sid, "title": title, "dur": float(dur), "url": url.replace("-lq.", "-hq.")})
    return out

def pick(name):
    mode, n, query, lo, hi = SOUNDS[name]
    res = [r for r in search(query) if lo <= r["dur"] <= hi and not BAD.search(r["title"])]
    want = 1 if mode in ("loop", "mono") else 3 if mode == "steps" else n
    return name, res[:want]

def main():
    picks = json.loads(PICKS.read_text()) if PICKS.exists() else {}
    todo = [k for k in SOUNDS if k not in picks]
    for k in todo:
        picks[k] = pick(k)[1]
        PICKS.write_text(json.dumps(picks, indent=1))
        print("searched", k, len(picks[k]), flush=True)
        time.sleep(3)
    jobs = [(RAW / f"{k}__{r['id']}.mp3", r["url"]) for k, v in picks.items() if k in SOUNDS for r in v]
    def dl(job):
        path, url = job
        if not path.exists():
            path.write_bytes(get(url))
    with cf.ThreadPoolExecutor(2) as ex:
        list(ex.map(dl, jobs))
    for k in SOUNDS:
        print(k, "|", " ; ".join(f"{r['id']} {r['title'][:45]} ({r['dur']:.0f}s)" for r in picks[k]) or "NOTHING")

if __name__ == "__main__":
    main()
