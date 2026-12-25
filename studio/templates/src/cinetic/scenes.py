"""{{name}}: {{size}}, {{seconds}} с. Сцены рисуются функциями scene_*(c, t), склейки собирает film(t, i)."""
from kit import *
import music

SECONDS = {{seconds}}
S2, END = round(SECONDS * .4, 2), round(SECONDS * .72, 2)        # начала сцен
PAPER, INK, SUB, BLUE = "#f3f0ea", "#17191d", "#5b6068", "#1f49b6"
MUSIC = music.plan(SECONDS, [S2, END], bpm=100, tone="pluck")
CUTS = []
LEFT = 72


def scene_open(c, t):
    c.clear(col(PAPER))
    say(c, t, "Первая мысль\nв две строки", LEFT, TOP + 150, 112, INK, -.6)      # слова стоят уже в первом кадре: он станет обложкой
    say(c, t, "Одна строка пояснения", LEFT, TOP + 360, 46, SUB, -.4, w=460, tr=0)


def scene_show(c, t):
    c.clear(col(PAPER))
    say(c, t, "Что изменилось", LEFT, TOP + 120, 104, INK, S2 + .15)
    u = arr(t, S2 + .3, S2 + .9)
    box(c, LEFT, TOP + 240 + 60 * (1 - u), W - 2 * LEFT, 700, 28, "#ffffff", u, shadow=.16)
    # Настоящее фото: cover(c, img("foto.jpg"), LEFT, TOP + 240, W - 2 * LEFT, 700, r=28)


def scene_end(c, t):
    c.clear(col(BLUE))
    say(c, t, "Что сделать\nдальше", LEFT, TOP + 300, 120, "#ffffff", END + .15)
    say(c, t, "Телефон или адрес", LEFT, TOP + 560, 56, "#ffffff", END + .5, w=500)


OPEN, SHOW, LAST = scene(scene_open), scene(scene_show), scene(scene_end)


def film(t, i=0):
    for at, a, b in ((S2, OPEN, SHOW), (END, SHOW, LAST)):
        if at - .15 < t < at + .4:
            return fx.bands(a(t), b(t), trav(t, at - .15, at + .4, 1.5), cuts=(W // 3, 2 * W // 3), lag=.3, direction=[1, -1, 1], axis="y", blur=24)
    return LAST(t) if t >= END else SHOW(t) if t >= S2 else OPEN(t)
