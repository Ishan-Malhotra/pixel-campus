# NAB reference pack — draw `art/pieces/nab.png`

Target piece: **one** long thin block, **1 : 6** (~**38 × 245 m**), transparent PNG.
Entrance faces **down** (south) unless you decide otherwise. Both map slots use the same file;
the second block is mirrored. Do **not** paste these photos into the game — redraw in your usual art tool.

## What to draw (look)

- **Roof:** lawn / green terraces (the building is mostly underground). Not a flat grey slab.
- **Skylights:** irregular / rectangular glass cutouts on the lawn roof.
- **Portals:** the only strong above-ground bits — sand/ochre Rajasthani-style arch entry boxes
  along the length (four grand portals total on the complex; this stamp is **one** wing).
- **Palette:** grass greens, sand/ochre walls, light-grey paths/skylight frames, occasional pink flower beds.
- **Shape:** long thin strip. Snake Path and Rotunda are **not** part of this stamp
  (Rotunda already has `rotunda.png`).

Decide the **entrance side** before you export (which long edge the portals sit on). Note it
when you drop the file so the loader can mirror correctly.

## Start here (best draw refs)

| File | Why |
|---|---|
| `crops/user_nab_west_roof_to_tower.png` | One wing’s green roof, rail, cream facade |
| `crops/user_nab_east_roof_to_tower.png` | Mirror wing (same piece, flipped on map) |
| `crops/user_nab_corridor_to_tower.png` | Both wings + snake path toward Clock Tower |
| `crops/user_nab_corridor_to_saraswati.png` | Same corridor toward the temple |
| `crops/commons_2014_nab_region.png` | CC aerial: terraced lawn roof + skylights |
| `crops/commons_sunset_nab_region.png` | CC aerial: green roof strip in context |

Full user aerials (sources of the `user_*` crops) stay in `art/photos/aerial_nab_*` and
`art/photos/aerial_rotunda_*`.

## Folders

| Path | Contents |
|---|---|
| `crops/` | Tight crops for drawing (user aerials + Commons) |
| `_raw/` | Full Wikimedia downloads (attribution below) |
| `_look_only/` | Architect / magazine / landscape-firm photos — **look only**, not free to ship |

## Wikimedia / free (`_raw/`, `crops/commons_*`)

| File | Source | License / credit |
|---|---|---|
| `aerial_2014_rc_club.png` | [Aerial View BITS Pilani, 2014.png](https://commons.wikimedia.org/wiki/File:Aerial_View_BITS_Pilani,_2014.png) | CC BY-SA 4.0 — Alok Pacholi / BITS Pilani RC Club |
| `aerial_2014_cropped.png` | […2014 (cropped).png](https://commons.wikimedia.org/wiki/File:Aerial_View_BITS_Pilani,_2014_(cropped).png) | same |
| `commons_Pilani_Capus.png` | [Pilani Capus.png](https://commons.wikimedia.org/wiki/File:Pilani_Capus.png) | check file page (RC Club aerial series) |
| `clock_tower.jpg` | [Clock Tower, BITS Pilani.jpg](https://commons.wikimedia.org/wiki/File:Clock_Tower,_BITS_Pilani.jpg) | axis context only |
| `commons_Saraswati_temple,_BITS_Pilani.jpg` | Commons | south end of axis |
| `commons_BITS_BudhMarg.jpg` | Commons | campus path feel |
| `commons_BITS-Pilani_campus_aerial_view.jpg` | Commons | small / older aerial |

Do **not** use Hyderabad-campus Commons photos for Pilani NAB.

## Look-only (do not redistribute / do not paste into stamps)

| File | Source | Notes |
|---|---|---|
| `wa_aerial_day_rotunda_to_temple.jpg` | [WorldArchitecture — NAB project](https://worldarchitecture.org/architecture-projects/hnfvz/new-academic-block-pilani-campus---birla-institute-of-technology-science-pilani-project-pages.html) | best overall aerial of both lawn roofs + portals |
| `wa_aerial_night_from_tower.jpg` | same gallery | skylights lit; roof rhythm |
| `wa_snake_path_toward_clocktower.jpg` | same | eye-level ochre facades + green roofs |
| `wa_colonnade_toward_temple.jpg` | same | portal / column language |
| `wa_03.jpg` … `wa_17.jpg` | same gallery | extra angles |
| `gsa_*.jpg` | [Green Space Alliance — BITS Pilani](https://greenspacealliance.com/project/bits-pilani-rajasthan-india/) | landscape / rotunda spine |

Architect brief (text only): [Hafeez Contractor — BITS Pilani](https://www.hafeezcontractor.com/projects/birla-institute-of-technology-and-science-pilani)
— subterranean LEED block, ~65k sq ft green roof, four Rajasthani arch portals, axis Clock Tower ↔ Rotunda ↔ Saraswati Mandir.

## Not used (on purpose)

- Google / Esri satellite tiles — measuring only; never ship as game art.
- Hyderabad campus photos on Commons — wrong campus.

## When `nab.png` is ready

1. Drop `art/pieces/nab.png` (optional `nab_collision.png`).
2. Say which long edge is the entrance / portals.
3. A later pass can add a `prep_nab()`-style loader like the bhawan one — not done yet.
