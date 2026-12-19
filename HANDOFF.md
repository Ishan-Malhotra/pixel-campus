# Handoff: BITS Pilani Campus Explorer

_Last updated: 2026-12-13 (Ram-Budh mess a step off an even west footpath; Shiv Ganga beds mix shrubs and flowers. The tower banner is Clock Tower)._

_The history of how it got here is in `WORKLOG.md`, which is append-only._

**Read in this order:** this file (**§0 first**) → the last few entries of `WORKLOG.md` → `art/pieces/README.md` (the user's art
checklist). `SPEC.md` and `tiled/GUIDE.md` are partly outdated (see §10).

**Two rules from the user that apply to every session:**
- **Log everything in `WORKLOG.md`:** one entry per piece of work, written as you go. Each entry says what was asked, what changed and why, the files, the commands, how it was checked, and what is left (including failed attempts). Never edit or delete an old entry; correct it with a new one.
- **Update this file before you finish.** It must always describe the current state, not the history.

---

## 0. Master audit / agent lanes (2026-12-02 12:58) — READ BEFORE EDITING
Several agents ran in parallel today and stepped on the same files. This section is the freeze / ownership map so
they do not ruin each other's work.

### What is true right now (overrides older bullets below if they disagree)
- **Live map:** `tiled/maps/phase1.tmj` is **612 × 796 tiles** (9792 × 12736 px). The previous **236 × 422** map
  (streets, roundabouts, stamps, garden) was copied to tile **(197, 146)** and not redrawn. Spawn is the same porch,
  now at **(4534, 3458)**. New land around it is OSM roads, placeholder blocks, bhawan stamps for Malviya-B,
  Rana Pratap and Ashok, and tree rows. Also on the new land: **Meera**, **SR**, the **library**, the **museum**,
  the **pool**, and the rest of the campus box as placeholders. Backup of the 236 × 422 map:
  `phase1.backup-extend-campus.tmj`. `blueprint.py --force` refuses to shrink this map. Do not run
  `extend_campus.py` again (it would shift the campus a second time). South of Gandhi Marg still has **Vyas**,
  the temple, Shiv Ganga, Med-C, Akshay, and the two **C'not** rows. Walker routes in `npcs.json` were shifted by
  the same (3152, 2336) px so they stay on the porch and the hostel paths.
- **Safe street snapshot:** `tiled/maps/phase1.backup-1246-fd-labels.tmj` = last known **187 × 230** street map with
  FD labels (before the south remap stuck). `phase1.backup-1202-south.tmj` = bare 236 × 422 blueprint (no streets).
  `phase1.backup-1202-south-final.tmj` ≈ current 236 × 422 with streets (byte-identical to `phase1.tmj` at audit time).
- **Git:** `main` and `garden-3m-scale` both point at `72719e6` on GitHub.
- **Typecheck:** `npx tsc --noEmit -p game` was clean at audit time. No merge-conflict markers in `WorldScene.ts` /
  `BootScene.ts`.
- **Dev server:** Vite is running at http://127.0.0.1:5179 (`cd game && npx vite --port 5179 --strictPort --host 127.0.0.1`).

### Near-miss that already happened
A south-expand run wrote a **236 × 422 blueprint with no street tiles** over `phase1.tmj` while the game still had
the old 187 × 230 streets. The zebra agent restored from `phase1.backup-1232-fd-labels.tmj`, re-copied FD zones,
re-ran beautify + roundabout. Minutes later the live map was 236 × 422 **with** streets again. **Do not** run
`blueprint.py --force` unless you will immediately re-run exterior → beautify → roundabout → tiled_to_game, and
back up first.

### Ownership lanes (one owner at a time)
| Lane | Owns these files | Do not touch if another agent is in this lane |
|---|---|---|
| **Streets** | `tools/v4/beautify.py`, `tools/v4/roundabout.py`, `tiled/maps/phase1.tmj` (decor/props/street layers), `data/phase1_{beautify,roundabout,roads}.json`, street/roundabout generated tiles | Map geometry / road look |
| **Blueprint / stamps** | `tools/v4/blueprint.py`, stamps under `tiled/stamps/`, `data/phase1_slots.json`, `data/phase1_frame.json` | Full-map rebuilds; **never `--force` without Streets lane ready to rebuild** |
| **Game UI / camera** | `game/src/scenes/WorldScene.ts`, `game/src/style.css`, `game/index.html`, radar/minimap assets | Radar, fly-to, movement feel |
| **Boot / loading** | `game/src/scenes/BootScene.ts`, `game/public/ui/*`, `tools/v4/loading_gif.py`, `art/loading/*` | Title card / Enter gate |
| **Avatars / NPCs** | `game/public/sprites/*`, cast/npc JSON, player draw helpers (`tools/draw_player.py`), WorldScene spawn bits for NPCs | Character art and NPC placement |
| **Docs** | `HANDOFF.md`, `WORKLOG.md` | Append WORKLOG; patch HANDOFF carefully — do not rewrite §0 away |

**Shared choke points** (serialize edits; announce in WORKLOG before starting): `phase1.tmj`, `WorldScene.ts`,
`tiled_to_game.py`, `HANDOFF.md`.

### Active / unfinished at audit time
- **Streets:** the same kerb, footpath and hedge runs on every straight road on the map. Zebra crossings are two tiles along the road and at least 52 tiles apart (7 on the map). A screen holds one. Diagonal bends stay as drawn.
- **NPC agent:** done. Six original students. **Menu** opens a small box; **Avatar** in that box opens the picker (sprite on the left, names on the right). **51** walkers in `sprites/npcs.json`: the original eight around the porch and Ram/Krishna, plus one beside most named places (library, Meera, temple, Shiv Ganga, C'not, the pool, the north hostels, and so on). They are solid: you stop against them, and they turn around if you or another student is in the way.
- **Vercel deploy:** login never finished; `game/vercel.json` exists; not deployed.

### Hard rules for every agent (add to the usual ones)
1. Before editing a choke-point file, read §0 and the newest WORKLOG entries. If another lane owns it, stop or ask.
2. Never replace `phase1.tmj` from a backup without checking **width × height** and whether `decor` is empty.
3. After any map edit, run `tiled_to_game.py` before claiming the game is updated; after beautify always run
   `roundabout.py` next.
4. Prefer one vertical slice (streets **or** UI **or** NPCs), not all three in one session.
5. Commit only when the user asks; until then keep backups named `phase1.backup-<HHMM>-<what>.tmj`.

---

## 1. The project in one paragraph
A browser game in the style of Pokémon Emerald: a top-down pixel-art **BITS Pilani (Pilani) campus** you can walk
and cycle around (outdoors only for v1). The user, Ishan, is a student there and not a pixel artist. They generate
the art in a free image tool; Claude cannot generate raster images. The layout must match the real campus: geometry
comes from **OpenStreetMap**, and is checked against **satellite** screenshots and the user's street photos. The game
is Phaser 3 + TypeScript (`game/`); maps are built by Python scripts (`tools/v4/`) through Tiled JSON (`tiled/`).

## 2. State right now
- **Map:** `tiled/maps/phase1.tmj`, **612 × 774 tiles of 16 px**, **3 m per tile**. The built campus sits at tile
  (197, 146). OSM is rotated **−8.75°**. Spawn at the Clock Tower porch **(4534, 3458)**. See §0.
- **Phase 1 area:**
  - Main Building, Rotunda, NAB blocks and the Snake Path;
  - the hostels Ram, Budh, Krishna, Gandhi, Shankar, Vishwakarma (VK), Bhagirath, Malviya-A, and now **Vyas**;
  - the messes;
  - south of Gandhi Marg: **Saraswati Temple**, **Birla Shishu Vihar** (placeholder at (3794, 7304) 298×447; neighbours at GOD 3976,7227 and 3723,7220 gone). Unnamed block `r5372378` at (3584, 6496) 464×592 — shrunk from the south so a full north shoulder fits: hedge @7088, 2-tile footpath 7104–7120, kerb_b @7136, then 4 asphalt (7152–7200) matching the east N–S road; south kerb/path/hedge mirrored. Interior trees/canopies/shadows in GOD 3575,6470 cleared. East join opens the west shoulder through the carriageway. **Shiv Ganga**, **Med-C**, **Akshay**, and the two **C'not** shop rows;
  - the rest of the pilani.space campus box around that core: **Meera**, **SR**, **Malviya-B**, **Rana Pratap**, **Ashok**, the **library**, the **museum**, the **pool**, messes, and the faculty blocks. These were added by `extend_campus.py` without moving the drawn campus (it now sits at tile 197, 146). A vertical road used to get a tree on every tile, because the stride only looked at x. The column at x 2192, from y 4816 to 6128, is now every fifth tree (80 px). The stride in `extend_campus.py` follows the road, so a later run does not stack them again. Do not run `extend_campus.py` again anyway; it would shift the campus a second time.
- **Buildings with the user's art:**
  - Main Building (west wing labelled **FD 3**, the tower **Clock Tower**, east wing **FD 2**);
  - the Rotunda with its amphitheatre (east hedge tongue into the road at GOD 4816,3673 cleared on `tiled/stamps/rotunda_piece.png`; backup `rotunda_piece.backup-0208-hedge-road.png`);
  - **FD 1**, the user's picture, at (5582, 3008) 563×560. South arcade faces the south side of the lot. `python3 tools/v4/place_fd1.py`. The courtyards are drawn and closed: the stairs sit about 120 px of roof away from the lawn, so a gap there would be a tunnel. The hedge on the west footpath, GOD 5498,3009 70×836 (tiles 343,188 5×53), is gone. The lawn between that path and the wall, GOD 5516,3006 111×539 (tiles 344,187 8×35), is asphalt: cars park there. The footpath and the street trees stay. Fifteen bike racks stand on that asphalt in GOD 5518,3357 104×198 (tiles 344,209 8×14), and fifteen more in GOD 5521,3038 82×200 (tiles 345,189 6×14), on the same columns. A later `beautify.py` would grow the hedge back over the parking. A later `blueprint.py --force` wipes the building; run `place_fd1.py` again after.
  - **VK Bhagirath mess**, the user's picture, at (5671, 4606) 226×210. The same block, south arcade still south, is KG mess at (5119, 4606) and Shankar Vyas mess at (5127, 6254). A left-right mirror is RP mess at (5935, 4606), Ram-Budh mess at (3752, 4622), 8 px east of the two-tile west footpath, and Malviya mess at (2988, 4632). Malviya's lot is 80 px tall and sits on Malviya-B, so that copy is just south of the hostel and 2 px short of the SAC. The unnamed placeholder that sat under that arcade, OSM `r5372456` at (2944, 4752) 208×256, is gone. Its slot is `removed`, so a later `blueprint.py` or `small_houses.py` does not put it back. `python3 tools/v4/place_vkb_mess.py`. The unnamed shed west of VKB mess, OSM `w360851304` at (5536, 4624) 96×160, is gone (GOD 5531,4613 103×172). That slot is `removed`, so a later `small_houses.py` or `blueprint.py` does not put it back. A later `blueprint.py --force` wipes the mess stamps; run `place_vkb_mess.py` again after.
  - The building in front of the messes, east of Ram-Budh mess, is the user's picture at (3996, 4702) 100×130, a quarter larger than the first fit. Each game pixel is the average of the source, then snapped, so the outline and the bands stay solid. South windows sit on the south edge of the old lot (4016, 4624, 80×208). The east edge stops at the footpath, so it does not cover the road. It has no zone and no name. A left-right mirror of the same picture is in front of KG mess at (4976, 4686) and in front of Shankar Vyas mess at (4976, 6334), west edge on the footpath, steps toward the road. The same facing as the Ram-Budh copy replaces the beige block east of RP mess, at (6188, 4702), east edge on the footpath. The hedge in front of the Ram-Budh copy, column 255 from row 302 through 307, is lawn; the street hedge starts again at row 308. The same hedge in front of the two mirrors (column 311, rows 301–307 and 404–411) is lawn. `python3 tools/v4/place_warden.py`. A later `blueprint.py --force` wipes it; run that script again after. A later `beautify.py` would grow the hedge back.
  - the hostels, including Vyas (one image, mirrored where the gate faces east).

  Malviya-B, Ashok, and Rana Pratap use the hostel stamp with the gate facing east, the same stamp as Budh. Ashok and Rana Pratap sit on the tile grid, one tile back from the hedge on their east road (Ashok on Bhagirath's row, Rana Pratap on Vishwakarma's row). The hedge is open at the gate, with a path and a zebra, the same opening Budh has. The trees that stood in those two openings are gone; the rows on either side of the gate stay. The two **NAB** footprints are clear wall rings only (`python3 tools/v4/nab_outline.py`), built the same way the Snake Path gets its curves: OSM outer rings (`w1384781374` west / `w1384781375` east, 43 and 49 pts with the real setbacks), thick stroke with `joint='curve'`, then `SMOOTH=7` Gaussian blur on the ring (same constant as `tiled_to_game.py`). Clipped below the Rotunda’s south edge so the amphitheatre stays clear. Stamps at (4256,3936) 240×1216 and (4544,3936) 256×1216; interiors open for fill. Outline points saved in `data/nab_outlines.json`. West roof art is placed: `art/pieces/nab_west_roof.png` → stamp at tile (268,301) 13×20 / (4288,4816) 208×320 via `python3 tools/v4/place_nab_roof.py` (also re-attaches the outline stamps if missing). The same stamp, flipped left-right, is the east wing at (4576, 4816) 208×320 (`nab-east-roof`). Its outer edge meets the inner edge of the right road hedge (tile column 299, x=4784), the same way the west courtyard starts at the left hedge. The facade faces the path and does not cross it. Backup `phase1.backup-2251-nab-east-mirror.tmj`. Backup `phase1.backup-0233-nab-west-roof.tmj`. The draft NAB painter stays in God → **NAB paint**. Everything else is a plain placeholder sized to its OSM footprint: the library, the museum, Meera, SR, the temple, Med-C, Akshay, both C'not rows, and the faculty blocks. **Shiv Ganga** is a circular canal, not a building stamp: 400 yards around and 40 feet wide, from the Birla Education Trust's description. Its centre is (4536, 8496), on the straight line through the Rotunda (4536, 3736) and the Saraswati temple (4536, 7491). The cottage sits in the middle of the island. It used to sit 200 px east of that line, on the OSM cottage point. Four white bridges and a stone walk cross and circle it, and a stone path runs north toward the Saraswati temple. The water is the user's current tiles in `art/pieces/water/` (east, west, north, south). Each sheet is eight frames at 4 fps (`canal_0`, depth just above the ground). The waves stay on the first frame until the canal is inside the main camera, then they play, and they stop again when it leaves the screen. The still ground keeps the first frame underneath. The current runs clockwise: east along the north bank, south on the east bank, west along the south bank, north on the west bank. The water keeps the tiles' own blues. The palette snap used to turn them grey, and those pixels are put back afterwards. Inside the ring, from the satellite: a stone promenade, two bands of planted beds split by radial paths, and an octagonal pad east of the cottage. The island inside the water is the user's circular garden, 532×535 centred on the canal at (4270, 8229). Paths, lawns, and the terracotta court are walkable; the rail, bushes, and fountain block. The inner circle is the garden stamp again, 532×535 at (4270, 8229). The expanded building that covered it is off the map. The canal stays: centre (4536, 8496), water from radius 278 to 343, four bridges, the outer walk. `python3 tools/v4/place_shivganga_island.py` places the garden and does not drop the canal. Do not run `place_shivganga_building.py`; it covers this circle. The water blocks; the bridges, the walk, and the garden paths do not. `python3 tools/v4/shivganga.py` rebuilds the ring; `tiled_to_game.py` paints the water and the garden (neither reruns blueprint).  Reference photos are in `art/reference_shivganga/`. **Saraswati Temple entrance:** stamp from the user art at (4277, 6928) 508×379, under the north hedge only (road untouched); temple placeholder moved to y=7307. `python3 tools/v4/temple_entrance.py`. **Saraswati Temple** stamp from user art at (4304, 7304) 467×645 — top T covers GOD 4304,7304 467×94 (tiles 269,456 30×7); keyed grass, one NEAREST resize (no 2px subsample), palette snap. `python3 tools/v4/place_saraswati_temple.py`. A stray gold line on the north courtyard paving (GOD 4510,7328 60×16) is painted back to the stone. Canal pushed south 22 tiles via `python3 tools/v4/push_canal_south.py` (cut y=7952): map **612×796**, canal centre (4536, 8496), ~200 px grass gap temple→water for a future forest line (not planted); east vertical road stretched through the insert; C'not approach shifted with the canal. Backup `phase1.backup-1225-push-canal.tmj`. The **GD Birla statue** stands in the lawn north of the road, centred in the rectangle (4412, 6585, 235×169). It is the cut-out drawing at its own pixel size, 123×171, so the dome and the figure stay sharp. A hedge runs around that lawn, with a two-tile gap in the middle of the south side so you can walk in from the path. The tree that stood in the lawn is gone, and no trees were added. The shrine blocks, including the open arch. `python3 tools/v4/place_birla.py` rebuilds it from `art/new/gd_birla_cut.png` (it does not rerun blueprint). Drop art on the other slots later; the roads are already there. **Unnamed houses:** eight facades in `art/pieces/houses/` (grass background flooded off the border, then snapped to the palette). Each one is the colony size: scaled evenly into 120×96 and centred on its lot. 315 are placed. None of them sit inside the drawn main campus (tile 197, 146, 187×230) or on a road. A lot that cannot hold that size clear of a road, a named building, or another house stays a placeholder. Named blocks stay placeholders: the library, the museum, the hostels, the temple, the quarters, and the other labelled buildings. `python3 tools/v4/small_houses.py` rebuilds the stamps (gid 539) and does not rerun blueprint, and it leaves the workers' colony in place. A later `blueprint.py --force` wipes them; run `small_houses.py` and `colony.py` again after. **Workers' colony** on the grass east of the gymkhana, GOD 6492,6045 623×2090 (tiles 405,377 40×132): 48 houses, three to a row, sixteen rows. Each drawing is 1.5× the first colony cell (120×96 px) and keeps its own shape inside an 8×6 tile plot. The ground between them is grass. Trees stand in the side grass. `python3 tools/v4/colony.py`. The old cottages in that grass are not put back. The small house just west of the colony (GOD 6446,5952 100×87, OSM `w360851324`) is removed and `small_houses.py` will not place it again. **Localities** outside that campus: the OpenStreetMap streets enclose the town blocks (grass at most 36 tiles across between two roads). `python3 tools/v4/localities.py` fills those blocks with 336 houses at the colony size, on the same 8×6 plot with a two-tile gap. The drawn campus, the gymkhana, the forest, and the workers' colony are not filled. Open fields, which are wider than 36 tiles, stay empty. 23 unnamed slabs in those blocks were removed. A later `blueprint.py --force` wipes them; run `localities.py` again after. **La Casa Pizzeria** (Vatika): zone + renamed house stamp on OSM `w419419943` at (6972,2728) 104×96, banner zone (6956,2712) 136×128 — about 485 m NE of the clock tower (Plus Code 9H8R+8J). Still the purple-door house art; no dedicated facade yet. Backup `phase1.backup-0150-la-casa.tmj`.
- **Ground:**
  - **Front garden:** the area between the FD wings and the Rotunda is hand-designed in `blueprint.py`.
  - **M Lawns:** the lawn south of FD 2. The banner zone is (4944, 3664) 424×171. The road along the north is 32 px tall at (4888, 3632), and inside GOD 4914,3607 414×75 the lawn comes up to the road at y=3664, with no kerb or footpath. The west footpath ends in GOD 4786,3788 88×131 on a kerb that turns and runs down the side of the road. The strip in front of FD 2 still meets the steps. It stops short of Bhagirath's kerb. One circle sits in front of each FD 2 door, both starting at y=3656: west (4915, 3656) 88×76, east (5267, 3656) 88×76. Each is a grass island with one shrub. The grass that sat in the road at GOD 4791,3615 106×64 is gone, and there is no grass lip along the top of either circle: the ring is the curve. The clock-tower terrace paving stops at x=4804, under the hedges. The garden at GOD 4813,3664 is road and stops one tile above the south footpath; GOD 4832,3730 117×171 is one asphalt block: the hedge and the footpath there are gone, and it joins the road above to the street below. Three trees and two bushes that stood on the lawn were moved off it. The road strip GOD 4928,3631 461×32 stays asphalt. Five street trees stand in a line on the grass just under it, GOD 4988,3668 287×38, between the two circles, feet on a tile boundary so each crown sits on its trunk. Krishna Bhawan stays. `python3 tools/v4/m_lawns.py`. The circles are `disc` objects; `tiled_to_game.py` paints them as ellipses. A later `beautify.py` grows the hedge back across Bhagirath's opening and across the closed spur; run `m_lawns.py` again after it. Backup `phase1.backup-1605-m-lawns.tmj`.
  - **FD 3 forecourt:** the FD 2 road and circles, mirrored on the west wing, inside GOD 3711,3641 444×213. The road is 32 px at (3712, 3632) 456×32. Circles sit on the two doors: (3726, 3656) 88×76 centred on x=3770, and (4079, 3656) 88×76 centred on x=4123. Five trees stand between them, feet at y=3696, left edges 3824, 3872, 3920, 3968, 4016. The south footpath and the curved road to the east stay. `python3 tools/v4/fd3_forecourt.py`. Backup `phase1.backup-1730-fd3-forecourt.tmj`.
  - **Hostel district roads:** every road around the hostels is laid out by `beautify.py` in the look the user approved:
    - striped kerbs and 2-tile herringbone footpaths;
    - hedges on both sides;
    - dense tree rows; the street tree that stood in the road in front of Shankar, at (4832, 6126), is removed, and the paving under it is a road tile again;
    - zebra crossings, two tiles along the road, spaced so the screen shows one;
    - lamps, bins, benches, bike racks and shrubs;
    - lawn trees and grass variety.
  - **Copied campus:** those same streets, including outside the hostel box. A road does not change look at the edge of the hostel district. Diagonal bends are still left as drawn. The front garden's drive is left as designed.
  - **New land** (outside the old 236 × 422 rectangle): plain OSM road and path tiles, plus tree rows set back from the roads. It was not run through `beautify.py`.
  - **Gymkhana grounds** (east of Shankar and Vyas): the running track with a football pitch, two basketball courts, two tennis courts, a skating pad, the volleyball sand court, and the hockey field. Drawn by `python3 tools/v4/gymkhana.py` on the OSM pitches (the skating pad and the hockey field sit in the open grass the satellite shows). Locked palette only: there is no blue, so the basketball courts are slate and the tennis courts are teal. The surfaces are walkable. Trees that stood on them were removed. Roads, kerbs and hedges were left. A later `blueprint.py --force` wipes the stamp; run `gymkhana.py` again after.
  - **South Park:** the lawn at GOD 4269,5801 501×757 (tiles 266,362 33×48), between the two north–south hedges. The six lawn trees are gone, with their crowns and the shadows that belonged to them. The street trees and the shrubs on the paths either side stay. The east hedge is open at GOD 4752,5869 57×96 (tiles 297,366 4×7): seven tiles of lawn, with a finished hedge end above and below, so the path leads in. Walking into the park, including through that opening, shows the name South Park. Seven flower beds cross the south of the lawn, from the bands GOD 4308,6518 429×19, 4308,6471 431×19, 4312,6427 426×23 and 4313,6381 422×22 up through GOD 4310,6138 416×238. The two beds that sat furthest north are gone. Every bed is four rows of 16×8 blooms from `Tiles/Graphics/Autotiles/Pink orange flower[10].png` and `Yellow blue small flower[10].png`, mixed in short drifts of pink, orange, yellow, and blue. The grass lane between each pair is 8 px and stays walkable. Each sheet is two poses; the game plays them at 3 fps. The sheets keep their own colours: the locked palette would turn the pink brown and the blue grey. `python3 tools/v4/south_park.py`. A later `beautify.py` plants those lawn trees again; run `south_park.py` after it. Backup `phase1.backup-1234-south-park.tmj`.
  - **Forest walls:** one whole tree from `art/new/forest_sheet.png` (the clean tip, the same tree through the crown and the base), repeated in rows. A tree on the front edge, or one with nothing under it, keeps that crown and closes it with the rounded base from `art/new/forest_boundary.png` (`sheet_tree_full.png`, gid 548). The stump is chosen from the tree that was actually planted under it, not from a spot that was only a candidate. If the stump would leave the grass or the building gap, that tree is not planted, so an open crown is never the front of a stand. The base is the bottom of that sheet's tree, not a second mound pasted underneath. It stands in front of Rana Pratap and Ashok (tiles x 432–464, y 248–388), in the grove around Shiv Ganga and behind C'not (tiles x 250–430, y 476–584), and in straight rows on both sides of the road up to Connaught (5455,7695 500×436 and 5511,8227 444×214; `forest.py --cnot`), and as a thick stand on the two lawns at (6469, 4283) 574×180 and (6189, 3195) 278×469, plus temple/canal-gap stands at (4772,7305) 322×364, (4199,7436) 189×507, (4138,7957) 792×163, (4688,7668) 623×477, (4878,7878) 441×460, (4560,7953) 331×171 (`forest.py --marked`). Houses cleared in GOD 4109,7747 146×236. The two houses that stood in the north lawn are removed. Roads, the canal walk and bridges, the island, and a two-tile gap around each building's picture stay open. The old cypress crown at tile (263, 504), which stood in the canal, is cleared. A building drawn from its foot keeps that gap above the roof as well as beside the walls, and a tree is not placed if its picture would enter the gap. The wood itself is solid. Agents placing or repairing a forest follow `.cursor/skills/place-forest/SKILL.md`. Old crowns on the above layer that sat on the forest are cleared, and so are their trunks and the shadows in the marked patch. `python3 tools/v4/forest.py`. A later `blueprint.py --force` wipes it; run `forest.py` again after.
- **Game:**
  - Movement is smooth: a whole-number camera zoom with the player and camera snapped together.
  - Bike on B; tree canopies draw above the player.
  - Six original students share the player's 32×32 sheet (`python3 tools/draw_player.py` → `game/public/sprites/`, `cast.json`). The red shirt is the original sprite, unchanged. The faces are not on the HUD, and the title card does not come back over the map. **Menu** (Enter or **C**) opens a small box with **Avatar** and **Close**. **Avatar** opens a panel: the standing student on the left, the names on the right. Up and down move the cursor. **Back** or Escape returns to the box. **Close** wears that student. The choice is remembered in the browser. The same **Avatar** row is on the title card once the bar is full. **51** walkers use `sprites/npcs.json`. Eight stay on the porch, the terrace, the front lawns, and the Ram and Krishna footpaths. The other 43 walk a short line beside a named place, from the north hostels and the library down through the temple, Shiv Ganga and C'not, and out to the pool. They are solid, so you stop against them and they turn around if someone is in the way. A rebuilt map can put a path in a wall; they turn around if the next step is blocked. The preview is `data/debug/npc_spread.png`.
  - Collision uses 4 px cells.
  - While the map files load, a title card covers the screen (`game/index.html`, `game/src/style.css`, `game/src/scenes/BootScene.ts`). The picture is `game/public/ui/card.gif` (1280×720, 15 frames, about 0.8 MB), built by `python3 tools/v4/loading_gif.py` from `loading screen/video (1).gif`. It does not play that file whole. One frame is the plate, so the tower, walls and plaza stay still. Other frames only supply the sky and the foreground plants, and they play forward only, so the clouds do not run back. **PIXEL PILANI** / **by ishan** sits under the picture, then the bar, which fills with the real download. The card stays at least two seconds. **Enter** appears only after that and only once the bar is full, with a small menu whose rows are **Avatar** and **Enter**. The map starts from Enter. Choosing **Avatar** opens the picker; it is not shown until then (`game/src/titleCard.ts`, `game/src/scenes/WorldScene.ts`).
  - **God editor** (`game/src/god.ts`, the God button in `WorldScene`). **G** or **God** opens it. Escape closes it and puts the camera back to the walking zoom. The coordinate box starts at the bottom-right. Drag its blank space (the Coordinates bar, the instructions, or the cursor line) to move it off the tiles you are selecting. Buttons and the number fields stay clickable. The place is remembered in the browser. **Box** and **Shape** sit under the title. Box drags a rectangle on empty ground. Shape drags a freehand outline; a click still selects one tile. Drag inside a box or a shape to move it. The list under the zoom row is every box and shape, and the highlighted row is the one in the x y w h fields (for a shape those numbers are the box around the outline). **Remove** or Backspace drops that selection. **Copy** writes one block per selection. A shape adds a `shape x,y x,y …` line of its outline between the GOD line and the tile line. Scroll, or **−** / **+**, zooms the map while God is open, down to the whole campus and back up to the walking zoom. **Show** frames the box in the fields and zooms out if the box is bigger than the screen. Coordinates: origin is the top-left of the map, x grows east, y grows south, one tile is 16 px. Each block is `GOD n x y w h` then `tile col row w h`. `n` starts at 1. The four numbers are map pixels (left, top, width, height). The tile line is every tile that box touches. An agent edits that box, or stays inside the shape outline, and nothing outside it. **NAB paint** opens the separate NAB structure painter overlay.
  - While playing, the map is a cream-ringed circle at the bottom-left (`game/src/scenes/WorldScene.ts`, `game/src/style.css`). North stays up. The corner shows about 52 tiles (156 m) around the player, from `maps/minimap.png`. A gold arrow turns to face the way you are looking, and **N** is a badge at the top. Click the circle and it opens large, zoomed to about 40 tiles across, drawn from the sharper `maps/radar.png` (half the map's pixels). Drag to look around. The scroll wheel or **+** / **−** zooms between 22 and 150 tiles across. Click a spot, then **Fly**, and you land on open ground. **Close**, Escape, or a click outside puts the small map back. **M** hides the small map, or closes the big one.
  - Last checked: 0 console errors, all 8 hostel gates reachable from the porch, and `npx tsc` clean.
- **Git:**
  - `main` on GitHub is `42f3036`: the God-mode coordinate box, the Shape tool, and the rotunda hedge pulled off the east road, on top of the South Park entrance (`d80aadc`).
  - `garden-3m-scale` is still at `394b845` locally (ahead of its own remote). It does not have those edits.
  - Left untracked on purpose: `loading screen/` and `game/public/ui/video.gif` (raw title-card sources; the game uses `card.gif`), and `art/reference_nab/`, `art/reference_shivganga/`, and `art/reference_saraswati/` (local reference photos, not shipped).
  - The repo is public (github.com/Ishan-Malhotra/pixel-campus).
- **Dev server:** started 2026-12-03 at http://127.0.0.1:5179 (`cd game && npx vite --port 5179 --strictPort --host 127.0.0.1`). Check the port before starting another.

## 3. The pipeline (run from the repo root, in this order)
```
python3 tools/v4/blueprint.py phase1 --force     # OSM -> Tiled map, stamps, front garden; ~60 s
python3 tools/v4/exterior.py phase1 --approved   # legacy street strips; lays nothing inside beautify's area now
python3 tools/v4/beautify.py phase1 hostels      # roads, footpaths, trees, details round the hostels; ~10 s
python3 tools/v4/roundabout.py                   # the statue roundabouts (Gandhi, Patel) over beautify's crossings; ~3 s (always after beautify)
python3 tools/v4/tiled_to_game.py tiled/maps/phase1.tmj   # Tiled -> game/public/*; ~60 s
cd game && npx tsc --noEmit -p .                 # type-check (only needed if game/src changed)
```
- **Skipping a step** loses that step's work: a blueprint run wipes the decor/props it does not own, so always run
  the whole chain.
- **Tiled:** the user said "avoid wasting effort on tiled". `blueprint.py --force` may replace `phase1.tmj` freely,
  but **back it up first** (`cp -p tiled/maps/phase1.tmj tiled/maps/phase1.backup-<date>-<what>.tmj`). Backups so far:
  `phase1.backup-{1747,2130,2233,1116-2250,1117-hostels,1117-exterior,1117-beautify,1117-rollout,1120-roundabout,1205-footpath,1231-wider-roads,1232-fd-labels,1202-south}.tmj`.
  `1202-south` is a 236×422 blueprint with no streets. The playable map is the 236×422 street map (see §0). The user has
  never edited the map in Tiled; if they ever do, stop and ask before `--force`.
- **Plain `python3`, never `python3 -I`:** Pillow and numpy are in the user's site-packages.
- Every step is **deterministic:** reruns give the same map content; only Tiled object ids grow.

## 4. The tools (`tools/v4/`)
| script | does | writes |
|---|---|---|
| `blueprint.py` | OSM → rotated map; ground as Wang terrain tiles; building slots from OSM footprints; stamps (see §5); the front garden; dashed centre lines on big roads | `tiled/maps/phase1.tmj` (or `.generated.tmj` without `--force`), `tiled/tilesets/{terrain,buildings,props}.tsj`, `tiled/stamps/*`, `data/phase1_slots.json` (slots, hostel gates), `data/phase1_roads.json` (road centre lines, drive ends), `data/phase1_frame.json` (map frame), `data/debug/phase1_*.png` |
| `tiled_kit.py` | the terrain tiles and props cut from the user's art (`key_cut`, `flood_cut`); the locked 128-colour palette `PAL_IMG` | `tiled/tilesets/terrain.*`, `tiled/props/*` |
| `tiled_to_game.py` | Tiled → game. Smooths terrain outlines (`SMOOTH`); decor tiles drawn over the terrain; `paving` / `flowerbed` / `roadline` / `hedge` shapes; **`shadows`** layer (ellipses, `opacity`, darkened then snapped to the palette); tiles taller than the grid anchored bottom-left (canopies on `above`); `collision_x/y/w/h` tile properties as exact collision boxes; upright props depth-sorted against the player | `game/public/maps/main.json`, `main.meta.json`, `minimap.png`, `radar.png`, `tiles/campus.png`, `props/*`, `data/debug/game_render.png`, `game_collision.png` |
| `slice_trees.py` | the user's tree sheet `art/new/trees_sheet.png` → sprites. Colour-keyed (two background purples), watermark removed, sampled on the art's own pixel grid (2.91 px), palette-snapped, rims cleaned. Trees: whole / canopy / trunk / `canopy_cell` (for `above`); `_road` copies of the umbrella and twin with 3-tile crowns. **Palm and grass tuft are held** (not cut) until the user decides | `tiled/generated/trees/*`, `tiled/tilesets/trees.tsj` (39 images, first 24 ids fixed), `data/debug/trees_on_{grass,roof}.png` |
| `beautify.py` | street layout for an area (`AREAS`, currently `hostels`). See §6 | `tiled/generated/street/*`, `tiled/tilesets/street.tsj` + `street_objects.tsj`, the map's `decor` / `props` / `above` / `shadows` layers, `data/phase1_beautify.json` |
| `statue_island.py` | the user's statue art (`STATUES`: `art/new/{gandhi,patel}_statue_topdown.png`) → roundabout island stamps (2 tiles each in `statues.tsj`): 10-tile lawn circle with a white kerb, statue at 1:1 (5.12 px art grid), bronze on one palette ramp, statue top split for `above`, collision | `tiled/generated/statues/*`, `tiled/tilesets/statues.tsj`, `data/debug/statue_island_*_4x.png` |
| `roundabout.py` | the statue roundabouts (`ROUNDABOUTS`): Gandhi at tile (64.5, 201.5), Patel at (108.5, 201.5); each: ring 5 tiles, curved striped kerbs, 2-tile ring footpath, curved hedges, a zebra on an arm only when no other crossing is already on screen, no lane circle, island stamp, collision rects, "Gandhi Statue" zone; generated per pixel and cut into tiles (cells unchanged keep their tiles); removes beautify's props within 16.5 tiles | the map (`decor`, `buildings`, `above`, `props`, `shadows`, `collision`, `events`; objects `rb:*`), `tiled/generated/roundabout/*`, `tiled/tilesets/roundabout.tsj`, `data/phase1_roundabout.json` |
| `exterior.py` | the first, superseded street strips (2-tile footpath per hostel). Still in the pipeline but it skips every box listed in `data/phase1_beautify.json`, so it lays nothing for the hostels | `tiled/generated/exterior_tiles.*`, `tree_street_{a,b}.png`, `tiled/tilesets/exterior*.tsj`, `data/phase1_exterior.json` |
| `sat_register.py` | lines up every screenshot in `art/satellite/` with the map (roofs vs OSM buildings, or hand control points in `registration.json`) | `art/satellite/registration.json`, `data/debug/sat_{onmap,overlay,side}.png`, `tiled/underlay/phase1_satellite.png` |

## 5. Buildings
**User-owned files:** `art/pieces/*`, `art/stamps/*`, `art/reference_*`, `art/new/*` and `art/photos/*` are the user's. Never
overwrite them. Cleaned pieces and collision masks are made **once** from `art/pieces/_raw/` and are never
regenerated if they exist; the user may edit them.

| building | stamp | from | notes |
|---|---|---|---|
| Main Building (FD3 + tower + FD2) | `main_building` | `art/pieces/clock tower body.png` + `fd.png`, positions in `main_building_layout.json` (`compose_pieces()`) | rebuilt every run; fitted to the OSM width; porch 20 m south of the OSM Clock Tower point (`PORCH_SOUTH_M`). One stamp, three banners: west wing **FD 3**, the tower **Clock Tower**, east wing **FD 2** (OSM nodes, west and east of the tower) |
| Rotunda | `rotunda_piece` | `art/pieces/rotunda.png` + `rotunda_collision.png`, cleaned from `_raw/rotunda_raw.png` (`prep_rotunda()`) | `ROT_SCALE = 0.70` (plaza ≈ 61 m, checked on the satellite); enter by the west stair path or the south stub; the arcade blocks |
| 8 hostels | `bhawan` / `bhawan_m` (mirrored) | `art/pieces/bhawan.png` + `bhawan_collision.png` from `_raw/bhawan_raw.png` (`prep_bhawan()`) | always 21 × 32 tiles, centred on the OSM footprint; gate on the west wall as drawn (VK, Bhagirath, Krishna, Gandhi, Shankar, Vyas), east when mirrored (Ram, Budh, Malviya-A/-B, Rana Pratap, Ashok); courtyards repainted as lawn on the stamp; a dirt path runs from each gate to the road (`gate_path()`); VK keeps `LAWNS = 30` m clear in front of its gate (a guess until a satellite screenshot) |
| FD 1 | `fd1` | `art/pieces/fd1.png` via `place_fd1.py` | 563×560 at (5582, 3008), aspect kept, south arcade on the south edge. Solar cells keep five blues from the picture (the palette turns them grey). Courtyards drawn and closed. Not rebuilt by blueprint |
| Shiv Ganga island | `shivganga_island` | `art/pieces/shivganga_island.png` via `place_shivganga_island.py` | 546×549 centred on the canal (4264, 8222). Lawns are one green from the picture. Paths and the court are open; the rail, the round shrubs, and the fountain block. 43 shrubs and 40 South Park flowers share the old shrub spots. Water ring stays. Not rebuilt by blueprint |
| Shiv Ganga building | `shivganga_building` | `art/pieces/shivganga_building.png` via `place_shivganga_building.py` | 127×126 at (4455, 8434), centred in GOD (4455, 8409) 127×177. On the garden court. Courtyard open, south door open, roofs and the tree block. Does not cover the circle. Not rebuilt by blueprint |
| VKB mess | `vkb_mess` | `art/pieces/vkb_mess.png` via `place_vkb_mess.py` | 226×210. Same facing on VKB (5671, 4606), KG (5119, 4606), Shankar Vyas (5127, 6254). Mirrored on RP (5935, 4606), Ram-Budh (3752, 4622), and Malviya (2988, 4632). Not rebuilt by blueprint |
| building east of Ram-Budh mess | `warden` | `art/pieces/warden.png` via `place_warden.py` | 100×130 at (3996, 4702). Mirror in front of KG (4976, 4686) and Shankar Vyas (4976, 6334). Same facing east of RP mess at (6188, 4702). No new name. Edge at the footpath. Not rebuilt by blueprint |
| unnamed house-sized buildings | eight facades, `houses.tsj` | `art/pieces/houses/` via `small_houses.py` | grass keyed out; named campus blocks stay placeholders |

Old cut-outs (`main_west`, `fd2`, `rotunda`, `rotunda_art` in `art/stamps/`) are no longer built or placed. Their
files are left alone because they're the user's.

## 6. Streets around the hostels (`beautify.py phase1 hostels`)
- **Area:** every road within 10 tiles of the bhawans (`AREAS['hostels']`, `margin=10`). The region box is in
  `data/phase1_beautify.json`, and `exterior.py` leaves that box alone. `--areas-only` rewrites the box without laying
  anything.
- **Roads:**
  - Straight pieces come from the OSM centre lines in `data/phase1_roads.json`. Kinks are merged and positioned by
    weighted median, so the jog at Krishna's gate is straightened.
  - Each piece shifts by up to 2 tiles to keep footpaths off buildings, and lines up with the road continuing from
    its end.
  - Collinear ends up to 8 tiles apart are joined (Gandhi Marg).
  - Diagonal stretches are left as drawn, and the two ends of the front garden's drive are kept clear (`DRIVE_CLEAR`).
  - Asphalt is 5 tiles on the old 4-tile roads (dashed centre line) and 4 tiles on service roads: one tile was taken from each footpath (`ROAD_EXTRA`). It has subtle cracks, worn
    patches and manholes.
- **Rings by distance from the asphalt:** 1 = striped kerb (the strip faces the road; corner and inner-corner pieces);
  2–3 = herringbone pavers; 4 = hedge with wire posts and corner pieces; 5 = shrub clusters. Junction corners pave
  themselves. The ground road is wider than this carriageway (its tiles cover the shoulder). The footpath is still
  laid on that shoulder, so the bare road does not show through the paving.
- **Crossings:** every path that meets the hedge ring (every hostel gate has one) gets three things:
  - a 3-wide paved gap;
  - a clear way through;
  - a zebra crossing two tiles (6 m) along the road, still kerb to kerb, with tactile ramps.

  Crossings less than 4 tiles apart merge, and a hostel gate's crossing wins. The painted ones are then thinned to an even gap of at least 52 tiles (the view is 800 px, 50 tiles, wide), so a screen holds one. A roundabout arm is painted only when it is that far from a crossing already there.
- **Trees (the user wanted dense rows, as on the real roads):**
  - Street trees stand 3–5 tiles apart (`TREE_GAP`, `TREE_SKIP = 0.05`) on the footpath's outer line, straight on the
    pavers (no soil pit; the user removed it).
  - Crowns are at most 3 tiles wide (large) or 2 (medium). They never cover a crossing or a building, and never hang
    more than 1 tile over the road.
  - Shadows are 25 %, with 12 % dappled patches.
  - Full-size umbrella, twin, round and column trees stand on open lawns (`LAWN_CELLS_PER_TREE`).
  - The street copy of the twin is never used on footpaths, because its two trunks need 3 tiles.
- **Details per 20 tiles:**
  - 2 lamps and 1 bin;
  - a bench or bike rack where a building is close; bike racks only go on north–south footpaths;
  - sometimes a barricade.

  Spacing rules prevent doubles at corners.
- **Lawns:** grass without the old dot grid, plus tufts, small flowers, earth near paths and trunks, and faint
  irregular darker patches.
- **Flags:**
  - `--seed N` rerolls all the planting and details (default `SEED = 20261117`);
  - `--assets` remakes only the tiles and props.
- **Last run:** the whole 236×422 map. 845 street trees, 174 lawn trees, 1133 shrubs, 179 lamps, 108 bins, 22 benches, 10 racks,
  34 barricades, 7 crossings (each two tiles along the road, at least 52 tiles apart). Overview: `data/debug/beautify_hostels.png`; the approved test street:
  `data/debug/beautify_test.png`.

## 7. Front garden and Rotunda surroundings (`blueprint.py`, section "front garden")
- **The drive:** the OSM driveway `w285869287`, redrawn as one smooth arc past the porch. It has median hedges, a
  paved terrace up to the Rotunda (a `paving` polygon with slabs in rings), and a dashed centre line.
- **Hedges:** drawn as `hedge` polylines, in the style of the art.
- **Lawns:** both lawns are planted like `art/reference_main.png`: tall grass, palms, shrubs, the vegetable bed,
  conifers, flags and lamps.
- **Positions:** all of these are measured from the stamps' alpha, so they follow if a stamp changes.

## 8. Waiting on the user
1. **Satellite screenshots:** straight-down, north-up Google Maps screenshots of the strip north of the Main Building,
   the east strip, and the south edge, dropped into `art/satellite/`. Current coverage is 61 % of the map. They would
   give VK's real lawn depth, the lanes OSM lacks, and the tree and bare-ground areas.
2. **Art and entrance sides:**
   - Messes: the VKB picture is on VKB, KG, and Shankar Vyas. The mirror is on RP, Ram-Budh, and Malviya.
   - NAB: OSM wall outlines on the map; west roof section stamped at (4288,4816) and its mirror on the east wing at (4576,4816), ending at the right hedge. Rest of the interiors still open. Painter under God → **NAB paint**. Reference pack at `art/reference_nab/`.
   - Shiv Ganga: the garden circle is the latest picture, inside the canal. The old shrub spots are a mix: round shrubs and South Park flowers. The building picture sits on the court at (4455, 8434), 127×126, inside the box GOD (4455, 8409) 127×177. The canal, bridges, and outer walk stay. Look at `art/reference_shivganga/_look_only/bet_shivganga.jpg` (the Trust's photo: green roof, white bridges). Do not ship that file.
   - Library: `library.png` is placed, entrance stairs on the left. The stamp is (5651, 2377) 447×372, a quarter larger than the first fit and 64 px to the left. It still clears the west footpath, the south hedge, and the lecture theatre. The beige placeholder stays gone and the slot `w360851311` stays `removed`. The west strip of the lawn, tiles (345, 145) 24×32, is the grey-octagon and terracotta floor (`library-pave`). The west shrub row and the south path stay. The BITS Library name covers the stamp. A later `blueprint.py --force` wipes the stamp; run `python3 tools/v4/place_library.py` after.
   - Optional: `sac.png`, `small_house.png`. FD 1 is placed (`art/pieces/fd1.png`).

   The checklist with shapes and sizes is `art/pieces/README.md`. Buildings whose door is on a side wall: draw the
   door on the **left** and it gets mirrored where it faces east.
3. **Decisions not yet made:**
   - the palm and the grass tuft from the tree sheet (held);
   - a doorway through the Rotunda's arcade from the terrace (none now);
   - whether to keep the 7–9 MB aerial photos in `art/photos/` in the public repo;
   - whether to fix the roundabout bug (§9);
   - committing and pushing.
   - **Patel statue roundabout** (Krishna Marg × Gandhi Marg): built 2026-11-20, waiting for approval
     (`data/debug/roundabout_patel.png`).
   - **Gandhi statue roundabout:** built and approved 2026-11-20 (no lane circle: `LANE_CIRCLE = False`;
     `data/debug/roundabout.png`). Held for later: the mural wall (SW corner in map terms) and trees / lamps round it.

## 9. Known issues
- **Roundabout at the Gandhi statue:** done by `roundabout.py` (not by blueprint). Budh Bhawan's SE corner stands into
  its NW footpath (hedge wraps round it, see below); one stray dark kerb pixel at each straight/curve join. Rerunning `beautify.py`
  without `roundabout.py` after it brings back the old crossing.
- **Bhawan corners at the roundabouts** (Budh; Gandhi Bhawan, Shankar): they stand into the outer edge of the ring
  footpath (≥ 2.3 tiles stay clear by the kerb). `roundabout.py` wraps the hedge round each corner (footpath ends
  `BLD_CLEAR` = 16 px short of any building), so the footpath narrows to ≈ 1.4 tiles there (≈ 1 tile by Shankar).
- **Roundabouts are never drawn by blueprint** (existing blueprint bug); both statue roundabouts come from `roundabout.py`. In the highway branch, `if t.get('junction') ==
  'roundabout': continue` also skips the roundabout block below it. Fixing it changes junction shapes, so it's left
  for the user to decide.
- **Narrow footpaths:** 257 footpath lines are narrower than 2 tiles. These are places where a building stands closer
  to the road than the footpath needs (Ram and Malviya-A on the 2-lane west road, the placeholders by Krishna Marg,
  the Rotunda's stair path). The footpath narrows there; nothing is drawn on a building.
- **North-west bend:** the bend of the road north-west of Malviya (`w312156566`) is diagonal, so it's left as drawn,
  with faded footpath ends.
- **Diagonal bends** (nine of them, including the north-west bend of `w312156566`) are left as drawn, with the footpath fading out. The straight roads on either side use the same street.
- **Rotunda:** its east stairs end in a closed corner, as in the art.
- **Main Building depth:** the art compresses the building north–south compared with OSM.
- **Stray slot:** a small OSM slot sits on the lawn west of the Main Building.
- **Tiled view:** in Tiled itself the roads still look stair-stepped; only the game smooths them.

## 10. User preferences (hard-won; follow them)
- **Free tools only;** flag any paid step first. The user's own generated images are the art standard. They rejected
  code-drawn buildings as "AI-looking": cut buildings from their images, never redraw them. Small props drawn in the
  palette (bin, bench, rack, barricade) have been accepted. The whole look — palette, camera, stamps versus tiles,
  streets, water, and characters — is `.cursor/skills/campus-art-style/SKILL.md`. Forests stay on
  `.cursor/skills/place-forest/SKILL.md`.
- **Never stitch whole scene images.** Buildings are stamps; the ground is tiles. Never overwrite the user's art.
  Use only the locked palette and nearest-neighbour scaling, with no anti-aliasing.
- **Animate only flags, tall grass, and the Shiv Ganga current.** No clouds, no swaying trees.
- **Accuracy against the satellite and photos matters.** Geometry comes from OSM. References stay local in
  `art/satellite/` and `art/photos/` and are never shipped.
- **For bigger changes the user often asks to do one area first, show it, and stop for approval.** Respect that.
  Always look at your own renders (crops, never the full map in one image) before reporting, and fix what's wrong
  first.
- **Not a Tiled or image-editing expert.** Give click-by-click steps if they must do something. Don't spend effort
  on Tiled-only polish.
- **Answer questions briefly; act when the request is clear.**

## 11. Checking your work
- **Renders** in `data/debug/`:
  - `game_render.png` is the map as the game draws it, the main one to look at. Crop it; don't view it whole.
  - `game_collision.png` shows blocked cells in red.
  - Street work: `beautify_hostels.png`, `beautify_test.png`.
  - Trees: `trees_on_grass.png`, `trees_on_roof.png`.
  - Satellite: `sat_overlay.png`.
- **Headless playtests:** scripts in `/tmp/campus-check/`, using the system Chrome with `--use-angle=swiftshader`.
  `/tmp` may be wiped; recreate with `npm i playwright-core` in a fresh dir.
  - `roll.mjs`: walks to Krishna's and Ram's gates and along Krishna Marg and Gandhi Marg; bikes down Krishna Marg.
  - `smooth.mjs`: camera and player offset at three screen sizes; should be 0 px.
  - `rot.mjs`: Rotunda entrances.
- **In the game:** `window.__game` is exposed in dev. `scene('world')` has `pos`, `player`, `onBike`,
  `toggleBike()` and `canStand(x, y)`.
- **Reachability check:** a flood fill over `game/public/maps/main.meta.json` collision with the game's hitbox
  (10 × 5 px feet). The code is in the WORKLOG entries for 2026-11-17; every hostel gate should be reachable from
  the spawn.

## 12. Legacy (don't build on these)
- **v1:** the OSM-extruded procedural map (deleted).
- **v2 (`tools/v2/`):** the code-drawn map, rejected; it's only used for old wall measurements.
- **v3 (`tools/v3/`):** stitched scene images, rejected. Its `props_extract.py` made the flag and palm cut-outs that
  `tiled_kit.py` still uses.
- **The web "god mode" editor** (`game/editor.html`): superseded by Tiled.
- **`SPEC.md`:** describes an export-package workflow that was never built.
- **`exterior.py`:** superseded by `beautify.py` for every hostel road. Kept because it's harmless and its tiles are
  reused.
- **The last plan file** (`~/.claude/plans/adaptive-finding-quilt.md`): the exterior-strip plan, now done and
  superseded.

## 12b. Story mode (designed, not built)
Research + outline live in `docs/story-mode.md` (*Lite Le: First Sem*). Outdoors-only campaign
anchored on current zones (Clock Tower → Rotunda → bhawans/mess gates → NAB path → SAC/Looters → temple / Shiv
Ganga / C’not). Build only after map polish; see that file for limits and chapter unlocks.

## 13. Suggested next steps
1. When the satellite screenshots arrive: run `sat_register.py`, check `sat_overlay.png`, set VK's real lawn depth
   (`LAWNS` in `blueprint.py`), and add the lanes OSM lacks (planned as `data/phase1_corrections.json`).
2. When `nab.png` arrives: add a loader like `prep_bhawan()` (clean once, size to the OSM footprint, mirror by
   entrance side, gate path). The library picture is already placed (`python3 tools/v4/place_library.py`). `beautify.py` picks up gates and paths automatically. The mess picture is already on all six messes.
3. If the user agrees: fix the roundabout bug, then extend `beautify.py` with a new `AREAS` entry for the Main
   Building side.
4. Commit and push when the user asks (`main` is current; `garden-3m-scale` matches it until a new branch is made).
5. Before starting parallel agents: assign lanes from §0; only one agent may own `phase1.tmj` or `WorldScene.ts`.

## 14. Full campus, and where the pictures actually are (2026-12-02)
Researched, not built. [pilani.space](https://pilani.space/) is a Three.js walk of extruded footprints, not a photo
of every wall. Its About page credits **OpenStreetMap** for shapes and **Esri World Imagery (Vantor, 2024-11-20)**
for ground cover and tree positions. The published `world.json` has 763 buildings (77 named), 517 roads, 31,342
trees, and 104 place notes. Clock Tower origin: 28.3640405 N, 75.5869438 E. Do not copy his cover textures or his
place blurbs into this repo. Esri and Google tiles are a measuring layer only; they are not shipped art.

The map was extended to that campus box on 2026-12-02 (`tools/v4/extend_campus.py`). The old art, garden, hostel
streets and both roundabouts were copied, not regenerated. Buildings without a drawing are still flat placeholders.
Lore to write yourself, from the English Press Club campus guide and the BITSian dictionary
(https://epcbits.com/comprehensive-campus-guide/, https://epcbits.com/the-bitsian-dictionary/), the official
facilities page, and the conference map PDF
https://web.bits-pilani.ac.in/IAGRG33/doc/Campus_map_1.pdf. Facade reference that can be adapted: Wikimedia Commons
category "Birla Institute of Technology and Science" (CC BY-SA; keep attribution). The rest of the pictures have to
be the user's own photos, then pixel stamps, same as the hostels.
