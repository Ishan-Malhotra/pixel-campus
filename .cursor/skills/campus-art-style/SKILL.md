---
name: campus-art-style
description: >-
  Match the BITS Pilani campus pixel-art style: Pokémon Emerald / GBA
  overworld, 16 px tiles, cream and terracotta buildings, a locked
  128-colour palette, stamps cut from the user's pictures, and ground as
  tiles. Use when making, prompting, cutting, placing, or recolouring
  campus art, stamps, tiles, props, buildings, streets, water, statues,
  or character sprites, or when the user asks for the art style, the
  look, a palette, or a new building picture.
---

# Campus art style

The campus is one Pokémon Emerald / GBA overworld. Crisp pixels, a 1 px dark outline, flat colour steps (lit, mid, shade). No blur, no gradients, no anti-aliasing, no dither. The user generates building pictures. The agent cuts, snaps, and places them. Do not draw a building in code, and do not stitch a scene.

Style masters, in this order: `art/reference_main.png`, then `art/reference_fd2.png`. `art/reference_street.png` is the street-tree and footpath look only. Attach both masters when asking for a new picture. The prompt to paste is in [reference.md](reference.md).

Run Python as `python3` from the repo root. Do not use `-I`.

## Scale and camera

One tile is 16 px and 3 m. The map is at the art's own scale.

The view is top-down with a thin south face. Roofs are the large top plane. The south wall is a short strip of arches, windows, or a gate. East and west walls are mostly the roof edge. Light comes from the north: a lighter band on the upper edge, a darker lip on the south. One light only.

Source art faces **south**. A door on a side wall is drawn on the **left**; the stamp is mirrored where that gate faces east. Do not redraw the other facing.

A student is the 32×32 sheet from `tools/draw_player.py` (feet at 16, 30), not a tiny figure painted into a building. A two-storey wall in the masters is about 48 px of facade.

## Two kinds of picture

| Kind | What it is | Rule |
|---|---|---|
| Stamp | A building, roof, statue, or entrance cut from the user's PNG | One object, placed on its OSM footprint. Clean **once**. If the cleaned file exists, leave it; the user may have edited it. |
| Tile | Grass, road, path, hedge, paver, kerb | Wang tiles and `beautify.py`. The ground is never a painting. |
| Cut prop | Lamp, bush, flower, flag, palm, street tree | Cut from the masters or `art/new/trees_sheet.png`. Do not redraw. |
| Small prop | Bin, bench, bike rack, barricade | May be drawn in code, inside the locked palette. |
| Forest | The pointed sheet tree | Follow `.cursor/skills/place-forest/SKILL.md`. Do not restyle it into a street tree. |

Buildings are stamps. The ground is tiles. A whole scene image is not a map.

## Palette

The locked palette is the 128-colour median cut of `art/reference_main.png`: `tiled_kit.PAL_IMG` in `tools/v4/tiled_kit.py`. Snap with no dither:

```python
img.quantize(palette=tiled_kit.PAL_IMG, dither=Image.Dither.NONE)
```

Scale with `Image.NEAREST` only. After a snap, every opaque pixel must be in that palette. A stamp script that finds a colour outside it should stop.

Three exceptions, already on the map. Do not add a fourth.

- **Shiv Ganga current.** The sheets in `art/pieces/water/` keep their own blues, put back after the snap: (57, 82, 164), (65, 90, 189), (82, 106, 213), (106, 131, 213), (139, 164, 222). The palette would turn them grey. Do not recolour the canal to green.
- **Gymkhana.** The palette has no court blue. Basketball is slate (145, 151, 164). Tennis is teal (69, 155, 123). Lines are (246, 240, 219). Use the constants in `gymkhana.py`.
- **Characters.** `draw_player.py` uses its own ramps. A new student changes colours and the haircut only. The outline stays (40, 32, 56). The red shirt sheet is pixel-identical to the original. Do not invent a second body.

Hedge, path, and lawn constants live in `tiled_kit.py` (`HEDGE_LIT`, `HEDGE_SHADE`, `PATH_RIM`, `GARDEN`). Reuse them. Do not pick a new green.

## Buildings

Cream or sand walls. Salmon / terracotta bands and parapets. Flat beige roofs. Dark window recesses. A colonnade of arches on the south face. A 1 px near-black or dark-brown outline on every edge. Courtyards are lawn, sometimes with a few trees. Corner pavilions on the Main Building have a small dome (chhatri). The clock tower has a grey pyramidal roof and a clock on the south face.

That is the look of `tiled/stamps/main_building.png`, `art/pieces/bhawan.png`, and `art/pieces/rotunda.png`. A new hostel, mess, library, or temple stamp matches those three, not a new style.

**Colony houses** (`art/pieces/houses/`) are a separate, smaller look: a front elevation, grass keyed off the border, scaled evenly into 120×96. They fill unnamed lots outside the drawn campus. Do not use them for a named campus building, and do not redraw a hostel as a front elevation.

**Statues** stay the user's drawing at its own pixel size (G.D. Birla) or at 1:1 on the roundabout island (Gandhi, Patel), bronze on one ramp. Do not resample them onto a new grid.

## Streets, lawns, water

A straight road, from the asphalt outward: asphalt with specks, cracks, and a dashed centre line; a striped black-and-white kerb facing the road; two tiles of herringbone pavers; a two-tone hedge (sunlit top, shaded bottom, a near-black line on the top edge); shrubs; street trees 3–5 tiles apart. The street tree is the white-banded trunk from `art/new/trees_sheet.png`, crown at most 3 tiles, never more than 1 tile over the road. Palm and the grass tuft on that sheet stay unused until the user says otherwise.

The front garden (drive, median hedges, terrace, flags, palms) is the hand-laid garden in `blueprint.py`, measured from the stamps. Do not replace it with the hostel street.

Shadows are ellipses, darkened, then snapped. Street-tree shadows are 25%, with 12% dappled patches. Do not paint a second shadow style.

Water is the four current sheets, eight frames, clockwise, 4 fps, and only while the canal is on the walking camera. Flags and tall grass (terrain tiles 68–69) are the other motion. Do not animate clouds, trees, water anywhere else, or a building.

## Adding a picture

1. Read `art/pieces/README.md` for the file name, the aspect, and which slots it fills.
2. Give the user the prompt in [reference.md](reference.md), with both masters attached. They export a PNG. One building, centred, on plain flat grass, nothing touching the edges. No people, no text, no watermark, no UI. Remove the small diamond sparkle if the tool left one.
3. Save their file under `art/pieces/` (or `art/new/` for a sheet). Never overwrite a file already there. Never overwrite `art/reference_*.png`, `art/stamps/*`, or `art/photos/*`.
4. Clean once: key the grass from the border, snap to the palette, nearest-neighbour to the OSM footprint, keep the aspect. Write the stamp beside the other generated stamps. A collision mask is optional; without it the outline blocks except the entrance steps.
5. Place that one area. Back up `tiled/maps/phase1.tmj` first. Do not run `blueprint.py --force` or `extend_campus.py` unless the user asked and the streets will be rebuilt in the same session.
6. Run `python3 tools/v4/tiled_to_game.py tiled/maps/phase1.tmj`.

For a bigger area, do one place, show a crop, and stop for approval.

## Check

Crop `data/debug/game_render.png`. Do not open the full map.

- Hard pixels. A fuzzy edge or a new colour is a failed snap or a filtered scale.
- The south face matches the masters: cream, terracotta band, dark openings, 1 px outline.
- The stamp sits on its footprint and does not cover the road, the hedge, or a neighbour.
- A side-entrance building was mirrored, not redrawn.
- Nothing new is moving except flags, tall grass, and the canal.

## Do not

- Draw a building, a roof, or a facade in code. That look was rejected.
- Paint a whole scene and cut the map out of it.
- Upscale, blur, dither, or anti-alias.
- Invent a palette, a blue, or a gradient.
- Put people, labels, or signs with readable text into a stamp.
- Mix the forest tree, the street tree, and the colony house into one drawing.
- Use an RPG Maker sheet, a pilani.space texture, or a satellite photo as shipped art. Satellite and Street View are for measuring only.
- Regenerate a cleaned piece that already exists.
