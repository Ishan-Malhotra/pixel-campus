"""NAB building boundaries from the OSM footprints, same curve procedure as the Snake Path.

The Snake Path is an OSM footway painted with thick(..., joint='curve'), turned into path
terrain, then rounded in tiled_to_game.py with SMOOTH (Gaussian blur on the corner mask).
NAB's real outlines are OSM ways w1384781374 / w1384781375 (dozens of vertices, setbacks
facing the Snake Path) — not the axis-aligned slot boxes.

This script:
  1. Projects those OSM outer rings into map pixels (same frame as blueprint).
  2. Fills each polygon, keeps a ~2-tile wall ring, and rounds that ring with SMOOTH=7.
  3. Palette-snaps a tan wall + dark edge onto the ring. Interior stays clear.
  4. Clips the north end so it starts below the Rotunda amphitheatre (blueprint rule).
  5. Places two stamps; removes the old rectangular nab_outline / beige slots.

Rooftops later should fill these same OSM polygons the same way.

  python3 tools/v4/nab_outline.py
  python3 tools/v4/tiled_to_game.py tiled/maps/phase1.tmj
"""
import json, math, os, shutil, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiled_kit

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

MAP = 'tiled/maps/phase1.tmj'
FEATS = 'data/campus_full.features.json'
FRAME = 'data/phase1_frame.json'
OUT_DIR = 'tiled/generated/nab'
TILESET = 'tiled/tilesets/nab_outline.tsj'
T = 16
SMOOTH = 7                    # same as tiled_to_game.py — how the Snake Path gets its curves
WALL = 2 * T                  # wall thickness in px
PAD = 48
WANT_WALL = (214, 196, 160)
WANT_EDGE = (120, 80, 55)

OSM = (
    {'name': 'New Academic Block', 'osm': 'w1384781374', 'file': 'nab_west'},
    {'name': 'NAB', 'osm': 'w1384781375', 'file': 'nab_east'},
)


def snap(rgb):
    pal = np.array(tiled_kit.PAL_IMG.getpalette()[:384], np.int32).reshape(-1, 3)
    d = ((pal - np.array(rgb, np.int32)) ** 2).sum(1)
    return tuple(int(v) for v in pal[int(np.argmin(d))])


WALL_C = snap(WANT_WALL)
EDGE_C = snap(WANT_EDGE)


def projector():
    fr = json.load(open(FRAME))
    th = math.radians(-fr['theta_deg'])
    cx0, cy0, rx0, ry0, ppm = fr['cx0'], fr['cy0'], fr['rx0'], fr['ry0'], fr['ppm']

    def P(p):
        x, y = p[0] - cx0, p[1] - cy0
        rx = x * math.cos(th) - y * math.sin(th)
        ry = x * math.sin(th) + y * math.cos(th)
        return (rx - rx0) * ppm, (ry - ry0) * ppm
    return P


def erode(m, n):
    a = m.copy()
    for _ in range(n):
        p = np.pad(a, 1, mode='constant')
        a = a & p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    return a


def dilate(m, n):
    a = m.copy()
    for _ in range(n):
        p = np.pad(a, 1, mode='constant')
        a = a | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    return a


def rotunda_cut_y(M):
    """First map y south of the Rotunda stamp (amphitheatre). NAB must not cover it."""
    bld = next(L for L in M['layers'] if L['name'] == 'buildings')
    rot = next(o for o in bld['objects'] if o.get('name') == 'Rotunda' and 'gid' in o)
    return int(round(rot['y']))          # tile objects are bottom-anchored; y is the bottom edge


def make_stamp(pts, cut_y):
    """OSM polygon -> smoothed wall-ring stamp. Returns (rgba, coll, origin_x, origin_y)."""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0 = int(math.floor(min(xs))) - PAD
    y0 = int(math.floor(min(ys))) - PAD
    x1 = int(math.ceil(max(xs))) + PAD
    y1 = int(math.ceil(max(ys))) + PAD
    w, h = x1 - x0, y1 - y0

    # 1) fill the OSM polygon (same geometry source as the Snake Path's OSM way)
    fill_im = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(fill_im)
    poly = [(p[0] - x0, p[1] - y0) for p in pts]
    d.polygon(poly, fill=255)
    # 2) also stroke the edge with joint='curve' — same call path-painting uses
    d.line(poly + [poly[0]], fill=255, width=WALL, joint='curve')
    fill = np.array(fill_im) > 0

    # 3) wall ring = outer fill minus an eroded core (~WALL thick)
    core = erode(fill, WALL)
    ring = fill & ~core
    # grow one pixel so the outer lip reads after blur
    ring = dilate(ring, 1)

    # 4) SMOOTH — same idea as tiled_to_game.outline(): blur then threshold
    blur = Image.fromarray((ring.astype(np.uint8) * 255)).filter(ImageFilter.GaussianBlur(SMOOTH))
    sm = np.array(blur) > 127

    # clip everything north of the Rotunda's south edge (amphitheatre)
    if cut_y is not None:
        local = cut_y - y0 + 6          # a few px clear of the arcade
        if 0 < local < h:
            sm[:local, :] = False

    # snap hard to the tile grid's feel: keep pixels, then palette paint
    rgba = np.zeros((h, w, 4), np.uint8)
    rgba[sm, :3] = WALL_C
    rgba[sm, 3] = 255
    # dark outer edge: ring pixels that touch empty
    edge = sm & ~erode(sm, 2)
    rgba[edge, :3] = EDGE_C

    # crop tight to content, pad to whole tiles (stamps occupy whole tiles)
    ys_i, xs_i = np.nonzero(rgba[..., 3])
    if len(xs_i) == 0:
        raise SystemExit('empty NAB outline after clip — check Rotunda cut')
    bx0, bx1 = int(xs_i.min()), int(xs_i.max()) + 1
    by0, by1 = int(ys_i.min()), int(ys_i.max()) + 1
    # expand to tile multiples, anchored top-left of content in map space
    map_x = x0 + bx0
    map_y = y0 + by0
    cw, ch = bx1 - bx0, by1 - by0
    tw = int(math.ceil(cw / T) * T)
    th = int(math.ceil(ch / T) * T)
    # shift origin so the stamp's top-left is on the tile grid
    map_x = (map_x // T) * T
    map_y = (map_y // T) * T
    # re-extract from full canvas with the tile-aligned origin
    sx0, sy0 = map_x - x0, map_y - y0
    canvas = np.zeros((th, tw, 4), np.uint8)
    sub = rgba[max(0, sy0):sy0 + th, max(0, sx0):sx0 + tw]
    canvas[:sub.shape[0], :sub.shape[1]] = sub
    coll = np.zeros_like(canvas)
    coll[canvas[..., 3] > 0, 3] = 255
    return canvas, coll, map_x, map_y


def next_firstgid(M):
    end = 1
    for ref in M['tilesets']:
        path = os.path.normpath(os.path.join('tiled/maps', ref['source']))
        ts = json.load(open(path))
        end = max(end, ref['firstgid'] + ts.get('tilecount', 1))
    return end


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    backup = 'tiled/maps/phase1.backup-0151-nab-osm-outline.tmj'
    if not os.path.exists(backup):
        shutil.copy2(MAP, backup)
        print('backup', backup)

    P = projector()
    feats = {f['id']: f for f in json.load(open(FEATS))['features']}
    M = json.load(open(MAP))
    cut_y = rotunda_cut_y(M)
    print(f'Rotunda south edge y={cut_y}; NAB clipped below that')

    tiles = []
    placed = []
    for i, spec in enumerate(OSM):
        f = feats[spec['osm']]
        pts = [P(p) for p in f['outer'][0]]
        rgba, coll, ox, oy = make_stamp(pts, cut_y)
        Image.fromarray(rgba).save(f"{OUT_DIR}/{spec['file']}.png")
        Image.fromarray(coll).save(f"{OUT_DIR}/{spec['file']}_collision.png")
        h, w = rgba.shape[:2]
        tiles.append({
            'id': i,
            'image': f"../generated/nab/{spec['file']}.png",
            'imagewidth': w,
            'imageheight': h,
            'properties': [
                {'name': 'stamp', 'type': 'string', 'value': spec['file']},
                {'name': 'collision', 'type': 'file',
                 'value': f"../generated/nab/{spec['file']}_collision.png"},
            ],
        })
        placed.append({**spec, 'x': ox, 'y': oy, 'w': w, 'h': h, 'outline': pts})
        print(f"{spec['file']}: stamp {w}x{h} at ({ox},{oy}), outline {len(pts)} pts, "
              f"solid {int((rgba[..., 3] > 0).sum())} px")

    json.dump({
        'type': 'tileset', 'version': '1.10', 'tiledversion': '1.10.2', 'name': 'nab_outline',
        'tilewidth': max(p['w'] for p in placed), 'tileheight': max(p['h'] for p in placed),
        'tilecount': len(tiles), 'columns': 0, 'margin': 0, 'spacing': 0,
        'objectalignment': 'bottomleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': tiles,
    }, open(TILESET, 'w'), indent=1)

    # rewrite tileset ref
    M['tilesets'] = [r for r in M['tilesets'] if not r['source'].endswith('nab_outline.tsj')]
    first = next_firstgid(M)
    M['tilesets'].append({'firstgid': first, 'source': '../tilesets/nab_outline.tsj'})

    bld = next(L for L in M['layers'] if L['name'] == 'buildings')
    keep = []
    for o in bld['objects']:
        props = {p['name']: p['value'] for p in o.get('properties') or []}
        if props.get('type') in ('nab', 'stamp:nab_outline') or (
                o.get('name') in ('New Academic Block', 'NAB') and props.get('type', '').startswith('stamp:nab')):
            continue
        if o.get('name') in ('New Academic Block', 'NAB') and 'gid' in o:
            # previous outline stamps
            if props.get('type', '').startswith('stamp:nab'):
                continue
        keep.append(o)
    bld['objects'] = keep

    oid = M['nextobjectid']
    for i, p in enumerate(placed):
        bld['objects'].append({
            'id': oid,
            'name': p['name'],
            'type': 'building',
            'gid': first + i,
            'x': p['x'],
            'y': p['y'] + p['h'],
            'width': p['w'],
            'height': p['h'],
            'rotation': 0,
            'visible': True,
            'properties': [
                {'name': 'type', 'type': 'string', 'value': 'stamp:nab_outline'},
                {'name': 'osm', 'type': 'string', 'value': p['osm']},
            ],
        })
        oid += 1
    M['nextobjectid'] = oid
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))

    # keep outline points for the rooftop step
    json.dump([{
        'name': p['name'], 'osm': p['osm'], 'x': p['x'], 'y': p['y'], 'w': p['w'], 'h': p['h'],
        'outline': [[round(x, 1), round(y, 1)] for x, y in p['outline']],
    } for p in placed], open('data/nab_outlines.json', 'w'), indent=2)

    slots = json.load(open('data/phase1_slots.json'))
    by_osm = {p['osm']: p for p in placed}
    for s in slots:
        if s.get('osm') in by_osm:
            p = by_osm[s['osm']]
            s['type'] = 'stamp:nab_outline'
            s['x'] = p['x'] // T
            s['y'] = p['y'] // T
            s['w'] = p['w'] // T
            s['h'] = p['h'] // T
    json.dump(slots, open('data/phase1_slots.json', 'w'), separators=(',', ':'))
    print(f'tileset firstgid {first}; map + data/nab_outlines.json written')


if __name__ == '__main__':
    main()
