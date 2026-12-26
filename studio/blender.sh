#!/bin/bash
# Запускает сцену в Blender без окна: studio/blender.sh <сцена.py> [аргументы сцены]. Ошибка в сцене: код 1.
cd "$(dirname "$0")/.."; exec vendor/blender/Blender.app/Contents/MacOS/Blender -b --factory-startup -noaudio --python-exit-code 1 -P "$1" -- "${@:2}"
