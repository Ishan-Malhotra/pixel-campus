"""Push Shiv Ganga south of the Saraswati Temple and stretch the vertical road.

Inserts empty grass south of the temple stamp, shifts everything below that cut
south (canal, C'not road, forests, houses), extends the east vertical road
(GOD 2 corridor) through the new band, and grows the map height. Does not
plant forest — leaves a clear gap for the user.

  python3 tools/v4/push_canal_south.py

GOD refs (pre-shift):
  temple bottom ≈ 7949; canal centre (4536, 8144)
  GOD 2 road corridor 5377,7229 138×1877
  GOD 3 C'not approach 5457,8116 924×298
"""
import json, math, os, shutil
from copy import deepcopy

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
os.chdir(ROOT)

MAP = 'tiled/maps/phase1.tmj'
BACKUP = 'tiled/maps/phase1.backup-1225-push-canal.tmj'
T = 16
# Just below saraswati-temple stamp bottom (4304,7304 467×645 → y=7949).
CUT_TY = 497                      # y = 7952
DY_TILES = 22                     # 352 px — room for a forest line above the canal
DY = DY_TILES * T
# East vertical road corridor (GOD 2), plus a little kerb/path/hedge padding.
ROAD_TX0, ROAD_TX1 = 328, 346     # inclusive-exclusive tile cols
GRASS = 65


def layer_by_prefix(M, name):
    return next(L for L in M['layers'] if L['name'].split(' ')[0] == name)


def shift_object(o, cut_y, dy):
    """Shift an object if its centre sits on or below the cut. Gid stamps use bottom-left y."""
    h = o.get('height') or 0
    if 'gid' in o:
        top = o['y'] - h
        bottom = o['y']
        mid = (top + bottom) / 2
    else:
        top = o['y']
        bottom = o['y'] + h
        mid = (top + bottom) / 2 if h else top
    if mid >= cut_y:
        o['y'] += dy
        return True
    return False


def expand_tile_layer(data, MW, MH, cut_ty, dy_tiles, template_row_g, template_row_extra=None):
    """Return new flat tile list with dy_tiles rows inserted at cut_ty."""
    old = data
    new_h = MH + dy_tiles
    out = [0] * (MW * new_h)
    for ty in range(cut_ty):
        for tx in range(MW):
            out[ty * MW + tx] = old[ty * MW + tx]
    for i in range(dy_tiles):
        ty = cut_ty + i
        for tx in range(MW):
            if ROAD_TX0 <= tx < ROAD_TX1 and template_row_g is not None:
                # cycle a short run of template rows for slight variety
                src = template_row_g[i % len(template_row_g)]
                out[ty * MW + tx] = src[tx - ROAD_TX0]
            else:
                out[ty * MW + tx] = GRASS if template_row_extra is None else GRASS
    for ty in range(cut_ty, MH):
        nty = ty + dy_tiles
        for tx in range(MW):
            out[nty * MW + tx] = old[ty * MW + tx]
    return out, new_h


def main():
    if not os.path.exists(BACKUP):
        shutil.copy2(MAP, BACKUP)
        print('backup', BACKUP)

    M = json.load(open(MAP))
    assert (M['width'], M['height']) == (612, 774), (M['width'], M['height'])
    MW, MH = M['width'], M['height']
    cut_y = CUT_TY * T
    print(f'insert {DY_TILES} tiles ({DY}px) at y={cut_y} (ty={CUT_TY})')

    ground = layer_by_prefix(M, 'ground')
    decor = layer_by_prefix(M, 'decor')
    above = layer_by_prefix(M, 'above')
    g = ground['data']
    d = decor['data']
    a = above['data']

    # Road corridor templates from the rows just above the cut (clean vertical stretch).
    tmpl_g, tmpl_d, tmpl_a = [], [], []
    for ty in range(CUT_TY - 4, CUT_TY):
        tmpl_g.append([g[ty * MW + tx] for tx in range(ROAD_TX0, ROAD_TX1)])
        tmpl_d.append([d[ty * MW + tx] for tx in range(ROAD_TX0, ROAD_TX1)])
        tmpl_a.append([a[ty * MW + tx] for tx in range(ROAD_TX0, ROAD_TX1)])

    new_g, new_h = expand_tile_layer(g, MW, MH, CUT_TY, DY_TILES, tmpl_g)
    # decor/above: grass band is empty except road corridor decor
    new_d = [0] * (MW * new_h)
    new_a = [0] * (MW * new_h)
    for ty in range(CUT_TY):
        for tx in range(MW):
            new_d[ty * MW + tx] = d[ty * MW + tx]
            new_a[ty * MW + tx] = a[ty * MW + tx]
    for i in range(DY_TILES):
        ty = CUT_TY + i
        src_d = tmpl_d[i % len(tmpl_d)]
        src_a = tmpl_a[i % len(tmpl_a)]
        for tx in range(MW):
            if ROAD_TX0 <= tx < ROAD_TX1:
                new_d[ty * MW + tx] = src_d[tx - ROAD_TX0]
                new_a[ty * MW + tx] = src_a[tx - ROAD_TX0]
            else:
                new_d[ty * MW + tx] = 0
                new_a[ty * MW + tx] = 0
    for ty in range(CUT_TY, MH):
        nty = ty + DY_TILES
        for tx in range(MW):
            new_d[nty * MW + tx] = d[ty * MW + tx]
            new_a[nty * MW + tx] = a[ty * MW + tx]

    ground['data'] = new_g
    decor['data'] = new_d
    above['data'] = new_a
    for L in (ground, decor, above):
        L['height'] = new_h
        L['width'] = MW
    M['height'] = new_h

    shifted = {k: 0 for k in ('buildings', 'props', 'shadows', 'events', 'collision')}
    for name in shifted:
        L = layer_by_prefix(M, name)
        for o in L['objects']:
            if shift_object(o, cut_y, DY):
                shifted[name] += 1
        print(f'shifted {shifted[name]} {name}')

    # Canal object: update north lawn edge to the new cut (south of temple).
    props = layer_by_prefix(M, 'props')
    canal = next(o for o in props['objects'] if o.get('type') == 'canal')
    cy = canal['y']
    cx = canal['x']
    assert cy == 8144 + DY, (cy, 8144 + DY)
    r_out = next(p['value'] for p in canal['properties'] if p['name'] == 'r_out')
    for p in canal['properties']:
        if p['name'] == 'north':
            p['value'] = cut_y
    print(f'canal now ({cx}, {cy}), north water y={cy - r_out}, gap from cut={cy - r_out - cut_y}')

    # Slots south of cut
    slots = json.load(open('data/phase1_slots.json'))
    n_slots = 0
    for s in slots:
        sy = s.get('y', 0)
        # slots are in tiles
        if sy >= CUT_TY:
            s['y'] = sy + DY_TILES
            n_slots += 1
    json.dump(slots, open('data/phase1_slots.json', 'w'))
    print('shifted slots', n_slots)

    # NPCs
    npcs = json.load(open('game/public/sprites/npcs.json'))
    n_npc = 0
    for o in npcs:
        for k in ('y0', 'y1'):
            if o.get(k, -1) >= cut_y:
                o[k] += DY
                n_npc += 1
    json.dump(npcs, open('game/public/sprites/npcs.json', 'w'), indent=2)
    print('npc y fields shifted', n_npc)

    # Frame + world height
    frame = json.load(open('data/phase1_frame.json'))
    frame['h'] = new_h * T
    json.dump(frame, open('data/phase1_frame.json', 'w'))
    world = json.load(open('tiled/campus.world'))
    world['maps'][0]['height'] = new_h * T
    json.dump(world, open('tiled/campus.world', 'w'), indent=1)

    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print(f'wrote {MAP} {MW}x{new_h} ({MW * T}x{new_h * T}px)')
    print(f'temple stays; forest gap ≈ {cy - r_out - cut_y}px above canal water (no trees planted)')


if __name__ == '__main__':
    main()
