"""What the laptop writes over the game, as small pictures for a television."""
import base64
import hashlib
import threading
import time
from dataclasses import dataclass, replace

from PySide6.QtCore import QBuffer, QIODevice, QRect
from PySide6.QtGui import QImage, QPainter

from .full_overlay import Item, ItemPainter, Placed
from .log import get_logger
from .tv_link import AGAIN, LinkError, post

WIDE, TALL = 1920, 1080
QUALITY = 88
AROUND = 0.6         # line heights of the picture around the letters: outline, shadow, backdrop
PAUSE = 0.12         # seconds between two sendings; the subtitle must not wait for the network
REMIND = 4.0         # seconds after which the television is told again what stands there
TIMEOUT = 4.0
SHAPE = 16 / 9       # of the game; a window of another shape has black bars
log = get_logger()

Area = tuple[float, float, float, float]


@dataclass(frozen=True)
class Piece:
    name: str            # the same for the same look
    box: Area            # x, y, w, h as shares of the game
    data: bytes


def game_area(window) -> Area:
    """The game inside the window without the black bars, as shares of the window."""
    width, height = window.width, window.height
    if abs(width / height / SHAPE - 1) < 0.005:
        return 0, 0, 1, 1
    if width / height > SHAPE:
        share = height * SHAPE / width
        return (1 - share) / 2, 0, share, 1
    share = width / SHAPE / height
    return 0, (1 - share) / 2, 1, share


def on_game(box, area: Area) -> Area:
    x, y, w, h = box
    return (x - area[0]) / area[2], (y - area[1]) / area[3], w / area[2], h / area[3]


def item_on_game(item: Item, area: Area) -> Item:
    def moved(box):
        return on_game(box, area) if box else box
    return replace(item, box=moved(item.box), patch_box=moved(item.patch_box),
                   scene_box=moved(item.scene_box), line_height=item.line_height / area[3])


class Canvas(ItemPainter):
    """Paints like the laptop does, but on a picture of the size of the television."""

    def __init__(self):
        self._profile, self._sides, self._placed = {}, [], []

    def width(self) -> int:
        return WIDE

    def height(self) -> int:
        return TALL

    def pieces(self, items: list[Item], profile: dict) -> list[Piece]:
        self._profile = profile
        self._placed = self.place(items)
        if not self._placed:
            return []
        image = QImage(WIDE, TALL, QImage.Format_ARGB32_Premultiplied)
        image.fill(0)
        painter = QPainter(image)
        self.paint(painter)
        painter.end()
        return [self._cut(image, rect) for rect in _joined([self._reach(p) for p in self._placed])]

    def _reach(self, placed: Placed) -> QRect:
        """Everything that is painted for one text."""
        item = placed.item
        edge = max(6, round(AROUND * item.line_height * TALL))
        rect = placed.rect.adjusted(-edge, -edge, edge, edge)
        if item.patch is not None and item.patch_box and not placed.beside:
            x, y, w, h = item.patch_box
            rect = rect.united(QRect(int(x * WIDE) - 1, int(y * TALL) - 1,
                                     int(w * WIDE) + 3, int(h * TALL) + 3))
        return rect.intersected(QRect(0, 0, WIDE, TALL))

    @staticmethod
    def _cut(image: QImage, rect: QRect) -> Piece:
        part = image.copy(rect)
        name = hashlib.blake2b(bytes(part.constBits()), digest_size=10).hexdigest()
        box = QBuffer()
        box.open(QIODevice.WriteOnly)
        part.save(box, "webp", QUALITY)
        return Piece(f"{name}-{rect.width()}x{rect.height()}",
                     (rect.x() / WIDE, rect.y() / TALL, rect.width() / WIDE, rect.height() / TALL),
                     bytes(box.data()))


def _joined(rects: list[QRect]) -> list[QRect]:
    """Rectangles that touch become one, so no letter is cut."""
    out: list[QRect] = []
    for rect in (r for r in rects if not r.isEmpty()):
        while near := [o for o in out if o.intersects(rect)]:
            for other in near:
                rect = rect.united(other)
                out.remove(other)
        out.append(rect)
    return sorted(out, key=lambda r: (r.y(), r.x()))


class Pictures:
    """Sends the newest pictures; one that the television has already is only named."""

    def __init__(self, told=lambda message: None, paint=None):
        self._told, self._told_at = told, -AGAIN
        self._paint = paint or Canvas().pieces
        self.pause, self.remind = PAUSE, REMIND
        self._target: tuple[str, int, str] | None = None
        self._next: tuple | None = None
        self._there: set[str] = set()
        self._sent, self._sent_at = None, -REMIND
        self._wanted = True         # "Her şeyi çevir" is on there
        self._ready, self._running = threading.Event(), True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def use(self, address: str, port: int, code: str) -> None:
        target = (address, port, code) if address else None
        if target != self._target:
            self._target, self._sent, self._there = target, None, set()

    def show(self, items: list, look: dict) -> None:
        if self._target is not None:
            self._next = (items, look)
            self._ready.set()

    def close(self) -> None:
        self._running = False
        self._ready.set()
        self._thread.join(3)

    def _run(self) -> None:
        while True:
            self._ready.wait()
            self._ready.clear()
            if not self._running:
                return
            wanted, target = self._next, self._target
            if wanted is None or target is None:
                continue
            if not self._wanted and time.monotonic() - self._sent_at < self.remind:
                continue
            try:
                self._send(self._paint(*wanted) if self._wanted else [], target)
            except LinkError as error:
                self._sent = None
                self._tell(str(error))
            except Exception:
                log.exception("TV resimleri")
            time.sleep(self.pause)

    def _send(self, pieces: list[Piece], target: tuple[str, int, str]) -> None:
        now = time.monotonic()
        names = [(p.name, p.box) for p in pieces]
        if self._wanted and names == self._sent and (
                not names or now - self._sent_at < self.remind):
            return
        answer = self._post(pieces, target)
        missing = set(answer.get("missing") or ())
        if missing:
            self._there -= missing
            answer = self._post(pieces, target)
        if answer.get("solo"):
            raise LinkError("Televizyonda görev \"Yalnız ekran\" olmalı")
        self._there = {p.name for p in pieces}
        self._sent, self._sent_at = names, now
        self._wanted = answer.get("all", True)
        if not self._wanted:
            self._sent = None        # sent anew when it is switched on again
        if answer.get("waiting") and pieces:
            self._tell("Televizyonda BAŞLAT'a bas")
        else:
            self._told_at = -AGAIN

    def _post(self, pieces: list[Piece], target: tuple[str, int, str]) -> dict:
        body = [{"name": p.name, "box": [round(v, 5) for v in p.box],
                 **({} if p.name in self._there else
                    {"data": base64.b64encode(p.data).decode()})} for p in pieces]
        return post(target[0], target[1], "/screen", {"code": target[2], "pieces": body}, TIMEOUT)

    def _tell(self, text: str) -> None:
        if time.monotonic() - self._told_at > AGAIN:
            self._told_at = time.monotonic()
            log.warning("TV: %s", text)
            self._told(text)
