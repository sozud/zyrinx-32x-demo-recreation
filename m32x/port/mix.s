! The drums' mixer. Four samples at a time: a long from the cartridge holds samples 2 0 3 1 (song.py puts them so), unsigned, so that masking gives two pairs in
! 16 bits each, and one multiplication sets the volume of two samples. The finished sums always fit (song.py goes through the whole song), and what overflows
! before that comes right again, so nothing is looked at. r4: 32 samples go there, aligned by 64 bytes; r5: for each voice where its samples are and its volume; r6: number of voices; r7: the middle
        .section .sound, "ax"
        .align  4
        .global _mix
_mix:   mov.l   r8, @-r15
        mov.l   r9, @-r15
        mov.l   r10, @-r15
        mov.l   r11, @-r15
        mov.l   r12, @-r15
        mov.l   r13, @-r15
        mov.l   r14, @-r15
        sts.l   macl, @-r15
        mov     r4, r14
        mov.l   mask, r13
        mov.l   low10, r12
        mov.l   r7, @-r15
        shll2   r6
        mova    table, r0
        mov.l   @(r0,r6), r1
        mov.l   @r5+, r8        ! voice 1
        mov.l   @r5+, r9
        mov.l   @r5+, r10       ! voice 2
        mov.l   @r5+, r11
        mov.l   @r5+, r6        ! voice 3
        mov.l   @r5+, r7
        mov.l   @r5+, r4        ! voice 4
        jmp     @r1
        mov.l   @r5, r5
        .align  2
mask:   .long   0x00ff00ff
low10:  .long   0x03ff03ff
table:  .long   mix0, mix1, mix2, mix3, mix4

! r2: samples 0 and 1 so far, r3: 2 and 3
        .macro  VOICE from, volume
        mov.l   @\from+, r0
        mov     r0, r1
        and     r13, r0
        mul.l   \volume, r0
        shlr8   r1
        and     r13, r1
        sts     macl, r0
        mul.l   \volume, r1
        add     r0, r2
        sts     macl, r1
        add     r1, r3
        .endm
        .macro  LOOP n
        .align  4
mix\n:
1:      mov.l   @r15, r2        ! the middle, less what the unsigned samples are too high
        mov     r2, r3
        .if     \n > 0
        VOICE   r8, r9
        .endif
        .if     \n > 1
        VOICE   r10, r11
        .endif
        .if     \n > 2
        VOICE   r6, r7
        .endif
        .if     \n > 3
        VOICE   r4, r5
        .endif
        shlr2   r2
        shlr2   r3
        shlr2   r2
        shlr2   r3
        shlr2   r2
        shlr2   r3
        and     r12, r2
        and     r12, r3
        mov.l   r2, @r14
        mov.l   r3, @(4,r14)
        add     #8, r14
        mov     r14, r0
        tst     #63, r0
        bf      1b
        bra     done
        nop
        .endm
        .align  2
done:   add     #4, r15
        lds.l   @r15+, macl
        mov.l   @r15+, r14
        mov.l   @r15+, r13
        mov.l   @r15+, r12
        mov.l   @r15+, r11
        mov.l   @r15+, r10
        mov.l   @r15+, r9
        rts
        mov.l   @r15+, r8
        LOOP    1
        LOOP    2
        LOOP    3
        LOOP    4
mix0:   mov.l   @r15, r2        ! silence: only the middle
        shlr2   r2
        shlr2   r2
        shlr2   r2
        and     r12, r2
1:      mov.l   r2, @r14
        add     #4, r14
        mov     r14, r0
        tst     #63, r0
        bf      1b
        bra     done
        nop
