"""The opening film on the whole screen. A key or a click ends it."""
import math
import random
import winsound
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QPointF, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QCursor, QFont, QFontMetricsF, QGuiApplication, QImage,
                           QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                           QRadialGradient)
from PySide6.QtWidgets import QWidget

from .intro_script import LENGTH, SCENES, credit_place, scene_at
from .intro_sound import make_sound, make_whoosh
from .log import get_logger

SOUND_FILE = "jenerik-1.wav"     # another number when the music changes
EXIT_FILE = "gecis-1.wav"
STEP_MS = 16
EXIT = 1.4                       # seconds in which the window grows out of the film
GROWN = 0.55                     # part of it after which the window has its size
DARK_MS = 80                     # the dark screen is there before anything is prepared
SPARKS = 60
BAR = 0.115                      # height of the black bars above and below
GOLD = ((255, 246, 205), (240, 190, 84), (138, 88, 20))
SILVER = ((255, 255, 255), (214, 220, 230), (140, 150, 168))
TITLE_FONT, SMALL_FONT = "Georgia", "Segoe UI"
DUST = 70
ROUGH = 5                        # soft light is drawn this much smaller and then enlarged
BEAMS = ((0.16, 0.9, 0.0), (0.36, -0.7, 1.3), (0.64, 0.8, 2.2), (0.84, -0.9, 3.4))
log = get_logger()


def play(path: Path) -> None:
    winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC
                       | winsound.SND_NODEFAULT)


def silence() -> None:
    winsound.PlaySound(None, 0)


def _smooth(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


class Intro(QWidget):
    opening = Signal()       # the window may open now, behind the film
    finished = Signal()

    def __init__(self, folder: Path):
        super().__init__()
        self._folder, self._done, self._loud = Path(folder), False, False
        self.at = 0.0
        self.goal = lambda: None         # (place on the screen, picture) of the window
        self._leaving, self._left = False, None
        self._last, self._window = None, None
        self._clock = QElapsedTimer()
        self._timer = QTimer(self, interval=STEP_MS, timerType=Qt.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._drawn: dict = {}           # letters and backgrounds that stay the same
        chance = random.Random(7)
        self._sparks = [(chance.uniform(0, math.tau), chance.uniform(0.3, 1), chance.random())
                        for _ in range(SPARKS)]
        self._dust = [(chance.random(), chance.random(), chance.uniform(0.3, 1), chance.random())
                      for _ in range(DUST)]
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setCursor(Qt.BlankCursor)
        self.setFocusPolicy(Qt.StrongFocus)

    # playing -------------------------------------------------------------------------
    def start(self, prepare=None) -> None:
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        self.setGeometry(screen.geometry())
        self.show()
        self.raise_()
        self.activateWindow()
        if prepare is None:
            self._roll()
        else:
            QTimer.singleShot(DARK_MS, lambda: self._roll(prepare))

    def _roll(self, prepare=None) -> None:
        if prepare is not None:
            try:
                prepare()       # everything slow happens before the first picture
            except Exception:
                log.exception("Program hazırlanamadı")
            self.raise_()
            self.activateWindow()
        if self._done:
            return
        self._sound(SOUND_FILE, lambda: make_sound())
        self._clock.start()
        self._timer.start()

    def _sound(self, name: str, make) -> None:
        try:
            path = self._folder / name
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(make())
            play(path)
            self._loud = True
        except Exception:      # a film without sound is better than no program
            log.exception("Jenerik sesi çalınamadı")

    def _tick(self) -> None:
        self.at = self._clock.elapsed() / 1000
        self._step()

    def _step(self) -> None:
        if not self._leaving:
            if self.at >= LENGTH:
                self.leave()
            self.update()
            return
        if self._left is None:
            self._left = self.at    # the window took a moment to open
        part = self._exit_part()
        if part >= 1:
            self.finish()
            return
        self.setWindowOpacity(1 - _smooth((part - GROWN) / (1 - GROWN)))
        self.update()

    @property
    def leaving(self) -> bool:
        return self._leaving

    def _exit_part(self) -> float:
        return 0.0 if self._left is None else min(1.0, (self.at - self._left) / EXIT)

    def leave(self) -> None:
        """The window opens behind the film and then takes its place."""
        if self._done:
            return
        if self._leaving:
            self.finish()
            return
        if self.width() > 0:
            sharp = self.devicePixelRatioF()
            last = QPixmap(self.size() * sharp)
            last.setDevicePixelRatio(sharp)
            painter = QPainter(last)
            self._leaving = True       # the last picture is without the hint
            self.draw(painter, self.width(), self.height())
            painter.end()
            self._last = last
        self._leaving = True
        if self._loud:
            silence()
        self._sound(EXIT_FILE, lambda: make_whoosh())
        self.opening.emit()
        self._window = self.goal()
        self.raise_()
        if not self._clock.isValid():
            self._clock.start()
        if not self._timer.isActive() and self.isVisible():
            self._timer.start()

    def finish(self) -> None:
        if self._done:
            return
        self._done = True
        self._timer.stop()
        if self._loud:
            silence()
        self.hide()
        self.finished.emit()

    def keyPressEvent(self, event):
        self.leave()

    def mousePressEvent(self, event):
        self.leave()

    def closeEvent(self, event):
        self.finish()

    # drawing -------------------------------------------------------------------------
    def paintEvent(self, event):
        painter = QPainter(self)
        self.draw(painter, self.width(), self.height())

    def draw(self, p: QPainter, w: int, h: int) -> None:
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        if self._leaving and self._last is not None:
            self._way_out(p, w, h, self._exit_part())
            return
        scene, part = scene_at(self.at)
        p.drawPixmap(0, 0, self._backdrop(scene.kind, w, h))
        {"studio": self._studio, "credit": self._credit, "star": self._star,
         "title": self._title}[scene.kind](p, w, h, scene, part)
        p.setOpacity(1)
        bar = round(h * BAR)
        p.fillRect(0, 0, w, bar, Qt.black)
        p.fillRect(0, h - bar, w, bar, Qt.black)
        shade = 1 - min(1.0, self.at / 0.5)
        if shade > 0:
            p.fillRect(0, 0, w, h, QColor(0, 0, 0, round(255 * shade)))
        if not self._leaving:
            self._hint(p, w, h, bar)

    def _way_out(self, p: QPainter, w: int, h: int, part: float) -> None:
        """The last picture falls back, the window comes out of it in a frame of gold."""
        grown = _smooth(part / GROWN)
        p.fillRect(0, 0, w, h, Qt.black)
        p.setOpacity(1 - 0.75 * grown)
        zoom = 1 + 0.12 * grown
        p.drawPixmap(QRectF(w / 2 - w * zoom / 2, h / 2 - h * zoom / 2, w * zoom, h * zoom),
                     self._last, QRectF(self._last.rect()))
        p.setOpacity(1)
        middle = QPointF(w / 2, h / 2)
        self._burst(p, middle, h, part)
        if self._window is None:
            return
        place, shot = self._window
        goal = QRectF(QRect(place).translated(-self.geometry().topLeft()))
        size = 0.35 + 0.65 * grown
        center = middle + (goal.center() - middle) * grown
        rect = QRectF(center.x() - goal.width() * size / 2, center.y() - goal.height() * size / 2,
                      goal.width() * size, goal.height() * size)
        seen = _smooth(part / 0.3)
        p.setBrush(Qt.NoBrush)
        fading = 1 - _smooth((part - 0.5) / 0.4)
        for wide, strength in ((0.05, 16), (0.03, 26), (0.014, 60), (0.004, 200)):
            p.setPen(QPen(QColor(255, 205, 120, round(strength * seen * fading)), h * wide,
                          Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.drawRoundedRect(rect, 8, 8)
        p.setOpacity(seen)
        p.drawPixmap(rect, shot, QRectF(shot.rect()))
        p.setOpacity(1)
        shine = (part - 0.35) / 0.4
        if 0 < shine < 1:
            x = rect.left() + rect.width() * (1.3 * shine - 0.15)
            light = QRadialGradient(QPointF(x, rect.center().y()), rect.height() * 0.6)
            light.setColorAt(0, QColor(255, 240, 200, round(70 * math.sin(math.pi * shine))))
            light.setColorAt(1, QColor(255, 240, 200, 0))
            p.save()
            p.setClipRect(rect)
            p.setCompositionMode(QPainter.CompositionMode_Plus)
            p.fillRect(rect, light)
            p.restore()

    def _burst(self, p: QPainter, middle: QPointF, h: int, part: float) -> None:
        p.setPen(Qt.NoPen)
        for angle, speed, phase in self._sparks:
            far = h * (0.1 + 0.85 * speed * _smooth(part / 0.9))
            light = max(0.0, 1 - part / (0.5 + 0.4 * phase))
            p.setBrush(QColor(255, 214, 150, round(170 * light)))
            size = h * 0.0035 * (0.5 + phase)
            p.drawEllipse(middle + QPointF(math.cos(angle) * far * 1.5, math.sin(angle) * far),
                          size, size)

    def _hint(self, p: QPainter, w: int, h: int, bar: int) -> None:
        p.setOpacity(0.45 * _smooth((self.at - 1.0) / 0.6))
        font = QFont(SMALL_FONT)
        font.setPixelSize(max(9, round(h * 0.02)))
        p.setFont(font)
        p.setPen(Qt.white)
        p.drawText(QRectF(0, h - bar, w - h * 0.04, bar), Qt.AlignRight | Qt.AlignVCenter,
                   "Geçmek için tıkla")
        p.setOpacity(1)

    def _backdrop(self, kind: str, w: int, h: int) -> QPixmap:
        key = ("back", kind, w, h)
        if key not in self._drawn:
            pixmap = QPixmap(w, h)
            painter = QPainter(pixmap)
            colors = {"studio": ("#05070f", "#131c3c", "#3a2a4d"),
                      "credit": ("#06090c", "#0d1a20", "#2a1a10"),
                      "star": ("#120503", "#3a0f08", "#6d2a0c"),
                      "title": ("#030407", "#0a0f1e", "#1c1430")}[kind]
            sky = QLinearGradient(0, 0, 0 if kind == "studio" else w, h)
            for at, color in zip((0, 0.6, 1), colors):
                sky.setColorAt(at, QColor(color))
            painter.fillRect(0, 0, w, h, sky)
            glow = QRadialGradient(QPointF(w / 2, h * 0.5), w * 0.55)
            glow.setColorAt(0, QColor(255, 190, 110, 46))
            glow.setColorAt(1, QColor(0, 0, 0, 0))
            painter.fillRect(0, 0, w, h, glow)
            edge = QRadialGradient(QPointF(w / 2, h / 2), w * 0.72)
            edge.setColorAt(0.45, QColor(0, 0, 0, 0))
            edge.setColorAt(1, QColor(0, 0, 0, 210))
            painter.fillRect(0, 0, w, h, edge)
            if kind in ("studio", "title"):
                chance = random.Random(3)
                painter.setPen(Qt.NoPen)
                for _ in range(150):
                    size = chance.uniform(0.4, 1.5) * h / 900
                    painter.setBrush(QColor(255, 255, 255, chance.randint(40, 190)))
                    painter.drawEllipse(QPointF(chance.random() * w, chance.random() * h * 0.8),
                                        size, size)
            painter.end()
            self._drawn[key] = pixmap
        return self._drawn[key]

    def _letters(self, text: str, pixels: float, colors, spacing: float, font_name: str,
                 glow: int = 70) -> QPixmap:
        """Metal letters with a soft shine, drawn once and then only moved."""
        key = ("text", text, round(pixels), colors, spacing, font_name)
        if key not in self._drawn:
            font = QFont(font_name, weight=QFont.Bold)
            font.setPixelSize(max(6, round(pixels)))
            font.setLetterSpacing(QFont.AbsoluteSpacing, spacing * pixels)
            metrics = QFontMetricsF(font)
            room = pixels * 0.5
            wide = metrics.horizontalAdvance(text) - spacing * pixels
            pixmap = QPixmap(round(wide + 2 * room) + 1, round(metrics.height() + 2 * room) + 1)
            pixmap.fill(Qt.transparent)
            painter = QPainter(pixmap)
            painter.setRenderHint(QPainter.Antialiasing)
            path = QPainterPath()
            path.addText(room, room + metrics.ascent(), font, text)
            painter.setRenderHint(QPainter.SmoothPixmapTransform)
            for blur in (0.16, 0.06):
                painter.drawImage(QRectF(pixmap.rect()),
                                  self._blurred(path, pixmap.size(), QColor(*colors[1], glow),
                                                max(2, round(pixels * blur))))
            painter.fillPath(path.translated(pixels * 0.025, pixels * 0.04), QColor(0, 0, 0, 190))
            metal = QLinearGradient(0, room, 0, room + metrics.height())
            for at, color in ((0.18, colors[0]), (0.5, colors[1]), (0.56, colors[2]),
                              (0.82, colors[0])):
                metal.setColorAt(at, QColor(*color))
            painter.fillPath(path, metal)
            painter.strokePath(path, QPen(QColor(255, 255, 255, 60), max(0.6, pixels * 0.008)))
            painter.end()
            self._drawn[key] = pixmap
        return self._drawn[key]

    @staticmethod
    def _blurred(path: QPainterPath, size, color: QColor, blur: int) -> QImage:
        image = QImage(size, QImage.Format_ARGB32_Premultiplied)
        image.fill(Qt.transparent)
        painter = QPainter(image)
        painter.fillPath(path, color)
        painter.end()
        for _ in range(2):
            small = image.scaled(max(1, size.width() // blur), max(1, size.height() // blur),
                                 Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            image = small.scaled(size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        return image

    @staticmethod
    def _soft(p: QPainter, w: int, h: int, paint) -> None:
        """Light with soft edges: drawn small, shown large."""
        image = QImage(w // ROUGH + 1, h // ROUGH + 1, QImage.Format_ARGB32_Premultiplied)
        image.fill(Qt.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.scale(1 / ROUGH, 1 / ROUGH)
        paint(painter)
        painter.end()
        p.drawImage(QRectF(0, 0, image.width() * ROUGH, image.height() * ROUGH), image)

    @staticmethod
    def _put(p: QPainter, pixmap: QPixmap, x: float, y: float, scale: float = 1.0,
             opacity: float = 1.0) -> None:
        wide, tall = pixmap.width() * scale, pixmap.height() * scale
        p.setOpacity(min(1.0, max(0.0, opacity)))
        p.drawPixmap(QRectF(x - wide / 2, y - tall / 2, wide, tall), pixmap,
                     QRectF(pixmap.rect()))
        p.setOpacity(1)

    def _float_dust(self, p: QPainter, w: int, h: int, color=(255, 214, 150)) -> None:
        p.setPen(Qt.NoPen)
        for x, y, size, phase in self._dust:
            left = (x + self.at * 0.015 * size + 0.01 * math.sin(self.at + 6 * phase)) % 1 * w
            top = (y - self.at * 0.03 * size) % 1 * h
            light = 0.5 + 0.5 * math.sin(self.at * 1.7 + 7 * phase)
            radius = size * h * 0.0042
            p.setBrush(QColor(*color, round(20 + 70 * light * size)))
            p.drawEllipse(QPointF(left, top), radius, radius)

    # scenes --------------------------------------------------------------------------
    def _studio(self, p: QPainter, w: int, h: int, scene, part: float) -> None:
        self._soft(p, w, h, lambda soft: self._beams(soft, w, h))
        rise = _smooth(part / 0.45)
        letters = self._letters(scene.name, h * 0.15, GOLD, 0.06, TITLE_FONT, 110)
        fit = min(1.0, w * 0.86 / letters.width())
        self._put(p, letters, w / 2, h * (0.62 - 0.14 * rise), fit * (0.72 + 0.28 * rise
                  + 0.04 * part), rise)
        small = self._letters(scene.joke, h * 0.042, SILVER, 0.12, SMALL_FONT, 30)
        self._put(p, small, w / 2, h * 0.64, 1, _smooth((part - 0.45) / 0.2))

    def _beams(self, p: QPainter, w: int, h: int) -> None:
        for x, speed, phase in BEAMS:
            angle = math.sin(self.at * speed + phase) * 0.55
            foot, far = QPointF(x * w, h * 0.92), h * 1.25
            light = QLinearGradient(foot, foot + QPointF(math.sin(angle) * far,
                                                         -math.cos(angle) * far))
            light.setColorAt(0, QColor(255, 240, 200, 40))
            light.setColorAt(1, QColor(255, 240, 200, 0))
            p.setBrush(light)
            for half in (0.11, 0.085, 0.062, 0.042, 0.024, 0.01):
                p.drawPolygon([foot] + [foot + QPointF(math.sin(a) * far, -math.cos(a) * far)
                                        for a in (angle - half, angle + half)])

    def _credit(self, p: QPainter, w: int, h: int, scene, part: float) -> None:
        self._float_dust(p, w, h)
        shown = _smooth(part / 0.18) * _smooth((1 - part) / 0.16)
        drift = (part - 0.5) * w * 0.016
        role = self._letters(scene.role, h * 0.055, SILVER, 0.2, SMALL_FONT, 30)
        name = self._letters(scene.name, h * 0.19, GOLD, 0.1, TITLE_FONT, 110)
        left, right, y = credit_place(SCENES.index(scene), role.width(), name.width(), w, h)
        p.setOpacity(0.55 * shown)
        streak = QLinearGradient(0, 0, w, 0)
        for at, strength in ((0, 0), (min(0.95, 0.05 + 0.9 * part), 255), (1, 0)):
            streak.setColorAt(at, QColor(255, 205, 130, strength))
        p.fillRect(QRectF(0, y + h * 0.1, w, max(1.0, h * 0.003)), streak)
        self._put(p, role, left - drift, y + h * 0.028, 1, shown)
        self._put(p, name, right + drift, y, 1 + 0.06 * part, shown)
        if scene.joke:
            self._put(p, self._letters(f"({scene.joke})", h * 0.036, SILVER, 0.04, SMALL_FONT, 20),
                      (left + right) / 2, y + h * 0.15, 1, shown * 0.9)

    def _star(self, p: QPainter, w: int, h: int, scene, part: float) -> None:
        self._float_dust(p, w, h, (255, 130, 60))
        hit = _smooth(part / 0.12)
        shake = (1 - _smooth(part / 0.4)) * h * 0.012
        x = w / 2 + shake * math.sin(self.at * 90)
        y = h * 0.5 + shake * math.cos(self.at * 77)
        self._put(p, self._letters(scene.role, h * 0.05, SILVER, 0.34, SMALL_FONT, 30), w / 2,
                  h * 0.27, 1, hit)
        self._put(p, self._letters(scene.name, h * 0.36, GOLD, 0.1, TITLE_FONT, 120), x, y,
                  2.2 - 1.2 * hit + 0.06 * part, hit)
        self._put(p, self._letters(f"({scene.joke})", h * 0.036, SILVER, 0.05, SMALL_FONT, 20),
                  w / 2, h * 0.76, 1, _smooth((part - 0.3) / 0.2))
        self._flash(p, w, h, 1 - part / 0.25)

    def _title(self, p: QPainter, w: int, h: int, scene, part: float) -> None:
        self._float_dust(p, w, h)
        letters = self._letters(scene.name, h * 0.24, GOLD, 0.07, TITLE_FONT, 130)
        fit = min(1.0, w * 0.88 / letters.width())
        self._soft(p, w, h, lambda soft: self._rays(soft, w, h, part))
        self._put(p, letters, w / 2, h * 0.46, fit * (0.94 + 0.06 * part), _smooth(part / 0.06))
        shine = (part - 0.12) / 0.4
        if 0 < shine < 1:
            x = w * (0.05 + 0.9 * shine)
            light = QRadialGradient(QPointF(x, h * 0.46), h * 0.2)
            light.setColorAt(0, QColor(255, 250, 225, 150))
            light.setColorAt(1, QColor(255, 250, 225, 0))
            p.setCompositionMode(QPainter.CompositionMode_Plus)
            p.fillRect(QRectF(x - h * 0.2, h * 0.26, h * 0.4, h * 0.4), light)
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        self._put(p, self._letters(scene.joke, h * 0.046, SILVER, 0.05, SMALL_FONT, 30), w / 2,
                  h * 0.665, 1, _smooth((part - 0.25) / 0.15))
        self._flash(p, w, h, 1 - part / 0.14)

    def _rays(self, p: QPainter, w: int, h: int, part: float) -> None:
        center, far = QPointF(w / 2, h * 0.46), w * 0.7
        light = QRadialGradient(center, far * 0.8)
        light.setColorAt(0, QColor(255, 205, 120, round(22 * _smooth(part / 0.2))))
        light.setColorAt(1, QColor(255, 205, 120, 0))
        p.setBrush(light)
        for i in range(14):
            angle = i * math.tau / 14 + self.at * 0.12
            for half in (0.13, 0.095, 0.062, 0.03):
                p.drawPolygon([center] + [center + QPointF(math.cos(a) * far, math.sin(a) * far)
                                          for a in (angle - half, angle + half)])

    @staticmethod
    def _flash(p: QPainter, w: int, h: int, strength: float) -> None:
        if strength > 0:
            p.fillRect(0, 0, w, h, QColor(255, 244, 220, round(235 * min(1.0, strength) ** 2)))
