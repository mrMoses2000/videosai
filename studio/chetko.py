#!/usr/bin/env python3
"""Чёткость: старый или мелкий снимок в 3000+ точек без отправки в сеть. .venv/bin/python studio/chetko.py <куда> <файл...> [--w 900]
Кадр сначала уменьшается до --w по ширине (так уходит зернистость и мыло), потом Real-ESRGAN увеличивает вчетверо. Около минуты на снимок."""
import subprocess, sys, tempfile, time
from pathlib import Path
import cv2
A = sys.argv[1:]; w = int(A[A.index("--w") + 1]) if "--w" in A else 900
if "--w" in A: del A[A.index("--w"):A.index("--w") + 2]
to, R = Path(A[0]), Path(__file__).resolve().parent.parent / "vendor/realesrgan"; to.mkdir(parents=True, exist_ok=True)
for f in map(Path, A[1:]):
    out = to / f"{f.stem}.jpg"
    if out.exists() and out.stat().st_mtime > f.stat().st_mtime: continue
    i = cv2.imread(str(f)); t0 = time.time()
    if i is None: print("не открылся", f); continue
    if i.shape[1] > w: i = cv2.resize(i, (w, round(i.shape[0] * w / i.shape[1])), interpolation=cv2.INTER_AREA)
    with tempfile.TemporaryDirectory() as d:
        cv2.imwrite(d + "/a.png", i); r = subprocess.run([R / "realesrgan-ncnn-vulkan", "-i", d + "/a.png", "-o", d + "/b.png", "-n", "realesrgan-x4plus", "-s", "4", "-m", R / "models"], capture_output=True, text=True); o = cv2.imread(d + "/b.png")
    if o is None: print("не вышло", f, r.stderr[-200:]); continue
    cv2.imwrite(str(out), o, [cv2.IMWRITE_JPEG_QUALITY, 95]); print(f"{out.name} {o.shape[1]}x{o.shape[0]} {time.time() - t0:.0f} с", flush=True)
