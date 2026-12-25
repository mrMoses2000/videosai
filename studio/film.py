#!/usr/bin/env python3
"""Конвейер ролика: завести папку, проверить готовый файл, выровнять звук, собрать пакет для сдачи.

  film.py new <имя> --tool cinetic --size 1080x1920 --seconds 30 --lang ru
  film.py check <имя | файл.mp4> [--safe]
  film.py loud <вход.mp4> <выход.mp4>
  film.py pack <имя> [--cover 2.0]
  film.py list
  film.py doctor

Только стандартная библиотека и ffmpeg. Код выхода 1 означает, что ролик сдавать нельзя.
"""
import argparse
import datetime
import json
import os
import re
import shutil
import subprocess as sp
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILMS = Path(os.environ.get("FILMS_DIR") or ROOT / "films")
TEMPLATES = ROOT / "studio" / "templates"
TOOLS = ("cinetic", "reel", "site", "style", "screen", "canva")
# Верх и низ кадра в сторис закрыты именем, кнопками и полем ответа.
SAFE_TOP, SAFE_BOTTOM = 0.12, 0.20
LOUD_TARGET, LOUD_MIN, LOUD_MAX, PEAK_MAX = -15.0, -18.0, -13.0, -1.0
BLACK_MIN, STILL_MAX, ENDING = 0.10, 1.5, 3.5


def run(*cmd):
    return sp.run([str(c) for c in cmd], capture_output=True, text=True)


def die(message):
    print(message, file=sys.stderr)
    raise SystemExit(2)


def folder(name):
    path = FILMS / name
    if not (path / "film.json").exists():
        die(f"Нет ролика {name}: сначала film.py new {name}")
    return path


def new(a):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", a.name):
        die("Имя папки: латинские строчные буквы, цифры и дефис. Кириллица в путях ломает часть инструментов.")
    if not re.fullmatch(r"\d+x\d+", a.size):
        die("Размер пишется как 1080x1920")
    path = FILMS / a.name
    if path.exists():
        die(f"Папка {path} уже есть, ничего не изменено")
    for sub in ("assets", "src", "work", "out"):
        (path / sub).mkdir(parents=True)
    meta = dict(name=a.name, tool=a.tool, size=a.size, seconds=a.seconds, lang=a.lang,
                created=datetime.date.today().isoformat())
    (path / "film.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
    for t in ("brief.md", "plan.md", "rights.md"):
        text = (TEMPLATES / t).read_text()
        for k, v in meta.items():
            text = text.replace("{{" + k + "}}", str(v))
        (path / t).write_text(text)
    for t in sorted((TEMPLATES / "src" / a.tool).glob("*")):
        text = t.read_text()
        for k, v in meta.items():
            text = text.replace("{{" + k + "}}", str(v))
        (path / "src" / t.name).write_text(text)
    if a.tool == "style":
        (path / "src" / "fonts").mkdir()
        shutil.copy2(ROOT / "studio/fonts/Golos.ttf", path / "src/fonts/Golos.ttf")
    print(path)


def probe(f):
    r = run("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", f)
    if r.returncode:
        die(f"Файл не читается: {f}\n{r.stderr.strip()}")
    return json.loads(r.stdout)


def analyse(f, seconds):
    """Три прохода рядом: громкость, картинка, полное декодирование."""
    def sound():
        e = run("ffmpeg", "-hide_banner", "-nostats", "-i", f, "-vn", "-af", "ebur128=peak=true", "-f", "null", "-").stderr
        tail = e[e.rfind("Summary:"):]
        get = lambda k: (re.search(k + r":\s+(-?[\d.]+|-inf)", tail) or [None, None])[1]
        return get("I"), get("Peak")

    def picture():
        e = run("ffmpeg", "-hide_banner", "-nostats", "-i", f, "-an", "-vf",
                f"scale=540:-2,freezedetect=n=0.0004:d={STILL_MAX},blackdetect=d={BLACK_MIN}:pix_th=0.06", "-f", "null", "-").stderr
        starts = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", e)]
        ends = [float(x) for x in re.findall(r"freeze_end: ([\d.]+)", e)] + [seconds]
        black = [(float(x), float(y)) for x, y in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", e)]
        return list(zip(starts, ends)), black

    def decode():
        return run("ffmpeg", "-v", "error", "-xerror", "-i", f, "-f", "null", "-").stderr.strip()

    with ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(x) for x in (sound, picture, decode)]
        return [j.result() for j in jobs]


def sheet(f, seconds, out, safe=False):
    """Лист кадров одним изображением: 24 кадра, равномерно по ролику."""
    vf = f"fps=24/{seconds:.3f},scale=270:-2"
    if safe:
        vf += (f",drawbox=0:0:iw:ih*{SAFE_TOP}:red@0.35:fill,"
               f"drawbox=0:ih*{1 - SAFE_BOTTOM}:iw:ih*{SAFE_BOTTOM}:red@0.35:fill")
    r = run("ffmpeg", "-v", "error", "-y", "-i", f, "-vf", vf + ",tile=8x3", "-frames:v", 1, "-q:v", 3, out)
    return None if r.returncode else out


def check_file(f, want=None, sheet_to=None, safe=False):
    want = want or {}
    d = probe(f)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    if not v:
        die("В файле нет видео")
    seconds = float(d["format"]["duration"])
    (loud, peak), (stills, blacks), errors = analyse(f, seconds)
    bad, warn, info = [], [], []
    size = f"{v['width']}x{v['height']}"
    n, m = (int(x) for x in v["avg_frame_rate"].split("/"))
    info.append(f"{size}, {n / max(m, 1):g} к/с, {seconds:.2f} с, {v['codec_name']} {v.get('pix_fmt')}, "
                f"{os.path.getsize(f) / 1e6:.1f} МБ")
    if want.get("size") and size != want["size"]:
        bad.append(f"размер {size}, а в задании {want['size']}")
    if want.get("seconds") and abs(seconds - want["seconds"]) > max(1.5, want["seconds"] * 0.1):
        warn.append(f"длина {seconds:.1f} с, а в задании {want['seconds']:g} с")
    if v["codec_name"] != "h264" or v.get("pix_fmt") != "yuv420p":
        bad.append("нужен H.264 yuv420p, иначе часть телефонов и мессенджеров не покажет файл")
    if errors:
        bad.append("ошибки декодирования: " + errors.splitlines()[0][:160])
    if not a:
        bad.append("нет звуковой дорожки")
    elif loud in (None, "-inf") or float(loud) < -50:
        bad.append("звуковая дорожка пустая (тишина)")
    else:
        info.append(f"громкость {loud} LUFS, пик {peak} dBFS")
        if not LOUD_MIN <= float(loud) <= LOUD_MAX:
            warn.append(f"громкость {loud} LUFS, цель около {LOUD_TARGET:g}: film.py loud")
        if peak and peak != "-inf" and float(peak) > PEAK_MAX:
            warn.append(f"пик {peak} dBFS выше {PEAK_MAX:g}: film.py loud")
        gap = seconds - float(a.get("duration") or seconds)
        if gap > 0.5:
            warn.append(f"звук кончается на {gap:.1f} с раньше картинки")
    for s, e in blacks:
        (warn if s < 0.05 or e > seconds - 0.05 else bad).append(f"чёрный кадр {s:.2f}-{e:.2f} с")
    for s, e in stills:
        if s < seconds - ENDING:
            warn.append(f"картинка стоит {s:.2f}-{e:.2f} с")
    if sheet_to:
        info.append(f"лист кадров: {sheet(f, seconds, sheet_to, safe) or 'не получился'}")
    print(f"{Path(f).name}: {'НЕЛЬЗЯ СДАВАТЬ' if bad else 'ТЕХНИЧЕСКИ ГОТОВ'}")
    for mark, rows in (("  ", info), ("  !! ", bad), ("  ?  ", warn)):
        for r in rows:
            print(mark + r)
    return not bad


def newest(path):
    files = sorted((path / "out").glob("*.mp4"), key=lambda x: x.stat().st_mtime)
    if not files:
        die(f"В {path / 'out'} нет готового mp4")
    return files[-1]


def check(a):
    p = Path(a.target)
    if p.suffix == ".mp4":
        if not p.exists():
            die(f"Нет файла {p}")
        meta, f, to = {}, p, p.with_name(p.stem + "-kadry.jpg")
        for parent in p.resolve().parents:
            if (parent / "film.json").exists():
                meta = json.loads((parent / "film.json").read_text())
                to = parent / "work" / f"{p.stem}-kadry.jpg"
                break
    else:
        path = folder(a.target)
        meta, f = json.loads((path / "film.json").read_text()), newest(path)
        to = path / "work" / f"{f.stem}-kadry.jpg"
    return check_file(f, meta, to, a.safe)


def loud(a):
    """Два прохода loudnorm, картинка копируется без пережатия."""
    if Path(a.src).resolve() == Path(a.dst).resolve():
        die("Выход должен отличаться от входа: оригинал не перезаписывается")
    spec = f"loudnorm=I={LOUD_TARGET}:TP=-1.5:LRA=11"
    e = run("ffmpeg", "-hide_banner", "-nostats", "-i", a.src, "-vn", "-af", spec + ":print_format=json", "-f", "null", "-").stderr
    try:
        m = json.loads(e[e.rindex("{"):e.rindex("}") + 1])
    except ValueError:
        die("Не удалось измерить громкость: есть ли в файле звук?")
    spec += (f":measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
             f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    r = run("ffmpeg", "-v", "error", "-y", "-i", a.src, "-c:v", "copy", "-af", spec, "-ar", 48000,
            "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", a.dst)
    if r.returncode:
        die(r.stderr.strip())
    print(f"{a.dst}: было {m['input_i']} LUFS, цель {LOUD_TARGET:g}")
    return True


def pack(a):
    """Готовый пакет клиенту. Не собирается, пока не заполнены права или файл не прошёл проверку."""
    path = folder(a.name)
    meta, f = json.loads((path / "film.json").read_text()), newest(path)
    rights = (path / "rights.md").read_text()
    if "ЗАПОЛНИТЬ" in rights:
        die("В rights.md остались строки ЗАПОЛНИТЬ: укажите источник музыки, шрифтов и картинок")
    if not check_file(f, meta, path / "work" / f"{f.stem}-kadry.jpg"):
        return False
    to = path / "out" / "sdacha"
    if to.exists():
        old = path / "work" / f"sdacha-{datetime.datetime.now():%Y%m%d-%H%M%S}"
        shutil.move(to, old)
        print(f"  прошлая сдача перенесена в {old}")
    to.mkdir()
    shutil.copy2(f, to / f"{a.name}.mp4")
    r = run("ffmpeg", "-v", "error", "-y", "-ss", a.cover, "-i", f, "-frames:v", 1, "-q:v", 2, to / f"{a.name}-oblozhka.jpg")
    if r.returncode or not (to / f"{a.name}-oblozhka.jpg").exists():
        die(f"Обложка не получилась: в ролике нет кадра на {a.cover} с")
    shutil.copy2(path / "rights.md", to / "prava.md")
    print(f"  пакет: {to}")
    return True


def ls(_):
    for p in sorted(FILMS.glob("*/film.json")):
        m = json.loads(p.read_text())
        done = "сдан" if (p.parent / "out" / "sdacha").exists() else "готов файл" if list((p.parent / "out").glob("*.mp4")) else "в работе"
        print(f"{m['name']}: {m['tool']}, {m['size']}, {m['seconds']:g} с, {done}")
    return True


def doctor(_):
    """Всё ли на месте: программы, версии чужих проектов, пакеты, место на диске."""
    ok = True

    def line(good, text, need=True):
        nonlocal ok
        ok = ok and (good or not need)
        print(("  ок  " if good else "  !!  " if need else "  -   ") + text)
    for x in ("ffmpeg", "ffprobe", "node", "git"):
        line(bool(shutil.which(x)), x)
    line(Path("/Applications/Google Chrome.app").exists(), "Google Chrome")
    line(run(ROOT / ".venv/bin/python", "-c", "import numpy,scipy,skia,cv2,uharfbuzz,soundfile,PIL,fontTools").returncode == 0
         if (ROOT / ".venv/bin/python").exists() else False, "Python и библиотеки рисования")
    for row in (ROOT / "studio/vendor.lock").read_text().splitlines():
        if row and not row.startswith("#"):
            d, _, sha = row.split()
            line(run("git", "-C", ROOT / "vendor" / d, "rev-parse", "HEAD").stdout.strip() == sha, f"{d}, версия {sha[:8]}")
    fixed = ROOT / "vendor/cinetic/skills/cinetic-studio/scripts/lettering.py"
    line(fixed.exists() and "getPath(i)" in fixed.read_text(), "исправление пробелов в cinetic")
    for d, what in ((".", "Remotion и HyperFrames"), ("vendor/tabretake", "tabretake"), ("vendor/lemo-opuscar", "lemo-opuscar")):
        line((ROOT / d / "node_modules/.package-lock.json").exists(), f"пакеты: {what}")
    for good, text in (((ROOT / "models/ggml-large-v3-turbo-q5_0.bin").exists(), "модель речи (для субтитров к живой речи): studio/setup.sh speech"),
                       (shutil.which("whisper-cli"), "whisper-cli (к той же модели): brew install whisper.cpp"),
                       ((ROOT / "vendor/blender/Blender.app").exists(), "Blender (для 3D): studio/setup.sh blender"),
                       ((ROOT / "vendor/realesrgan/realesrgan-ncnn-vulkan").exists(), "Real-ESRGAN (чёткость снимков): studio/setup.sh chetko"),
                       (shutil.which("agy"), "agy (кадры от нейросети Google, нужен свой вход)")):
        line(bool(good), "по желанию: " + text, need=False)
    free = shutil.disk_usage(ROOT).free / 1e9
    line(free > 10, f"свободно {free:.0f} ГБ")
    print("Готово к работе" if ok else "Чего-то не хватает: studio/setup.sh")
    return ok


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    q = s.add_parser("new"); q.add_argument("name"); q.add_argument("--tool", choices=TOOLS, default="cinetic")
    q.add_argument("--size", default="1080x1920"); q.add_argument("--seconds", type=float, default=30); q.add_argument("--lang", default="ru")
    q.set_defaults(f=new)
    q = s.add_parser("check"); q.add_argument("target"); q.add_argument("--safe", action="store_true"); q.set_defaults(f=check)
    q = s.add_parser("loud"); q.add_argument("src"); q.add_argument("dst"); q.set_defaults(f=loud)
    q = s.add_parser("pack"); q.add_argument("name"); q.add_argument("--cover", type=float, default=2.0); q.set_defaults(f=pack)
    s.add_parser("list").set_defaults(f=ls)
    s.add_parser("doctor").set_defaults(f=doctor)
    a = p.parse_args()
    if a.f(a) is False:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
