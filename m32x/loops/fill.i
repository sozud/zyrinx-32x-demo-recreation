! What fill.s and poly.s share: the fields of Edge and Fill (loops.h), and what the lines of a polygon need
        ! Edge
        .set    A, 4
        .set    SX, 20
        .set    SA, 24
        .set    REM, 40                 ! lines left
        .set    CUR, 44                 ! the corner where it ends
        .set    ESIZE, 48
        ! Fill
        .set    LINES, 0
        .set    WM, 4                   ! the sheet's width less one
        .set    WIDE, 8
        .set    HALF, 12                ! half the sheet's address
        .set    UOUT, 16                ! the bits that u, v have only outside of the sheet
        .set    VOUT, 20
        .set    RECIP, 24
        .set    COLOR, 28               ! flat: the colour, twice. Even light: 0..32
        .set    HAZE, 32                ! the haze to add for that
        .set    SKY, 36                 ! the sky's colour as g << 21 | b << 10 | r
        .set    LINE, 40                ! room for a line
        .set    WALK, 44
        .set    LV, 48                  ! light, its slope, haze, its slope
        .set    LS, 52
        .set    HV, 56
        .set    HS, 60
        ! from here on by address
        .set    BAND0, 64               ! + 8192, as all lines here
        .set    BAND1, 68
        .set    FB, 72                  ! where line -8192 would be, less 1024 points
        .set    RAWTEX, 76              ! 0x20000000: textures are read past the cache
        .set    YNOW, 80
        .set    YEND, 84
        .set    FIRST, 88
        .set    LAST, 92
        .set    NA, 96
        .set    KIND, 100
        .set    SHEET, 104              ! whose numbers are in WM to VOUT
        .set    PICT, FB                ! poly.s: where row 0 is
        .set    AT, RAWTEX              ! the list: this record, its end, and who draws the other kinds
        .set    ENDLIST, KIND
        .set    OTHER, SHEET
        .set    LASTP, LV               ! poly.s, one colour: these places are free then
        .set    FIRSTP, LS
        .set    CURL, HV
        .set    CURR, HS
        .set    ENDL, HAZE
        .set    ENDR, WALK
        .set    EDGE0, 108
        .set    EDGE1, 156

        .macro  head n
        .align  2
\n\()_line:
        mov.l   @r13, r1
        mov.l   @r12, r2
        cmp/hi  r2, r1
        bt      \n\()_swap
\n\()_ok:
        mov.l   @(SX, r13), r3
        mov.l   @(SX, r12), r4
        add     r1, r3
        mov.l   r3, @r13
        add     r2, r4
        mov.l   r4, @r12
        shlr2   r1
        shlr2   r1
        shlr2   r2
        shlr2   r2
        mov     #-1, r10
        extu.w  r10, r10
        mov     r1, r5
        add     r10, r5
        shlr16  r5
        mov     r2, r6
        add     r10, r6
        shlr16  r6
        cmp/hs  r6, r5
        bt      \n\()_jnone
        sub     r1, r2
        add     r10, r2
        shlr16  r2
        shlr16  r1
        mov     #4, r3
        shll8   r3                      ! 1024
        cmp/hs  r3, r5
        bf      \n\()_left
\n\()_l2:
        mov     #84, r3
        shll2   r3
        shll2   r3                      ! 1024 + 320
        cmp/hi  r3, r6
        bt      \n\()_right
\n\()_r2:
        mov     r5, r0
        sub     r1, r0
        sub     r5, r6
        add     r5, r5
        add     r11, r5
        .endm
        .macro  tail n                  ! what head and next need, not in the way
\n\()_swap:
        mov     r13, r3
        mov     r12, r13
        mov     r3, r12
        mov     r1, r3
        mov     r2, r1
        bra     \n\()_ok
        mov     r3, r2
\n\()_left:
        mov     r3, r5
        cmp/hs  r6, r5
        bf      \n\()_l2
        bra     \n\()_none
        nop
\n\()_right:
        mov     r3, r6
        cmp/hs  r6, r5
        bf      \n\()_r2
        bra     \n\()_none
        nop
\n\()_jnone: bra \n\()_none
        nop
        .endm
        .macro  next n
        mov.l   @(LINES, r14), r0
        mov.w   3f, r3
        dt      r0
        mov.l   r0, @(LINES, r14)
        bt/s    1f
        add     r3, r11
        bra     \n\()_line
        nop
1:      rts
        nop
3:      .word   640
        .endm
        .macro  step k                  ! value k of both edges, one line on
        mov.l   @(A+4*\k, r13), r1
        mov.l   @(SA+4*\k, r13), r3
        mov.l   @(A+4*\k, r12), r2
        mov.l   @(SA+4*\k, r12), r4
        add     r3, r1
        mov.l   r1, @(A+4*\k, r13)
        add     r4, r2
        mov.l   r2, @(A+4*\k, r12)
        .endm
! value k: \v = at the left edge, \s = (right - left) / length, r4 = left | right; r7 = the reciprocal. Both edges go one line on
        .macro  value k, v, s, shift
        mov.l   @(A+4*\k, r13), \v
        mov.l   @(SA+4*\k, r13), r3
        mov.l   @(A+4*\k, r12), r2
        mov.l   @(SA+4*\k, r12), r4
        add     \v, r3
        mov.l   r3, @(A+4*\k, r13)
        add     r2, r4
        mov.l   r4, @(A+4*\k, r12)
        mov     r2, r4
        or      \v, r4
        sub     \v, r2
        .if     \shift
        dmuls.l r2, r7
        mov     #0, r3
        sts     mach, \s
        .rept   \shift
        shar    \s
        .endr
        shll    r2
        .else
        shll    r2
        dmuls.l r2, r7
        mov     #0, r3
        sts     mach, \s
        .endif
        addc    r3, \s
        .endm
        .macro  reciprocal              ! r7, for length r2 up to 512
        mov.l   @(RECIP, r14), r7
        mov     r2, r3
        shll2   r3
        add     r3, r7
        mov.l   @r7, r7
        .endm
        ! by length: 2-8, 9-32, 33-128, 129-512, more
        .macro  bylength n
        mov     #8, r3
        cmp/hi  r3, r2
        bf      \n\()_a
        shll2   r3
        cmp/hi  r3, r2
        bf      \n\()_jb
        shll2   r3
        cmp/hi  r3, r2
        bf      \n\()_jc
        shll2   r3
        cmp/hi  r3, r2
        bf      \n\()_jd
        bra     \n\()_long
        nop
\n\()_jb: bra   \n\()_b
        nop
\n\()_jc: bra   \n\()_c
        nop
\n\()_jd: bra   \n\()_d
        nop
        .endm

! \n points (1 or more) of the colour \q from \to on; then \done, that must follow. \q holds the colour twice. r5, r6, r0, r7 or \t used
        .macro  run q, done
        mov     r5, r0
        tst     #2, r0
        bt      1f
        mov.w   \q, @r5
        add     #2, r5
        dt      r6
        bt      \done
1:      shlr    r6                      ! r6 longs
        bf/s    2f
        mov     r6, r0
        shll2   r0
        mov.w   \q, @(r0, r5)           ! an odd one at the end
        mov     r6, r0
        tst     r0, r0
        bt      \done
2:      shll2   r0
        add     r0, r5                  ! from the end, sixteen in a round
        neg     r6, r0
        and     #15, r0
        add     r0, r0
        add     #15, r6
        shlr2   r6
        shlr2   r6
        braf    r0
        dt      r6
3:      .rept   16
        mov.l   \q, @-r5
        .endr
        bf/s    3b
        dt      r6
        .endm
