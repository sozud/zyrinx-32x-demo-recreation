# Zyrinx/Lemon 32X Demo Recreation

[![The road, island and night scenes](docs/pictures.png)](https://youtu.be/2Z6DIME0zw4)

[Watch the video on YouTube](https://youtu.be/2Z6DIME0zw4)

This is a fan recreation of the Zyrinx/Lemon 32X demo from 1995. The original ROM seems to be lost and all that remains is the [video tape](https://www.youtube.com/watch?v=pOWZbydnlZE).

The scenes were reconstructed with a combination of COLMAP to find camera paths, capturing textures from the video, and manual fixes. The soundtrack was tracked by ear with [Furnace](https://github.com/tildearrow/furnace).

Not yet tested on a real 32X, if you have a setup a test would be appreciated!

In addition to the 32X version, there is an SDL3 version for easy testing.

See [TECHNICAL.md](TECHNICAL.md) for more information.

## Quick start

You need a C compiler, `make`, `pkg-config`, SDL3 and Python 3. It is made on a Mac and tested on Linux too.

    make
    ./build/demo

That is the whole show without sound. For the soundtrack you also need ffmpeg and Furnace (made with 0.6.8.3):

    make python                      # numpy, scipy and opencv, in build/venv
    make sound                       # Furnace not found? See "Settings"

Useful keys: space pauses, left and right jump 2 seconds, `n` and `p` change scene, `,` and `.` step one picture, `f` gives you a free camera, `x` shows the wireframe. `./build/demo --help` lists the rest; `./build/demo --scene island` starts there.

To see it beside the tape you need the tape's video (next section) and its pictures cut out for the viewer, about 3 MB for each second of a scene:

    python3 tools/tape.py            # all scenes, or some: tools/tape.py hall voxel
    ./build/demo --beside            # or press o: beside, blended, the difference, off
    ./build/demo --trace             # or press t: trace outlines on the tape, corner by corner, for fitting a shape to them

`c` switches to the camera that follows the tape picture by picture; the usual one is smoother.

## Not included / placeholders

Some copyrighted content needs to be supplied by the user, but there are placeholder fallbacks. These are:

| Missing | Stand-in | To get the real thing |
|---|---|---|
| Textures of the canyon, the hall and the corridor, and the voxel landscape: they were read off the tape | Textures and a landscape made by `tools/placeholders.py` | Save [the group Hirmu's copy](https://files.scene.org/view/demos/groups/hirmu/zyrinx_sega32x_demotape_1995-hirmu.wmv) (48 MB) as `video/original_hirmu.wmv`, then `make python` and `make tape` |
| Five spoken lines from the film THX 1138 | Synthetic voices, `assets/voices` | `make voices FILM="/path/to/your copy.mkv"`, then `make sound` |

`make tape` needs the exact scene.org file. The film's times are those of the director's cut on Blu-ray; `tools/voices.py --help` says what to do with another copy.

## The ROM

    make rom                         # build/m32x/port/demo.32x
    make rom-check                   # plays it in our ares and compares every picture with the PC version

You need, besides what the soundtrack needs:

- gcc and binutils for `sh-elf` and `m68k-elf`
- for `rom-check` and films: ares with our changes, see [emu/README.md](emu/README.md)

Or let Docker bring the compilers:

    docker build -t demo32x .
    docker run --rm -v "$PWD":/src demo32x make rom

GitHub builds the version with the stand-ins with every change and runs the tests that need nothing from the table above: `tools/ci.sh`. The ROM, the soundtrack and some pictures of every scene can be downloaded there.

Joypad: left and right change scene, Start pauses, A switches a free camera on and off.

After the last scene a page says how fast each one ran, beside our estimate. If you play the ROM on a real 32X, a photo of that page is what we would like most.

The ROM starts with a list of what works, then draws one picture of every scene and compares it with the PC version's, and plays three drums. After the last scene come a report of the speeds and, half a minute later, two pages of memory timings; `SELFTEST=0` leaves the tests out. If the program crashes or hangs, a screen says which step it had reached and why. On a real console that screen is the most useful thing to report.

## Settings

Paths and program names are in `config.mk`. Leave that file alone and put what is different on your computer into `local.mk` beside it, which git ignores:

    FURNACE   = /Applications/Furnace.app/Contents/MacOS/furnace
    SEGA_SH   = /opt/toolchains/sega/sh-elf/bin/sh-elf-
    SEGA_M68  = /opt/toolchains/sega/m68k-elf/bin/m68k-elf-

The environment works too: `FURNACE=/somewhere/furnace make sound`.

## Changing the music

`assets/track.fur` is the song with the stand-in voices. Copy it to `track.fur` in the project's folder and work on that: `make sound` prefers it, and git ignores it. `assets/cues.txt` says which part of the song plays when.

    build/venv/bin/python tools/fm/swap_voices.py assets/track.fur track.fur film

makes a `track.fur` with the film's lines in it, for hearing them in Furnace. It doesn't overwrite a `track.fur` you already have. Please don't publish one with the film's lines.


## Where things are

| | |
|---|---|
| `src/` | the renderer and the viewer. `r3d.c` polygons, `voxel.c` the landscape, `swirl.c`, `scene.c` reads the scene files |
| `scenes/` | what is shown: text files, described in [scenes/README.md](scenes/README.md). A running viewer takes changes up at once |
| `m32x/port/` | the ROM; [how it works and what was tried](m32x/port/NOTES.md). `m32x/loops/` are its inner loops in assembler, `m32x/sound/` the 68000's music player |
| `m32x/loops/TECHNIQUES.md` | how three games of the time fill polygons, read from their programs; none of their code is used here |
| `emu/` | how to build and use [our ares](https://github.com/sozud/ares/tree/32xdemo): timing, address errors, checks for mistakes a real 32X would punish |
| `assets/` | the song, drum samples, stand-in voices, logos |
| `tools/` | how it was measured and made |
| `corrections/` | [what was set by hand](corrections/README.md) for the figures in TECHNICAL.md |
| `Dockerfile`, `.github/` | the build in a container, and what GitHub does with it |

`make format` puts C and Python into the project's form (`.clang-format`, `ruff.toml`).

The tools that made scenes and sounds are kept so that the way here can be followed. Two sorts can be run again and give the same result: `make tape`, and `tools/voices_ai/make.py`, the stand-in voices (the latter byte for byte only on the same computer). Most scene files were corrected by hand afterwards, so **the scene file is the source**, not the tool that first wrote it.

How close it comes: `tools/compare.py` compares each scene with the tape (SSIM). Most scenes reach about 0.93, and so do the hall, the corridor and the voxel landscape with the textures that `make tape` makes. The island (0.91), Sega's logo (0.84) and the canyon (0.76 with half its rows, as it is shown) stay below.

## Credits and licence

The original demo, its design and its music are the work of the people at Zyrinx and Lemon.

The code and everything made for this project is under the **GNU Affero General Public License, version 3** ([LICENSE](LICENSE)), except:

- drum samples: cut from *Virtuosity Drums* by Versilian Studios and Karoryfer Samples, CC0 ([where from](assets/drums/PROVENANCE.md))
- stand-in voices: made with Qwen3-TTS ([how](assets/voices/PROVENANCE.md)); the words are the film's
- small stills from the tape in `docs/` (`beside.png`, `layers.png`, `placed.png`, `same.png`, `solved.png`, `stages.png`, `traced.png`), and the textures seen in the other pictures there and in `corrections/`: the work of Zyrinx and Lemon, shown to discuss it
- `m32x/sega/security.bin`: Sega's start-up program, 1,040 bytes. It is Sega's, not ours; a 32X compares it byte for byte and starts no cartridge without it ([more](m32x/sega/README.md))

The logos, names and trademarks of Sega, Zyrinx and Lemon belong to their owners; the drawings of them here are ours. Apart from that start-up program and those pictures, no code, graphics or sounds of Sega's, of the original demo or from a game are in this repository.
