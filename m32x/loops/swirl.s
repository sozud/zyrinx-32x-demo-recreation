! A row of the swirl, two points at a time. Written for this project.
!
!   void swirlline(const Line *l)
!
! new = half[old + from]: the table halves and stops at 0. The place in the old picture is one address with two fractions beside it: the carry of the
! first goes into the address with addc, the carry of the second, which is rare, moves the address by a row.
! r4 from  r5 to  r6 screen  r7 half  r8, r9 fraction across and its step  r10 whole points a step  r11, r12 fraction down and its step  r13 a row  r14 pairs

        .section .hot, "ax"
        .align  4
        .global _swirlline
_swirlline:
        mov.l   r8, @-r15
        mov.l   r9, @-r15
        mov.l   r10, @-r15
        mov.l   r11, @-r15
        mov.l   r12, @-r15
        mov.l   r13, @-r15
        mov.l   r14, @-r15
        mov     r4, r0
        mov.l   @(4, r0), r8
        mov.l   @(8, r0), r9
        mov.l   @(12, r0), r5
        mov     r9, r10
        mov.l   @(16, r0), r6
        shll16  r9
        mov.l   @(20, r0), r11
        shlr16  r10                     ! 0 to 3
        mov.l   @(24, r0), r12
        mov.l   @(28, r0), r13
        mov.l   @(32, r0), r14
        mov.l   @(36, r0), r7
        mov.l   @(0, r0), r4
        clrt
        .align  4

        .macro  pair n
        mov.b   @r4, r0
        addc    r9, r8
        mov.w   @r5, r3
        addc    r10, r4
        extu.b  r0, r0
        swap.b  r3, r2
        addc    r12, r11
        bt      down1\n
back1\n: extu.b  r2, r2
        add     r2, r0
        mov.b   @(r0, r7), r1
        extu.b  r3, r3
        mov.b   @r4, r0
        addc    r9, r8
        addc    r10, r4
        extu.b  r0, r0
        addc    r12, r11
        bt      down2\n
back2\n: add     r3, r0
        mov.b   @(r0, r7), r0
        shll8   r1
        extu.b  r0, r0
        or      r1, r0
        mov.w   r0, @r5
        add     #2, r5
        mov.w   r0, @r6
        add     #2, r6
        .endm
loop:   pair    a
        dt      r14                     ! T is 0 unless it's the last
        bt      done
        pair    b
        dt      r14
        bf      loop
done:   mov.l   @r15+, r14
        mov.l   @r15+, r13
        mov.l   @r15+, r12
        mov.l   @r15+, r11
        mov.l   @r15+, r10
        mov.l   @r15+, r9
        rts
        mov.l   @r15+, r8
        .macro  down n
down1\n: add     r13, r4
        bra     back1\n
        clrt
down2\n: add     r13, r4
        bra     back2\n
        clrt
        .endm
        down    a
        down    b
