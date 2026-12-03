"""The opening film on the whole screen. A key or a click ends it."""
import math
import winsound
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QPointF, QRect, QRectF, QSizeF, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QFont, QGuiApplication, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from .badge import dress
from .intro_film import PAGE, Film
from .intro_script import LENGTH, STEPS, soft
from .intro_sound import make_sound, make_whoosh
from .log import get_logger
from .paper_book import closed_cover, draw_opening, lid_place
from .sketch import FAINT

SOUND_FILE = "jenerik-2.wav"     # another number when the music changes
EXIT_FILE = "gecis-3.wav"
STEP_MS = 16
EXIT = 2.1                       # seconds in which the notebook comes out of the name and opens
COMES = 0.38                     # part of it in which it comes to the middle
GROWN = 0.82                     # part of it after which the notebook is open
DARK_MS = 80                     # the dark screen is there before anything is prepared
log = get_logger()


def play(path: Path) -> None:
    winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC
                       | winsound.SND_NODEFAULT)


def silence() -> None:
    winsound.PlaySound(None, 0)


class Intro(QWidget):
    opening = Signal()       # the window may open now, behind the film
    finished = Signal()

    def __init__(self, folder: Path):
        super().__init__()
        self._folder, self._done, self._loud = Path(folder), False, False
        self.at = 0.0
        self.goal = lambda: None         # (place on the screen, picture) of the window
        self._leaving, self._left = False, None
        self._last, self._window, self._lid = None, None, None
        self._clock = QElapsedTimer()
        self._timer = QTimer(self, interval=STEP_MS, timerType=Qt.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._film, self._whole = Film(), False
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setCursor(Qt.BlankCursor)
        self.setFocusPolicy(Qt.StrongFocus)

    # playing -------------------------------------------------------------------------
    def start(self, prepare=None) -> None:
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        self.setGeometry(screen.geometry())
        dress(self)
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
        self.setWindowOpacity(1 - soft((part - GROWN) / (1 - GROWN)))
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
            self._whole = self.at >= STEPS["color"].end
        self._leaving = True
        if self._loud:
            silence()
        self._sound(EXIT_FILE, lambda: make_whoosh())
        self.opening.emit()
        self._window = self.goal()
        if self._window is not None:
            self._lid = closed_cover(self._window[0].size())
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
        if self._leaving and self._last is not None:
            self._way_out(p, w, h, self._exit_part())
            return
        # the notebook leaves the last picture by itself
        self._film.draw(p, w, h, self.at, notebook=not self._leaving)
        if not self._leaving:
            self._hint(p, w, h)

    def _way_out(self, p: QPainter, w: int, h: int, part: float) -> None:
        """The notebook in the name comes to the middle, grows and opens."""
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.fillRect(0, 0, w, h, PAGE)
        p.setOpacity(1 - soft(part / 0.28))
        p.drawPixmap(0, 0, self._last)
        p.setOpacity(1)
        if self._window is None:
            return
        place, shot = self._window
        middle = QPointF(w / 2, h / 2)
        goal = QRectF(QRect(place).translated(-self.geometry().topLeft()))
        if part < COMES:
            self._come(p, lid_place(goal, middle), part / COMES, w, h)
        else:
            draw_opening(p, goal, shot, self._lid, (part - COMES) / (GROWN - COMES), middle,
                         risen=True)

    def _come(self, p: QPainter, lid: QRectF, part: float, w: int, h: int) -> None:
        share, start = soft(part), self._film.notebook_place(w, h)
        size = QSizeF(start.width() + (lid.width() - start.width()) * share,
                      start.height() + (lid.height() - start.height()) * share)
        rect = QRectF(QPointF(), size)
        lift = QPointF(0, -h * 0.05 * math.sin(math.pi * share))
        rect.moveCenter(start.center() + (lid.center() - start.center()) * share + lift)
        p.setOpacity(soft((1 - part) / 0.25) * (1.0 if self._whole else soft(part / 0.3)))
        self._film.notebook(p, rect)
        p.setOpacity(soft((part - 0.45) / 0.4))
        p.drawPixmap(rect, self._lid, QRectF(self._lid.rect()))
        p.setOpacity(1)

    def _hint(self, p: QPainter, w: int, h: int) -> None:
        p.setOpacity(0.8 * soft((self.at - 1.0) / 0.6))
        font = QFont("Segoe UI")
        font.setPixelSize(max(9, round(h * 0.017)))
        p.setFont(font)
        p.setPen(FAINT)
        p.drawText(QRectF(0, 0, w - h * 0.04, h - h * 0.03), Qt.AlignRight | Qt.AlignBottom,
                   "Geçmek için tıkla")
        p.setOpacity(1)
