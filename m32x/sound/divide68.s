| 32-bit multiplication and division for the 68000, under the names gcc calls. Not the compiler's own library: Debian's is for the 68020 and crashes here.
| Numbers on the stack, result in %d0; %d1, %a0, %a1 are free to use.
        .text
        .global __mulsi3, __udivsi3, __umodsi3, __divsi3, __modsi3
        .type   __mulsi3, @function
        .type   __udivsi3, @function
        .type   __umodsi3, @function
        .type   __divsi3, @function
        .type   __modsi3, @function
__mulsi3:
        move.w  4(%sp), %d0             | high * low + low * high, both << 16
        mulu    10(%sp), %d0
        move.w  6(%sp), %d1
        mulu    8(%sp), %d1
        add.w   %d1, %d0
        swap    %d0
        clr.w   %d0
        move.w  6(%sp), %d1
        mulu    10(%sp), %d1
        add.l   %d1, %d0
        rts
__udivsi3:
        move.l  4(%sp), %d0
        move.l  8(%sp), %d1
        bra.s   divide
__umodsi3:
        move.l  4(%sp), %d0
        move.l  8(%sp), %d1
        bsr.s   divide
        move.l  %d1, %d0
        rts
__divsi3:
        move.l  4(%sp), %d0
        bpl.s   1f
        neg.l   %d0
1:      move.l  8(%sp), %d1
        bpl.s   2f
        neg.l   %d1
2:      bsr.s   divide
        move.b  4(%sp), %d1             | the signs
        eor.b   %d1, 8(%sp)
        bpl.s   3f
        neg.l   %d0
3:      rts
__modsi3:
        move.l  4(%sp), %d0
        bpl.s   1f
        neg.l   %d0
1:      move.l  8(%sp), %d1
        bpl.s   2f
        neg.l   %d1
2:      bsr.s   divide
        move.l  %d1, %d0
        tst.b   4(%sp)                  | the rest has the dividend's sign
        bpl.s   3f
        neg.l   %d0
3:      rts
| %d0 / %d1: %d0, rest %d1
divide: move.l  %d2, -(%sp)
        cmp.l   #0x10000, %d1
        bcc.s   1f
        move.l  %d0, %d2                | a divisor of 16 bits: two of the processor's own
        clr.w   %d2
        swap    %d2
        divu    %d1, %d2                | rest : quotient's high word
        swap    %d0
        move.w  %d2, %d0
        swap    %d0                     | quotient high : dividend low
        move.w  %d0, %d2                | rest : dividend low
        divu    %d1, %d2
        move.w  %d2, %d0
        moveq   #0, %d1
        swap    %d2
        move.w  %d2, %d1
        move.l  (%sp)+, %d2
        rts
1:      move.l  %d3, -(%sp)             | the quotient has 16 bits at most: bit by bit
        move.l  %d0, %d2
        clr.w   %d2
        swap    %d2
        swap    %d0
        clr.w   %d0
        moveq   #15, %d3
2:      add.l   %d0, %d0
        addx.l  %d2, %d2
        bcs.s   3f
        cmp.l   %d1, %d2
        bcs.s   4f
3:      sub.l   %d1, %d2
        addq.w  #1, %d0
4:      dbra    %d3, 2b
        move.l  %d2, %d1
        move.l  (%sp)+, %d3
        move.l  (%sp)+, %d2
        rts
