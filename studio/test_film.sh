#!/bin/bash
# Проверка самого контроля: делает заведомо испорченные файлы и смотрит, что film.py их ловит. Идёт около 20 секунд.
F="$(cd "$(dirname "$0")" && pwd)/film.py"; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT; cd "$T" || exit 1; export FILMS_DIR="$T/films"
G="ffmpeg -v error -y"; N="testsrc2=s=1080x1920:r=30:d=6"; S="sine=f=300:d=6"; X="-c:v libx264 -preset ultrafast -c:a aac -shortest"
$G -f lavfi -i $N -f lavfi -i $S -af volume=2 $X -pix_fmt yuv420p good.mp4 & $G -f lavfi -i $N -f lavfi -i $S -vf "drawbox=enable='between(t,3,3.4)':color=black:t=fill" $X -pix_fmt yuv420p black.mp4 &
$G -f lavfi -i $N -f lavfi -i anullsrc=d=6 $X -pix_fmt yuv420p silent.mp4 & $G -f lavfi -i $N -an -c:v libx264 -preset ultrafast -pix_fmt yuv420p nosound.mp4 & wait
$G -f lavfi -i $N -f lavfi -i $S -vf "loop=60:1:20,trim=duration=6" $X -pix_fmt yuv420p still.mp4 & $G -f lavfi -i testsrc2=s=1920x1080:r=30:d=6 -f lavfi -i $S $X -pix_fmt yuv420p wide.mp4 &
$G -f lavfi -i $N -f lavfi -i $S $X -pix_fmt yuv444p 444.mp4 & wait
python3 -c "
import os;n=os.path.getsize('good.mp4');b=bytearray(open('good.mp4','rb').read());b[n//3:n//3+60000]=os.urandom(60000);open('broken.mp4','wb').write(b)"
bad=0; t(){ out=$("${@:4}" 2>&1); c=$?; if [ $c = "$2" ] && grep -q -- "$3" <<<"$out"; then echo "ок    $1"; else bad=1; echo "ОШИБКА $1: код $c, ждали $2 и «$3»"; echo "$out"; fi; }
t "хороший файл проходит" 0 "ТЕХНИЧЕСКИ ГОТОВ" python3 "$F" check good.mp4
t "чёрный кадр внутри" 1 "чёрный кадр" python3 "$F" check black.mp4
t "тишина" 1 "тишина" python3 "$F" check silent.mp4
t "нет звука" 1 "нет звуковой" python3 "$F" check nosound.mp4
t "застывшая картинка" 0 "картинка стоит" python3 "$F" check still.mp4
t "не тот формат пикселей" 1 "yuv420p, иначе" python3 "$F" check 444.mp4
t "битый файл" 1 "ошибки декодирования" python3 "$F" check broken.mp4
t "кириллица в имени папки" 2 "латинские" python3 "$F" new Проба
t "новый ролик" 0 "films/proba" python3 "$F" new proba --seconds 6
t "повторно не затирает" 2 "уже есть" python3 "$F" new proba
cp wide.mp4 films/proba/out/a.mp4; t "не тот размер" 1 "в задании 1080x1920" python3 "$F" check proba
sleep 1; cp good.mp4 films/proba/out/b.mp4; t "сдача без прав не собирается" 2 "ЗАПОЛНИТЬ" python3 "$F" pack proba
sed -i '' 's/ЗАПОЛНИТЬ/нет/' films/proba/rights.md; t "сдача собирается" 0 "пакет:" python3 "$F" pack proba
t "обложка за концом ролика" 2 "Обложка не получилась" python3 "$F" pack proba --cover 99
t "выравнивание громкости" 0 "цель -15" python3 "$F" loud good.mp4 loud.mp4
t "оригинал не перезаписывается" 2 "не перезаписывается" python3 "$F" loud good.mp4 good.mp4
exit $bad
