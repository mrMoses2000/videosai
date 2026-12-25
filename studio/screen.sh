#!/bin/bash
# Запись экрана сайта или админки (tabretake) без записи за пределы студии.
#   screen.sh <команда tabretake> ...          например: screen.sh plan --url https://... --viewport 360x640 --out plan.json --json
#   screen.sh mp4 <папка записи> <файл.mp4>    превратить запись в чистый mp4 без надписей, 30 к/с
S="$(cd "$(dirname "$0")/.." && pwd)"; T="$S/vendor/tabretake"
export TABRETAKE_FFMPEG_PATH="$(command -v ffmpeg)" TABRETAKE_FFPROBE_PATH="$(command -v ffprobe)" PLAYWRIGHT_BROWSERS_PATH="$T/.pw-browsers" TABRETAKE_MEDIA_TIMEOUT_MS=900000
[ -d "$T/node_modules" ] || { echo "Сначала studio/setup.sh"; exit 2; }
if [ "$1" = mp4 ]; then
  read -r off dur size < <(node -e 'const r=JSON.parse(require("fs").readFileSync(process.argv[1]+"/record.json"));const v=r.config?.viewport||{width:360,height:640},s=r.config?.scale||1;console.log(r.videoOffset||0,r.duration,`${v.width*s}:${v.height*s}`)' "$2") || exit 1
  ffmpeg -v error -y -ss "$off" -i "$2/recording.webm" -t "$dur" -vf "fps=30,scale=$size:flags=lanczos,setsar=1" -an -c:v libx264 -preset medium -crf 16 -pix_fmt yuv420p "$3" && echo "$3  ($dur с, $size)"
  exit
fi
case "$1" in setup) echo "Не нужно: используется установленный Google Chrome"; exit 2;; plan|preview|record|run|capture) exec node "$T/bin/tabretake.mjs" "$@" --browser chrome;; *) exec node "$T/bin/tabretake.mjs" "$@";; esac
