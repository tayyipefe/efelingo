"""Turkish beside the English: where it may stand and the blurred game behind it."""
import cv2
import numpy as np
from PySide6.QtCore import QRect

SMALLER = 8          # the blurred scene is this many times smaller than the game
AROUND = 5.5         # line heights of scene above and below the English
HALF_WIDTH = 0.47    # scene to both sides of its middle, as a share of the picture
BLUR = 0.55          # line heights
DARKER = 0.55        # dark enough for bright letters, also on snow
FADE = 0.3           # line heights over which the blurred piece fades out
GAP = 0.35           # line heights between the two languages
WIDEST = 0.72        # share of the picture a line may take


def scene_around(picture: np.ndarray, box, line: float):
    """(small blurred picture, its box) of the game around a text."""
    height, width = picture.shape[:2]
    x, y, w, h = box
    side, over = max(HALF_WIDTH * width, w / 2 + 2 * line), AROUND * line
    x0, x1 = max(0, int(x + w / 2 - side)), min(width, int(x + w / 2 + side))
    y0, y1 = max(0, int(y - over)), min(height, int(y + h + over))
    area = picture[y0:y1, x0:x1]
    size = max(2, area.shape[1] // SMALLER), max(2, area.shape[0] // SMALLER)
    small = cv2.resize(area, size, interpolation=cv2.INTER_AREA)
    small = cv2.GaussianBlur(small, (0, 0), max(0.8, BLUR * line / SMALLER))
    return small, (x0, y0, x1 - x0, y1 - y0)


def backdrop(scene: np.ndarray, where: QRect, rect: QRect, line: float):
    """(BGRA piece, its rectangle) behind a text, None when the scene does not reach it."""
    if not where.contains(rect):
        return None
    fade = max(2, int(FADE * line))
    place = rect.adjusted(-fade, -fade, fade, fade).intersected(where)
    wide, tall = max(2, place.width() // 2), max(2, place.height() // 2)
    across, down = scene.shape[1] / where.width(), scene.shape[0] / where.height()
    move = np.float32([[across * 2, 0, (place.left() - where.left()) * across],
                       [0, down * 2, (place.top() - where.top()) * down]])
    piece = cv2.warpAffine(scene, move, (wide, tall), borderMode=cv2.BORDER_REPLICATE,
                           flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
    result = np.empty((tall, wide, 4), np.uint8)
    result[:, :, :3] = cv2.convertScaleAbs(piece, alpha=DARKER)
    result[:, :, 3] = _ramp(wide, fade // 2)[None, :] * _ramp(tall, fade // 2)[:, None] * 235
    return result, place


def _ramp(length: int, fade: int) -> np.ndarray:
    steps = np.minimum(np.arange(length), np.arange(length)[::-1]).astype(np.float32)
    return np.clip(steps / max(1, fade), 0.0, 1.0)


def stand(english: QRect, size: tuple[int, int], side: str, gap: int, align: str,
          width: int) -> QRect:
    """The rectangle of a text of this size on one side of the English."""
    wide, tall = size
    left = english.left() if align == "left" else english.center().x() - wide // 2
    left = min(max(0, left), max(0, width - wide))
    top = english.top() - gap - tall if side == "up" else english.bottom() + 1 + gap
    return QRect(left, top, wide, tall)


def at_own_place(place: list[float], size: tuple[int, int], width: int, height: int) -> QRect:
    """In the upper half the upper edge stands still, in the lower half the lower edge."""
    wide, tall = size
    left = min(max(0, round(place[0] * width) - wide // 2), max(0, width - wide))
    edge = round(place[1] * height)
    top = edge if place[1] < 0.5 else edge - tall
    return QRect(left, min(max(0, top), max(0, height - tall)), wide, tall)
