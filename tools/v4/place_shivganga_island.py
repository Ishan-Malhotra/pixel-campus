"""Place the user's circular garden on the inner island of Shiv Ganga.

  python3 tools/v4/place_shivganga_island.py

The circle they drew is GOD 4268,8208 528×545 (tiles 266,513 34×35). That is the
island inside the canal. The picture is fitted to that box, aspect kept, and any
pixel that would land in the water is left off. The canal, the stone walk, and
the bridges stay.

Paths, lawns, and the terracotta court are walkable. The outer rail and the
fountain block. Half the old shrub spots are the round shrubs again, and half are South
Park flowers (pink, orange, yellow, blue, the same swaying sprites). The beige
cottage slot is hidden under the picture. The Shiv Ganga name zones stay.
The building on the court is drawn after this stamp, so it stays on top.

The picture is reduced to its own flat colours. Snapping it to the campus
palette speckles the court, the paths, and the rail, and the tiny red flowers
disappear. Those colours stay on this stamp only.

Does not rerun blueprint or shivganga.py. A later blueprint.py --force wipes
the stamp; run this again after.
"""
import json, os, shutil, sys
from collections import deque
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiled_kit

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

SRC = 'art/pieces/shivganga_island.png'
SHRUBS = 'art/pieces/shivganga_island_shrubs.png'
INCOMING = (
    '/Users/ishanmalhotra/.cursor/projects/Users-ishanmalhotra-Documents-campus/assets/'
    'image-fa3cd772-5ce6-4c47-9ee9-a2d3bd85dc7e.jpg'
)
FLOWER_KINDS = ('pink', 'orange', 'yellow', 'blue')
FLOWER_W, FLOWER_H = 16, 8
STAMP = 'tiled/stamps/shivganga_island.png'
COLL = 'tiled/stamps/shivganga_island_collision.png'
TILESET = 'tiled/tilesets/shivganga_island.tsj'
MAP = 'tiled/maps/phase1.tmj'
T = 16
BOX = (4268, 8208, 528, 545)   # the circle they drew
CANAL = (4536.0, 8496.0)
R_IN = 278                      # inner edge of the water, from shivganga.py
RAIL = 10                       # outer balustrade, in stamp pixels
PAL = np.array(tiled_kit.PAL_IMG.getpalette()[:384], np.int32).reshape(-1, 3)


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


def key_garden(rgb):
    """Border mint off. The garden is walled in by the rail, so its lawn stays."""
    h, w = rgb.shape[:2]
    r, g, b = (rgb[:, :, i].astype(int) for i in range(3))
    mint = (np.abs(r - 118) < 36) & (g > r + 22) & (g > b + 12) & (g > 155)
    edge = [(y, 0) for y in range(h)] + [(y, w - 1) for y in range(h)]
    edge += [(0, x) for x in range(w)] + [(h - 1, x) for x in range(w)]
    bg = flood_from(mint, edge)
    keep = grow(~bg, (h // 2, w // 2))
    if keep.sum() < 10000:
        raise SystemExit('the garden did not key out of the mint background')
    alpha = np.where(keep, 255, 0).astype(np.uint8)
    trans = alpha == 0
    for _ in range(2):
        touch = np.zeros_like(trans)
        touch[1:] |= trans[:-1]
        touch[:-1] |= trans[1:]
        touch[:, 1:] |= trans[:, :-1]
        touch[:, :-1] |= trans[:, 1:]
        fringe = (~trans) & touch & (g > r + 10) & (g > b) & (g > 140)
        print('halo', int(fringe.sum()))
        if fringe.sum() > 6000:
            raise SystemExit('halo cleanup ate the garden')
        trans[fringe] = True
        alpha[fringe] = 0
        g = g.copy()
        g[fringe] = 0
    ys, xs = np.nonzero(alpha > 0)
    y0, x0, y1, x1 = int(ys.min()), int(xs.min()), int(ys.max() + 1), int(xs.max() + 1)
    return np.dstack([rgb[y0:y1, x0:x1], alpha[y0:y1, x0:x1]]), y0, x0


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


def nearest(pixels, pal):
    d = ((pixels.astype(np.int32)[:, None, :] - pal[None, :, :]) ** 2).sum(2)
    return pal[d.argmin(1)]


def spread_opaque(rgba):
    """Fill transparent pixels with a neighbour colour so the resize does not mix in black."""
    rgb = rgba[:, :, :3].copy()
    a = rgba[:, :, 3] >= 128
    for _ in range(16):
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


def box_mask(mask, size, thresh):
    im = Image.fromarray((mask.astype(np.uint8) * 255)).resize(size, Image.BOX)
    return np.array(im) >= thresh


def flatten(pre, mask, min_dist=18, cap=32):
    """Merge near-duplicate colours so a lawn stays one green and the court stays flat."""
    tmp = pre.copy()
    med = np.median(pre[mask], axis=0).astype(np.uint8)
    tmp[~mask] = med
    q = np.array(
        Image.fromarray(tmp).quantize(colors=64, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert('RGB')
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
    cut, y0, x0 = key_garden(raw)
    rgb, opaque = spread_opaque(cut)
    sh, sw = rgb.shape[:2]
    print(f'keyed garden {sw}x{sh}')
    rr, gg, bb = (rgb[:, :, i].astype(int) for i in range(3))
    flower_full = opaque & (rr > 160) & (gg < 115) & (bb < 115) & (rr > gg + 45)
    tight = opaque & (rr > 175) & (gg < 100) & (bb < 105) & (rr > gg + 55)
    fount_full = opaque & (bb > rr + 25) & (bb > gg + 8) & (bb > 90)
    red_src = rgb[tight] if tight.sum() > 20 else rgb[flower_full]
    red = np.median(red_src, axis=0).astype(np.uint8) if len(red_src) else np.array([176, 64, 64], np.uint8)
    blues = few_colours(rgb, fount_full, 4, lambda c: int(c[2]) > int(c[0]) + 15 and int(c[2]) > 80)
    # the mint sheet leaves a dark green rim outside the stone rail
    yy0, xx0 = np.mgrid[0:sh, 0:sw]
    oys, oxs = np.nonzero(opaque)
    cy0 = (float(oys.min()) + float(oys.max())) / 2
    cx0 = (float(oxs.min()) + float(oxs.max())) / 2
    rad0 = np.hypot(yy0 - cy0, xx0 - cx0)
    fringe = opaque & (rad0 > float(rad0[opaque].max()) - 6) & (gg > rr + 8) & (gg > bb)
    opaque[fringe] = False
    flower_full[fringe] = False
    fount_full[fringe] = False
    rgb, opaque = spread_opaque(np.dstack([rgb, np.where(opaque, 255, 0).astype(np.uint8)]))
    print('fringe', int(fringe.sum()))

    # The circle fills the island and stops at the water. Area average, then
    # flat colours: nearest-neighbour on this picture, then the campus palette,
    # is what speckled the court and the paths.
    ys, xs = np.nonzero(opaque)
    acx = (float(xs.min()) + float(xs.max())) / 2
    acy = (float(ys.min()) + float(ys.max())) / 2
    art_r = float(np.hypot(xs - acx, ys - acy).max())
    scale = (R_IN - 2) / art_r
    nw = max(1, int(round(sw * scale)))
    nh = max(1, int(round(sh * scale)))
    pre = np.array(Image.fromarray(rgb).resize((nw, nh), Image.BOX))
    op = box_mask(opaque, (nw, nh), 128)
    flowers = op & box_mask(flower_full, (nw, nh), 40)
    fountain = op & box_mask(fount_full, (nw, nh), 80)
    ox = int(round(CANAL[0] - acx * (nw / sw)))
    oy = int(round(CANAL[1] - acy * (nh / sh)))
    yy, xx = np.mgrid[0:nh, 0:nw]
    dist_c = np.hypot(ox + xx - CANAL[0], oy + yy - CANAL[1])
    water = dist_c >= R_IN - 2
    n_clip = int((op & water).sum())
    op[water] = False
    flowers[water] = False
    fountain[water] = False
    print(f'placed {nw}x{nh} at ({ox}, {oy}), clipped {n_clip}px that would cover the water')

    snapped = flatten(pre, op)
    snapped[flowers] = red
    if len(blues) and fountain.any():
        snapped[fountain] = nearest(pre[fountain], blues)
    r, g, b = (snapped[:, :, i].astype(int) for i in range(3))
    edge_green = op & (dist_c > R_IN - 7) & (g > r + 10) & (g > b + 4)
    op[edge_green] = False
    print('edge green', int(edge_green.sum()))
    print('flowers', tuple(int(v) for v in red), int(flowers.sum()),
          'fountain', [tuple(int(v) for v in c) for c in blues], int(fountain.sum()))

    rgba = np.dstack([snapped, np.where(op, 255, 0).astype(np.uint8)])
    n_cols = len(np.unique(rgba[:, :, :3][op].reshape(-1, 3), axis=0))
    print(f'{n_cols} flat colours')
    if n_cols > 40:
        raise SystemExit('the garden did not flatten')

    # one lawn green. The speckles in this picture read as black-and-white noise
    # once they are snapped, and the shrubs are flowers now, not dark blobs.
    lawn = op & (g > r + 12) & (g > b + 8) & (g > 90) & ~fountain
    if lawn.any():
        cols, cnt = np.unique(snapped[lawn].reshape(-1, 3), axis=0, return_counts=True)
        snapped[lawn] = cols[int(np.argmax(cnt))]
        r, g, b = (snapped[:, :, i].astype(int) for i in range(3))
    ys, xs = np.nonzero(op)
    cy = (ys.min() + ys.max()) / 2
    cx = (xs.min() + xs.max()) / 2
    rad = np.hypot(yy - cy, xx - cx)
    rmax = float(np.percentile(rad[op], 99.5))
    stone = op & ~((g > r + 12) & (g > b + 8))
    rail = stone & (rad > rmax - RAIL)
    solid = fountain | rail
    print(f'rail r {rmax:.0f}, lawn {int(lawn.sum())} rail {int(rail.sum())} fountain {int(fountain.sum())}')
    rgba = np.dstack([snapped, np.where(op, 255, 0).astype(np.uint8)])

    coll = np.zeros_like(rgba)
    coll[:, :, :3][solid] = (255, 255, 255)
    coll[:, :, 3] = np.where(solid, 255, 0)
    os.makedirs('tiled/stamps', exist_ok=True)
    Image.fromarray(rgba).save(STAMP)
    Image.fromarray(coll).save(COLL)
    Image.fromarray(rgba).save('data/debug/shivganga_island_stamp.png')
    preview = rgba.copy()
    tint = preview[:, :, :3].astype(np.int32)
    tint[solid] = (tint[solid] * 2 + np.array([220, 40, 40])) // 3
    preview[:, :, :3] = tint.astype(np.uint8)
    Image.fromarray(preview).resize((nw * 2, nh * 2), Image.NEAREST).save('data/debug/shivganga_island_solid.png')
    return rgba, ox, oy, (sw, sh, y0, x0)


def shrub_blobs(path):
    """Round shrubs on the previous garden picture, in that picture's pixels."""
    raw = np.array(Image.open(path).convert('RGB'))
    r, g, b = (raw[:, :, i].astype(int) for i in range(3))
    bush = (g > r + 18) & (g > b + 12) & (g < 145) & (g > 70) & (r < 120) & (b < 130)
    seen = np.zeros_like(bush)
    blobs = []
    for y, x in zip(*np.nonzero(bush)):
        if seen[y, x]:
            continue
        comp = flood_from(bush & ~seen, [(int(y), int(x))])
        seen |= comp
        n = int(comp.sum())
        if n < 70:
            continue
        ys, xs = np.nonzero(comp)
        blobs.append((float(xs.mean()), float(ys.mean()), xs, ys, raw[ys, xs].copy()))
    return blobs


def mix_shrubs(rgba, keyed, blobs):
    """Paint a shrub on every other old spot. The rest stay flowers."""
    sw, sh, y0, x0 = keyed
    nh, nw = rgba.shape[:2]
    coll = np.array(Image.open(COLL).convert('RGBA'))
    flowers = []
    n_shrub = 0
    for i, (cx, cy, xs, ys, cols) in enumerate(blobs):
        ix = int(round((cx - x0) * nw / sw))
        iy = int(round((cy - y0) * nh / sh))
        if not (0 <= ix < nw and 0 <= iy < nh) or rgba[iy, ix, 3] == 0:
            continue
        rr, gg, bb = (int(v) for v in rgba[iy, ix, :3])
        if not (gg > rr + 8 and gg > bb):
            continue
        if i % 2 == 0:
            q = np.array(
                Image.fromarray(cols.reshape(1, -1, 3))
                .quantize(colors=3, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
                .convert('RGB')
            ).reshape(-1, 3)
            for x, y, c in zip(xs, ys, q):
                dx = int(round((float(x) - x0) * nw / sw))
                dy = int(round((float(y) - y0) * nh / sh))
                if not (0 <= dx < nw and 0 <= dy < nh) or rgba[dy, dx, 3] == 0:
                    continue
                dest = rgba[dy, dx, :3].astype(int)
                if dest[1] <= dest[0] + 8:
                    continue
                rgba[dy, dx, :3] = c
                coll[dy, dx] = (255, 255, 255, 255)
            n_shrub += 1
        else:
            flowers.append((cx, cy, i))
    Image.fromarray(rgba).save(STAMP)
    Image.fromarray(coll).save(COLL)
    Image.fromarray(rgba).save('data/debug/shivganga_island_stamp.png')
    print(f'mix: {n_shrub} shrubs, {len(flowers)} flower spots')
    return rgba, flowers


def place(rgba, ox, oy, keyed, centers):
    nh, nw = rgba.shape[:2]
    sw, sh, y0, x0 = keyed
    backup = 'tiled/maps/phase1.backup-1738-shiv-mix.tmj'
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
        'name': 'shivganga_island', 'tilewidth': nw, 'tileheight': nh,
        'tilecount': 1, 'columns': 0, 'margin': 0, 'spacing': 0,
        'objectalignment': 'topleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': [{
            'id': 0, 'type': 'stamp',
            'image': '../stamps/shivganga_island.png',
            'imagewidth': nw, 'imageheight': nh,
            'properties': [
                {'name': 'name', 'type': 'string', 'value': 'Shiv Ganga island'},
                {'name': 'collision', 'type': 'string', 'value': '../stamps/shivganga_island_collision.png'},
            ],
        }],
    }, open(TILESET, 'w'), indent=1)
    M['tilesets'] = [r for r in M['tilesets'] if not r['source'].endswith('shivganga_island.tsj')]
    M['tilesets'].append({'firstgid': first, 'source': '../tilesets/shivganga_island.tsj'})

    buildings = []
    building = None
    for o in layers['buildings']['objects']:
        # the beige cottage sat in the middle of this circle; the picture replaces it
        if o.get('name') == 'Shiv Ganga' and o.get('type') == 'slot':
            o['visible'] = False
        if o.get('name') == 'shivganga-island':
            continue
        if o.get('name') == 'shivganga-building':
            building = o
            continue
        buildings.append(o)
    oid = M['nextobjectid']
    buildings.append({
        'id': oid, 'name': 'shivganga-island', 'type': 'stamp',
        'gid': first, 'x': ox, 'y': oy + nh, 'width': nw, 'height': nh,
        'rotation': 0, 'visible': True,
        'properties': [{'name': 'source', 'type': 'string', 'value': 'place_shivganga_island.py'}],
    })
    oid += 1
    if building is not None:
        buildings.append(building)
    layers['buildings']['objects'] = buildings

    def on_art(px, py):
        ix, iy = int(px) - ox, int(py) - oy
        if not (0 <= ix < nw and 0 <= iy < nh):
            return False
        return rgba[iy, ix, 3] > 0

    kept, dropped = [], 0
    for o in layers['props']['objects']:
        if o.get('type') == 'canal':
            kept.append(o)
            continue
        fx = o['x'] + (o.get('width') or 0) / 2
        fy = o['y'] if 'gid' in o else o['y'] + (o.get('height') or 0) / 2
        if on_art(fx, fy):
            dropped += 1
            continue
        kept.append(o)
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

    # drop any flowers this script planted before, then put one on each flower spot
    kept = [o for o in layers['props']['objects']
            if not (o.get('name') == 'south-park-flowers' and any(
                p.get('name') == 'source' and p.get('value') == 'place_shivganga_island.py'
                for p in o.get('properties') or []))]
    planted = 0
    for sx, sy, i in centers:
        px = ox + (sx - x0) * (nw / sw)
        py = oy + (sy - y0) * (nh / sh)
        kept.append({
            'id': oid, 'name': 'south-park-flowers', 'type': 'prop',
            'x': int(round(px - FLOWER_W / 2)), 'y': int(round(py + FLOWER_H / 2)),
            'width': FLOWER_W, 'height': FLOWER_H,
            'rotation': 0, 'visible': True,
            'properties': [
                {'name': 'source', 'type': 'string', 'value': 'place_shivganga_island.py'},
                {'name': 'flower', 'type': 'string', 'value': FLOWER_KINDS[i % 4]},
            ],
        })
        oid += 1
        planted += 1
    layers['props']['objects'] = kept

    M['nextobjectid'] = oid
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print(f'gid {first}, dropped props {dropped}, shadows {dropped_sh}, above {cleared_above}, flowers {planted}')


def main():
    if not os.path.exists(INCOMING):
        raise SystemExit(f'missing {INCOMING}')
    if os.path.exists(SRC) and not os.path.exists(SHRUBS):
        shutil.copy2(SRC, SHRUBS)
        print('kept the shrub picture', SHRUBS)
    Image.open(INCOMING).convert('RGB').save(SRC)
    print('saved', SRC)
    blobs = shrub_blobs(SHRUBS if os.path.exists(SHRUBS) else SRC)
    print(f'{len(blobs)} shrubs')
    rgba, ox, oy, keyed = build_stamp()
    rgba, flowers = mix_shrubs(rgba, keyed, blobs)
    place(rgba, ox, oy, keyed, flowers)


if __name__ == '__main__':
    main()
