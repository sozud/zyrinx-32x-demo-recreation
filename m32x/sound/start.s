| The player's first instructions, in RAM
        .text
        move.l  #0x1000000, %sp
        lea     bss0, %a0
1:      clr.l   (%a0)+
        cmp.l   #bss1, %a0
        bcs.s   1b
        jmp     main68
        .section .song, "a"
        .balign 4
        .globl  song
song:   .incbin "song.bin"
