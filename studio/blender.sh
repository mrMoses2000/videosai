#!/bin/bash
# Запускает сцену в Blender без окна: studio/blender.sh <сцена.py> [аргументы сцены]
cd "$(dirname "$0")/.."; exec vendor/blender/Blender.app/Contents/MacOS/Blender -b --factory-startup -noaudio -P "$1" -- "${@:2}"
