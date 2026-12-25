#!/usr/bin/env python3
"""Ищет личное в том, что попадёт в git: пути, почту, телефоны, ключи, фото и ролики, имена клиентов.

Репозиторий публичный, поэтому запускать перед каждым коммитом. Свой список слов (клиенты, фамилии) держать в lichnoe/slova.txt:
по одному на строку, сам он в git не попадает.
"""
import getpass
import re
import subprocess as sp
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = {
    "путь на чьём-то компьютере": r"/(?:Users|home)/(?!\.\.\.|<)[\w.-]+|~/(?:Documents|Desktop|Downloads)/\w[\w.-]*",
    "почта": r"[\w.+-]+@(?!example\.)[\w-]+\.(?!png|jpg|tsx?\b|js\b)[a-z]{2,}\b",
    "телефон": r"(?<![\d.])(?:\+7|8)[\s(-]*[79]\d\d[\s)-]*\d{3}[\s-]*\d\d[\s-]*\d\d(?!\d)",
    "ключ": r"\b(?:sk-[\w-]{20,}|AIza[\w-]{30,}|gh[pousr]_\w{30,}|github_pat_\w{20,}|hf_\w{30,}|xox[bap]-[\w-]{10,}|AKIA[A-Z0-9]{16})|-----BEGIN [A-Z ]*PRIVATE KEY",
}
FINE = {"+7 700 000 00 00", "git@github.com"}        # вымышленное и общеизвестное
MEDIA = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".mp4", ".mov", ".webm", ".wav", ".mp3", ".m4a", ".aac", ".psd", ".blend"}
words = ROOT / "lichnoe/slova.txt"
own = [w.strip() for w in words.read_text().splitlines() if w.strip() and w[0] != "#"] if words.exists() else []
own += [w for w in [getpass.getuser()] if len(w) > 5 and w not in ("runner", "vscode")]
if own:
    RULES["слово из личного списка"] = "|".join(map(re.escape, own))
files = sp.run(["git", "-C", str(ROOT), "ls-files", "-co", "--exclude-standard", "-z"], capture_output=True, text=True, check=True).stdout.split("\0")
bad, seen, size = [], 0, 0
for name in sorted(set(filter(None, files))):
    f = ROOT / name
    if f.is_symlink() or not f.is_file():
        continue
    seen += 1; size += f.stat().st_size
    if f.suffix.lower() in MEDIA:
        bad.append(f"{name}: картинки, звук и видео в git не кладём")
    if f.stat().st_size > 1_000_000:
        bad.append(f"{name}: {f.stat().st_size / 1e6:.1f} МБ, слишком большой")
    for what, rule in RULES.items():
        if re.search(rule, name, re.I if what.startswith("слово") else 0):
            bad.append(f"{name}: {what} в имени файла")
    try:
        text = f.read_text()
    except UnicodeDecodeError:
        continue
    for k, row in enumerate(text.splitlines(), 1):
        for what, rule in RULES.items():
            for m in re.finditer(rule, row, re.I if what.startswith("слово") else 0):
                if m[0] not in FINE:
                    bad.append(f"{name}:{k}: {what}: {m[0][:60]}")
print("\n".join(bad) or f"Личного не видно: файлов {seen}, {size / 1e6:.1f} МБ" + ("" if words.exists() else ". Своего списка слов нет: lichnoe/slova.txt"))
sys.exit(bool(bad))
