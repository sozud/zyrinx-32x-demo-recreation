# Where the drum samples come from

All are cut from **Virtuosity Drums** by Versilian Studios and Karoryfer Samples, a jazz kit played with sticks ("lofi" microphone; the tambourine: "close").
Licence: CC0 1.0 (public domain dedication), full text in LICENSE-CC0.txt, copied from the source.
Source: https://github.com/sfzinstruments/virtuosity_drums at commit 9f04cf9a734527edfbb0a4eee1f674e45bbf71bc, downloaded 2026-12-25.

`tools/drums/cut.py` makes them: mono, 22050 Hz, signed 8 bits, no header. It changes the pitch, trims, fades, filters, and applies the tone curves in eq.json. The curves were measured against the 1995 tape; no sound from the tape is in these files.

| sample | cut from (SHA-256 of the original) |
|---|---|
| kick_hp.s8 | Samples/lofi/kick/lofi_kick_snoff_vl3_rr4.flac (013ad54f999b0a40a45d0a5f721a3534e1b43738a1f1fdc171c00c9d648e52d7) |
| snare_hp.s8 | Samples/lofi/snare/lofi_snare_stickshot1_vl6.flac (5701ecc61ddd6dac8fd7bbb48b749227d16c63197b58d28d20b50d96a46d0e64) |
| ghost_hp.s8 | Samples/lofi/snare/lofi_snare_muted_vl16.flac (32bea996d0b113844df501bc4bdca84ec1687a2330b2c8a8725bd7aae975a21b) |
| hat_hp.s8 | Samples/lofi/hh/lofi_hh_34_vl1_rr1.flac (d9d57fcef045327bce0bf7663195c7b6ba0237371d9e394d7a9454e4d15c9b49) |
| kick.s8 | Samples/lofi/kick/lofi_kick_snon_vl4_rr3.flac (fb45bb9a4e7890f8a55a269557e76cfb4c284abcad842151b0e4904be83e2afc) |
| kick_fat.s8 | kick.s8 above with a synthesised sine body: `tools/drums/fatten.py assets/drums/kick.s8 assets/drums/kick_fat.s8 449.5 35 25.2 147.7 1.108` |
| snare.s8 | Samples/lofi/snare/lofi_snare_offcenter_vl9.flac (9e46b1cefd11ea8eb59c29f4cbb083d39c26296b4144a758d00f99dac1f7e434) |
| ghost.s8 | Samples/lofi/snare/lofi_snare_muted_vl16.flac (32bea996d0b113844df501bc4bdca84ec1687a2330b2c8a8725bd7aae975a21b) |
| hat.s8 | Samples/lofi/hh/lofi_hh_closed_vl3_rr4.flac (c145f8dd7a64a616f49243f89a1f8a9a722cf29ecbdd848605141cf31ec69c45) |
| tambourine.s8 | Samples/perc/close/tambourine/Tamb1_Shake_rr7_Close.wav (f85f035ddc0603fa926b94272e1eace29376bdf05fd2f920d55f6be47f912088) |
| ride.s8 | Samples/mid/ride/mid_ride_bell_vl3_rr2.flac (ff94034e26383d14290f7a0855c63ac720ca680bc43f01c28801ff6a921fb3e1), by `tools/fm/ride_to_fur.py`, which filters it towards the ride's spectrum on the tape |
