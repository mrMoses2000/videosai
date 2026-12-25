#!/usr/bin/env python3
"""Проверяет скилы и описания: шапка читается, каждый упомянутый файл, каждая ссылка и команда существуют."""
import re
import subprocess as sp
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CS, VS, L = ROOT / "vendor/cinetic/skills/cinetic-studio", ROOT / "vendor/video-shotcraft", ROOT / "vendor/lemo-opuscar"
bad = []
skills = sorted((ROOT / ".claude/skills").glob("*/SKILL.md"))
for f in skills:
    s, name = f.read_text(), f.parent.name
    m = re.match(r'---\nname: ([a-z0-9-]+)\ndescription: "([^"\n]{20,1024})"\n---\n', s)
    if not m or m[1] != name:
        bad.append(f"{name}: шапка")
    for doc in [f, *f.parent.glob("references/*.md")]:
        t = doc.read_text()
        for p in re.findall(r"(?<![\w/.])((?:vendor|studio|references|styles)/[\w./*-]+)", t):
            p = p.rstrip(".")
            if p == "studio/patches/" or "*" in p:
                continue
            if not any((b / p).exists() for b in (ROOT, f.parent, L)):
                bad.append(f"{name}: нет {p}")
        for sh, cmd in re.findall(r"studio/(\w+\.sh)\s+([a-z]\w*)", t):
            src = (ROOT / "studio" / sh).read_text()
            if sh not in ("screen.sh", "blender.sh") and not re.search(rf"\b{cmd}\)|= {cmd} \]", src):
                bad.append(f"{name}: {sh} не знает «{cmd}»")
        for cmd in re.findall(r"studio/film\.py ([a-z]+)", t):
            if f'add_parser("{cmd}")' not in (ROOT / "studio/film.py").read_text():
                bad.append(f"{name}: film.py не знает «{cmd}»")
        if "video-shotcraft" in t and name == "film-site":
            for c in ("paper-title-card", "row-embed", "card-stack", "before-after-slider-scrub", "line-carry-transition", "logo-shrink-wordmark-lockup"):
                if not list(VS.glob(f"demos/*/{c}*")):
                    bad.append(f"{name}: нет карточки {c}")
        if name == "film-style":
            for c in re.findall(r"^\| [^|]+ \| (.+) \|$", t, re.M):
                for st in re.findall(r"`([a-z-]+)`", c):
                    if not (L / "styles" / st / "STYLE.md").exists():
                        bad.append(f"{name}: нет стиля {st}")
if not (ROOT / ".agents/skills").is_symlink() or (ROOT / ".agents/skills").resolve() != (ROOT / ".claude/skills").resolve():
    bad.append("Codex не увидит скилы: ln -sfn ../.claude/skills .agents/skills")
for f in skills:
    if f"`{f.parent.name}`" not in (ROOT / "AGENTS.md").read_text():
        bad.append(f"AGENTS.md: в таблице нет скила {f.parent.name}")
slug = lambda h: re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-")
for doc in (ROOT / "README.md", ROOT / "AGENTS.md", *sorted((ROOT / "docs").glob("*.md"))):
    t, name = doc.read_text(), doc.name
    for link in re.findall(r"\]\(([^)\s]+)\)", t):
        if link.startswith("http"):
            continue
        path, _, part = link.partition("#")
        to = (doc.parent / path) if path else doc
        if not to.exists():
            bad.append(f"{name}: ссылка в никуда {link}")
        elif part and part not in [slug(h) for h in re.findall(r"^#+ (.+)$", to.read_text(), re.M)]:
            bad.append(f"{name}: нет раздела {link}")
    for p in re.findall(r"(?<![\w/.-])((?:studio|docs|films/primer-zayavka/src)/[\w./-]*\w)(?![\w<{*])", t):
        if not (ROOT / p).exists():
            bad.append(f"{name}: нет {p}")
    for cmd in re.findall(r"studio/film\.py ([a-z]+)", t):
        if f'add_parser("{cmd}")' not in (ROOT / "studio/film.py").read_text():
            bad.append(f"{name}: film.py не знает «{cmd}»")
    for cmd in re.findall(r"studio/setup\.sh ([a-z]+)", t):
        if f"  {cmd})" not in (ROOT / "studio/setup.sh").read_text():
            bad.append(f"{name}: setup.sh не знает «{cmd}»")
r = sp.run(["git", "-C", str(ROOT), "check-ignore", "-q", "vendor/cinetic"])
if r.returncode:
    bad.append("vendor/ не в .gitignore")
print("\n".join(dict.fromkeys(bad)) or f"Скилы в порядке: {len(skills)}")
sys.exit(bool(bad))
