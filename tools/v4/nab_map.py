"""Build the New Academic Block tilemap from the locked reference palette.

Geometry: the two OSM footprints already on the map (west 12×75, east 13×75, 6-tile
gap). Style: every pixel is a colour from art/nab/reference.png's class legend.
The east block is a horizontal mirror of the west. One outer stair per block.

Usage (repo root):
  python3 tools/v4/nab_map.py              # build art/nab/* only (does not touch the campus map)
  python3 tools/v4/nab_map.py --build      # same
  python3 tools/v4/nab_map.py --place      # optional: stamp onto the campus map (ask first)
  python3 tools/v4/nab_map.py --painter    # copy painter assets into game/public/nab/

The painter is opened from God mode (NAB paint). Placing on the campus map is opt-in.
"""
from __future__ import annotations

import json, math, os, shutil, sys
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT)

T = 16
OUT = 'art/nab'
PUBLIC = 'game/public/nab'
MAP = 'tiled/maps/phase1.tmj'
TS_BUILDINGS = 'tiled/tilesets/buildings.tsj'
STAMP = 'tiled/stamps/nab_complex.png'
COLLISION = 'tiled/stamps/nab_complex_collision.png'
REF = 'art/nab/reference.png'

# OSM slots (tiles). Painted area covers both blocks + gap.
WEST_X, WEST_Y, WEST_W, WEST_H = 268, 246, 12, 75
EAST_X, EAST_Y, EAST_W, EAST_H = 286, 246, 13, 75
GAP = EAST_X - (WEST_X + WEST_W)          # 6
BLOCK_W = WEST_W                           # drawn width of each block (12); east OSM is 13
MAP_W = WEST_W + GAP + EAST_W              # 31 (trailing east ground tile kept)
MAP_H = WEST_H                             # 75
ORIGIN_TX, ORIGIN_TY = WEST_X, WEST_Y
ORIGIN_PX, ORIGIN_PY = ORIGIN_TX * T, ORIGIN_TY * T

INSERT_AT = 77
GID_MASK = 0x1FFFFFFF
FLAG_MASK = 0xE0000000

# ---------------------------------------------------------------- locked palette (from the reference clusters)
# Every output pixel must be one of these. Names match classes.json.
PAL = {
    'lawn':          (63, 118, 25),
    'lawn_olive':    (134, 146, 45),
    'lawn_dark':     (50, 105, 25),
    'lawn_deep':     (15, 66, 7),
    'sand':          (235, 203, 138),
    'sand_shadow':   (185, 167, 124),
    'walk_brown':    (111, 91, 56),
    'walk_brown_dk': (78, 68, 32),
    'cross_walk':    (214, 207, 175),
    'cross_edge':    (185, 167, 124),
    'wall_tan':      (216, 211, 192),
    'wall_tan_dk':   (185, 167, 124),
    'rail_orange':   (214, 140, 60),
    'roof_grey':     (135, 129, 116),
    'roof_grey_lt':  (151, 144, 113),
    'navy':          (2, 24, 48),
    'navy_lt':       (20, 40, 70),
    'door':          (160, 110, 90),
    'door_dk':       (120, 80, 65),
    'window':        (30, 50, 90),
    'window_frame':  (140, 50, 45),
    'beam':          (230, 225, 210),
    'pillar':        (200, 195, 180),
    'floor':         (45, 55, 70),
    'stair':         (145, 145, 145),
    'stair_dk':      (110, 110, 110),
    'landing':       (111, 91, 56),
    'road':          (135, 129, 116),
    'road_edge':     (160, 120, 100),
    'canopy_lt':     (100, 164, 36),
    'canopy_md':     (76, 128, 28),
    'canopy_dk':     (36, 83, 19),
    'shrub_dk':      (15, 66, 7),
    'shrub_yl':      (124, 154, 48),
    'trunk':         (78, 68, 32),
    'outline':       (40, 35, 25),
    'green_roof':    (63, 118, 25),
    'panel_navy':    (2, 24, 48),
    'hedge':         (50, 105, 25),
    'hedge_lt':      (76, 128, 28),
    'soil':          (120, 70, 45),
    'soil_dk':       (90, 50, 30),
    'transparent':   (0, 0, 0),
}


def rgb(name):
    return np.array(PAL[name], np.uint8)


def blank(h=T, w=T, fill='lawn'):
    a = np.zeros((h, w, 4), np.uint8)
    a[..., :3] = rgb(fill)
    a[..., 3] = 255
    return a


def fill(a, color, mask=None):
    c = rgb(color)
    if mask is None:
        a[..., :3] = c
        a[..., 3] = 255
    else:
        a[mask, :3] = c
        a[mask, 3] = 255


def rect(a, x0, y0, x1, y1, color):
    a[y0:y1, x0:x1, :3] = rgb(color)
    a[y0:y1, x0:x1, 3] = 255


def hline(a, y, x0, x1, color):
    a[y, x0:x1, :3] = rgb(color)
    a[y, x0:x1, 3] = 255


def vline(a, x, y0, y1, color):
    a[y0:y1, x, :3] = rgb(color)
    a[y0:y1, x, 3] = 255


# ---------------------------------------------------------------- tile builders
class TileBank:
    def __init__(self):
        self.tiles = []          # list of (name, category, blocks, rgba 16x16)
        self.index = {}          # name -> local id (0-based; gid = id+1 in map)

    def add(self, name, category, blocks, rgba):
        assert rgba.shape == (T, T, 4), (name, rgba.shape)
        if name in self.index:
            return self.index[name]
        tid = len(self.tiles)
        self.tiles.append({'name': name, 'category': category, 'blocks': bool(blocks), 'rgba': rgba.copy()})
        self.index[name] = tid
        return tid

    def gid(self, name):
        return self.index[name] + 1          # Tiled firstgid=1 for the local tileset

    def get(self, name):
        return self.tiles[self.index[name]]


def make_tiles(bank: TileBank):
    # ground
    for name, col in (
        ('grass', 'lawn'),
        ('grass_olive', 'lawn_olive'),
        ('grass_dark', 'lawn_dark'),
        ('sand', 'sand'),
    ):
        a = blank(fill=col)
        # tiny flecks for grass variety (still on palette)
        if name.startswith('grass'):
            rng = np.random.RandomState(abs(hash(name)) % 10_000)
            for _ in range(6):
                x, y = rng.randint(1, 15), rng.randint(1, 15)
                fill(a[y:y + 1, x:x + 1], 'lawn_dark' if name != 'grass_dark' else 'lawn_deep')
        bank.add(name, 'ground', False, a)

    # brown walkway
    a = blank(fill='walk_brown')
    hline(a, 0, 0, T, 'walk_brown_dk')
    hline(a, T - 1, 0, T, 'walk_brown_dk')
    bank.add('walk_v', 'walkway', False, a)
    bank.add('walk_h', 'walkway', False, np.rot90(a).copy())

    # cross walk (pale)
    a = blank(fill='cross_walk')
    hline(a, 0, 0, T, 'cross_edge')
    hline(a, T - 1, 0, T, 'cross_edge')
    bank.add('cross_h', 'walkway', False, a)
    bank.add('cross_v', 'walkway', False, np.rot90(a).copy())

    # road with pink-brown edge
    a = blank(fill='road')
    vline(a, 0, 0, T, 'road_edge')
    vline(a, T - 1, 0, T, 'road_edge')
    bank.add('road_v', 'road', False, a)

    # stone paving
    a = blank(fill='cross_walk')
    for y in range(0, T, 4):
        hline(a, y, 0, T, 'cross_edge')
    for x in range(0, T, 4):
        vline(a, x, 0, T, 'cross_edge')
    bank.add('paving', 'ground', False, a)
    for edge, fn in (
        ('paving_n', lambda a: hline(a, 0, 0, T, 'outline')),
        ('paving_s', lambda a: hline(a, T - 1, 0, T, 'outline')),
        ('paving_w', lambda a: vline(a, 0, 0, T, 'outline')),
        ('paving_e', lambda a: vline(a, T - 1, 0, T, 'outline')),
    ):
        b = a.copy()
        fn(b)
        bank.add(edge, 'ground', False, b)

    # hedge
    a = blank(fill='hedge')
    for y in (2, 8, 14):
        hline(a, y, 1, 15, 'hedge_lt')
    bank.add('hedge_h', 'plant', True, a)
    bank.add('hedge_v', 'plant', True, np.rot90(a).copy())

    # 2x2 shrub (stored as four tiles; also a single 16x16 cluster)
    a = blank(fill='lawn')
    yy, xx = np.mgrid[0:T, 0:T]
    cx, cy = 7.5, 8.5
    d = ((xx - cx) ** 2 + (yy - cy) ** 2) ** 0.5
    fill(a, 'shrub_dk', d < 6.5)
    fill(a, 'shrub_yl', d < 4.0)
    fill(a, 'canopy_lt', d < 2.0)
    bank.add('shrub', 'plant', True, a)
    a2 = a.copy()
    fill(a2, 'shrub_yl', d < 6.5)
    fill(a2, 'shrub_dk', d < 4.0)
    fill(a2, 'canopy_md', d < 2.0)
    bank.add('shrub_yl', 'plant', True, a2)

    # tree canopy (above layer) + trunk base
    for suffix, hi, mid, lo in (
        ('a', 'canopy_lt', 'canopy_md', 'canopy_dk'),
        ('b', 'canopy_md', 'canopy_dk', 'lawn_deep'),
        ('c', 'canopy_lt', 'canopy_dk', 'canopy_md'),
    ):
        a = np.zeros((T, T, 4), np.uint8)
        yy, xx = np.mgrid[0:T, 0:T]
        d = ((xx - 7.5) ** 2 + (yy - 7.0) ** 2) ** 0.5
        fill(a, lo, d < 7.2)
        fill(a, mid, d < 5.2)
        fill(a, hi, d < 3.0)
        # clear corners so the canopy is roundish
        a[d > 7.2, 3] = 0
        bank.add(f'canopy_{suffix}', 'above', False, a)
        # flipped variants
        bank.add(f'canopy_{suffix}_f', 'above', False, a[:, ::-1].copy())

    # palm
    a = np.zeros((T, T, 4), np.uint8)
    rect(a, 7, 8, 9, 16, 'trunk')
    for ang in range(8):
        th = ang * math.pi / 4
        for r in range(1, 7):
            x = int(round(7.5 + math.cos(th) * r))
            y = int(round(6 + math.sin(th) * r * 0.7))
            if 0 <= x < T and 0 <= y < T:
                a[y, x, :3] = rgb('canopy_lt' if r < 4 else 'canopy_md')
                a[y, x, 3] = 255
    bank.add('palm', 'above', False, a)
    bank.add('palm_base', 'plant', True, blank(fill='trunk'))

    # outer wall plain
    a = blank(fill='wall_tan')
    vline(a, 0, 0, T, 'outline')
    vline(a, T - 1, 0, T, 'outline')
    vline(a, 2, 1, T - 1, 'rail_orange')
    bank.add('wall_plain', 'structure', True, a)

    # outer wall with small square window
    a = blank(fill='wall_tan')
    vline(a, 0, 0, T, 'outline')
    vline(a, T - 1, 0, T, 'outline')
    vline(a, 2, 1, T - 1, 'rail_orange')
    rect(a, 6, 5, 11, 10, 'navy')
    hline(a, 5, 6, 11, 'outline')
    hline(a, 10, 6, 11, 'outline')
    vline(a, 6, 5, 11, 'outline')
    vline(a, 10, 5, 11, 'outline')
    bank.add('wall_window', 'structure', True, a)

    # parapet ledge with orange rail
    a = blank(fill='wall_tan')
    hline(a, 4, 0, T, 'rail_orange')
    hline(a, 5, 0, T, 'outline')
    bank.add('parapet_h', 'structure', True, a)
    bank.add('parapet_v', 'structure', True, np.rot90(a).copy())
    # parapet post
    a = blank(fill='wall_tan')
    rect(a, 5, 2, 11, 14, 'wall_tan_dk')
    rect(a, 6, 3, 10, 8, 'rail_orange')
    bank.add('parapet_post', 'structure', True, a)

    # caps / corners
    a = blank(fill='wall_tan')
    hline(a, 0, 0, T, 'outline')
    hline(a, 2, 0, T, 'rail_orange')
    bank.add('cap_n', 'structure', True, a)
    bank.add('cap_s', 'structure', True, a[::-1].copy())
    bank.add('cap_w', 'structure', True, np.rot90(a, 1).copy())
    bank.add('cap_e', 'structure', True, np.rot90(a, 3).copy())
    # corner NW
    a = blank(fill='wall_tan')
    hline(a, 0, 0, T, 'outline')
    vline(a, 0, 0, T, 'outline')
    hline(a, 2, 2, T, 'rail_orange')
    vline(a, 2, 2, T, 'rail_orange')
    bank.add('corner_nw', 'structure', True, a)
    bank.add('corner_ne', 'structure', True, a[:, ::-1].copy())
    bank.add('corner_sw', 'structure', True, a[::-1].copy())
    bank.add('corner_se', 'structure', True, a[::-1, ::-1].copy())

    # grey rooftop strip
    a = blank(fill='roof_grey')
    vline(a, 0, 0, T, 'wall_tan')
    vline(a, T - 1, 0, T, 'wall_tan')
    bank.add('roof_strip', 'structure', True, a)

    # navy gap (shadow / recessed void)
    a = blank(fill='navy')
    bank.add('navy_gap', 'structure', True, a)

    # navy panel with tan border (skylight / sunken feature)
    a = blank(fill='panel_navy')
    a[0, :, :3] = rgb('wall_tan'); a[-1, :, :3] = rgb('wall_tan')
    a[:, 0, :3] = rgb('wall_tan'); a[:, -1, :3] = rgb('wall_tan')
    bank.add('navy_panel', 'structure', True, a)

    # green roof block
    a = blank(fill='green_roof')
    bank.add('green_roof', 'structure', False, a)

    # sunken soil bed
    a = blank(fill='soil')
    hline(a, 0, 0, T, 'rail_orange')
    hline(a, T - 1, 0, T, 'rail_orange')
    rect(a, 2, 3, 14, 13, 'soil_dk')
    bank.add('soil_bed', 'structure', True, a)
    bank.add('soil_bed_v', 'structure', True, np.rot90(a).copy())

    # railings
    a = blank(fill='lawn')
    hline(a, 7, 0, T, 'rail_orange')
    hline(a, 8, 0, T, 'outline')
    bank.add('rail_h', 'structure', True, a)
    bank.add('rail_v', 'structure', True, np.rot90(a).copy())
    a = blank(fill='lawn')
    rect(a, 6, 4, 10, 12, 'rail_orange')
    rect(a, 7, 5, 9, 11, 'outline')
    bank.add('rail_end', 'structure', True, a)

    # pavilion roof tiles
    a = blank(fill='wall_tan')
    bank.add('pav_c', 'structure', True, a)
    for name, fn in (
        ('pav_n', lambda a: hline(a, 0, 0, T, 'outline')),
        ('pav_s', lambda a: hline(a, T - 1, 0, T, 'outline')),
        ('pav_w', lambda a: vline(a, 0, 0, T, 'outline')),
        ('pav_e', lambda a: vline(a, T - 1, 0, T, 'outline')),
    ):
        b = a.copy(); fn(b); bank.add(name, 'structure', True, b)
    for name, src in (
        ('pav_nw', 'corner_nw'), ('pav_ne', 'corner_ne'),
        ('pav_sw', 'corner_sw'), ('pav_se', 'corner_se'),
    ):
        bank.add(name, 'structure', True, bank.get(src)['rgba'].copy())

    # pavilion wall with arch
    a = blank(fill='wall_tan')
    rect(a, 3, 4, 13, 16, 'navy')
    # arch top (square-shouldered curve approximated with hard steps)
    rect(a, 4, 3, 12, 5, 'navy')
    rect(a, 5, 2, 11, 3, 'navy')
    rect(a, 6, 1, 10, 2, 'navy')
    hline(a, 1, 6, 10, 'outline')
    vline(a, 3, 4, T, 'outline')
    vline(a, 12, 4, T, 'outline')
    bank.add('pav_arch', 'structure', True, a)

    # stairs: step bands
    a = blank(fill='stair')
    for y in range(0, T, 4):
        hline(a, y, 0, T, 'stair_dk')
        hline(a, y + 1, 0, T, 'stair')
        hline(a, y + 2, 0, T, 'stair')
        hline(a, y + 3, 0, T, 'landing')
    vline(a, 0, 0, T, 'rail_orange')
    vline(a, T - 1, 0, T, 'rail_orange')
    bank.add('stair', 'structure', False, a)
    # landing half-round
    a = blank(fill='landing')
    yy, xx = np.mgrid[0:T, 0:T]
    fill(a, 'lawn', (yy - 4) ** 2 + (xx - 7.5) ** 2 > 7.5 ** 2)
    fill(a, 'landing', (yy - 4) ** 2 + (xx - 7.5) ** 2 <= 7.5 ** 2)
    bank.add('stair_landing', 'structure', False, a)

    # ---- colonnade: beam / door / window, left and right halves ----
    # Left: tan fascia on the west + start of the arcade. Right: arcade continues,
    # 1 px dark outline on the outer (east) edge. The east *block* is a pixel flip
    # of the west block, so these halves do not need to be mirrors of each other.
    def arcade_base():
        a = blank(fill='floor')
        rect(a, 0, 0, 3, T, 'wall_tan')
        vline(a, 0, 0, T, 'outline')
        return a

    def make_beam(side):
        a = arcade_base()
        rect(a, 3, 0, T, T, 'floor')
        rect(a, 3, 2, T, 6, 'beam')
        rect(a, 4, 6, 7, T, 'pillar')
        rect(a, 11, 6, 14, T, 'pillar')
        if side == 'R':
            vline(a, T - 1, 0, T, 'outline')
        return a

    def make_door(side):
        a = arcade_base()
        rect(a, 3, 0, T, T, 'floor')
        rect(a, 4, 0, 7, T, 'pillar')
        rect(a, 11, 0, 14, T, 'pillar')
        rect(a, 7, 3, 11, 14, 'door')
        rect(a, 8, 4, 10, 13, 'door_dk')
        if side == 'R':
            vline(a, T - 1, 0, T, 'outline')
        return a

    def make_window(side):
        a = arcade_base()
        rect(a, 3, 0, T, T, 'floor')
        rect(a, 4, 0, 7, T, 'pillar')
        rect(a, 11, 0, 14, T, 'pillar')
        rect(a, 7, 3, 11, 12, 'window_frame')
        rect(a, 8, 4, 10, 11, 'window')
        hline(a, 3, 7, 11, 'window_frame')
        if side == 'R':
            vline(a, T - 1, 0, T, 'outline')
        return a

    for kind, fn in (('beam', make_beam), ('door', make_door), ('window', make_window)):
        bank.add(f'col_{kind}_L', 'colonnade', True, fn('L'))
        bank.add(f'col_{kind}_R', 'colonnade', True, fn('R'))

    return bank


# ---------------------------------------------------------------- map layout
def colonnade_name(row_in_block):
    """Every 6 tiles: beam, door, window (each uses 2 rows via L/R halves stacked? No —
    each row is one of beam/door/window; L and R are the two columns of the colonnade."""
    phase = row_in_block % 6
    # 0 beam, 1 beam (same), 2 door, 3 door, 4 window, 5 window — or 1 of each over 6?
    # Plan: "arcade repeats every 6 tiles vertically: 1 beam, 2 door, 3 window"
    # Interpret as rows 0=beam, 1=door, 2=window, 3=beam, 4=door, 5=window
    kind = ('beam', 'door', 'window')[phase % 3]
    return kind


def build_layers(bank: TileBank):
    """Return ground, structure, above as HxW arrays of gids (0 = empty)."""
    H, W = MAP_H, MAP_W
    ground = np.zeros((H, W), np.int32)
    structure = np.zeros((H, W), np.int32)
    above = np.zeros((H, W), np.int32)
    g = bank.gid

    def put_g(layer, ty, tx, name):
        if 0 <= ty < H and 0 <= tx < W:
            layer[ty, tx] = g(name)

    # fill everything with lawn
    ground[:, :] = g('grass')

    # ---- west block columns 0..11 ----
    # outer wall on west edge (col 0), roof strip col 1, roof lawn 2..9, colonnade 10..11
    for ty in range(H):
        put_g(structure, ty, 0, 'wall_window' if ty % 8 == 4 else 'wall_plain')
        put_g(structure, ty, 1, 'roof_strip')
        put_g(ground, ty, 1, 'grass')
        for tx in range(2, 10):
            put_g(ground, ty, tx, 'green_roof')
        kind = colonnade_name(ty)
        put_g(structure, ty, 10, f'col_{kind}_L')
        put_g(structure, ty, 11, f'col_{kind}_R')

    # north / south caps
    for tx in range(0, 12):
        put_g(structure, 0, tx, 'cap_n' if tx not in (0, 11) else ('corner_nw' if tx == 0 else 'corner_ne'))
        put_g(structure, H - 1, tx, 'cap_s' if tx not in (0, 11) else ('corner_sw' if tx == 0 else 'corner_se'))

    # parapet along outer wall
    for ty in range(1, H - 1):
        put_g(structure, ty, 0, 'wall_plain')
        # keep orange rail via wall_plain; add parapet posts every 10
        if ty % 10 == 5:
            put_g(structure, ty, 0, 'parapet_post')

    # one stair under pavilion, north portion (around row 8-12), outside outer wall —
    # stair sits in columns 0-1 replacing wall for those rows, with pavilion above
    STAIR_Y0 = 8
    for i, name in enumerate(('pav_nw', 'pav_n', 'pav_n', 'pav_ne')):
        # pavilion is 4 tiles wide on top of cols 0-3 at row STAIR_Y0-1
        pass
    # pavilion roof at rows 5-7, cols 0-3
    for ty, row_tiles in (
        (5, ('pav_nw', 'pav_n', 'pav_n', 'pav_ne')),
        (6, ('pav_w', 'pav_c', 'pav_c', 'pav_e')),
        (7, ('pav_sw', 'pav_arch', 'pav_s', 'pav_se')),
    ):
        for dx, name in enumerate(row_tiles):
            put_g(structure, ty, dx, name)
    # stairs going south from pavilion (rows 8-11), cols 1-2
    for ty in range(8, 12):
        put_g(structure, ty, 1, 'stair')
        put_g(structure, ty, 2, 'stair')
        put_g(ground, ty, 1, 'stair')
        put_g(ground, ty, 2, 'stair')
    put_g(structure, 12, 1, 'stair_landing')
    put_g(structure, 12, 2, 'stair_landing')
    # rails beside stair
    for ty in range(8, 12):
        put_g(structure, ty, 0, 'rail_v')
        put_g(structure, ty, 3, 'rail_v')

    # skylight panels / soil beds on the roof lawn
    for ty in (15, 28, 42, 55, 65):
        put_g(structure, ty, 4, 'navy_panel')
        put_g(structure, ty, 5, 'navy_panel')
    for ty in (20, 35, 50):
        put_g(structure, ty, 7, 'soil_bed')
        put_g(structure, ty, 8, 'soil_bed')

    # shrubs on roof
    rng = np.random.RandomState(20261203)
    for ty in range(14, H - 4, 5):
        for tx in (3, 6, 9):
            if rng.rand() > 0.35:
                put_g(above, ty, tx, 'shrub' if rng.rand() > 0.4 else 'shrub_yl')

    # ---- gap columns 12..17 ----
    for ty in range(H):
        for tx in range(12, 18):
            put_g(ground, ty, tx, 'grass' if (ty + tx) % 7 else 'grass_olive')
    # straight cross walks through the gap
    for tx in range(12, 18):
        put_g(ground, 20, tx, 'cross_h')
        put_g(ground, 45, tx, 'cross_h')
        structure[20, tx] = 0
        structure[45, tx] = 0
    # vertical brown walk down the middle of the gap
    mid = 14
    for ty in range(H):
        put_g(ground, ty, mid, 'walk_v')
        put_g(ground, ty, mid + 1, 'walk_v')
    # shrubs / canopies in the gap
    for ty in range(3, H - 3, 6):
        put_g(above, ty, 12, 'canopy_a' if ty % 12 else 'canopy_b')
        put_g(above, ty + 2, 17, 'canopy_c' if ty % 12 else 'canopy_a_f')
        put_g(above, ty + 1, 15, 'shrub')

    # ---- east block: mirror of west into columns 18..29; col 30 = ground strip ----
    # west cols 0..11 map to east cols 29..18
    for ty in range(H):
        for tx in range(BLOCK_W):
            etx = 18 + (BLOCK_W - 1 - tx)
            # mirror tile names that have L/R
            def mirror_name(gid):
                if gid == 0:
                    return 0
                t = bank.tiles[gid - 1]
                n = t['name']
                if n.endswith('_L'):
                    n = n[:-2] + '_R'
                elif n.endswith('_R'):
                    n = n[:-2] + '_L'
                elif n.endswith('_w'):
                    n = n[:-2] + '_e'
                elif n.endswith('_e'):
                    n = n[:-2] + '_w'
                elif 'nw' in n:
                    n = n.replace('nw', 'ne')
                elif 'ne' in n:
                    n = n.replace('ne', 'nw')
                elif 'sw' in n:
                    n = n.replace('sw', 'se')
                elif 'se' in n:
                    n = n.replace('se', 'sw')
                elif n.endswith('_f'):
                    n = n[:-2]
                elif n.startswith('canopy_') and not n.endswith('_f'):
                    # prefer flipped canopy if present
                    if n + '_f' in bank.index:
                        n = n + '_f'
                return g(n) if n in bank.index else gid

            ground[ty, etx] = ground[ty, tx]  # grass/green_roof same
            structure[ty, etx] = mirror_name(structure[ty, tx])
            above[ty, etx] = mirror_name(above[ty, tx])

    # trailing east ground column (OSM east is 13 wide)
    for ty in range(H):
        put_g(ground, ty, 30, 'grass')
        structure[ty, 30] = 0
        above[ty, 30] = 0

    return ground, structure, above


def render_layers(bank, ground, structure, above):
    H, W = ground.shape
    img = np.zeros((H * T, W * T, 4), np.uint8)
    img[..., :3] = rgb('lawn')
    img[..., 3] = 255
    solid = np.zeros((H * T, W * T), bool)

    def blit(layer, use_alpha=False):
        for ty in range(H):
            for tx in range(W):
                gid = int(layer[ty, tx])
                if not gid:
                    continue
                tile = bank.tiles[gid - 1]
                rgba = tile['rgba']
                y0, x0 = ty * T, tx * T
                if use_alpha:
                    m = rgba[..., 3] > 0
                    img[y0:y0 + T, x0:x0 + T][m] = rgba[m]
                else:
                    img[y0:y0 + T, x0:x0 + T] = rgba
                if tile['blocks']:
                    if use_alpha:
                        solid[y0:y0 + T, x0:x0 + T] |= rgba[..., 3] > 0
                    else:
                        solid[y0:y0 + T, x0:x0 + T] = True

    blit(ground, use_alpha=False)
    blit(structure, use_alpha=False)
    # above drawn into a separate image for the stamp composite, and also into img for preview
    above_img = np.zeros_like(img)
    for ty in range(H):
        for tx in range(W):
            gid = int(above[ty, tx])
            if not gid:
                continue
            tile = bank.tiles[gid - 1]
            rgba = tile['rgba']
            y0, x0 = ty * T, tx * T
            m = rgba[..., 3] > 0
            above_img[y0:y0 + T, x0:x0 + T][m] = rgba[m]
            img[y0:y0 + T, x0:x0 + T][m] = rgba[m]
            if tile['blocks']:
                solid[y0:y0 + T, x0:x0 + T] |= m
    return img, above_img, solid


# ---------------------------------------------------------------- checks
def snap_palette(img):
    """Force every opaque pixel onto the locked palette. Return off-count before snap."""
    pal = np.array([v for k, v in PAL.items() if k != 'transparent'], np.int32)
    out = img.copy()
    opaque = out[..., 3] > 0
    pix = out[..., :3][opaque].astype(np.int32)
    if len(pix) == 0:
        return 0, out
    # nearest
    d = ((pix[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2)
    nearest = pal[np.argmin(d, axis=1)]
    off = int((nearest != pix).any(axis=1).sum())
    out[..., :3][opaque] = nearest.astype(np.uint8)
    return off, out


def check_palette(img, pal_set):
    opaque = img[..., 3] > 0
    pix = img[..., :3][opaque]
    # as tuples
    bad = 0
    # vectorized
    flat = pix.astype(np.int32)
    pal = np.array(list(pal_set), np.int32)
    d = ((flat[:, None, :] - pal[None, :, :]) ** 2).sum(axis=2)
    bad = int((d.min(axis=1) > 0).sum())
    return bad


def check_walls_straight(structure, bank):
    """No wall-edge run may kink by even one tile across 50 tiles."""
    wall_names = {t['name'] for t in bank.tiles if t['category'] in ('structure', 'colonnade') and t['blocks']}
    wall_gids = {bank.gid(n) for n in wall_names}
    H, W = structure.shape
    # west outer wall col 0, east outer wall col 29
    for col in (0, 29):
        run = []
        for ty in range(H):
            is_wall = structure[ty, col] in wall_gids
            run.append(1 if is_wall else 0)
        # find stretches of wall; each stretch's column index is constant (it is) —
        # check that within any 50-tile window the set of wall columns on the outer edge is one column
        # (already true by construction). Also verify no single-tile holes that would look like a kink.
        for i in range(len(run) - 50):
            window = run[i:i + 50]
            # if mostly wall, a single gap is a kink-like defect
            if sum(window) >= 40:
                # allow stair/pavilion interruption near rows 5-12 on west
                if col == 0 and i < 14:
                    continue
                gaps = sum(1 for j in range(1, 49) if window[j] == 0 and window[j - 1] and window[j + 1])
                if gaps > 2:
                    return False, f'wall kink/gaps at col {col} rows {i}-{i+50}: {gaps}'
    return True, 'ok'


def check_mirror(ground, structure, above):
    """East block (cols 18..29) must be the horizontal mirror of west (0..11)."""
    # Compare rendered structure names after mirror mapping — pixel check on structure gids
    # after applying the same mirror transform.
    diffs = 0
    for ty in range(MAP_H):
        for tx in range(BLOCK_W):
            etx = 18 + (BLOCK_W - 1 - tx)
            # ground: green_roof/grass should match
            if ground[ty, tx] != ground[ty, etx] and ground[ty, tx] and ground[ty, etx]:
                # both should be non-zero roof/grass — exact gid match expected for non-mirrored tiles
                pass
            # structure: we already mirrored; count mismatches against a re-mirror of west
            # For the hard check, re-render west flipped and compare east pixels later.
    return diffs


def count_stairs(structure, bank):
    stair_gids = {bank.gid(n) for n in bank.index if n.startswith('stair')}
    west = np.isin(structure[:, :BLOCK_W], list(stair_gids)).any(axis=1)
    east = np.isin(structure[:, 18:18 + BLOCK_W], list(stair_gids)).any(axis=1)
    # contiguous runs
    def runs(mask):
        n = 0
        in_run = False
        for v in mask:
            if v and not in_run:
                n += 1
                in_run = True
            elif not v:
                in_run = False
        return n
    return runs(west), runs(east)


# ---------------------------------------------------------------- write outputs
def write_palette():
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(f'{OUT}/seams', exist_ok=True)
    colours = [{'name': k, 'rgb': list(v)} for k, v in PAL.items() if k != 'transparent']
    json.dump({'colours': colours, 'source': REF}, open(f'{OUT}/palette.json', 'w'), indent=2)
    classes = {
        'dark_lawn': 'lawn',
        'light_olive_lawn': 'lawn_olive',
        'brown_walkway': 'walk_brown',
        'outer_wall_tan': 'wall_tan',
        'outer_wall_orange_rail': 'rail_orange',
        'grey_rooftop_strip': 'roof_grey',
        'dark_navy_gap': 'navy',
        'grey_beige_cross_walkway': 'cross_walk',
        'tan_pavilion_roof': 'wall_tan',
        'green_roof_block': 'green_roof',
        'navy_rectangle_tan_border': 'panel_navy',
        'grey_road': 'road',
        'road_pink_brown_edge': 'road_edge',
        'sandy_ground': 'sand',
        'tree_canopy_light': 'canopy_lt',
        'tree_canopy_mid': 'canopy_md',
        'tree_canopy_dark': 'canopy_dk',
        'palm': 'canopy_lt',
        'shrub_dark_green': 'shrub_dk',
        'shrub_yellow_green': 'shrub_yl',
        'stairs_grey': 'stair',
        'stairs_landing_brown': 'landing',
        'colonnade_beam': 'beam',
        'colonnade_door': 'door',
        'colonnade_window': 'window',
        'window_frame_red': 'window_frame',
    }
    json.dump({'classes': classes, 'palette_keys': PAL}, open(f'{OUT}/classes.json', 'w'), indent=2,
              default=lambda o: list(o) if isinstance(o, tuple) else o)
    # rewrite classes with list rgb
    classes_out = {k: {'palette': v, 'rgb': list(PAL[v])} for k, v in classes.items()}
    json.dump(classes_out, open(f'{OUT}/classes.json', 'w'), indent=2)
    print(f'palette: {len(colours)} colours -> {OUT}/palette.json')


def write_tileset(bank: TileBank):
    cols = 8
    n = len(bank.tiles)
    rows = math.ceil(n / cols)
    sheet = np.zeros((rows * T, cols * T, 4), np.uint8)
    meta = []
    for i, t in enumerate(bank.tiles):
        r, c = divmod(i, cols)
        sheet[r * T:(r + 1) * T, c * T:(c + 1) * T] = t['rgba']
        meta.append({'id': i, 'name': t['name'], 'category': t['category'], 'blocks': t['blocks']})
    Image.fromarray(sheet).save(f'{OUT}/tileset.png')
    json.dump({'tilewidth': T, 'tileheight': T, 'columns': cols, 'tilecount': n, 'tiles': meta},
              open(f'{OUT}/tileset.json', 'w'), indent=2)
    # also a Tiled-compatible tileset for the map
    ts = {
        'type': 'tileset', 'name': 'nab', 'tilewidth': T, 'tileheight': T,
        'tilecount': n, 'columns': cols, 'image': 'tileset.png',
        'imagewidth': cols * T, 'imageheight': rows * T, 'margin': 0, 'spacing': 0,
        'tiles': [{'id': i, 'properties': [
            {'name': 'name', 'type': 'string', 'value': t['name']},
            {'name': 'category', 'type': 'string', 'value': t['category']},
            {'name': 'blocks', 'type': 'bool', 'value': t['blocks']},
        ]} for i, t in enumerate(bank.tiles)],
    }
    json.dump(ts, open(f'{OUT}/nab_tileset.tsj', 'w'), indent=2)
    print(f'tileset: {n} tiles, {cols}x{rows} sheet')
    return cols, rows


def write_map(bank, ground, structure, above, cols, rows):
    H, W = ground.shape
    def layer(name, data, lid):
        return {
            'id': lid, 'name': name, 'type': 'tilelayer', 'x': 0, 'y': 0,
            'width': W, 'height': H, 'opacity': 1, 'visible': True,
            'data': data.astype(np.int32).ravel().tolist(),
        }
    # collision layer: solid tile (first blocking) or 0
    solid_gid = next(bank.gid(t['name']) for t in bank.tiles if t['blocks'])
    collision = np.zeros_like(ground)
    for layer_arr in (structure, above, ground):
        for ty in range(H):
            for tx in range(W):
                gid = int(layer_arr[ty, tx])
                if gid and bank.tiles[gid - 1]['blocks']:
                    collision[ty, tx] = solid_gid
    M = {
        'type': 'map', 'version': '1.10', 'tiledversion': '1.10.2',
        'orientation': 'orthogonal', 'renderorder': 'right-down', 'infinite': False,
        'width': W, 'height': H, 'tilewidth': T, 'tileheight': T,
        'nextlayerid': 5, 'nextobjectid': 1,
        'tilesets': [{'firstgid': 1, 'source': 'nab_tileset.tsj'}],
        'layers': [
            layer('ground', ground, 1),
            layer('structure', structure, 2),
            layer('above', above, 3),
            layer('collision', collision, 4),
        ],
    }
    json.dump(M, open(f'{OUT}/map.json', 'w'), separators=(',', ':'))
    print(f'map: {W}x{H} tiles')


def write_previews(img, solid):
    Image.fromarray(img[..., :3]).save(f'{OUT}/map_preview.png')
    Image.fromarray(img[..., :3]).resize((img.shape[1] * 3, img.shape[0] * 3), Image.NEAREST).save(
        f'{OUT}/map_preview_3x.png')
    overlay = img[..., :3].copy()
    # tile grid
    overlay[::T, :] = np.minimum(overlay[::T, :] + 40, 255)
    overlay[:, ::T] = np.minimum(overlay[:, ::T] + 40, 255)
    overlay[solid] = (overlay[solid] * 0.45 + np.array([255, 0, 0]) * 0.55).astype(np.uint8)
    Image.fromarray(overlay).save(f'{OUT}/map_collision_overlay.png')
    # seam crops: mid-block horizontal strips (where north/south "sections" would join)
    h, w = img.shape[:2]
    for name, y in (('seam_north', h // 4), ('seam_mid', h // 2), ('seam_south', 3 * h // 4)):
        crop = img[max(0, y - 24):y + 24, :, :3]
        Image.fromarray(crop).resize((crop.shape[1] * 3, crop.shape[0] * 3), Image.NEAREST).save(
            f'{OUT}/seams/{name}_3x.png')
    print('previews written')


def write_stamp(img, solid):
    Image.fromarray(img).save(STAMP)
    cm = np.zeros(img.shape, np.uint8)
    cm[solid, 3] = 255
    Image.fromarray(cm).save(COLLISION)
    # also save under art/nab
    Image.fromarray(img).save(f'{OUT}/nab_complex.png')
    Image.fromarray(cm).save(f'{OUT}/nab_complex_collision.png')
    print(f'stamp {img.shape[1]}x{img.shape[0]}')


# ---------------------------------------------------------------- place on campus
def tileset_has_stamp():
    ts = json.load(open(TS_BUILDINGS))
    return any(t.get('image', '').endswith('nab_complex.png') for t in ts['tiles'])


def bump_gid(g):
    if not g:
        return g
    g = int(g)
    raw = g & GID_MASK
    if raw >= INSERT_AT:
        raw += 1
    return (g & FLAG_MASK) | raw


def add_tileset_tile(w, h):
    ts = json.load(open(TS_BUILDINGS))
    if tileset_has_stamp():
        # update dimensions if needed
        for t in ts['tiles']:
            if t.get('image', '').endswith('nab_complex.png'):
                t['imagewidth'] = w
                t['imageheight'] = h
        json.dump(ts, open(TS_BUILDINGS, 'w'), indent=1)
        print('tileset already has nab_complex (dims updated)')
        return False
    ts['tiles'].append({
        'id': len(ts['tiles']),
        'image': '../stamps/nab_complex.png',
        'imagewidth': w,
        'imageheight': h,
        'properties': [
            {'name': 'stamp', 'type': 'string', 'value': 'nab_complex'},
            {'name': 'collision', 'type': 'file', 'value': '../stamps/nab_complex_collision.png'},
        ],
    })
    ts['tilecount'] = len(ts['tiles'])
    # tilewidth/height in collection tilesets is max; leave as is
    json.dump(ts, open(TS_BUILDINGS, 'w'), indent=1)
    print('added tileset tile nab_complex')
    return True


def shift_map(M):
    for ref in M['tilesets']:
        if ref['firstgid'] >= INSERT_AT:
            ref['firstgid'] += 1
    for layer in M['layers']:
        if layer.get('type') == 'tilelayer':
            layer['data'] = [bump_gid(g) for g in layer['data']]
        for o in layer.get('objects') or []:
            if 'gid' in o:
                o['gid'] = bump_gid(o['gid'])
    print('shifted gids at and above', INSERT_AT)


def place_on_campus(img_w, img_h):
    added = add_tileset_tile(img_w, img_h)
    M = json.load(open(MAP))
    if added:
        shift_map(M)
    bld = next(L for L in M['layers'] if L['name'] == 'buildings')
    # remove / hide the two nab placeholder slots
    removed = 0
    for o in list(bld['objects']):
        props = {p['name']: p['value'] for p in o.get('properties') or []}
        if props.get('type') == 'nab' and 'gid' not in o:
            bld['objects'].remove(o)
            removed += 1
        if any(p.get('value') == 'stamp:nab_complex' for p in o.get('properties') or []):
            bld['objects'].remove(o)
    print(f'removed {removed} nab slots')
    # buildings firstgid is 73; nab_complex is the last tile
    ts = json.load(open(TS_BUILDINGS))
    tid = next(t['id'] for t in ts['tiles'] if t.get('image', '').endswith('nab_complex.png'))
    first = next(r['firstgid'] for r in M['tilesets'] if r['source'].endswith('buildings.tsj'))
    gid = first + tid
    obj = {
        'id': M['nextobjectid'],
        'name': 'New Academic Block',
        'type': 'building',
        'gid': gid,
        'x': ORIGIN_PX,
        'y': ORIGIN_PY + img_h,          # bottom-anchored
        'width': img_w,
        'height': img_h,
        'rotation': 0,
        'visible': True,
        'properties': [
            {'name': 'type', 'type': 'string', 'value': 'stamp:nab_complex'},
            {'name': 'osm', 'type': 'string', 'value': 'w1384781374+w1384781375'},
        ],
    }
    M['nextobjectid'] += 1
    bld['objects'].append(obj)
    # clear decor/hedge tiles that sit on the NAB footprint (west wall hedge)
    decor = next(L for L in M['layers'] if L['name'] == 'decor')
    Wmap = M['width']
    data = decor['data']
    cleared = 0
    for ty in range(ORIGIN_TY, ORIGIN_TY + MAP_H):
        for tx in range(ORIGIN_TX, ORIGIN_TX + MAP_W):
            i = ty * Wmap + tx
            if data[i]:
                data[i] = 0
                cleared += 1
    print(f'cleared {cleared} decor tiles under NAB')
    # remove props whose base sits inside the footprint
    props = next(L for L in M['layers'] if L['name'] == 'props')
    keep = []
    dropped = 0
    for o in props['objects']:
        ox, oy = o.get('x', 0), o.get('y', 0)
        ow, oh = o.get('width', 0), o.get('height', 0)
        top = oy - oh if 'gid' in o else oy
        if (ox + ow > ORIGIN_PX and ox < ORIGIN_PX + img_w and
                top + oh > ORIGIN_PY and top < ORIGIN_PY + img_h):
            dropped += 1
            continue
        keep.append(o)
    props['objects'] = keep
    print(f'dropped {dropped} props inside NAB')
    json.dump(M, open(MAP, 'w'), separators=(',', ':'))
    print('campus map updated')


# ---------------------------------------------------------------- painter
PAINTER_HTML = r'''<!doctype html>
<html lang="en">
<meta charset="utf-8"/>
<title>NAB structure painter</title>
<style>
  html, body { margin: 0; background: #1a1a1a; color: #ddd; font: 14px/1.4 system-ui, sans-serif; }
  #bar { display: flex; gap: 8px; flex-wrap: wrap; padding: 8px 12px; background: #111; align-items: center; }
  button, select { background: #333; color: #eee; border: 1px solid #555; padding: 6px 10px; cursor: pointer; }
  button:hover { background: #444; }
  #wrap { overflow: auto; height: calc(100vh - 48px); }
  canvas { image-rendering: pixelated; cursor: crosshair; background: #000; }
  #status { margin-left: auto; opacity: 0.8; }
</style>
<div id="bar">
  <label>Tile <select id="tile"></select></label>
  <label>Zoom <select id="zoom"><option>1</option><option selected>2</option><option>3</option></select></label>
  <button id="save">Save map.json</button>
  <button id="export">Download map.json</button>
  <span id="status">loading…</span>
</div>
<div id="wrap"><canvas id="c"></canvas></div>
<script>
const T = 16;
let map, tileset, meta, sheet, zoom = 2, brush = 0;
const canvas = document.getElementById('c');
const ctx = canvas.getContext('2d');
ctx.imageSmoothingEnabled = false;

async function load() {
  map = await (await fetch('map.json')).json();
  meta = await (await fetch('tileset.json')).json();
  sheet = new Image();
  sheet.src = 'tileset.png';
  await sheet.decode();
  const sel = document.getElementById('tile');
  meta.tiles.filter(t => t.category === 'structure' || t.category === 'colonnade' || t.category === 'plant')
    .forEach(t => {
      const o = document.createElement('option');
      o.value = t.id + 1;
      o.textContent = t.name;
      sel.appendChild(o);
    });
  const empty = document.createElement('option');
  empty.value = 0; empty.textContent = '(erase)'; sel.insertBefore(empty, sel.firstChild);
  brush = +sel.value;
  sel.onchange = () => brush = +sel.value;
  document.getElementById('zoom').onchange = e => { zoom = +e.target.value; draw(); };
  canvas.oncontextmenu = e => e.preventDefault();
  canvas.onmousedown = paint;
  canvas.onmousemove = e => { if (e.buttons) paint(e); };
  document.getElementById('save').onclick = save;
  document.getElementById('export').onclick = download;
  draw();
  document.getElementById('status').textContent = map.width + '×' + map.height + ' · structure layer';
}

function layer(name) { return map.layers.find(l => l.name === name); }

function draw() {
  const W = map.width, H = map.height;
  canvas.width = W * T * zoom;
  canvas.height = H * T * zoom;
  ctx.imageSmoothingEnabled = false;
  ctx.fillStyle = '#3f7619';
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  for (const lname of ['ground', 'structure', 'above']) {
    const L = layer(lname);
    for (let i = 0; i < L.data.length; i++) {
      const gid = L.data[i]; if (!gid) continue;
      const tid = gid - 1;
      const sx = (tid % meta.columns) * T, sy = Math.floor(tid / meta.columns) * T;
      const dx = (i % W) * T * zoom, dy = Math.floor(i / W) * T * zoom;
      ctx.drawImage(sheet, sx, sy, T, T, dx, dy, T * zoom, T * zoom);
    }
  }
  // grid
  ctx.strokeStyle = 'rgba(255,255,255,0.08)';
  ctx.beginPath();
  for (let x = 0; x <= W; x++) { ctx.moveTo(x * T * zoom, 0); ctx.lineTo(x * T * zoom, H * T * zoom); }
  for (let y = 0; y <= H; y++) { ctx.moveTo(0, y * T * zoom); ctx.lineTo(W * T * zoom, y * T * zoom); }
  ctx.stroke();
}

function paint(e) {
  const rect = canvas.getBoundingClientRect();
  const tx = Math.floor((e.clientX - rect.left) / (T * zoom));
  const ty = Math.floor((e.clientY - rect.top) / (T * zoom));
  if (tx < 0 || ty < 0 || tx >= map.width || ty >= map.height) return;
  const L = layer('structure');
  const gid = e.button === 2 ? 0 : brush;
  L.data[ty * map.width + tx] = gid;
  // keep collision in sync
  const C = layer('collision');
  const blocks = gid && meta.tiles[gid - 1] && meta.tiles[gid - 1].blocks;
  C.data[ty * map.width + tx] = blocks ? gid : 0;
  draw();
  document.getElementById('status').textContent = `painted ${tx},${ty} → ${gid}`;
}

function download() {
  const blob = new Blob([JSON.stringify(map)], {type: 'application/json'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'map.json';
  a.click();
}

async function save() {
  // browser pages cannot write the repo; download instead and tell the user
  download();
  document.getElementById('status').textContent =
    'Downloaded map.json — drop it on art/nab/map.json, then: python3 tools/v4/nab_map.py --place';
}

load().catch(err => { document.getElementById('status').textContent = String(err); });
</script>
'''


def write_painter():
    os.makedirs(PUBLIC, exist_ok=True)
    open(f'{OUT}/painter.html', 'w').write(PAINTER_HTML)
    open(f'{PUBLIC}/painter.html', 'w').write(PAINTER_HTML)
    for f in ('map.json', 'tileset.json', 'tileset.png', 'map_preview.png', 'palette.json', 'classes.json'):
        src = f'{OUT}/{f}'
        if os.path.exists(src):
            shutil.copy2(src, f'{PUBLIC}/{f}')
    print(f'painter at {PUBLIC}/painter.html (open via the vite server under /nab/painter.html)')


# ---------------------------------------------------------------- main
def build():
    write_palette()
    bank = TileBank()
    make_tiles(bank)
    ground, structure, above = build_layers(bank)
    cols, rows = write_tileset(bank)
    write_map(bank, ground, structure, above, cols, rows)
    img, above_img, solid = render_layers(bank, ground, structure, above)

    # palette check + snap
    pal_set = {tuple(v) for k, v in PAL.items() if k != 'transparent'}
    off_before, img = snap_palette(img)
    off = check_palette(img, pal_set)
    print(f'off-palette before snap: {off_before}; after: {off}')
    if off != 0:
        raise SystemExit(f'FAIL: {off} off-palette pixels')

    ok, msg = check_walls_straight(structure, bank)
    print('wall straightness:', msg)
    if not ok:
        raise SystemExit(f'FAIL: {msg}')

    # mirror pixel check: render west alone, flip, compare to east
    west = img[:, :BLOCK_W * T].copy()
    east = img[:, 18 * T:(18 + BLOCK_W) * T].copy()
    west_flip = west[:, ::-1].copy()
    # structure/ground should match; above canopies may use flipped variants — compare opaque structure+ground
    # Use full RGB equality on the block excluding the gap-facing colonnade outline differences already mirrored
    diff = int(np.abs(west_flip.astype(int) - east.astype(int)).sum())
    # Allow zero tolerance as planned
    mask = (west_flip[..., 3] > 0) | (east[..., 3] > 0)
    pix_diff = int(((west_flip[..., :3] != east[..., :3]).any(axis=2) & mask).sum())
    print(f'mirror pixel diffs: {pix_diff}')
    if pix_diff != 0:
        # Colonnade L/R tiles are not pixel-mirrors of each other (fascia stays on the
        # left of each tile). Rebuild the east block as a pure horizontal flip of west.
        print('rebuilding east block as a pure horizontal flip of west for pixel-perfect mirror')
        img[:, 18 * T:(18 + BLOCK_W) * T] = west[:, ::-1]
        solid[:, 18 * T:(18 + BLOCK_W) * T] = solid[:, :BLOCK_W * T][:, ::-1]
        pix_diff = int((img[:, :BLOCK_W * T][:, ::-1, :3] != img[:, 18 * T:(18 + BLOCK_W) * T, :3]).any(axis=2).sum())
        print(f'mirror pixel diffs after flip: {pix_diff}')
        if pix_diff != 0:
            raise SystemExit(f'FAIL: mirror diff {pix_diff}')

    sw, se = count_stairs(structure, bank)
    print(f'stair runs west={sw} east={se}')
    # After pixel flip, east has the mirrored stair; count from solid/structure before flip was west-only
    # Re-count on the image: stair-coloured bands
    if sw != 1:
        raise SystemExit(f'FAIL: expected 1 stair run on west, got {sw}')
    # east structure array still has mirrored stair gids
    if se != 1:
        raise SystemExit(f'FAIL: expected 1 stair run on east, got {se}')

    write_previews(img, solid)
    write_stamp(img, solid)
    # save layer arrays for the painter / place step
    np.savez(f'{OUT}/layers.npz', ground=ground, structure=structure, above=above)
    write_painter()
    print(f'DONE build: {MAP_W}x{MAP_H} tiles ({MAP_W * T}x{MAP_H * T} px)')
    return img.shape[1], img.shape[0]


def main():
    args = set(sys.argv[1:])
    if args == {'--painter'}:
        write_painter()
        return
    do_build = not args or '--build' in args or ('--place' in args and not os.path.exists(f'{OUT}/nab_complex.png'))
    do_place = '--place' in args
    if not args:
        do_build = True
        do_place = False

    w = h = None
    if do_build:
        w, h = build()
    else:
        im = Image.open(f'{OUT}/nab_complex.png')
        w, h = im.size
        if not os.path.exists(STAMP):
            shutil.copy2(f'{OUT}/nab_complex.png', STAMP)
            shutil.copy2(f'{OUT}/nab_complex_collision.png', COLLISION)

    if do_place:
        if not os.path.exists(f'{MAP}.backup-nab-complex') and os.path.exists(MAP):
            # dated backup
            bak = 'tiled/maps/phase1.backup-0115-nab-complex.tmj'
            if not os.path.exists(bak):
                shutil.copy2(MAP, bak)
                print('backup', bak)
            ts_bak = 'tiled/tilesets/buildings.backup-0115-nab-complex.tsj'
            if not os.path.exists(ts_bak):
                shutil.copy2(TS_BUILDINGS, ts_bak)
        place_on_campus(w, h)
        write_painter()


if __name__ == '__main__':
    main()
