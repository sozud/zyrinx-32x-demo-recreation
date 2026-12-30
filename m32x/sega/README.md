# Sega's start-up program

`security.bin` (1,040 bytes, at 0x3f0 to 0x7ff of the cartridge) is **not ours**: it is Sega's "MARS Initial & Security Program", copyright Sega Enterprises, 1994. The licence of this project does not cover it.

It is here because no cartridge starts on a 32X without it. The boot ROM of the main SH-2 has a copy and compares it with the cartridge, 0x400 to 0x7ff, word by word (from 0x224 on in that ROM). If one byte differs, it writes `SQER` into the communication registers and stays in a loop. So there is no other way to write it, and nothing else of Sega's code is in this repository.

What it does, on the 68000: looks for the 32X, writes `SEGA` to the Mega Drive's lock at 0xa14000, sets up the video chip, Z80 and sound, switches the 32X on, clears its registers, frame buffers and palette, waits for the SH-2's answer, and compares region and checksum. The carry flag says how it went; `port/boot68.s` goes on from there.
