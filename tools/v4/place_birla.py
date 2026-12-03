"""Place the GD Birla statue in the centre of the lawn the user marked, with a hedge around it.

  python3 tools/v4/place_birla.py

GOD 4412,6585 235×169 (tiles 275,411 16×12). The drawing is art/new/gd_birla_cut.png
(the user's cut-out; this script never writes it). The background is already clear. The
art's own pixel is 5 px, so it is sampled once per pixel (hard edges, no soft fringe) and
snapped to the locked palette. That is large enough to read, and it stays between the
side hedges.

The hedge is the same street hedge as the road: north, west and east are new tiles, the
south side is the road hedge that was already there, with two tiles taken out in the
middle so you can walk in. The tree standing in this lawn is removed, and so are the two
shrubs on the hedge. No new trees. Nothing outside the rectangle is edited.
Does not rerun blueprint, beautify, or extend.
"""
import json, os, shutil, sys
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiled_kit

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

SRC = 'art/new/gd_birla_cut.png'
STAMP = 'tiled/generated/statues/gd_birla.png'
COLL = 'tiled/generated/statues/gd_birla_collision.png'
TILESET = 'tiled/tilesets/birla.tsj'
MAP = 'tiled/maps/phase1.tmj'
BOX = (4412, 6585, 235, 169)          # the user's rectangle
T = 16
# tile hedge, fully inside the rectangle. South row is the road hedge already on the map.
H_N, H_S = 412, 421
H_W, H_E = 276, 289
# two tiles in the middle of the south hedge: the way in
GAP = (282, 283)
# the drawing is pixel art rendered at 5 px. Sampling once per pixel keeps the lines sharp.
PER = 5

PAL = np.array(tiled_kit.PAL_IMG.getpalette()[:384], np.int32).reshape(-1, 3)


def grid_phase(profile, per):
    xs = np.arange(len(profile))
    c = ((profile - profile.mean()) * np.exp(-2j * np.pi * xs / per)).sum()
    return (-np.angle(c) / (2 * np.pi) * per) % per


def key_and_scale():
    a = np.array(Image.open(SRC).convert('RGBA'))
    vis = a[:, :, 3] >= 16
    ys, xs = np.nonzero(vis)
    x0, y0, x1, y1 = int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)
    crop = a[y0:y1, x0:x1]
    luma = crop[:, :, :3].astype(np.float32).mean(2)
    phx = grid_phase(np.abs(np.diff(luma, axis=1)).mean(0), PER)
    phy = grid_phase(np.abs(np.diff(luma, axis=0)).mean(1), PER)
    def centers(n, phase):
        c0 = (phase + PER / 2) % PER
        return np.arange(c0, n - 0.5, PER)
    cols_x = np.clip(np.round(centers(crop.shape[1], phx)).astype(int), 0, crop.shape[1] - 1)
    rows_y = np.clip(np.round(centers(crop.shape[0], phy)).astype(int), 0, crop.shape[0] - 1)
    sampled = crop[np.ix_(rows_y, cols_x)]
    op = sampled[:, :, 3] >= 128
    sp = np.zeros_like(sampled)
    flat = sampled[:, :, :3][op].astype(np.int32)
    idx = np.argmin(((flat[:, None, :] - PAL[None, :, :]) ** 2).sum(2), 1)
    sp[:, :, :3][op] = PAL[idx]
    sp[:, :, 3] = np.where(op, 255, 0).astype(np.uint8)
    cols = {tuple(int(v) for v in c) for c in sp[:, :, :3][sp[:, :, 3] > 0]}
    off = cols - {tuple(int(v) for v in c) for c in PAL}
    if off:
        raise SystemExit(f'stamp has {len(off)} colours outside the palette')
    holes = enclosed(sp[:, :, 3] == 0)
    coll = np.zeros_like(sp)
    solid = op | holes
    coll[:, :, :3][solid] = (255, 255, 255)
    coll[:, :, 3] = np.where(solid, 255, 0)
    os.makedirs(os.path.dirname(STAMP), exist_ok=True)
    Image.fromarray(sp).save(STAMP)
    Image.fromarray(coll).save(COLL)
    # between the side hedges, centred on the lawn. Taller than the hedge so the dome and the figure read.
    lawn_x0, lawn_x1 = (H_W + 1) * T, H_E * T
    lawn_cy = ((H_N + 1) * T + H_S * T) // 2
    nh, nw = sp.shape[:2]
    ox = (lawn_x0 + lawn_x1 - nw) // 2
    oy = lawn_cy - nh // 2
    return sp, ox, oy, len(cols), int(holes.sum())


def enclosed(clear):
    h, w = clear.shape
    bg = np.zeros((h, w), bool)
    st = [(y, x) for y in range(h) for x in (0, w - 1) if clear[y, x]]
    st += [(y, x) for x in range(w) for y in (0, h - 1) if clear[y, x]]
    for p in st:
        bg[p] = True
    while st:
        y, x = st.pop()
        for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= yy < h and 0 <= xx < w and not bg[yy, xx] and clear[yy, xx]:
                bg[yy, xx] = True
                st.append((yy, xx))
    return clear & ~bg


def main():
    sp, ox, oy, ncols, nholes = key_and_scale()
    nh, nw = sp.shape[:2]
    print(f'stamp {nw}x{nh} at ({ox}, {oy}), {ncols} colours, arch {nholes}px solid')
    bx, by, bw, bh = BOX
    lawn_x0, lawn_x1 = (H_W + 1) * T, H_E * T
    assert lawn_x0 <= ox and ox + nw <= lawn_x1, 'stamp crosses a side hedge'

    backup = 'tiled/maps/phase1.backup-0141-birla-big.tmj'
    if not os.path.exists(backup):
        shutil.copy2(MAP, backup)

    M = json.load(open(MAP))
    assert (M['width'], M['height']) == (612, 774), (M['width'], M['height'])
    MW = M['width']
    end = 1
    for ref in M['tilesets']:
        ts = json.load(open(os.path.join('tiled', ref['source'].replace('../', ''))))
        end = max(end, ref['firstgid'] + ts.get('tilecount', 1))
    first = end
    json.dump({
        'type': 'tileset', 'version': '1.10', 'tiledversion': '1.10.2', 'name': 'birla',
        'tilewidth': nw, 'tileheight': nh, 'tilecount': 1, 'columns': 0, 'margin': 0, 'spacing': 0,
        'objectalignment': 'bottomleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': [{
            'id': 0, 'type': 'statue',
            'image': '../generated/statues/gd_birla.png', 'imagewidth': nw, 'imageheight': nh,
            'properties': [
                {'name': 'name', 'type': 'string', 'value': 'GD Birla Statue'},
                {'name': 'collision', 'type': 'string', 'value': '../generated/statues/gd_birla_collision.png'},
            ],
        }],
    }, open(TILESET, 'w'), indent=1)
    M['tilesets'] = [r for r in M['tilesets'] if not r['source'].endswith('birla.tsj')]
    M['tilesets'].append({'firstgid': first, 'source': '../tilesets/birla.tsj'})

    layers = {l['name'].split(' ')[0]: l for l in M['layers']}
    street = json.load(open('tiled/tilesets/street.tsj'))
    street_first = next(r['firstgid'] for r in M['tilesets'] if r['source'].endswith('street.tsj'))
    hedge_gid = {t['type']: street_first + t['id'] for t in street['tiles'] if str(t.get('type', '')).startswith('hedge')}
    for need in ('hedge_h', 'hedge_v', 'hedge_corner_nw', 'hedge_corner_ne'):
        if need not in hedge_gid:
            raise SystemExit(f'missing {need}')

    decor = layers['decor']['data']
    # north, west, east. The south hedge is already the road's; only its centre is opened.
    for c in range(H_W + 1, H_E):
        decor[H_N * MW + c] = hedge_gid['hedge_h']
    decor[H_N * MW + H_W] = hedge_gid['hedge_corner_nw']
    decor[H_N * MW + H_E] = hedge_gid['hedge_corner_ne']
    for r in range(H_N + 1, H_S):
        decor[r * MW + H_W] = hedge_gid['hedge_v']
        decor[r * MW + H_E] = hedge_gid['hedge_v']
    for c in GAP:
        # the lawn tile from the cell just inside, so the opening matches the grass
        decor[H_S * MW + c] = decor[(H_S - 1) * MW + c]
    layers['decor']['data'] = decor

    buildings = layers['buildings']
    buildings['objects'] = [o for o in buildings['objects'] if o.get('name') != 'gd-birla']
    oid = M['nextobjectid']
    buildings['objects'].append({
        'id': oid, 'name': 'gd-birla', 'type': 'statue', 'rotation': 0, 'visible': True,
        'gid': first, 'x': ox, 'y': oy + nh, 'width': nw, 'height': nh,
    })
    oid += 1
    events = layers['events']
    events['objects'] = [o for o in events['objects'] if o.get('name') != 'GD Birla Statue']
    events['objects'].append({
        'id': oid, 'name': 'GD Birla Statue', 'type': 'zone', 'rotation': 0, 'visible': True,
        'x': ox, 'y': oy, 'width': nw, 'height': nh,
        'properties': [{'name': 'source', 'type': 'string', 'value': 'place_birla.py'}],
    })
    oid += 1

    trees_ref = next(r for r in M['tilesets'] if r['source'].endswith('trees.tsj'))
    trees = json.load(open('tiled/tilesets/trees.tsj'))
    tree_lo, tree_hi = trees_ref['firstgid'], trees_ref['firstgid'] + trees['tilecount']
    kind_of = {}
    for t in trees['tiles']:
        kind_of[trees_ref['firstgid'] + t['id']] = next((p['value'] for p in t.get('properties', []) if p['name'] == 'kind'), '')

    def inside_box(px, py):
        return bx <= px <= bx + bw and by <= py <= by + bh

    removed = []
    keep = []
    for o in layers['props']['objects']:
        g = (o.get('gid') or 0) & 0x1FFFFFFF
        if tree_lo <= g < tree_hi and kind_of.get(g) in ('tree', 'shrub'):
            h = o.get('height') or 0
            cx, cy = o['x'] + (o.get('width') or 0) / 2, o['y'] - h / 2
            # the foot of the prop, so a sidewalk tree just south of the box stays
            if inside_box(o['x'] + (o.get('width') or 0) / 2, o['y']) or inside_box(cx, cy):
                # sidewalk trunks are anchored on the path, south of the box; keep those
                if o['y'] > by + bh and kind_of.get(g) == 'tree':
                    keep.append(o)
                    continue
                removed.append((o.get('id'), kind_of.get(g), o['x'], o['y']))
                continue
        keep.append(o)
    layers['props']['objects'] = keep

    # the round tree's shadow sits under it. Shadows of the sidewalk trees are south of the hedge.
    shadows = []
    dropped_sh = 0
    for o in layers['shadows']['objects']:
        cx = o['x'] + o.get('width', 0) / 2
        cy = o['y'] + o.get('height', 0) / 2
        if inside_box(cx, cy) and cy < H_S * T:
            dropped_sh += 1
            continue
        shadows.append(o)
    layers['shadows']['objects'] = shadows

    above = layers['above']['data']
    cleared = []
    for i, g in enumerate(list(above)):
        gid = (g or 0) & 0x1FFFFFFF
        if not (tree_lo <= gid < tree_hi):
            continue
        c, r = i % MW, i // MW
        # canopies of the lawn tree sit above the road hedge. The sidewalk canopies are on the hedge row.
        if H_W <= c <= H_E and H_N <= r < H_S:
            above[i] = 0
            cleared.append((c, r))
    layers['above']['data'] = above

    M['nextobjectid'] = oid
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print('removed', removed)
    print('shadows', dropped_sh, 'canopies', cleared, 'gid', first)


if __name__ == '__main__':
    main()
