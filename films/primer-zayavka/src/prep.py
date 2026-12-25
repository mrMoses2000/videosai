"""Готовит материалы примера: камень, рамку телефона, три звука и «запись экрана». Всё рисуется и считается здесь, чужого нет.

.venv/bin/python films/primer-zayavka/src/prep.py      готовое не трогает, делает только недостающее
"""
import os
import sys
from pathlib import Path

FILM = Path(__file__).resolve().parent.parent
os.environ["FILM"] = str(FILM)
sys.path.insert(0, str(FILM.parent.parent / "studio"))
import cv2
import music
import soundfile
from kit import *

SR = music.SR


def canvas(w, h, draw, scale=1.0):
    buf = np.zeros((h, w, 4), np.uint8)
    s = sk.Surface.MakeRasterDirect(sk.ImageInfo.Make(w, h, sk.kRGBA_8888_ColorType, sk.kPremul_AlphaType), buf)
    c = s.getCanvas(); c.scale(scale, scale); draw(c); s.flushAndSubmit()
    return buf


def stone():
    """Светлый камень: крупные пятна, зерно, крапинки и тонкие прожилки."""
    w, h, r = 1080, 1920, np.random.default_rng(11)
    layer = lambda k: cv2.resize(r.normal(size=(h // k + 2, w // k + 2)).astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC)
    v = 1 + .020 * layer(240) + .014 * layer(60) + .010 * layer(14) + .016 * layer(2)
    veins = np.zeros((h, w), np.float32)
    for _ in range(26):
        p, a, pts = np.array([r.uniform(0, w), r.uniform(0, h)]), r.uniform(-1.0, .2), []
        for _ in range(r.integers(20, 70)):
            pts.append(p.copy()); a += r.normal() * .22; p += 9 * np.array([np.cos(a), np.sin(a)])
        cv2.polylines(veins, [np.int32(pts)], False, float(r.uniform(.3, 1)), 1, cv2.LINE_AA)
    for _ in range(420):
        cv2.circle(veins, (int(r.integers(w)), int(r.integers(h))), int(r.integers(1, 3)), float(r.uniform(-.7, .6)), -1, cv2.LINE_AA)
    v += .055 * cv2.GaussianBlur(veins, (0, 0), .8)
    cv2.imwrite(str(A / "stone.png"), np.clip(np.array([163, 176, 184], np.float32) * v[:, :, None], 0, 255).astype(np.uint8))


def phone():
    """Рамка 735 на 1508, стекло 671 на 1444 с отступом 32: эти числа знает scenes.py."""
    def draw(c):
        for x, y, h in ((0, 306, 160), (0, 526, 100), (727, 484, 100)):
            c.drawRRect(rrect(x, y, 8, h, 3), paint("#2b2c2e"))
        metal = sk.Paint(AntiAlias=True, Shader=sk.GradientShader.MakeLinear([sk.Point(0, 0), sk.Point(735, 1508)], [col(x).toColor() for x in ("#c9cacb", "#3a3b3d", "#77787a", "#2a2b2d", "#8c8d8f")]))
        c.drawRRect(rrect(4, 2, 727, 1504, 92), metal)
        c.drawRRect(rrect(9, 7, 717, 1494, 88), paint("#0a0a0b"))
        c.drawRRect(rrect(32, 32, 671, 1444, 62), paint("#ffffff"))
    cv2.imwrite(str(A / "phone.png"), cv2.cvtColor(canvas(735, 1508, draw), cv2.COLOR_RGBA2BGRA))


def save(name, x):
    x = np.concatenate([np.zeros(int(.01 * SR)), x]); soundfile.write(A / name, .7 * x / np.abs(x).max(), SR)


def tap():
    t = np.arange(int(.09 * SR)) / SR
    save("kasanie.wav", np.sin(2 * np.pi * 1150 * t) * np.exp(-t / .010) + .5 * np.sin(2 * np.pi * 310 * t) * np.exp(-t / .018))


def ready():
    a, b = music.note(79, .8, "mallet"), music.note(86, .8, "mallet"); k = int(.11 * SR); x = np.zeros(len(a) + k)
    x[:len(a)] += a; x[k:] += b
    save("gotovo.wav", x)


def whoosh():
    n = int(.9 * SR); t = np.linspace(0, 1, n)
    save("perehod.wav", (music.band(music.NOISE[:n], 250, 1400) + .5 * music.band(music.NOISE[n:2 * n], 1200, 5000) * t) * np.exp(-((t - .55) / .17) ** 2))


# ---------- «запись экрана»: страница 360 на 780, касания на 0.50, 1.44 и 2.38 секунды ----------
INK, SUB, BLUE, LINE = "#17191d", "#5b6068", "#1f49b6", "#dcd7cd"


def tone(a, b, p):
    f = lambda h: [int(h[k:k + 2], 16) for k in (1, 3, 5)]
    return "#" + "".join(f"{round(mix(x, y, p)):02x}" for x, y in zip(f(a), f(b)))


def button(c, x, y, w, h, on, left, right=None):
    box(c, x, y, w, h, 14, tone(LINE, BLUE, on)); box(c, x + 2, y + 2, w - 4, h - 4, 12, tone("#ffffff", "#eaf0ff", on)); ink = tone(INK, BLUE, on)
    if right:
        text(c, left, x + 18, y + h / 2 + 6, 18, ink); text(c, right, x + w - 18, y + h / 2 + 6, 18, ink, 600, align=1)
    else:
        text(c, left, x + w / 2, y + h / 2 + 6, 17, ink, align=.5)


def screen(c, t):
    c.clear(col("#f6f4f0")); one, two, sent = trav(t, .5, .72), trav(t, 1.44, 1.66), arr(t, 2.38, 2.78)
    text(c, "Химчистка мебели", 20, 78, 29, INK, 650, tr=-.02); text(c, "Приедем и почистим дома", 20, 107, 16, SUB); text(c, "Что почистить", 20, 151, 17, INK, 600)
    for k, (name, price) in enumerate((("Диван", "15 000 ₸"), ("Матрас", "10 000 ₸"), ("Кресло", "6 000 ₸"))): button(c, 20, 167 + 69 * k, 320, 60, one if k == 0 else 0, name, price)
    text(c, "Когда удобно", 20, 407, 17, INK, 600)
    for k, s in enumerate(("Завтра, 10:00", "Завтра, 14:00", "Пятница, 10:00", "Пятница, 14:00")): button(c, 20 + 164.5 * (k % 2), 422 + 64 * (k // 2), 155.5, 55, two if k == 0 else 0, s)
    box(c, 20, 695, 320, 65, 14, BLUE); text(c, "Отправить заявку", 180, 734, 19, "#ffffff", 650, align=.5)
    if sent > 0:
        c.drawRect(sk.Rect.MakeWH(360, 780), paint("#f6f4f0", sent)); c.translate(0, 26 * (1 - sent))
        c.drawCircle(64, 328, 38, paint("#1e8e5a", sent))
        if sent > .5: check(c, 64, 329, 26, 1, "#ffffff", 4.5)
        text(c, "Заявка принята", 26, 416, 29, INK, 650, a=sent, tr=-.02); text(c, "Диван, завтра в 10:00.", 26, 460, 19, "#4c535b", a=sent); text(c, "Мастер уже видит её.", 26, 486, 19, "#4c535b", a=sent)


def record():
    to = ROOT / "work/ekran"; to.mkdir(parents=True, exist_ok=True)
    for k in range(140):
        cv2.imwrite(str(to / f"{k + 1:05d}.jpg"), cv2.cvtColor(canvas(720, 1560, lambda c: screen(c, k / 30), 2), cv2.COLOR_RGBA2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])


if __name__ == "__main__":
    A.mkdir(exist_ok=True)
    for file, make in (("stone.png", stone), ("phone.png", phone), ("kasanie.wav", tap), ("gotovo.wav", ready), ("perehod.wav", whoosh)):
        if (A / file).exists(): print(f"есть     assets/{file}"); continue
        make(); print(f"сделано  assets/{file}")
    if len(list((ROOT / "work/ekran").glob("*.jpg"))) >= 140: print("есть     work/ekran")
    else: record(); print("сделано  work/ekran, 140 кадров")
