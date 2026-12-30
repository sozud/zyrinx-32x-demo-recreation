# The demo for the 32X.  make -C m32x/port [SCENES="world night"]  builds build/m32x/port/demo.32x,  make -C m32x/port check  runs it
# without a window and compares every picture with build/demo's.
# NOTICE: a card first, if anything in this build is a stand-in; the first scene after it starts the song
NOTICE := $(shell python3 -I ../../tools/notice.py 2>/dev/null; test -f ../../scenes/notice.txt && echo notice)
SCENES = $(NOTICE) opening intro zyrinx card1 world card2 island card3 canyonp night swirl hall corridor lemon voxel sega
WORLDS = opening world island canyonp night hall corridor # those that `test` is about: all of kind world
# the song along the tape, tools/fm/show_sound.py makes it from track.fur; START: the song's ticks before it begins, the pictures start at 6 s of the tape
SONG   = $(abspath ../../build/sound/laid_out.fur)
START  = 62
WAITS  = $(if $(filter notice,$(SCENES)),-DNOTICE)
# after the last scene: fade: dark until the music has faded out, then Start begins again; loop: pictures and music begin again at once
ENDING = fade
FADE   = $(if $(filter fade,$(ENDING)),9318,0)# the song's tick at 281.93 s of the tape, where src/ending.h begins to fade
OUT    = ../../build/m32x
O      = $(OUT)/port
S      = $(abspath $(OUT))/sound
include ../../config.mk
FLAGS  =
# 1 to 8: something goes wrong a few seconds into a scene, to see the screen of crash68.c. Main SH-2: 1 illegal instruction, 2 address error, 4 hangs;
# second: 3 illegal instruction, 5 hangs, 8 loses its stack; 68000: 6 address error, 7 illegal instruction
# 9: nothing to see; mistakes that only ares-headless --checks lists
TESTCRASH = 0
EXTRA  =
# 1: before the show every scene draws one picture, which must be the PC's, and three drums are to be heard; 0: straight to the show
SELFTEST = 1
HOT    =                        # more options for render.c
SRC    = ../../src
CFLAGS = -m2 -mb -O2 -std=gnu11 -Wall -Wno-missing-braces -Wno-unused-function -Wno-override-init -ffreestanding -fno-common -fomit-frame-pointer -fno-tree-loop-distribute-patterns \
         -ffunction-sections -fdata-sections -DTESTCRASH=$(TESTCRASH) $(if $(filter 1,$(SELFTEST)),-DSELFTEST) $(WAITS) $(if $(filter loop,$(ENDING)),-DLOOPS) -I$(O) -I. -idirafter nolib $(EXTRA)

demo: $(O)/demo.32x
check: $(O)/demo.32x
	ENDING=$(ENDING) SEGA_LIBS=$(SEGA_LIBS) python3 -I compare.py $(ARES) $(O) $(SEGA_SH)nm "$(SCENES)" $(FLAGS)
# fast.h against src/r3d.c, on the PC, at every camera
test: $(O)/convert test.c fast.h cells.h
	cc -O2 -g -std=gnu11 -Wall -Wno-missing-braces -Wno-parentheses -Wno-misleading-indentation -Wno-format-truncation -Wno-unknown-warning-option -Wno-unused-function -Wno-initializer-overrides -fsanitize=address,undefined -fno-sanitize=shift -o $(O)/test test.c $(SRC)/voxel.c $(SRC)/swirl.c -lm
	cd ../.. && $(abspath $(O))/test $(WORLDS)
.PHONY: demo check test FORCE
.DELETE_ON_ERROR:
$(O):
	mkdir -p $@
$(S)/player.bin: FORCE
	@$(MAKE) -s -C ../sound O=$(S) SONG=$(SONG) START=$(START) FADE=$(FADE) EXTRA="-DTESTCRASH=$(TESTCRASH) $(WAITS)"
# the screen that says where the demo has stopped
$(O)/letters.bin: letters.c $(SRC)/r3d.c | $(O)
	cc -std=gnu11 -w -o $(O)/letters letters.c $(SRC)/r3d.c -lm
	$(O)/letters > $@
$(O)/build.h: FORCE | $(O)
	@n=$$(git rev-parse --short HEAD)$$(git diff --quiet HEAD -- ../.. || echo +); l=$$(for s in $(SCENES); do printf '"%s\\0" ' $$(echo $$s | tr a-z A-Z); done); \
	t=$$(printf '#define BUILD "%s"\n#define SCENES %s' "$$n" "$$l"); printf '%s\n' "$$t" | cmp -s - $@ || printf '%s\n' "$$t" > $@
$(O)/crash68.o: crash68.c steps.h $(O)/build.h
	$(M68)gcc -m68000 -Os -std=gnu11 -Wall -ffreestanding -fomit-frame-pointer -fno-common -fno-jump-tables -fno-tree-loop-distribute-patterns -mpcrel -include $(O)/build.h -c -o $@ $<
$(O)/crash.o: crash.c steps.h $(O)/flags
	$(SH)gcc $(CFLAGS) -Os -fno-jump-tables -c -o $@ $<
# the page after the last scene: how fast it was
$(O)/rates.h: rates.py rates.txt $(O)/limits.h
	python3 -I rates.py $(O) $(SCENES) > $@
$(O)/report.o: report.c report.h rom.h $(O)/build.h $(O)/rates.h $(O)/flags
	$(SH)gcc $(CFLAGS) -Os -fno-jump-tables -include $(O)/build.h -include $(O)/rates.h -c -o $@ $<
# ../timing.c, for after the report: the same source, in one object with names of its own
$(O)/timing.o: ../timing.c ../kernels.s $(O)/flags
	$(SH)gcc -m2 -mb -O2 -std=gnu99 -Wall -ffreestanding -fno-common -fomit-frame-pointer -fno-tree-loop-distribute-patterns -DPORT -c -o $(O)/timing_c.o ../timing.c
	$(SH)as --big -o $(O)/kernels.o ../kernels.s
	$(SH)ld -r -o $@ $(O)/timing_c.o $(O)/kernels.o
	$(SH)objcopy --redefine-sym _main=_timing_main --redefine-sym _slave=_timing_slave --keep-global-symbol=_timing_main --keep-global-symbol=_timing_slave $@
$(O)/crashs.o: crash.s | $(O)
	$(SH)as --isa=sh2 --big -o $@ $<
$(O)/boot68.bin: boot68.s ../timing68.i ../sega/security.bin $(S)/player.bin $(O)/letters.bin $(O)/crash68.o
	$(M68)as -m68000 -I .. -I ../sega -I $(O) -I $(S) -o $(O)/boot68.o boot68.s
	$(M68)ld -Ttext 0 --oformat binary -o $@ $(O)/boot68.o $(O)/crash68.o
$(O)/boot.o: boot.s $(O)/boot68.bin
	$(SH)as --isa=sh2 --big -I $(O) -o $@ boot.s
$(O)/divide.o: divide.s | $(O)
	$(SH)as --isa=sh2 --big -o $@ $<
# the list of scenes: written again only when it changes
$(O)/list: FORCE | $(O)
	@echo "$(SCENES)" | cmp -s - $@ || echo "$(SCENES)" > $@
$(O)/convert: convert.c extra.c extra.h rom.h cells.h $(wildcard $(SRC)/*.c $(SRC)/*.h) | $(O)
	cc -O2 -std=gnu11 -Wall -Wno-missing-braces -Wno-parentheses -Wno-misleading-indentation -Wno-format-truncation -Wno-unknown-warning-option -Wno-initializer-overrides -Wno-unused-function $(if $(filter loop,$(ENDING)),-DLOOPS) -o $@ convert.c extra.c -lm
$(O)/limits.h: room.txt $(O)/convert $(O)/list $(foreach s,$(SCENES),$(wildcard ../../scenes/$(s).txt ../../scenes/$(s).path ../../scenes/$(s).keys)) $(wildcard ../../build/stills/*.raw ../../build/voxel/*.bin)
	cd ../.. && $(abspath $(O))/convert $(abspath $(O)) $(SCENES)
$(O)/scenes.s: Makefile $(O)/limits.h
	@{ printf '\t.section .scenes, "a"\n\t.align 4\n\t.global _scenes, _sine\n_scenes:\n'; for s in $(SCENES); do printf '\t.long %s\n' $$s; done; printf '\t.long 0\n\t.align 4\n_sine: .incbin "sine.bin"\n'; \
	for s in $(SCENES); do printf '\t.align 4\n%s: .incbin "%s.bin"\n' $$s $$s; done; \
	printf '\t.global _smallfont\n_smallfont: .incbin "letters.bin"\n'; \
	printf '\t.section .scenes, "a"\n\t.align 4\n\t.global _drumset\n_drumset: .incbin "$(S)/drums.bin"\n\t.long 0\n'; printf '\t.section .map, "a"\n\t.global _landscape\n_landscape:\n'; case " $(SCENES) " in *" voxel "*) printf '\t.incbin "voxel.map"\n';; esac; } > $@
$(O)/scenes.o: $(O)/scenes.s $(S)/player.bin $(O)/letters.bin
	$(SH)as --isa=sh2 --big -I $(O) -o $@ $<
$(O)/flags: FORCE | $(O)
	@echo '$(CFLAGS) $(HOT)' | cmp -s - $@ || echo '$(CFLAGS) $(HOT)' > $@
$(O)/render%.o: Makefile render.c $(O)/flags fast.h m32x.h rom.h $(SRC)/r3d.c $(SRC)/r3d.h $(SRC)/wall.h $(SRC)/tint.h $(O)/limits.h
	$(SH)gcc $(CFLAGS) $(HOT) -DCPU=$* -DRENDER=render$* -c -o $@ render.c
	$(SH)objcopy --keep-global-symbol=_render$* --keep-global-symbol=_fillsky --keep-global-symbol=_skyfrom --keep-global-symbol=_eL --keep-global-symbol=_eR --keep-global-symbol=_tintL --keep-global-symbol=_tintR $@
# the self-test: what the PC draws
$(O)/golden.h: golden.py $(O)/limits.h ../../build/demo
	ENDING=$(ENDING) python3 -I golden.py $(O) $(SCENES) > $@
$(O)/main.o: Makefile main.c part.h report.h $(O)/golden.h $(O)/flags m32x.h rom.h $(SRC)/r3d.h $(SRC)/wall.h $(SRC)/tint.h $(O)/limits.h
	$(SH)gcc $(CFLAGS) -Os -include $(O)/golden.h -c -o $@ main.c
$(O)/drums.o: drums.c m32x.h $(O)/flags $(O)/limits.h
	$(SH)gcc $(CFLAGS) -c -o $@ $<
$(O)/mix.o: mix.s | $(O)
	$(SH)as --isa=sh2 --big -o $@ $<
$(O)/poly.o: ../loops/poly.s ../loops/fill.i | $(O)
	$(SH)as --isa=sh2 --big -I ../loops -o $@ $<
# only in SDRAM while their scenes are on, see port.ld
PARTS = $(O)/landpart.o $(O)/landc.o $(O)/land.o $(O)/swirlpart.o $(O)/swirlc.o $(O)/swirl.o
$(O)/%part.o: %part.c part.h rom.h ../loops/loops.h ../loops/voxel.h ../loops/swirl.h $(O)/flags $(O)/limits.h
	$(SH)gcc $(CFLAGS) -c -o $@ $<
$(O)/landc.o: ../loops/voxel.c ../loops/voxel.h ../loops/loops.h $(O)/flags
	$(SH)gcc $(filter-out -I.,$(CFLAGS)) -I../loops -c -o $@ $<
$(O)/land.o: ../loops/voxel.s | $(O)
	$(SH)as --isa=sh2 --big -o $@ $<
$(O)/swirl.o: ../loops/swirl.s | $(O)
	$(SH)as --isa=sh2 --big -o $@ $<
# 255 on the screen is black, see swirlpart.c
$(O)/swirlc.o: ../loops/swirl.c ../loops/swirl.h ../loops/loops.h $(O)/flags
	sed 's/\*q = v;/*q = v - (v == 255);/' $< > $(O)/swirl_port.c; test $$(grep -c 'v - (v == 255)' $(O)/swirl_port.c) = 1
	$(SH)gcc $(filter-out -I.,$(CFLAGS)) -I../loops -c -o $@ $(O)/swirl_port.c
$(O)/tint.o: ../loops/tint.s | $(O)
	$(SH)as --isa=sh2 --big -o $@ $<
$(O)/fill.o: ../loops/fill.s ../loops/fill.i | $(O)
	$(SH)as --isa=sh2 --big -I ../loops -o $@ $<
$(O)/fillc.o: ../loops/fill.c ../loops/loops.h $(O)/flags
	$(SH)gcc $(filter-out -I.,$(CFLAGS)) -I../loops -c -o $@ $<
$(O)/demo.elf: $(O)/boot.o $(O)/crashs.o $(O)/crash.o $(O)/report.o $(if $(filter 1,$(SELFTEST)),$(O)/timing.o) $(O)/main.o $(O)/render0.o $(O)/render1.o $(O)/drums.o $(O)/mix.o $(O)/poly.o $(O)/fill.o $(O)/tint.o $(O)/fillc.o $(O)/divide.o $(PARTS) $(O)/scenes.o port.ld
	$(SH)gcc -nostdlib -Wl,-T,port.ld -Wl,--no-check-sections -Wl,--gc-sections -Wl,-Map,$(O)/demo.map -o $@ $(filter %.o,$^) -lgcc
$(O)/demo.32x: $(O)/demo.elf
	$(SH)objcopy -O binary $< $@
	python3 -I ../pad.py $@
	@$(SH)size -A $< | awk '{s[$$1]=$$2} END{n=s[".data"]+s[".bss"]; printf "SDRAM: %d code and variables + %d the renderer\047s lists, or %d for the landscape, or %d for the swirl, of 253952 (and 8192 of stacks)\n", n, s[".world"], s[".land"], s[".swirl"]}'
