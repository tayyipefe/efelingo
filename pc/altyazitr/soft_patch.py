"""Wipe a text out of the game picture: what stays is the game's own soft background."""
import cv2
import numpy as np

PAD = 0.45        # how far the patch reaches beyond the text, in line heights
ERASE = 1.2       # median size in line heights; wider than any letter stroke
SOFTEN = 0.25     # blur after that, in line heights
DARKER = 0.88     # a little darker, so the letters on it read well
MAX_MEDIAN = 99


def soft_patch(picture: np.ndarray, box, line_height: float):
    """(BGRA patch, its box): solid over the text, fading out at its edges."""
    height, width = picture.shape[:2]
    line = max(8.0, float(line_height))
    pad, around = int(PAD * line) + 2, int(2 * line)
    x, y, w, h = box
    x0, y0 = max(0, int(x) - pad), max(0, int(y) - pad)
    x1, y1 = min(width, int(x + w) + pad), min(height, int(y + h) + pad)
    ax0, ay0 = max(0, x0 - around), max(0, y0 - around)
    ax1, ay1 = min(width, x1 + around), min(height, y1 + around)
    area = picture[ay0:ay1, ax0:ax1]
    # half size is enough for something blurred, and four times faster
    small = cv2.resize(area, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    size = min(MAX_MEDIAN, max(3, int(ERASE * line / 2) | 1))
    small = cv2.GaussianBlur(cv2.medianBlur(small, size), (0, 0), max(1.0, SOFTEN * line / 2))
    clean = cv2.resize(small, (area.shape[1], area.shape[0]), interpolation=cv2.INTER_LINEAR)
    clean = clean[y0 - ay0:y1 - ay0, x0 - ax0:x1 - ax0]
    patch = np.empty((y1 - y0, x1 - x0, 4), np.uint8)
    patch[:, :, :3] = cv2.convertScaleAbs(clean, alpha=DARKER) if clean.mean() < 120 else clean
    patch[:, :, 3] = _edges(x1 - x0, x0 > 0, x1 < width, pad)[None, :] * _edges(
        y1 - y0, y0 > 0, y1 < height, pad)[:, None] * 255
    return patch, (x0, y0, x1 - x0, y1 - y0)


def _edges(length: int, fade_start: bool, fade_end: bool, pad: int) -> np.ndarray:
    """1 over the text, falling to 0 within the padding."""
    line = np.ones(length, np.float32)
    ramp = np.linspace(0.05, 1.0, max(2, pad - 1), dtype=np.float32)[:length]
    if fade_start:
        line[:len(ramp)] = np.minimum(line[:len(ramp)], ramp)
    if fade_end:
        line[length - len(ramp):] = np.minimum(line[length - len(ramp):], ramp[::-1])
    return line
