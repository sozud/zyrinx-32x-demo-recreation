| What the 68000 does while timing.c measures: also in ../port's ROM. COMM12 = 1 sends it to a loop on the cartridge
loop:   lea     0xa15100, %a5
        clr.l   0x28(%a5)
        clr.l   0x2c(%a5)
        clr.l   0x24(%a5)
        or.w    #0x8000, (%a5)          | the SH-2s get the 32X's picture hardware
        .ifdef  PORT
        move.w  #8, 0x24(%a5)           | UP_TIMING in port/steps.h
        move.l  #0x474f3638, 0x20(%a5)  | GO68
        .else
        clr.l   0x20(%a5)               | go
        .endif
4:      moveq   #60, %d0
5:      dbra    %d0, 5b
        cmp.w   #1, 0x2c(%a5)
        bne.s   4b
        jsr     (oncart + 0x880000).l
        bra.s   4b

oncart: .rept   64                      | every bus cycle is a read of the cartridge: the most it can disturb
        nop
        .endr
        cmp.w   #1, 0xa1512c
        beq.w   oncart
        rts
        .balign 4
