| The 68000's part: vectors, cartridge header, Sega's start-up program (../sega/security.bin),
| then off the cartridge for good: it copies ../sound's player, which also looks after the television and the joypad, to its RAM.
        .text
        .long   0x01000000
        .rept   63
        .long   0x3f0
        .endr
        .ascii  "SEGA 32X        "
        .ascii  "(C)2026         "
        .ascii  "32X DEMO REBUILT                                "
        .ascii  "32X DEMO REBUILT                                "
        .ascii  "GM MK-0000 -00"
        .word   0
        .ascii  "J6              "
        .long   0, 0x3fffff, 0xff0000, 0xffffff
        .ascii  "                                                    "
        .org    0x1f0, 0x20     | which countries: all
        .ascii  "F               "
        .org    0x200
| the vectors once the 32X is on, at 0x200
        jmp     (start + 0x880000).l    | the Reset button
        .rept   46
        bsr.w   trap                    | exceptions, and interrupts, which we don't use. The return address tells which
        nop
        .endr
        .org    0x3c0
        .space  0x30            | the 32X header comes here, see boot.s
        .incbin "security.bin"  | 0x3f0 to 0x7ff
        bcs.s   refused         | 0x800: it has found something wrong, %d0. Without a 32X there is nothing at 0x880000
        jmp     (start + 0x880000).l
refused: moveq  #0, %d1
        move.w  %d0, %d1
        clr.l   -(%sp)
        move.l  %d1, -(%sp)
        pea     3.w             | NO_START
        bra.w   stop
trap:   move.w  #0x2700, %sr
        move.l  (%sp)+, %d0
        move.l  %sp, %a0
        sub.l   #0x880204, %d0
        divu    #6, %d0
        addq.w  #1, %d0
        and.l   #0xff, %d0
        move.l  %a0, -(%sp)
        move.l  %d0, -(%sp)
        pea     2.w             | BY_68000
        bra.w   stop
        .org    0x880           | CRASH68 in steps.h: for the player, which runs elsewhere. Its return address is on the stack already
        bra.w   crash
        bra.w   bringup         | 0x884, BRINGUP68
stop:   clr.l   -(%sp)
        bra.w   crash

        .set    STEPS, 0xfffbe0 | PLACE68
        .globl  again
again:
start:  move.w  #0x2700, %sr
        lea     0x1000000, %sp
        move.b  #0, 0xa15107    | the SH-2s may read the cartridge
        clr.l   -(%sp)          | UP_68000. The arguments may stay on the stack: the player sets it anew
        bsr.w   bringup
        move.l  #1, STEPS
        move.w  #1, STEPS + 4   | S_WAIT_MAIN
        move.l  #500000, %d1    | 4 seconds
1:      subq.l  #1, %d1
        beq.w   nostart
        cmp.l   #0x4d5f4f4b, 0xa15120   | M_OK, S_OK: their boot programs are done
        bne.s   1b
        pea     1.w             | UP_MAIN
        bsr.w   bringup
        addq.l  #1, STEPS
        move.w  #2, STEPS + 4   | S_WAIT_SECOND
        move.l  #500000, %d1
2:      subq.l  #1, %d1
        beq.w   nostart
        cmp.l   #0x535f4f4b, 0xa15124
        bne.s   2b
        pea     2.w             | UP_SECOND
        bsr.w   bringup
        addq.l  #1, STEPS
        move.w  #3, STEPS + 4   | S_COPY_PLAYER
        cmp.l   #0x54494d45, STEPS + 10 | TIMING
        beq.s   measure
        lea     (player + 0x880000).l, %a0
        lea     0xff0000, %a1
        move.w  #(playerend - player) / 2 - 1, %d0
3:      move.w  (%a0)+, (%a1)+
        dbra    %d0, 3b
        jmp     0xff0000
measure: pea    4.w             | UP_ALL: the text away. It clears TIMING too
        bsr.w   bringup
        lea     loop(%pc), %a0
        lea     0xff1000, %a1
        moveq   #(oncart - loop) / 2 - 1, %d0
4:      move.w  (%a0)+, (%a1)+
        dbra    %d0, 4b
        jmp     0xff1000
        .set    PORT, 1
        .include "timing68.i"
nostart: clr.l  -(%sp)
        clr.l   -(%sp)
        pea     3.w             | NO_START
        bra.w   stop

        .balign 4
        .globl  letters
letters: .incbin "letters.bin"
        .balign 4
        .data                   | behind crash68.c, which must stay within 32 KB of the code above
player: .incbin "player.bin"
        .balign 4
playerend:
