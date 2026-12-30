include config.mk
CFLAGS = -DOWNERS -O2 -g -std=gnu11 -Wall -Wno-missing-braces -Wno-initializer-overrides -Wno-override-init -Wno-parentheses -Wno-misleading-indentation -Wno-format-truncation -Wno-unknown-warning-option $(shell pkg-config --cflags sdl3)
SRC = src/main.c src/scene.c src/r3d.c src/voxel.c src/swirl.c src/mark.c src/textures.c src/trace.c
# make: the viewer, and stand-ins for the pictures that aren't there yet
all: build/demo pictures
pictures:
	@$(PYTHON) tools/placeholders.py
	@$(PYTHON) tools/notice.py
# make python: numpy, scipy and opencv in build/venv, which everything here then uses. For sound and tape
python:
	python3 -m venv build/venv && build/venv/bin/pip install -q -r tools/requirements.txt
# make sound: the soundtrack, from track.fur (your own version) or assets/track.fur
SONG = $(firstword $(wildcard track.fur) assets/track.fur)
sound: build/sound/song.wav
build/sound/song.wav: $(SONG) assets/cues.txt $(wildcard build/voices/*.wav) tools/fm/show_sound.py
	@$(PYTHON) -c "import numpy, scipy, cv2" 2>/dev/null || { echo "This needs numpy, scipy and opencv: run  make python  first (or set PYTHON in local.mk)"; exit 1; }
	$(PYTHON) tools/fm/show_sound.py $(SONG)
# make voices FILM="/path/to/your copy.mkv": the film's voice lines, for the soundtrack in place of the stand-ins
voices:
	@test -n "$(FILM)" || { echo 'make voices FILM="/path/to/your copy of the film"'; exit 1; }
	$(PYTHON) tools/voices.py "$(FILM)"
# make tape: the real pictures, from video/original_hirmu.wmv
tape: build/demo
	@$(PYTHON) -c "import numpy, scipy, cv2" 2>/dev/null || { echo "This needs numpy, scipy and opencv: run  make python  first (or set PYTHON in local.mk)"; exit 1; }
	$(PYTHON) tools/assets.py
	@$(PYTHON) tools/notice.py
# make rom: build/m32x/port/demo.32x.  make rom-check: every picture of it against the viewer's, in our ares
rom: pictures build/demo build/sound/song.wav
	$(MAKE) -C m32x/port demo
rom-check: pictures build/demo build/sound/song.wav
	$(MAKE) -C m32x/port check FLAGS="--timed"
# make format: all C and Python as .clang-format and ruff.toml say. Made with clang-format 18.1.8 and ruff 0.17.8; others may differ in places
CLANG_FORMAT = clang-format
RUFF         = ruff
format:
	git ls-files '*.c' '*.h' '*.cpp' | xargs $(CLANG_FORMAT) -i
	$(RUFF) format -q .
# make docs: the pictures and tables of TECHNICAL.md
docs: build/demo
	$(PYTHON) tools/writeup.py
.PHONY: docs format all pictures python sound voices tape rom rom-check check
build/demo: $(SRC) src/mark.h src/trace.h src/r3d.h src/tint.h src/wall.h src/scene.h src/titlefont.h src/ending.h
	@mkdir -p build
	$(CC) $(CFLAGS) -o $@ $(SRC) $(shell pkg-config --libs sdl3) -lm
check: src/*.c src/*.h
	$(CC) $(CFLAGS) -fsanitize=address,undefined -fno-sanitize=shift-base -o build/demo-check $(SRC) $(shell pkg-config --libs sdl3) -lm
build/fit-tool: src/fit.c src/scene.c src/r3d.c src/voxel.c src/swirl.c src/r3d.h src/tint.h src/wall.h src/scene.h src/titlefont.h src/ending.h
	@mkdir -p build/fit
	$(CC) $(CFLAGS) -UOWNERS -O3 -o $@ src/fit.c src/scene.c src/r3d.c src/voxel.c src/swirl.c -lm
