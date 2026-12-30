# Tech Notes

![Nine scenes from this project](docs/scenes.png)

Contents: [source](#1-source-content) · [AI usage](#2-ai-usage) · [cameras](#3-recovering-camera-paths) · [polygons](#4-recovering-polygons) · [textures](#5-recovering-textures) · [voxels](#6-voxel-scene) · [swirl](#7-the-swirl) · [multithreading](#8-multithreading) · [tricks](#9-tricks) · [music](#10-music)

## 1. Source content

As far as is known the original binary is lost so we worked from the tape. It was used as the source of truth with SSIM comparison and deduplication with `tools/unique_frames.py` since the demo drops frames. The video is fairly blurry with tape damage which made the reconstruction more difficult.

![Comparison of the tape with our version](docs/beside.png)

*1st and 3rd columns are the tape, 2nd and 4th is this repo. The demo is the work of Zyrinx and Lemon.*

## 2. AI Usage

The code is mostly written by AI, which means tools needed to be made to correct the output. These include a polygon picking tool:

![The canyon's well as it was marked, and now](docs/corrected.png)

*Annotating incorrect polygons and the fixed version*

A polygon outline tool:

![The walls beside the canyon's gate, outlined on the tape, and ours](docs/traced.png)

*Two low walls beside the gate were missing. Clicking their corners on the tape, in several pictures, showed where they stand and how high they are*

A voxel billboard placement tool:

![Things of the landscape set by hand on the tape, and ours](docs/placed.png)

*Setting billboard placements manually helped with recovering the map topology and camera*

A voxel repeated tile indication tool:

![Squares of the landscape's map marked as the same block, from above and on the tape](docs/same.png)

*The landscape is built from repeating blocks of 32 x 32 points. These nine squares of road were marked as the same one, so every picture that shows any of them helps to restore it*

## 3. Recovering camera paths

COLMAP was used to find the camera movement for scenes with sufficient detail, which then allowed recovering the polygons and textures.

![Corners followed on the tape, and the camera and points found from them, over the finished scene](docs/solved.png)

*Left: the corners COLMAP used and motion vectors. Right: View from above.*

![The nod at the end of the landscape](docs/nod.svg)

*Recovered camera path vs. original samples. This is the up and down tilt at the end of the voxel scene.*

## 4. Recovering Polygons

Once the camera was recovered it became possible to reconstruct the scenes.

![Various visualizations](docs/stages.png)

*From top left, the tape, COLMAP points, edges, built shapes from edges, our version, and the camera path*

A combination of construction from measurements, fitting and manual techniques was used.

![Four levels from above, with the camera's way](docs/plans.png)

*Four of the scenes from above.*

## 5. Recovering textures

The canyon, hall and corridor scenes needed to have their textures recovered from the video. This was done by un-projecting and averaging the output along with some manual picking. The recovery is mostly automated through scripts.

![Finding out which texel each point shows](docs/texels.png)
*Recovering textures from the hall scene*

From what I can tell the trick with the canyon scene is a small amount of textures reused with different Gouraud shading to imply different surfaces. These were cut from the tape in areas where each texture was large and evenly lit.

![The canyon taken apart: its faces, its colours, its light, both together, the haze, and the tape](docs/layers.png)

*Progression of steps in the canyon rendering*

## 6. Voxel Scene

The drawing sends out lines in a cone on a heightmap and draws columns of color.

![One picture of the landscape from above, and the picture](docs/above.svg)

*Visualization from above*

![One column of the landscape](docs/column.svg)

*Visualization of visibility checking*

A successor of this engine eventually ended up in Amok.

![The map in colour and as heights, with the flight over it](docs/landscape.png)

*View of the recovered color and height maps from above plus the camera path*

![The map in blocks of 32 x 32 points](docs/blocks.png)

*The map is packed into 32x32 repeating blocks to save space*

The map is stored on the cartridge so blocks are loaded into memory according to what is visible.

![Which cells of the map are in RAM for one picture](docs/window.svg)

*On average ~7 new cells have to be loaded per picture during the scene*

## 7. The swirl

![The swirl at six moments](docs/swirl.png)

The swirl formula is:

    new = 1/2 of pic N-2 + 1/2 of pic N-1 (rotated and scaled) + new lights

## 8. Multithreading

The work needs to be split across the 2 SH2s and the 68k to get better speed.

```mermaid
flowchart LR
    subgraph A[Main SH-2]
        A1[every second cell:<br>in sight? turn corners] --> A2[cut and project<br>its share of faces] --> A3[draw its<br>band of rows]
    end
    subgraph B[Second SH-2]
        B1[the other cells,<br>then sort] --> B2[cut and project<br>its share] --> B3[draw its<br>band of rows]
        B4[mix the drums:<br>an interrupt each 1.45 ms]
    end
    subgraph C[68000]
        C1[music: FM and PSG]
        C2[joypad, television pictures]
    end
    A1 -.-> B1
    A2 -.-> B2
    C1 -- which drum, how loud --> B4
    A3 --> S[swap frame buffers]
    B3 --> S
```

## 9. Tricks

The hall and corridor scenes use a simplified Doom-style renderer since all the camera angles are on-axis. This is similar to the 32X X-Men prototype.

![The hall taken apart: its faces, which are drawn in columns and which in rows, its light, and the picture](docs/runs.png)

*Visualization of the hall/corridor rendering*

![How a column of a wall and a row of the floor are drawn in the corridor](docs/straight.svg)

*Explanation of the hall/corridor rendering technique*

The line table is used to double the scanlines on Canyon. It's hard to tell from the video but I'm not sure how they got ~14 FPS on this scene if it was truly full resolution.

![The canyon with all rows, and with every row shown twice](docs/rows.png)

*Comparison of quality at full and half resolution*

## 10. Music

I believe the music on the original video is dubbed over and is not realtime on the 32X. There's no aliasing or resampling type artifacts that are typical with tracker music and the synth sounds are not typical of the ym2612. To save SH2 time I decided on ym2612+psg+4 channels of PWM sound for the drums. The song is written in Furnace using some tools to evolve ym2612 patches that sound similar to the tape.

The 32X mixer handles ADPCM decoding for the voice samples as well and runs at 22 kHz and takes about 2% of one SH2 (measured in an emulator). The 68K handles the actual music player.
