OUTPUT_ARCH(sh)
ENTRY(_mstart)
MEMORY { rom (rx) : ORIGIN = 0x02000000, LENGTH = 4M  ram (rwx) : ORIGIN = 0x06000000, LENGTH = 0x3f000 }
SECTIONS {
  .text : { KEEP(*(.head)) *(.text .text.* .rodata .rodata.*) . = ALIGN(16); } > rom
  .data : { *boot.o(.data) *(.ram .ram.*) *(.data .data.*) . = ALIGN(16); } > ram AT > rom
  __data_rom = LOADADDR(.data) - 0x02000000;
  __data_size = SIZEOF(.data);
  .bss (NOLOAD) : { __bss_start = .; *(.bss .bss.* COMMON) . = ALIGN(16); __bss_end = .; } > ram
  /DISCARD/ : { *(.comment) }
}
