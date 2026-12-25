#!/bin/bash
# Ролик из настоящих страниц сайта или админки (Remotion). Ролик лежит в films/<имя>/src/index.tsx, композиция называется Film.
#   site.sh capture <имя>              снять страницы по src/pages.json
#   site.sh still   <имя> 30 90 200    кадры по номерам в work/
#   site.sh sheet   <имя>              24 кадра одним листом: work/list.jpg
#   site.sh render  <имя> [звук.wav]   готовый mp4 в out/. Без звука берёт work/music.wav
S="$(cd "$(dirname "$0")/.." && pwd)"; F="$S/films/$2"; P="$F/src"; R="$S/node_modules/.bin/remotion"
[ -x "$R" ] || { echo "Сначала studio/setup.sh"; exit 2; }
[ -f "$F/film.json" ] || { sed -n '2,7p' "$0"; exit 2; }
CH=(--browser-executable "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --chrome-mode chrome-for-testing --log error --public-dir "$P/public")
c=$1; n=$2; shift 2; cd "$S" || exit 1; mkdir -p "$P/public/fonts" "$F/work"; cp -n studio/fonts/Golos.ttf "$P/public/fonts/" 2>/dev/null
case $c in
  capture) node studio/site/capture.mjs "$P";;
  still) for f in "$@"; do "$R" still "$P/index.tsx" Film "$F/work/kadr-$f.png" --frame "$f" "${CH[@]}" && echo "$F/work/kadr-$f.png"; done;;
  sheet) "$R" render "$P/index.tsx" Film "$F/work/list.mp4" --scale 0.25 --concurrency 1 --crf 20 --muted "${CH[@]}" && D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$F/work/list.mp4") && ffmpeg -v error -y -i "$F/work/list.mp4" -vf "fps=24/$D,tile=8x3" -frames:v 1 -q:v 3 "$F/work/list.jpg" && echo "$F/work/list.jpg";;
  render) A="${1:-$F/work/music.wav}"; [ -f "$A" ] || { echo "Нет звука: $A"; exit 2; }
    grep -rniE 'shotcraft|vincentwei' "$P" --include='*.tsx' --include='*.ts' --include='*.json' && { echo "В исходниках чужая подпись, уберите её"; exit 1; }
    k=1; while [ -e "$F/out/$n-v$k.mp4" ]; do k=$((k+1)); done
    "$R" render "$P/index.tsx" Film "$F/work/picture.mp4" --concurrency "${WORKERS:-2}" --crf 14 --pixel-format yuv420p --color-space bt709 --muted "${CH[@]}" \
    && ffmpeg -v error -y -i "$F/work/picture.mp4" -i "$A" -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k -shortest "$F/work/master.mp4" \
    && python3 studio/film.py loud "$F/work/master.mp4" "$F/out/$n-v$k.mp4";;
  *) sed -n '2,7p' "$0"; exit 2;;
esac
