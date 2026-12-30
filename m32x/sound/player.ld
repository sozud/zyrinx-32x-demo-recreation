/* The player and its song, all in the 68000's RAM. boot68.s copies it there from the cartridge. */
OUTPUT_ARCH(m68k)
SECTIONS {
  . = 0xff0000;
  .text : { *start.o(.text) *(.text .text.* .rodata .rodata.* .data .data.*) . = ALIGN(4); *(.song) . = ALIGN(4); }
  .bss (NOLOAD) : { bss0 = .; *(.bss .bss.* COMMON) . = ALIGN(4); bss1 = .; }
  ASSERT(bss1 < 0xfffbe0, "the song is too long for the 68000's RAM")
  /DISCARD/ : { *(.comment) }
}
