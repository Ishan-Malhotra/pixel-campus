"""Cut the user's VK Bhagirath mess and place it on that one footprint.

  python3 tools/v4/place_vkb_mess.py

Art: art/pieces/vkb_mess.png (saved once from the picture they sent; never overwritten).
Border grass is keyed off. The corner sparkle is not part of the building, so it drops.
The painted drop shadow on the south and east is a green fringe and is removed; the
dark outline of the wall stays. Nearest-neighbour from the original picture onto a
226×210 block, the God box at 5933, 4605 (tiles 370, 287, 15×14). The south
arcade stays on the south edge of the VKB lot. When the stamp is wider than
that lot it is centred in the grass between the west shed and RP mess. The
whole building blocks. The same block, south arcade still south, also sits on
KG mess and Shankar Vyas mess. A left-right mirror sits on RP mess,
Ram-Budh mess, and Malviya mess. Ram-Budh is shifted east of the west
footpath so the wall is on the grass. Malviya's lot is only 80 px tall and
lies on Malviya-B, so that copy sits just south of the hostel, short of the SAC.

Does not rerun blueprint. A later blueprint.py --force wipes the stamp; run
this again after.
"""
import json, os, shutil, sys
from collections import deque
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiled_kit

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

SRC = 'art/pieces/vkb_mess.png'
INCOMING = (
    '/Users/ishanmalhotra/.cursor/projects/Users-ishanmalhotra-Documents-campus/assets/'
    'image-86ea85a3-069c-4e4e-a386-415905eecd26.png'
)
STAMP = 'tiled/stamps/vkb_mess.png'
COLL = 'tiled/stamps/vkb_mess_collision.png'
TILESET = 'tiled/tilesets/vkb_mess.tsj'
MAP = 'tiled/maps/phase1.tmj'
T = 16
# OSM way w360851307, between Vishwakarma (north) and Bhagirath (south).
SLOT = (5696, 4624, 208, 192)
# God box the user measured: GOD 5933,4605 226×210 (tiles 370,287 15×14).
TARGET = (226, 210)
# Grass between the west shed (w360851304) and RP mess. The 1.5× stamp is
# a few pixels wider than this gap.
WEST_SHED_RIGHT = 5632
RP_MESS_LEFT = 5936
EDGE = 16
PAL = np.array(tiled_kit.PAL_IMG.getpalette()[:384], np.int32).reshape(-1, 3)
FLIP_H = 0x80000000
# Same picture, south arcade still south. Mirror puts the wing on the east.
COPIES = (
    ('KG mess', 'kg-mess', False),
    ('Shankar Vyas Mess', 'sv-mess', False),
    ('RP mess', 'rp-mess', True),
    ('Ram-Budh mess', 'ram-budh-mess', True),
    ('Malviya Mess', 'malviya-mess', True),
)
# Malviya's lot is only 80 px tall and lies on the south wall of Malviya-B.
# The stamp sits just south of that hostel and stops short of the SAC.
# Ram-Budh's wall is 8 px east of the two-tile footpath (x=3752), so the
# sidewalk stays full width and the wall is not on the pavers.
OVERRIDES = {
    'Malviya Mess': (2988, 4632),
    'Ram-Budh mess': (3752, 4622),
}


def flood_from(mask, seeds):
    h, w = mask.shape
    out = np.zeros((h, w), bool)
    q = deque()
    for y, x in seeds:
        if 0 <= y < h and 0 <= x < w and mask[y, x] and not out[y, x]:
            out[y, x] = True
            q.append((y, x))
    while q:
        y, x = q.popleft()
        for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not out[yy, xx]:
                out[yy, xx] = True
                q.append((yy, xx))
    return out


def grow(mask, seed):
    h, w = mask.shape
    cur = np.zeros((h, w), bool)
    y, x = seed
    if not mask[y, x]:
        return cur
    cur[y, x] = True
    while True:
        nxt = cur.copy()
        nxt[1:] |= cur[:-1]
        nxt[:-1] |= cur[1:]
        nxt[:, 1:] |= cur[:, :-1]
        nxt[:, :-1] |= cur[:, 1:]
        nxt &= mask
        if nxt.sum() == cur.sum():
            return nxt
        cur = nxt


def key_building(rgb):
    """Border grass off, then only the building (the sparkle in the corner drops)."""
    h, w = rgb.shape[:2]
    r, g, b = (rgb[:, :, i].astype(int) for i in range(3))
    grass = (g > r + 18) & (g > b + 18) & (g > 95)
    edge = []
    for y in range(h):
        edge.append((y, 0))
        edge.append((y, w - 1))
    for x in range(w):
        edge.append((0, x))
        edge.append((h - 1, x))
    bg = flood_from(grass, edge)
    keep = ~bg
    cy, cx = h // 2, w // 2
    if not keep[cy, cx]:
        found = None
        for rad in range(1, 80):
            for y, x in ((cy - rad, cx), (cy + rad, cx), (cy, cx - rad), (cy, cx + rad)):
                if 0 <= y < h and 0 <= x < w and keep[y, x]:
                    found = (y, x)
                    break
            if found:
                break
        if not found:
            raise SystemExit('no building pixel near the centre of the picture')
        cy, cx = found
    keep = grow(keep, (cy, cx))
    alpha = np.where(keep, 255, 0).astype(np.uint8)
    trans = alpha == 0
    # the picture's drop shadow is a green fringe on the south and east.
    # the wall's own outline is brown (red above green) and stays.
    for _ in range(3):
        touch = np.zeros_like(trans)
        touch[1:] |= trans[:-1]
        touch[:-1] |= trans[1:]
        touch[:, 1:] |= trans[:, :-1]
        touch[:, :-1] |= trans[:, 1:]
        fringe = (~trans) & touch & (g > r) & (g >= b)
        n = int(fringe.sum())
        print(f'shadow fringe removed {n}')
        if n > 8000:
            raise SystemExit('fringe cleanup ate the building')
        if n == 0:
            break
        trans[fringe] = True
        alpha[fringe] = 0
    ys, xs = np.nonzero(alpha > 0)
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)
    cut = np.dstack([rgb[y0:y1, x0:x1], alpha[y0:y1, x0:x1]])
    return cut


def build_stamp():
    raw = np.array(Image.open(SRC).convert('RGB'))
    cut = key_building(raw)
    sh, sw = cut.shape[:2]
    print(f'keyed building {sw}x{sh}')
    nw, nh = TARGET
    im = Image.fromarray(cut).resize((nw, nh), Image.NEAREST)
    arr = np.array(im)
    op = arr[:, :, 3] >= 128
    pre = arr[:, :, :3]
    snapped_rgb = np.array(
        Image.fromarray(pre).quantize(palette=tiled_kit.PAL_IMG, dither=Image.Dither.NONE).convert('RGB')
    )
    snapped = np.dstack([snapped_rgb, np.where(op, 255, 0).astype(np.uint8)])

    allowed = {tuple(int(v) for v in c) for c in PAL}
    cols = {tuple(int(v) for v in c) for c in snapped[:, :, :3][snapped[:, :, 3] > 0]}
    off = cols - allowed
    if off:
        raise SystemExit(f'stamp has {len(off)} colours outside the palette: {list(off)[:6]}')

    solid = op
    coll = np.zeros_like(snapped)
    coll[:, :, :3][solid] = (255, 255, 255)
    coll[:, :, 3] = np.where(solid, 255, 0)

    os.makedirs('tiled/stamps', exist_ok=True)
    os.makedirs('data/debug', exist_ok=True)
    Image.fromarray(snapped).save(STAMP)
    Image.fromarray(coll).save(COLL)
    Image.fromarray(snapped).resize((nw * 4, nh * 4), Image.NEAREST).save('data/debug/vkb_mess_stamp_4x.png')
    return snapped


def place(snapped):
    nh, nw = snapped.shape[:2]
    # South arcade stays on the south edge of the lot. A stamp that fits the
    # lot is centred on it. A wider one sits in the grass between the west shed and RP mess.
    oy = SLOT[1] + SLOT[3] - nh
    if nw <= SLOT[2]:
        ox = SLOT[0] + (SLOT[2] - nw) // 2
    else:
        ox = WEST_SHED_RIGHT + ((RP_MESS_LEFT - WEST_SHED_RIGHT) - nw) // 2
    print(f'stamp {nw}x{nh} at ({ox}, {oy}) south-east ({ox + nw}, {oy + nh})')
    if oy + nh > 4928:
        raise SystemExit('stamp reaches Bhagirath')
    if oy < 4512:
        raise SystemExit('stamp reaches Vishwakarma')

    backup = 'tiled/maps/phase1.backup-1626-malviya-mess.tmj'
    if not os.path.exists(backup):
        shutil.copy2(MAP, backup)
        print('backup', backup)

    mtime = os.path.getmtime(MAP)
    M = json.load(open(MAP))
    if (M['width'], M['height']) != (612, 796):
        raise SystemExit(f"map is {M['width']}x{M['height']}, expected 612x796")
    layers = {l['name'].split(' ')[0]: l for l in M['layers']}

    end = 1
    for ref in M['tilesets']:
        ts = json.load(open(os.path.join('tiled', ref['source'].replace('../', ''))))
        end = max(end, ref['firstgid'] + ts.get('tilecount', 1))
    first = end
    json.dump({
        'type': 'tileset', 'version': '1.10', 'tiledversion': '1.10.2',
        'name': 'vkb_mess', 'tilewidth': nw, 'tileheight': nh,
        'tilecount': 1, 'columns': 0, 'margin': 0, 'spacing': 0,
        'objectalignment': 'topleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': [{
            'id': 0, 'type': 'stamp',
            'image': '../stamps/vkb_mess.png',
            'imagewidth': nw, 'imageheight': nh,
            'properties': [
                {'name': 'name', 'type': 'string', 'value': 'VKB mess'},
                {'name': 'collision', 'type': 'string', 'value': '../stamps/vkb_mess_collision.png'},
            ],
        }],
    }, open(TILESET, 'w'), indent=1)
    M['tilesets'] = [r for r in M['tilesets'] if not r['source'].endswith('vkb_mess.tsj')]
    M['tilesets'].append({'firstgid': first, 'source': '../tilesets/vkb_mess.tsj'})

    copy_names = {stamp for _, stamp, _ in COPIES}
    slot_names = {slot for slot, _, _ in COPIES}
    buildings = [
        o for o in layers['buildings']['objects']
        if not (o.get('name') == 'VKB mess' and o.get('type') == 'slot')
        and o.get('name') != 'vkb-mess'
        and o.get('name') not in copy_names
        and not (o.get('name') in slot_names and o.get('type') == 'slot')
    ]
    # Read the lots before the slots are dropped, then sit each copy on its lot.
    lots = {}
    stamp_at = {}
    for o in layers['buildings']['objects']:
        if o.get('name') in slot_names and o.get('type') == 'slot':
            lots[o['name']] = (int(o['x']), int(o['y']), int(o['width']), int(o['height']))
        if o.get('name') in copy_names and o.get('gid'):
            h = int(o['height'])
            stamp_at[o['name']] = (int(o['x']), int(o['y']) - h)
    missing = [
        slot for slot, stamp, _ in COPIES
        if slot not in OVERRIDES and slot not in lots and stamp not in stamp_at
    ]
    if missing:
        raise SystemExit(f'mess lots missing: {missing}')

    def on_lot(slot_box):
        sx, sy, sw, sh = slot_box
        oy_ = sy + sh - nh
        ox_ = sx + (sw - nw) // 2
        return ox_, oy_

    placed = [('vkb-mess', ox, oy, False)]
    oid = M['nextobjectid']
    buildings.append({
        'id': oid, 'name': 'vkb-mess', 'type': 'stamp',
        'gid': first, 'x': ox, 'y': oy + nh, 'width': nw, 'height': nh,
        'rotation': 0, 'visible': True,
        'properties': [{'name': 'source', 'type': 'string', 'value': 'place_vkb_mess.py'}],
    })
    oid += 1
    for slot, stamp, mirror in COPIES:
        if slot in OVERRIDES:
            cx, cy = OVERRIDES[slot]
        elif slot in lots:
            cx, cy = on_lot(lots[slot])
        else:
            cx, cy = stamp_at[stamp]
        buildings.append({
            'id': oid, 'name': stamp, 'type': 'stamp',
            'gid': (first | FLIP_H) if mirror else first,
            'x': cx, 'y': cy + nh, 'width': nw, 'height': nh,
            'rotation': 0, 'visible': True,
            'properties': [
                {'name': 'source', 'type': 'string', 'value': 'place_vkb_mess.py'},
                {'name': 'mirror', 'type': 'bool', 'value': mirror},
            ],
        })
        oid += 1
        placed.append((stamp, cx, cy, mirror))
        print(f'{stamp} {nw}x{nh} at ({cx}, {cy}){" mirrored" if mirror else ""}')
    layers['buildings']['objects'] = buildings

    def on_building(px, py):
        for _, bx, by, mirror in placed:
            ix, iy = int(px) - bx, int(py) - by
            if not (EDGE <= ix < nw - EDGE and EDGE <= iy < nh - EDGE):
                continue
            sx_ = (nw - 1 - ix) if mirror else ix
            if snapped[iy, sx_, 3] > 0:
                return True
        return False

    removed = []
    keep = []
    for o in layers['props']['objects']:
        foot_x = o['x'] + (o.get('width') or 0) / 2
        foot_y = o['y']
        if on_building(foot_x, foot_y):
            removed.append((o.get('id'), o.get('name'), round(foot_x), round(foot_y)))
            continue
        keep.append(o)
    layers['props']['objects'] = keep

    shadows = []
    dropped_sh = 0
    for o in layers['shadows']['objects']:
        cx = o['x'] + o.get('width', 0) / 2
        cy = o['y'] + o.get('height', 0) / 2
        if on_building(cx, cy):
            dropped_sh += 1
            continue
        shadows.append(o)
    layers['shadows']['objects'] = shadows

    zones = {slot: (bx, by) for (slot, stamp, _), (_, bx, by, _) in zip(COPIES, placed[1:])}
    zones['VKB mess'] = (ox, oy)
    for o in layers['events']['objects']:
        hit = zones.get(o.get('name'))
        if hit and o.get('type') == 'zone':
            zx, zy = hit
            o['x'] = zx - T
            o['y'] = zy - T
            o['width'] = nw + 2 * T
            o['height'] = nh + 2 * T

    slots = json.load(open('data/phase1_slots.json'))
    origin = {'VKB mess': (ox, oy, False)}
    for slot, stamp, mirror in COPIES:
        origin[slot] = (placed[[p[0] for p in placed].index(stamp)][1],
                        placed[[p[0] for p in placed].index(stamp)][2], mirror)
    for s in slots:
        hit = origin.get(s.get('name'))
        if not hit:
            continue
        sx_, sy_, mirror = hit
        s['x'], s['y'] = sx_ // T, sy_ // T
        s['w'], s['h'] = (nw + T - 1) // T, (nh + T - 1) // T
        s['type'] = 'stamp:vkb_mess_m' if mirror else 'stamp:vkb_mess'
    json.dump(slots, open('data/phase1_slots.json', 'w'))

    if os.path.getmtime(MAP) != mtime:
        raise SystemExit('the map changed while this stamp was being placed; re-run')
    M['nextobjectid'] = oid
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print(f'removed {len(removed)} props', removed[:8], 'shadows', dropped_sh, 'gid', first)
    return ox, oy, nw, nh


def main():
    if not os.path.exists(SRC):
        if not os.path.exists(INCOMING):
            raise SystemExit(f'missing {SRC} and {INCOMING}')
        Image.open(INCOMING).convert('RGB').save(SRC)
        print('saved', SRC)
    snapped = build_stamp()
    place(snapped)


if __name__ == '__main__':
    main()
