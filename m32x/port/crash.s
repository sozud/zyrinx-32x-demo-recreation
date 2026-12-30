! What an SH-2 does when it can't go on, and at the Reset button. All of it stays in the cartridge: SDRAM may be what is broken. See crash.c
        .section .crash, "ax"
        .align  2
        .global _traps, _traps2, _vres, _vres2
! Eight bytes for each vector; the second SH-2 has its own, + 128, since not every emulator lets it find out which one it is. The nop: ares leaves out
! the first instruction after an illegal one. GBR, MACH and MACL are free to be used: nothing goes on from here
        .macro  TRAPS from
        .set    N, \from
        .rept   72
        nop
        ldc     r0, gbr
        bra     common
        mov     #N, r0
        .set    N, N + 1
        .endr
        .endm
_traps: TRAPS 0
_traps2: TRAPS -128
common: lds     r1, mach
        lds     r2, macl
        mov     r15, r1                 ! is there a stack at all?
        mov.l   kstack, r2              ! the two are from 0x0603e000 to 0x06040000, 0x600 below the end is always enough
        sub     r2, r1
        mov.l   kstacks, r2
        cmp/hs  r2, r1
        bt      lost
        mov     #3, r2
        tst     r2, r1
        bt      good
lost:   mov     r15, r1                 ! no: a new one, with what was in r15 in place of PC and a mark in place of SR
        mov.l   kend, r15
        cmp/pz  r0
        bt      1f
        mov.l   kend2, r15
1:      mov     #-1, r2
        mov.l   r2, @-r15
        mov.l   r1, @-r15
good:   sts     mach, r1
        sts     macl, r2
        lds     r0, mach
        stc     gbr, r0
        mov.l   r0, @-r15
        sts     mach, r0
        mov.l   r14, @-r15
        mov.l   r13, @-r15
        mov.l   r12, @-r15
        mov.l   r11, @-r15
        mov.l   r10, @-r15
        mov.l   r9, @-r15
        mov.l   r8, @-r15
        mov.l   r7, @-r15
        mov.l   r6, @-r15
        mov.l   r5, @-r15
        mov.l   r4, @-r15
        mov.l   r3, @-r15
        mov.l   r2, @-r15
        mov.l   r1, @-r15
        sts.l   pr, @-r15
        mov     r15, r4
        mov     r0, r5
        mov     #0x6d, r0               ! only the Reset button may interrupt now
        shll    r0
        ldc     r0, sr
        mov.l   ktell, r0
        jmp     @r0
        nop
! The Reset button: the 68000 starts again by itself, the SH-2s have to do what the 32X's boot program did
_vres2: bra     vres
        mov     #1, r5
_vres:  mov     #0, r5
vres:   mov     #0x78, r0
        shll    r0
        ldc     r0, sr
        mov.l   kvclear, r1
        mov.w   r0, @r1
        mov.w   @r1, r0
        mov     #0, r0
        mov.l   kdma, r1                ! no more drums
        mov.l   @r1, r2
        mov.l   r0, @r1
        mov.l   kccr, r1
        mov     #0x10, r0
        mov.b   r0, @r1
        tst     r5, r5
        bf      second
        mov.l   kdata0, r1              ! the main one: code and variables anew
        mov.l   kram, r2
        mov.l   ksize, r3
        shlr2   r3
1:      mov.l   @r1+, r0
        mov.l   r0, @r2
        dt      r3
        bf/s    1b
        add     #4, r2
        mov.l   kcomm, r1
        mov.l   kmok, r2                ! "M_OK"
        mov.l   r2, @r1
        mov.l   kmstart, r0
        jmp     @r0
        nop
second: mov.l   kcomm, r1               ! "S_OK", then wait here, not in SDRAM, until the main one has copied the code
        mov.l   ksok, r2
        mov.l   kgo, r3
        mov.l   r0, @(8, r1)            ! whatever it is, it isn't GO__
        mov.l   r2, @(4, r1)
1:      mov     #100, r0
3:      dt      r0
        bf      3b
        mov.l   @(8, r1), r0
        cmp/eq  r3, r0
        bf      1b
2:      mov.l   ksstart, r0
        jmp     @r0
        nop
        .align  2
ktell:  .long   _tell
kvclear: .long  0x20004014
kdma:   .long   0xffffff9c
kccr:   .long   0xfffffe92
kstack: .long   0x0603e060
kstacks: .long  0x00001fa1
kend:   .long   0x0603eff0
kend2:  .long   0x0603fff0
kdata0: .long   __data_rom + 0x22000000
kram:   .long   0x26000000
ksize:  .long   __data_size + 3
kmstart: .long  _mstart
ksstart: .long  _sstart
kcomm:  .long   0x20004020
ksok:   .long   0x535f4f4b
kmok:   .long   0x4d5f4f4b
kgo:    .long   0x474f5f5f
