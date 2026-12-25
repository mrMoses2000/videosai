#!/bin/bash
# Ставит всё, что нужно студии, внутрь этой папки: проекты нужных версий, Python и пакеты Node. Повторный запуск безопасен.
#   setup.sh            всё для обычных роликов
#   setup.sh blender    Blender для 3D (скачивается 360 МБ, на диске 1 ГБ)
#   setup.sh chetko     Real-ESRGAN: чёткость старых и мелких снимков (52 МБ)
#   setup.sh speech     модель речи Whisper large-v3-turbo (574 МБ), нужна только для субтитров к живой речи
# Что откуда берётся и какие версии: vendor.lock, proekty.json, requirements.txt здесь и package.json в корне.
set -e; cd "$(dirname "$0")/.."; mkdir -p vendor films
have() { command -v "$1" >/dev/null || { echo "Нет программы $1. $2"; exit 1; }; }
have python3 "Поставьте: brew install python@3.12"
field() { python3 -c 'import json,sys; print(next(p for p in json.load(open("studio/proekty.json"))["projects"] if p["id"]==sys.argv[1])[sys.argv[2]])' "$1" "$2"; }
same() { [ -f "$1" ] && [ "$(shasum -a 256 "$1" | cut -d' ' -f1)" = "$2" ]; }
# fetch <имя из proekty.json> <файл>: берёт файл и принимает его, только если отпечаток sha256 совпал
fetch() {
  local url sha; url=$(field "$1" url); sha=$(field "$1" sha256); same "$2" "$sha" && { echo "есть  $2, отпечаток совпал"; return; }
  mkdir -p "$(dirname "$2")"; echo "беру  $url"
  curl -fL --retry 8 --retry-all-errors -C - -o "$2.part" "$url"
  same "$2.part" "$sha" || { rm -f "$2.part"; echo "Отпечаток файла не совпал, файл не принят: $url"; exit 1; }
  mv "$2.part" "$2"
}
case "$1" in
  "") ;;
  speech)
    M=models/ggml-large-v3-turbo-q5_0.bin; fetch whisper-model $M; echo "готово  $M"
    command -v whisper-cli >/dev/null || echo "Ещё нужна программа распознавания: brew install whisper.cpp"; exit 0;;
  blender)
    [ "$(uname -sm)" = "Darwin arm64" ] || { echo "Закреплена сборка только для Mac с Apple Silicon"; exit 1; }
    A=vendor/blender/Blender.app; V=$(field blender version)
    now() { /usr/libexec/PlistBuddy -c "Print CFBundleShortVersionString" "$A/Contents/Info.plist" 2>/dev/null || true; }
    [ "$(now)" = "$V" ] && { echo "есть  Blender $V"; exit 0; }
    [ -e "$A" ] && { echo "В $A другая версия: $(now). Уберите папку сами и повторите"; exit 1; }
    fetch blender vendor/blender/b.dmg
    T=$(mktemp -d); trap 'hdiutil detach -quiet "$T" 2>/dev/null; rmdir "$T" 2>/dev/null' EXIT
    hdiutil attach -quiet -nobrowse -readonly -mountpoint "$T" vendor/blender/b.dmg
    rm -rf "$A.part"; ditto "$T/Blender.app" "$A.part"; mv "$A.part" "$A"
    [ "$(now)" = "$V" ] || { echo "Blender не распаковался"; exit 1; }
    echo "готово  Blender $V. Скачанный vendor/blender/b.dmg больше не нужен, его можно удалить"; exit 0;;
  chetko)
    [ "$(uname -s)" = Darwin ] || { echo "Закреплена сборка только для Mac"; exit 1; }
    D=vendor/realesrgan; [ -x $D/realesrgan-ncnn-vulkan ] && [ -f $D/models/realesrgan-x4plus.bin ] && [ -f $D/models/realesrgan-x4plus.param ] && { echo "есть  Real-ESRGAN"; exit 0; }
    fetch realesrgan $D/r.zip; unzip -qo $D/r.zip -d $D; chmod +x $D/realesrgan-ncnn-vulkan; echo "готово  Real-ESRGAN"; exit 0;;
  *) sed -n '2,6p' "$0"; exit 2;;
esac
for x in git ffmpeg ffprobe node npm; do have $x "Поставьте: brew install git ffmpeg node"; done
grep -v '^#' studio/vendor.lock | while read -r dir url sha; do
  [ -d "vendor/$dir/.git" ] || { git init -q "vendor/$dir"; git -C "vendor/$dir" remote add origin "$url"; }
  if [ "$(git -C "vendor/$dir" rev-parse -q --verify HEAD 2>/dev/null)" = "$sha" ]; then echo "есть  $dir"; continue; fi
  GIT_LFS_SKIP_SMUDGE=1 git -C "vendor/$dir" fetch -q --depth 1 origin "$sha"
  # снять свои исправления, иначе git не сменит версию изменённого файла
  for p in studio/patches/"$dir"-*.patch; do [ -f "$p" ] && git -C "vendor/$dir" apply --recount --reverse "$PWD/$p" 2>/dev/null; done || true
  git -C "vendor/$dir" checkout -q --detach "$sha" && echo "взят  $dir ${sha:0:8}"
done
# Наши исправления поверх чужого кода: studio/patches/<папка>-<что>.patch
for p in studio/patches/*.patch; do
  n=$(basename "$p"); for dir in vendor/*/; do d=$(basename "$dir"); case $n in "$d"-*)
    if git -C "$dir" apply --recount --reverse --check "$PWD/$p" 2>/dev/null; then echo "есть  исправление $n"
    elif git -C "$dir" apply --recount "$PWD/$p"; then echo "внесено исправление $n"
    else echo "Исправление $n не подходит к этой версии $d: разобраться до первого ролика"; exit 1; fi;; esac; done
done
PY=$(command -v python3.12 || command -v python3.13) || { echo "Нужен Python 3.12: brew install python@3.12"; exit 1; }
[ -x .venv/bin/python ] || "$PY" -m venv .venv
# Версии библиотек сверяются с requirements.txt: другая версия может нарисовать те же кадры чуть иначе
.venv/bin/python - <<'PY' || .venv/bin/pip install -q --disable-pip-version-check -r studio/requirements.txt
from importlib.metadata import PackageNotFoundError, version
rows = [r.split("==") for r in open("studio/requirements.txt").read().split("\n") if "==" in r]
try: raise SystemExit(any(version(n) != v for n, v in rows))
except PackageNotFoundError: raise SystemExit(1)
PY
.venv/bin/python -c "import numpy,scipy,skia,cv2,uharfbuzz; print('есть  Python и библиотеки рисования')"
# Соединение с npm здесь часто рвётся, поэтому повторов много и они короткие. Скрипты установки чужих пакетов не запускаются.
node_i() { for i in 1 2 3 4; do (cd "$1" && npm ci --include=optional --ignore-scripts --no-audit --no-fund --maxsockets 6 --fetch-retries 20 --fetch-retry-mintimeout 300 --fetch-retry-maxtimeout 2000 >/dev/null 2>&1) && return; done; echo "Не поставилось: $1"; exit 1; }
# npm ls замечает и отсутствие пакетов, и не ту версию
for d in . vendor/tabretake vendor/lemo-opuscar; do (cd "$d" && npm ls --depth=0 >/dev/null 2>&1) || node_i "$d"; echo "есть  пакеты Node в $d"; done
