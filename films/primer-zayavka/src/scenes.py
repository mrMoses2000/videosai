"""Пример «Заявка ночью»: каменный стол, живая запись экрана в телефоне, карточка мастеру. Камера едет вниз по одному столу."""
from kit import *
import music

SECONDS, SAMPLES = 15, 8
PICK, CARD, LAST = 2.9, 9.0, 11.7                 # начала сцен
TAPS = (4.5, 5.7, 7.2)                            # касания в ролике
IN_CLIP = (.50, 1.44, 2.38)                       # когда экран ответил на них в записи
INK, SUB, BLUE, GREEN, WHITE = "#17191d", "#4c535b", "#1f49b6", "#1e8e5a", "#fcfcfa"
MUSIC = music.plan(SECONDS, [PICK, CARD, LAST], bpm=100, tone="mallet")
CUES = [("kasanie.wav", x, -13, "касание") for x in TAPS] + [("gotovo.wav", TAPS[2] + .35, -15, "заявка принята"), ("gotovo.wav", CARD + .75, -13, "пришла мастеру")] \
     + [("perehod.wav", PICK, -20, "камера", True), ("perehod.wav", LAST, -20, "камера", True)]
LEFT, screen = 72, Clip("ekran")
PW = 780; K = PW / 735; PH = 1508 * K; GX, GY, GW, GH = 32 * K, 32 * K, 671 * K, 1444 * K      # телефон и его стекло
PX = (W - PW) / 2
CAM = [(-9, 0, 0), (PICK - .35, H, .9), (LAST - .3, 2 * H, .9)]


def camera(t):
    y = 0
    for (a, to, d) in CAM[1:]: y = mix(y, to, trav(t, a, a + d))
    return y


def stone(c, y):
    im = img("stone.png")
    for k in range(int(y // H), int(y // H) + 2):
        c.save(); c.translate(0, k * H - y)
        if k % 2: c.translate(0, H); c.scale(1, -1)
        cover(c, im, 0, -1, W, H + 2); c.restore()
    shade(c, 0, H, "#ffffff", .34, .16)


def clip_time(t):
    ct = 0.
    for k, (f, r) in enumerate(zip(TAPS, IN_CLIP)):
        if t >= f: ct = min(r + t - f, IN_CLIP[k + 1] - .06 if k < 2 else 4.4)
    return ct


def phone_y(t):
    """Телефон въезжает, поднимается к кнопке отправки, потом уходит вниз."""
    y = mix(H + 160, 560, arr(t, PICK - .15, PICK + .75))
    y = mix(y, -10, trav(t, TAPS[1] + .45, TAPS[2] - .35))
    y = mix(y, 210, trav(t, TAPS[2] + .1, TAPS[2] + .9))
    return mix(y, H + 260, trav(t, CARD - .75, CARD + .05))


def phone(c, t):
    y = phone_y(t)
    if y > H + 150: return
    for off, bl, a in ((10, 7, .34), (46, 34, .26)):
        p = paint("#1e1a18", a); p.setMaskFilter(sk.MaskFilter.MakeBlur(sk.kNormal_BlurStyle, bl)); c.drawRRect(rrect(PX + 8 + off * .6, y + 8 + off * .8, PW - 16, PH - 16, 92), p)
    cover(c, img("phone.png"), PX, y, PW, PH)
    cover(c, screen.at(clip_time(snap(t))), PX + GX, y + GY, GW, GH, r=62, fy=0)
    c.drawCircle(W / 2, y + GY + 38, 13, paint("#000000"))
    s = GW / 360
    for at, (x, yy) in zip(TAPS, ((180, 197), (98, 449), (180, 727))): finger(c, PX + GX + x * s, y + GY + yy * s, t, at, BLUE if at != TAPS[2] else "#0b1f5c")


def card(c, t):
    """Сообщение мастеру: въезжает по столу справа, тень собирается под ним."""
    p = arr(t, CARD - .1, CARD + .5); q = 0
    if p <= 0: return
    y, x, w, h = 760, LEFT, W - 2 * LEFT, 560
    c.save(); c.translate(W / 2 + (W + 40) * (1 - p), y + h / 2); c.rotate(-1.2 + 5 * (1 - p)); c.scale(1 + .06 * (1 - p), 1 + .06 * (1 - p)); c.translate(-W / 2, -y - h / 2)
    pp = paint("#1e1a18", .30); pp.setMaskFilter(sk.MaskFilter.MakeBlur(sk.kNormal_BlurStyle, mix(44, 13, p))); c.drawRRect(rrect(x + mix(60, 9, p), y + mix(80, 13, p), w, h, 26), pp)
    box(c, x, y, w, h, 26, WHITE)
    a = 1; mark(c, "tg", x + 96, y + 98, "#2f9be0", "#ffffff", a, 50)
    text(c, "Новая заявка", x + 176, y + 92, 46, INK, 640, a=a); text(c, "сейчас", x + 176, y + 138, 34, SUB, 450, a=a)
    text(c, "Чистка дивана", x + 48, y + 278, 76, INK, 640, a=a, tr=-.015)
    text(c, "Завтра, 10:00", x + 48, y + 364, 56, INK, 480, a=a)
    c.drawLine(x + 48, y + 412, x + w - 48, y + 412, paint("#ddd8cf", a, 3))
    text(c, "15 000 ₸", x + 48, y + 498, 62, BLUE, 660, a=a)
    r = arr(t, CARD + 1.15, CARD + 1.5); k = pulse(t, CARD + 1.15)
    if r > 0: c.drawCircle(x + w - 96, y + 480, 42 * r + 6 * k, paint(GREEN)); check(c, x + w - 96, y + 480, 34, ph(t, CARD + 1.25, CARD + 1.6), "#ffffff", 8)
    c.restore()


def draw(c, t):
    y = camera(t); stone(c, y)
    c.save(); c.translate(0, -y)
    say(c, t, "23:40", LEFT, 730, 300, INK, -.7, w=640, tr=-.04)
    say(c, t, "Клиент хочет\nзаписаться,", LEFT, 930, 108, INK, -.6)
    say(c, t, "а звонить поздно", LEFT, 1180, 108, BLUE, .55)
    c.translate(0, H)
    say(c, t, "На сайте он сам\nвыбирает время", LEFT, 350, 112, INK, PICK + .1, TAPS[1] + .4)
    say(c, t, "Мастер видит\nзаявку сразу", LEFT, 400, 124, INK, CARD - .3)
    c.translate(0, H)
    say(c, t, "Сайт\nпринимает\nзаявки\nи ночью", LEFT, 560, 176, INK, LAST + .1, w=620, lead=1.06)
    say(c, t, "Это пример: услуги и цены вымышлены", LEFT, 1330, 44, SUB, LAST + .9, w=480, tr=0)
    c.restore()
    c.save(); c.translate(0, H * 1 - y if y > H else 0); card(c, t); c.restore()
    phone(c, t)


film = scene(draw)
