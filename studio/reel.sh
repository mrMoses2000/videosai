#!/bin/bash
# Говорящий человек на видео в готовый вертикальный ролик с субтитрами (ghost-editor + HyperFrames).
#   reel.sh prep   <имя> <видео>     1080x1920, 30 к/с, ровный голос: src/assets/talk.mp4
#   reel.sh words  <имя> [ru|kk|en]  слова со временем: src/build/words.whisper.json (нужна модель речи)
#   reel.sh face   <имя>             где лицо, чтобы субтитры его не закрыли
#   reel.sh build  <имя>             страница ролика по src/reel.json
#   reel.sh frames <имя> 1,5,9       кадры на этих секундах
#   reel.sh render <имя>             готовый mp4 в out/
S="$(cd "$(dirname "$0")/.." && pwd)"; G="$S/vendor/ghost-editor"; F="${FILMS_DIR:-$S/films}/$2"; P="$F/src"; HF="$S/node_modules/.bin/hyperframes"
MODEL="${WHISPER_MODEL:-$S/models/ggml-large-v3-turbo-q5_0.bin}"
export PATH="$S/.venv/bin:$PATH" MEDIA_PY="$S/.venv/bin/python" GHOST_EDITOR_SKILL="$G"
# Без телеметрии, самообновления, установки чужих скилов и отправки видео в Google.
export HYPERFRAMES_NO_TELEMETRY=1 DO_NOT_TRACK=1 HYPERFRAMES_NO_UPDATE_CHECK=1 HYPERFRAMES_NO_AUTO_INSTALL=1 HYPERFRAMES_SKIP_SKILLS=1
export HYPERFRAMES_FFMPEG_PATH="$G/scripts/hf_ffmpeg.sh"; unset GEMINI_API_KEY ELEVENLABS_API_KEY APIFY_TOKEN CONTENT TRACKER_WORK
CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"; export HYPERFRAMES_BROWSER_PATH="$CHROME" PRODUCER_HEADLESS_SHELL_PATH="$CHROME"
hf() { mkdir -p "$S/.cache/home"; HOME="$S/.cache/home" "$HF" "$@"; }      # иначе копии проекта клиента копятся в домашней папке
[ -x "$HF" ] || { echo "Сначала studio/setup.sh"; exit 2; }
[ -f "$F/film.json" ] || { sed -n '2,8p' "$0"; exit 2; }
c=$1; n=$2; shift 2; mkdir -p "$P/build" "$P/assets/fonts"
case $c in
  prep) [ -f "$1" ] || { echo "Нет видео: $1"; exit 2; }; bash "$G/scripts/prep.sh" "$1" "$P";;
  words) [ -f "$MODEL" ] || { echo "Нет модели речи: $MODEL. Скачать (574 МБ): studio/setup.sh speech"; exit 2; }
    ffmpeg -v error -y -i "$P/assets/talk.mp4" -vn -ac 1 -ar 16000 "$P/build/a16.wav" && whisper-cli -m "$MODEL" -l "${1:-ru}" -mc 0 -ml 1 -sow -oj -of "$P/build/wcpp" "$P/build/a16.wav" >/dev/null 2>"$F/work/whisper.log" \
    && python3 "$S/studio/words.py" "$P/build/wcpp.json" "$P/build/words.whisper.json";;
  face) python3 "$G/scripts/face_track.py" "$P/assets/talk.mp4" --out "$P/build/face.json";;
  build) cp "$S"/studio/fonts/golos-*.woff2 "$P/assets/fonts/" && node "$G/scripts/build.mjs" "$P" && cp "$S/node_modules/gsap/dist/gsap.min.js" "$P/assets/gsap.min.js" && python3 - "$P/index.html" <<'PY'
import re, sys
p = sys.argv[1]; s = open(p, encoding="utf-8").read()
s, a = re.subn(r"https://cdn\.jsdelivr\.net/npm/gsap@[\d.]+/dist/gsap\.min\.js", "assets/gsap.min.js", s)      # без интернета
s, b = re.subn(r"U\+0400-045F, U\+0490-0491, U\+04B0-04B1", "U+0400-052F", s)                                  # казахские буквы
s = s.replace("U+20AC, ", "U+20A0-20BF, ")                                                                     # тенге и рубль
open(p, "w", encoding="utf-8").write(s)
rest = sorted(set(re.findall(r"https?://[\w.-]+", s)) - {"http://www.w3.org"})
print(f"страница: своя анимационная библиотека {a}, казахские буквы {b}" + (f"; остались внешние адреса: {rest}" if rest else ""))
PY
    ;;
  frames) cd "$P" && hf snapshot --at "${1:-1}";;
  render) k=1; while [ -e "$F/out/$n-v$k.mp4" ]; do k=$((k+1)); done
    cd "$P" && hf lint && hf render --workers 1 --sdr --quiet -o "$F/work/picture.mp4" && python3 "$S/studio/film.py" loud "$F/work/picture.mp4" "$F/out/$n-v$k.mp4";;
  *) sed -n '2,8p' "$0"; exit 2;;
esac
