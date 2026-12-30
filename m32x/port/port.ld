/* What only one kind of scene needs shares its place: the renderer's lists (.sbss.world), the code for the landscape, the code for the swirl. main.c
   copies that code from the cartridge when its scene begins. What is left behind each, up to ARENAEND, is for the scene's data.
   Renderer, main and libgcc run from SDRAM, copied there by the 32X's boot program. Constants and scenes stay in the cartridge. */
OUTPUT_ARCH(sh)
ENTRY(_mstart)
MEMORY { rom (rx) : ORIGIN = 0x02000000, LENGTH = 4M  ram (rwx) : ORIGIN = 0x06000000, LENGTH = 0x3e000 }
SECTIONS {
  .rom : { KEEP(*(.head)) *(.crash) *timing.o(.text .text.*) *(.rodata .rodata.*) . = ALIGN(16); KEEP(*(.scenes)) . = ALIGN(16); } > rom
  .data : { KEEP(*boot.o(.data)) EXCLUDE_FILE(*/land*.o */swirl*.o */fill.o */tint.o */timing.o) *(.text .text.* .hot .ram .data .data.*) . = ALIGN(16); } > ram AT > rom
  __data_rom = LOADADDR(.data) - 0x02000000;
  __data_size = SIZEOF(.data);
  .bss (NOLOAD) : { __bss_start = .; EXCLUDE_FILE(*/land*.o */swirl*.o */timing.o) *(.bss .bss.* COMMON) . = ALIGN(16); __bss_end = .; } > ram
  .world __bss_end (NOLOAD) : { *(.sbss.world) . = ALIGN(16); __world_end = .; } > ram
  /* behind the lists: the loops for textures, or those for corner-coloured patterns and their sides. A scene without either has the room for itself */
  .textured __world_end : { *fill.o(.text .hot .data) . = ALIGN(16); __textured_end = .; } > ram AT > rom
  .tinted __world_end : { *tint.o(.text .hot .data) . = ALIGN(16); __tinted_code = .; } > ram AT > rom
  .tintbuf __tinted_code (NOLOAD) : { *(.sbss.tint) . = ALIGN(16); __tinted_end = .; } > ram
  __textured_rom = LOADADDR(.textured); __tinted_rom = LOADADDR(.tinted);
  .land __bss_end : { *land*.o(.text .text.* .hot .ram .data .data.* .bss .bss.* COMMON) . = ALIGN(16); __land_end = .; } > ram AT > rom
  .swirl __bss_end : { *swirl*.o(.text .text.* .hot .ram .data .data.* .bss .bss.* COMMON) . = ALIGN(16); __swirl_end = .; } > ram AT > rom
  __land_rom = LOADADDR(.land); __swirl_rom = LOADADDR(.swirl);
  /* the drums' mixer and its buffers: at the end of SDRAM, below the stacks (SOUNDROOM in m32x.h). The main SH-2 copies it there */
  .sound 0x0603e000 - 0x1400 : { __sound_at = .; *(.sound) *(.sound.data) . = ALIGN(16); __sound_zero = .; } > ram AT > rom
  .soundbuf (NOLOAD) : { . = ALIGN(128); _drumbuf = .; . += 128; __sound_end = .; } > ram
  __sound_rom = LOADADDR(.sound); ASSERT(__sound_end <= 0x0603e000, "no room for the drums' mixer")
  /* ../timing.c, after the show, between its two tables: nothing of the demo's is needed then but what lies before 0x06014000 */
  .timing 0x06016000 : { __timing_at = .; *timing.o(.ram .ram.* .data .data.*) . = ALIGN(16); __timing_zero = .; } > ram AT > rom
  .timingbss __timing_zero (NOLOAD) : { *timing.o(.bss .bss.* COMMON) . = ALIGN(16); __timing_end = .; } > ram
  __timing_rom = LOADADDR(.timing); ASSERT(__timing_end <= 0x06024000 && __bss_start <= 0x06014000, "no room for timing.c")
  .map ALIGN(LOADADDR(.timing) + SIZEOF(.timing), 16) : { KEEP(*(.map)) } > rom    /* the blocks of the landscape's map */
  _tex = 0;
  /DISCARD/ : { *(.comment) }
}
