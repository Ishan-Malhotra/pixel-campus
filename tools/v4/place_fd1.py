"""Cut the user's FD 1 picture and place it on the OSM footprint.

  python3 tools/v4/place_fd1.py

Art: art/pieces/fd1.png (saved once from the picture they sent; never overwritten).
Border grass is keyed off. Courtyard lawn stays. Nearest-neighbour fit inside the
slot at tile (347, 188), 39×35, aspect kept, south arcade on the south edge.
The whole footprint blocks, including the courtyards. The south stairs sit
about 120 px of roof away from the south lawn, so a gap there would be a
tunnel through the wing. Open a door only when the picture has one.

Solar cells keep a few blues from the picture. The locked palette turns them
grey (same reason the canal keeps its blues). Everything else is snapped.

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

SRC = 'art/pieces/fd1.png'
INCOMING = (
    '/Users/ishanmalhotra/.cursor/projects/Users-ishanmalhotra-Documents-campus/assets/'
    'image-b8286667-a174-4413-9138-58b0496fad3c.jpg'
)
STAMP = 'tiled/stamps/fd1.png'
COLL = 'tiled/stamps/fd1_collision.png'
TILESET = 'tiled/tilesets/fd1.tsj'
MAP = 'tiled/maps/phase1.tmj'
T = 16
# OSM slot r5372513. Lecture theatre starts at x=6160 and must stay clear.
SLOT = (5552, 3008, 624, 560)
LTC_LEFT = 6160
# Street trees and their shadows sit on the north kerb, which touches the roof.
EDGE = 24
PAL = np.array(tiled_kit.PAL_IMG.getpalette()[:384], np.int32).reshape(-1, 3)


def flood_from(mask, seeds):
    """4-connected fill through mask, starting at seeds (list of y, x)."""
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
    """4-connected fill of mask from one seed. Numpy shifts, so a 1024 image stays quick."""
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
    """Border grass off, then only the building (flowers in the margin drop)."""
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
    # the picture is centred; the middle of the frame is the building, not a flower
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
    # green fringe the jpeg left on the outline, touching the keyed grass
    alpha = np.where(keep, 255, 0).astype(np.uint8)
    trans = alpha == 0
    for _ in range(2):
        touch = np.zeros_like(trans)
        touch[1:] |= trans[:-1]
        touch[:-1] |= trans[1:]
        touch[:, 1:] |= trans[:, :-1]
        touch[:, :-1] |= trans[:, 1:]
        fringe = (~trans) & touch & (g > r) & (g > b) & (g > 80)
        n = int(fringe.sum())
        print(f'halo pixels removed {n}')
        if n > 8000:
            raise SystemExit('halo cleanup ate the building')
        trans[fringe] = True
        alpha[fringe] = 0
        g = g.copy()
        g[fringe] = 0
    ys, xs = np.nonzero(alpha > 0)
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)
    cut = np.dstack([rgb[y0:y1, x0:x1], alpha[y0:y1, x0:x1]])
    return cut


def solar_palette(pre, mask):
    """A few crisp blues from the solar cells. Median-cut, no dither."""
    pts = pre[mask]
    if len(pts) < 20:
        return np.zeros((0, 3), np.int32)
    step = max(1, len(pts) // 4000)
    sample = np.ascontiguousarray(pts[::step])
    im = Image.fromarray(sample.reshape(1, -1, 3))
    q = im.quantize(colors=5, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = np.array(q.getpalette()[:15], np.int32).reshape(-1, 3)
    # drop a padded slot that isn't actually blue
    keep = [c for c in pal if int(c[2]) > int(c[0]) + 8 and int(c[2]) > 40]
    if not keep:
        return np.zeros((0, 3), np.int32)
    return np.stack(keep, 0)


def nearest(pixels, pal):
    d = ((pixels.astype(np.int32)[:, None, :] - pal[None, :, :]) ** 2).sum(2)
    return pal[d.argmin(1)]


def build_stamp():
    raw = np.array(Image.open(SRC).convert('RGB'))
    cut = key_building(raw)
    sh, sw = cut.shape[:2]
    print(f'keyed building {sw}x{sh}')
    scale = min(SLOT[2] / sw, SLOT[3] / sh)
    nw = max(1, min(SLOT[2], int(round(sw * scale))))
    nh = max(1, min(SLOT[3], int(round(sh * scale))))
    im = Image.fromarray(cut).resize((nw, nh), Image.NEAREST)
    arr = np.array(im)
    op = arr[:, :, 3] >= 128
    pre = arr[:, :, :3]
    r, g, b = (pre[:, :, i].astype(int) for i in range(3))
    solar = op & (b > r + 18) & (b > g + 5) & (b > 50)
    blues = solar_palette(pre, solar)
    print('solar blues', [tuple(int(v) for v in c) for c in blues], 'pixels', int(solar.sum()))

    snapped_rgb = np.array(
        Image.fromarray(pre).quantize(palette=tiled_kit.PAL_IMG, dither=Image.Dither.NONE).convert('RGB')
    )
    if len(blues):
        snapped_rgb[solar] = nearest(pre[solar], blues)
    snapped = np.dstack([snapped_rgb, np.where(op, 255, 0).astype(np.uint8)])

    allowed = {tuple(int(v) for v in c) for c in PAL}
    allowed |= {tuple(int(v) for v in c) for c in blues}
    cols = {tuple(int(v) for v in c) for c in snapped[:, :, :3][snapped[:, :, 3] > 0]}
    off = cols - allowed
    if off:
        raise SystemExit(f'stamp has {len(off)} colours outside the palette and the solar blues: {list(off)[:6]}')

    # Courts stay closed. Measured on this picture: the south lawn ends near
    # y=416 and the stair facade is near y=533, so the wing between them is
    # about 120 px of roof. A collision gap there is a tunnel, not a door.
    solid = op
    coll = np.zeros_like(snapped)
    coll[:, :, :3][solid] = (255, 255, 255)
    coll[:, :, 3] = np.where(solid, 255, 0)

    os.makedirs('tiled/stamps', exist_ok=True)
    Image.fromarray(snapped).save(STAMP)
    Image.fromarray(coll).save(COLL)
    Image.fromarray(snapped).save('data/debug/fd1_stamp.png')
    return snapped, 0, int(solid.sum())


def place(snapped):
    nh, nw = snapped.shape[:2]
    ox = SLOT[0] + (SLOT[2] - nw) // 2
    oy = SLOT[1] + SLOT[3] - nh  # south arcade on the south edge of the lot
    if ox + nw > LTC_LEFT:
        ox = LTC_LEFT - nw
    if ox < SLOT[0]:
        raise SystemExit(f'stamp spills west of the lot: {ox}')
    print(f'stamp {nw}x{nh} at ({ox}, {oy}) south-east ({ox + nw}, {oy + nh})')

    backup = 'tiled/maps/phase1.backup-1505-fd1.tmj'
    if not os.path.exists(backup):
        shutil.copy2(MAP, backup)
        print('backup', backup)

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
        'name': 'fd1', 'tilewidth': nw, 'tileheight': nh,
        'tilecount': 1, 'columns': 0, 'margin': 0, 'spacing': 0,
        'objectalignment': 'topleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': [{
            'id': 0, 'type': 'stamp',
            'image': '../stamps/fd1.png',
            'imagewidth': nw, 'imageheight': nh,
            'properties': [
                {'name': 'name', 'type': 'string', 'value': 'FD 1'},
                {'name': 'collision', 'type': 'string', 'value': '../stamps/fd1_collision.png'},
            ],
        }],
    }, open(TILESET, 'w'), indent=1)
    M['tilesets'] = [r for r in M['tilesets'] if not r['source'].endswith('fd1.tsj')]
    M['tilesets'].append({'firstgid': first, 'source': '../tilesets/fd1.tsj'})

    buildings = layers['buildings']['objects']
    buildings = [
        o for o in buildings
        if not (o.get('name') == 'FD 1' and o.get('type') == 'slot')
        and o.get('name') != 'fd1'
    ]
    oid = M['nextobjectid']
    buildings.append({
        'id': oid, 'name': 'fd1', 'type': 'stamp',
        'gid': first, 'x': ox, 'y': oy + nh, 'width': nw, 'height': nh,
        'rotation': 0, 'visible': True,
        'properties': [{'name': 'source', 'type': 'string', 'value': 'place_fd1.py'}],
    })
    oid += 1
    layers['buildings']['objects'] = buildings

    # The first run treated the north kerb as part of the roof and dropped the
    # street trees. Put those objects back from the backup, then only drop
    # something standing well inside the walls.
    bak_layers = {l['name'].split(' ')[0]: l for l in json.load(open(backup))['layers']}
    for name, point in (('props', 'foot'), ('shadows', 'centre')):
        have = {o['id'] for o in layers[name]['objects']}
        put = 0
        for o in bak_layers[name]['objects']:
            if o['id'] in have:
                continue
            if point == 'foot':
                px = o['x'] + (o.get('width') or 0) / 2
                py = o['y']
            else:
                px = o['x'] + o.get('width', 0) / 2
                py = o['y'] + o.get('height', 0) / 2
            if ox - 8 <= px < ox + nw + 8 and oy - 8 <= py < oy + nh + 8:
                layers[name]['objects'].append(o)
                put += 1
        if put:
            print(f'restored {put} {name}')

    def on_building(px, py):
        ix, iy = int(px) - ox, int(py) - oy
        if not (EDGE <= ix < nw - EDGE and EDGE <= iy < nh - EDGE):
            return False
        return snapped[iy, ix, 3] > 0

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

    slots = json.load(open('data/phase1_slots.json'))
    for s in slots:
        if s.get('name') == 'FD 1':
            s['x'], s['y'] = ox // T, oy // T
            s['w'], s['h'] = (nw + T - 1) // T, (nh + T - 1) // T
            s['type'] = 'stamp:fd1'
    json.dump(slots, open('data/phase1_slots.json', 'w'))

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
    snapped, n_walk, n_solid = build_stamp()
    print(f'walk {n_walk}px solid {n_solid}px')
    place(snapped)


if __name__ == '__main__':
    main()
