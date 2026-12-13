"""Place the Shiv Ganga building in the box the user drew, on the garden.

  python3 tools/v4/place_shivganga_building.py

Art: art/pieces/shivganga_building.png (saved once; never overwritten).
The box is GOD (4455, 8409) 127×177, tiles (278, 525) 9×12. The picture is
almost square, so it is fitted inside that box with its shape kept, and
centred in the box. It does not cover the garden circle or the canal.

Border grass is keyed off. The picture has tens of thousands of colours;
snapping it to the campus palette speckles the teal roofs, so this stamp
keeps a small set of its own flat colours.

The courtyard is walkable. A door in the south wall, wide enough for the
player, runs up into the courtyard. Roofs, walls, and the tree block.
The garden stamp stays visible underneath. A canal object is never dropped.
Does not rerun blueprint.
"""
import json, os, shutil, sys
from collections import deque
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiled_kit

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

SRC = 'art/pieces/shivganga_building.png'
INCOMING = (
    '/Users/ishanmalhotra/.cursor/projects/Users-ishanmalhotra-Documents-campus/assets/'
    'image-151891a5-dfcf-42c3-a250-51eb041bac7d.png'
)
STAMP = 'tiled/stamps/shivganga_building.png'
COLL = 'tiled/stamps/shivganga_building_collision.png'
TILESET = 'tiled/tilesets/shivganga_building.tsj'
MAP = 'tiled/maps/phase1.tmj'
T = 16
CANAL = (4536.0, 8496.0)
R_IN = 278
BOX = (4455, 8409, 127, 177)   # the rectangle they drew
DOOR = 14                      # wider than the player's hitbox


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
    if not (0 <= y < h and 0 <= x < w and mask[y, x]):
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
    """Border grass off. The courtyard stays; the sparkle on the grass drops."""
    h, w = rgb.shape[:2]
    r, g, b = (rgb[:, :, i].astype(int) for i in range(3))
    grass = (g > r + 18) & (g > b + 18) & (g > 95)
    edge = [(y, 0) for y in range(h)] + [(y, w - 1) for y in range(h)]
    edge += [(0, x) for x in range(w)] + [(h - 1, x) for x in range(w)]
    bg = flood_from(grass, edge)
    keep = grow(~bg, (h // 2, w // 2))
    if keep.sum() < 10000:
        raise SystemExit('the building did not key out of the grass')
    trans = ~keep
    for _ in range(2):
        touch = np.zeros_like(trans)
        touch[1:] |= trans[:-1]
        touch[:-1] |= trans[1:]
        touch[:, 1:] |= trans[:, :-1]
        touch[:, :-1] |= trans[:, 1:]
        fringe = (~trans) & touch & (g > r) & (g > b) & (g > 80)
        print('halo', int(fringe.sum()))
        if fringe.sum() > 8000:
            raise SystemExit('halo cleanup ate the building')
        trans[fringe] = True
    ys, xs = np.nonzero(~trans)
    y0, x0, y1, x1 = int(ys.min()), int(xs.min()), int(ys.max() + 1), int(xs.max() + 1)
    alpha = np.where(~trans[y0:y1, x0:x1], 255, 0).astype(np.uint8)
    return np.dstack([rgb[y0:y1, x0:x1], alpha])


def few_colours(pre, mask, n, keep_fn):
    pts = pre[mask]
    if len(pts) < 30:
        return np.zeros((0, 3), np.int32)
    step = max(1, len(pts) // 3000)
    sample = np.ascontiguousarray(pts[::step])
    im = Image.fromarray(sample.reshape(1, -1, 3))
    q = im.quantize(colors=n, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = np.array(q.getpalette()[: n * 3], np.int32).reshape(-1, 3)
    kept = [c for c in pal if keep_fn(c)]
    if not kept:
        return np.zeros((0, 3), np.int32)
    return np.stack(kept, 0)


def spread_opaque(rgba):
    rgb = rgba[:, :, :3].copy()
    a = rgba[:, :, 3] >= 128
    for _ in range(12):
        hole = ~a
        if not hole.any():
            break
        for sy, sx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            src_a = np.roll(np.roll(a, sy, 0), sx, 1)
            src_rgb = np.roll(np.roll(rgb, sy, 0), sx, 1)
            if sy == -1:
                src_a[-1] = False
            if sy == 1:
                src_a[0] = False
            if sx == -1:
                src_a[:, -1] = False
            if sx == 1:
                src_a[:, 0] = False
            take = hole & src_a
            rgb[take] = src_rgb[take]
            a[take] = True
            hole = ~a
    return rgb, rgba[:, :, 3] >= 128


def flatten(pre, mask, min_dist=22, cap=24):
    tmp = pre.copy()
    tmp[~mask] = np.median(pre[mask], axis=0).astype(np.uint8)
    q = np.array(
        Image.fromarray(tmp).quantize(colors=32, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert('RGB')
    )
    cols, cnt = np.unique(q[mask].reshape(-1, 3), axis=0, return_counts=True)
    kept = []
    for i in np.argsort(-cnt):
        c = cols[i].astype(np.int32)
        if any(int(np.abs(c - k).sum()) < min_dist for k in kept):
            continue
        kept.append(c)
        if len(kept) >= cap:
            break
    pal = np.stack(kept, 0)
    pix = q[mask].astype(np.int32)
    d = ((pix[:, None, :] - pal[None, :, :]) ** 2).sum(2)
    out = pre.copy()
    out[mask] = pal[d.argmin(1)].astype(np.uint8)
    return out


def build_stamp():
    raw = np.array(Image.open(SRC).convert('RGB'))
    cut = key_building(raw)
    rgb, _filled = spread_opaque(cut)
    sh, sw = cut.shape[:2]
    opaque = cut[:, :, 3] >= 128
    # fit inside the box. The picture is square and the box is taller, so the
    # width is the limit and the stamp sits in the middle of the height.
    scale = min(BOX[2] / sw, BOX[3] / sh)
    nw = max(1, int(round(sw * scale)))
    nh = max(1, int(round(sh * scale)))
    pre = np.array(Image.fromarray(rgb).resize((nw, nh), Image.BOX))
    op = np.array(Image.fromarray((opaque.astype(np.uint8) * 255)).resize((nw, nh), Image.BOX)) >= 128
    pr, pg, pb = (pre[:, :, i].astype(int) for i in range(3))
    # the tree is a few saturated greens. Flattening would turn them teal.
    tree0 = op & (pg > pr + 25) & (pg > pb + 30) & (pg > 90) & (pg < 190)
    tree_green = np.median(pre[tree0], axis=0).astype(np.uint8) if tree0.sum() > 8 else None
    snapped = flatten(pre, op)
    if tree_green is not None:
        snapped[tree0] = tree_green
    r, g, b = (snapped[:, :, i].astype(int) for i in range(3))
    print(f'scaled to {nw}x{nh}, {len(np.unique(snapped[op].reshape(-1, 3), axis=0))} colours')

    light = op & (r > 200) & (g > 185) & (b > 165) & (np.abs(r - g) < 28)
    # the colonnade is a long thin strip. The courtyard is the largest pale area.
    seen = np.zeros_like(light)
    plaza = np.zeros_like(light)
    best = 0
    h, w = light.shape
    for y, x in zip(*np.nonzero(light)):
        if seen[y, x]:
            continue
        comp = flood_from(light & ~seen, [(int(y), int(x))])
        seen |= comp
        if int(comp.sum()) > best:
            best = int(comp.sum())
            plaza = comp
    if best < 400:
        raise SystemExit('the courtyard flood is too small')
    tree = tree0 & ~plaza
    print(f'plaza {int(plaza.sum())} tree {int(tree.sum())} {None if tree_green is None else tuple(int(v) for v in tree_green)}')

    # the south colonnade faces the garden. Open a door from that edge up
    # into the courtyard, lined up with the courtyard rather than the roof.
    door = np.zeros_like(op)
    band = np.nonzero(plaza)
    court_south = int(band[0].max())
    south_band = plaza & (np.arange(nh)[:, None] >= court_south - 3)
    xs = np.nonzero(south_band)[1]
    door_cx = int(np.median(xs)) if len(xs) else nw // 2
    x0 = max(0, door_cx - DOOR // 2)
    x1 = min(nw, door_cx + DOOR // 2)
    for x in range(x0, x1):
        col = np.nonzero(op[:, x])[0]
        if len(col) == 0:
            continue
        for y in range(int(col[-1]), court_south - 2, -1):
            if op[y, x] and not tree[y, x]:
                door[y, x] = True
    walk = (plaza & ~tree) | door
    solid = op & ~walk
    print(f'door x {x0}-{x1}, {int(door.sum())}px, solid {int(solid.sum())}')
    if door.sum() < DOOR * 4 and court_south < nh - 4:
        raise SystemExit('the south door did not reach the courtyard')

    ox = BOX[0] + (BOX[2] - nw) // 2
    oy = BOX[1] + (BOX[3] - nh) // 2
    rgba = np.dstack([snapped, np.where(op, 255, 0).astype(np.uint8)])
    coll = np.zeros_like(rgba)
    coll[:, :, :3][solid] = (255, 255, 255)
    coll[:, :, 3] = np.where(solid, 255, 0)

    os.makedirs('tiled/stamps', exist_ok=True)
    os.makedirs('data/debug', exist_ok=True)
    Image.fromarray(rgba).save(STAMP)
    Image.fromarray(coll).save(COLL)
    Image.fromarray(rgba).resize((nw * 4, nh * 4), Image.NEAREST).save('data/debug/shivganga_building_4x.png')
    preview = rgba.copy()
    tint = preview[:, :, :3].astype(np.int32)
    tint[solid] = (tint[solid] * 2 + np.array([200, 40, 40])) // 3
    preview[:, :, :3] = tint.astype(np.uint8)
    Image.fromarray(preview).resize((nw * 3, nh * 3), Image.NEAREST).save('data/debug/shivganga_building_solid_3x.png')
    print(f'stamp at ({ox}, {oy}) inside the box {BOX}')
    return rgba, ox, oy


def place(rgba, ox, oy):
    nh, nw = rgba.shape[:2]
    print(f'stamp {nw}x{nh} at ({ox}, {oy})')

    backup = 'tiled/maps/phase1.backup-1716-shiv-bldg.tmj'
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
        'name': 'shivganga_building', 'tilewidth': nw, 'tileheight': nh,
        'tilecount': 1, 'columns': 0, 'margin': 0, 'spacing': 0,
        'objectalignment': 'topleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': [{
            'id': 0, 'type': 'stamp',
            'image': '../stamps/shivganga_building.png',
            'imagewidth': nw, 'imageheight': nh,
            'properties': [
                {'name': 'name', 'type': 'string', 'value': 'Shiv Ganga'},
                {'name': 'collision', 'type': 'string', 'value': '../stamps/shivganga_building_collision.png'},
            ],
        }],
    }, open(TILESET, 'w'), indent=1)
    M['tilesets'] = [r for r in M['tilesets'] if not r['source'].endswith('shivganga_building.tsj')]
    M['tilesets'].append({'firstgid': first, 'source': '../tilesets/shivganga_building.tsj'})

    buildings = []
    for o in layers['buildings']['objects']:
        if o.get('name') == 'shivganga-building':
            continue
        if o.get('name') == 'shivganga-island':
            o['visible'] = True
        buildings.append(o)
    oid = M['nextobjectid']
    buildings.append({
        'id': oid, 'name': 'shivganga-building', 'type': 'stamp',
        'gid': first, 'x': ox, 'y': oy + nh, 'width': nw, 'height': nh,
        'rotation': 0, 'visible': True,
        'properties': [{'name': 'source', 'type': 'string', 'value': 'place_shivganga_building.py'}],
    })
    oid += 1
    layers['buildings']['objects'] = buildings

    def on_art(px, py):
        ix, iy = int(px) - ox, int(py) - oy
        if not (0 <= ix < nw and 0 <= iy < nh):
            return False
        return rgba[iy, ix, 3] > 0

    kept, dropped = [], 0
    has_canal = False
    for o in layers['props']['objects']:
        kind = o.get('type') or o.get('class') or ''
        if kind == 'canal':
            has_canal = True
            kept.append(o)
            continue
        fx = o['x'] + (o.get('width') or 0) / 2
        fy = o['y'] if 'gid' in o else o['y'] + (o.get('height') or 0) / 2
        if on_art(fx, fy):
            dropped += 1
            continue
        kept.append(o)
    if not has_canal:
        kept.append({
            'id': oid, 'name': 'Shiv Ganga canal', 'type': 'canal',
            'x': CANAL[0], 'y': CANAL[1], 'width': 0, 'height': 0,
            'rotation': 0, 'visible': True,
            'properties': [
                {'name': 'r_in', 'type': 'int', 'value': R_IN},
                {'name': 'r_out', 'type': 'int', 'value': 343},
                {'name': 'walk', 'type': 'int', 'value': 32},
                {'name': 'bridge', 'type': 'int', 'value': DOOR},
                {'name': 'north', 'type': 'int', 'value': 7952},
            ],
        })
        oid += 1
        print('restored the canal')
    layers['props']['objects'] = kept
    shadows, dropped_sh = [], 0
    for o in layers['shadows']['objects']:
        cx = o['x'] + o.get('width', 0) / 2
        cy = o['y'] + o.get('height', 0) / 2
        if on_art(cx, cy):
            dropped_sh += 1
            continue
        shadows.append(o)
    layers['shadows']['objects'] = shadows

    above = layers['above']['data']
    MW = M['width']
    cleared_above = 0
    for ty in range(oy // T, (oy + nh + T - 1) // T):
        for tx in range(ox // T, (ox + nw + T - 1) // T):
            if not (0 <= tx < MW and 0 <= ty < M['height']):
                continue
            if above[ty * MW + tx] and on_art(tx * T + T // 2, ty * T + T // 2):
                above[ty * MW + tx] = 0
                cleared_above += 1
    layers['above']['data'] = above

    if os.path.getmtime(MAP) != mtime:
        raise SystemExit('the map changed while this stamp was being placed; re-run')
    M['nextobjectid'] = oid
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print(f'gid {first}, dropped props {dropped}, shadows {dropped_sh}, above {cleared_above}')
    return ox, oy


def main():
    if not os.path.exists(SRC):
        if not os.path.exists(INCOMING):
            raise SystemExit(f'missing {SRC}')
        Image.open(INCOMING).convert('RGB').save(SRC)
        print('saved', SRC)
    rgba, ox, oy = build_stamp()
    place(rgba, ox, oy)


if __name__ == '__main__':
    main()
