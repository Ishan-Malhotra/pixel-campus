"""Fill the wooded lawns with the user's forest stand.

The sheet (art/new/forest_sheet.png) is one pointed tree repeated. This lifts that
one tree, keys out the ground, and repeats it over the open grass that should
read as forest:

  - the lawn in front of Rana Pratap and Ashok (east of their street)
  - the grove around Shiv Ganga, outside the canal and its walk
  - the open ground behind C'not, up to the housing

The stand is a wall, the way a Pokémon forest is: the trees fill the wood and
you cannot walk into them. Roads, the Shiv Ganga walk, and a two-tile skirt
around each building stay open. A later blueprint.py --force wipes the tiles;
run this again.

  python3 tools/v4/forest.py --preview
  python3 tools/v4/forest.py
"""
import json, math, os, shutil, sys
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiled_kit

SHEET = 'art/new/forest_boundary.png'
CLUMP = 'tiled/generated/forest/forest_stand.png'
TSJ = 'tiled/tilesets/forest.tsj'
MAP = 'tiled/maps/phase1.tmj'
T = 16
GRASS = {65, 66, 67, 68}
PREVIEW = '--preview' in sys.argv

PAL = np.array(tiled_kit.PAL_IMG.getpalette()[:384], np.int32).reshape(-1, 3)
PAL_GREEN = PAL[(PAL[:, 1] > PAL[:, 0] + 8) & (PAL[:, 1] > PAL[:, 2] + 8)]


def nearest(px, pal):
    return pal[np.argmin(((px[:, None, :].astype(np.int32) - pal[None, :, :]) ** 2).sum(axis=2), axis=1)]


def snap(rgb):
    flat = rgb.reshape(-1, 3).astype(np.int32)
    out = nearest(flat, PAL)
    leafy = (flat[:, 1] > flat[:, 0] + 6) & (flat[:, 1] > flat[:, 2] + 6)
    leafy |= (flat.sum(axis=1) < 220) & (flat[:, 1] >= flat[:, 0] - 4)
    bad = leafy & ~((out[:, 1] > out[:, 0] + 8) & (out[:, 1] > out[:, 2] + 8))
    if bad.any():
        out[bad] = nearest(flat[bad], PAL_GREEN)
    return out.reshape(rgb.shape).astype(np.uint8)


def period(profile, lo, hi):
    p = profile.astype(np.float64)
    p -= p.mean()
    best = (-1e18, lo)
    for per in range(lo, hi):
        s = float(np.dot(p[:-per], p[per:])) / (len(p) - per)
        if s > best[0]:
            best = (s, per)
    return best[1]


def native_px(rgb):
    g = np.abs(np.diff(rgb.astype(np.int16).mean(axis=2), axis=1)).sum(axis=0).astype(float)
    best = (0.0, 4.0)
    xs = np.arange(len(g))
    for p in np.arange(3.0, 8.0, 0.05):
        c = abs(((g - g.mean()) * np.exp(-2j * np.pi * xs / p)).sum())
        if c > best[0]:
            best = (c, float(p))
    return best[1]


def largest(mask):
    h, w = mask.shape
    seen = np.zeros_like(mask, bool)
    best, best_n = [], 0
    ys, xs = np.nonzero(mask)
    for y0, x0 in zip(ys.tolist(), xs.tolist()):
        if seen[y0, x0]:
            continue
        stack = [(y0, x0)]
        seen[y0, x0] = True
        cells = []
        while stack:
            y, x = stack.pop()
            cells.append((y, x))
            for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        if len(cells) > best_n:
            best, best_n = cells, len(cells)
    out = np.zeros_like(mask)
    for y, x in best:
        out[y, x] = True
    return out


def build_clump():
    """one seamless repeat of the stand, 32×32, ground keyed out. It tiles."""
    src = np.array(Image.open(SHEET).convert('RGB'))
    cell = src[156:156 + 188, 0:189]
    h, w = cell.shape[:2]
    ys = np.clip(((np.arange(32) + 0.5) * h / 32).astype(int), 0, h - 1)
    xs = np.clip(((np.arange(32) + 0.5) * w / 32).astype(int), 0, w - 1)
    small = cell[ys][:, xs]
    rr, gg, bb = (small[:, :, i].astype(np.int16) for i in range(3))
    bg = ((bb > rr + 10) & (gg > rr + 8) & (bb > 70)) | (small.sum(axis=2) < 45)
    seam = (rr > 145) & (rr > gg + 6) & (bb > 60)          # the sheet's pink cut line
    rgb = snap(small)
    rgba = np.zeros((32, 32, 4), np.uint8)
    rgba[..., :3] = rgb
    rgba[..., 3] = np.where(bg, 0, 255)
    # close the pink seam with the leaf beside it, so the rows join
    for x in range(32):
        good = np.nonzero(~seam[:, x] & ~bg[:, x])[0]
        if not len(good):
            continue
        for y in np.nonzero(seam[:, x])[0]:
            y2 = int(good[np.argmin(np.abs(good - y))])
            rgba[y, x] = rgba[y2, x]
    os.makedirs(os.path.dirname(CLUMP), exist_ok=True)
    Image.fromarray(rgba).save(CLUMP)
    print(f'stand 32x32, opaque {(rgba[..., 3] > 0).mean():.0%}')
    return rgba


def trunk_box(clump):
    """a small box on the opaque foot, in clump pixels"""
    a = clump[..., 3] > 0
    ys, xs = np.nonzero(a)
    if not len(ys):
        return 0, 0, T, T
    foot = ys.max()
    band = ys > foot - 8
    cx = int(np.median(xs[band]))
    return max(0, cx - 5), max(0, foot - 7), 10, 8


def with_stump(x, y, step_y, short, full, extra, planted, fits):
    """a tree with another forest tree under it can stay short.
    The one in front, and any tree on its own, keeps the stump.
    If the stump will not fit, the tree is not planted: an open crown is
    never used as the front of a stand."""
    if (x, y + step_y) in planted:
        return short, y
    foot = y + extra
    if fits(x, foot, full):
        return full, foot
    return None


def sprite_in_zone(left, top, w, h, zone):
    """the whole picture sits on forest ground, so it cannot cover a building"""
    if w <= 0 or h <= 0:
        return False
    x0, y0 = int(left) // T, int(top) // T
    x1 = int(left + w - 1) // T
    y1 = int(top + h - 1) // T
    if x0 < 0 or y0 < 0 or y1 >= zone.shape[0] or x1 >= zone.shape[1]:
        return False
    return bool(zone[y0:y1 + 1, x0:x1 + 1].all())


def building_rects(M):
    """the picture of each building, in pixels: (x, top, w, h).

    Tile objects are anchored on the bottom, so the roof sits above the foot.
    Plain rectangles are stored from their top."""
    bld = next(L for L in M['layers'] if L['name'] == 'buildings')
    rects = []
    for o in bld['objects']:
        w, h = int(o.get('width') or 0), int(o.get('height') or 0)
        if w < 8 or h < 8:
            continue
        top = o['y'] - h if 'gid' in o else o['y']
        rects.append((o['x'], top, w, h))
    return rects


def forest_mask(M, g, d):
    """tiles that should carry the stand"""
    MH, MW = g.shape
    tuft = (d >= 207) & (d <= 216)          # grass tufts, not the street
    grass = np.isin(g, list(GRASS)) & ((d == 0) | tuft)
    blocked = ~grass
    # two tiles of open ground around the building's picture. A gid object is
    # drawn upward from its foot, so the roof is above y, not below it.
    for x, top, w, h in building_rects(M):
        x0 = max(0, int(x) // T - 2)
        y0 = max(0, int(top) // T - 2)
        x1 = min(MW, int(math.ceil((x + w) / T)) + 2)
        y1 = min(MH, int(math.ceil((top + h) / T)) + 2)
        blocked[y0:y1, x0:x1] = True
    # one tile back from roads and walls, so the stand does not sit on the kerb
    pad = np.pad(blocked, 1, constant_values=True)
    blocked = (pad[:-2, 1:-1] | pad[2:, 1:-1] | pad[1:-1, :-2] | pad[1:-1, 2:] | blocked)

    cottage = next(o for o in next(L for L in M['layers'] if L['name'] == 'buildings')['objects'] if o.get('name') == 'Shiv Ganga')
    cx = cottage['x'] + cottage['width'] / 2
    cy = cottage['y'] + cottage['height'] / 2
    R_MID = (400 * 0.9144) / (2 * math.pi) * (T / 3)
    HALF = (40 * 0.3048) / 2 * (T / 3)
    R_IN, R_OUT = round(R_MID - HALF), round(R_MID + HALF)
    WALK = 32
    yy, xx = np.mgrid[0:MH, 0:MW]
    dist = np.hypot((xx + 0.5) * T - cx, (yy + 0.5) * T - cy)
    water = (dist >= R_IN - 8) & (dist < R_OUT + WALK + 10)
    spur = (np.abs((xx + 0.5) * T - cx) <= 28) & ((yy + 0.5) * T >= 7520) & ((yy + 0.5) * T < cy)
    # the island stays lawn: the cottage sits in the middle and the walk is the only way in
    island = dist < (R_IN - 8)
    blocked |= water | spur | island

    # in front of Rana Pratap and Ashok: the open lawn east of their street
    front = (xx >= 432) & (xx <= 464) & (yy >= 248) & (yy <= 388)
    # around Shiv Ganga and behind C'not, south of the temple lawn, north of the housing
    grove = (xx >= 250) & (xx <= 430) & (yy >= 476) & (yy <= 584)
    zone = (front | grove) & ~blocked
    print(f'forest tiles {int(zone.sum())}  (front {int((front & ~blocked).sum())}, grove {int((grove & ~blocked).sum())})')
    print(f'canal centre ({cx:.0f}, {cy:.0f}), water excluded r {R_IN:.0f}–{R_OUT + WALK:.0f}')
    return zone, (cx, cy)


def save_previews(clump, zone):
    os.makedirs('data/debug', exist_ok=True)
    big = np.array(Image.fromarray(clump).resize((clump.shape[1] * 4, clump.shape[0] * 4), Image.NEAREST))
    Image.fromarray(big).save('data/debug/forest_clump_4x.png')
    # the stand, repeated, on lawn
    ch, cw = clump.shape[:2]
    stand = np.zeros((ch * 3, cw * 4, 4), np.uint8)
    stand[..., :3] = (110, 213, 149)
    stand[..., 3] = 255
    for ty in range(3):
        for tx in range(4):
            y, x = ty * ch, tx * cw
            a = clump[..., 3:4] > 0
            stand[y:y + ch, x:x + cw, :3] = np.where(a, clump[..., :3], stand[y:y + ch, x:x + cw, :3])
    Image.fromarray(stand).resize((stand.shape[1] * 2, stand.shape[0] * 2), Image.NEAREST).save('data/debug/forest_stand.png')
    radar = np.array(Image.open('game/public/maps/radar.png').convert('RGB'))
    # radar is half the map
    paint = radar.copy()
    ys, xs = np.nonzero(zone)
    # radar is half the map, and a tile is 16 px, so each forest tile is an 8 px block
    for ty, tx in zip(ys.tolist(), xs.tolist()):
        y0, x0 = ty * 8, tx * 8
        if y0 >= paint.shape[0] or x0 >= paint.shape[1]:
            continue
        block = paint[y0:y0 + 8, x0:x0 + 8]
        paint[y0:y0 + 8, x0:x0 + 8] = (block * 0.45 + np.array([20, 90, 30]) * 0.55).astype(np.uint8)
    Image.fromarray(paint).save('data/debug/forest_plan.jpg', quality=85)
    # crops of the two places
    def crop(name, x0, y0, x1, y1):
        c = paint[y0 // 2:y1 // 2, x0 // 2:x1 // 2]
        Image.fromarray(c).resize((c.shape[1] * 2, c.shape[0] * 2), Image.NEAREST).save(f'data/debug/{name}.png')
    crop('forest_plan_front', 5600, 3900, 7800, 6400)
    crop('forest_plan_grove', 3800, 7400, 7200, 9600)


def next_gid(M):
    end = 1
    for ref in M['tilesets']:
        if ref['source'].endswith('forest.tsj'):
            return ref['firstgid'], False
        ts = json.load(open(os.path.join('tiled/tilesets', os.path.basename(ref['source']))))
        end = max(end, ref['firstgid'] + ts.get('tilecount', 1))
    return end, True


def write_tileset(clump, gid_note):
    h, w = clump.shape[:2]
    box = trunk_box(clump)
    ts = {
        'type': 'tileset', 'version': '1.10', 'tiledversion': '1.10.2', 'name': 'forest',
        'tilewidth': w, 'tileheight': h, 'tilecount': 1, 'columns': 0,
        'objectalignment': 'bottomleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': [{
            'id': 0, 'image': '../generated/forest/forest_stand.png',
            'imagewidth': w, 'imageheight': h,
            'properties': [
                {'name': 'kind', 'type': 'string', 'value': 'forest'},
                {'name': 'collision_x', 'type': 'int', 'value': box[0]},
                {'name': 'collision_y', 'type': 'int', 'value': box[1]},
                {'name': 'collision_w', 'type': 'int', 'value': box[2]},
                {'name': 'collision_h', 'type': 'int', 'value': box[3]},
            ],
        }],
    }
    json.dump(ts, open(TSJ, 'w'), indent=1)
    return box


def place(clump, zone):
    M = json.load(open(MAP))
    gid, fresh = next_gid(M)
    if fresh:
        M['tilesets'].append({'firstgid': gid, 'source': '../tilesets/forest.tsj'})
    box = write_tileset(clump, gid)
    above = next(L for L in M['layers'] if L['name'] == 'above')
    data = above['data']
    MW = above['width']
    ch, cw = clump.shape[:2]
    tw, th = cw // T, ch // T
    # which 16px cells of the stand are opaque enough to draw
    opaque = np.zeros((th, tw), bool)
    for ty in range(th):
        for tx in range(tw):
            opaque[ty, tx] = (clump[ty * T:(ty + 1) * T, tx * T:(tx + 1) * T, 3] > 0).mean() > 0.08
    # the tileset is one image, but the above layer stores one gid per map cell and the
    # converter anchors a tall image at that cell. Paint the stand by splitting it into
    # 16px tiles in a small extra tileset instead, so each cell is just its own patch.
    # (Rebuilt below as a grid of 16px images.)
    n = int(zone.sum())
    print(f'would paint {n} tiles, clump {cw}x{ch}, gid {gid}, fresh {fresh}')
    return n


def split_tiles(clump):
    """the stand as 16px tiles, transparent cells omitted"""
    ch, cw = clump.shape[:2]
    th, tw = ch // T, cw // T
    tiles = []
    for ty in range(th):
        for tx in range(tw):
            cell = clump[ty * T:(ty + 1) * T, tx * T:(tx + 1) * T]
            if (cell[..., 3] > 0).mean() < 0.05:
                tiles.append(None)
            else:
                tiles.append(cell)
    return tiles, tw


def write_grid_tileset(tiles):
    os.makedirs('tiled/generated/forest', exist_ok=True)
    used = []
    for i, cell in enumerate(tiles):
        if cell is None:
            continue
        Image.fromarray(cell).save(f'tiled/generated/forest/f_{i:02d}.png')
        used.append(i)
    entries = []
    for i in used:
        entries.append({
            'id': i,
            'image': f'../generated/forest/f_{i:02d}.png',
            'imagewidth': T, 'imageheight': T,
        })
    ts = {
        'type': 'tileset', 'version': '1.10', 'tiledversion': '1.10.2', 'name': 'forest',
        'tilewidth': T, 'tileheight': T, 'tilecount': len(entries), 'columns': 0,
        'objectalignment': 'bottomleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': entries,
    }
    json.dump(ts, open(TSJ, 'w'), indent=1)
    return used


def cut_from(src, y0, height, x0=0, width=256, step=4):
    """one tree column, teal ground keyed out, every `step` pixel, snapped to the palette"""
    cell = src[y0:y0 + height, x0:x0 + width]
    rr, gg, bb = (cell[:, :, i].astype(np.int16) for i in range(3))
    bg = ((bb > rr + 8) & (gg > rr + 4) & (bb > 50)) | (cell.sum(axis=2) < 40)
    ys = np.arange(0, height, step)
    xs = np.arange(0, width, step)
    small = np.zeros((len(ys), len(xs), 4), np.uint8)
    small[..., :3] = snap(cell[ys][:, xs])
    small[..., 3] = np.where(bg[ys][:, xs], 0, 255)
    return small


def drop_horizon(spr):
    """the first row of the sheet sits on a tan sky line. That line is not the tree."""
    r, g, b = (spr[:, :, i].astype(np.int16) for i in range(3))
    tan = (r > 100) & (r + 8 >= g) & (r > b + 12) & (g < 220)
    out = spr.copy()
    out[tan, 3] = 0
    return out


def load_trees():
    """one whole tree from art/new/forest_sheet.png, tip to base.

    The boundary sheet's repeating cut started inside the tree above, so the
    top of every crown was that tree's shadow and the bottom half was a
    different part of the drawing. The original sheet's first row is a
    complete tree with a clean tip. The front row still gets the rounded
    base from art/new/forest_boundary.png, hung under that same crown."""
    crown = np.array(Image.open('art/new/forest_sheet.png').convert('RGB'))
    # tip at y=87, one period (188). 189 keeps the every-3rd-pixel grid, 63×63.
    short = drop_horizon(cut_from(crown, 87, 189, 0, 189, 3))
    # the closed bottom is the one already fixed on the boundary sheet: the
    # rounded base that belongs to the foliage, not a second mound under it.
    base_src = np.array(Image.open(SHEET).convert('RGB'))
    base = cut_from(base_src, 588, 348, 0, 256, 4)[:, :short.shape[1]]
    full = np.concatenate([short[:54], base[60:]], 0)
    os.makedirs('tiled/generated/forest', exist_ok=True)
    Image.fromarray(short).save('tiled/generated/forest/sheet_tree.png')
    Image.fromarray(full).save('tiled/generated/forest/sheet_tree_full.png')
    h, w = short.shape[:2]
    step_y = int(h * 0.72)
    stand = np.zeros((step_y * 2 + full.shape[0], w * 4, 4), np.uint8)
    stand[..., :3] = (110, 190, 130)
    stand[..., 3] = 255
    for ty in range(3):
        spr = full if ty == 2 else short
        for tx in range(4):
            y0, x0 = ty * step_y, tx * w
            m = spr[..., 3:4] > 0
            sub = stand[y0:y0 + spr.shape[0], x0:x0 + w]
            stand[y0:y0 + spr.shape[0], x0:x0 + w] = np.where(m, spr, sub)
    Image.fromarray(stand).resize((stand.shape[1] * 2, stand.shape[0] * 2), Image.NEAREST).save('data/debug/forest_repeat.png')
    print('tree', short.shape[1], short.shape[0], 'full', full.shape[1], full.shape[0])
    return [short, full]


def write_tree_tileset(trees):
    entries = []
    for i, t in enumerate(trees):
        entries.append({
            'id': i,
            'image': '../generated/forest/sheet_tree.png' if i == 0 else '../generated/forest/sheet_tree_full.png',
            'imagewidth': t.shape[1], 'imageheight': t.shape[0],
        })
    json.dump({
        'type': 'tileset', 'version': '1.10', 'tiledversion': '1.10.2', 'name': 'forest',
        'tilewidth': trees[0].shape[1], 'tileheight': trees[0].shape[0], 'tilecount': len(entries),
        'columns': 0, 'objectalignment': 'bottomleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': entries,
    }, open(TSJ, 'w'), indent=1)


def place_cnot(M):
    """straight rows on the lawn either side of the road up to Connaught.
    The road in the middle stays open, and a tree is not placed if its picture would cross it."""
    boxes = [(5455, 7695, 500, 436), (5511, 8227, 444, 214)]
    g = np.array(next(L['data'] for L in M['layers'] if L['name'] == 'ground'), np.uint32).reshape(M['height'], M['width']) & 0x1FFFFFFF
    d = np.array(next(L['data'] for L in M['layers'] if L['name'] == 'decor'), np.uint32).reshape(M['height'], M['width']) & 0x1FFFFFFF
    tuft = set(range(207, 217))

    def grass(tx, ty):
        if not (0 <= ty < g.shape[0] and 0 <= tx < g.shape[1]):
            return False
        if int(g[ty, tx]) not in GRASS:
            return False
        dec = int(d[ty, tx])
        return dec == 0 or dec in tuft

    def in_box(cx, cy):
        return any(x <= cx <= x + w and y <= cy <= y + h for x, y, w, h in boxes)

    def on_grass(x, foot, w, h):
        top = foot - h
        for ty in range(int(top) // T, int(foot - 1) // T + 1):
            for tx in range(int(x) // T, int(x + w - 1) // T + 1):
                if not grass(tx, ty):
                    return False
        # the same two-tile gap the rest of the forest keeps around a building
        for bx, by, bw, bh in building_rects(M):
            if not (x + w < bx - 2 * T or x > bx + bw + 2 * T or foot < by - 2 * T or top > by + bh + 2 * T):
                return False
        return True

    # the road between the two lawns: old trees come off it, new ones are not planted on it
    road = (5455, 8131, 500, 96)

    def overlaps(ox, oy, ow, oh, region, foot=True):
        x, y, w, h = region
        top = oy - oh if foot else oy
        bottom = oy if foot else oy + oh
        return not (ox + ow < x or ox > x + w or bottom < y or top > y + h)

    props = next(L for L in M['layers'] if L['name'] == 'props')
    kept = []
    old = 0
    for o in props['objects']:
        if 'gid' in o:
            ow, oh = o.get('width') or 16, o.get('height') or 16
            treeish = o.get('name') == 'tree' or (o.get('name') == 'bty:hostels' and ow >= 40)
            on_lawn = any(overlaps(o['x'], o['y'], ow, oh, b) for b in boxes)
            on_road = overlaps(o['x'], o['y'], ow, oh, road)
            if (o.get('name') == 'forest' and on_lawn) or (treeish and (on_lawn or on_road)):
                old += 1
                continue
        kept.append(o)
    props['objects'] = kept
    above = next(L for L in M['layers'] if L['name'] == 'above')
    adata = above['data']
    AW = above['width']
    crowns = 0
    for x, y, w, h in list(boxes) + [road]:
        for ty in range(y // T, (y + h) // T + 1):
            for tx in range(x // T, (x + w) // T + 1):
                if 0 <= ty < above['height'] and 0 <= tx < AW and adata[ty * AW + tx] & 0x1FFFFFFF:
                    adata[ty * AW + tx] = 0
                    crowns += 1
    above['data'] = adata
    shadows = next(L for L in M['layers'] if L['name'] == 'shadows')
    def shadow_in(o):
        if (o.get('width') or 0) < 20:
            return False
        ow, oh = o.get('width') or 16, o.get('height') or 16
        return any(overlaps(o['x'], o['y'], ow, oh, b, foot=False) for b in boxes) or overlaps(o['x'], o['y'], ow, oh, road, foot=False)
    shadows['objects'] = [o for o in shadows['objects'] if not shadow_in(o)]

    trees = load_trees()
    gid = next(t['firstgid'] for t in M['tilesets'] if str(t.get('source', '')).endswith('forest.tsj'))
    short, full = trees
    step_x, step_y = short.shape[1], int(short.shape[0] * 0.72)
    extra = full.shape[0] - short.shape[0]
    spots = []
    # the same grid the rest of the forest uses, so the rows stay straight
    y = short.shape[0]
    while y < M['height'] * T:
        x = short.shape[1]
        while x < M['width'] * T:
            if in_box(x, y):
                spots.append((x, y))
            x += step_x
        y += step_y
    have = set(spots)
    oid = M['nextobjectid']
    placed = full_n = 0
    covered = np.zeros_like(g, bool)
    planted = set()
    def fits(cx, foot, spr):
        return on_grass(int(cx - spr.shape[1] // 2), foot, spr.shape[1], spr.shape[0])
    for x, y in sorted(spots, key=lambda p: -p[1]):
        if not fits(x, y, short):
            continue
        picked = with_stump(x, y, step_y, short, full, extra, planted, fits)
        if picked is None:
            continue
        spr, foot = picked
        planted.add((x, y))
        left = int(x - spr.shape[1] // 2)
        props['objects'].append({
            'id': oid, 'name': 'forest', 'type': 'prop', 'gid': gid if spr is short else gid + 1,
            'x': left, 'y': int(foot),
            'width': int(spr.shape[1]), 'height': int(spr.shape[0]),
            'rotation': 0, 'visible': True,
        })
        oid += 1
        placed += 1
        full_n += spr is full
        top = foot - spr.shape[0]
        for ty in range(int(top) // T, int(foot - 1) // T + 1):
            for tx in range(left // T, (left + spr.shape[1] - 1) // T + 1):
                if grass(tx, ty):
                    covered[ty, tx] = True
    coll = next(L for L in M['layers'] if L['name'] == 'collision')
    def inside(o):
        return any(b[0] <= o['x'] and o['x'] + o['width'] <= b[0] + b[2]
                   and b[1] <= o['y'] and o['y'] + o.get('height', T) <= b[1] + b[3] for b in boxes)
    coll['objects'] = [o for o in coll['objects'] if not (o.get('name') == 'forest' and inside(o))]
    walls = 0
    for ty in range(covered.shape[0]):
        tx = 0
        while tx < covered.shape[1]:
            if not covered[ty, tx]:
                tx += 1
                continue
            x0 = tx
            while tx < covered.shape[1] and covered[ty, tx]:
                tx += 1
            coll['objects'].append({'id': oid, 'name': 'forest', 'type': 'collision',
                                     'x': x0 * T, 'y': ty * T, 'width': (tx - x0) * T, 'height': T,
                                     'rotation': 0, 'visible': True})
            oid += 1
            walls += 1
    M['nextobjectid'] = oid
    print(f'connaught rows: {placed} trees, {full_n} with a base, removed {old} old trees, {crowns} crowns, {walls} solid rows')


def place_marked(M):
    """a thick stand on the marked lawns. Trees and buildings already there come out.
    The road along the edge stays, and a tree is not placed if its picture would cross it."""
    boxes = [
        (6469, 4283, 574, 180), (6426, 3660, 27, 1), (6189, 3195, 278, 469),
        # 2026-12-13 temple / canal gap stands (same global 63×45 grid → continuous with neighbours)
        (4772, 7305, 322, 364),
        (4138, 7957, 792, 163),
        (4803, 7668, 508, 477),
        (4878, 7878, 441, 460),
        (4560, 7953, 331, 171),
        # temple walls L / R / S (user GOD; S extended south so a grid row+stump fits and joins the band)
        (4199, 7432, 196, 582),
        (4779, 7436, 50, 582),  # clipped east of temple wall (was 4674×155)
        (4398, 7956, 269, 130),  # user 67px — grown to reach foot y=8073 on the 45px grid
    ]
    KEEP_BUILDINGS = {
        'saraswati-temple', 'saraswati-entrance',
        'Shiv Ganga', 'Vyas Bhawan', 'Akshay', 'Med-C', "C'not",
    }
    g = np.array(next(L['data'] for L in M['layers'] if L['name'] == 'ground'), np.uint32).reshape(M['height'], M['width']) & 0x1FFFFFFF
    d = np.array(next(L['data'] for L in M['layers'] if L['name'] == 'decor'), np.uint32).reshape(M['height'], M['width']) & 0x1FFFFFFF
    tuft = set(range(207, 217))

    def grass(tx, ty):
        if not (0 <= ty < g.shape[0] and 0 <= tx < g.shape[1]):
            return False
        if int(g[ty, tx]) not in GRASS:
            return False
        dec = int(d[ty, tx])
        return dec == 0 or dec in tuft

    def in_box(cx, cy):
        return any(x <= cx <= x + w and y <= cy <= y + h for x, y, w, h in boxes)

    def hits(ox, oy, ow, oh, foot=True):
        top = oy - oh if foot else oy
        bottom = oy if foot else oy + oh
        return any(not (ox + ow < x or ox > x + w or bottom < y or top > y + h) for x, y, w, h in boxes)

    bld = next(L for L in M['layers'] if L['name'] == 'buildings')
    kept, houses = [], 0
    for o in bld['objects']:
        if o.get('name') in KEEP_BUILDINGS or (o.get('name') or '').startswith('saraswati'):
            kept.append(o)
            continue
        w, h = int(o.get('width') or 0), int(o.get('height') or 0)
        if w >= 8 and h >= 8:
            top = o['y'] - h if 'gid' in o else o['y']
            if hits(o['x'], top, w, h, foot=False):
                houses += 1
                continue
        kept.append(o)
    bld['objects'] = kept

    props = next(L for L in M['layers'] if L['name'] == 'props')
    kept, old = [], 0
    for o in props['objects']:
        if 'gid' in o:
            ow, oh = o.get('width') or 16, o.get('height') or 16
            treeish = o.get('name') == 'tree' or (o.get('name') == 'bty:hostels' and ow >= 40)
            # foot or mid-picture in a box (full-tree stumps often sit just past the box edge)
            centre = in_box(o['x'] + ow / 2, o['y']) or in_box(o['x'] + ow / 2, o['y'] - oh / 2)
            if (o.get('name') == 'forest' and centre) or (treeish and hits(o['x'], o['y'], ow, oh)):
                old += 1
                continue
        kept.append(o)
    props['objects'] = kept

    above = next(L for L in M['layers'] if L['name'] == 'above')
    adata, AW, crowns = above['data'], above['width'], 0
    for x, y, w, h in boxes:
        for ty in range(y // T, (y + max(h, 1)) // T + 1):
            for tx in range(x // T, (x + w) // T + 1):
                if 0 <= ty < above['height'] and 0 <= tx < AW and adata[ty * AW + tx] & 0x1FFFFFFF:
                    adata[ty * AW + tx] = 0
                    crowns += 1
    above['data'] = adata
    shadows = next(L for L in M['layers'] if L['name'] == 'shadows')
    shadows['objects'] = [o for o in shadows['objects']
                          if not ((o.get('width') or 0) >= 20 and hits(o['x'], o['y'], o.get('width') or 16, o.get('height') or 16, foot=False))]

    trees = load_trees()
    gid = next(t['firstgid'] for t in M['tilesets'] if str(t.get('source', '')).endswith('forest.tsj'))
    short, full = trees
    step_x, step_y = short.shape[1], int(short.shape[0] * 0.72)
    extra = full.shape[0] - short.shape[0]
    rects = building_rects(M)

    # Saraswati temple/entrance are T-shaped stamps: the AABB would swallow the side
    # lawns. Block only collision-solid tiles (1-tile pad) so forest can hug the walls
    # and meet the neighbouring marked stands on the same 63×45 grid.
    MASK_NAMES = {'saraswati-temple', 'saraswati-entrance'}
    MASK_COLL = {
        'saraswati-temple': 'tiled/stamps/saraswati_temple_collision.png',
        'saraswati-entrance': 'tiled/stamps/saraswati_entrance_collision.png',
    }
    skip_aabb = set()
    mask_blocked = np.zeros_like(g, bool)
    for o in bld['objects']:
        name = o.get('name')
        if name not in MASK_NAMES or 'gid' not in o:
            continue
        ow, oh = int(o.get('width') or 0), int(o.get('height') or 0)
        top = int(o['y'] - oh)
        left = int(o['x'])
        skip_aabb.add((left, top, ow, oh))
        cpath = MASK_COLL.get(name)
        if not cpath or not os.path.exists(cpath):
            continue
        cm = np.array(Image.open(cpath).convert('RGBA'))[..., 3] > 0
        if cm.shape != (oh, ow):
            cm = np.array(
                Image.fromarray(cm.astype(np.uint8) * 255).resize((ow, oh), Image.NEAREST)
            ) > 0
        # tile-res solid map only (no dilate) so side stands can sit against the walls
        ys, xs = np.where(cm)
        for py, px in zip(ys, xs):
            tx, ty = (left + int(px)) // T, (top + int(py)) // T
            if 0 <= ty < mask_blocked.shape[0] and 0 <= tx < mask_blocked.shape[1]:
                mask_blocked[ty, tx] = True
    print(f'temple/entrance mask tiles blocked: {int(mask_blocked.sum())}')

    def on_grass(x, foot, w, h):
        top = foot - h
        for ty in range(int(top) // T, int(foot - 1) // T + 1):
            for tx in range(int(x) // T, int(x + w - 1) // T + 1):
                if not grass(tx, ty):
                    return False
                if mask_blocked[ty, tx]:
                    return False
        for bx, by, bw, bh in rects:
            if (int(bx), int(by), int(bw), int(bh)) in skip_aabb:
                continue
            if not (x + w < bx - 2 * T or x > bx + bw + 2 * T or foot < by - 2 * T or top > by + bh + 2 * T):
                return False
        return True

    spots = []
    y = short.shape[0]
    while y < M['height'] * T:
        x = short.shape[1]
        while x < M['width'] * T:
            if in_box(x, y):
                spots.append((x, y))
            x += step_x
        y += step_y
    have = set(spots)
    oid = M['nextobjectid']
    placed = full_n = 0
    covered = np.zeros_like(g, bool)
    planted = set()
    def fits(cx, foot, spr):
        return on_grass(int(cx - spr.shape[1] // 2), foot, spr.shape[1], spr.shape[0])
    for x, y in sorted(spots, key=lambda p: -p[1]):
        if not fits(x, y, short):
            continue
        picked = with_stump(x, y, step_y, short, full, extra, planted, fits)
        if picked is None:
            continue
        spr, foot = picked
        planted.add((x, y))
        left = int(x - spr.shape[1] // 2)
        props['objects'].append({
            'id': oid, 'name': 'forest', 'type': 'prop', 'gid': gid if spr is short else gid + 1,
            'x': left, 'y': int(foot),
            'width': int(spr.shape[1]), 'height': int(spr.shape[0]),
            'rotation': 0, 'visible': True,
        })
        oid += 1
        placed += 1
        full_n += spr is full
        top = foot - spr.shape[0]
        for ty in range(int(top) // T, int(foot - 1) // T + 1):
            for tx in range(left // T, (left + spr.shape[1] - 1) // T + 1):
                if grass(tx, ty) and in_box((tx + 0.5) * T, (ty + 0.5) * T):
                    covered[ty, tx] = True
    coll = next(L for L in M['layers'] if L['name'] == 'collision')
    def inside(o):
        return any(b[0] <= o['x'] and o['x'] + o['width'] <= b[0] + b[2]
                   and b[1] <= o['y'] and o['y'] + o.get('height', T) <= b[1] + b[3] for b in boxes)
    coll['objects'] = [o for o in coll['objects'] if not (o.get('name') == 'forest' and inside(o))]
    walls = 0
    for ty in range(covered.shape[0]):
        tx = 0
        while tx < covered.shape[1]:
            if not covered[ty, tx]:
                tx += 1
                continue
            x0 = tx
            while tx < covered.shape[1] and covered[ty, tx]:
                tx += 1
            coll['objects'].append({'id': oid, 'name': 'forest', 'type': 'collision',
                                     'x': x0 * T, 'y': ty * T, 'width': (tx - x0) * T, 'height': T,
                                     'rotation': 0, 'visible': True})
            oid += 1
            walls += 1
    M['nextobjectid'] = oid
    print(f'marked forest: {placed} trees, {full_n} with a base, removed {houses} buildings, {old} old trees, {crowns} crowns, {walls} solid rows')


def main():
    trees = load_trees()
    M = json.load(open(MAP))
    g = np.array(next(L['data'] for L in M['layers'] if L['name'] == 'ground'), np.int32).reshape(M['height'], M['width'])
    d = np.array(next(L['data'] for L in M['layers'] if L['name'] == 'decor'), np.int32).reshape(M['height'], M['width'])
    zone, centre = forest_mask(M, g, d)
    save_previews(trees[0], zone)
    if PREVIEW:
        print('preview only')
        return

    write_tree_tileset(trees)
    gid, fresh = next_gid(M)
    if fresh:
        M['tilesets'].append({'firstgid': gid, 'source': '../tilesets/forest.tsj'})
    # drop a previous pass
    props = next(L for L in M['layers'] if L['name'] == 'props')
    coll = next(L for L in M['layers'] if L['name'] == 'collision')
    props['objects'] = [o for o in props['objects'] if o.get('name') != 'forest']
    coll['objects'] = [o for o in coll['objects'] if o.get('name') != 'forest']
    # the sparse round trees that stood in these lawns; the street trees are named bty:*
    kept = []
    dropped = 0
    for o in props['objects']:
        if o.get('name') == 'tree' and 'gid' in o:
            fx = int(o['x'] + o.get('width', 0) / 2) // T
            fy = int(o['y']) // T
            if 0 <= fy < zone.shape[0] and 0 <= fx < zone.shape[1] and zone[min(fy, zone.shape[0] - 1), fx]:
                dropped += 1
                continue
        kept.append(o)
    props['objects'] = kept
    # the user's tree, repeated. Rows overlap a little so the tip of the one
    # in front covers the base of the one behind, which is how the sheet is drawn.
    tw, th = trees[0].shape[1], trees[0].shape[0]
    STEP_X, STEP_Y = tw, int(th * 0.72)
    placed = 0
    spots = []
    MH, MW_ = zone.shape
    y = th
    while y < MH * T:
        x = tw
        while x < MW_ * T:
            tx, ty_ = x // T, y // T
            if sprite_in_zone(x - tw // 2, y - th, tw, th, zone):
                spots.append((x, y, tx, ty_))
            x += STEP_X
        y += STEP_Y
    oid = M['nextobjectid']
    extra = trees[1].shape[0] - trees[0].shape[0]
    full_n = 0
    planted = set()
    def fits(cx, foot, spr):
        return sprite_in_zone(int(cx - spr.shape[1] // 2), foot - spr.shape[0], spr.shape[1], spr.shape[0], zone)
    for x, y, tx, ty_ in sorted(spots, key=lambda s: -s[1]):
        # the one in front keeps the stump. A short crown is only used when
        # another forest tree is actually planted under it.
        if not fits(x, y, trees[0]):
            continue
        picked = with_stump(x, y, STEP_Y, trees[0], trees[1], extra, planted, fits)
        if picked is None:
            continue
        spr, foot = picked
        planted.add((x, y))
        props['objects'].append({
            'id': oid, 'name': 'forest', 'type': 'prop', 'gid': gid if spr is trees[0] else gid + 1,
            'x': int(x - spr.shape[1] // 2), 'y': int(foot),
            'width': int(spr.shape[1]), 'height': int(spr.shape[0]),
            'rotation': 0, 'visible': True,
        })
        oid += 1
        placed += 1
        full_n += spr is trees[1]
    walls = 0
    for ty in range(MH):
        tx = 0
        while tx < MW_:
            if not zone[ty, tx]:
                tx += 1
                continue
            x0 = tx
            while tx < MW_ and zone[ty, tx]:
                tx += 1
            coll['objects'].append({'id': oid, 'name': 'forest', 'type': 'collision',
                                     'x': x0 * T, 'y': ty * T, 'width': (tx - x0) * T, 'height': T,
                                     'rotation': 0, 'visible': True})
            oid += 1
            walls += 1
    M['nextobjectid'] = oid
    # old tree crowns are single tiles on the above layer, and they draw over the forest
    above = next(L for L in M['layers'] if L['name'] == 'above')
    adata = above['data']
    AW = above['width']
    cleared_can = 0
    canopy = []
    def wipe(tx, ty):
        nonlocal cleared_can
        if not (0 <= ty < above['height'] and 0 <= tx < AW):
            return
        i = ty * AW + tx
        if adata[i] & 0x1FFFFFFF:
            adata[i] = 0
            cleared_can += 1
            canopy.append((tx, ty))
    for o in props['objects']:
        if o.get('name') != 'forest':
            continue
        top = o['y'] - o['height']
        for ty in range(max(0, int(top) // T), min(above['height'], int(o['y']) // T + 1)):
            for tx in range(max(0, int(o['x']) // T), min(AW, int(o['x'] + o['width']) // T + 1)):
                wipe(tx, ty)
    # the patch the user marked, including a crown whose tile sits just under the trees
    bx, by, bw, bh = 4311, 8880, 275, 185
    for ty in range(by // T, (by + bh) // T + 1):
        for tx in range(bx // T, (bx + bw) // T + 1):
            wipe(tx, ty)
    above['data'] = adata
    # the trunk and the shadow that belonged to those crowns
    def hits_box(ox, oy, ow, oh, foot=True):
        top = oy - oh if foot else oy
        return not (ox + ow < bx or ox > bx + bw or oy < by or top > by + bh)
    def hits_canopy(ox, oy, ow, oh):
        cx, cy = ox + ow / 2, oy
        for tx, ty in canopy:
            if abs(cx - (tx * T + 8)) < 36 and 0 <= (ty * T + 16) - cy <= 48:
                return True
        return False
    before = len(props['objects'])
    props['objects'] = [o for o in props['objects']
                        if o.get('name') == 'forest' or 'gid' not in o
                        or not (hits_box(o['x'], o['y'], o.get('width') or 16, o.get('height') or 16)
                                or hits_canopy(o['x'], o['y'], o.get('width') or 16, o.get('height') or 16))]
    dropped_props = before - len(props['objects'])
    shadows = next(L for L in M['layers'] if L['name'] == 'shadows')
    before_s = len(shadows['objects'])
    shadows['objects'] = [o for o in shadows['objects']
                          if not hits_box(o['x'], o['y'], o.get('width') or 16, o.get('height') or 16, foot=False)]
    dropped_sh = before_s - len(shadows['objects'])
    place_cnot(M)
    place_marked(M)
    stamp = __import__('datetime').datetime.now().strftime('%H%M')
    backup = f'tiled/maps/phase1.backup-{stamp}-forest.tmj'
    shutil.copy(MAP, backup)
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print(f'placed {placed} repeated trees, {full_n} with a full base, {walls} solid rows, removed {dropped} old lawn trees')
    print(f'cleared {cleared_can} old crowns, {dropped_props} trunks, {dropped_sh} shadows')
    print('backup', backup, 'gid', gid)


if __name__ == '__main__':
    if '--cnot' in sys.argv:
        M = json.load(open(MAP))
        place_cnot(M)
        stamp = __import__('datetime').datetime.now().strftime('%H%M')
        backup = f'tiled/maps/phase1.backup-{stamp}-cnot.tmj'
        shutil.copy(MAP, backup)
        json.dump(M, open(MAP, 'w'), separators=(',', ':'))
        print('backup', backup)
    elif '--marked' in sys.argv:
        M = json.load(open(MAP))
        place_marked(M)
        stamp = __import__('datetime').datetime.now().strftime('%H%M')
        backup = f'tiled/maps/phase1.backup-{stamp}-marked.tmj'
        shutil.copy(MAP, backup)
        json.dump(M, open(MAP, 'w'), separators=(',', ':'))
        print('backup', backup)
    else:
        main()
