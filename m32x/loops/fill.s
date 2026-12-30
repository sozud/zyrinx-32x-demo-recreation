! fillPoly for the SH-2: the same points as fillPoly in src/r3d.c.
!
!   s32 fillfast(Point *p, s32 n, const Sheet *sheet, Fill *f)      0: done. 1: refused, let the C version draw it
!
! Refused are corners beyond 1024 points sideways or some thousand lines, sides that run more than 2048 points in a line, and shapes that a line cuts
! more than twice. p[].z is overwritten.
!
! Both sides of the polygon are walked down together, so nothing is stored for each line. x is 12.20, plus 1024 points, so that it is never negative.
! A division by a span's length is a multiplication with a rounded-up reciprocal, exact for everything below 2^28 (the table: fill.c).
! Slopes are split into whole steps and 32-bit fractions; addc carries from one to the other. The fractions have 12 (textures) or 9 (colours)
! spare low bits, more than a line has points: a stray carry that ends up there never matters, so T is never cleared.
! A colour is stepped as the finished 15-bit word: a carry adds 1 to one of its parts; for a falling part the fraction counts the other way.

        .include "fill.i"

        .section .hot, "ax"
        .align  4
        .global _fillfast
_fillfast:
        mov.l   r8, @-r15
        mov.l   r9, @-r15
        mov.l   r10, @-r15
        mov.l   r11, @-r15
        mov.l   r12, @-r15
        mov.l   r13, @-r15
        mov.l   r14, @-r15
        sts.l   pr, @-r15
        mov.l   r6, @-r15
        mov     r7, r14
        ! once over the corners. r1 bits that mustn't be there, r2 the first, r3 the last line, r8 the first corner, r9 up or down, r10 turns, r11 the line before
        mov     r5, r0
        shll2   r0
        shll    r0
        sub     r5, r0
        shll2   r0
        mov     r4, r12
        add     r0, r12                 ! the end
        mov     #FIRST, r0
        mov.l   r4, @(r0, r14)
        mov     #LAST, r0
        mov     r12, r5
        add     #-28, r5
        mov.l   r5, @(r0, r14)
        mov     #0, r1
        mov     #-1, r2
        mov     #0, r3
        mov     #-1, r9
        mov     #0, r10
        mov.w   k16384, r13
        mov.l   kybias, r6
        mov.l   @(4, r5), r11
        add     r6, r11
        shlr2   r11
        shlr2   r11
        .align  2
1:      mov.l   @r4, r0
        mov.l   @(4, r4), r5
        add     r13, r0
        or      r0, r1
        add     r6, r5
        shlr2   r5
        shlr2   r5
        or      r5, r1
        mov.l   r5, @(8, r4)
        cmp/hi  r5, r2
        bf      2f
        mov     r5, r2
        mov     r4, r8
2:      cmp/hi  r3, r5
        bf      3f
        mov     r5, r3
3:      cmp/eq  r5, r11
        bt      4f
        cmp/hs  r11, r5                 ! 1: down
        mov     r5, r11
        movt    r0
        cmp/eq  r0, r9
        bt      4f
        mov     r0, r9
        add     #1, r10
4:      add     #28, r4
        cmp/hs  r12, r4
        bf      1b

        mov.w   k8000, r0               ! 0xffff8000
        tst     r0, r1
        bf      refuse1
        mov     #3, r0
        cmp/gt  r0, r10
        bt      refuse1
        ! the lines in our band
        mov     #BAND0, r0
        mov.l   @(r0, r14), r5
        cmp/hi  r2, r5
        bf      5f
        mov     r5, r2
5:      mov     #BAND1, r0
        mov.l   @(r0, r14), r5
        cmp/hi  r5, r3
        bf      6f
        mov     r5, r3
6:      cmp/hs  r3, r2
        bt      nothing
        mov     #YNOW, r0
        mov.l   r2, @(r0, r14)
        mov     #YEND, r0
        mov.l   r3, @(r0, r14)
        ! 2560 * y: the picture's lines are 640 bytes
        mov.w   k640, r0
        mulu.w  r0, r2
        mov     #FB, r0
        mov.l   @(r0, r14), r11
        sts     macl, r0
        add     r0, r11
        ! what kind
        mov.l   @r15, r6
        mov     #FIRST, r0
        mov.l   @(r0, r14), r4
        mov     r4, r7
        bra     textured
        mov     #0, r3
refuse1:
        bra     leave
        mov     #1, r0
nothing:
        bra     leave
        mov     #0, r0
        .align  2
kybias: .long   131072 + 15
k16384: .word   16384
k8000:  .word   0x8000
k640:   .word   640
        .align  2
textured:
        mov     #SHEET, r0
        mov.l   @(r0, r14), r1
        cmp/eq  r6, r1
        bt      8f
        mov.l   r6, @(r0, r14)          ! another sheet
        mov.b   @(4, r6), r0
        mov     #1, r1
        extu.b  r0, r0
        tst     #16, r0
        bf      lowsheet
9:      dt      r0
        bf/s    9b
        shll    r1
        mov.l   r1, @(WIDE, r14)
        mov     r1, r2
        add     #-1, r2
        mov.l   r2, @(WM, r14)
        neg     r1, r1
        shll16  r1
        shll2   r1
        shll2   r1
        mov.l   r1, @(UOUT, r14)
        mov.w   @(6, r6), r0
        extu.w  r0, r0
        add     #1, r0
        neg     r0, r0
        shll16  r0
        shll2   r0
        shll2   r0
        mov.l   r0, @(VOUT, r14)
        mov.l   @r6, r1
        mov     #RAWTEX, r0
        mov.l   @(r0, r14), r2
        or      r2, r1
        shlr    r1
        mov.l   r1, @(HALF, r14)
8:      mov.b   @(4, r6), r0
        tst     #16, r0
        bf      lowkind
        mov.l   @(20, r4), r1
        mov.l   @(24, r4), r2
7:      mov.l   @(20, r4), r0
        xor     r1, r0
        or      r0, r3
        mov.l   @(24, r4), r0
        xor     r2, r0
        or      r0, r3
        add     #28, r4
        cmp/hs  r12, r4
        bf      7b
        tst     r3, r3
        bf      changing
        shlr8   r1
        shlr2   r1
        shlr    r1                      ! light
        shlr8   r2
        shlr2   r2
        shlr    r2                      ! haze
        mov     r1, r0
        cmp/eq  #31, r0
        bf      even
        tst     r2, r2
        bf      even
        mov     #2, r7
        mov.l   ka_plain, r1
        bra     kinddone
        mov     #2, r2
        ! 8 bits: WM, VOUT the masks for the column and the row, side by side; WIDE what brings the row to its place; HALF the tile
lowsheet:
        and     #15, r0
1:      dt      r0
        bf/s    1b
        shll    r1
        mov     r1, r2
        add     #-1, r2
        shll16  r2
        mov.l   r2, @(WM, r14)
        mov.w   @(6, r6), r0
        mulu.w  r0, r1
        shlr2   r1
        shlr2   r1
        sts     macl, r2
        shll16  r2
        mov.l   r1, @(WIDE, r14)
        mov.l   r2, @(VOUT, r14)
        mov.l   @r6, r1
        mov.l   r1, @(HALF, r14)
lowkind:
        mov.l   ka_tilepal, r1
        mov.l   @r1, r1
        mov     #-128, r2
        sub     r2, r1
        mov.l   r1, @(COLOR, r14)       ! the middle of the darkest palette
        mov     #3, r7
        mov     #5, r2
        mov.b   @(4, r6), r0
        tst     #32, r0
        bt      1f
        mov     #4, r7                  ! with haze
        mov     #6, r2
        mov.l   ka_mist, r1
        bra     kinddone
        nop
1:      mov.l   ka_pal, r1
        bra     kinddone
        nop
        .align  2
ka_tilepal: .long _tilepal
ka_pal: .long   pal
ka_mist: .long  mist
        .weak   _tilepal
even:   shlr2   r0
        shlr2   r0
        add     r1, r0
        mov.l   r0, @(COLOR, r14)
        mov.l   @(SKY, r14), r0
        mul.l   r2, r0
        mov.l   kround1, r1
        sts     macl, r0
        add     r1, r0
        mov.l   r0, @(HAZE, r14)
        mov     #2, r7
        mov.l   ka_even, r1
        bra     kinddone
        mov     #3, r2
changing:
        mov     #4, r7
        mov.l   ka_light, r1
        mov     #4, r2
kinddone:
        mov.l   r1, @(WALK, r14)
        mov     #NA, r0
        mov.l   r7, @(r0, r14)
        mov     #KIND, r0
        mov.l   r2, @(r0, r14)
        mov     #EDGE0, r0
        mov     r14, r13
        add     r0, r13
        mov     r14, r12
        mov.w   kedge1, r0
        add     r0, r12
        mov     #0, r0
        mov.l   r0, @(REM, r13)
        mov.l   r0, @(REM, r12)
        mov.l   r8, @(CUR, r13)
        mov.l   r8, @(CUR, r12)
        ! down the polygon, from one corner to the next
part:   mov.l   @(REM, r13), r0
        tst     r0, r0
        bf      1f
        bsr     side
        mov     #-28, r3
        tst     r0, r0
        bf      refuse2
1:      mov.l   @(REM, r12), r0
        tst     r0, r0
        bf      2f
        mov.l   r13, @-r15
        mov     r12, r13
        bsr     side
        mov     #28, r3
        mov.l   @r15+, r13
        tst     r0, r0
        bf      refuse2
2:      mov.l   @(REM, r13), r1
        mov.l   @(REM, r12), r2
        cmp/hi  r2, r1
        bf      3f
        mov     r2, r1
3:      mov     #YNOW, r0
        mov.l   @(r0, r14), r3
        mov     #YEND, r0
        mov.l   @(r0, r14), r4
        sub     r3, r4
        cmp/hi  r4, r1
        bf      4f
        mov     r4, r1
4:      add     r1, r3
        mov     #YNOW, r0
        mov.l   r3, @(r0, r14)
        mov.l   @(REM, r13), r2
        sub     r1, r2
        mov.l   r2, @(REM, r13)
        mov.l   @(REM, r12), r2
        sub     r1, r2
        mov.l   r2, @(REM, r12)
        mov.l   r1, @(LINES, r14)
        mov.l   @(WALK, r14), r0
        mov.l   r12, @-r15
        jsr     @r0
        mov.l   r13, @-r15
        mov.l   @r15+, r13
        mov.l   @r15+, r12
        mov     #YNOW, r0
        mov.l   @(r0, r14), r3
        mov     #YEND, r0
        mov.l   @(r0, r14), r4
        cmp/hs  r4, r3
        bf      part
        mov     #0, r0
leave:  add     #4, r15
        lds.l   @r15+, pr
        mov.l   @r15+, r14
        mov.l   @r15+, r13
        mov.l   @r15+, r12
        mov.l   @r15+, r11
        mov.l   @r15+, r10
        mov.l   @r15+, r9
        rts
        mov.l   @r15+, r8
refuse2:
        bra     leave
        mov     #1, r0
        .align  2
ka_plain: .long plain
ka_even: .long  even_
ka_light: .long light
kround1: .long  0x02004010
kedge1: .word   EDGE1

! The next side with a line on it: r13 the edge, r3 the way to the next corner (-28, 28). r11 to r14 stay. r0 = 1: refused
        .align  4
side:   mov     #YNOW, r0
        mov.l   @(r0, r14), r9
        mov     #FIRST, r0
        mov.l   @(r0, r14), r6
        mov     #LAST, r0
        mov.l   @(r0, r14), r7
        mov.l   @(CUR, r13), r5
1:      mov     r5, r4
        add     r3, r5
        cmp/hs  r6, r5
        bt      2f
        mov     r7, r5
2:      cmp/hi  r7, r5
        bf      3f
        mov     r6, r5
3:      mov.l   @(8, r5), r1
        cmp/hi  r9, r1
        bf      1b
        mov.l   r5, @(CUR, r13)
        sub     r9, r1
        mov.l   r1, @(REM, r13)
        mov.l   @(4, r4), r2            ! a's line
        mov.l   @(4, r5), r8
        sub     r2, r8                  ! dy, at least 1
        mov     #-1, r10
        shll8   r10                     ! the divider
        mov.l   r8, @r10
        mov     #16, r0
        shll16  r0
        mov.l   r0, @(4, r10)           ! 2^20 / dy, ready in 39 clocks
        shll2   r9
        shll2   r9
        mov.l   ky13, r0
        sub     r0, r9
        sub     r2, r9                  ! from a to the middle of the first line, 1/16
        mov     r9, r7
        shll8   r7
        shll2   r7
        shll2   r7
        mov.l   @r4, r1                 ! x
        mov.l   @r5, r2
        sub     r1, r2
        mov.w   k16384b, r0
        add     r0, r1
        shll16  r1                      ! + 1024 points
        mov     #16, r0
        cmp/ge  r0, r8
        mov.l   @(4, r10), r8
        bf      tiny
        dmuls.l r8, r2
        shll8   r8
        shll2   r8
        shll2   r8                      ! 2^32 / dy, only its upper 20 bits
        sts     macl, r2                ! the slope; it fits: |dx| < 2^15, dy >= 16
        mov.l   r2, @(SX, r13)
        dmuls.l r7, r2
        sts     mach, r6
        sts     macl, r0
        cmp/pz  r2
        bt      4f
        extu.w  r0, r3
        tst     r3, r3
        bt      4f
        add     #1, r1
4:      xtrct   r6, r0
        add     r0, r1
        mov.l   r1, @r13
        mov     #NA, r0
        mov.l   @(r0, r14), r3
        tst     r3, r3
        bt      sidedone
        mov     r13, r10
        add     #A, r10
        add     #12, r4
        add     #12, r5
        .align  2
6:      mov.l   @r4+, r1                ! each value: slope = (b - a) * inv >> 4, first = a * 4096 + slope * off / 16 (cut towards 0)
        mov.l   @r5+, r2
        sub     r1, r2
        dmuls.l r8, r2
        shll8   r1
        shll2   r1
        shll2   r1
        sts     mach, r6
        sts     macl, r2
        xtrct   r6, r2
        dmuls.l r7, r2
        mov.l   r2, @(20, r10)
        cmp/pz  r2
        sts     macl, r0
        sts     mach, r6
        bt      7f
        extu.w  r0, r2
        tst     r2, r2
        bt      7f
        add     #1, r1
7:      xtrct   r6, r0
        add     r0, r1
        mov.l   r1, @r10
        dt      r3
        bf/s    6b
        add     #4, r10
sidedone:
        rts
        mov     #0, r0
        .align  2
ky13:   .long   131072
k16384b: .word  16384
        .align  2
! less than a line high, so there is only this one line. The slopes can be too large: x's is refused then, the others stop at 2^28 - 1
tiny:   dmuls.l r8, r2
        sts     mach, r6
        sts     macl, r2
        mov     r2, r0
        shll    r0
        subc    r0, r0                  ! the sign of the lower half
        cmp/eq  r0, r6
        bf      toosteep
        mov.l   r2, @(SX, r13)
        dmuls.l r7, r2
        sts     mach, r6
        sts     macl, r0
        cmp/pz  r2
        bt      4f
        extu.w  r0, r3
        tst     r3, r3
        bt      4f
        add     #1, r1
4:      xtrct   r6, r0
        add     r0, r1
        mov.l   r1, @r13
        mov     #NA, r0
        mov.l   @(r0, r14), r3
        tst     r3, r3
        bt      sidedone
        mov     r13, r10
        add     #A, r10
        add     #12, r4
        add     #12, r5
6:      mov.l   @r4+, r1
        mov.l   @r5+, r2
        sub     r1, r2
        dmuls.l r8, r2
        shll8   r1
        shll2   r1
        shll2   r1
        sts     mach, r6
        sts     macl, r2
        mov     r6, r0
        cmp/pl  r6                      ! 2^32 and more
        bt      8f
        cmp/eq  #0, r0
        bt      9f
        cmp/eq  #-1, r0                 ! below -2^32 + 16
        bf      10f
        mov     #15, r0
        cmp/hi  r0, r2
        bf      10f
9:      shlr2   r2
        shlr2   r2
        shll16  r6
        shll8   r6
        shll2   r6
        shll2   r6
        or      r6, r2
        bra     11f
        nop
8:      mov.l   kmost, r2
        bra     11f
        nop
10:     mov.l   kleast, r2
11:     dmuls.l r7, r2
        mov.l   r2, @(20, r10)
        cmp/pz  r2
        sts     macl, r0
        sts     mach, r6
        bt      7f
        extu.w  r0, r2
        tst     r2, r2
        bt      7f
        add     #1, r1
7:      xtrct   r6, r0
        add     r0, r1
        mov.l   r1, @r10
        dt      r3
        bf/s    6b
        add     #4, r10
        rts
        mov     #0, r0
toosteep:
        rts
        mov     #1, r0
        .align  2
kmost:  .long   0x0fffffff
kleast: .long   -0x0fffffff

! ---------------------------------------------------------------- lines
! r13, r12 the edges, r14 Fill, r11 the line's start less 1024 points.
! head: steps x; r5 = where, r6 = points, r2 = the span's length, r0 = whole points from the left edge to the first point drawn. r1 to r4, r10 used
! ---------------------------------------------------------------- textures
! From the values to the numbers that the loops use. u r9, slope r8; v r1, slope r10; r0 = points to skip. Afterwards
! r1 = (sheet + place) / 2, r2, r3 = the fractions of u, v, r4, r7 = their steps, r8 = the whole step, r9 = width - 1
        .macro  ready
        tst     r0, r0
        bt      2f
        cmp/eq  #1, r0
        bt      1f
        mul.l   r0, r8
        nop
        sts     macl, r2
        mul.l   r0, r10
        add     r2, r9
        sts     macl, r2
        bra     2f
        add     r2, r1
1:      add     r8, r9
        add     r10, r1
2:      mov     #16, r0
        shll8   r0
        dmuls.l r0, r8
        sts     macl, r4
        sts     mach, r8
        dmuls.l r0, r10
        sts     macl, r7
        sts     mach, r10
        dmuls.l r0, r9
        sts     macl, r2
        sts     mach, r9
        dmuls.l r0, r1
        mov.l   @(WIDE, r14), r0
        sts     macl, r3
        sts     mach, r1
        mul.l   r0, r10
        sts     macl, r10
        mul.l   r0, r1
        add     r10, r8
        mov.l   @(HALF, r14), r0
        sts     macl, r1
        add     r9, r1
        mov.l   @(WM, r14), r9
        add     r0, r1
        .endm
        ! r6 points to r5, sixteen in a round
        .macro  draw
        .align  2                       ! twelve instructions to 1:, so that nothing is put between braf and it
        neg     r6, r0
        and     #15, r0
        add     r0, r0
        sub     r0, r5
        mov     r0, r10
        shll2   r0
        add     r10, r0
        add     r0, r0
        add     #15, r6
        shlr2   r6
        braf    r0
        shlr2   r6
1:
        .set    I, 0
        .rept   16
        mov     r1, r0
        add     r0, r0
        mov.w   @r0, r0
        addc    r7, r3
        subc    r10, r10
        and     r9, r10
        mov.w   r0, @(I, r5)
        addc    r10, r1
        addc    r4, r2
        addc    r8, r1
        .set    I, I + 2
        .endr
        dt      r6
        bt/s    2f
        add     #32, r5
        bra     1b
        nop
2:
        .endm
        ! u and v for one class of lengths; outside of the sheet: the slow way
        .macro  uv n, c, shift
\n\()_\c:
        reciprocal
        value   0, r9, r8, \shift
        mov.l   @(UOUT, r14), r3
        tst     r3, r4
        bf      \n\()_\c\()_wrap
        value   1, r1, r10, \shift
        mov.l   @(VOUT, r14), r3
        tst     r3, r4
        bt      \n\()_ready
        bra     \n\()_slow
        nop
\n\()_\c\()_wrap:
        bra     \n\()_slow1
        nop
        .endm

        .macro  texwalk n
        .align  2
        tail    \n
\n\()_jone: bra \n\()_one
        nop
        .align  4
\n:     head    \n
        mov     #1, r3
        cmp/eq  r3, r2
        bt      \n\()_jone
        bylength \n
        uv      \n, a, 0
        .align  2
\n\()_ready:
        ready
        .endm
        .macro  texend n
        .align  2
\n\()_none:
        step    0
        step    1
        next    \n
        ! a span no longer than a point has only one: the left edge's values, or, if that is not on it, the right one's
\n\()_one:
        tst     r0, r0
        bt/s    1f
        mov     r13, r8
        mov     r12, r8
1:      mov.l   @(A, r8), r9
        mov.l   @(A+4, r8), r10
        step    0
        step    1
        mov     #0, r8
        mov     r10, r1
        mov.l   @(UOUT, r14), r3
        tst     r3, r9
        bf      \n\()_slow
        mov.l   @(VOUT, r14), r3
        tst     r3, r10
        bf      \n\()_slow
        mov     #0, r0
        bra     \n\()_ready
        mov     #0, r10
        uv      \n, b, 2
        uv      \n, c, 4
        uv      \n, d, 6
\n\()_long:
        step    0
\n\()_slow1:
        step    1
\n\()_slow:                             ! in C, from the edges, that have been stepped already
        mov     r14, r4
        mov     r13, r5
        mov     r12, r6
        mov     r11, r7
        mov.l   \n\()_kslow, r0
        sts.l   pr, @-r15
        jsr     @r0
        nop
        bra     \n\()_slowdone
        lds.l   @r15+, pr
        .align  2
\n\()_kslow: .long _slowline
\n\()_slowdone:
        next    \n
        .endm

        texwalk plain
        draw
        next    plain
        texend  plain

! the same with even light and haze: result = (colour * light + haze) / 32 for red, green and blue at once, green in the upper half
! r12 = the mask of the three parts, r13 = light, r14 = haze
        texwalk even_
        mov.l   r11, @-r15
        mov.l   r12, @-r15
        mov.l   r13, @-r15
        mov.l   r14, @-r15
        mov.l   even_mask, r12
        mov.l   @(COLOR, r14), r13
        mov.l   @(HAZE, r14), r14
        bra     1f
        nop
        .align  2
even_mask: .long 0x03e07c1f
        .align  2
1:      mov     r1, r0
        add     r0, r0
        mov.w   @r0, r0
        addc    r7, r3
        subc    r10, r10
        mov     r0, r11
        shll16  r11
        or      r0, r11
        and     r12, r11
        and     r9, r10
        mul.l   r13, r11
        addc    r10, r1
        addc    r4, r2
        addc    r8, r1
        sts     macl, r11
        add     r14, r11
        shlr2   r11
        shlr2   r11
        shlr    r11
        and     r12, r11
        mov     r11, r0
        shlr16  r0
        or      r11, r0
        mov.w   r0, @r5
        dt      r6
        bf/s    1b
        add     #2, r5
        mov.l   @r15+, r14
        mov.l   @r15+, r13
        mov.l   @r15+, r12
        mov.l   @r15+, r11
        next    even_
        texend  even_

! light and haze that change: the points first go to a line in memory, unless they are all in full light and without haze
        .macro  skipped v, s            ! the first point's value
        tst     r0, r0
        bt      2f
        mul.l   r0, \s
        nop
        sts     macl, r3
        add     r3, \v
2:
        .endm
        .macro  lightclass c, shift
light_\c:
        reciprocal
        value   2, r9, r8, \shift
        skipped r9, r8
        mov.l   r9, @(LV, r14)
        mov.l   r8, @(LS, r14)
        mov     r4, r1
        value   3, r9, r8, \shift
        skipped r9, r8
        mov.l   r9, @(HV, r14)
        mov.l   r8, @(HS, r14)
        or      r1, r4
        mov     #-16, r3
        shll16  r3
        shll8   r3
        tst     r3, r4                  ! something below 0?
        bf      light_\c\()_out
        ! all in full light, 31, and without haze? The first and the last point tell. COLOR = 1: yes
        add     #-1, r6
        mul.l   r6, r8
        mov.l   @(LS, r14), r2
        mov.l   @(LV, r14), r1
        sts     macl, r3
        mul.l   r6, r2
        add     r9, r3
        or      r9, r3
        add     #1, r6
        sts     macl, r2
        mov     #31, r4
        shll8   r4
        shll8   r4
        shll2   r4
        shll2   r4
        shll2   r4
        shll    r4
        add     r1, r2
        and     r1, r2
        xor     r4, r2
        or      r3, r2
        tst     r4, r2
        movt    r2
        mov.l   r2, @(COLOR, r14)
        value   0, r9, r8, \shift
        mov.l   @(UOUT, r14), r3
        tst     r3, r4
        bf      light_\c\()_wrap
        value   1, r1, r10, \shift
        mov.l   @(VOUT, r14), r3
        tst     r3, r4
        bt      light_\c\()_done
        bra     light_slow
        nop
light_\c\()_done:
        .endm
        .macro  lightouts c
light_\c\()_out: bra light_slow2
        nop
light_\c\()_wrap: bra light_slow1
        nop
        .endm

        .align  2
        tail    light
light_jone: bra light_one
        nop
        .align  4
light:  head    light
        mov     #1, r3
        cmp/eq  r3, r2
        bt      light_jone
        bylength light
        lightclass a, 0
light_ready:
        ready
        mov.l   @(COLOR, r14), r0
        mov.l   r6, @-r15
        mov.l   r5, @-r15
        tst     r0, r0
        bf      1f
        mov.l   @(LINE, r14), r5
1:      draw
        mov.l   @r15+, r5
        mov.l   @(COLOR, r14), r0
        mov.l   @r15+, r6
        tst     r0, r0
        bt      light_blend             ! not 1f: the macro has a label 1, too
        next    light
light_blend:
! the line from memory to the picture. r1 light 0..32, r2 what haze adds, r3 the mask, r4 from, r5 to, r6 points, r7 and r9 the fractions of light and
! haze, r8, r10 their steps, r12 light 0..31, r13, r14 what a carry adds to light and haze
        mov.l   r12, @-r15
        mov.l   @(LV, r14), r12
        mov.l   @(LS, r14), r8
        mov.l   @(HV, r14), r2
        mov.l   @(HS, r14), r10
        mov.l   @(LINE, r14), r4
        mov.l   r11, @-r15
        mov.l   r13, @-r15
        mov.l   r14, @-r15
        mov.l   light_round, r0
        mov.l   r0, @-r15               ! what is added before the points are divided by 32
        mov.l   @(SKY, r14), r14
        mov     #2, r3
        shll8   r3                      ! 512: a whole step in the upper, the fraction in the lower half
        dmulu.l r3, r12
        mov     #1, r13
        sts     macl, r7
        sts     mach, r12
        dmuls.l r3, r8
        cmp/pz  r8
        sts     macl, r8
        sts     mach, r0
        bt      1f
        mov     #-2, r1                 ! falling: count the other way
        shll8   r1
        sub     r7, r1
        mov     r1, r7
        mov     #-1, r13
        neg     r8, r8
        tst     r8, r8                  ! -8.0 is a whole -8
        bt      1f
        not     r0, r0
1:      tst     r0, r0
        bf      light_fast1             ! more than a shade from point to point
        dmulu.l r3, r2
        sts     macl, r9
        sts     mach, r2
        mul.l   r14, r2
        cmp/pz  r10
        sts     macl, r2
        dmuls.l r3, r10
        mov.l   @r15, r0
        sts     macl, r10
        add     r0, r2                  ! haze * sky + rounding
        sts     mach, r0
        bt      1f
        mov     #-2, r1
        shll8   r1
        sub     r9, r1
        mov     r1, r9
        neg     r14, r14
        neg     r10, r10
        tst     r10, r10
        bt      1f
        not     r0, r0
1:      tst     r0, r0
        bf      light_fast1
        mov.l   light_mask, r3
        mov     r12, r1
        shlr2   r1
        shlr2   r1
        bra     light_loop
        add     r12, r1
light_fast1:
        bra     light_fast
        nop
        .align  2
light_round: .long 0x02004010
light_mask: .long 0x03e07c1f
light_l:                                ! the light changes by one
        add     r13, r12
        mov     r12, r1
        shlr2   r1
        shlr2   r1
        bra     light_2
        add     r12, r1
        .align  2
light_loop:
        mov.w   @r4+, r0
        mov     r0, r11
        shll16  r11
        or      r0, r11
        and     r3, r11
        mul.l   r1, r11
        addc    r8, r7
        bt      light_l
light_2:
        sts     macl, r11
        add     r2, r11
        addc    r10, r9
        bt      light_h
light_3:
        shlr2   r11
        shlr2   r11
        shlr    r11
        and     r3, r11
        mov     r11, r0
        shlr16  r0
        or      r11, r0
        mov.w   r0, @r5
        dt      r6
        bf/s    light_loop
        add     #2, r5
light_end:
        add     #4, r15
        mov.l   @r15+, r14
        mov.l   @r15+, r13
        mov.l   @r15+, r11
        mov.l   @r15+, r12
        next    light
light_h:
        bra     light_3
        add     r14, r2

! light or haze change by more than a shade from one point to the next: both reckoned anew for each. r7 light, r8 its slope, r9 haze, r10 its slope
light_fast:
        mov.l   @(4, r15), r14
        mov.l   @(LV, r14), r7
        mov.l   @(LS, r14), r8
        mov.l   @(HV, r14), r9
        mov.l   @(HS, r14), r10
        mov.l   @(SKY, r14), r13
        mov.l   light_mask2, r3
        mov.l   light_round2, r14
        .align  2
1:      mov     r9, r2
        shlr16  r2
        shlr2   r2
        shlr2   r2
        shlr2   r2
        shlr    r2
        mul.l   r13, r2
        mov     r7, r1
        shlr16  r1
        shlr2   r1
        shlr2   r1
        shlr2   r1
        shlr    r1
        mov     r1, r0
        shlr2   r0
        shlr2   r0
        add     r0, r1
        sts     macl, r2
        mov.w   @r4+, r0
        add     r14, r2
        mov     r0, r11
        shll16  r11
        or      r0, r11
        and     r3, r11
        mul.l   r1, r11
        add     r8, r7
        add     r10, r9
        sts     macl, r11
        add     r2, r11
        shlr2   r11
        shlr2   r11
        shlr    r11
        and     r3, r11
        mov     r11, r0
        shlr16  r0
        or      r11, r0
        mov.w   r0, @r5
        dt      r6
        bf/s    1b
        add     #2, r5
        bra     light_end
        nop
        .align  2
light_round2: .long 0x02004010
light_mask2: .long 0x03e07c1f

        lightouts a
        lightclass b, 2
        bra     light_ready
        nop
        lightouts b
        lightclass c, 4
        bra     light_ready
        nop
        lightouts c
        lightclass d, 6
        bra     light_ready
        nop
        lightouts d
light_one:
        tst     r0, r0
        bt/s    1f
        mov     r13, r8
        mov     r12, r8
1:      mov.l   @(A, r8), r9
        mov.l   @(A+4, r8), r10
        mov.l   @(A+8, r8), r0
        mov.l   @(A+12, r8), r7
        step    0
        step    1
        step    2
        step    3
        mov.l   r0, @(LV, r14)
        mov.l   r7, @(HV, r14)
        mov     #0, r8
        mov.l   r8, @(LS, r14)
        mov.l   r8, @(HS, r14)
        mov.l   r8, @(COLOR, r14)
        mov     #-16, r3
        shll16  r3
        shll8   r3
        or      r7, r0
        tst     r3, r0
        bf      light_slow
        mov.l   @(UOUT, r14), r3
        tst     r3, r9
        bf      light_slow
        mov.l   @(VOUT, r14), r3
        mov     r10, r1
        tst     r3, r10
        bf      light_slow
        mov     #0, r0
        bra     light_ready
        mov     #0, r10
        .align  2
light_none:
        step    0
        step    1
        step    2
        step    3
        next    light
light_long:
        step    2
        step    3
light_slow2:
        step    0
light_slow1:
        step    1
light_slow:
        mov     r14, r4
        mov     r13, r5
        mov     r12, r6
        mov     r11, r7
        mov.l   light_kslow, r0
        sts.l   pr, @-r15
        jsr     @r0
        nop
        bra     light_slowdone
        lds.l   @r15+, pr
        .align  2
light_kslow: .long _slowline
light_slowdone:
        next    light

! ---------------------------------------------------------------- tiles in 8 bits with lit palettes: one level for the line, everything wraps
        .macro  uvlow c, shift
pal_\c:
        reciprocal
        value   0, r9, r8, \shift
        value   1, r1, r10, \shift
        bra     pal_ready
        nop
        .endm
        .align  2
        tail    pal
pal_jone: bra   pal_one
        nop
        .align  4
pal:    head    pal
        mov     #1, r3
        cmp/hs  r2, r3
        bt      pal_jone
        bylength pal
        uvlow   a, 0
        .align  2
pal_ready:                              ! u r9, slope r8; v r1, slope r10; r0 = points to skip
        tst     r0, r0
        bt      2f
        mul.l   r0, r8
        sts     macl, r2
        mul.l   r0, r10
        add     r2, r9
        sts     macl, r2
        add     r2, r1
2:      mov.l   @(WIDE, r14), r2
        mul.l   r2, r1
        shlr2   r9
        shlr2   r9
        sts     macl, r3
        mul.l   r2, r10
        shlr2   r8
        shlr2   r8
        sts     macl, r7
        mov     r9, r1
        mov     r8, r4
        ! the light in the middle of the line
        mov.l   @(A+8, r13), r2
        mov.l   @(SA+8, r13), r0
        add     r2, r0
        mov.l   r0, @(A+8, r13)
        mov.l   @(A+8, r12), r9
        mov.l   @(SA+8, r12), r0
        add     r9, r0
        mov.l   r0, @(A+8, r12)
        shar    r2
        shar    r9
        add     r9, r2
        cmp/pz  r2
        bt      1f
        mov     #0, r2
1:      shlr16  r2
        shlr2   r2
        shlr2   r2
        shlr2   r2
        shlr    r2
        shll8   r2
        mov.l   @(COLOR, r14), r0
        add     r0, r2
        mov.l   r12, @-r15
        mov     r2, r12
        mov.l   @(HALF, r14), r8
        mov.l   @(WM, r14), r9
        mov.l   @(VOUT, r14), r10
        ! r6 points to r5, eight in a round of 22 bytes each
        neg     r6, r0
        and     #7, r0
        mov     r0, r2
        add     r2, r2
        sub     r2, r5
        mov     r2, r0
        shll2   r0
        add     r2, r0
        add     r0, r0
        add     r2, r0
        add     #7, r6
        shlr2   r6
        braf    r0
        shlr    r6
1:
        .set    I, 0
        .rept   8
        mov     r3, r0
        and     r10, r0
        mov     r1, r2
        and     r9, r2
        or      r2, r0
        shlr16  r0
        mov.b   @(r0, r8), r0
        add     r4, r1
        mov.w   @(r0, r12), r0
        add     r7, r3
        mov.w   r0, @(I, r5)
        .set    I, I + 2
        .endr
        dt      r6
        bt/s    2f
        add     #16, r5
        bra     1b
        nop
2:      mov.l   @r15+, r12
        next    pal
        .align  2
pal_none:
        step    0
        step    1
        step    2
        step    3
        next    pal
pal_one:
        tst     r0, r0
        bt/s    1f
        mov     r13, r8
        mov     r12, r8
1:      mov.l   @(A, r8), r9
        mov.l   @(A+4, r8), r10
        step    0
        step    1
        mov     #0, r8
        mov     r10, r1
        mov     #0, r0
        bra     pal_ready
        mov     #0, r10
        uvlow   b, 2
        uvlow   c, 4
        uvlow   d, 6
pal_long:
        step    0
        step    1
        step    2
        step    3
        mov     r14, r4
        mov     r13, r5
        mov     r12, r6
        mov     r11, r7
        mov.l   pal_kslow, r0
        sts.l   pr, @-r15
        jsr     @r0
        nop
        lds.l   @r15+, pr
        next    pal
        .align  2
pal_kslow: .long _slowline

! 8 bits with haze: light and haze go on every 8 points (r3d.h: MIST). r11 = both, 16 bits each, haze above; r13 = their step; r12 = the palette
        .macro  mistpal
        mov     r11, r0
        rotl    r0
        rotl    r0
        rotl    r0
        and     #7, r0
        mov.l   kmist, r2
        extu.w  r11, r12
        mov.b   @(r0, r2), r0
        shlr8   r12
        shlr2   r12
        shlr2   r12
        add     r12, r0
        mov.l   @(COLOR, r14), r12
        shll8   r0
        add     r0, r12
        .endm
        .macro  mistuv c, shift
mist_\c:
        reciprocal
        value   2, r9, r8, \shift
        value   3, r1, r10, \shift
        mov.l   r9, @(LV, r14)
        mov.l   r8, @(LS, r14)
        mov.l   r1, @(HV, r14)
        mov.l   r10, @(HS, r14)
        value   0, r9, r8, \shift
        value   1, r1, r10, \shift
        bra     mist_ready
        nop
        .endm
        .align  2
        tail    mist
mist_jone: bra  mist_one
        nop
        .align  4
mist:   head    mist
        mov     #1, r3
        cmp/hs  r2, r3
        bt      mist_jone
        bylength mist
        mistuv  a, 0
        .align  2
mist_ready:
        tst     r0, r0
        bt      2f
        mul.l   r0, r8
        sts     macl, r2
        mul.l   r0, r10
        add     r2, r9
        sts     macl, r2
        add     r2, r1
        mov.l   @(LS, r14), r2
        mul.l   r0, r2
        mov.l   @(LV, r14), r3
        sts     macl, r2
        add     r2, r3
        mov.l   r3, @(LV, r14)
        mov.l   @(HS, r14), r2
        mul.l   r0, r2
        mov.l   @(HV, r14), r3
        sts     macl, r2
        add     r2, r3
        mov.l   r3, @(HV, r14)
2:      mov.l   @(WIDE, r14), r2
        mul.l   r2, r1
        shlr2   r9
        shlr2   r9
        sts     macl, r3
        mul.l   r2, r10
        shlr2   r8
        shlr2   r8
        sts     macl, r7
        mov     r9, r1
        mov     r8, r4
        mov.l   r11, @-r15
        mov.l   r12, @-r15
        mov.l   r13, @-r15
        mov.l   kbias, r2
        mov.l   @(LV, r14), r11
        mov.l   @(HV, r14), r0
        add     r2, r11
        add     r2, r0
        shlr8   r11
        shlr8   r0
        shlr2   r11
        shlr2   r0
        shlr2   r11
        shlr2   r0
        shll16  r0
        or      r0, r11
        mov.l   k20, r2                 ! >> 12
        mov.l   @(LS, r14), r0
        dmuls.l r0, r2
        mov.l   @(HS, r14), r0
        sts     mach, r13
        dmuls.l r0, r2
        sts     mach, r0
        shll16  r0
        add     r0, r13
        mistpal
        mov.l   @(HALF, r14), r8
        mov.l   @(WM, r14), r9
        mov.l   @(VOUT, r14), r10
        neg     r6, r0
        and     #7, r0
        mul.l   r0, r13                 ! as if a whole eight had begun
        shll2   r13
        shll    r13
        sts     macl, r2
        sub     r2, r11
        mov     r0, r2
        add     r2, r2
        sub     r2, r5
        mov     r2, r0
        shll2   r0
        add     r2, r0
        add     r0, r0
        add     r2, r0
        add     #7, r6
        shlr2   r6
        braf    r0
        shlr    r6
1:
        .set    I, 0
        .rept   8
        mov     r3, r0
        and     r10, r0
        mov     r1, r2
        and     r9, r2
        or      r2, r0
        shlr16  r0
        mov.b   @(r0, r8), r0
        add     r4, r1
        mov.w   @(r0, r12), r0
        add     r7, r3
        mov.w   r0, @(I, r5)
        .set    I, I + 2
        .endr
        dt      r6
        bt/s    2f
        add     #16, r5
        tst     r13, r13
        bt      3f
        add     r13, r11
        mistpal
3:      bra     1b
        nop
2:      mov.l   @r15+, r13
        mov.l   @r15+, r12
        mov.l   @r15+, r11
        next    mist
        .align  2
kbias:  .long   0x40000
k20:    .long   0x100000
kmist:  .long   mistrow
mistrow: .byte  0, 16, 30, 42, 52, 60, 66, 70
mist_none:
        step    0
        step    1
        step    2
        step    3
        next    mist
mist_one:
        tst     r0, r0
        bt/s    1f
        mov     r13, r8
        mov     r12, r8
1:      mov.l   @(A+8, r8), r9
        mov.l   @(A+12, r8), r10
        mov.l   r9, @(LV, r14)
        mov.l   r10, @(HV, r14)
        mov.l   @(A, r8), r9
        mov.l   @(A+4, r8), r10
        step    0
        step    1
        step    2
        step    3
        mov     #0, r8
        mov.l   r8, @(LS, r14)
        mov.l   r8, @(HS, r14)
        mov     r10, r1
        mov     #0, r0
        bra     mist_ready
        mov     #0, r10
        mistuv  b, 2
        mistuv  c, 4
        mistuv  d, 6
mist_long:
        step    0
        step    1
        step    2
        step    3
        mov     r14, r4
        mov     r13, r5
        mov     r12, r6
        mov     r11, r7
        mov.l   mist_kslow, r0
        sts.l   pr, @-r15
        jsr     @r0
        nop
        lds.l   @r15+, pr
        next    mist
        .align  2
mist_kslow: .long _slowline

!   void wallcolumn(u16 *to, s32 n, s32 v, s32 step, const u8 *texels, const u16 *pal)      n > 0 points down a column of the picture
! texels: the texture's column, one byte after the other. The loop of X-Men (32X prototype, 0x20248C0): six instructions a point, 16 points a round
        .align  4
        .global _wallcolumn
_wallcolumn:
        mov.l   r8, @-r15
        mov     r6, r2
        mov.l   @(4, r15), r1
        shll16  r2                      ! the fraction
        mov.l   @(8, r15), r8
        shlr16  r6
        add     r6, r1
        mov     r7, r3
        shll16  r3
        shlr16  r7
        neg     r5, r0
        and     #15, r0
        shll2   r0                      ! 12 bytes for each point left out
        mov     r0, r6
        add     r0, r0
        add     r6, r0
        add     #15, r5
        shlr2   r5
        shlr2   r5
        mov.w   kdown, r6
        braf    r0
        clrt
1:      .rept   16
        mov.b   @r1, r0
        addc    r3, r2
        mov.w   @(r0, r8), r0
        addc    r7, r1
        mov.w   r0, @r4
        add     r6, r4
        .endr
        dt      r5
        bf      1b
        rts
        mov.l   @r15+, r8
kdown:  .word   640
        .align  2

!   void floorrow(u16 *end, s32 n, u32 u, s32 du, const u8 *row, const u16 *pal, u32 mask)      n > 0 points of a row, from the right to the left, end - 1 first
! u 16.16; mask: the texture's width less one, it repeats. Six instructions a point
        .align  4
        .global _floorrow
_floorrow:
        mov.l   r8, @-r15
        mov     r5, r0
        mov.l   @(4, r15), r1
        neg     r0, r0
        mov.l   @(8, r15), r8
        and     #15, r0
        mov.l   @(12, r15), r3
        shll2   r0                      ! 12 bytes for each point left out
        mov     r0, r2
        add     r0, r0
        add     r2, r0
        add     #15, r5
        shlr2   r5
        shlr2   r5
        neg     r7, r7
        braf    r0
        nop
1:      .rept   16
        swap.w  r6, r0
        and     r3, r0
        mov.b   @(r0, r1), r0
        add     r7, r6
        mov.w   @(r0, r8), r0
        mov.w   r0, @-r4
        .endr
        dt      r5
        bf      1b
        rts
        mov.l   @r15+, r8
        .align  2
