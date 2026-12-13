# Art reference

Read this when writing a prompt, checking a colour, or deciding which file a picture comes from. The rules are in `SKILL.md`.

## Prompt

Attach `art/reference_main.png` and `art/reference_fd2.png`. Ask for one PNG, original resolution, no upscale and no filter. Fill the brackets. Entrance faces down unless the door is on a side wall, in which case it faces left.

> Top-down pixel art of a single [building] in the exact same art style, palette, outline weight, 16 px tile scale and 3/4 top-down view as the attached images — classic Pokémon Emerald / GBA overworld. [Shape and storeys]. Cream walls with salmon/terracotta trim bands, flat beige roof with a parapet, rows of small dark windows. Entrance on the bottom side: [gate or steps], no text on any board. Plain flat grass around the building, nothing touching the edges. No people, no text, no watermark, no UI. Crisp pixel art, no blur, no gradients, no anti-aliasing.

Aspect matters more than pixel size. The script fits the footprint. Shapes already used:

| Piece | Aspect | Fills |
|---|---|---|
| Bhawan | about 2 wide : 3 tall | hostels, mirrored when the gate faces east |
| Mess | about square | the messes |
| NAB block | about 1 wide : 3 tall | both wings, the second mirrored |
| Colony house | front elevation, not this prompt | unnamed lots only, 120×96 |

A unique place (library, temple, SAC) uses the same prompt with that building's real shape. Prefer extending an existing master over a new canvas when the new picture has to meet one.

## Colours already chosen

Snap everything else to `tiled_kit.PAL_IMG`. These are the named constants. Do not replace them.

| Use | RGB | Where |
|---|---|---|
| Hedge, lit / lit high / lit dark | (122, 212, 64) / (150, 228, 96) / (98, 190, 56) | `tiled_kit.py` |
| Hedge, shade / shade high | (26, 108, 9) / (40, 133, 4) | `tiled_kit.py` |
| Hedge outline, top / dark | (40, 128, 10) / (18, 58, 14) | `tiled_kit.py` |
| Path rim | (184, 148, 104) | `tiled_kit.py` |
| Garden outline | (44, 116, 80) | `tiled_kit.py` |
| Character outline | (40, 32, 56) | `draw_player.py` |
| Canal blues | (57, 82, 164), (65, 90, 189), (82, 106, 213), (106, 131, 213), (139, 164, 222) | `tiled_to_game.py`, after the snap |
| Basketball / tennis | (145, 151, 164) / (69, 155, 123) | `gymkhana.py` |
| Court line | (246, 240, 219) | `gymkhana.py` |
| Track / sand | (183, 154, 117) / (228, 211, 123) | `gymkhana.py` |

## Where each picture lives

| Look | Source | Do not overwrite |
|---|---|---|
| Main Building, clock tower, front garden | `art/reference_main.png`, stamp `tiled/stamps/main_building.png` | yes |
| FD2 wing | `art/reference_fd2.png` | yes |
| Hostel | `art/pieces/bhawan.png` | yes |
| Rotunda | `art/pieces/rotunda.png` | yes |
| NAB west roof, and its mirror | `art/pieces/nab_west_roof.png` | yes |
| Temple entrance | `art/pieces/saraswati_entrance.png` | yes |
| Street trees | `art/new/trees_sheet.png` | yes |
| Forest | `art/new/forest_sheet.png`, `art/new/forest_boundary.png` | yes |
| Colony facades | `art/pieces/houses/` | yes |
| Canal frames | `art/pieces/water/current_{north,south,east,west}.png` | yes |
| Gandhi, Patel, G.D. Birla | `art/new/` | yes |
| Lamps, bushes, flowers, flags | cut from the masters by `tiled_kit.py` | the masters |

`art/photos/` and `art/satellite/` are for checking the real campus. They are not art.
