# Saraswati Temple — reference

Local reference only; not shipped with the game.

| file | notes |
|---|---|
| `entrance_art.jpg` | Earlier layout sketch (not used on the map). |
| `entrance_structure.jpg` | Exact entrance structure placed as a stamp. |

The playable stamp is built from `art/pieces/saraswati_entrance.png` (same drawing). Rebuild:

```
python3 tools/v4/temple_entrance.py
python3 tools/v4/tiled_to_game.py tiled/maps/phase1.tmj
```

Placed just north of the temple placeholder; bottom of the stamp meets the temple’s north edge. GOD box `4228, 6876, 569×252` was the approx area — stamp is 569×398 (aspect kept).
