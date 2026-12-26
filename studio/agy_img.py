#!/usr/bin/env python3
"""Кадры от Nano Banana через agy. python3 studio/agy_img.py <папка> <заказ.json> [сколько сразу]

Заказ: [{"name": "kuhnya", "prompt": "...", "refs": ["base.jpg"], "aspect": "9:16"}, ...]. refs лежат в той же папке: кадр будет правкой первого из них.
Готовое не переделывается: чтобы переснять, удалите файл. Лимит agy общий для всех программ этого аккаунта Google, ниже порога RESERVE (в процентах) заказ не начинается.
Снимки клиентов и людей в refs не давать.
"""
import json, re, shutil, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BRAIN, RESERVE = Path.home() / ".gemini/antigravity-cli/brain", 35


def left():
    s = subprocess.run(["agy", "usage"], capture_output=True, text=True).stdout
    return min([int(x) for x in re.findall(r"(\d+)%", s)] or [0])


EMPTY = []          # у картинок свой лимит, меньше общего: процент из left() его не показывает


def one(folder, job):
    name, out = job["name"], folder / f"{job['name']}.jpg"
    if out.exists():
        return f"{name}: уже есть"
    refs = [str((folder / r).resolve()) for r in job.get("refs", [])]
    miss = [r for r in refs if not Path(r).exists()]
    if miss:
        return f"{name}: нет образца {miss}"
    tag, t0 = f"{name}_{int(time.time()) % 100000}", time.time()
    how = ("Pass these files as the reference images of the tool: " + ", ".join(refs) + ". " if refs else "")
    ask = (f"Call the generate_image tool exactly once (through the image-generator subagent if you do not have it yourself) with ImageName \"{tag}\" and AspectRatio \"{job.get('aspect', '9:16')}\". {how}"
           f"Pass the prompt below word for word, do not shorten or improve it. Run no commands, open no files, make no other pictures. Then answer with the path of the saved file only, or with the exact error text if the tool failed.\n\nPROMPT:\n{job['prompt']}")
    for turn in range(2):
        if EMPTY: return f"{name}: пропущен, лимит рисования кончился"
        r = subprocess.run(["agy", "-p", ask, "--model", "gemini-helium-low", "--mode", "accept-edits", "--print-timeout", "7m"], cwd=folder, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=480)
        got = sorted((p for p in BRAIN.glob(f"*/{tag}*") if p.suffix in (".jpg", ".png", ".jpeg", ".webp") and p.stat().st_mtime > t0 - 5), key=lambda p: p.stat().st_mtime)
        if got:
            shutil.copy2(got[-1], out)
            return f"{name}: готово за {time.time() - t0:.0f} с"
        q = re.search(r"quota will reset after (\w+)", r.stdout + r.stderr)
        if q or "RESOURCE_EXHAUSTED" in r.stdout + r.stderr: EMPTY.append(q[1] if q else "?"); return f"{name}: ЛИМИТ РИСОВАНИЯ КОНЧИЛСЯ, вернётся через {EMPTY[0]}"
    return f"{name}: НЕ ВЫШЛО"


def waves(jobs):
    """Очереди заказа: сначала кадры, которым не нужен ещё не нарисованный образец, потом правки этих кадров."""
    while jobs:
        names = {j["name"] for j in jobs}; now = [j for j in jobs if not names & {Path(r).stem for r in j.get("refs", [])}] or jobs
        yield now; jobs = [j for j in jobs if j not in now]


def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    folder, jobs = Path(sys.argv[1]).resolve(), json.loads(Path(sys.argv[2]).read_text())
    n = left()
    print(f"лимит agy: осталось {n}%", flush=True)
    if n < RESERVE:
        sys.exit(f"Мало лимита: осталось меньше {RESERVE}%, он оставлен другим программам этого аккаунта")
    with ThreadPoolExecutor(int(sys.argv[3]) if len(sys.argv) > 3 else 3) as pool:
        for now in waves(jobs):
            for r in pool.map(lambda j: one(folder, j), now): print(r, flush=True)
    print(f"лимит agy: осталось {left()}%")


if __name__ == "__main__":
    main()
