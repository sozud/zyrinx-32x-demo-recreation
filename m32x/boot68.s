| The 68000's part: vectors, cartridge header, Sega's start-up program (sega/security.bin),
| then a loop in its own RAM so that it stays off the cartridge. COMM12 (a1512c) = 1 sends it to a loop on the cartridge.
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
        .ascii  "F               "
| the vectors once the 32X is on, at 0x200
        jmp     0x880800
        .rept   46
        jmp     0x880806
        .endr
        .org    0x3c0
        .space  0x30            | the 32X header comes here, see boot.s
        .incbin "security.bin"  | 0x3f0 to 0x7ff
        jmp     (start + 0x880000).l
        rte                     | 0x806: exceptions and interrupts we don't use

start:  move.w  #0x2700, %sr
        move.b  #0, 0xa15107    | the SH-2s may read the cartridge
1:      cmp.l   #0x4d5f4f4b, 0xa15120   | M_OK, S_OK: their boot programs are done
        bne.s   1b
2:      cmp.l   #0x535f4f4b, 0xa15124
        bne.s   2b
        lea     loop(%pc), %a0
        lea     0xff1000, %a1
        moveq   #(oncart - loop) / 2 - 1, %d0
3:      move.w  (%a0)+, (%a1)+
        dbra    %d0, 3b
        jmp     0xff1000

        .include "timing68.i"
