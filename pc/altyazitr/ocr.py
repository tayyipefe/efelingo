"""Windows OCR with line boxes in source-image pixels."""
import asyncio
from dataclasses import dataclass

import cv2
import numpy as np
import winocr


@dataclass(frozen=True)
class OcrLine:
    text: str
    x: float
    y: float
    width: float
    height: float


LIGHT_TEXT_MIN = 165  # darkest channel of light subtitle pixels


def isolate_light_text(bgr: np.ndarray) -> np.ndarray:
    """Turn light text on a busy game picture into black text on white.

    Helps button labels over moving scenery, but measured worse than the untouched
    picture on boxed subtitles (0.39 vs 0.85 similarity), so it is off by default.
    """
    mask = np.where(bgr.min(axis=2) > LIGHT_TEXT_MIN, 0, 255).astype(np.uint8)
    return cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)


async def _run(image):
    return await winocr.recognize_cv2(image, "en-US")


def zoom_for(picture_height: int) -> float:
    """Best zoom measured on real subtitles: smaller pictures need more."""
    return 2.0 if picture_height >= 1000 else 3.0 if picture_height >= 700 else 4.0


def read_lines(bgr: np.ndarray, scale: float = 2.0) -> list[OcrLine]:
    big = cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    result = asyncio.run(_run(big))
    lines = []
    for line in result.lines:
        boxes = [w.bounding_rect for w in line.words]
        left = min(b.x for b in boxes)
        top = min(b.y for b in boxes)
        right = max(b.x + b.width for b in boxes)
        bottom = max(b.y + b.height for b in boxes)
        lines.append(OcrLine(line.text, left / scale, top / scale,
                             (right - left) / scale, (bottom - top) / scale))
    return lines
