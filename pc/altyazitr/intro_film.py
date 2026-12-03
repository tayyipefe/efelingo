"""Draws every picture of the opening film; knows nothing about windows or sound."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF,
                           QTransform)

from . import intro_logo as logo
from . import sketch
from .intro_script import (BY, ENGLISH, KEYS, LENGTH, STEPS, TURKISH, WORD, part, soft, spring)

PAGE, BLACK = QColor("#fcfcfb"), QColor("#0c0c0d")
SELECT, GUIDE, MEASURE = QColor("#2f6bff"), QColor(98, 120, 214, 150), QColor(208, 92, 190, 190)
LABEL, LABEL_TEXT = QColor(226, 226, 226, 235), QColor("#4a4a4a")
INK, NAVY, GOLD = sketch.BLUE, sketch.COVER, sketch.GOLD
RING = QColor("#aab3c8")
BASE = 0.55                  # the line the letters stand on, part of the height
SHARE = 0.72                 # of the width is for the finished name
E, F, L, N, G, O = 0, 1, WORD.index("l"), WORD.index("n"), WORD.index("g"), WORD.index("o")
LINE_Y, BY_Y, BY_SIZE = 190, 400, 165
HELD, HELD_SIZE = 128.0, 0.6     # how the pencil leans in a hand
HOME_TIP = QPointF(logo.THICK / 2, logo.PENCIL_TIP)
DRAGS = ("pad left", "pad right", "pad top", "grow", "tip")


def _between(a: QPointF, b: QPointF, share: float) -> QPointF:
    return a + (b - a) * share


class Film:
    def __init__(self):
        self._letters = logo.letters()
        self._tail, self._tail_line = logo.tail(), logo.tail_line()
        self._cover = logo.cover()
        self._words = {text: logo.word_in_bubble(text) for text in (ENGLISH, TURKISH)}
        self._by = QPainterPath()
        font = sketch.hand(100, bold=True)
        self._by.addText(0, 0, font, BY)
        self._by = QTransform().scale(BY_SIZE / 100, BY_SIZE / 100).map(self._by)
        self._set(1920, 1080, 0)

    # where everything is --------------------------------------------------------------
    def _set(self, w: float, h: float, at: float) -> None:
        self._w, self._h, self._at = w, h, at
        _, begin, end = logo.places(WORD, 1, 1)
        self._size = min(w * SHARE / (end - begin), h * 0.4 / 1400)
        self._x, begin, end = logo.places(WORD, soft(part("pad right", at)),
                                          soft(part("cover", at)))
        self._left = w / 2 - self._size * (begin + end) / 2
        self._pad = logo.pad(*(soft(part(f"pad {side}", at)) for side in ("left", "right", "top")))

    def _spot(self, letter: int, point: QPointF) -> QPointF:
        return QPointF(self._left + self._size * (self._x[letter] + point.x()),
                       self._h * BASE + self._size * point.y())

    def _letter(self, letter: int) -> QTransform:
        return QTransform.fromTranslate(*self._spot(letter, QPointF()).toTuple()).scale(
            self._size, self._size)

    def notebook_place(self, w: float, h: float) -> QRectF:
        """Where the notebook stands when the film is over."""
        self._set(w, h, LENGTH)
        return self._letter(E).mapRect(logo.COVER)

    # drawing ---------------------------------------------------------------------------
    def draw(self, p: QPainter, w: int, h: int, at: float, notebook: bool = True) -> None:
        self._set(w, h, at)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.fillRect(QRectF(0, 0, w, h), PAGE)
        p.setPen(Qt.NoPen)
        self._guides(p)
        self._ink(p)
        for n, name in enumerate(WORD):
            if at >= KEYS[n]:
                self._one(p, n, name, notebook)
        self._caret(p)
        self._pencil(p)
        self._selections(p)
        self._cursor(p)
        shade = 1 - min(1.0, at / 0.3)
        if shade > 0:
            p.fillRect(QRectF(0, 0, w, h), QColor(0, 0, 0, round(255 * shade)))

    def _one(self, p: QPainter, n: int, name: str, notebook: bool) -> None:
        where = self._letter(n)
        if n == L:
            return                      # the pencil is drawn above everything
        if n == E and part("cover fill", self._at) > 0:
            if notebook:
                self.notebook(p, where.mapRect(logo.COVER), part("cover fill", self._at),
                              part("rings", self._at), part("color", self._at))
            return
        p.setPen(Qt.NoPen)
        p.setBrush(BLACK)
        if n == N:
            p.drawPolygon(where.map(QPolygonF(self._pad)))
            self._buttons(p, where)
            return
        p.drawPath(where.map(self._letters[name]))
        if n == O:
            self._bubble(p, where)

    def _buttons(self, p: QPainter, where: QTransform) -> None:
        p.setBrush(PAGE)
        size = part("cross", self._at)
        if size > 0:
            p.drawPath(where.map(logo.cross(spring(size))))
        for number in range(4):
            size = part(f"button {number + 1}", self._at)
            if size > 0:
                p.drawPath(where.map(logo.button(number, spring(size))))

    def _bubble(self, p: QPainter, where: QTransform) -> None:
        fill = part("tail fill", self._at)
        if fill > 0:
            p.setBrush(QColor(BLACK.red(), BLACK.green(), BLACK.blue(), round(255 * fill)))
            p.drawPath(where.map(self._tail))
        hi, selam = part("hi", self._at), part("selam", self._at)
        if hi <= 0:
            return
        turned = selam >= 0.5
        high = spring(hi) if selam <= 0 else abs(1 - 2 * selam)
        wide = spring(hi) if selam <= 0 else 1.0
        word = QTransform(where).translate(logo.HOLE.x(), logo.HOLE.y()).scale(wide, high).map(
            self._words[TURKISH if turned else ENGLISH])
        p.setBrush(INK if turned else BLACK)
        p.drawPath(word)

    def notebook(self, p: QPainter, rect: QRectF, fill: float = 1, rings: float = 1,
                 color: float = 1) -> None:
        """The E as a notebook, anywhere."""
        where = QTransform.fromTranslate(rect.left(), rect.top()).scale(
            rect.width() / logo.COVER.width(), rect.height() / logo.COVER.height()).translate(
            -logo.COVER.left(), -logo.COVER.top())
        page, letter = where.map(self._cover), where.map(self._letters["E"])
        p.save()
        p.setPen(Qt.NoPen)
        p.setBrush(BLACK)
        p.drawPath(letter)
        if fill < 1:             # the page lands under the letter
            middle, big = page.boundingRect().center(), 0.86 + 0.14 * spring(fill)
            land = QTransform.fromTranslate(middle.x(), middle.y()).scale(big, big).translate(
                -middle.x(), -middle.y())
            page, letter = land.map(page), land.map(letter)
        p.drawPath(page)
        p.setBrush(PAGE)
        p.drawPath(letter)
        if color > 0:
            flood = QPainterPath()
            middle = page.boundingRect().center()
            radius = soft(color) * math.hypot(rect.width(), rect.height()) * 0.56
            flood.addEllipse(middle, radius, radius)
            p.setBrush(NAVY)
            p.drawPath(page.intersected(flood))
            p.setBrush(GOLD)
            p.drawPath(letter.intersected(flood))
        unit = rect.height() / logo.COVER.height()
        for number in range(logo.RINGS):
            shown = min(1.0, max(0.0, rings * 1.6 - number * 0.6 / (logo.RINGS - 1)))
            if shown <= 0:
                continue
            ring = where.mapRect(logo.ring(number))
            ring.setWidth(ring.width() * spring(shown))
            p.setBrush(PAGE)
            p.drawRoundedRect(ring.adjusted(-9 * unit, -9 * unit, 9 * unit, 9 * unit),
                              30 * unit, 30 * unit)
            p.setBrush(RING if color >= 1 else BLACK)
            p.drawRoundedRect(ring, 21 * unit, 21 * unit)
        p.restore()

    # the pencil and what it writes ---------------------------------------------------------
    def _line(self) -> QPainterPath:
        a = self._spot(E, QPointF(30, LINE_Y))
        b = self._spot(G, QPointF(-60, LINE_Y))
        one = self._size
        return sketch.smooth([a, _between(a, b, 0.3) + QPointF(0, -16 * one),
                              _between(a, b, 0.65) + QPointF(0, 14 * one),
                              b + QPointF(0, -26 * one)])

    def _by_place(self) -> QPointF:
        return self._spot(F, QPointF(-320, BY_Y))

    def _ink(self, p: QPainter) -> None:
        done = part("line", self._at)
        if done > 0:
            path, whole = self._line(), QPainterPath()
            steps = max(2, round(60 * done))
            whole.moveTo(path.pointAtPercent(0))
            for k in range(1, steps + 1):
                whole.lineTo(path.pointAtPercent(done * k / steps))
            p.setPen(QPen(INK, 24 * self._size, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawPath(whole)
        written = part("by", self._at)
        if written > 0:
            place = self._by_place()
            text = QTransform.fromTranslate(place.x(), place.y()).scale(
                self._size, self._size).map(self._by)
            box = text.boundingRect()
            p.save()
            p.setClipRect(QRectF(box.left(), box.top() - 4, box.width() * written,
                                 box.height() + 8))
            p.setPen(Qt.NoPen)
            p.setBrush(INK)
            p.drawPath(text)
            p.restore()

    def _tip_at(self) -> tuple[QPointF, float]:
        """Where the pencil's tip is now and how much the pencil is in the hand."""
        at, home = self._at, self._spot(L, HOME_TIP)
        if at < STEPS["lift"].start or at >= STEPS["back"].end:
            return home, 0.0
        line, place = self._line(), self._by_place()
        box = self._by.boundingRect()
        begin = place + QPointF(box.left() * self._size, 0)
        if at < STEPS["lift"].end:
            share = soft(part("lift", at))
            high = QPointF(0, -90 * self._size * math.sin(math.pi * share))
            return _between(home, line.pointAtPercent(0), share) + high, share
        if at < STEPS["line"].end:
            return line.pointAtPercent(part("line", at)), 1.0
        if at < STEPS["over"].end:
            return _between(line.pointAtPercent(1), begin, soft(part("over", at))), 1.0
        written = part("by", at)
        end = begin + QPointF(box.width() * self._size * written,
                              -BY_SIZE * self._size * (0.25 + 0.22 * math.sin(written * 70)))
        if at < STEPS["back"].start:
            return end, 1.0
        share = soft(part("back", at))
        return _between(end, home, share), 1 - share

    def _pencil(self, p: QPainter) -> None:
        if self._at < KEYS[L]:
            return
        black, white = logo.pencil(spring(part("grow", self._at)) if part("grow", self._at) else 0,
                                   spring(part("tip", self._at)) if part("tip", self._at) else 0)
        tip, held = self._tip_at()
        size = self._size * (1 + (HELD_SIZE - 1) * held)
        where = QTransform.fromTranslate(tip.x(), tip.y()).rotate(HELD * held).scale(
            size, size).translate(-HOME_TIP.x(), -HOME_TIP.y())
        p.setPen(QPen(PAGE, 22 * size * held) if held else Qt.NoPen)
        p.setBrush(BLACK)
        p.drawPath(where.map(black))
        p.setPen(Qt.NoPen)
        if held:                # the line around it keeps it apart from the letters below
            p.drawPath(where.map(black))
        p.setBrush(PAGE)
        p.drawPath(where.map(white))

    # what a designer sees -------------------------------------------------------------------
    def _during(self, *names: str, before: float = 0.06, after: float = 0.1) -> bool:
        return STEPS[names[0]].start - before <= self._at <= STEPS[names[-1]].end + after

    def _guides(self, p: QPainter) -> None:
        def down(x, color):
            p.setPen(QPen(color, 1))
            p.drawLine(QPointF(x, 0), QPointF(x, self._h))

        def across(y, color):
            p.setPen(QPen(color, 1))
            p.drawLine(QPointF(0, y), QPointF(self._w, y))
        if self._during("pad left", "pad right", after=0.0):
            across(self._spot(N, QPointF()).y(), GUIDE)
        if self._during("pad top"):
            across(self._spot(N, QPointF(0, -logo.SMALL)).y(), GUIDE)
            down(self._spot(N, QPointF(logo.PAD_WIDTH / 2, 0)).x(), MEASURE)
        if self._during("grow"):
            down(self._spot(L, HOME_TIP).x(), GUIDE)
            top = -logo.TALL + (logo.PENCIL_TOP + logo.TALL) * soft(part("grow", self._at))
            across(self._spot(L, QPointF(0, top)).y(), MEASURE)
        if self._during("tip"):
            down(self._spot(L, HOME_TIP).x(), MEASURE)

    def _selections(self, p: QPainter) -> None:
        if self._during("pad left", "pad top", before=0.1):
            spots = [self._letter(N).map(q) for q in self._pad]
            p.setPen(QPen(SELECT, 1.4))
            p.setBrush(Qt.NoBrush)
            p.drawPolygon(QPolygonF(spots))
            self._handles(p, logo.corners(spots))
        if self._during("tail", "tail fill", before=0.05, after=0.0):
            self._pen_line(p, self._letter(O).map(self._tail_line), part("tail", self._at),
                           [self._letter(O).map(q) for q in logo.TAIL])
        if self._during("grow", "tip"):
            box = self._letter(L).mapRect(logo.pencil(
                soft(part("grow", self._at)), soft(part("tip", self._at)))[0].boundingRect())
            p.setPen(QPen(SELECT, 1.2))
            p.setBrush(Qt.NoBrush)
            p.drawRect(box)
            self._handles(p, [box.topLeft(), QPointF(box.center().x(), box.top()), box.topRight(),
                              QPointF(box.left(), box.center().y()),
                              QPointF(box.right(), box.center().y()), box.bottomLeft(),
                              QPointF(box.center().x(), box.bottom()), box.bottomRight()])
        if self._during("cover", "cover fill", before=0.05, after=0.0):
            path, rect = self._cover_line(), self._letter(E).mapRect(logo.COVER)
            self._pen_line(p, path, part("cover", self._at),
                           [rect.bottomLeft(), rect.topLeft(), rect.topRight(),
                            rect.bottomRight()])

    def _cover_line(self) -> QPainterPath:
        """Round the notebook, beginning at the lower left."""
        rect, r = self._letter(E).mapRect(logo.COVER), 70 * self._size
        path = QPainterPath(QPointF(rect.left(), rect.bottom() - r))
        for corner, x, y in ((rect.topLeft(), r, 0), (rect.topRight(), 0, r),
                             (rect.bottomRight(), -r, 0), (rect.bottomLeft(), 0, -r)):
            path.lineTo(corner - QPointF(y, -x) if x else corner - QPointF(y, 0)
                        if y > 0 else corner + QPointF(-y, 0))
            path.quadTo(corner, corner + QPointF(x, y))
        return path

    def _pen_line(self, p: QPainter, path: QPainterPath, done: float, spots: list) -> None:
        shown = QPainterPath(path.pointAtPercent(0))
        steps = max(1, round(70 * done))
        for k in range(1, steps + 1):
            shown.lineTo(path.pointAtPercent(done * k / steps))
        p.setPen(QPen(SELECT, 1.8))
        p.setBrush(Qt.NoBrush)
        p.drawPath(shown)
        passed = [q for k, q in enumerate(spots) if done >= k / len(spots)]
        self._handles(p, passed)

    def _handles(self, p: QPainter, spots: list) -> None:
        half = max(2.5, self._h * 0.0035)
        p.setPen(QPen(SELECT, 1.3))
        p.setBrush(Qt.white)
        for q in spots:
            p.drawRect(QRectF(q.x() - half, q.y() - half, 2 * half, 2 * half))

    def _caret(self, p: QPainter) -> None:
        typed = sum(self._at >= key for key in KEYS)
        if self._at > STEPS["type"].end + 0.25 or self._at < 0.2:
            return
        x = -20 if typed == 0 else logo.WIDTH[WORD[typed - 1]] + 30
        foot = self._spot(max(0, typed - 1), QPointF(x, 70))
        p.setPen(QPen(SELECT, max(1.5, 10 * self._size)))
        p.drawLine(foot, foot - QPointF(0, 900 * self._size))

    # the cursor ---------------------------------------------------------------------------
    def _stops(self) -> list[tuple]:
        """From when to when the cursor does something, where, and with which tool."""
        def on(name, where, tool="arrow"):
            return STEPS[name].start, STEPS[name].end, where, tool

        def screen(x, y):
            return lambda: QPointF(x * self._w, y * self._h)
        corner = logo.SAMPLES
        near = self._letter(O).map(logo.TAIL[2])
        stops = [(1.0, 1.0, screen(0.8, 0.86), "arrow"),
                 on("pad left", lambda: self._spot(N, self._pad[0])),
                 on("pad right", lambda: self._spot(N, self._pad[3 * corner])),
                 on("pad top", lambda: self._spot(N, self._pad[corner + corner // 2])),
                 on("cross", lambda: self._spot(N, logo.CROSS))]
        for number, (x, y) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))):
            spot = logo.BUTTONS + QPointF(72 * x, 72 * y)
            stops.append(on(f"button {number + 1}", lambda spot=spot: self._spot(N, spot)))
        stops += [on("tail", lambda: self._letter(O).map(
                      self._tail_line.pointAtPercent(part("tail", self._at))), "pen"),
                  (4.4, 5.05, lambda: near + QPointF(0.03, 0.06) * self._h, "pen"),
                  on("grow", lambda: self._spot(L, QPointF(logo.THICK / 2, -logo.TALL + (
                      logo.PENCIL_TOP + logo.TALL) * spring(part("grow", self._at)) if part(
                      "grow", self._at) else -logo.TALL))),
                  on("tip", lambda: self._spot(L, QPointF(logo.THICK / 2, logo.PENCIL_TIP * part(
                      "tip", self._at)))),
                  (6.9, 7.7, screen(0.86, 0.24), "arrow"),
                  on("cover", lambda: self._cover_line().pointAtPercent(
                      part("cover", self._at)), "pen"),
                  (9.0, 9.1, lambda: self._spot(E, QPointF(-230, 190)), "pen"),
                  (9.7, 9.7, screen(-0.04, 1.06), "arrow")]
        return stops

    def _cursor(self, p: QPainter) -> None:
        at, stops = self._at, self._stops()
        if not stops[0][0] <= at < stops[-1][0]:
            return
        for now, after in zip(stops, stops[1:]):
            if at <= now[1]:
                spot, tool = now[2](), now[3]
                break
            if at < after[0]:
                share = soft((at - now[1]) / (after[0] - now[1]))
                spot, tool = _between(now[2](), after[2](), share), (now if share < 0.5 else after)[3]
                break
        self._draw_tool(p, spot, tool)
        for name in DRAGS:
            if self._during(name, before=0.0, after=0.05):
                self._measure(p, spot, name)

    def _draw_tool(self, p: QPainter, spot: QPointF, tool: str) -> None:
        size = self._h * 0.0019
        if tool == "arrow":
            path = QPainterPath(QPointF(0, 0))
            for x, y in ((0, 17), (4.1, 13.2), (7, 19.6), (9.9, 18.3), (7.1, 12.1), (12.4, 12.1)):
                path.lineTo(x, y)
        else:
            path = QPainterPath(QPointF(0, 0))
            path.lineTo(10.5, 4.2)
            path.quadTo(14.5, 9, 13.6, 13.6)
            path.quadTo(9, 14.5, 4.2, 10.5)
        path.closeSubpath()
        where = QTransform.fromTranslate(spot.x(), spot.y()).scale(size, size)
        p.setPen(QPen(Qt.white, 1.6 * size, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(BLACK)
        if tool == "pen":
            foot = QPainterPath()
            foot.addRoundedRect(QRectF(13.4, -3.6, 5.4, 7.2), 1, 1)
            p.drawPath(QTransform(where).rotate(45).map(foot))
        p.drawPath(where.map(path))
        if tool == "pen":
            p.setPen(QPen(Qt.white, 0.9 * size))
            p.drawLine(where.map(QPointF(1.5, 1.5)), where.map(QPointF(7, 7)))
            p.setBrush(Qt.white)
            p.setPen(Qt.NoPen)
            p.drawEllipse(where.map(QPointF(8, 8)), 1.5 * size, 1.5 * size)

    def _measure(self, p: QPainter, spot: QPointF, name: str) -> None:
        """The small grey label that tells how far something was dragged."""
        now, self._at = self._at, STEPS[name].start
        start = next(s for s in self._stops() if s[:2] == (STEPS[name].start, STEPS[name].end))[2]
        self._set(self._w, self._h, self._at)
        begin = start()
        self._set(self._w, self._h, now)
        moved = (spot - begin) / self._size / 10
        font = QFont("Segoe UI")
        font.setPixelSize(max(8, round(self._h * 0.0135)))
        text = [f"dX: {moved.x():.2f} px".replace(".", ","),
                f"dY: {moved.y():.2f} px".replace(".", ",")]
        metrics = QFontMetricsF(font)
        wide = max(metrics.horizontalAdvance(t) for t in text) + metrics.height()
        box = QRectF(spot.x() + self._h * 0.028, spot.y() + self._h * 0.028, wide,
                     2.5 * metrics.height())
        p.setPen(Qt.NoPen)
        p.setBrush(LABEL)
        p.drawRoundedRect(box, 4, 4)
        p.setFont(font)
        p.setPen(LABEL_TEXT)
        p.drawText(box.adjusted(metrics.height() / 2, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter,
                   "\n".join(text))
