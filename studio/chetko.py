#!/usr/bin/env python3
"""Чёткость: старый или мелкий снимок в 3000+ точек без отправки в сеть. .venv/bin/python studio/chetko.py <куда> <файл...> [--w 900]
Кадр сначала уменьшается до --w по ширине (так уходит зернистость и мыло), потом Real-ESRGAN увеличивает вчетверо. Около минуты на снимок.
Готовое не делается заново, пока не изменится сам снимок или --w: отпечатки лежат рядом, в .chetko.json. Не вышло хоть одно: код 1."""
import hashlib, json, subprocess, sys, tempfile, time
from pathlib import Path
import cv2
A = sys.argv[1:]
if len(A) < 2: sys.exit(__doc__)
w = int(A[A.index("--w") + 1]) if "--w" in A else 900
if "--w" in A: del A[A.index("--w"):A.index("--w") + 2]
to, R = Path(A[0]), Path(__file__).resolve().parent.parent / "vendor/realesrgan"; to.mkdir(parents=True, exist_ok=True); book, bad = to / ".chetko.json", 0; done = json.loads(book.read_text()) if book.exists() else {}
for f in map(Path, A[1:]):
    out = to / f"{f.stem}.jpg"; key = f"{hashlib.sha256(f.read_bytes()).hexdigest()[:16]}-{w}" if f.is_file() else ""
    if out.exists() and key and done.get(f.stem) == key: continue
    i = cv2.imread(str(f)); t0 = time.time()
    if i is None: print("не открылся (нужен jpg или png):", f); bad += 1; continue
    if i.shape[1] > w: i = cv2.resize(i, (w, round(i.shape[0] * w / i.shape[1])), interpolation=cv2.INTER_AREA)
    with tempfile.TemporaryDirectory() as d:
        cv2.imwrite(d + "/a.png", i); r = subprocess.run([R / "realesrgan-ncnn-vulkan", "-i", d + "/a.png", "-o", d + "/b.png", "-n", "realesrgan-x4plus", "-s", "4", "-m", R / "models"], capture_output=True, text=True); o = cv2.imread(d + "/b.png")
    if o is None: print("не вышло", f, r.stderr[-200:]); bad += 1; continue
    cv2.imwrite(str(out), o, [cv2.IMWRITE_JPEG_QUALITY, 95]); done[f.stem] = key; book.write_text(json.dumps(done, indent=1)); print(f"{out.name} {o.shape[1]}x{o.shape[0]} {time.time() - t0:.0f} с", flush=True)
sys.exit(1 if bad else 0)
