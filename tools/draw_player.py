"""Draw the original students, walking and cycling, in one shared pixel style.

Sheet layout: 32x32 frames, 12 columns x 2 rows.
  row 0 = walk, row 1 = bike;  columns = [down0..2, left0..2, right0..2, up0..2]
  frame 0 = idle, 1 = step A, 2 = step B. Feet anchor at (16, 30).

The first style (`red`) is the original player. The others only change colours and
the haircut, so they stand in the same outline and proportions.

Usage: python3 tools/draw_player.py
Writes game/public/sprites/player.png (red, unchanged pixels), ava_*.png,
sprites/cast.json, and data/debug/cast_3x.png.
"""
import json, os
import numpy as np
from PIL import Image

OL = (40, 32, 56)
SKIN, SKIN_SH = (232, 176, 128), (200, 136, 104)
HAIR, HAIR_HI = (48, 40, 64), (88, 80, 120)
SHIRT, SHIRT_SH, SHIRT_HI = (232, 72, 72), (184, 48, 64), (248, 128, 112)
JEANS, JEANS_SH = (72, 104, 184), (48, 72, 144)
SHOE = (248, 248, 248)
BAG, BAG_SH = (72, 160, 120), (48, 120, 96)
EYE = (32, 32, 56)
FRAME, FRAME_SH = (40, 168, 216), (24, 112, 168)
TYRE, RIM = (56, 56, 72), (200, 200, 216)
HAIRCUT = 'bob'
FS = 32

# Same drawing for every student. `red` uses the constants above, so its sheet
# stays pixel-identical to the original player.
STYLES = [
    {'id': 'red', 'name': 'Red shirt', 'file': 'sprites/player.png', 'haircut': 'bob'},
    {'id': 'pony', 'name': 'Ponytail', 'haircut': 'pony',
     'skin': (232, 176, 128), 'skin_sh': (200, 136, 104),
     'hair': (56, 36, 32), 'hair_hi': (120, 80, 56),
     'shirt': (216, 164, 48), 'shirt_sh': (168, 116, 32), 'shirt_hi': (240, 204, 96),
     'jeans': (72, 64, 56), 'jeans_sh': (48, 40, 36),
     'shoe': (248, 248, 248), 'bag': (152, 96, 56), 'bag_sh': (112, 64, 40)},
    {'id': 'cap', 'name': 'Cap', 'haircut': 'cap',
     'skin': (240, 200, 168), 'skin_sh': (208, 160, 128),
     'hair': (48, 40, 64), 'hair_hi': (88, 80, 120),
     'shirt': (236, 236, 228), 'shirt_sh': (176, 180, 184), 'shirt_hi': (248, 248, 244),
     'jeans': (56, 72, 112), 'jeans_sh': (40, 48, 80),
     'shoe': (48, 48, 64), 'bag': (48, 72, 128), 'bag_sh': (32, 48, 96)},
    {'id': 'bun', 'name': 'Bun', 'haircut': 'bun',
     'skin': (216, 152, 112), 'skin_sh': (176, 112, 80),
     'hair': (32, 28, 40), 'hair_hi': (72, 64, 96),
     'shirt': (48, 144, 128), 'shirt_sh': (32, 104, 96), 'shirt_hi': (96, 184, 160),
     'jeans': (88, 48, 64), 'jeans_sh': (64, 32, 48),
     'shoe': (248, 248, 248), 'bag': (176, 144, 72), 'bag_sh': (136, 104, 48)},
    {'id': 'short', 'name': 'Cropped hair', 'haircut': 'short',
     'skin': (184, 120, 80), 'skin_sh': (144, 88, 56),
     'hair': (32, 28, 36), 'hair_hi': (72, 64, 80),
     'shirt': (56, 104, 184), 'shirt_sh': (40, 72, 144), 'shirt_hi': (112, 152, 216),
     'jeans': (64, 72, 80), 'jeans_sh': (40, 48, 56),
     'shoe': (232, 232, 224), 'bag': (72, 96, 64), 'bag_sh': (48, 72, 48)},
    {'id': 'long', 'name': 'Long hair', 'haircut': 'long',
     'skin': (232, 176, 128), 'skin_sh': (200, 136, 104),
     'hair': (24, 24, 40), 'hair_hi': (64, 64, 96),
     'shirt': (160, 56, 80), 'shirt_sh': (120, 40, 64), 'shirt_hi': (200, 104, 120),
     'jeans': (48, 48, 72), 'jeans_sh': (32, 32, 56),
     'shoe': (248, 248, 248), 'bag': (96, 72, 128), 'bag_sh': (64, 48, 96)},
]
CAP, CAP_DK, CAP_HI = (32, 56, 112), (24, 40, 80), (80, 112, 176)
TIE = (184, 48, 64)

def new():
    return np.zeros((FS, FS, 4), np.uint8)

def px(im, x, y, c):
    if 0 <= x < FS and 0 <= y < FS:
        im[y, x, :3] = c; im[y, x, 3] = 255

def rect(im, x0, y0, w, h, c):
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w): px(im, x, y, c)

def outline(im):
    a = im[..., 3] > 0
    n = np.zeros_like(a)
    n[1:] |= a[:-1]; n[:-1] |= a[1:]; n[:, 1:] |= a[:, :-1]; n[:, :-1] |= a[:, 1:]
    for y, x in zip(*np.nonzero(n & ~a)):
        im[y, x, :3] = OL; im[y, x, 3] = 255

def paint_cap(im, d, cx, top):
    """navy cap over the crown, brim toward the way the student faces"""
    for y in range(10):
        for x in range(12):
            r = (x - 5.5) ** 2 / 36 + (y - 5) ** 2 / 30
            if r > 1.05: continue
            cap = False
            if d == 'down': cap = y <= 3
            if d == 'up': cap = y <= 7
            if d == 'left': cap = y <= 3 or (x >= 6 and y <= 5)
            if d == 'right': cap = y <= 3 or (x <= 5 and y <= 5)
            if cap:
                px(im, cx - 6 + x, top + y, CAP_HI if (y == 1 and 3 <= x <= 6) else CAP)
    if d == 'down':
        for x in range(cx - 7, cx + 8): px(im, x, top + 4, CAP_DK)
    elif d == 'left':
        for x in range(cx - 9, cx - 1): px(im, x, top + 4, CAP_DK)
        px(im, cx - 9, top + 5, CAP_DK)
    elif d == 'right':
        for x in range(cx + 2, cx + 10): px(im, x, top + 4, CAP_DK)
        px(im, cx + 9, top + 5, CAP_DK)
    else:
        rect(im, cx - 5, top + 6, 10, 2, CAP_DK)

def more_hair(im, d, cx, top):
    """locks, a ponytail, or a bun. The bob and the cropped cut stop at the hair loop."""
    if HAIRCUT == 'long':
        if d == 'down':
            rect(im, cx - 7, top + 7, 2, 8, HAIR)
            rect(im, cx + 5, top + 7, 2, 8, HAIR)
        elif d == 'left':
            rect(im, cx + 4, top + 5, 3, 10, HAIR)
        elif d == 'right':
            rect(im, cx - 7, top + 5, 3, 10, HAIR)
        else:
            rect(im, cx - 5, top + 8, 10, 6, HAIR)
    elif HAIRCUT == 'pony':
        if d == 'down':
            rect(im, cx - 7, top + 7, 2, 7, HAIR)
            px(im, cx - 7, top + 8, TIE); px(im, cx - 6, top + 8, TIE)
        elif d == 'left':
            rect(im, cx + 5, top + 6, 2, 8, HAIR)
            px(im, cx + 5, top + 7, TIE)
        elif d == 'right':
            rect(im, cx - 7, top + 6, 2, 8, HAIR)
            px(im, cx - 6, top + 7, TIE)
        else:
            rect(im, cx - 1, top + 8, 2, 8, HAIR)
            px(im, cx - 1, top + 9, TIE); px(im, cx, top + 9, TIE)
    elif HAIRCUT == 'bun':
        if d == 'up':
            rect(im, cx - 2, top + 6, 5, 4, HAIR)
            px(im, cx, top + 7, HAIR_HI)
        elif d == 'down' and top >= 4:
            rect(im, cx - 2, top - 3, 5, 3, HAIR)
            px(im, cx, top - 2, HAIR_HI)
        elif d == 'down':
            rect(im, cx - 2, top, 4, 2, HAIR)
        elif d == 'left':
            rect(im, cx + 3, top - 2 if top >= 3 else top, 4, 3, HAIR)
            px(im, cx + 4, top - 1 if top >= 3 else top, HAIR_HI)
        else:
            rect(im, cx - 7, top - 2 if top >= 3 else top, 4, 3, HAIR)
            px(im, cx - 5, top - 1 if top >= 3 else top, HAIR_HI)

def apply_style(st):
    global SKIN, SKIN_SH, HAIR, HAIR_HI, SHIRT, SHIRT_SH, SHIRT_HI
    global JEANS, JEANS_SH, SHOE, BAG, BAG_SH, HAIRCUT
    SKIN, SKIN_SH = st.get('skin', (232, 176, 128)), st.get('skin_sh', (200, 136, 104))
    HAIR, HAIR_HI = st.get('hair', (48, 40, 64)), st.get('hair_hi', (88, 80, 120))
    SHIRT = st.get('shirt', (232, 72, 72))
    SHIRT_SH = st.get('shirt_sh', (184, 48, 64))
    SHIRT_HI = st.get('shirt_hi', (248, 128, 112))
    JEANS, JEANS_SH = st.get('jeans', (72, 104, 184)), st.get('jeans_sh', (48, 72, 144))
    SHOE = st.get('shoe', (248, 248, 248))
    BAG, BAG_SH = st.get('bag', (72, 160, 120)), st.get('bag_sh', (48, 120, 96))
    HAIRCUT = st['haircut']

def sheet_for(st):
    apply_style(st)
    sheet = np.zeros((FS * 2, FS * 12, 4), np.uint8)
    for di, d in enumerate(('down', 'left', 'right', 'up')):
        for stp in range(3):
            col = di * 3 + stp
            sheet[0:FS, col * FS:(col + 1) * FS] = walk_frame(d, stp)
            sheet[FS:2 * FS, col * FS:(col + 1) * FS] = bike_frame(d, stp)
    return sheet

def head(im, d, cx, top):
    """12x10 head; d in down/left/right/up"""
    for y in range(10):
        for x in range(12):
            r = (x - 5.5) ** 2 / 36 + (y - 5) ** 2 / 30
            if r > 1.05: continue
            px(im, cx - 6 + x, top + y, SKIN)
    # hair
    for y in range(10):
        for x in range(12):
            r = (x - 5.5) ** 2 / 36 + (y - 5) ** 2 / 30
            if r > 1.05: continue
            hair = False
            if HAIRCUT == 'short':
                if d == 'down': hair = y <= 2
                if d == 'up': hair = y <= 5
                if d == 'left': hair = y <= 2 or (x >= 8 and y <= 4)
                if d == 'right': hair = y <= 2 or (x <= 3 and y <= 4)
            elif HAIRCUT == 'cap':
                # the cap covers the crown; a little hair shows at the sides
                if d == 'down': hair = y <= 4 and (x <= 1 or x >= 10)
                if d == 'left': hair = x >= 8 and y <= 5
                if d == 'right': hair = x <= 3 and y <= 5
            else:
                if d == 'down': hair = y <= 3 or (y <= 5 and (x <= 1 or x >= 10))
                if d == 'up': hair = y <= 8
                if d == 'left': hair = y <= 3 or x >= 7
                if d == 'right': hair = y <= 3 or x <= 4
            if hair:
                px(im, cx - 6 + x, top + y, HAIR_HI if (y == 1 and 3 <= x <= 5) else HAIR)
    if HAIRCUT == 'cap':
        paint_cap(im, d, cx, top)
    more_hair(im, d, cx, top)
    if d == 'down':
        px(im, cx - 3, top + 5, EYE); px(im, cx - 3, top + 6, EYE)
        px(im, cx + 2, top + 5, EYE); px(im, cx + 2, top + 6, EYE)
        px(im, cx - 5, top + 7, (240, 144, 136)); px(im, cx + 4, top + 7, (240, 144, 136))
    elif d == 'left':
        px(im, cx - 4, top + 5, EYE); px(im, cx - 4, top + 6, EYE)
    elif d == 'right':
        px(im, cx + 3, top + 5, EYE); px(im, cx + 3, top + 6, EYE)

def body(im, d, cx, top, step, sitting=False):
    # torso 10x7
    for y in range(7):
        for x in range(10):
            c = SHIRT
            if x >= 7: c = SHIRT_SH
            if x <= 1 and y < 3: c = SHIRT_HI
            px(im, cx - 5 + x, top + y, c)
    if d == 'up':  # backpack
        rect(im, cx - 4, top, 8, 6, BAG); rect(im, cx - 4, top + 4, 8, 2, BAG_SH)
    elif d == 'down':  # backpack straps
        px(im, cx - 3, top, BAG); px(im, cx - 3, top + 1, BAG); px(im, cx + 2, top, BAG); px(im, cx + 2, top + 1, BAG)
    elif d == 'left':
        rect(im, cx + 3, top, 3, 6, BAG)
    elif d == 'right':
        rect(im, cx - 6, top, 3, 6, BAG)
    # arms
    swing = [0, 1, -1][step]
    if d in ('down', 'up'):
        rect(im, cx - 6, top + 1 + max(0, swing), 1, 4, SKIN)
        rect(im, cx + 5, top + 1 + max(0, -swing), 1, 4, SKIN_SH)
    else:
        ax = cx + (swing * 2) - (0 if d == 'left' else 1)
        rect(im, ax, top + 2, 2, 4, SKIN if d == 'left' else SKIN_SH)
    if sitting: return
    # legs
    ly = top + 7
    if d in ('down', 'up'):
        lA = 4 if step != 1 else 3
        lB = 4 if step != 2 else 3
        rect(im, cx - 4, ly, 3, lA, JEANS); rect(im, cx + 1, ly, 3, lB, JEANS_SH)
        rect(im, cx - 4, ly + lA, 3, 1, SHOE); rect(im, cx + 1, ly + lB, 3, 1, SHOE)
    else:
        off = [0, 2, -2][step] * (1 if d == 'right' else -1)
        rect(im, cx - 2, ly, 4, 2, JEANS)
        rect(im, cx - 2 + off // 2, ly + 2, 3, 2, JEANS)
        rect(im, cx - 1 - off // 2, ly + 2, 3, 2, JEANS_SH)
        rect(im, cx - 2 + off // 2, ly + 4, 3, 1, SHOE)
        rect(im, cx - 1 - off // 2, ly + 4, 3, 1, SHOE)

def walk_frame(d, step):
    im = new()
    bob = 1 if step else 0
    cx = 16
    top = 30 - 21 + bob
    body(im, d, cx, top + 9, step)
    head(im, d, cx, top)
    outline(im)
    return im

def wheel_side(im, cx, cy, spin):
    for y in range(-6, 7):
        for x in range(-6, 7):
            r = (x * x + y * y) ** 0.5
            if 4.5 <= r <= 6.2: px(im, cx + x, cy + y, TYRE)
            elif r < 4.5 and ((x == 0 and spin == 0) or (y == 0 and spin == 1) or (abs(x) == abs(y) and spin == 2)):
                px(im, cx + x, cy + y, RIM)
    px(im, cx, cy, RIM)

def bike_frame(d, step):
    im = new()
    if d in ('left', 'right'):
        s = -1 if d == 'left' else 1
        wheel_side(im, 16 - 8 * s, 24, step % 3)
        wheel_side(im, 16 + 8 * s, 24, (step + 1) % 3)
        # frame: rear hub -> seat -> handlebar -> front hub
        for t in range(9):
            px(im, 16 - 8 * s + t * s, 24 - t // 2, FRAME)          # chain stay up to seat area
            px(im, 16 + t * s, 20 - (t // 3), FRAME)                # top tube
            px(im, 16 + 8 * s - (t // 3) * s, 24 - t, FRAME_SH)     # fork
        rect(im, 15 - s, 18, 3, 1, OL)                              # saddle
        px(im, 16 + 6 * s, 14, OL); px(im, 16 + 7 * s, 14, OL)     # handlebar
        # rider seated, leaning forward
        rimg = new()
        body(rimg, d, 16, 11, 0, sitting=True)
        head(rimg, d, 16 + s, 2)
        # pedalling leg
        k = [0, 2, -2][step]
        rect(rimg, 15, 18, 3, 2, JEANS)
        rect(rimg, 15 + s * 2, 20 + (1 if k > 0 else 0), 3, 3, JEANS_SH)
        rect(rimg, 15 + s * 2, 23 + (1 if k > 0 else 0), 3, 1, SHOE)
        outline(rimg)
        a = rimg[..., 3] > 0
        im[a] = rimg[a]
        outline(im)
        return im
    # front/back view: clearly visible bike - fat tyre, blue frame, wide bars with grips, basket/rack
    if d == 'down':
        rect(im, 14, 20, 4, 11, TYRE)                       # front tyre (closest to camera)
        rect(im, 15, 21 + (step * 3) % 8, 2, 2, RIM)        # spinning highlight
        rect(im, 15, 17, 2, 5, FRAME)                       # fork / head tube
        rect(im, 11, 22, 10, 6, (176, 120, 72))             # wicker basket
        rect(im, 11, 22, 10, 1, (216, 160, 104))
        for bx in range(12, 21, 3): rect(im, bx, 23, 1, 5, (136, 88, 56))
    else:
        rect(im, 14, 21, 4, 10, TYRE)                       # rear tyre
        rect(im, 15, 22 + (step * 3) % 8, 2, 2, RIM)
        rect(im, 12, 20, 8, 2, FRAME_SH)                    # rear rack
        rect(im, 15, 17, 2, 4, FRAME)
        px(im, 13, 24, (232, 56, 56)); px(im, 18, 24, (232, 56, 56))   # reflectors
    rimg = new()
    body(rimg, d, 16, 9, 0, sitting=True)
    head(rimg, d, 16, 0)
    lift = [0, 1, -1][step]
    rect(rimg, 11, 16 + max(0, lift), 3, 4, JEANS); rect(rimg, 18, 16 + max(0, -lift), 3, 4, JEANS_SH)
    rect(rimg, 11, 20 + max(0, lift), 3, 1, SHOE); rect(rimg, 18, 20 + max(0, -lift), 3, 1, SHOE)
    if d == 'up':
        rect(rimg, 11, 9, 10, 6, BAG); rect(rimg, 11, 13, 10, 2, BAG_SH)
    outline(rimg)
    a = rimg[..., 3] > 0
    if d == 'up':
        im[a] = rimg[a]
        rect(im, 8, 13, 16, 1, OL)                         # bars seen past the rider
        rect(im, 7, 13, 2, 2, (64, 64, 80)); rect(im, 23, 13, 2, 2, (64, 64, 80))
    else:
        # rider first, then bars + basket in front of the rider
        under = im.copy()
        im[a] = rimg[a]
        keep = under[..., 3] > 0
        im[20:31][keep[20:31]] = under[20:31][keep[20:31]]
        rect(im, 8, 18, 16, 2, OL)                         # handlebar
        rect(im, 9, 18, 14, 1, (200, 200, 216))
        rect(im, 6, 18, 3, 3, (64, 64, 80)); rect(im, 23, 18, 3, 3, (64, 64, 80))   # grips
    outline(im)
    return im

def main():
    os.makedirs('game/public/sprites', exist_ok=True)
    os.makedirs('data/debug', exist_ok=True)
    old_path = 'game/public/sprites/player.png'
    old = np.array(Image.open(old_path))
    sheets = []
    cast = []
    for st in STYLES:
        img = sheet_for(st)
        sheets.append(img)
        fn = st.get('file', f"sprites/ava_{st['id']}.png")
        path = os.path.join('game/public', fn)
        if st['id'] == 'red':
            if old.shape != img.shape or not np.array_equal(old, img):
                raise SystemExit('red sheet no longer matches game/public/sprites/player.png; not written')
            print('red sheet matches the original player')
        Image.fromarray(img).save(path)
        cast.append({'id': st['id'], 'name': st['name'], 'file': fn})
    with open('game/public/sprites/cast.json', 'w') as f:
        json.dump(cast, f, indent=2)
        f.write('\n')
    stack = np.vstack(sheets)
    Image.fromarray(stack).resize((stack.shape[1] * 3, stack.shape[0] * 3), Image.NEAREST).save('data/debug/cast_3x.png')
    Image.fromarray(sheets[0]).resize((FS * 12 * 4, FS * 2 * 4), Image.NEAREST).save('data/debug/player_4x.png')
    print(f'wrote {len(cast)} sheets')

main()
