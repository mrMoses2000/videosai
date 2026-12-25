"""Своя музыка для ролика, посчитанная на компьютере: чужих прав на неё нет. План задаётся в scenes.py словарём MUSIC, все отсчёты в долях.

bpm: темп; key: основной тон (MIDI, 38-47); prog: ступени аккордов; light и full: когда входят ударные тихо и полностью;
hits: доли, на которых меняются сцены; end: начало концовки; n: длина в долях; out: за сколько долей до конца затихать; pick: долей до первого такта; bar: долей в такте;
tone: pluck | bell | glass | mallet | reese; drums: four | broken | six; major: True для светлого звучания.

music.py <имя ролика> <начала сцен в секундах...> [bpm=100] [tone=bell] [key=45]   пишет films/<имя>/work/music.wav
"""
import sys, math, subprocess as sp
from functools import lru_cache
from pathlib import Path
import numpy as np
SR = 48000
BASE = dict(bpm=100, key=43, prog=(0, 7, 9, 5), pick=0, bar=4, arp=(0, 2, 1, 4, 0, 3, 1, 2), tone="pluck", drums="broken", major=True, out=6)
rng = np.random.default_rng(5)
hz = lambda m: 440 * 2 ** ((m - 69) / 12)


def band(x, lo, hi, slope=1.):
    """Zero-phase band filter through the spectrum."""
    n = len(x); f = np.fft.rfftfreq(n, 1 / SR); g = 1 / np.sqrt((1 + (lo / np.maximum(f, 1e-3)) ** (4 * slope)) * (1 + (f / hi) ** (4 * slope))); return np.fft.irfft(np.fft.rfft(x, axis=0) * (g if x.ndim == 1 else g[:, None]), n, axis=0)


def tilt(x):
    """One broad correction for small speakers: more body near 180 Hz, less crowding near 600, more air."""
    f = np.maximum(np.fft.rfftfreq(len(x), 1 / SR), 1); bell = lambda c, w, db: db * np.exp(-(np.log2(f / c) / w) ** 2); g = bell(180, .8, 5.5) + bell(600, .9, -3.5) + bell(45, .7, -1.5) + 5 / (1 + (3500 / f) ** 3); return np.fft.irfft(np.fft.rfft(x, axis=0) * (10 ** (g / 20))[:, None], len(x), axis=0)


NOISE = rng.normal(size=SR * 6)
HI, MID = band(NOISE, 7000, 15000), band(NOISE, 900, 6000)


@lru_cache(512)
def note(m, dur, tone):
    """One mono note. Harmonics fade at their own speed, this is what makes it sound plucked."""
    n = int(dur * SR); t = np.arange(n) / SR; f = hz(m); o = np.zeros(n); att = np.minimum(1, t / .004)
    if tone == "bell":
        for r, a, d in ((1, 1, 1.1), (2.0, .42, .7), (3.01, .22, .38), (5.43, .10, .16)): o += a * np.sin(2 * math.pi * f * r * t) * np.exp(-t / d)
    elif tone == "mallet":
        for r, a, d in ((1, 1, .42), (3.93, .34, .11), (9.2, .10, .045), (.5, .22, .30)): o += a * np.sin(2 * math.pi * f * r * t) * np.exp(-t / d)
    elif tone == "glass":
        for r, a, d in ((1, 1, .9), (2.76, .30, .30), (5.4, .13, .12), (.5, .3, .6)): o += a * np.sin(2 * math.pi * f * r * t) * np.exp(-t / d)
    elif tone == "reese":
        for k in range(1, 24):
            if f * k < 9000: o += (np.sin(2 * math.pi * f * k * t) + np.sin(2 * math.pi * f * 1.006 * k * t + k)) * .5 / k * np.exp(-t / (.32 / (1 + .16 * k)))
    else:
        for k in range(1, 20):
            if f * k < 11000: o += np.sin(2 * math.pi * f * k * t + k * .7) / k ** 1.15 * np.exp(-t / (.55 / (1 + .32 * (k - 1))))
    return o * att * np.minimum(1, (n - np.arange(n)) / 400)


@lru_cache(64)
def pad(ms, dur, seed):
    n = int(dur * SR); t = np.arange(n) / SR; o = np.zeros((n, 2)); r = np.random.default_rng(seed); e = np.minimum(1, t / .5) * np.minimum(1, (dur - t) / .45)
    for m in ms:
        for v in range(4):
            f = hz(m) * 2 ** (r.uniform(-7, 7) / 1200); p = r.random(); s = sum(np.sin(2 * math.pi * f * k * t + r.random() * 6) / k ** 1.5 * (.6 + .4 * np.sin(2 * math.pi * .11 * t + k + v)) for k in range(1, 9) if f * k < 5000); o[:, 0] += s * e * math.cos(p * math.pi / 2); o[:, 1] += s * e * math.sin(p * math.pi / 2)
    return o / len(ms) / 2.6


def kick():
    t = np.arange(int(.42 * SR)) / SR; ph = 2 * math.pi * np.cumsum(46 + 95 * np.exp(-t / .022) + 260 * np.exp(-t / .004)) / SR; return np.sin(ph) * np.exp(-t / .13) * np.minimum(1, (.42 - t) / .05) + .12 * MID[:len(t)] * np.exp(-t / .004)
def clap(): t = np.arange(int(.32 * SR)) / SR; return MID[9000:9000 + len(t)] * (sum(np.exp(-np.maximum(t - d, 0) / .008) * (t >= d) for d in (0, .011, .023)) * .5 + np.exp(-np.maximum(t - .03, 0) / .075) * (t >= .03)) * .55
def hat(d=.03): t = np.arange(int(.2 * SR)) / SR; return HI[30000:30000 + len(t)] * np.exp(-t / d)
def rim(): t = np.arange(int(.09 * SR)) / SR; return (np.sin(2 * math.pi * 1720 * t) * .5 + np.sin(2 * math.pi * 820 * t)) * np.exp(-t / .014)
def boom():
    t = np.arange(int(2.0 * SR)) / SR; ph = 2 * math.pi * np.cumsum(38 + 46 * np.exp(-t / .09)) / SR; return np.sin(ph) * np.exp(-t / .5) * np.minimum(1, t / .003)
def splash(): t = np.arange(int(2.4 * SR)) / SR; return (HI[:len(t)] * .7 + MID[:len(t)] * .35) * np.exp(-t / .55) * np.minimum(1, t / .003)
def riser(d):
    n = int(d * SR); t = np.arange(n) / n; o = np.zeros(n); B_ = [(300, 700), (700, 1500), (1500, 3200), (3200, 7000), (7000, 14000)]
    for i, (a, b) in enumerate(B_): o += band(NOISE[:n], a, b) * np.exp(-((t * 4.6 - i) / .8) ** 2) * (1.5 if i < 2 else 1)
    return o * t ** 1.7


def compose(plan):
    P = {**BASE, **plan}; b = 60 / P["bpm"]; L = int((P["n"] * b + .02) * SR); bus = {k: np.zeros((L + SR * 3, 2)) for k in ("dry", "duck", "send", "delay")}; at = lambda beat: int(beat * b * SR)
    def put(k, x, beat, g, pan=0.):
        i = at(beat)
        if i < 0 or i >= L: return
        x = x if x.ndim == 2 else np.stack([x * math.cos((pan + 1) * math.pi / 4), x * math.sin((pan + 1) * math.pi / 4)], 1) * 1.414
        bus[k][i:i + len(x)] += x[:len(bus[k]) - i] * g
    key, bar, pick, end, light, full, n = P["key"], P["bar"], P["pick"], P["end"], P["light"], P["full"], P["n"]; out = P["out"]; scale = [0, 2, 3, 5, 7, 8, 10]
    def chord(beat): r = P["prog"][int((beat - pick) // bar) % len(P["prog"])] % 12; third = (3 if r in (2, 4, 9, 11) else 4) if P.get("major") else 3 if r in (0, 5, 7, 2) else 4; return r, (0, third, 7)
    lev = lambda beat: 0. if beat < light else .55 if beat < full else 1. if beat < end else .45 if beat < n - out else 0.
    kicks = []; K, C, H, HO, RM = kick(), clap(), hat(), hat(.09), rim()
    # chords and bass
    x = pick - bar if pick else 0
    while x < n:
        r, tri = chord(x); s, e = max(x, 0), min(x + bar, n); d = (e - s) * b + .35
        put("duck", pad(tuple(key + 12 + r + i + (0 if key + 12 + r + i < 62 else -12) for i in tri) + (key + 24 + r % 12,), round(d, 3), int(x) + 50), s, .15 if x < full else .115); put("send", pad(tuple(key + 24 + r + i for i in tri), round(d, 3), int(x) + 90), s, .035)
        steps = {"four": [.5, 1.5, 2.5, 3.5], "broken": [0, 1.5, 2.75], "six": [0, 2, 3.5, 5]}[P["drums"]]
        for q in steps:
            if x + q >= light and x + q < n - out * 2 / 3: put("duck", bass(key - 12 + (r if key - 12 + r < 45 else r - 12), .9 * b if P["drums"] == "four" else 1.25 * b), x + q, .42 * (.6 + .4 * lev(x + q)))
        x += bar
    # arpeggio: quiet from the first frame, wide open after the drop
    for i in range(int((n - out * .58) * 4)):
        beat = i / 4; r, tri = chord(beat); A = P["arp"]; k = A[i % len(A)]
        if beat < light and i % 2: continue
        if P["tone"] in ("bell", "glass") and i % 2 and (i // 2) % 3 != 1 and beat < full: continue
        tones = [tri[0], tri[1], tri[2], 12, 12 + tri[1]]; m = key + 24 + r + tones[k] - (12 if key + 24 + r > 72 else 0) - (12 if P["tone"] == "reese" else 0); g = (.075 + .055 * lev(beat)) * (1 if i % 4 == 0 else .72) * (1 if beat < n - out else max(0, (n - out / 3 - beat) / (out * 2 / 3))); x = note(m, .9, P["tone"]); put("duck", x, beat, g, pan=.55 * math.sin(i * 1.7)); put("delay", x, beat, g * .5); put("send", x, beat, g * .35)
    # drums
    for i in range(int(n * 4)):
        beat = i / 4; q = (beat - pick) % bar; v = lev(beat)
        if v == 0: continue
        four = P["drums"] == "four"; is_k = (q % 1 == 0) if four else q in (0, 1.75, 2.5) if P["drums"] == "broken" else q in (0, 3, 4.5)
        if beat < full: is_k = q == 0 or (four and q % 2 == 0)
        if beat >= end: is_k = q == 0
        if is_k: put("dry", K, beat, .62 * (.8 + .2 * v)); kicks.append(beat)
        if v >= .5 and beat < end and ((q in (1, 3)) if bar == 4 else q == 3): put("dry", C, beat, .15 * v); put("send", C, beat, .07)
        if v >= .5 and i % 2 == 0 and beat < n - out: put("dry", HO if q % 1 == .5 and beat >= full else H, beat, (.10 if q % 1 == .5 else .05) * v, pan=.25)
        if v == 1. and i % 2: put("dry", H, beat, .030, pan=-.4)
        if v == 1. and P["drums"] != "four" and i % 16 in (6, 13): put("send", RM, beat, .10); put("dry", RM, beat, .05, pan=-.5)
    # scenes
    for j, h in enumerate(P["hits"]):
        big = (h in (light, full, end) or j == 0) and not P.get("major"); put("dry", boom(), h, .40 if big else .26); put("send", splash(), h, .10 if big else .05); put("dry", splash(), h, .055 if big else .03)
        d = 1.6 if big else .8; put("send", riser(d * b * 1.0), h - d, .09 if big else .05); put("dry", riser(d * b), h - d, .06 if big else .03, pan=.2)
    # room, echo, pumping
    m = L + SR * 3; ir = np.random.default_rng(3).normal(size=(int(2.2 * SR), 2)); tt = np.arange(len(ir)) / SR; ir = band(ir * np.exp(-tt / .42)[:, None] * np.minimum(1, tt / .012)[:, None], 260, 6500); ir /= np.sqrt((ir ** 2).sum(0)); N_ = 1 << (m + len(ir)).bit_length()
    d = int(.75 * b * SR); echo = np.zeros((m, 2)); src = band(bus["delay"], 350, 6000)
    for k in range(1, 6): echo[k * d:] += (src[:m - k * d] if k % 2 else src[:m - k * d, ::-1]) * .52 ** k * np.array([1.2, .5] if k % 2 else [.5, 1.2])
    send = bus["send"] + echo * .35; wet = np.fft.irfft(np.fft.rfft(send, N_, axis=0) * np.fft.rfft(ir, N_, axis=0), N_, axis=0)[:m]
    duck = np.ones(m)
    for k in kicks: i = at(k); w = int(.30 * SR); u = np.arange(w) / w; duck[i:i + w] = np.minimum(duck[i:i + w], .32 + .68 * np.minimum(1, u * 1.15) ** 1.4)
    o = bus["dry"] + bus["duck"] * duck[:, None] + (echo * .8 + wet * .9) * (.45 + .55 * duck[:, None]); o = tilt(band(o[:L], 28, 17000)); o *= np.interp(np.arange(L), [at(light) - int(.25 * SR), at(light)], [2., 1.])[:, None]; o = o / np.sqrt((o ** 2).mean()) * .16; o = np.tanh(o * 1.25) / 1.25; f = int(min(1.6, out * b * .5) * SR); o[-f:] *= np.linspace(1, 0, f)[:, None] ** 1.3
    return o * .89 / np.abs(o).max()


@lru_cache(128)
def bass(m, dur):
    n = int(dur * SR); t = np.arange(n) / SR; f = hz(m); return (np.sin(2 * math.pi * f * t) + sum(np.sin(2 * math.pi * f * k * t) / k * np.exp(-t / (.30 / k ** .5)) for k in range(2, 9)) * 1.25) * np.minimum(1, t / .006) * np.exp(-t / .6) * np.minimum(1, (dur - t) / .03)
def beep(f, d): t = np.arange(int(d * SR)) / SR; return np.sin(2 * math.pi * f * t) * np.minimum(1, t / .003) * np.minimum(1, (d - t) / .02)


def plan(seconds, scenes, bpm=100, **kw):
    """План по секундам: длина и начала сцен. Темп чуть подстраивается, чтобы ролик кончился на целой доле; короткий ролик затихает за 3 доли, длинный за 6."""
    n = round(seconds * bpm / 60); bpm = n * 60 / seconds; beats = sorted({round(s * bpm / 60) for s in scenes if s > 0})
    if not beats: beats = [n // 2]
    return {**dict(bpm=bpm, n=n, hits=beats, light=beats[0], full=beats[len(beats) // 2], end=max(beats[-1], n - round(2.4 * bpm / 60)), out=6 if seconds >= 40 else 3), **kw}


def write(plan, path):
    o = compose(plan).astype(np.float32)
    sp.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s16le", str(path)], input=o.tobytes(), check=True)
    return path


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    import json, os
    root = Path(os.environ.get("FILMS_DIR") or Path(__file__).resolve().parent.parent / "films") / sys.argv[1]
    kw = dict(x.split("=") for x in sys.argv[2:] if "=" in x)
    kw = {k: int(v) if v.isdigit() else v for k, v in kw.items()}
    print(write(plan(json.loads((root / "film.json").read_text())["seconds"], [float(x) for x in sys.argv[2:] if "=" not in x], **kw), root / "work/music.wav"))
