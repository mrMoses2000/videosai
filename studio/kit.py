"""Набор для рисованных роликов: текст, фото, карточки, нажатия, переходы. Время в секундах, начало координат слева сверху.

Размер кадра и частота берутся из film.json ролика, папку ролика передаёт draw.py через переменную FILM.
"""
import json, math, os, re, sys
from functools import lru_cache
from pathlib import Path

STUDIO = Path(__file__).resolve().parent
ROOT = Path(os.environ["FILM"]).resolve()
sys.path.insert(0, str(STUDIO.parent / "vendor/cinetic/skills/cinetic-studio/scripts"))
import numpy as np
import skia as sk
import fx
import lettering as lt
import stage as st

META = json.loads((ROOT / "film.json").read_text())
W, H = (int(x) for x in META["size"].split("x"))
FPS = META.get("fps", 30)
FONT = str(STUDIO / "fonts/Golos.ttf")      # есть русские и казахские буквы, ₸ и €
A = ROOT / "assets"
TOP, BOTTOM = round(H * .12), round(H * .80)      # между ними слова не закроет интерфейс сторис

CUBIC = sk.SamplingOptions(sk.CubicResampler.Mitchell())
SOFT = sk.SamplingOptions(sk.FilterMode.kLinear, sk.MipmapMode.kLinear)

OVER = set()
clamp = lambda x, a=0.0, b=1.0: max(a, min(b, x))
mix = lambda a, b, p: a + (b - a) * p
trav, arr = st.travel, st.arrive


def snap(t):
    """Footage and engine frames stay whole while the shutter samples around them."""
    return round(t * FPS) / FPS


def ph(t, a, b):
    return clamp((t - a) / (b - a))


def pulse(t, at, up=0.08, down=0.22):
    """0-1-0 press gesture that peaks at `at`."""
    return ph(t, at - up, at) if t < at else 1 - trav(t, at, at + down)


def col(h, a=1.0):
    h = h.lstrip("#")
    return sk.Color4f(int(h[:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, clamp(a))


def paint(h, a=1.0, stroke=0, cap=True):
    p = sk.Paint(col(h, a) if isinstance(h, str) else h)
    p.setAntiAlias(True)
    if stroke:
        p.setStyle(sk.Paint.kStroke_Style)
        p.setStrokeWidth(stroke)
        if cap:
            p.setStrokeCap(sk.Paint.kRound_Cap)
            p.setStrokeJoin(sk.Paint.kRound_Join)
    return p


@lru_cache(4096)
def run(s, w=500, tr=0.0, tnum=False):
    return lt.shape(FONT, s, tracking=tr, axes={"wght": w}, features={"tnum": True} if tnum else None)


def width(s, size, w=500, tr=0.0, tnum=False):
    return run(s, w, tr, tnum).width(size)


@lru_cache(4096)
def _path(s, size, w, tr, tnum):
    return run(s, w, tr, tnum).place(size, 0, 0).path


def text(c, s, x, y, size, color, w=500, align=0.0, a=1.0, tr=0.0, tnum=False):
    if a <= 0.003 or not s.strip():
        return
    dx = x - align * width(s, size, w, tr, tnum)
    c.save(); c.translate(dx, y)
    c.drawPath(_path(s, size, w, tr, tnum), paint(color, a))
    c.restore()


def say(c, t, s, x, y, size, color, t0, t1=None, w=560, align=0.0, lead=1.12, gap=0.055, dur=0.42, tr=-0.012):
    """Lines whose words rise out of their own baseline, then leave upward."""
    k = 0
    for li, line in enumerate(s.split("\n")):
        left = x - align * width(line, size, w, tr)
        if left < 48 or left + width(line, size, w, tr) > W - 48: OVER.add((line, size))
        yy = y + li * size * lead
        x0 = x - align * width(line, size, w, tr)
        space = width("н н", size, w, tr) - width("нн", size, w, tr)
        for word in line.split(" "):
            ww = width(word, size, w, tr)
            p = arr(t, t0 + k * gap, t0 + k * gap + dur)
            q = trav(t, t1 + k * 0.018, t1 + k * 0.018 + 0.26) if t1 is not None else 0
            if p > 0 and q < 1:
                off = size * 1.12 * (1 - p) - size * 1.2 * q
                c.save()
                c.clipRect(sk.Rect.MakeLTRB(x0 - 12, yy - size * 0.98, x0 + ww + 12, yy + size * 0.3), True)
                text(c, word, x0, yy + off, size, color, w, tr=tr)
                c.restore()
            x0 += ww + space
            k += 1


@lru_cache(256)
def img(path):
    p = Path(path)
    p = p if p.is_absolute() else A / p
    im = sk.Image.open(str(p))
    return im.convert(alphaType=sk.kPremul_AlphaType, colorType=sk.kRGBA_8888_ColorType).withDefaultMipmaps()


def rrect(x, y, w, h, r):
    return sk.RRect.MakeRectXY(sk.Rect.MakeXYWH(x, y, w, h), r, r)


def box(c, x, y, w, h, r, color, a=1.0, shadow=0.0, sy=18, blur=34, stroke=0):
    if a <= 0.003:
        return
    if shadow:
        p = paint("#000000", shadow * a)
        p.setMaskFilter(sk.MaskFilter.MakeBlur(sk.kNormal_BlurStyle, blur))
        c.drawRRect(rrect(x, y + sy, w, h, r), p)
    c.drawRRect(rrect(x, y, w, h, r), paint(color, a, stroke))


def cover(c, im, x, y, w, h, zoom=1.0, fx=0.5, fy=0.5, r=0, a=1.0, sampling=SOFT):
    """Fill a window with an image without distortion. fx and fy choose the kept part."""
    if a <= 0.003:
        return
    s = max(w / im.width(), h / im.height()) * zoom
    sw, sh = w / s, h / s
    sx, sy = (im.width() - sw) * fx, (im.height() - sh) * fy
    c.save()
    if r:
        c.clipRRect(rrect(x, y, w, h, r), True)
    else:
        c.clipRect(sk.Rect.MakeXYWH(x, y, w, h), True)
    p = sk.Paint(AntiAlias=True)
    p.setAlphaf(a)
    c.drawImageRect(im, sk.Rect.MakeXYWH(sx, sy, sw, sh), sk.Rect.MakeXYWH(x, y, w, h), sampling, p)
    c.restore()


def numbered(folder):
    """Кадры папки work/<folder>: имя это номер кадра. Пробы, служебные записи и черновики не берутся."""
    return sorted(p for p in (ROOT / "work" / folder).glob("*.*") if p.stem.isdigit() and p.suffix.lower() in (".jpg", ".png"))


class Shots:
    """Кадры 3D с номерами по времени ролика. Нужного ещё нет или сцена стоит: берётся ближайший, поэтому сцены можно писать, пока идёт съёмка."""

    def __init__(self, folder, fps=30):
        self.files = {int(p.stem): str(p) for p in numbered(folder)}
        self.fps = fps
        if not self.files:
            raise FileNotFoundError(folder)

    def at(self, t):
        n = round(t * self.fps)
        return _still(self.files[min(self.files, key=lambda k: abs(k - n))])


class Clip:
    """Footage as numbered stills, read by film time so a shutter never samples a wrong frame."""

    def __init__(self, folder, fps=30):
        self.files = numbered(folder)
        self.fps = fps
        if not self.files:
            raise FileNotFoundError(folder)

    def at(self, t):
        return _still(str(self.files[int(clamp(math.floor(t * self.fps + 1e-6), 0, len(self.files) - 1))]))


@lru_cache(12)
def _still(path):
    return sk.Image.open(path).convert(alphaType=sk.kPremul_AlphaType, colorType=sk.kRGBA_8888_ColorType)


def shade(c, y0, y1, color, a0, a1):
    p = sk.Paint(Shader=sk.GradientShader.MakeLinear([sk.Point(0, y0), sk.Point(0, y1)],
                 [col(color, a0).toColor(), col(color, a1).toColor()]))
    c.drawRect(sk.Rect.MakeLTRB(0, min(y0, y1), W, max(y0, y1)), p)


def finger(c, x, y, t, at, color="#000000"):
    """A touch: the disc lands, the ring leaves on contact."""
    p = arr(t, at - 0.34, at - 0.02) * (1 - trav(t, at + 0.10, at + 0.32))
    if p > 0:
        r = mix(62, 36, p) - 7 * pulse(t, at)
        c.drawCircle(x, y, r, paint(color, 0.26 * p))
        c.drawCircle(x, y, r, paint("#ffffff", 0.85 * p, 4))
    q = ph(t, at, at + 0.42)
    if 0 < q < 1:
        c.drawCircle(x, y, 36 + 84 * arr(q, 0, 1), paint(color, 0.35 * (1 - q), 5))


def check(c, x, y, s, p, color, sw=7):
    if p <= 0:
        return
    path = sk.Path(); path.moveTo(x - s * .5, y); path.lineTo(x - s * .1, y + s * .38); path.lineTo(x + s * .58, y - s * .42)
    m = sk.PathMeasure(path, False); out = sk.Path(); m.getSegment(0, m.getLength() * p, out, True)
    c.drawPath(out, paint(color, 1, sw))


@lru_cache(64)
def _icon(kind):
    p = sk.Path()
    if kind == "wa":
        p.addCircle(0, 0, 1); q = sk.Path(); q.moveTo(-.98, .2); q.lineTo(-1.08, 1.08); q.lineTo(-.2, .98); q.close()
        p = sk.Op(p, q, sk.PathOp.kUnion_PathOp)
    else:
        p.moveTo(-1, .02); p.lineTo(1, -.82); p.lineTo(.62, .9); p.lineTo(.02, .42); p.lineTo(-.36, .84); p.lineTo(-.42, .26); p.close()
    return p


# Material Symbols "call", Apache 2.0
CALL = "M6.62 10.79c1.44 2.83 3.76 5.14 6.59 6.59l2.2-2.2c.27-.27.67-.36 1.02-.24 1.12.37 2.33.57 3.57.57.55 0 1 .45 1 1l0 3.49c0 .55-.45 1-1 1-9.39 0-17-7.61-17-17 0-.55.45-1 1-1h3.5c.55 0 1 .45 1 1 0 1.25.2 2.45.57 3.57.11.35.03.74-.25 1.02l-2.2 2.2z"


@lru_cache(1)
def _call():
    p = sk.Path()
    for op, args in re.findall(r"([Mclhz])([^Mclhz]*)", CALL):
        n = [float(v) for v in re.findall(r"-?(?:\d+\.\d+|\.\d+|\d+)", args)]
        if op == "M": p.moveTo(*n)
        elif op == "c": [p.rCubicTo(*n[k:k + 6]) for k in range(0, len(n), 6)]
        elif op == "l": p.rLineTo(*n)
        elif op == "h": p.rLineTo(n[0], 0)
        elif op == "z": p.close()
    return p


def handset(c, x, y, s, color, a=1.0):
    """A telephone receiver; s is half its height."""
    c.save(); c.translate(x, y); c.scale(s / 9, s / 9); c.translate(-12, -12); c.drawPath(_call(), paint(color, a)); c.restore()


class Reel:
    """Shots on one timeline. A shot is (start, draw(canvas, t), join); a join is (lead, seconds, ease, mixer) or None for a cut."""

    def __init__(self, shots):
        self.shots = [(at, scene(draw), join) for at, draw, join in shots]

    def __call__(self, t, i=0):
        for k in range(len(self.shots) - 1, -1, -1):
            at, now, join = self.shots[k]
            if join:
                a, d, ease, mixer = at - join[0], *join[1:]
                if t >= a + d: return now(t)
                if t >= a: return mixer(self.shots[k - 1][1](t), now(t), trav(t, a, a + d, ease))
            elif t >= at or k == 0:
                return now(t)


def icon(c, kind, x, y, s, color, a=1.0):
    c.save(); c.translate(x, y); c.scale(s, s); c.drawPath(_icon(kind), paint(color, a)); c.restore()


def mark(c, kind, x, y, disc, ink, a=1.0, r=52):
    """Round badge of a channel: a paper plane for Telegram, a screen for the web panel."""
    c.drawCircle(x, y, r, paint(disc, a)); k = r / 52
    if kind == "tg": return icon(c, "tg", x - 3 * k, y, 26 * k, ink, a)
    box(c, x - 27 * k, y - 22 * k, 54 * k, 37 * k, 6 * k, ink, a, stroke=6 * k); c.drawLine(x - 13 * k, y + 27 * k, x + 13 * k, y + 27 * k, paint(ink, a, 6 * k))


def scene(draw):
    """Turn draw(canvas, t) into the uint8 frame function that stage.render expects."""
    info = sk.ImageInfo.Make(W, H, sk.kRGBA_8888_ColorType, sk.kPremul_AlphaType)

    def frame(t, i=0):
        buf = np.zeros((H, W, 4), np.uint8)
        s = sk.Surface.MakeRasterDirect(info, buf)
        draw(s.getCanvas(), t)
        s.flushAndSubmit()
        return buf[:, :, :3].copy()

    return frame
