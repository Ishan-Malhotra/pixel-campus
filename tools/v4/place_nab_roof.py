"""Place the user's NAB west green-roof art inside the west NAB outline.

  python3 tools/v4/place_nab_roof.py
  python3 tools/v4/tiled_to_game.py tiled/maps/phase1.tmj

GOD 1 4295 4830 198×297 / tile 268 301 13×20 — approx box on the west wing.
Art is art/pieces/nab_west_roof.png (never overwritten). Sampled on a 2 px grid,
nearest-neighbour to the tile box (208×320 at 4288,4816), palette-snapped.

The same stamp is flipped left-right and placed on the east wing so its outer
edge meets the inner edge of the right hedge (tile col 299, x=4784). The
courtyard stays inside that hedge.

Also re-attaches the OSM nab_outline stamps if they are missing from the live map
(those assets live in tiled/generated/nab/ + nab_outline.tsj).

Does not rerun blueprint, beautify, or extend.
"""
import json, os, shutil, sys
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tiled_kit

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

SRC = 'art/pieces/nab_west_roof.png'
STAMP = 'tiled/generated/nab/nab_west_roof.png'
COLL = 'tiled/generated/nab/nab_west_roof_collision.png'
TILESET = 'tiled/tilesets/nab_west_roof.tsj'
EAST_STAMP = 'tiled/generated/nab/nab_east_roof.png'
EAST_COLL = 'tiled/generated/nab/nab_east_roof_collision.png'
EAST_TILESET = 'tiled/tilesets/nab_east_roof.tsj'
OUTLINE_TS = 'tiled/tilesets/nab_outline.tsj'
OUTLINES = 'data/nab_outlines.json'
MAP = 'tiled/maps/phase1.tmj'
T = 16
# tile 268 301 13×20 — the user's measured box (GOD was approx)
OX, OY, NW, NH = 268 * T, 301 * T, 13 * T, 20 * T   # 4288, 4816, 208, 320
# East wing, same row. The west stamp starts on the inner edge of the left hedge
# (tile col 267, x=4288). The mirror ends on the inner edge of the right hedge
# (tile col 299, x=4784), so the courtyard stays inside that hedge.
EX, EY = 4784 - NW, OY   # 4576, 4816
STEP = 2
PAL = np.array(tiled_kit.PAL_IMG.getpalette()[:384], np.int32).reshape(-1, 3)


def walkable_mask(rgb):
    """Bright lawn / dirt / stone pads are open. Dense shrubs, trees, wall, rail block."""
    r, g, b = rgb[:, :, 0].astype(int), rgb[:, :, 1].astype(int), rgb[:, :, 2].astype(int)
    lawn = (g >= 150) & (g > r + 25) & (g > b + 25) & (g < 230)
    dirt = (r > 130) & (g > 100) & (b < 160) & (np.abs(r - g) < 55) & (r > b + 15) & (g < 180)
    stone = (np.abs(r - g) <= 25) & (np.abs(g - b) <= 25) & (r > 90) & (r < 200) & (g < 180)
    return lawn | dirt | stone


def snap_rgb(rgb):
    flat = rgb.reshape(-1, 3).astype(np.int32)
    idx = np.argmin(((flat[:, None, :] - PAL[None, :, :]) ** 2).sum(2), 1)
    return PAL[idx].reshape(rgb.shape).astype(np.uint8)


def build_stamp():
    src = np.array(Image.open(SRC).convert('RGB'))
    sampled = src[STEP // 2::STEP, STEP // 2::STEP]
    im = Image.fromarray(sampled).resize((NW, NH), Image.NEAREST)
    snapped = snap_rgb(np.array(im))
    rgba = np.dstack([snapped, np.full((NH, NW), 255, np.uint8)])
    walk = walkable_mask(snapped)
    coll = np.zeros((NH, NW, 4), np.uint8)
    solid = ~walk
    coll[:, :, :3][solid] = (255, 255, 255)
    coll[:, :, 3] = np.where(solid, 255, 0)
    os.makedirs(os.path.dirname(STAMP), exist_ok=True)
    Image.fromarray(rgba).save(STAMP)
    Image.fromarray(coll).save(COLL)
    Image.fromarray(rgba[:, ::-1].copy()).save(EAST_STAMP)
    Image.fromarray(coll[:, ::-1].copy()).save(EAST_COLL)
    off = {tuple(int(v) for v in c) for c in snapped.reshape(-1, 3)} - {
        tuple(int(v) for v in c) for c in PAL}
    if off:
        raise SystemExit(f'stamp has {len(off)} colours outside the palette')
    return rgba, int(walk.sum()), int(solid.sum())


def next_firstgid(M):
    end = 1
    for ref in M['tilesets']:
        path = os.path.normpath(os.path.join('tiled/maps', ref['source']))
        ts = json.load(open(path))
        end = max(end, ref['firstgid'] + ts.get('tilecount', 1))
    return end


def ensure_nab_outlines(M, bld):
    """Put the OSM wall-ring stamps back if another edit dropped them."""
    if not os.path.exists(OUTLINE_TS) or not os.path.exists(OUTLINES):
        print('nab outlines missing on disk — skip restore')
        return M
    have = False
    for o in bld['objects']:
        props = {p['name']: p['value'] for p in o.get('properties') or []}
        if props.get('type') == 'stamp:nab_outline':
            have = True
            break
    # drop beige nab slots either way
    keep = []
    for o in bld['objects']:
        props = {p['name']: p['value'] for p in o.get('properties') or []}
        if props.get('type') == 'nab' and 'gid' not in o:
            continue
        if props.get('type') == 'stamp:nab_outline':
            continue
        if o.get('name') in ('New Academic Block', 'NAB') and props.get('type', '').startswith('stamp:nab'):
            continue
        keep.append(o)
    bld['objects'] = keep

    M['tilesets'] = [r for r in M['tilesets'] if not r['source'].endswith('nab_outline.tsj')]
    first = next_firstgid(M)
    M['tilesets'].append({'firstgid': first, 'source': '../tilesets/nab_outline.tsj'})
    placed = json.load(open(OUTLINES))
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
    print(f"nab outlines restored firstgid {first} (were {'present' if have else 'missing'})")
    return M


def main():
    sp, n_walk, n_solid = build_stamp()
    print(f'stamp {NW}x{NH} at ({OX}, {OY}) walk {n_walk}px solid {n_solid}px')

    backup = 'tiled/maps/phase1.backup-2251-nab-east-mirror.tmj'
    if not os.path.exists(backup):
        shutil.copy2(MAP, backup)
        print('backup', backup)

    M = json.load(open(MAP))
    assert (M['width'], M['height']) == (612, 774), (M['width'], M['height'])
    bld = next(L for L in M['layers'] if L['name'] == 'buildings')
    M = ensure_nab_outlines(M, bld)

    # roof tileset
    M['tilesets'] = [r for r in M['tilesets'] if not r['source'].endswith('nab_west_roof.tsj')]
    first = next_firstgid(M)
    json.dump({
        'type': 'tileset', 'version': '1.10', 'tiledversion': '1.10.2',
        'name': 'nab_west_roof', 'tilewidth': NW, 'tileheight': NH,
        'tilecount': 1, 'columns': 0, 'margin': 0, 'spacing': 0,
        'objectalignment': 'bottomleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': [{
            'id': 0,
            'image': '../generated/nab/nab_west_roof.png',
            'imagewidth': NW, 'imageheight': NH,
            'properties': [
                {'name': 'stamp', 'type': 'string', 'value': 'nab_west_roof'},
                {'name': 'collision', 'type': 'file',
                 'value': '../generated/nab/nab_west_roof_collision.png'},
            ],
        }],
    }, open(TILESET, 'w'), indent=1)
    M['tilesets'].append({'firstgid': first, 'source': '../tilesets/nab_west_roof.tsj'})

    bld['objects'] = [
        o for o in bld['objects']
        if not (
            o.get('name') == 'nab-west-roof'
            or any(p.get('value') == 'stamp:nab_west_roof' for p in (o.get('properties') or []))
        )
    ]
    oid = M['nextobjectid']
    bld['objects'].append({
        'id': oid,
        'name': 'nab-west-roof',
        'type': 'building',
        'gid': first,
        'x': OX,
        'y': OY + NH,
        'width': NW,
        'height': NH,
        'rotation': 0,
        'visible': True,
        'properties': [
            {'name': 'type', 'type': 'string', 'value': 'stamp:nab_west_roof'},
            {'name': 'source', 'type': 'string', 'value': 'place_nab_roof.py'},
        ],
    })
    M['nextobjectid'] = oid + 1

    # east wing: horizontal mirror, facade toward the path
    M['tilesets'] = [r for r in M['tilesets'] if not r['source'].endswith('nab_east_roof.tsj')]
    east_gid = next_firstgid(M)
    json.dump({
        'type': 'tileset', 'version': '1.10', 'tiledversion': '1.10.2',
        'name': 'nab_east_roof', 'tilewidth': NW, 'tileheight': NH,
        'tilecount': 1, 'columns': 0, 'margin': 0, 'spacing': 0,
        'objectalignment': 'bottomleft',
        'grid': {'orientation': 'orthogonal', 'width': 1, 'height': 1},
        'tiles': [{
            'id': 0,
            'image': '../generated/nab/nab_east_roof.png',
            'imagewidth': NW, 'imageheight': NH,
            'properties': [
                {'name': 'stamp', 'type': 'string', 'value': 'nab_east_roof'},
                {'name': 'collision', 'type': 'file',
                 'value': '../generated/nab/nab_east_roof_collision.png'},
            ],
        }],
    }, open(EAST_TILESET, 'w'), indent=1)
    M['tilesets'].append({'firstgid': east_gid, 'source': '../tilesets/nab_east_roof.tsj'})
    bld['objects'] = [
        o for o in bld['objects']
        if not (
            o.get('name') == 'nab-east-roof'
            or any(p.get('value') == 'stamp:nab_east_roof' for p in (o.get('properties') or []))
        )
    ]
    oid = M['nextobjectid']
    bld['objects'].append({
        'id': oid,
        'name': 'nab-east-roof',
        'type': 'building',
        'gid': east_gid,
        'x': EX,
        'y': EY + NH,
        'width': NW,
        'height': NH,
        'rotation': 0,
        'visible': True,
        'properties': [
            {'name': 'type', 'type': 'string', 'value': 'stamp:nab_east_roof'},
            {'name': 'source', 'type': 'string', 'value': 'place_nab_roof.py'},
        ],
    })
    M['nextobjectid'] = oid + 1
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print(f'west roof gid {first}; east mirror gid {east_gid} at ({EX}, {EY}); map written')
    Image.fromarray(sp).save('data/debug/nab_west_roof_stamp.png')
    Image.fromarray(sp[:, ::-1].copy()).save('data/debug/nab_east_roof_stamp.png')


if __name__ == '__main__':
    main()
