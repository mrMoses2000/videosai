#!/usr/bin/env python3
"""Рисованный ролик: из films/<имя>/src/scenes.py в готовый mp4. Запускать через .venv/bin/python.

  draw.py <имя> sheet [кадров] [с какой секунды] [по какую]   лист кадров, быстро
  draw.py <имя> still <секунда>                               один кадр в полном размере
  draw.py <имя> render [с какой секунды] [по какую]           картинка и звук; кусок уходит в work/, целый ролик в out/
  draw.py <имя> sound                                         поменялись только музыка или звуки: картинка берётся готовая

scenes.py должен дать SECONDS и film(t, i). По желанию: CUTS (кадры склеек), SAMPLES (смаз, 1-8),
MUSIC (план для music.py) или BED (файл из assets, секунда начала), CUES (файл из assets, секунда, дБ, подпись).
"""
import importlib
import os
import subprocess as sp
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

STUDIO = Path(__file__).resolve().parent
FILMS = Path(os.environ.get("FILMS_DIR") or STUDIO.parent / "films")
LIMIT_MB = 14.8          # WhatsApp принимает до 16 МБ
WORKERS = 2              # на 8 ГБ памяти больше двух процессов не запускать


def load(name):
    root = FILMS / name
    if not (root / "src/scenes.py").exists():
        sys.exit(f"Нет файла {root}/src/scenes.py: сначала studio/film.py new {name} --tool cinetic")
    os.environ["FILM"] = str(root)
    sys.path[:0] = [str(root / "src"), str(STUDIO)]
    return root, importlib.import_module("scenes")


def next_out(root, name):
    (root / "out").mkdir(parents=True, exist_ok=True)          # в свежем клоне пустых папок нет
    n = 1
    while (root / f"out/{name}-v{n}.mp4").exists():
        n += 1
    return root / f"out/{name}-v{n}.mp4"


def warn_over(k):
    for line, size in sorted(k.OVER):
        print(f"  !! строка не помещается по ширине: «{line}», размер {size}")


def sheet(root, m, n=24, a=0.0, b=None):
    import cv2
    import kit as k
    b = m.SECONDS - 1 / k.FPS if b is None else b
    n, start, rows, row = max(2, int(n)), time.time(), [], []
    w = 270 if k.H > k.W else 480
    h = round(w * k.H / k.W)
    for i in range(n):
        t = a + (b - a) * i / (n - 1)
        f = cv2.resize(m.film(t, round(t * k.FPS)), (w, h), interpolation=cv2.INTER_AREA)
        cv2.putText(f, f"{t:.2f}", (8, h - 10), 0, .6, (255, 0, 80), 2)
        row.append(f)
        if len(row) == min(8, n) or i == n - 1:
            row += [k.np.full((h, w, 3), 255, k.np.uint8)] * (min(8, n) - len(row))
            rows.append(k.np.hstack(row)); row = []
    out = root / "work/list.jpg"
    cv2.imwrite(str(out), k.np.vstack(rows)[:, :, ::-1], [1, 88])
    print(f"{out}  ({(time.time() - start) / n * 1000:.0f} мс на кадр)")
    warn_over(k)


def still(root, m, t):
    import cv2
    import kit as k
    out = root / f"work/kadr-{t:g}.png"
    cv2.imwrite(str(out), m.film(t, round(t * k.FPS))[:, :, ::-1])
    print(out)
    warn_over(k)


def part(root, m, a, b, out):
    import kit as k
    k.st.render(m.film, out, m.SECONDS, k.W, k.H, k.FPS, samples=getattr(m, "SAMPLES", 4),
                start=a, stop=b, cuts=getattr(m, "CUTS", ()), threads=2, crf=14)
    warn_over(k)


def render(root, m, name, a=0.0, b=None):
    import kit as k
    total = round(m.SECONDS * k.FPS)
    whole = not a and b is None
    first, last = round(a * k.FPS), total if b is None else min(total, round(b * k.FPS))
    work = root / ("work/parts" if whole else "work/proba-parts")          # проба не трогает картинку целого ролика
    work.mkdir(parents=True, exist_ok=True)
    for old in work.glob("*.mp4"):
        old.unlink()
    size = max(30, -(-(last - first) // (WORKERS * 3)))
    spans = [(s, min(s + size, last), work / f"{s:06d}.mp4") for s in range(first, last, size)]
    start = time.time()
    with ThreadPoolExecutor(WORKERS) as pool:
        jobs = [pool.submit(sp.run, [sys.executable, __file__, name, "part", str(s), str(e), str(o)]) for s, e, o in spans]
        if any(j.result().returncode for j in jobs):
            sys.exit("Кадры не отрисовались, ролик не собран")
    (work / "list.txt").write_text("".join(f"file '{o.name}'\n" for _, _, o in spans))
    picture = work / "picture.mp4"
    tags = ["-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    sp.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", work / "list.txt", "-vf", f"setpts=N/{k.FPS}/TB",
            "-r", str(k.FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "11", *tags, picture], check=True)
    print(f"картинка: {last - first} кадров за {time.time() - start:.0f} с")
    if not whole:
        out = root / f"work/proba-{a:g}-{(last / k.FPS):g}.mp4"
        picture.replace(out)
        return print(f"{out}  (без звука)")
    sound(root, m, name)


def sound(root, m, name):
    """Музыка, звуки и готовый файл поверх последней целиком отрисованной картинки."""
    import kit as k
    start = time.time()
    picture = root / "work/parts/picture.mp4"
    tags = ["-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    if not picture.exists():
        sys.exit("Сначала нужна целая картинка: draw.py <имя> render")
    master = root / "work/master.mp4"
    master.unlink(missing_ok=True)
    if getattr(m, "BED", None):
        bed = (str(root / "assets" / m.BED[0]), m.BED[1])
    elif getattr(m, "MUSIC", None):
        import music
        bed = (str(music.write(m.MUSIC, root / "work/music.wav")), 0)
    else:
        sys.exit("В scenes.py нет ни MUSIC, ни BED: ролик без звука сдавать нельзя")
    k.st.finish(picture, master, m.SECONDS, k.FPS, bed, [cue(root, k, *c) for c in getattr(m, "CUES", ())], fade=1.0, lufs=-14.5)
    out = next_out(root, name)
    rate = int((LIMIT_MB * 8e6) / m.SECONDS - 260e3)
    sp.run(["ffmpeg", "-v", "error", "-y", "-i", master, "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-maxrate", str(rate),
            "-bufsize", str(min(rate, 5_000_000)), *tags, "-profile:v", "high", "-level", "4.1", "-threads", "3",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out], check=True)
    print(f"{out}  ({out.stat().st_size / 1e6:.1f} МБ, звук и сжатие {time.time() - start:.0f} с)")


def cue(root, k, file, at, db, label, soft=False):
    """Ставит звук самым громким местом (soft) или началом удара точно на секунду at."""
    f = str(root / "assets" / file)
    x = k.np.abs(k.np.asarray(k.st._decode(f, 0, 6))).max(1)
    r = k.st.RATE
    hit = int(k.np.convolve(x, k.np.ones(480) / 480, "same").argmax()) if soft else int(k.np.argmax(x > .3 * x.max()))
    a, b = max(0, hit - int((.45 if soft else .012) * r)), min(len(x), hit + int(.6 * r))
    return k.st.Cue(f, round(max(at, 1 / k.FPS) * k.FPS), hit / r * 1000, a / r, (b - a) / r - .002, db, label, tail=.12)


def main():
    if len(sys.argv) < 3 or sys.argv[2] not in ("sheet", "still", "render", "sound", "part"):
        sys.exit(__doc__)
    name, mode, rest = sys.argv[1], sys.argv[2], sys.argv[3:]
    root, m = load(name)
    if mode == "part":
        part(root, m, int(rest[0]), int(rest[1]), Path(rest[2]))
    elif mode == "sheet":
        sheet(root, m, *(float(x) for x in rest))
    elif mode == "still":
        still(root, m, float(rest[0]))
    elif mode == "sound":
        sound(root, m, name)
    else:
        render(root, m, name, *(float(x) for x in rest))


if __name__ == "__main__":
    main()
