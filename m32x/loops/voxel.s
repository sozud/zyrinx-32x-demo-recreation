! The landscape's columns, two points wide, from the front to the back, and the pictures that stand on it. Written for this project.
!
!   void voxelcolumns(const Columns *c)
!
! A step costs a word from the window in SDRAM (color and height), through the cache, and one multiplication, which runs while the next place is worked out.
! The height's row is (F - height * over) >> 18, with F worked out once for all columns (voxel.c). In a step that something stands at F is far
! below 0: such a step always looks like new ground, and the row reached is noted there. The step after the last is of that kind as well, so nothing is counted.
!
! r0, r2, r3, r4 free  r1 z for the next step  r5, r6 x, z  r7, r8 their steps  r9, r10 masks  r11 the window  gbr the ones
! r12 the steps  r13 the row reached << 18  r14 the picture, that row less 1

        .set    N, 0
        .set    OFF, 4
        .set    OFFSTEP, 8
        .set    SA, 12
        .set    CA, 16
        .set    PX, 20
        .set    PZ, 24
        .set    MAP, 28
        .set    STEPSAT, 32
        .set    TRUTH, 36
        .set    MARK, 40
        .set    AT, 44
        .set    ROWS, 56
        .set    TRUTHNOW, 48            ! places in the copy on the stack
        .set    MARKNOW, 60
        .set    FRAME, 64

        .section .hot, "ax"
        .align  4
        .global _voxelcolumns, _voxelsky, _voxeltexels
_voxelcolumns:
        mov.l   r8, @-r15
        mov.l   r9, @-r15
        mov.l   r10, @-r15
        mov.l   r11, @-r15
        mov.l   r12, @-r15
        mov.l   r13, @-r15
        mov.l   r14, @-r15
        sts.l   pr, @-r15
        stc.l   gbr, @-r15
        mov.l   ones, r0
        ldc     r0, gbr
        add     #-FRAME, r15
        mov     r15, r1
        mov     #15, r2
1:      mov.l   @r4+, r0
        dt      r2
        mov.l   r0, @r1
        bf/s    1b
        add     #4, r1
        bra     column
        nop
        .align  2
ones:   .long   0x07f00000

! Loads and stores of memory at even longs only, and nothing right behind a load that needs it: else each costs a clock more.
! The window holds 256 x 128 points of the map, and wraps around. Eight points beside each other share a line of the cache, and the next
! eight rows lie behind them: the place of a point is (x & 7) << 1 | (z & 127) << 4 | ((x >> 3 ^ z >> 3) & 31) << 11. So x is kept in two
! parts, with ones in between that carry from the lower to the upper: r5 = (x & 7ffff) << 1 | (x >> 19) << 27 (16.16), and r6 = z << 4
! With z in the upper part too, what is 128 rows on lies half a window to the side: two points share a place only if they are 181 or more
! apart, in whatever direction, and the view is never as wide as that
        .macro  step to
        mov     r5, r0
        shlr16  r0
        mov.l   @r12+, r3
        mov     r1, r4
        shll2   r4
        shll2   r4
        xor     r4, r0
        and     r9, r1
        and     r10, r0
        stc     gbr, r4
        add     r1, r0
        add     r8, r6
        mov.w   @(r0, r11), r2
        or      r4, r5
        add     r7, r5
        mov     r6, r1
        mov.l   @r12+, r4
        extu.b  r2, r0
        mul.l   r0, r3
        shlr16  r1
        sts     macl, r0
        sub     r0, r4                  ! this ground's row << 18
        cmp/gt  r4, r13
        \to
        .endm

! x (16.16) in its two parts
        .macro  apart x
        mov     \x, r0
        and     r9, r0
        sub     r0, \x
        shll8   \x
        add     r0, r0
        add     r0, \x
        .endm

        .macro  ground next far=0       ! far: too far for a short branch
        cmp/pz  r4
        bt      ground\@
        bsr     below
        nop
        bf      \next                   ! only a note
ground\@:
        shlr16  r4
        shlr2   r4
        shll16  r4
        shlr8   r2
        shll2   r4
        mov     r13, r3
        mov     r4, r13
        sub     r4, r3
        shlr16  r3
        shlr2   r3                      ! rows
        mov     r12, r0
        shll2   r0
        shll2   r0
        add     r0, r0
        add     r2, r2
        add     r2, r0                  ! 256 bytes for each step, and 2 a color
        mov.l   @(ROWS, r15), r2
        mov.w   @(r0, r2), r2
        mov.w   up\@, r4
        mov     r2, r0
        shll16  r0
        or      r0, r2
fill\@:  dt      r3
        mov.l   r2, @r14
        bf/s    fill\@
        add     r4, r14
        tst     r13, r13
        .if     \far
        bt      full\@
        bra     \next
        nop
full\@:
        .else
        bf      \next
        .endif
        bra     full
        nop
up\@:    .word   -640
        .endm

! In this order every short branch reaches: the steps in a row, new ground on both sides
        .align  2
hit0:   ground  step1
        .align  2
hit1:   ground  step2
        .align  4
step0:  step    "bt hit0"
step1:  step    "bt hit1"
step2:  step    "bt hit2"
step3:  step    "bf/s step0b"
        mov     r5, r0
hit3:   ground  step0 1
        .align  2
hit2:   ground  step3
        .set    step0b, step0 + 2

! A row below 0: above the picture, or a step to be noted. T: 1 draw, 0 nothing to draw. r1, r2 stay
        .align  2
below:
        mov.l   lowest, r0
        cmp/gt  r4, r0
        bf/s    3f                      ! above the picture
        mov     r13, r3
        mov.l   @(MARKNOW, r15), r0
        shlr16  r3
        shlr2   r3
        mov.b   r3, @r0
        add     #80, r0
        add     #80, r0
        mov.l   r0, @(MARKNOW, r15)
        mov.l   @(TRUTHNOW, r15), r3
        mov.l   @r3+, r0
        tst     r0, r0
        bt/s    last
        mov.l   r3, @(TRUTHNOW, r15)
        add     r0, r4                  ! the real row
        cmp/gt  r4, r13
        bf      4f
        cmp/pz  r4
        bt      4f
3:      mov     #0, r4
        sett
4:      rts
        nop
        .align  2
lowest: .long   -0x40000000

! The column has reached the top: 0 for what is still to be noted
        .align  2
full:
        mov.l   @(MARKNOW, r15), r2
        mov.l   @(TRUTHNOW, r15), r3
        mov     #0, r4
        mov.w   w160, r1
1:      mov.l   @r3+, r0
        mov.b   r4, @r2
        tst     r0, r0
        bf/s    1b
        add     r1, r2
last:
next:
        mov.l   @(N, r15), r0
        dt      r0
        bf      column0
        add     #FRAME, r15
        ldc.l   @r15+, gbr
        lds.l   @r15+, pr
        mov.l   @r15+, r14
        mov.l   @r15+, r13
        mov.l   @r15+, r12
        mov.l   @r15+, r11
        mov.l   @r15+, r10
        mov.l   @r15+, r9
        rts
        mov.l   @r15+, r8
w160:   .word   160
        .align  2

column0:
        mov.l   r0, @(N, r15)
        mov.l   @(OFFSTEP, r15), r1
        mov.l   @(AT, r15), r0
        shll    r1
        mov     r1, r2
        add     r1, r0
        mov.l   r0, @(AT, r15)
        shlr2   r2
        mov.l   @(MARK, r15), r0
        add     r2, r0
        mov.l   r0, @(MARK, r15)
column:
        mov.l   @(OFF, r15), r1
        mov.l   @(OFFSTEP, r15), r0
        mov.w   @r1, r2                 ! how far to the side, 14 bits
        add     r0, r1
        mov.l   r1, @(OFF, r15)
        mov.l   @(CA, r15), r4
        mov.l   @(SA, r15), r3
        muls.w  r2, r4
        mov.l   @(PX, r15), r12
        mov.l   @(PZ, r15), r13
        sts     macl, r5
        muls.w  r2, r3
        shll2   r5
        swap.w  r5, r5
        exts.w  r5, r5
        add     r3, r5                  ! dx
        sts     macl, r6
        shll2   r6
        swap.w  r6, r6
        exts.w  r6, r6
        sub     r6, r4                  ! dz
        mov     #17, r0                 ! STEP
        muls.w  r0, r5
        sts     macl, r5
        muls.w  r0, r4
        mov     r5, r7
        shll2   r5
        add     r12, r5                 ! x
        shar    r7
        shar    r7
        sts     macl, r8
        mov.l   lower, r9
        mov     r8, r6
        shll2   r6
        add     r13, r6                 ! z
        shll2   r6
        shll2   r6
        shar    r8
        shar    r8
        shll2   r8
        shll2   r8
        apart   r5
        apart   r7
        mov.l   @(TRUTH, r15), r0
        mov.w   zmask, r9
        mov.l   r0, @(TRUTHNOW, r15)
        mov.l   xmask, r10
        mov.l   @(MARK, r15), r0
        mov.l   @(MAP, r15), r11
        mov.l   r0, @(MARKNOW, r15)
        mov.l   @(STEPSAT, r15), r12
        mov.l   rows200, r13
        mov.l   @(AT, r15), r14
        mov     r6, r1
        bra     step0
        shlr16  r1
zmask:  .word   0x7f0
        .align  2
lower:  .long   0x7ffff
xmask:  .long   0xf80e                  ! no more than these: z reaches further up
rows200: .long  200 << 18

!   void voxelsky(const u8 *reach, u8 *high, u16 *top, u32 back, s32 n, s32 step)
! Above the ground: only what isn't sky already. reach: the row each column ends at, high: the highest row with something else in this buffer
        .align  4
_voxelsky:
        mov.l   r8, @-r15
        mov.l   r9, @-r15
        mov.l   r10, @-r15
        mov.l   @(12, r15), r8          ! n
        mov.l   @(16, r15), r9          ! columns to go on by
        mov.w   down1, r10
1:      mov.b   @r4, r0
        mov.b   @r5, r1
        extu.b  r0, r0
        mov.b   r0, @r5
        extu.b  r1, r1
        cmp/hi  r1, r0                  ! rows of ground or things that are sky now
        bf/s    3f
        sub     r1, r0
        mulu.w  r10, r1
        sts     macl, r2
        add     r6, r2
2:      dt      r0
        mov.l   r7, @r2
        bf/s    2b
        add     r10, r2
3:      add     r9, r4
        add     r9, r5
        mov     r9, r0
        shll2   r0
        dt      r8
        bf/s    1b
        add     r0, r6
        mov.l   @r15+, r10
        mov.l   @r15+, r9
        rts
        mov.l   @r15+, r8
down1:  .word   640

!   void voxeltexels(u16 *to, const signed char *from, s32 v, s32 dv, s32 n, const u16 *colors)
        .align  4
_voxeltexels:
        mov.l   @(0, r15), r2
        mov.l   @(4, r15), r3
        mov.l   r8, @-r15
        mov.w   down, r8
        mov     r6, r0
1:      shlr16  r0
        mov.b   @(r0, r5), r0
        add     r7, r6
        cmp/pz  r0
        bf/s    2f
        add     r0, r0
        mov.w   @(r0, r3), r1
        mov.w   r1, @r4
2:      add     r8, r4
        dt      r2
        bf/s    1b
        mov     r6, r0
        rts
        mov.l   @r15+, r8
down:   .word   640
