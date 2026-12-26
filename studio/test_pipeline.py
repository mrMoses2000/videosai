#!/usr/bin/env python3
"""Держит ли конвейер порядок. Инструменты подменены заглушками, идёт пару секунд. python3 studio/test_pipeline.py"""
import json, os, sys, tempfile
from pathlib import Path

os.environ["FILMS_DIR"] = tempfile.mkdtemp(); sys.path.insert(0, str(Path(__file__).resolve().parent))
import pipeline as p

D = p.FILMS / "proba"; bad, ran, calls, broken = [], [], [], []
for x in ("src", "assets", "out", "work/parts", "kadry"): (D / x).mkdir(parents=True)
(D / "film.json").write_text(json.dumps({"name": "proba", "chetko": ["foto.jpg"], "cover": 1}))
(D / "src/scenes.py").write_text("a = 1"); (D / "src/blender.py").write_text("b = 1"); (D / "foto.jpg").write_bytes(b"1"); (D / "kadry.json").write_text('[{"name": "k1", "prompt": "x"}]')
for n in ("brief.md", "plan.md", "rights.md"): (D / n).write_text((p.STUDIO / "templates" / n).read_text())


def fake(*cmd, quiet=False):
    """Вместо настоящих программ: записать, что звали, и положить на место то, что они делают."""
    c = " ".join(map(str, cmd)); k = next((k for k, w in dict(kadry="agy_img", chetko="chetko.py", trid="blender.sh", list=" sheet", sborka=" render", proverka=" check", pack=" pack", insta="ffmpeg").items() if w in c), c); ran.append(k); calls.append(c)
    if k in broken: raise p.Stop("оборвалось")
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
accept(); go()
def meta(**k): m = json.loads((D / "film.json").read_text()); m.update(k); (D / "film.json").write_text(json.dumps(m))
meta(cover=3); ok("сменили обложку: повторяется только сдача", go() == 0 and ran == ["pack", "insta"])
meta(blender=["--w", 1080]); ok("сменили настройку Blender: новая съёмка, лист и просмотр", go() == 2 and ran == ["trid", "list"] and "--again" in calls[-2])
accept(); go(); meta(chetko_w=500); ok("сменили настройку чёткости: чёткость не пропускается", (go(), ran[:1])[1] == ["chetko"])
accept(); go(); (D / "assets/raboty").mkdir(); (D / "assets/raboty/IMG_1.JPG").write_bytes(b"1"); ok("новое фото в папке внутри assets: лист и просмотр", go() == 2 and ran == ["list"])
accept(); go(); meta(dlya_3d=["foto2.jpg"]); (D / "foto2.jpg").write_bytes(b"1"); go(); accept(); go(); (D / "foto2.jpg").write_bytes(b"2"); ok("сменили картинку для 3D: старый ролик не выдаётся за готовый", go() == 2 and ran == ["trid", "list"])
accept(); go(); (D / "src/blender.py").write_text("b = 2"); broken.append("trid"); first = go(); broken.clear(); again = "--again" in calls[-1]; second = go(); ok("оборванная съёмка 3D продолжается, а не начинается заново", first == 2 and again and second == 2 and ran == ["trid", "list"] and "--again" not in calls[-2])
accept(); go(); meta(chetko=["kadry/k1.jpg", "foto.jpg"]); (D / "kadry/k1.jpg").unlink(); (D / "kadry.lock").unlink(); ok("чёткость кадра, которого ещё нет: сначала рисуется кадр", (go(), ran[:2])[1] == ["kadry", "chetko"])
meta(chetko=["opechatka.jpg"]); ok("опечатка в имени фото: понятная остановка", go() == 2 and not ran); meta(chetko=["foto.jpg"]); go()
import agy_img; w = [[j["name"] for j in x] for x in agy_img.waves([{"name": "k2", "refs": ["k1.jpg"]}, {"name": "k1"}, {"name": "k3", "refs": ["k2.jpg"]}, {"name": "k4", "refs": ["base.jpg"]}])]
ok("заказ кадров идёт очередями: сначала образец, потом его правки", w == [["k1", "k4"], ["k2"], ["k3"]])
(D / "kadry/k1.jpg").write_bytes(b"podmena"); ok("подменённый кадр нейросети останавливает", go() == 2 and not ran)
sys.exit(f"Не прошло: {len(bad)}" if bad else 0)
