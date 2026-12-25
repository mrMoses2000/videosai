#!/usr/bin/env python3
"""Держит ли конвейер порядок. Инструменты подменены заглушками, идёт пару секунд. python3 studio/test_pipeline.py"""
import json, os, sys, tempfile
from pathlib import Path

os.environ["FILMS_DIR"] = tempfile.mkdtemp(); sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline as p

D = p.FILMS / "proba"; bad, ran = [], []
for x in ("src", "assets", "out", "work/parts", "kadry"): (D / x).mkdir(parents=True)
(D / "film.json").write_text(json.dumps({"name": "proba", "chetko": ["foto.jpg"], "cover": 1}))
(D / "src/scenes.py").write_text("a = 1"); (D / "src/blender.py").write_text("b = 1"); (D / "foto.jpg").write_bytes(b"1"); (D / "kadry.json").write_text('[{"name": "k1", "prompt": "x"}]')
for n in ("brief.md", "plan.md", "rights.md"): (D / n).write_text((p.STUDIO / "templates" / n).read_text())


def fake(*cmd, quiet=False):
    """Вместо настоящих программ: записать, что звали, и положить на место то, что они делают."""
    c = " ".join(map(str, cmd)); k = next((k for k, w in dict(kadry="agy_img", chetko="chetko.py", trid="blender.sh", list=" sheet", sborka=" render", proverka=" check", pack=" pack", insta="ffmpeg").items() if w in c), c); ran.append(k)
    if k == "kadry": (D / "kadry/k1.jpg").write_bytes(b"kadr")
    if k == "chetko": (D / "assets/chetko/foto.jpg").write_bytes((D / "foto.jpg").read_bytes() + b"!")
    if k == "sborka": (D / f"out/proba-v{ran.count('sborka')}.mp4").write_bytes(os.urandom(8))
    return ""


p.run, p.quota = fake, lambda: 90


def go():
    ran.clear()
    try: p.go(p.Film("proba"))
    except SystemExit as e: return e.code
    return 0


def accept(): sys.argv = ["pipeline.py", "proba", "prinyat", "слова сверены, подписи есть"]; p.main()


def ok(name, cond): print(("ок    " if cond else "ПЛОХО ") + name, file=sys.stderr); cond or bad.append(name)


sys.stdout = open(os.devnull, "w")
ok("пустую заготовку задания не пропускает", go() == 2 and not ran)
for n in ("brief.md", "plan.md"): (D / n).write_text("Ролик про химчистку для занятых людей. " * 10)
ok("без просмотра не собирает", go() == 2 and ran == ["kadry", "chetko", "trid", "list"])
ok("второй запуск ничего не переделывает", go() == 2 and not ran)
accept(); ok("после просмотра доходит до сдачи", go() == 0 and ran == ["sborka", "proverka", "pack", "insta"])
ok("готовый ролик не собирает заново", go() == 0 and not ran)
(D / "src/scenes.py").write_text("a = 2"); ok("поменялись сцены: новый лист и снова просмотр, кадры не трогает", go() == 2 and ran == ["list"])
accept(); go()
(D / "foto.jpg").write_bytes(b"2"); ok("поменялось фото: чёткость, лист и снова просмотр", go() == 2 and ran == ["chetko", "list"])
(D / "kadry/k1.jpg").write_bytes(b"podmena"); ok("подменённый кадр нейросети останавливает", go() == 2 and not ran)
sys.exit(f"Не прошло: {len(bad)}" if bad else 0)
