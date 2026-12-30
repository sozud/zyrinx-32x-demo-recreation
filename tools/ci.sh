#!/bin/sh
# What GitHub does with every change (.github/workflows/build.yml): the build with the stand-ins, and every test that needs neither the tape, the film nor ares.
# In the container of the Dockerfile; it writes into build/, so use a clone:  docker run --rm -v "$PWD":/src demo32x sh tools/ci.sh
set -eu
step() { echo; echo "== $*"; }

step "the viewer and the stand-ins"; make
step "the soundtrack"; make sound
grep -q "using fallback textures" scenes/notice.txt; grep -q "using fallback voices" scenes/notice.txt
seconds=$(ffprobe -v error -show_entries format=duration -of csv=p=0 build/sound/song.wav); echo "song.wav: $seconds s"; [ "${seconds%.*}" -gt 280 ]

step "pictures of every scene, with the compiler's checks for memory and arithmetic"; make check
export UBSAN_OPTIONS=halt_on_error=1 ASAN_OPTIONS=detect_leaks=0
mkdir -p build/ci
for s in $(cat scenes/demo.txt); do
    times=$(awk '/^time/ { for (i = 1; i < 6; i++) printf "%.2f ", $2 + ($3 - $2) * i / 6; exit }' "scenes/$s.txt")
    ./build/demo-check --dump-smooth "scenes/$s.txt" "build/ci/$s.raw" $times > /dev/null
    ffmpeg -v error -y -f rawvideo -pix_fmt rgb24 -s 320x200 -i "build/ci/$s.raw" -vf tile=5x1 -frames:v 1 "build/ci/$s.png"; rm "build/ci/$s.raw"; echo "$s"
done
step "the 68000's music player against Furnace"; make -C m32x/sound check
step "the ROM's drawing against the viewer's, at every camera"; make -C m32x/port test
step "the ROM"; make rom; ls -l build/m32x/port/demo.32x
step "all good"
