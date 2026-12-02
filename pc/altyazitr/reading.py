"""Reading a talk over moving scenery: what stands still is text, what moves is the game."""
import cv2
import numpy as np

from .buttons import plain
from .language import english_share, repair_words
from .ocr import _as_print, read_lines, stroke_size, strokes
from .screen_text import Block, reads_clean

CLOSER = 2.4        # enlargement for the second, closer look
PAD = 0.5           # room around a line for the closer look, in line heights


def steady_picture(frames: list[np.ndarray]) -> np.ndarray:
    """Darkest value of every point over the last pictures: light text stays, scenery fades."""
    newest = frames[-1]
    steady = newest
    for frame in frames[:-1]:
        if frame.shape == newest.shape:
            steady = cv2.min(steady, frame)
    return steady


def reread(picture: np.ndarray, steady: np.ndarray, lines: list[Block]) -> str:
    """The text of some lines, looked at again and enlarged when it was not read cleanly."""
    return " ".join(_reread_line(picture, steady, line) for line in lines)


def _reread_line(picture: np.ndarray, steady: np.ndarray, line: Block) -> str:
    if reads_clean(plain(line.text)):
        return line.text
    height, width = picture.shape[:2]
    x, y, w, h = line.box
    tall = line.line_height or h
    pad, side = int(PAD * tall) + 2, int(1.2 * tall) + 8
    y0, y1 = max(0, int(y) - pad), min(height, int(y + h) + pad)
    x0, x1 = max(0, int(x) - side), min(width, int(x + w) + side)
    best, score = line.text, english_share(plain(line.text))
    size = stroke_size(height)
    for source in (steady, picture):
        piece = source[y0:y1, x0:x1]
        if not piece.size:
            continue
        for view in (piece, _as_print(strokes(piece, True, size))):
            text = repair_words(" ".join(r.text for r in read_lines(view, CLOSER)))
            share = english_share(plain(text))
            if len(text) >= 0.7 * len(line.text) and share > score:
                best, score = text, share
            if reads_clean(plain(best)):
                return best
    return best
