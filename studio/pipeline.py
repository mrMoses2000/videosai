#!/usr/bin/env python3
"""Конвейер ролика: всегда одни и те же шаги в одном порядке, повторный запуск делает только то, что изменилось.

  pipeline.py <имя>                    идти вперёд до ближайших ворот или до конца
  pipeline.py <имя> status             где ролик сейчас и что устарело
  pipeline.py <имя> prinyat "<слова>"  открыть ворота: лист кадров просмотрен, записать, что проверено
  pipeline.py <имя> otchet             сколько времени занял каждый шаг и сколько лимита agy ушло

У шага есть входы (файлы). Их отпечаток хранится в work/pipeline.json: совпал, значит шаг пропускается; изменился, значит шаг и всё,
что от него зависит, делается заново. Случайное здесь одно: рисование кадров нейросетью. Поэтому принятые кадры закрепляет kadry.lock.
"""
import hashlib, json, os, re, subprocess as sp, sys, time
from functools import lru_cache
from pathlib import Path

STUDIO = Path(__file__).resolve().parent
ROOT = STUDIO.parent
FILMS = Path(os.environ.get("FILMS_DIR") or ROOT / "films")
PY = str(ROOT / ".venv/bin/python") if (ROOT / ".venv/bin/python").exists() else sys.executable


class Stop(Exception):
    """Дальше нельзя: нужен человек или исправление."""


class Film:
    def __init__(self, name):
        self.name, self.dir = name, FILMS / name
        if not (self.dir / "film.json").exists():
            sys.exit(f"Нет ролика {self.dir}: сначала python3 studio/film.py new {name} --tool cinetic")
        self.meta = json.loads((self.dir / "film.json").read_text())
        self.work = self.dir / "work"; self.work.mkdir(exist_ok=True)
        self.state_file, self.log_file = self.work / "pipeline.json", self.work / "pipeline.log.jsonl"
        self.state = json.loads(self.state_file.read_text()) if self.state_file.exists() else {}

    def files(self, *globs):
        out = []
        for g in globs: out += sorted(p for p in (self.dir / g).parent.glob(Path(g).name) if p.is_file()) if ".." in g else sorted(p for p in self.dir.glob(g) if p.is_file())
        return [p for p in dict.fromkeys(out) if "__pycache__" not in p.parts and not p.name.startswith(".")]

    def opts(self, *names): return [json.dumps({n: self.meta.get(n) for n in names}, ensure_ascii=False, sort_keys=True)]

    def save(self): self.state_file.write_text(json.dumps(self.state, ensure_ascii=False, indent=1))


@lru_cache(None)
def _sha(path, stamp, size): return hashlib.sha256(Path(path).read_bytes()).digest()


def digest(inputs):
    """Отпечаток входов: файлы по содержимому, строки (настройки, отпечатки прошлых шагов) как есть. Файла ещё нет: так и записываем."""
    h = hashlib.sha256()
    for f in inputs:
        if isinstance(f, str): h.update(f.encode()); continue
        h.update(f.name.encode()); h.update(_sha(str(f), f.stat().st_mtime_ns, f.stat().st_size) if f.is_file() else b"net")
    return h.hexdigest()[:16]


def run(*cmd, quiet=False):
    r = sp.run([str(c) for c in cmd], cwd=ROOT, capture_output=quiet, text=True)
    if r.returncode: raise Stop(f"Команда не прошла: {' '.join(map(str, cmd))}\n{(r.stdout or '')[-800:]}{(r.stderr or '')[-800:]}")
    return r.stdout or ""


# ---------- шаги ----------
def zadanie(f):
    for n in ("brief.md", "plan.md"):
        p = f.dir / n
        if not p.exists() or len(p.read_text().strip()) < 200: raise Stop(f"Заполните {p}: без задания и слов с экрана графику не начинать")
        blank = STUDIO / "templates" / n; old = set(blank.read_text().splitlines()) if blank.exists() else set()
        if sum(len(l) for l in p.read_text().splitlines() if l not in old and not l.startswith(("#", "Инструмент:"))) < 100: raise Stop(f"Заполните {p}: там пока пустая заготовка")


def kadry(f):
    """Заказ в kadry.json. Готовый кадр не перерисовывается: kadry.lock хранит отпечаток принятого файла."""
    job = f.dir / "kadry.json"; names = [j["name"] for j in json.loads(job.read_text())]; folder = f.dir / "kadry"; folder.mkdir(exist_ok=True); lock_file = f.dir / "kadry.lock"
    lock = json.loads(lock_file.read_text()) if lock_file.exists() else {}
    for n, h in lock.items():
        p = folder / f"{n}.jpg"
        if p.exists() and digest([p]) != h: raise Stop(f"Кадр {n}.jpg отличается от принятого. Верните прежний файл или удалите его строку из {lock_file}")
    if any(not (folder / f"{n}.jpg").exists() for n in names): run(PY, STUDIO / "agy_img.py", folder, job, "2")
    miss = [n for n in names if not (folder / f"{n}.jpg").exists()]
    if miss: raise Stop(f"Нет кадров: {', '.join(miss)}. Повторите запуск, готовые кадры останутся")
    lock_file.write_text(json.dumps({n: digest([folder / f"{n}.jpg"]) for n in names}, indent=1))


def chetko(f):
    src = [(f.dir / p).resolve() for p in f.meta["chetko"]]; out = f.dir / "assets/chetko"; out.mkdir(parents=True, exist_ok=True); lost = [str(p) for p in src if not p.is_file()]
    if lost: raise Stop(f"Нет снимков из film.json, chetko: {', '.join(lost)}")
    run(PY, STUDIO / "chetko.py", out, *src, "--w", str(f.meta.get("chetko_w", 756)))


def trid(f):
    """Оборванная съёмка продолжается с того же кадра. Всё заново снимается, только если с её начала поменялась сцена, картинки или настройки."""
    now, was = digest(inputs3d(f)), f.state.get("3d", {}).get("start"); shot = [p for p in f.files("work/3d/*.jpg") if p.stem.isdigit()]
    if was is None and shot: was = now if min(p.stat().st_mtime for p in shot) > max((p.stat().st_mtime for p in inputs3d(f) if isinstance(p, Path) and p.is_file()), default=0) else None      # снято руками до конвейера
    f.state["3d"] = {"start": now}; f.save(); run("bash", STUDIO / "blender.sh", f.dir / "src/blender.py", "--all", *([] if was == now else ["--again"]), *map(str, f.meta.get("blender", [])))
def sloi(f): run(PY, f.dir / "src/prep.py")
def zvuk(f): run(PY, f.dir / "src/sound.py")
def listk(f): run(PY, STUDIO / "draw.py", f.name, "sheet", "24"); print(f"   посмотрите глазами: {f.work / 'list.jpg'}")


def osmotr(f):
    raise Stop(f"ВОРОТА. Откройте {f.work / 'list.jpg'} и проверьте: опечатки, наезды, честные подписи, чужие лица и логотипы.\n"
               f"Всё хорошо: python3 studio/pipeline.py {f.name} prinyat \"что проверено\"")


def sborka(f): run(PY, STUDIO / "draw.py", f.name, "render")
def proverka(f): print(run(sys.executable, STUDIO / "film.py", "check", f.name, "--safe", quiet=True).strip())


def sdacha(f):
    run(sys.executable, STUDIO / "film.py", "pack", f.name, "--cover", str(f.meta.get("cover", 0)), quiet=True); out = f.dir / "out/sdacha"; small = out / f"{f.name}.mp4"
    tags = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]      # для Instagram картинка берётся из мастера, с запасом качества
    run("ffmpeg", "-v", "error", "-y", "-i", f.work / "parts/picture.mp4", "-i", small, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-maxrate", "14M", "-bufsize", "28M",
        "-pix_fmt", "yuv420p", *tags, "-profile:v", "high", "-c:a", "copy", "-movflags", "+faststart", "-shortest", out / f"{f.name}-instagram.mp4")
    print(f"   готово: {out}")


SOUND = (".wav", ".mp3", ".m4a", ".aac", ".ogg", ".flac")
def inputs3d(f): return f.files("src/blender.py", *f.meta.get("dlya_3d", [])) + f.opts("blender")
def last(f): return sorted((f.dir / "out").glob(f"{f.name}-v*.mp4"), key=lambda p: p.stat().st_mtime)[-1:]


def film(f, sound=False):
    """Всё, от чего зависит картинка: сцены, любые файлы в assets, размер и длина. Обложка сюда не входит: она меняет только сдачу."""
    return [p for p in f.files("src/*.py", "assets/**/*", *f.meta.get("materialy", [])) if (sound or p.suffix.lower() not in SOUND)] + f.opts("size", "seconds", "fps")


AFTER = {"list": ("3d", "sloi"), "osmotr": ("3d", "sloi"), "sborka": ("3d", "sloi")}          # переснято 3D или собраны новые слои: лист, осмотр и рендер тоже новые
# имя, что делает, действие, входы, нужен ли шаг этому ролику
STEPS = [
    ("zadanie", "задание и слова", zadanie, lambda f: f.files("brief.md", "plan.md"), lambda f: True),
    ("kadry", "кадры от нейросети", kadry, lambda f: f.files("kadry.json", "kadry/*.jpg"), lambda f: (f.dir / "kadry.json").exists()),
    ("chetko", "чёткость", chetko, lambda f: [(f.dir / p).resolve() for p in f.meta["chetko"]] + f.opts("chetko_w"), lambda f: bool(f.meta.get("chetko"))),
    ("3d", "съёмка в Blender", trid, inputs3d, lambda f: (f.dir / "src/blender.py").exists()),
    ("sloi", "слои и материалы", sloi, lambda f: f.files("src/prep.py", "kadry/*.jpg", "assets/chetko/*.jpg", *f.meta.get("materialy", [])), lambda f: (f.dir / "src/prep.py").exists()),
    ("zvuk", "музыка и звуки", zvuk, lambda f: f.files("src/sound.py", "src/scenes.py"), lambda f: (f.dir / "src/sound.py").exists()),
    ("list", "лист кадров", listk, film, lambda f: True),
    ("osmotr", "осмотр глазами", osmotr, film, lambda f: True),
    ("sborka", "полный рендер", sborka, lambda f: film(f, True), lambda f: True),
    ("proverka", "проверка файла", proverka, last, lambda f: True),
    ("sdacha", "папка сдачи", sdacha, lambda f: last(f) + f.files("rights.md") + f.opts("cover"), lambda f: True),
]


def plan(f):
    """[(имя, что делает, действие, отпечаток, готов)]. Устаревший шаг делает устаревшими все следующие зависящие."""
    out, broken, prints = [], False, {}
    for name, what, do, inputs, need in STEPS:
        if not need(f): out.append((name, what, None, None, None)); continue
        h = prints[name] = digest(inputs(f) + [prints[n] for n in AFTER.get(name, ()) if n in prints]); ok = f.state.get(name, {}).get("in") == h and not (broken and name in ("proverka", "sdacha")); broken = broken or not ok; out.append((name, what, do, h, ok))
    return out


def quota():
    try:
        r = sp.run([sys.executable, "-c", f"import sys; sys.argv=['x']; sys.path.insert(0, {str(STUDIO)!r}); import agy_img as a; print(a.left())"], capture_output=True, text=True, timeout=60); return int(re.findall(r"\d+", r.stdout)[-1])
    except Exception: return None


def go(f):
    for name, *_ in STEPS:
        now = {n: (w, do, h, ok) for n, w, do, h, ok in plan(f)}[name]; what, do, h, ok = now
        if do is None: continue
        if ok: print(f"=  {name}: без изменений"); continue
        print(f">  {name}: {what}", flush=True); q0 = quota() if name == "kadry" else None; t = time.time()
        try: do(f)
        except Stop as e: print(e); sys.exit(2)
        if name == "kadry": h = {n: h for n, _, _, h, _ in plan(f)}[name]                    # этот шаг сам создаёт свои входы; у остальных отпечаток взят до начала, чтобы правка посреди шага не потерялась
        f.state[name] = {**({"start": h} if name == "3d" else {}), "in": h, "when": time.strftime("%Y-%m-%d %H:%M")}; f.save(); rec = {"step": name, "when": time.strftime("%Y-%m-%d %H:%M"), "sec": round(time.time() - t, 1)}
        if q0 is not None: rec["agy"] = [q0, quota()]
        with f.log_file.open("a") as log: log.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("Ролик готов")


def main():
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"): return print(__doc__)
    f = Film(a[0]); cmd = a[1] if len(a) > 1 else "go"
    if cmd == "go": return go(f)
    if cmd == "status": return [print(f"{'—' if ok is None else 'готов  ' if ok else 'ДЕЛАТЬ '} {n:9} {w}{'' if ok is not None else ': этому ролику не нужен'}") for n, w, _, _, ok in plan(f)] and None
    if cmd == "prinyat":
        note = " ".join(a[2:]).strip()
        if len(note) < 10: sys.exit("Напишите, что проверено: pipeline.py <имя> prinyat \"слова сверены, подписи есть, лиц и чужих логотипов нет\"")
        st = {n: (h, ok) for n, _, _, h, ok in plan(f)}
        if not st["list"][1]: sys.exit("Лист кадров устарел: сначала запустите конвейер, он нарисует новый")
        f.state["osmotr"] = {"in": st["osmotr"][0], "when": time.strftime("%Y-%m-%d %H:%M"), "note": note}; f.save(); return print("Ворота открыты, запускайте конвейер дальше")
    if cmd == "otchet":
        rows = [json.loads(x) for x in f.log_file.read_text().splitlines()] if f.log_file.exists() else []
        for r in rows: print(f"{r['when']}  {r['step']:9} {r['sec']:>7} с" + (f"  лимит agy {r['agy'][0]}% -> {r['agy'][1]}%" if r.get("agy") else ""))
        return print(f"всего {sum(r['sec'] for r in rows) / 60:.1f} мин")
    sys.exit(__doc__)


if __name__ == "__main__": main()
