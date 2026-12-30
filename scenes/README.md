# Scene files

Saved changes show at once in the running viewer. Metres, seconds on the tape, degrees, colours 0 to 255; `#` starts a comment.

- `kind card|world|voxel|swirl`, `time FROM TO`, `sky R G B`, `fog NEAR FAR`, `light X Y Z AMBIENT`, `smooth` (gouraud), `unlit 0|1`, `sun X Y Z [FROM TO]` (a direction; `sunat`: a place)
- `mat NAME R G B [TEXTURE POINTS_PER_METRE]`
- `cam TIME X Y Z YAW PITCH ROLL` (K in the viewer prints one)
- `rough R`, `steep S`, `noroad`, `st Z X Y HILL_LEFT HILL_RIGHT WIDTH_LEFT WIDTH_RIGHT MAT_LEFT MAT_RIGHT`, `roof Z0 Z1 HEIGHT`,
  then `track STEP ROAD LINE VERGE ROOF`
- `hill X Z RADIUS HEIGHT`, `band MAT FROM_HEIGHT`, then `field X Z CELL NX NZ WATER`
- `box MAT X Y Z W H D [YAW LEAN TAPER]`, `wall MAT X0 Z0 X1 Z1 Y0 Y1 [PIECE]`, `floor MAT X0 Z0 X1 Z1 Y [PIECE]`
- `lamp MAT X Y Z SIDE [LIT]`, `glow X Y Z SIZE R G B`, `stop X Y Z YAW`, `text MAT X Y Z SIZE YAW WORD`, `chevron X Y Z LENGTH YAW`,
  `palm TRUNK LEAF X Y Z HEIGHT LEAN`, `temple MAT X Y Z SCALE YAW`, `torii MAT X Y Z SCALE`
- `line TIME X Y WHOLE TEXT` (X -1: in the middle; WHOLE 1: not typed letter by letter)
- `still NAME FROM TO`: a picture, build/stills/NAME.raw. tools/drawlogo.py draws it from the named shapes in scenes/logos/NAME.shapes (run it for zyrinx, lemon and sega to get the pictures; it needs the tape only to fit)
- `typed FROM STEP ROW X1 X2 ...`: the still's part from ROW down appears letter by letter: at FROM up to column X1, STEP seconds later up to X2 and so on
- `path FILE`: a camera solved from the tape by tools/solve_camera.py and tools/use_camera.py; it takes the place of the `cam` lines
- `poly MATERIAL BIAS x y z x y z x y z [x y z ...]`: one face, of 3 to 16 corners; with more than 4 it must lie on the ground. BIAS (0 to 255) moves it forward in the drawing order by that many quarter units
- `sheet NAME W H`: a texture from build/sheets/NAME.raw (15 bits, sides powers of two up to 256; not in the source tree, tools make them)
- `pane SHEET BIAS x y z u v` (four corners in one line): a rectangle of a sheet, u and v in texels 0..255; perspective is not corrected, so long ones are cut into pieces
- `lit SHEET BIAS x y z u v light` (four corners in one line): a pane with a light (0 to 255) of its own at every corner
- `rows FROM TO [LEFT RIGHT]`: the picture is black outside these rows, and columns
- `tiles MATERIAL BIAS x0 z0 x1 z1 y SIZE`: level ground in tiles of SIZE
- `text ... WORD [BIAS]`: lettering, 12 if left out
- `marks/`: points read off the tape, placed by tools/trace.py
- `drop 1`: a face with a corner behind the camera is left out whole instead of cut, as the original does in the opening (14.1 and 20.9 s)
- `palette NAME N [haze]`, `tile NAME W H`: a sheet with a byte for a texel and up to 128 colours for the whole scene (build/sheets/NAME.pal, NAME.t8, made by tools/tiles8.py); used by `pane` and `lit` like a sheet, W at least 16
- `spot x y z light`: a corner of the land with the light (0 to 255) that always falls on it, numbered from 0; `land BIAS r g b a b c`: a triangle of three spots in one colour, under the clouds
- `clouds WIDE ROWS x z dx dz`: the clouds' shadows, a map with squares of 8 m, its corner when the scene starts and how far it drifts in a second; then its light (255: no shadow) in lines of `shadow`
- `node x y z r g b`: a corner with its own colour, numbered from 0; `tri BIAS a b c`: a triangle of three nodes
- `split DISTANCE`: panes nearer than this are drawn in 2 x 2 pieces, from half of it in 4 x 4, from a quarter in 8 x 8, so that their textures hardly bend; a pane is folded from its first to its third corner
- `shaded BIAS x y z r g b x y z r g b x y z r g b [x y z r g b]`: a face of 3 or 4 corners with a colour (0 to 255) of its own at every corner; no light falls on it. BIAS as in `poly`
- `shine X Y Z`: a street lamp's light, with its six reflections in the lens; drawn last and through everything, only while its middle is in the picture, weaker in the haze (night, up to 32)
- `until SECONDS`: every face before this line is drawn only up to then (not together with `flat`); `later SECONDS`: every face after it only from then on, up to four times in a scene, with rising times
- `flat`: every face before this line lies on the ground and is drawn first, in the order of the file
- `lens DEGREES`: how wide the picture is; 90 if left out, which is what the tape shows. Scenes that say 70 were made before that was known
- `# part NAME`: a comment that names the thing the lines after it belong to; `tools/parts.py SCENE [--video]` measures each thing against the tape and draws its wireframe over it
- voxel (src/voxel.c; map points): `landscape FILE` (colours, haze, heights; made from the tape by `tools/assets.py voxel`, a plain one if the file is missing), `picture NAME FILE WIDE HIGH`, `thing NAME X Z [LIFT]`: that picture stands there and always faces the camera. `voxel.blocks`, for `tools/voxel_ground.py`: `same COLUMN ROW  COLUMN ROW ...`, blocks of 32 x 32 points that are one and the same
- swirl (src/swirl.c; steps of the effect, points): `clock START MILLISECONDS`, `fade SHADES LOSS`, `zoom STEP V` and `turn STEP V` (straight lines from one to the next), `spark STEP X Y RADIUS BRIGHT`, `dots NUMBER RADIUS BRIGHT` and `row STEP X0 Y0 X1 Y1` (a row of points with moving ends)
