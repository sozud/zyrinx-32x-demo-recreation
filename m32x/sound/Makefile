# The music for the 32X version: the player and a song for the 68000's RAM.  make -C m32x/sound [SONG=...]  builds build/m32x/sound/player.bin, which
# m32x/port puts into its ROM;  make -C m32x/sound check  compares the player, built for the PC, with Furnace's own export of the song;
# make -C m32x/sound random  does the same with 20 songs of random notes and effects.
SONG    = $(abspath ../../build/sound/laid_out.fur)
O       = $(abspath ../../build/m32x)/sound
include ../../config.mk
CFLAGS  = -std=gnu11 -Wall
EXTRA   =
START   = 0# ticks of the song before it begins; 62 with build/sound/laid_out.fur: the ROM starts at 6 s of the tape, that song at 7.84 s
FADE    = 0# the tick of the song from which the music fades out, 6 bars long; 0: never
player: $(O)/player.bin
.PHONY: player check random FORCE
.DELETE_ON_ERROR:
$(O):
	mkdir -p $@
$(O)/setting: FORCE | $(O)
	@echo '$(SONG) $(EXTRA) $(START) $(FADE)' | cmp -s - $@ || echo '$(SONG) $(EXTRA) $(START) $(FADE)' > $@
$(O)/song.bin: $(SONG) song.py $(O)/setting
	python3 -I song.py $< $@
$(O)/%.o: %.c song.h Makefile $(O)/setting
	$(M68)gcc -m68000 -O2 $(CFLAGS) -ffreestanding -fomit-frame-pointer -DSTART=$(START) -DFADE=$(FADE) $(EXTRA) -c -o $@ $<
$(O)/start.o: start.s Makefile $(O)/song.bin
	$(M68)as -m68000 -I $(O) -o $@ $<
$(O)/divide68.o: divide68.s Makefile | $(O)
	$(M68)as -m68000 -o $@ $<
$(O)/player.elf: $(O)/start.o $(O)/main68.o $(O)/play.o $(O)/divide68.o player.ld
	$(M68)gcc -m68000 -nostdlib -Wl,-T,player.ld -o $@ $(filter %.o,$^)
	@$(M68)size -A $@ | awk '/^.text|^.bss/ {n+=$$2} END{printf "RAM of the 68000: %d bytes of 65536 for the player and its song\n", n}'
$(O)/player.bin: $(O)/player.elf
	$(M68)objcopy -O binary $< $@
# on the PC
$(O)/pc.bin: $(SONG) song.py $(O)/setting
	python3 -I song.py $< $@ little
$(O)/pc: pc.c play.c song.h $(O)/pc.bin
	printf '.globl _song, song\n.p2align 4\n_song:\nsong: .incbin "$(O)/pc.bin"\n' > $(O)/pc.s
	cc -g $(CFLAGS) -fsanitize=address,undefined -o $@ pc.c play.c $(O)/pc.s
# from a copy: Furnace never opens the song itself
$(O)/furnace.vgm: $(SONG) $(O)/setting
	cp $< $(O)/export.fur
	$(FURNACE) -console -vgmout $@ $(O)/export.fur > /dev/null 2>&1
check: $(O)/pc $(O)/furnace.vgm
	$(O)/pc 40000 > $(O)/pc.txt
	python3 -I check.py $(O)/furnace.vgm $$(python3 -I song.py $(SONG) hz) $(O)/pc.txt
# -B: this make sees whole seconds only and would take the song before for this one
SEEDS = $(shell seq 20)
random: $(SEEDS:%=random%)
random%: | $(O)
	@mkdir -p $(O)/random/$*
	@python3 -B testsong.py $(SONG) $(O)/random/$*/song.fur $* && $(MAKE) -s -B check O=$(O)/random/$* SONG=$(O)/random/$*/song.fur
