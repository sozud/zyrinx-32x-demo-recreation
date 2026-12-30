! The loops that are timed. r4 = address, r5 = rounds, r6 = distance between two accesses.
! Everything exists twice: k_x runs from SDRAM, kr_x (code tests only) from the cartridge.
! 'read' at a 4n address, so that it doesn't share its slot with an instruction fetch.
        .macro  begin name
        .align  4
        .global _\name
_\name:
        .endm
        .macro  over
        dt      r5
        bf      1b
        rts
        nop
        .endm
        .macro  eight name, a, b
        begin   \name
1:      .rept   8
        \a
        \b
        .endr
        over
        .endm

        .section .ram, "awx"
        begin   k_empty
        rts
        nop
        eight   k_nop,    "nop", "nop"
        eight   k_readl,  "mov.l @r4, r0", "add r6, r4"
        eight   k_readw,  "mov.w @r4, r0", "add r6, r4"
        eight   k_writel, "mov.l r0, @r4", "add r6, r4"
        eight   k_writew, "mov.w r0, @r4", "add r6, r4"
        eight   k_use,    "mov.l @r4, r0", "add r0, r1"     ! loaded value used at once
        begin   k_even                                      ! loads at 4n
1:      .rept   8
        mov.l   @r4, r0
        nop
        nop
        nop
        .endr
        over
        begin   k_odd                                       ! the same loads at 4n+2
1:      .rept   8
        nop
        mov.l   @r4, r0
        nop
        nop
        .endr
        over
        begin   k_branch
1:      dt      r5
        bf      1b
        rts
        nop
        begin   k_slot
1:      dt      r5
        bf/s    1b
        nop
        rts
        nop
        eight   k_muls,   "muls.w r4, r6", "sts macl, r0"
        eight   k_dmuls,  "dmuls.l r4, r6", "sts mach, r0"
        begin   k_mul4                                      ! four other instructions between
1:      .rept   8
        dmuls.l r4, r6
        nop
        nop
        nop
        nop
        sts     mach, r0
        .endr
        over
        begin   k_call
        sts     pr, r7
        mova    2f, r0
1:      jsr     @r0
        nop
        dt      r5
        bf      1b
        lds     r7, pr
        rts
        nop
        .align  2
2:      rts
        nop
        begin   k_divide                                    ! 32/32 bits, wait for the answer. r4 = the divider
        mov     #3, r0
        mov     #100, r1
1:      mov.l   r0, @r4
        mov.l   r1, @(4, r4)
        mov.l   @(4, r4), r2
        dt      r5
        bf      1b
        rts
        nop
        begin   k_divide40                                  ! with work that needs no bus meanwhile
        mov     #3, r0
        mov     #100, r1
1:      mov.l   r0, @r4
        mov.l   r1, @(4, r4)
        .rept   40
        nop
        .endr
        mov.l   @(4, r4), r2
        dt      r5
        bf      1b
        rts
        nop
        begin   k_writew_slow                               ! 8 clocks from one write to the next
1:      .rept   8
        mov.w   r0, @r4
        add     r6, r4
        nop
        nop
        nop
        nop
        nop
        nop
        .endr
        over
        begin   k_mix                                       ! four words into the FIFO, then a read
1:      .rept   8
        mov.w   r0, @r4
        mov.w   r0, @r4
        mov.w   r0, @r4
        mov.w   r0, @r4
        mov.w   @r4, r1
        nop
        .endr
        over
        begin   k_tas
1:      .rept   8
        tas.b   @r4
        nop
        .endr
        over
        begin   k_copy                                      ! 16 bytes a round, r4 to r6
1:      mov.l   @r4+, r0
        mov.l   @r4+, r1
        mov.l   @r4+, r2
        mov.l   @r4+, r3
        mov.l   r0, @r6
        mov.l   r1, @(4, r6)
        mov.l   r2, @(8, r6)
        mov.l   r3, @(12, r6)
        dt      r5
        bf/s    1b
        add     #16, r6
        rts
        nop
        begin   k_dma                                       ! r4 = first register of channel 0, r6 = control word
        mov.l   @(12, r4), r0
        mov.l   r6, @(12, r4)
1:      mov.l   @(12, r4), r0
        tst     #2, r0
        bt      1b
        rts
        nop
        begin   k_dma_nop                                   ! starts it, then computes from the cache
        mov.l   @(12, r4), r0
        mov.l   r6, @(12, r4)
        mov.l   2f, r0
        jmp     @r0
        nop
        .align  2
2:      .long   _k_nop

! long measure(function, a, n, s): clocks / 8
        begin   measure
        mov.l   r8, @-r15
        mov.l   r9, @-r15
        mov.l   r10, @-r15
        sts.l   pr, @-r15
        mov     r4, r8
        mov     r5, r4
        mov     r6, r5
        mov     r7, r6
        mov.l   frt, r9
        mov.b   @r9, r0
        extu.b  r0, r10
        mov.b   @(1, r9), r0
        shll8   r10
        extu.b  r0, r0
        jsr     @r8
        or      r0, r10
        mov.b   @r9, r0
        extu.b  r0, r1
        mov.b   @(1, r9), r0
        shll8   r1
        extu.b  r0, r0
        or      r1, r0
        sub     r10, r0
        extu.w  r0, r0
        lds.l   @r15+, pr
        mov.l   @r15+, r10
        mov.l   @r15+, r9
        rts
        mov.l   @r15+, r8
        .align  2
frt:    .long   0xfffffe12

! the same code in both memories: 1 KB fits the cache, 8 KB never does (it throws out the line it needs last)
        .macro  code name
        begin   \name\()_1k
1:      .rept   508
        add     #1, r0
        .endr
        over
        begin   \name\()_8k
1:      .rept   4092
        add     #1, r0
        .endr
        dt      r5
        bt      2f
        mov.l   3f, r1
        braf    r1
        nop
4:      nop
2:      rts
        nop
        .align  2
3:      .long   1b - 4b
        .endm
        code    k_code
        .text
        code    kr_code
