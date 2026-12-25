#!/bin/bash
# Стилевые ролики (lemo-opuscar): страница films/<имя>/src/index.html с window.render(t) превращается в mp4.
#   style.sh still  <имя> 1.5 3          кадры в films/<имя>/src/stills
#   style.sh sheet  <имя>                все кадры из stills одним листом в work/list.jpg
#   style.sh read   <имя>                хватает ли времени прочитать текст (нужен window.TEXTS)
#   style.sh events <имя>                моменты для звуков в src/events.json (нужен window.EV)
#   style.sh render <имя> [звук.wav]     картинка, звук, готовый файл в out/. Без звука берёт work/music.wav
#   style.sh sign   <имя>                нет ли чужой подписи в исходниках ролика
S="$(cd "$(dirname "$0")/.." && pwd)"; L="$S/vendor/lemo-opuscar"; F="${FILMS_DIR:-$S/films}/$2"; P="$F/src"
export LEMO_OPUSCAR_HOME="$L" LEMO_FETCH=0 LEMO_COLOR=bt709 RENDER_SLOTS=1 PLAYWRIGHT_CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
[ -d "$L/node_modules" ] || { echo "Сначала studio/setup.sh"; exit 2; }
[ -f "$F/film.json" ] || { sed -n '2,9p' "$0"; exit 2; }
SIZE=$(node -p 'require(process.argv[1]).size' "$F/film.json"); FPS=$(node -p 'require(process.argv[1]).fps||30' "$F/film.json"); cd "$L" || exit 1; c=$1; n=$2; shift 2
sign() { ! grep -rniE 'lemo ?lab|opuscar|opus 5\.5' "$P" --include='*.js' --include='*.html' --include='*.json' --include='*.mjs'; }
case $c in
  still) node core/render/still.mjs "$P" "$@" --size "$SIZE";;
  sheet) "$S/.venv/bin/python" core/render/sheet.py "$F/work/list.jpg" "$P"/stills/t_*.jpg --cols 6 --w 270;;
  read) node core/render/readcheck.mjs "$P" --size "$SIZE";;
  events) node core/render/events.mjs "$P" --size "$SIZE";;
  sign) sign && echo "Чужой подписи нет";;
  render) A="${1:-$F/work/music.wav}"; [ -f "$A" ] || { echo "Нет звука: $A"; exit 2; }; sign || { echo "В исходниках чужая подпись, уберите её"; exit 1; }
    k=1; while [ -e "$F/out/$n-v$k.mp4" ]; do k=$((k+1)); done
    node core/render/video.mjs "$P" --size "$SIZE" --fps "$FPS" --workers "${WORKERS:-1}" --out "$F/work/picture.mp4" && sh core/render/mux.sh "$F/work/picture.mp4" "$A" "$F/out/$n-v$k.mp4" "$FPS" 0 && echo "$F/out/$n-v$k.mp4";;
  *) sed -n '2,9p' "$0"; exit 2;;
esac
