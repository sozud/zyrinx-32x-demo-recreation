# What was set by hand

What the figures in [TECHNICAL.md](../TECHNICAL.md#2-ai-usage) are drawn from (`make docs`), as the tools saved it. The tools themselves write into `review/`, which git ignores.

| File | Made with | What is in it |
|---|---|---|
| `polys.txt` | `build/demo --mark` | One mark, the canyon's well: scene, time, camera, the point clicked, the words, and the face with its corners |
| `marks/36.png` | the same | Our picture when the mark was made. Pink: what was clicked |
| `trace.txt` | `build/demo --trace` | Outlines traced on the tape: a palm's leaf, and the walls by the canyon's gate |
| `sprites.json` | `tools/voxel_place.py` | For each plant, stone and lamp: the foot (x, y) and height in the pictures where it was set |

What was said with `tools/voxel_label.py` is in [scenes/voxel.blocks](../scenes/voxel.blocks).

`sprites.json` was made with the first version of its tool, which showed other pictures of the things; names and places on the map were brought over to the present scene. To go on from it, copy it to `review/sprites.json`.
