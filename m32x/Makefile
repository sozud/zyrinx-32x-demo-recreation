# The 32X version. `make -C m32x timing` builds build/m32x/timing.32x, `make -C m32x check` runs and checks it.
O      = ../build/m32x
include ../config.mk
CFLAGS = -m2 -mb -O2 -std=gnu99 -Wall -ffreestanding -fno-common -fomit-frame-pointer -fno-tree-loop-distribute-patterns

.PHONY: timing check clean
timing: $(O)/timing.32x
check: $(O)/timing.32x
	python3 -I check.py $(ARES) $(O)/timing.32x $(O)
# only this Makefile's own files: build/m32x is shared with the port
clean:
	rm -f $(addprefix $(O)/,boot68.o boot68.bin boot.o kernels.o timing.o timing.elf timing.map timing.32x timing-*.bin check.txt)
$(O):
	mkdir -p $@
# 0x3f0 to 0x7ff of every 32X cartridge is Sega's program; the 32X checks it. It isn't ours, so it isn't in git
$(O)/boot68.bin: boot68.s timing68.i sega/security.bin | $(O)
	$(M68)as -m68000 -I $(O) -I sega -o $(O)/boot68.o boot68.s
	$(M68)ld -Ttext 0 --oformat binary -o $@ $(O)/boot68.o
$(O)/boot.o: boot.s $(O)/boot68.bin
	$(SH)as --big -I $(O) -o $@ boot.s
$(O)/%.o: %.s | $(O)
	$(SH)as --big -o $@ $<
$(O)/%.o: %.c | $(O)
	$(SH)gcc $(CFLAGS) -c -o $@ $<
$(O)/timing.elf: $(O)/boot.o $(O)/kernels.o $(O)/timing.o m32x.ld
	$(SH)gcc -nostdlib -Wl,-T,m32x.ld -Wl,-Map,$(O)/timing.map -o $@ $(filter %.o,$^) -lgcc
%.32x: %.elf
	$(SH)objcopy -O binary $< $@
	python3 -I pad.py $@
