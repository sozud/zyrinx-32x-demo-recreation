! The polygons of the list that m32x/port/fast.h makes, for the SH-2: one colour (PLAIN) and shaded (HAZE).
! The same points as fillPoly in src/r3d.c.
!
!   void polylist(const void *at, const void *end, Fill *f) the records from at to end, one after the other, in rows f->band0 to f->band1 - 1
!
! f->other(h, y, y1) is called for every other kind of record, and for the shaded ones that this can't do: corners beyond 1024 points sideways and
! sides that run more than 2048 points in a line.
!
! One colour: a side is 64 bits, whole points (rounded up already) in the upper half: two addc a line, and nothing to shift.
! Shaded: x, the reciprocal and the stepping of colours as fill.s describes them.

        .include "fill.i"

        .section .hot, "ax"
        .align  4
        .global _polylist
_polylist:
        mov.l   r8, @-r15
        mov.l   r9, @-r15
        mov.l   r10, @-r15
        mov.l   r11, @-r15
        mov.l   r12, @-r15
        mov.l   r13, @-r15
        mov.l   r14, @-r15
        sts.l   pr, @-r15
        mov     r6, r14
        mov     #ENDLIST, r0
        bra     list_first
        mov.l   r5, @(r0, r14)
        .align  2
list_next:
        mov     #AT, r0
        mov.l   @(r0, r14), r4
        mov.w   @r4, r0
        add     r0, r4                  ! size
list_first:
        mov     #ENDLIST, r0
        mov.l   @(r0, r14), r1
        mov     #BAND0, r0
        mov.l   @(r0, r14), r2
        cmp/hs  r1, r4
        mov     #BAND1, r0
        bt/s    list_done
        mov.l   @(r0, r14), r3
        mov     #AT, r0
        mov.l   r4, @(r0, r14)
        mov.w   @(4, r4), r0
        cmp/ge  r0, r2
        mov     r0, r5
        bf      1f
        mov     r2, r5
1:      mov.w   @(6, r4), r0
        cmp/ge  r0, r3
        mov     r0, r6
        bt      2f
        mov     r3, r6
2:      cmp/gt  r5, r6
        bf      list_next
        mov.b   @(9, r4), r0
        mov     #1, r1
        cmp/hi  r1, r0
        bf      list_draw
list_other:                             ! r4 the record, r5, r6 the rows
        mov     #OTHER, r0
        mov.l   @(r0, r14), r0
        jsr     @r0
        nop
        bra     list_next
        nop
list_done:
        lds.l   @r15+, pr
        mov.l   @r15+, r14
        mov.l   @r15+, r13
        mov.l   @r15+, r12
        mov.l   @r15+, r11
        mov.l   @r15+, r10
        mov.l   @r15+, r9
        rts
        mov.l   @r15+, r8
        .align  2
list_draw:
        mov     #YNOW, r0
        mov.l   r5, @(r0, r14)
        mov     #YEND, r0
        mov.l   r6, @(r0, r14)
        mov.w   p640, r0
        muls.w  r0, r5
        mov     #PICT, r0
        mov.l   @(r0, r14), r11
        sts     macl, r1
        add     r1, r11                 ! the row
        mov.b   @(8, r4), r0
        mov     r0, r2                  ! corners
        mov.b   @(10, r4), r0
        mov     r0, r3                  ! the highest
        add     #-1, r2
        shll2   r2
        shll    r2
        shll2   r3
        shll    r3
        mov.b   @(9, r4), r0
        tst     r0, r0
        mov.w   @(2, r4), r0
        bt/s    1f
        add     #12, r4
        bra     shaded
        nop

! ---------------------------------------------------------------- one colour
! r1, r2 the left side (fraction, whole points), r3, r4 its slope, r7, r8 and r9, r10 the right one, r11 the row, r12 the colour, r13 320, r14 lines
1:      extu.w  r0, r5
        swap.w  r0, r0
        xtrct   r5, r0                  ! twice
        mov.l   r0, @(COLOR, r14)
        add     r4, r2                  ! the last corner
        add     r4, r3
        mov.l   r2, @(LASTP, r14)
        mov.l   r4, @(FIRSTP, r14)
        mov.l   r3, @(CURL, r14)
        mov.l   r3, @(CURR, r14)
        bsr     flatside
        mov     #-8, r3
        mov     r8, r1
        mov     r9, r2
        mov     r10, r12
        mov     r13, r5
        mov.l   r1, @-r15
        mov.l   r2, @-r15
        mov.l   r12, @-r15
        mov.l   r5, @-r15
        bsr     flatside
        mov     #8, r3
        mov.l   @r15+, r4
        mov.l   @r15+, r3
        mov.l   @r15+, r2
        mov.l   @r15+, r1
        mov     r8, r7
        mov     r9, r8
        mov     r10, r9
        mov     r13, r10
        ! how far both sides go
flat_part:
        mov     #YNOW, r0
        mov.l   @(r0, r14), r5
        mov     #YEND, r0
        mov.l   @(r0, r14), r6
        mov.l   @(ENDL, r14), r12
        mov.l   @(ENDR, r14), r13
        cmp/gt  r12, r6
        bf      1f
        mov     r12, r6
1:      cmp/gt  r13, r6
        bf      2f
        mov     r13, r6
2:      mov     #YNOW, r0
        mov.l   r6, @(r0, r14)
        sub     r5, r6
        mov.l   @(COLOR, r14), r12
        mov.w   p320, r13
        mov.l   r14, @-r15
        mov     r6, r14
        .align  2
flat_line:
        mov     r2, r5
        mov     r8, r6
        addc    r3, r1
        addc    r4, r2
        addc    r9, r7
        addc    r10, r8
        cmp/gt  r6, r5
        bt      flat_turned
flat_1: cmp/pz  r5
        bf      flat_left
flat_2: cmp/gt  r13, r6
        bt      flat_right
flat_3: sub     r5, r6
        cmp/pl  r6
        bf      flat_next
        add     r5, r5
        add     r11, r5
        run     r12, flat_next
flat_next:
        add     r13, r11
        dt      r14
        bf/s    flat_line
        add     r13, r11
        ! the next part
        mov.l   @r15+, r14
        mov     #YNOW, r0
        mov.l   @(r0, r14), r5
        mov     #YEND, r0
        mov.l   @(r0, r14), r6
        cmp/ge  r6, r5
        bt      list_jnext
        mov.l   @(ENDL, r14), r6
        cmp/ge  r6, r5
        bf      1f
        mov.l   r7, @-r15
        mov.l   r8, @-r15
        mov.l   r9, @-r15
        mov.l   r10, @-r15
        bsr     flatside
        mov     #-8, r3
        mov     r8, r1
        mov     r9, r2
        mov     r10, r3
        mov     r13, r4
        mov.l   @r15+, r10
        mov.l   @r15+, r9
        mov.l   @r15+, r8
        mov.l   @r15+, r7
1:      mov     #YNOW, r0
        mov.l   @(r0, r14), r5
        mov.l   @(ENDR, r14), r6
        cmp/ge  r6, r5
        bf      flat_part
        mov.l   r1, @-r15
        mov.l   r2, @-r15
        mov.l   r3, @-r15
        mov.l   r4, @-r15
        bsr     flatside
        mov     #8, r3
        mov.l   @r15+, r4
        mov.l   @r15+, r3
        mov.l   @r15+, r2
        mov.l   @r15+, r1
        mov     r8, r7
        mov     r9, r8
        mov     r10, r9
        bra     flat_part
        mov     r13, r10
list_jnext:
        bra     list_next
        nop
flat_turned:
        mov     r5, r0
        mov     r6, r5
        bra     flat_1
        mov     r0, r6
flat_left:
        bra     flat_2
        mov     #0, r5
flat_right:
        bra     flat_3
        mov     r13, r6
        .align  2
p640:   .word   640
p320:   .word   320

! The next side with a line on it, r3: -8 for the left, 8 for the right one. In r8, r9 the place on line YNOW (rounded up; fraction, whole), r10, r13 the
! slope. r11, r14 stay
        .align  4
flatside:
        mov     #YNOW, r0
        mov.l   @(r0, r14), r9
        mov.l   @(FIRSTP, r14), r6
        mov.l   @(LASTP, r14), r7
        cmp/pl  r3
        bt      1f
        bra     2f
        mov.l   @(CURL, r14), r5
1:      mov.l   @(CURR, r14), r5
2:      mov     r5, r4
        add     r3, r5
        cmp/hs  r6, r5
        bt      3f
        mov     r7, r5
3:      cmp/hi  r7, r5
        bf      4f
        mov     r6, r5
4:      mov.l   @(4, r5), r8
        mov     r8, r1
        add     #15, r1
        shar    r1
        shar    r1
        shar    r1
        shar    r1
        cmp/gt  r9, r1
        bf      2b
        cmp/pl  r3
        bt      5f
        mov.l   r5, @(CURL, r14)
        bra     6f
        mov.l   r1, @(ENDL, r14)
5:      mov.l   r5, @(CURR, r14)
        mov.l   r1, @(ENDR, r14)
6:      mov.l   @(4, r4), r2            ! a's line
        sub     r2, r8                  ! dy, at least 1
        mov     #-1, r10
        shll8   r10                     ! the divider
        mov.l   r8, @r10
        mov     #16, r0
        shll16  r0
        mov.l   r0, @(4, r10)           ! 2^20 / dy, ready in 39 clocks
        shll2   r9
        shll2   r9
        sub     r2, r9                  ! from a to the middle of the first line, 1/16
        mov.l   @r4, r1                 ! x
        mov.l   @r5, r2
        sub     r1, r2
        ! the place, 2^32 for a point: x << 28 + 0xffff0000 (rounds up) + dx * (2^20 / dy * off << 8), the last cut towards 0 to 4096ths
        mov     #16, r0
        shll16  r0
        shll8   r0
        dmuls.l r0, r1
        mov     #-1, r7
        shll16  r7
        mov     #0, r6
        sts     macl, r4
        sts     mach, r5
        clrt
        addc    r7, r4
        addc    r6, r5
        mov.l   @(4, r10), r8
        mov     r8, r0
        mul.l   r8, r9
        shll8   r0
        shll2   r0
        shll2   r0                      ! for dy = 1 nothing is left, but then there is only this line
        sts     macl, r9
        dmuls.l r0, r2
        shll8   r9
        sts     macl, r10
        sts     mach, r13
        dmuls.l r9, r2
        cmp/pz  r2
        sts     macl, r8
        sts     mach, r9
        bt      7f
        mov.w   s4095, r0
        clrt
        addc    r0, r8
        addc    r6, r9
7:      mov     #-16, r0
        shll8   r0
        and     r0, r8
        clrt
        addc    r4, r8
        rts
        addc    r5, r9
        .align  2
s4095:  .word   4095
        .align  2

! ---------------------------------------------------------------- shaded
! r2 = 8 * (corners - 1), r3 = 8 * the first, r4 the corners, 16 bytes each
        .align  2
shaded: shll    r2
        shll    r3
        add     r4, r2
        add     r4, r3
        mov     #FIRST, r0
        mov.l   r4, @(r0, r14)
        mov     #LAST, r0
        mov.l   r2, @(r0, r14)
        mov     #EDGE0, r0
        mov     r14, r13
        add     r0, r13
        mov     r13, r12
        add     #ESIZE, r12
        mov     #0, r0
        mov.l   r0, @(REM, r13)
        mov.l   r0, @(REM, r12)
        mov.l   r3, @(CUR, r13)
        mov.l   r3, @(CUR, r12)
        mov.w   m2048, r0
        add     r0, r11
part:   mov.l   @(REM, r13), r0
        tst     r0, r0
        bf      1f
        bsr     side
        mov     #-16, r3
        tst     r0, r0
        bf      refuse2
1:      mov.l   @(REM, r12), r0
        tst     r0, r0
        bf      2f
        mov.l   r13, @-r15
        mov     r12, r13
        bsr     side
        mov     #16, r3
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
        mov.l   r12, @-r15
        mov.l   r13, @-r15
        mov.l   hshade, r0
        jsr     @r0
        mov.l   r1, @(LINES, r14)
        mov.l   @r15+, r13
        mov.l   @r15+, r12
        mov     #YNOW, r0
        mov.l   @(r0, r14), r3
        mov     #YEND, r0
        mov.l   @(r0, r14), r4
        cmp/ge  r4, r3
        bf      part
        bra     list_next
        nop
refuse2:                                ! from the beginning, in C. What is drawn already is right
        mov     #AT, r0
        mov.l   @(r0, r14), r4
        mov     #BAND0, r0
        mov.l   @(r0, r14), r5
        mov.w   @(4, r4), r0
        cmp/ge  r5, r0
        bf      1f
        mov     r0, r5
1:      mov     #YEND, r0
        bra     list_other
        mov.l   @(r0, r14), r6
        .align  2
hshade: .long   shade
m2048:  .word   -2048

! The next side with a line on it: r13 the edge, r3 the way to the next corner (-16, 16). r11 to r14 stay. r0 = 1: refused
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
3:      mov.l   @(4, r5), r8
        mov     r8, r1
        add     #15, r1
        shar    r1
        shar    r1
        shar    r1
        shar    r1
        cmp/gt  r9, r1
        bf      1b
        mov.l   r5, @(CUR, r13)
        sub     r9, r1
        mov.l   r1, @(REM, r13)
        mov.l   @(4, r4), r2            ! a's line
        sub     r2, r8                  ! dy, at least 1
        mov     #-1, r10
        shll8   r10                     ! the divider
        mov.l   r8, @r10
        mov     #16, r0
        shll16  r0
        mov.l   r0, @(4, r10)           ! 2^20 / dy, ready in 39 clocks
        shll2   r9
        shll2   r9
        sub     r2, r9                  ! from a to the middle of the first line, 1/16
        mov     #8, r0
        shll16  r0
        cmp/hs  r0, r9
        bt      toosteep
        mov     r9, r7
        shll8   r7
        shll2   r7
        shll2   r7
        mov.l   @r4, r1                 ! x
        mov.l   @r5, r2
        mov.w   k16384b, r0
        mov     r2, r3
        sub     r1, r2
        add     r0, r1
        add     r0, r3
        or      r1, r3
        mov.w   k8000b, r0
        tst     r0, r3
        bf      toosteep                ! far outside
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
        mov     #3, r3
        mov     r13, r10
        add     #A, r10
        add     #8, r4
        add     #8, r5
        .align  2
6:      mov.w   @r4+, r1                ! each colour: slope = (b - a) * inv >> 4, first = a * 4096 + slope * off / 16 (cut towards 0)
        extu.w  r1, r1
        mov.w   @r5+, r2
        extu.w  r2, r2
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
        rts
        mov     #0, r0
k16384b: .word  16384
k8000b: .word   0x8000
toosteep:
        rts
        mov     #1, r0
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
        mov     #3, r3
        mov     r13, r10
        add     #A, r10
        add     #8, r4
        add     #8, r5
6:      mov.w   @r4+, r1
        extu.w  r1, r1
        mov.w   @r5+, r2
        extu.w  r2, r2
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
        bra     11f
        or      r6, r2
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
        .align  2
kmost:  .long   0x0fffffff
kleast: .long   -0x0fffffff

! a shaded part: LINES lines. r13, r12 the edges, r11 the row less 1024 points
        .align  2
        tail    shade
shade_none:
        step    0
        step    1
        step    2
shade_next:
        next    shade
        .align  4
shade:  head    shade
        mov     r2, r7                  ! the length
        lds     r0, mach                ! whole points from the left edge to the first point
        ! left r8, r9, r10, right r1, r2, r4; both edges go one line on
        .macro  load k, l, r
        mov.l   @(A+4*\k, r13), \l
        mov.l   @(SA+4*\k, r13), r3
        mov.l   @(A+4*\k, r12), \r
        add     \l, r3
        mov.l   r3, @(A+4*\k, r13)
        mov.l   @(SA+4*\k, r12), r3
        nop
        add     \r, r3
        mov.l   r3, @(A+4*\k, r12)
        .endm
        load    0, r8, r1
        load    1, r9, r2
        load    2, r10, r4
        mov     r8, r0
        xor     r1, r0
        mov     r9, r3
        xor     r2, r3
        or      r3, r0
        mov     r10, r3
        xor     r4, r3
        or      r3, r0
        mov.l   shade_top, r3           ! the 5 bits that count, and what must be 0
        tst     r3, r0
        bt      shade_same
        mov     r8, r0
        or      r9, r0
        or      r10, r0
        shll    r3
        shll2   r3
        shll2   r3
        tst     r3, r0                  ! a colour below 0? (If only the right one is, the difference above shows it)
        bf      shade_jslow
        ! only one point: the left edge's colour, or, if that is not on it, the right one's
        mov     #1, r3
        cmp/eq  r3, r6
        bf/s    shade_more
        sts     mach, r0
        tst     r0, r0
        bt      shade_same
        cmp/eq  r3, r7
        bf      shade_more
        mov     r1, r8
        mov     r2, r9
        mov     r4, r10
shade_same:                             ! one colour, r8, r9, r10
        mov     r8, r0
        shlr16  r0
        shlr2   r0
        shlr2   r0
        shlr2   r0
        shlr    r0
        and     #31, r0
        mov     #31, r3
        shll2   r3
        shll2   r3
        shll    r3
        shlr16  r9
        shlr2   r9
        and     r3, r9
        or      r9, r0
        shlr16  r10
        shll2   r10
        shll    r10
        shll2   r3
        shll2   r3
        shll    r3
        and     r3, r10
        or      r10, r0
        extu.w  r0, r3
        shll16  r0
        or      r0, r3
        run     r3, shade_fdone
shade_fdone:
        bra     shade_next
        nop
shade_jslow:
        bra     shade_slow
        nop
        .align  2
shade_top: .long 0xff800000

shade_more:                             ! r1, r2, r4: slopes = (right - left) / length
        sub     r8, r1
        sub     r9, r2
        sub     r10, r4
        shll2   r7
        mov     #32, r3
        cmp/hi  r3, r7
        mov.l   @(RECIP, r14), r3
        add     r7, r3
        bt      shade_wide              ! over 8 points long
        mov.l   @r3, r7
        .macro  divide r, shift
        .if     \shift
        dmuls.l \r, r7
        shll    \r
        subc    r3, r3                  ! -1: below 0
        sts     mach, \r
        .rept   \shift
        shar    \r
        .endr
        sub     r3, \r
        .else
        shll    \r
        dmuls.l \r, r7
        mov     #0, r3
        sts     mach, \r
        addc    r3, \r
        .endif
        .endm
        divide  r1, 0
        divide  r2, 0
        divide  r4, 0
shade_ready:
        tst     r0, r0
        bt      2f
        cmp/eq  #1, r0
        bf      shade_skip
        add     r1, r8
        add     r2, r9
        add     r4, r10
2:      mov     #5, r0
        cmp/ge  r0, r6
        bt      shade_long1
! up to four points: each part shifted to its place. r7, r12 the masks
        mov.l   r11, @-r15
        mov.l   r12, @-r15
        mov     #31, r7
        shll2   r7
        shll2   r7
        shll    r7
        mov     r7, r12
        shll2   r12
        shll2   r12
        shll    r12
        .align  2
1:      mov     r8, r0
        shlr16  r0
        shlr2   r0
        shlr2   r0
        shlr2   r0
        shlr    r0
        mov     r9, r3
        shlr16  r3
        shlr2   r3
        and     r7, r3
        mov     r10, r11
        shlr16  r11
        shll2   r11
        shll    r11
        and     r12, r11
        or      r3, r0
        or      r11, r0
        mov.w   r0, @r5
        add     r1, r8
        add     r2, r9
        add     r4, r10
        dt      r6
        bf/s    1b
        add     #2, r5
        mov.l   @r15+, r12
        mov.l   @r15+, r11
        bra     shade_next
        nop
shade_skip:                             ! cut off at the left
        .irp    pair, 1, 2, 4
        .if     \pair == 1
        mul.l   r0, r1
        nop
        sts     macl, r3
        add     r3, r8
        .endif
        .if     \pair == 2
        mul.l   r0, r2
        nop
        sts     macl, r3
        add     r3, r9
        .endif
        .if     \pair == 4
        mul.l   r0, r4
        nop
        sts     macl, r3
        add     r3, r10
        .endif
        .endr
        bra     2b
        nop
shade_wide:
        mov     r7, r3                  ! 4 * length
        mov.l   @(RECIP, r14), r7
        add     r3, r7
        bra     shade_wide2
        mov.l   @r7, r7

        ! \f, \d: value and slope, become fraction and step; \c: what a carry adds; r0 the colour, r13 its whole step, r14 = 512, r6 is free
        .macro  toplace r, shift
        .if     \shift == 5
        shll2   \r
        shll2   \r
        shll    \r
        .endif
        .if     \shift == 10
        shll8   \r
        shll2   \r
        .endif
        .endm
        .macro  channel f, d, c, shift
        dmulu.l r14, \f
        mov     #1, \c
        toplace \c, \shift
        sts     macl, \f
        sts     mach, r6
        toplace r6, \shift
        cmp/pz  \d
        bt/s    1f
        or      r6, r0
        neg     \d, \d                  ! falling: count the other way
        neg     \c, \c
        mov     #-2, r6
        shll8   r6
        sub     \f, r6
        mov     r6, \f
        dmulu.l r14, \d
        sts     macl, \d
        sts     mach, r6
        toplace r6, \shift
        bra     2f
        sub     r6, r13
1:      dmulu.l r14, \d
        sts     macl, \d
        sts     mach, r6
        toplace r6, \shift
        add     r6, r13
2:
        .endm
        .align  2
shade_long1:
        mov.l   r12, @-r15
        mov.l   r13, @-r15
        mov.l   r14, @-r15
        mov.l   r6, @-r15
        mov     #2, r14
        shll8   r14
        mov     #0, r13
        mov     #0, r0
        channel r10, r4, r3, 10
        channel r9, r2, r12, 5
        channel r8, r1, r7, 0
        mov.l   @r15+, r6
        ! eight in a round
        lds     r0, macl
        neg     r6, r0
        and     #7, r0
        add     #7, r6
        add     r0, r0
        sub     r0, r5
        shll2   r0
        add     r0, r0
        mov.l   shade_kloop, r14
        add     r0, r14
        shlr2   r6
        shlr    r6
        jmp     @r14
        sts     macl, r0
        .align  2
shade_kloop: .long shade_loop
        .align  4
shade_loop:
        .set    I, 0
        .rept   8
        mov.w   r0, @(I, r5)
        add     r13, r0
        addc    r1, r8
        bt      shade_cr + I * 2
        addc    r2, r9
        bt      shade_cg + I * 2
        addc    r4, r10
        bt      shade_cb + I * 2
        .set    I, I + 2
        .endr
        dt      r6
        bf/s    shade_loop
        add     #16, r5
        mov.l   @r15+, r14
        mov.l   @r15+, r13
        mov.l   @r15+, r12
        bra     shade_next
        nop
        .align  2
shade_cr:
        .set    I, 0
        .rept   8
        bra     shade_loop + I * 8 + 8
        add     r7, r0
        .set    I, I + 2
        .endr
shade_cg:
        .set    I, 0
        .rept   8
        bra     shade_loop + I * 8 + 12
        add     r12, r0
        .set    I, I + 2
        .endr
shade_cb:
        .set    I, 0
        .rept   8
        bra     shade_loop + I * 8 + 16
        add     r3, r0
        .set    I, I + 2
        .endr
shade_wide2:                            ! r3 = 4 * length, r7 the reciprocal; r0 has to stay
        mov.l   r5, @-r15
        mov     #1, r5
        shll8   r5
        shlr    r5                      ! 128 = 4 * 32
        cmp/hi  r5, r3
        bf      shade_b
        shll2   r5
        cmp/hi  r5, r3
        bf      shade_c
        shll2   r5
        cmp/hi  r5, r3
        bf      shade_d
        add     #4, r15                 ! over 512
shade_slow:                             ! in C, from the edges, that have been stepped already
        mov     r14, r4
        mov     r13, r5
        mov     r12, r6
        mov     r11, r7
        mov.l   shade_kslow, r0
        sts.l   pr, @-r15
        jsr     @r0
        nop
        lds.l   @r15+, pr
        bra     shade_next
        nop
        .align  2
shade_kslow: .long _slowline
shade_b:
        mov.l   @r15+, r5
        divide  r1, 2
        divide  r2, 2
        divide  r4, 2
        bra     shade_ready
        nop
shade_c:
        mov.l   @r15+, r5
        divide  r1, 4
        divide  r2, 4
        divide  r4, 4
        bra     shade_ready
        nop
shade_d:
        mov.l   @r15+, r5
        divide  r1, 6
        divide  r2, 6
        divide  r4, 6
        bra     shade_ready
        nop
