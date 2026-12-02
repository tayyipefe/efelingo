"""Pure layout and colour rules for the Turkish box. Boxes are (x, y, width, height)."""
import re

import numpy as np

Box = tuple[int, int, int, int]
COVER_MARGIN = 8   # the cover box is larger than the English by this many pixels
SAMPLE_RING = 6    # background is sampled this many pixels around the text
COLORS = {"siyah": (0, 0, 0), "koyu gri": (40, 40, 40), "lacivert": (16, 28, 72)}


def sample_background(bgr: np.ndarray, box: Box) -> tuple[int, int, int]:
    """Median colour (RGB) of the ring just outside the text box."""
    height, width = bgr.shape[:2]
    x, y, w, h = (int(v) for v in box)
    x0, y0 = max(0, x - SAMPLE_RING), max(0, y - SAMPLE_RING)
    x1, y1 = min(width, x + w + SAMPLE_RING), min(height, y + h + SAMPLE_RING)
    ring = np.ones((y1 - y0, x1 - x0), bool)
    ring[max(0, y - y0):max(0, y + h - y0), max(0, x - x0):max(0, x + w - x0)] = False
    area = bgr[y0:y1, x0:x1]
    pixels = area[ring] if ring.any() else area.reshape(-1, 3)
    blue, green, red = (int(v) for v in np.median(pixels, axis=0))
    return red, green, blue


def best_text_color(background: tuple[int, int, int]) -> tuple[int, int, int]:
    red, green, blue = background
    return (0, 0, 0) if 0.299 * red + 0.587 * green + 0.114 * blue > 140 else (255, 255, 255)


def parse_color(name: str) -> tuple[int, int, int]:
    if name in COLORS:
        return COLORS[name]
    if re.fullmatch(r"#[0-9a-fA-F]{6}", name):
        return int(name[1:3], 16), int(name[3:5], 16), int(name[5:7], 16)
    return 0, 0, 0


def _inside(box: Box, picture: Box) -> Box:
    x, y, w, h = box
    px, py, pw, ph = picture
    x = max(px, min(x, px + pw - w))
    y = max(py, min(y, py + ph - h))
    return round(x), round(y), round(w), round(h)


def cover_box(text: Box, needed: tuple[int, int], picture: Box,
              offset=(0.0, 0.0)) -> Box:
    """Cover the English exactly; extra Turkish lines make the box grow downwards."""
    x, y, w, h = text
    width = max(w + 2 * COVER_MARGIN, needed[0])
    height = max(h + 2 * COVER_MARGIN, needed[1])
    left = x + w / 2 - width / 2 + offset[0] * picture[2]
    top = y - COVER_MARGIN + offset[1] * picture[3]
    return _inside((left, top, width, height), picture)


def above_box(text: Box, needed: tuple[int, int], gap: int, picture: Box,
              offset=(0.0, 0.0)) -> Box:
    x, y, w, _ = text
    left = x + w / 2 - needed[0] / 2 + offset[0] * picture[2]
    top = y - gap - needed[1] + offset[1] * picture[3]
    return _inside((left, top, *needed), picture)
