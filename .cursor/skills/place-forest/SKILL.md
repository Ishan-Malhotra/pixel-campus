---
name: place-forest
description: >-
  Place or repair a Pokémon-style forest on the campus map: whole pointed
  crowns from the user's sheet, a closed stump on every front or solo tree,
  no half-rendered trees, and solid woods that stop at roads and buildings.
  Use when the user asks for a forest, a wood, a thick stand, trees on a
  lawn, stumps, tree bases, or a GOD box of trees, or when forest trees look
  cut in half, shadowed on top, open at the bottom, or sitting on a roof or
  a road.
---

# Place a forest

A forest is a wall of one repeated tree. The player cannot walk into the wood. Roads, footpaths, the Shiv Ganga walk and bridges, and a gap around every building stay open. Place a forest only where the user marked a box or where `HANDOFF.md` already lists a stand. Do not invent woods, and do not thin the old roadside tree columns.

Run Python as `python3` from the repo root. Do not use `-I`. Do not run `blueprint.py --force` or `extend_campus.py`. Do not overwrite `art/new/forest_sheet.png`, `art/new/forest_boundary.png`, or `tiled/maps/*.tmj` by hand. `forest.py` writes its own backup.

## The two sprites

Do not recut these. `load_trees()` in `tools/v4/forest.py` is the only cutter. Tops and body are the ones the user accepted.

| Sprite | File | Gid | Size | When |
|---|---|---|---|---|
| Short crown | `tiled/generated/forest/sheet_tree.png` | 547 | 63×63 | Another forest tree is actually planted under it. The front tip covers the open base. |
| Full tree | `tiled/generated/forest/sheet_tree_full.png` | 548 | 63×81 | The front of a column, or a tree on its own. |

The crown is one whole tree from `art/new/forest_sheet.png`: tip at y=87, height 189, width 189, every 3rd pixel, then the tan sky line keyed out. The top half and the bottom half are that same drawing.

The stump is the rounded dark base from `art/new/forest_boundary.png`, the old cut `cut_from(boundary, 588, 348, 0, 256, step=4)`, joined as `short[:54]` plus `base[60:]`. It is the bottom of that tree, not a second mound pasted underneath. The full tree's foot is `grid_y + 18`, so the tip stays on the grid and the stump hangs south.

`build_clump()` is unused. Do not call it.

## The stump rule

`with_stump()` is the only way to choose a sprite. Use it from every placer (`main`, `place_cnot`, `place_marked`, and any new one).

Walk each column from the south to the north. Record the grid point `(x, y)` only after the tree is planted.

- A tree at `(x, y + step)` was planted: use the short crown, foot `y`.
- Nothing was planted there: use the full tree, foot `y + 18`, and only if that whole picture fits.
- The stump does not fit: skip the tree. Do not fall back to the short crown. The tree behind is then the front and is tested the same way.

`step` is 63 across and `int(63 * 0.72)` (45) down. The grid starts at x=63, y=63. "Fits" means every tile of the picture is grass inside the stand, and the picture stays 32 px clear of a building.

A candidate spot is not a planted tree. Checking `(x, y + step) in spots` leaves an open crown wherever the spot underneath was later skipped.

## Where the trees may stand

Grass is ground gid 65–68, and decor is 0 or 207–216 (those are tufts). Decor 227–230 is street. A road stays empty, including the strip between two lawns.

Buildings are drawn upward from the foot when the object has a gid: the picture top is `y - height`. A plain rectangle uses `y` as the top. Keep two tiles of gap around that picture, above the roof as well as beside the walls. A tree whose picture would enter the gap is not placed.

Shiv Ganga: read the centre from the live building named `Shiv Ganga`. Do not hardcode it. Water and the walk stay open; the island stays walkable.

Collision is merged horizontal rows named `forest`, over the wood the sprites cover. Not a box per trunk.

## Add a stand

1. Read `HANDOFF.md` for the stands that already exist. Add the user's GOD box `(x, y, w, h)` to the box list in `place_marked`, or add a placer that calls `with_stump`. Remove trees and buildings the user named inside that box. Leave hedges and lamps (about 16×16).
2. Run `python3 tools/v4/forest.py --marked` for a marked lawn, or `python3 tools/v4/forest.py` when every stand should be rebuilt. A full run also calls `place_cnot` and `place_marked`. Forest firstgid stays 547. A later `blueprint.py --force` wipes the forest; run `forest.py` again after it.
3. Run `python3 tools/v4/tiled_to_game.py tiled/maps/phase1.tmj`. Tell the user to reload http://127.0.0.1:5179/.

## Check before you finish

Crop the south edge from `data/debug/game_render.png`. Do not open the full 9792×12384 image.

- Every column ends in the dark rounded base. A short crown with no forest tree under it is a bug.
- The tip is the clean point from the sheet. No dark cap from the tree above.
- One drawing from tip to base. A light top and a dark bottom is a half render.
- The road, the footpath, and the roof gap are empty.

Count open fronts: a short tree (gid 547) is legal only when another forest tree shares its x and its foot is `y + 45` or `y + 63`.

## Do not do these again

- Cut `forest_boundary.png` from a tip (y=76). That includes the dark underside of the tree above: a shadow on the back row, and a top half that is not the bottom half.
- Graft a resampled base under the crown. That makes a wide mound with a hole, separate from the foliage.
- Use the short crown as a front tree because the stump did not fit.
- Treat a planned grid spot as a tree that was planted.
- Measure a gid building from `y` as the top. The roof is `height` pixels above `y`, and trees end up on it.
- Use Outside E, round street trees, or a stitched scene as the forest. Street trees (`tree`, `bty:hostels`) are not this stand.
- Treat decor 207–216 as blocked ground. That empties the grove.
