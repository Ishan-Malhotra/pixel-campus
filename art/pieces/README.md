# Pieces checklist: drop finished structures here

**Format:** transparent PNG, exported at **1x** from Figma, one structure per file, with the entrance facing
**down** (south) unless noted. Every piece is scaled to its real footprint automatically. Only the **shape**
(width : height) has to be right; any resolution works.

**Naming:** the file name decides where a piece goes. A type name fills **every** building of that type;
a building's own name fills just that one.

## Phase 1 (current map): Main Building, Rotunda, NAB/Snake Path, the bhawans around it
| File | Fills | Count | Shape (w : h) | Real size |
|---|---|---|---|---|
| `clock tower body.png` + `fd.png` | Main Building (FD3 + tower + FD2) | 1 | done ✅ | 314 × 100 m |
| `rotunda.png` (+ `rotunda_collision.png`) | Rotunda with amphitheatre and stair path | 1 | done ✅ (cleaned from `_raw/rotunda_raw.png`, used at 0.70×) | plaza ~61 m |
| `bhawan.png` (+ `bhawan_collision.png`) | gate west: VK, Bhagirath, Krishna, Gandhi, Shankar, Vyas · mirrored (gate east): Ram, Budh, Malviya, Rana Pratap, Ashok | 8 in Phase 1 | done ✅ (cleaned from `_raw/bhawan_raw.png`, drawn 21 × 32 tiles) | 63 × 96 m |
| `vkb_mess.png` | VK Bhagirath mess only | 1 | done ✅ | 39 × 36 m (13 × 12 tiles) |
| `mess.png` | Ram-Budh, KG (later Shankar-Vyas, RP). VKB already has its own picture | 2 now, 4 later | **1 : 1** | ~40 × 38 m |
| `nab.png` | both NAB blocks (mirrored for the second) | 2 | **1 : 6** (long, thin) | ~38 × 245 m |
| `fd1.png` | FD 1 | 1 | done ✅ | ~115 × 105 m |
| `sac.png` *(optional)* | Student Activity Centre | 1 | ~5 : 9 | ~75 × 135 m |

The building east of Ram-Budh mess is `warden.png`, placed, with no name on the map. Other smaller buildings (the other wardens' residences, sheds) use a plain placeholder block for now. Add `small_house.png` later
if you want them drawn.

## Later phases
West side (Malviya, Birla Museum), east (Library + LTC, Workshop, Gymkhana, pool), south (Shiv Ganga, Saraswati
Temple, Meera Bhawan, Med-C, C'not), main gate. Same rules: name the file after the building, or after its type
if it repeats. The Shiv Ganga inner circle is the garden picture. The shrub spots are a mix of round shrubs and South Park flowers. `shivganga_building.png` sits on the court, inside GOD (4455, 8409) 127×177.

## If pieces combine into one building
Export each piece separately and add a screenshot of how they fit (like `_figma_layout.png`). Claude matches the
positions and saves them as a layout file, like `main_building_layout.json`.

## Optional: collision
`<file name>_collision.png`, the same size as the piece. Paint where the player must NOT walk; leave everything else
transparent. Without it, the whole building outline blocks except the entrance steps.
