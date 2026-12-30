! src/tint.h's tintRow for the SH-2, exactly the same points.   void tintlow(TintRow *w), void tinthigh(TintRow *w): the tile in the lower or the upper
! half of the bytes. TintRow is in src/tint.h. The divider works out the end of the next sixteen points while this sixteen is drawn.
! In the loops: r1 u, r4 its step, r3 v, r7 its step, r5 where to, r6 points left, r8 the tile, r9 r10 the masks, r11 haze | light, r12 the sixteen colours,
! r13 the colouring, r14 w
        .set    PERSP, 0
        .set    WIDE, 4
        .set    A0, 8
        .set    A1, 12
        .set    A2, 16
        .set    S0, 20
        .set    S1, 24
        .set    S2, 28
        .set    S38, 32
        .set    S48, 36
        .set    U, 40
        .set    V, 44
        .set    N, 48
        .set    PAL, 52
        .set    EIGHT, 56
        .set    S3, 60
        .set    TO, 0                   ! from here on after 64 bytes
        .set    LEFT, 4
        .set    M, 8
        .set    T_, 12
        .set    TEXELS, 16
        .set    UM, 20
        .set    VM, 24
        .set    S4, 28
        .set    K_, 32

        .macro  begin                   ! 2^39 / (r0 >> 12), at least 256 below the line; r2, r12
        shlr8   r0
        mov.w   k256\@, r2
        shlr2   r0
        shlr2   r0
        cmp/hs  r2, r0
        bt      1f
        mov     r2, r0
1:      mov     #-1, r12
        shll8   r12
        mov.l   r0, @r12
        mov     #127, r0
        mov.l   r0, @(16, r12)
        mov     #-1, r0
        bra     2f
        mov.l   r0, @(20, r12)
k256\@: .word   256
2:
        .endm
        .macro  nextend                 ! r6 points are left, r2 to where the texture would be put right again. If that is behind the row: r2 to its last point, and r0 = -r6 as a sign
        cmp/gt  r2, r6
        bt      1f
        neg     r6, r0
        mov     r6, r2
        bra     2f
        add     #-1, r2
1:      mov     r2, r0
2:
        .endm
        .macro  onward                  ! the three values r2 points further; the first is left in r0
        mov.l   @(S1, r14), r0
        mul.l   r2, r0
        mov.l   @(A1, r14), r12
        sts     macl, r0
        add     r0, r12
        mov.l   @(S2, r14), r0
        mul.l   r2, r0
        mov.l   r12, @(A1, r14)
        mov.l   @(A2, r14), r12
        sts     macl, r0
        add     r0, r12
        mov.l   @(S0, r14), r0
        mul.l   r2, r0
        mov.l   r12, @(A2, r14)
        mov.l   @(A0, r14), r12
        sts     macl, r0
        add     r12, r0
        mov.l   r0, @(A0, r14)
        .endm
        .macro  colours                 ! r12: 4096 bytes for each colouring, 512 for each haze, 32 for each light
        mov     r13, r0
        mov.w   kset\@, r2
        shlr16  r0
        and     r2, r0
        mov     r11, r2
        shlr16  r2
        mov.w   khaze\@, r12
        shlr2   r2
        shlr2   r2
        and     r12, r2
        or      r2, r0
        mov     r11, r2
        mov.w   klight\@, r12
        shlr8   r2
        shll    r2
        and     r12, r2
        mov.l   @(PAL, r14), r12
        or      r2, r0
        bra     1f
        add     r0, r12
kset\@: .word   0x7000
khaze\@: .word  0x0E00
klight\@: .word 0x01E0
1:
        .endm
        .macro  eightpoints high
        .set    I, 0
        .rept   8
        mov     r3, r0
        and     r10, r0
        add     r1, r0
        shlr16  r0
        mov.b   @(r0, r8), r0
        add     r4, r1
        .if     \high
        shlr2   r0
        shlr    r0
        and     #30, r0
        .else
        and     #15, r0
        add     r0, r0
        .endif
        mov.w   @(r0, r12), r0
        add     r7, r3
        mov.w   r0, @(I, r5)
        .set    I, I + 2
        .endr
        .endm
        .macro  fewer high, there       ! r2 points only, 1 to 7: into the middle of the eight
        mov     #8, r0
        sub     r2, r0
        add     r0, r0
        sub     r0, r5
        mov     r0, r2
        shll2   r0
        add     r2, r0                  ! 10 bytes
        add     r0, r0                  ! 20
        add     r2, r0                  ! 22
        .if     \high
        add     r2, r0                  ! 24
        .endif
        mov.l   there\@, r2
        add     r2, r0
        jmp     @r0
        nop
        .align  2
there\@: .long \there
        .endm

        .macro  tintrow name, high
        .align  4
        .global _\name
_\name: mov.l   r8, @-r15
        mov.l   r9, @-r15
        mov.l   r10, @-r15
        mov.l   r11, @-r15
        mov.l   r12, @-r15
        mov.l   r13, @-r15
        mov.l   r14, @-r15
        mov     r4, r14
        add     #64, r4
        mov.l   @(TO, r4), r5
        mov.l   @(LEFT, r4), r6
        mov.l   @(M, r4), r11
        mov.l   @(T_, r4), r13
        mov.l   @(TEXELS, r4), r8
        mov.l   @(VM, r4), r10
        mov.l   @(PERSP, r14), r0
        tst     r0, r0
        bf      \name\()_deep
        ! no perspective: u and v go on evenly
        mov.l   @(A1, r14), r1
        mov.l   @(A2, r14), r3
        mov.l   @(S1, r14), r4
        mov.l   @(S2, r14), r7
        .irp    r, r1, r3, r4, r7
        shar    \r
        shar    \r
        shar    \r
        shar    \r
        shar    \r
        shar    \r
        .endr
        mov.l   @(WIDE, r14), r0
        mul.l   r0, r3
        sts     macl, r3
        mul.l   r0, r7
        bra     \name\()_first
        sts     macl, r7
\name\()_deep:
        mov.l   @(A0, r14), r0
        begin
        mov.l   @(20, r12), r7          ! waits for it
        mov.l   @(A1, r14), r1
        dmuls.l r7, r1
        mov.l   @(A2, r14), r3
        sts     mach, r1
        dmuls.l r7, r3
        shll2   r1
        shll    r1
        mov.l   r1, @(U, r14)
        sts     mach, r3
        shll2   r3
        shll    r3
        mov.l   r3, @(V, r14)
        mov.l   @(K_, r4), r2
        nextend
        mov.l   r0, @(N, r14)
        onward
        begin
\name\()_sixteen:
        mov     #-1, r12
        shll8   r12
        mov.l   @(A1, r14), r4
        mov.l   @(20, r12), r0
        dmuls.l r0, r4
        mov.l   @(A2, r14), r7
        mov.l   @(U, r14), r1
        sts     mach, r4
        dmuls.l r0, r7
        shll2   r4
        shll    r4
        mov.l   r4, @(U, r14)
        sub     r1, r4
        mov.l   @(V, r14), r3
        sts     mach, r7
        shll2   r7
        shll    r7
        mov.l   r7, @(V, r14)
        mov.l   @(N, r14), r0
        cmp/eq  #16, r0
        bf/s    3f
        sub     r3, r7
        shar    r4
        shar    r7
        shar    r4
        shar    r7
        shar    r4
        shar    r7
        shar    r4
        shar    r7
4:      mov.l   @(WIDE, r14), r2
        mul.l   r2, r3
        sub     r0, r6                  ! what will be left then
        mov     r0, r12
        sts     macl, r3
        mul.l   r2, r7
        mov     #16, r2
        sts     macl, r7
        nextend
        mov.l   r0, @(N, r14)
        add     r12, r6
        onward
        begin
        bra     \name\()_first
        nop
3:      cmp/pz  r0
        bt      5f
        not     r0, r0                  ! the last of the row
5:      mov     r0, r2                  ! fewer than sixteen: 65536 / n
        mova    \name\()_part, r0
        add     r2, r2
        mov.w   @(r0, r2), r0
        extu.w  r0, r0
        dmuls.l r0, r4
        sts     mach, r12
        sts     macl, r4
        xtrct   r12, r4
        dmuls.l r0, r7
        sts     mach, r12
        sts     macl, r7
        xtrct   r12, r7
        mov.l   @(N, r14), r0
        cmp/pz  r0
        bf      6f
        bra     4b
        nop
6:      mov.l   @(WIDE, r14), r2
        mul.l   r2, r3
        sts     macl, r3
        mul.l   r2, r7
        bra     \name\()_first
        sts     macl, r7
        .align  2
\name\()_part: .word 0, 65535, 32768, 21845, 16384, 13107, 10922, 9362, 8192, 7281, 6553, 5957, 5461, 5041, 4681, 4369
        ! the first eight, or what the row's phase leaves of it
\name\()_first:
        colours
        mov.l   @(EIGHT, r14), r0
        cmp/eq  #8, r0
        bf      7f
        mov.l   @(S38, r14), r2
        add     r2, r11
        mov.l   @(S48, r14), r2
        add     r2, r13
8:      cmp/gt  r6, r0
        bf      1f
        mov     r6, r0
1:      cmp/eq  #8, r0
        bt/s    2f
        sub     r0, r6
        mov     r0, r2
        fewer   \high, \name\()_a
7:      mov.l   @(S3, r14), r2
        mul.l   r0, r2
        sts     macl, r2
        add     r2, r11
        mov     r14, r2
        add     #64, r2
        mov.l   @(S4, r2), r2
        mul.l   r0, r2
        sts     macl, r2
        add     r2, r13
        mov     #8, r2
        bra     8b
        mov.l   r2, @(EIGHT, r14)
        .align  2
2:
\name\()_a:
        eightpoints \high
        cmp/pl  r6
        bt/s    1f
        add     #16, r5
        bra     \name\()_out
        nop
1:      colours
        mov.l   @(S38, r14), r2
        add     r2, r11
        mov.l   @(S48, r14), r2
        add     r2, r13
        mov     #8, r0
        cmp/gt  r6, r0
        bf/s    2f
        mov     r6, r2
        bra     3f
        mov     #0, r6
3:      fewer   \high, \name\()_b
        .align  2
2:      add     #-8, r6
\name\()_b:
        eightpoints \high
        cmp/pl  r6
        bf/s    \name\()_out
        add     #16, r5
        mov.l   @(PERSP, r14), r0
        tst     r0, r0
        bt      1f
        bra     \name\()_sixteen
        nop
1:      bra     \name\()_first
        nop
\name\()_out:
        mov.l   @r15+, r14
        mov.l   @r15+, r13
        mov.l   @r15+, r12
        mov.l   @r15+, r11
        mov.l   @r15+, r10
        mov.l   @r15+, r9
        rts
        mov.l   @r15+, r8
        .endm

        .section .hot, "ax"
        tintrow tintlow, 0
        tintrow tinthigh, 1

! void tintrows(TintRow *w, TintEdge *a, TintEdge *b, s32 rows): the rows between two sides, from w->y on, each worked out as in src/tint.h and handed
! to tintlow or tinthigh (w->draw). A TintEdge: x and the five values, then what each grows by from row to row.
! r8 r9 the left and the right side, r10 w, r11 rows left, r12 how far the first point is from the side, r13 2^31 / the row's length, r14 y
        .set    LINE, 36                ! again after 64 bytes
        .set    Y, 40
        .set    DRAW, 44
        .macro  across k                ! one of the three values for the texture
        mov.l   @(4 + 4 * \k, r8), r1
        mov.l   @(4 + 4 * \k, r9), r0
        sub     r1, r0
        dmuls.l r13, r0
        sts     mach, r0
        add     r0, r0
        mov.l   r0, @(S0 + 4 * \k, r10)
        mul.l   r12, r0
        sts     macl, r0
        add     r1, r0
        mov.l   r0, @(A0 + 4 * \k, r10)
        .endm
        .macro  down p
        .irp    k, 0, 8, 12, 16, 20
        mov.l   @(\k, \p), r0
        mov.l   @(24 + \k, \p), r1
        add     r1, r0
        mov.l   r0, @(\k, \p)
        .endr
        .endm
        .align  4
        .global _tintrows
_tintrows:
        mov.l   r8, @-r15
        mov.l   r9, @-r15
        mov.l   r10, @-r15
        mov.l   r11, @-r15
        mov.l   r12, @-r15
        mov.l   r13, @-r15
        mov.l   r14, @-r15
        sts.l   pr, @-r15
        mov     r5, r8
        mov     r6, r9
        mov     r4, r10
        mov     r7, r11
        add     #64, r4
        mov.l   @(Y, r4), r14
rows_next:
        mov.l   @r8, r1
        mov.l   @r9, r2
        cmp/gt  r2, r1
        bf      1f
        mov     r8, r0                  ! they have crossed
        mov     r9, r8
        mov     r0, r9
        mov     r1, r0
        mov     r2, r1
        mov     r0, r2
1:      mov.l   rows_up, r3             ! 0xffff
        mov     r2, r5
        sub     r1, r5
        add     r3, r5
        shlr16  r5                      ! the length
        mov     r1, r4
        add     r3, r4
        shlr16  r4
        exts.w  r4, r4                  ! the first point
        add     r3, r2
        shlr16  r2
        exts.w  r2, r2                  ! the first beyond
        shlr16  r1
        exts.w  r1, r1
        cmp/pz  r4
        bt      1f
        mov     #0, r4
1:      mov     #80, r0
        shll2   r0
        cmp/gt  r0, r2
        bf      1f
        mov     r0, r2
1:      cmp/gt  r4, r2
        bt      1f
        bra     rows_nothing
        nop
1:
        mov     #-1, r0                 ! the divider begins
        shll8   r0
        mov.l   r5, @r0
        mov.l   rows_most, r3
        mov.l   r3, @(4, r0)
        mov     r4, r12
        sub     r1, r12
        mov     r10, r6
        add     #64, r6
        sub     r4, r2
        mov.l   r2, @(LEFT, r6)
        mov.l   @(LINE, r6), r0
        add     r4, r4
        add     r0, r4
        mov.l   r4, @(TO, r6)
        mov     r14, r0                 ! where the eights begin in this row
        and     #7, r0
        mov     r0, r1
        mova    rows_phase, r0
        mov.b   @(r0, r1), r1
        mov     #8, r0
        sub     r1, r0
        mov.l   r0, @(EIGHT, r10)
        add     #8, r0
        mov.l   r0, @(K_, r6)
        mov.l   @(LEFT, r6), r1
        mov     #8, r0
        cmp/gt  r1, r0
        bf      rows_long
        mov     #0, r0                  ! a short row: one colouring for all of it
        mov.l   r0, @(S3, r10)
        mov.l   r0, @(S38, r10)
        mov.l   r0, @(S48, r10)
        mov.l   r0, @(S4, r6)
        mov     r14, r0
        and     #3, r0
        shll2   r0
        mov     r0, r2
        mova    rows_bias, r0
        mov.l   @(r0, r2), r7
        mov.l   @(16, r8), r1
        add     r7, r1
        mov.l   r1, @(M, r6)
        mov.l   @(20, r8), r1
        shll16  r7
        add     r7, r1
        mov.l   r1, @(T_, r6)
        mov     #-1, r5
        shll8   r5
        bra     rows_texture
        mov.l   @(4, r5), r13           ! waits for the divider
rows_long:
        ! haze and light, 16 bits each
        mov     #-1, r5
        shll8   r5
        mov.l   @(16, r8), r1
        mov.l   @(16, r9), r2
        extu.w  r1, r3
        extu.w  r2, r0
        sub     r3, r0
        mov     r1, r7
        shlr16  r7
        shlr16  r2
        sub     r7, r2
        mov.l   @(4, r5), r13           ! waits for the divider
        mov     r13, r3
        shlr16  r3                      ! 2^15 / length
        mul.l   r3, r0
        mov.w   rows_half, r7
        sts     macl, r0
        mul.l   r3, r2
        add     r7, r0
        mov.l   rows_17, r5
        sts     macl, r2
        add     r7, r2
        dmuls.l r5, r0
        sts     mach, r0
        dmuls.l r5, r2
        sts     mach, r2
        shll16  r2
        add     r2, r0
        mov.l   r0, @(S3, r10)
        mul.l   r12, r0
        shll2   r0
        shll    r0
        mov.l   r0, @(S38, r10)
        sts     macl, r2
        add     r2, r1
        mov     r14, r0
        and     #3, r0
        shll2   r0
        mov     r0, r2
        mova    rows_bias, r0
        mov.l   @(r0, r2), r7           ! so many eighths of a step: haze and light
        add     r7, r1
        mov.l   r1, @(M, r6)
        ! the colouring
        mov.l   @(20, r8), r1
        mov.l   @(20, r9), r0
        sub     r1, r0
        dmuls.l r13, r0
        sts     mach, r0
        add     r0, r0
        mov.l   r0, @(S4, r6)
        mul.l   r12, r0
        shll2   r0
        shll    r0
        mov.l   r0, @(S48, r10)
        sts     macl, r0
        add     r0, r1
        extu.w  r7, r7                  ! bias * 512, times 65536
        shll16  r7
        add     r7, r1
        mov.l   r1, @(T_, r6)
rows_texture:
        across  1
        across  2
        mov.l   @(PERSP, r10), r0
        tst     r0, r0
        bt      1f
        across  0
1:      mov.l   @(DRAW, r6), r0
        jsr     @r0
        mov     r10, r4
rows_nothing:
        dt      r11
        bf      1f
        bra     rows_end
        nop
1:      down    r8
        down    r9
        mov.l   @(PERSP, r10), r0
        tst     r0, r0
        bt      1f
        .irp    p, r8, r9
        mov.l   @(4, \p), r0
        mov.l   @(28, \p), r1
        add     r1, r0
        mov.l   r0, @(4, \p)
        .endr
1:
        mov     r10, r6
        add     #64, r6
        mov.l   @(LINE, r6), r0
        mov.w   rows_line, r1
        add     r1, r0
        mov.l   r0, @(LINE, r6)
        bra     rows_next
        add     #1, r14
rows_end:
        down    r8
        down    r9
        .irp    p, r8, r9
        mov.l   @(4, \p), r0
        mov.l   @(28, \p), r1
        add     r1, r0
        mov.l   r0, @(4, \p)
        .endr
        lds.l   @r15+, pr
        mov.l   @r15+, r14
        mov.l   @r15+, r13
        mov.l   @r15+, r12
        mov.l   @r15+, r11
        mov.l   @r15+, r10
        mov.l   @r15+, r9
        rts
        mov.l   @r15+, r8
rows_half: .word 16384
rows_line: .word 640
        .align  2
rows_up: .long  0xffff
rows_most: .long 0x7fffffff
rows_17: .long  0x20000                 ! >> 15
rows_bias: .long 0x04000200, 0x14000a00, 0x0c000600, 0x1c000e00
rows_phase: .byte 0, 5, 2, 7, 4, 1, 6, 3
