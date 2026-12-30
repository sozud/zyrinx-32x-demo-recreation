! Cartridge header for the 32X and the start of both SH-2s. The boot program in the 32X copies .data to SDRAM.
        .section .head, "ax"
        .incbin "boot68.bin", 0, 0x3c0
        .ascii  "32X DEMO REBUILT"
        .long   0, __data_rom, 0, __data_size, _mstart, _sstart, _vectors, _vectors2
        .incbin "boot68.bin", 0x3f0

        .data
        .align  4
        .global _vectors2, _mstart, _sstart
_vectors:
        .long   _mstart, 0x0603f000, _mstart, 0x0603f000
        .set    N, 4
        .rept   67                      ! crash.s
        .long   _traps + 8 * N
        .set    N, N + 1
        .endr
        .long   _vres                   ! 71: the Reset button
_vectors2:                              ! the second SH-2's
        .long   _sstart, 0x06040000, _sstart, 0x06040000
        .set    N, 4
        .rept   67
        .long   _traps2 + 8 * N
        .set    N, N + 1
        .endr
        .long   _vres2
        .align  2
_mstart:
        mov.l   comm0, r1
        mov.l   go68, r2
1:      mov.l   @r1, r0         ! the 68000 is ready
        cmp/eq  r2, r0
        bf      1b
        mov     #0, r0          ! from here on this is the drums'
        mov.l   r0, @r1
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
        bsr     allow
        nop
        mov.l   main, r0
        jmp     @r0
        nop
! Two interrupts may come: the Reset button, and CMD, with which the 68000 asks where we are when the demo stands still (crash.c)
allow:  mov.l   frt, r1         ! the 32X needs the timer's output set like this for its interrupts, says Sega's start-up code
        mov     #0xe2, r0
        mov.b   r0, @(7, r1)
        mov     #0, r0
        mov.b   r0, @(4, r1)
        mov     #1, r0
        mov.b   r0, @(5, r1)
        mov     #0xf2, r0
        mov.b   r0, @(7, r1)
        mov.l   mask, r1
        mov     #2, r0
        mov.b   r0, @r1
        mov     #0x70, r0
        ldc     r0, sr
        rts
        nop
_sstart:
        mov.l   comm8, r1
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
        bsr     allow
        nop
        mov.l   slave, r0
        jmp     @r0
        nop
        .align  2
comm0:  .long   0x20004020
comm8:  .long   0x20004028
go:     .long   0x474f5f5f
go68:   .long   0x474f3638      ! GO68 in steps.h
mstack: .long   0x0603f000
sstack: .long   0x06040000
bss0:   .long   __bss_start
bss1:   .long   __bss_end
ccr:    .long   0xfffffe92
frt:    .long   0xfffffe10
mask:   .long   0x20004001
main:   .long   _main
slave:  .long   _slave
