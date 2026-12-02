#!/usr/bin/env python3
"""Loading-screen GIF built from the user's animation.

Reads `loading screen/video (1).gif` and writes `game/public/ui/card.gif`.
The file is not played whole. One frame is the plate, so the tower, walls,
poles and plaza never shimmer. Later frames only lend the parts that actually
move: the sky (clouds) and the foreground plants. Those frames are spaced
through the clip and played forward only, so the clouds keep one direction.
"""

from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / 'loading screen' / 'video (1).gif'
OUT = ROOT / 'game' / 'public' / 'ui' / 'card.gif'

# One source frame in this many. Played forward only: the clouds do not
# reverse when the loop starts again.
STEP = 16
# Foreground plants start here. Above this, only sky pixels are allowed to change.
PLANT_TOP = 560
HOLD_MS = 140


def load_frames(path: Path) -> list[Image.Image]:
    im = Image.open(path)
    frames = []
    for i in range(0, im.n_frames, STEP):
        im.seek(i)
        frames.append(im.convert('RGB'))
    return frames


# Colours that belong to the open sky on the first frame (both halves of the
# dither). Anything else — walls, the tower, windows — blocks the fill.
SKY = {
    (108, 144, 255), (108, 180, 255), (180, 216, 255), (216, 252, 255),
    (144, 144, 255), (108, 180, 170), (144, 180, 255), (216, 252, 170),
    (144, 180, 170), (252, 252, 255),
}
# Cloud pixels sitting in that sky. One step only, so the same cream on a
# wall is not filled in.
CLOUD = {(216, 216, 255), (252, 216, 255), (252, 252, 170)}


def open_sky(plate: np.ndarray) -> np.ndarray:
    """Sky connected to the top of the frame, plus the cloud pixels it touches."""
    h, w, _ = plate.shape
    # Build membership without a Python loop over pixels.
    sky_lut = np.zeros(1 << 24, dtype=bool)
    for r, g, b in SKY:
        sky_lut[(r << 16) | (g << 8) | b] = True
    packed = (plate[:, :, 0].astype(np.int32) << 16) | (plate[:, :, 1].astype(np.int32) << 8) | plate[:, :, 2]
    is_sky = sky_lut[packed]

    keep = np.zeros((h, w), dtype=bool)
    stack = [(0, x) for x in range(w) if is_sky[0, x]]
    for y, x in stack:
        keep[y, x] = True
    i = 0
    while i < len(stack):
        y, x = stack[i]
        i += 1
        for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= ny < h and 0 <= nx < w and is_sky[ny, nx] and not keep[ny, nx]:
                keep[ny, nx] = True
                stack.append((ny, nx))

    cloud_lut = np.zeros(1 << 24, dtype=bool)
    for r, g, b in CLOUD:
        cloud_lut[(r << 16) | (g << 8) | b] = True
    is_cloud = cloud_lut[packed]
    grown = keep.copy()
    grown[1:] |= keep[:-1]
    grown[:-1] |= keep[1:]
    grown[:, 1:] |= keep[:, :-1]
    grown[:, :-1] |= keep[:, 1:]
    keep |= grown & is_cloud
    return keep


def moving_mask(plate: np.ndarray) -> np.ndarray:
    """Open sky and the foreground plants. Walls, windows and the plaza stay."""
    blue = plate[:, :, 2]
    red = plate[:, :, 0]
    green = plate[:, :, 1]
    sky = open_sky(plate)
    plant = (np.arange(plate.shape[0])[:, None] >= PLANT_TOP) & (blue == 85) & (green > red)
    return sky | plant


def shared_palette(frames: list[Image.Image]) -> Image.Image:
    seen: set[tuple[int, int, int]] = set()
    for frame in frames:
        for _count, color in frame.getcolors(frame.size[0] * frame.size[1]) or []:
            seen.add(color)
    colors = list(seen)
    if len(colors) > 256:
        raise SystemExit(f'need {len(colors)} colors, palette holds 256')
    pal = Image.new('P', (1, 1))
    flat = []
    for r, g, b in colors:
        flat.extend((r, g, b))
    flat.extend([0] * (768 - len(flat)))
    pal.putpalette(flat)
    return pal


def main() -> None:
    src_frames = load_frames(SRC)
    plate = np.asarray(src_frames[0], dtype=np.uint8)
    mask = moving_mask(plate)
    composed: list[Image.Image] = []
    for i in range(len(src_frames)):
        frame = np.asarray(src_frames[i], dtype=np.uint8)
        out = plate.copy()
        out[mask] = frame[mask]
        composed.append(Image.fromarray(out))

    palette = shared_palette(composed)
    indexed = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in composed]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    indexed[0].save(
        OUT,
        save_all=True,
        append_images=indexed[1:],
        duration=HOLD_MS,
        loop=0,
        optimize=True,
        disposal=1,
    )
    sky = int(mask[:PLANT_TOP].mean() * 100)
    plants = int(mask[PLANT_TOP:].mean() * 100)
    print(
        f'{OUT} {composed[0].size[0]}x{composed[0].size[1]} '
        f'{len(composed)} frames from {len(src_frames)} samples, '
        f'{OUT.stat().st_size} bytes, sky {sky}% plants {plants}%'
    )


if __name__ == '__main__':
    main()
