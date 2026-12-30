! Cartridge header for the 32X and the start of both SH-2s. The boot program in the 32X copies .data to SDRAM.
        .section .head, "ax"
        .incbin "boot68.bin", 0, 0x3c0
        .ascii  "32X DEMO REBUILT"
        .long   0, __data_rom, 0, __data_size, _mstart, _sstart, _vectors, _vectors
        .incbin "boot68.bin", 0x3f0

        .data
        .align  4
        .global _vectors, _mstart, _sstart
_vectors:
        .long   _mstart, 0x0603f800, _mstart, 0x0603f800
        .rept   60
        .long   dead
        .endr
        .rept   8
        .long   dead
        .endr
dead:   bra     dead
        nop
        .align  2
_mstart:
        mov.l   comm0, r1
1:      mov.l   @r1, r0         ! the 68000 clears it when it is ready
        tst     r0, r0
        bf      1b
        mov.l   mstack, r15
        mov.l   bss0, r1
        mov.l   bss1, r2
        mov     #0, r0
2:      cmp/hs  r2, r1
        bt      3f
        mov.l   r0, @r1
        bra     2b
        add     #4, r1
3:      mov.l   ccr, r1
        mov     #0x11, r0       ! empty the cache and switch it on
        mov.b   r0, @r1
        mov.l   main, r0
        jmp     @r0
        nop
_sstart:
        mov.l   comm4, r1
1:      mov     #100, r2
2:      dt      r2
        bf      2b
        mov.l   @r1, r0         ! the main SH-2 writes GO__ when memory is ready
        mov.l   go, r2
        cmp/eq  r2, r0
        bf      1b
        mov.l   sstack, r15
        mov.l   ccr, r1
        mov     #0x11, r0
        mov.b   r0, @r1
        mov.l   slave, r0
        jmp     @r0
        nop
        .align  2
comm0:  .long   0x20004020
comm4:  .long   0x20004024
go:     .long   0x474f5f5f
mstack: .long   0x0603f800
sstack: .long   0x06040000
bss0:   .long   __bss_start
bss1:   .long   __bss_end
ccr:    .long   0xfffffe92
main:   .long   _main
slave:  .long   _slave
