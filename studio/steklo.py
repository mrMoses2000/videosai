"""Стекло поверх готового кадра: рифлёное, матовое, тонированное. Нейросеть для этого не нужна, вид за стеклом остаётся тем же.

  from steklo import flute, matte, tint
  a = cv2.imread("kadry/k2.jpg").astype(np.float32)              # комната без перегородки или с прозрачным стеклом
  a[y0:y1, x0:x1] = flute(a[y0:y1], x0, x1, rib=12)              # полотно от x0 до x1, ребро 12 точек

Кадр числами от 0 до 255, дробными. Считать на кадре вдвое крупнее ролика: рёбра выйдут ровнее.
"""
import cv2, numpy as np


def flute(src, x0, x1, rib, m=3.2, phase=0., soft=2.2):
    """Рифлёное: каждое ребро это линза, в нём сжатый вид широкой полосы. m: насколько широкой. Вернёт столбцы x0..x1."""
    x = np.arange(x0, x1) + .5; v = 2 * (((x - phase) / rib) % 1.) - 1; g = np.sign(v) * (1 - np.sqrt(np.maximum(0, 1 - v ** 2 * .96)))          # у края ребра преломление сильнее
    sx = (x - v * rib / 2) + (.45 * v + g) * rib * m; b = cv2.GaussianBlur(src, (0, 0), soft, sigmaY=soft * .55); h = src.shape[0]
    f = cv2.remap(b, np.tile(sx.astype(np.float32), (h, 1)), np.tile(np.arange(h, dtype=np.float32)[:, None], (1, len(x))), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    gain = 1 - .13 * np.abs(v) ** 5 + .055 * np.exp(-((v + .55) / .16) ** 2); add = 9 * np.exp(-((v + .62) / .11) ** 2) + 4 * np.exp(-((v - .72) / .10) ** 2)
    return np.clip(f * gain[None, :, None] + add[None, :, None], 0, 255)


def matte(src, blur=20., milk=.25, white=(236, 238, 238)):
    """Матовое: контуры тают, свет остаётся. blur в точках кадра, milk: сколько молочного."""
    return np.clip(cv2.GaussianBlur(src, (0, 0), blur) * (1 - milk) + np.float32(white) * milk, 0, 255)


def tint(src, k=(.54, .52, .51), haze=4.):
    """Тонированное: темнее и чуть холоднее. k: доля света по каналам кадра (у cv2 порядок синий, зелёный, красный)."""
    return np.clip(src * np.float32(k) + haze, 0, 255)
