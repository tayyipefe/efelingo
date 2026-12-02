"""Controller buttons inside texts: pictures of them are kept, their names are never translated."""
import re
from dataclasses import replace

import numpy as np

MARK = "[*]"                  # a button picture inside a text
TOKEN = re.compile(r"\[([^\[\]\s]{1,10})\]")
_NAMES = re.compile(r"(?<![\w\[\-])(L[123]|R[123])(?![\w\]\-])")
_WORDS = re.compile(r"(?<![\w\[])(touchpad|touch pad|OPTIONS|SHARE|CREATE)(?![\w\]])", re.I)
_VERB = re.compile(r"\b(press|hold|tap|push|use|release|mash|move)\b", re.I)
_SIGNS = re.compile(r"(?<!\S)[^\w\s]{0,2}[@©®Ⓐ-ⓩ△□○✕✖][^\w\s]{0,2}(?!\S)")
_SINGLE = re.compile(r"[^\w\s]{0,2}[A-Za-z0-9@©®][^\w\s]{0,2}|[LR][123]")
_ALWAYS = re.compile(r"[^\w\s]{0,2}[@©®][^\w\s]{0,2}")
AROUND = 0.42                 # strips above and below a letter that show a button's body
BODY = 26.0                   # brightness difference of a button's body to the background
GAP = 1.1                     # an unread button leaves at least this space, in line heights
MAX_GAP = 3.5
GAP_STROKES = 16.0
BADGE = 1.5                   # farthest edge of a button from its middle, in line heights


def tidy(text: str) -> str:
    """Button names and the odd signs OCR makes of button pictures become tokens."""
    text = _NAMES.sub(r"[\1]", text)
    if _VERB.search(text):
        text = _WORDS.sub(lambda m: f"[{m.group(1).replace(' ', '').upper()}]", text)
    return _SIGNS.sub(MARK, text)


def has_token(text: str) -> bool:
    return bool(TOKEN.search(text))


def fill_tokens(known: str, text: str) -> str:
    """A known line gets the names of the buttons that the game shows now."""
    names = TOKEN.findall(text)
    if len(names) != known.count(MARK):
        return known
    for name in names:
        known = known.replace(MARK, f"[{name}]" if name != "*" else "\0", 1)
    return known.replace("\0", MARK)


def plain(text: str) -> str:
    """Without any button, for judging and matching the words."""
    return re.sub(r"\s+", " ", TOKEN.sub(" ", text)).strip()


# pictures --------------------------------------------------------------------
def _gray(picture: np.ndarray, x0: float, y0: float, x1: float, y1: float) -> np.ndarray:
    height, width = picture.shape[:2]
    part = picture[max(0, int(y0)):min(height, int(np.ceil(y1))),
                   max(0, int(x0)):min(width, int(np.ceil(x1)))]
    return part.astype(np.float32).mean(axis=2) if part.size else np.zeros((1, 1), np.float32)


def _has_body(picture: np.ndarray, box, line, background: float) -> bool:
    """A button is drawn around its letter; a plain letter has empty space above and below."""
    x, y, w, h = box
    reach = max(4.0, AROUND * line.height)
    inset = 0.25 * w
    above = _gray(picture, x + inset, y - reach, x + w - inset, y - 1)
    below = _gray(picture, x + inset, y + h + 1, x + w - inset, y + h + reach)
    return all(float(np.percentile(np.abs(part - background), 80)) > BODY for part in (above, below))


def _badge(picture: np.ndarray, box, line, background: float, left: float, right: float):
    """The whole button around its letter: as far as its body reaches."""
    x, y, w, h = box
    middle_x, middle_y, reach = x + w / 2, y + h / 2, int(BADGE * line.height)

    def extent(dx: int, dy: int, most: float) -> float:
        far = 0.5 * (w if dx else h)
        for step in range(int(far), int(max(far, min(reach, most))) + 1):
            part = _gray(picture, middle_x + dx * step - (2 if dy else 0.5),
                         middle_y + dy * step - (2 if dx else 0.5),
                         middle_x + dx * step + (2 if dy else 0.5),
                         middle_y + dy * step + (2 if dx else 0.5))
            if abs(float(part.mean()) - background) > BODY:
                far = step
        return far
    up, down = extent(0, -1, reach), extent(0, 1, reach)
    half = max(up, down, 0.75 * line.height)          # buttons are as wide as they are tall
    west = max(extent(-1, 0, middle_x - left), min(half, middle_x - left))
    east = max(extent(1, 0, right - middle_x), min(half, right - middle_x))
    return (middle_x - west - 1, middle_y - half - 1, west + east + 2, 2 * half + 2)


def _is_word(text: str, words: list) -> bool:
    """"I" and, inside a sentence, "a" are words; over busy scenery they look like buttons."""
    if text.strip(".,'’!?") in ("I", "a"):
        return True
    sentence = any(any(c.islower() for c in w) for w, _ in words)
    return sentence and text.strip(".,") == "A"


def find_icons(picture: np.ndarray, line) -> tuple[str, tuple]:
    """(text with a mark for every button picture, boxes of the pictures)."""
    words = list(line.words)
    if not words:
        return line.text, ()
    background = float(np.median(_gray(picture, line.x, line.y, line.x + line.width,
                                       line.y + line.height)))
    parts, boxes, last = [], [], None
    for number, (text, box) in enumerate(words):
        icon = bool(_ALWAYS.fullmatch(text)) or (
            bool(_SINGLE.fullmatch(text)) and not _is_word(text, words)
            and _has_body(picture, box, line, background))
        if last is not None and not icon:
            gap = box[0] - last
            if GAP * line.height <= gap <= MAX_GAP * line.height:
                inner = _gray(picture, last + 0.3 * line.height, line.y, box[0] - 0.3 * line.height,
                              line.y + line.height)
                # a button is taller than the letters, unread letters are not
                middle = (last + gap / 2 - 0.3 * line.height, line.y, 0.6 * line.height,
                          line.height)
                if float(inner.std()) > GAP_STROKES and _has_body(picture, middle, line,
                                                                  background):
                    parts.append(MARK)
                    boxes.append((last + gap / 2 - 0.75 * line.height, line.y - 0.25 * line.height,
                                  1.5 * line.height, 1.5 * line.height))
        parts.append(MARK if icon else text)
        if icon:
            after = words[number + 1][1][0] - 2 if number + 1 < len(words) else np.inf
            before = words[number - 1][1][0] + words[number - 1][1][2] + 2 if number else -np.inf
            boxes.append(_badge(picture, box, line, background, before, after))
        last = box[0] + box[2] if not icon else boxes[-1][0] + boxes[-1][2]
    return " ".join(parts), tuple(boxes)


def trim_icons(line, text: str, boxes: tuple):
    """Buttons before or after a label stay as the game drew them; None when nothing is left."""
    parts, icons = text.split(" "), list(boxes)
    left, right = line.x, line.x + line.width
    verb = bool(_VERB.search(text))
    words = list(line.words)
    while parts and parts[0] == MARK:
        parts.pop(0)
        icons.pop(0)
        words.pop(0)
        left = words[0][1][0] if words else right
    while parts and parts[-1] == MARK and not verb:
        parts.pop()
        icons.pop()
        words.pop()
        right = words[-1][1][0] + words[-1][1][2] if words else left
    if not parts or right - left < 4:
        return None
    return replace(line, text=" ".join(parts), x=left, width=right - left, icons=tuple(icons))


# offline sentences -----------------------------------------------------------
_SENTENCE = re.compile(
    r"(?P<verb>press and hold|rapidly press|repeatedly press|press|hold|tap|push|mash|release|use)\s+"
    r"(?:the\s+)?(?P<token>\[[^\[\]\s]{1,10}\](?:\s*\+\s*\[[^\[\]\s]{1,10}\])*)"
    r"(?:\s+(?:button|trigger))?\s*(?P<rest>.*)", re.I | re.S)
_DO = {"press and hold": "düğmesini basılı tut", "hold": "düğmesini basılı tut",
       "rapidly press": "düğmesine art arda bas", "repeatedly press": "düğmesine art arda bas",
       "mash": "düğmesine art arda bas", "release": "düğmesini bırak", "use": "düğmesini kullan"}


def offline_with_buttons(text: str, translate) -> str:
    """The small offline model cannot handle buttons, so the sentence is built around them."""
    match = _SENTENCE.fullmatch(text.strip())
    if match is None:
        return translate(plain(text))
    token, do = match["token"], _DO.get(match["verb"].lower(), "düğmesine bas")
    rest = plain(match["rest"])
    if not rest.strip(" .!"):
        return f"{token} {do}"
    if rest.lower().startswith("to "):
        answer = translate(rest[3:]).strip()
        return f"{token} {do}: {answer[:1].lower()}{answer[1:]}"
    answer = translate(rest).strip()
    if re.search(r"için[.!]?$", answer):
        return f"{answer.rstrip('.!')} {token} {do}."
    return f"{token} {do}: {answer[:1].lower()}{answer[1:]}"
