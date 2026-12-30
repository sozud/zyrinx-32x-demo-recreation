! libgcc's signed division, by the SH7604's own divider (39 clocks; it cuts towards 0, as C wants). It may change r1 only.
        .text
        .align  4
        .global ___sdivsi3
___sdivsi3:
_divide:                                ! the name for emu/profile.py
        mov     #-1, r1
        shll8   r1
        mov.l   r5, @r1
        mov.l   r4, @(4,r1)
        rts
        mov.l   @(4,r1), r0
