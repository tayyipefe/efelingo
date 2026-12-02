"""Background loop: capture, read, settle, translate."""
import time
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QThread, Signal

from .capture import ScreenCapture, is_black
from .language import looks_turkish, repair_words
from .log import get_logger
from .looks import sample_background
from .ocr import read_lines, zoom_for
from .overlay import Spot
from .text_logic import (ChangeDetector, SubtitleTracker, apply_ocr_fixes, compose_subtitle,
                         fix_speaker, is_subtitle_line)
from .translation import TranslationService
from .window_finder import GameWindow, find_game_window

INTERVAL_MS = 250
BLACK_FRAMES_BEFORE_FALLBACK = 10
log = get_logger()


class SubtitleWorker(QThread):
    translated = Signal(str, bool, object)  # text, offline, Spot
    cleared = Signal()
    moved = Signal(object)      # picture Rect
    status = Signal(str)

    def __init__(self, service: TranslationService, profile: dict, window_title: str):
        super().__init__()
        self._service, self._profile, self._title = service, profile, window_title
        self._running, self.paused = True, False
        self._generation = 0
        self._picture = None  # newest whole game picture, for the area picker
        self._pool = ThreadPoolExecutor(max_workers=2)

    def configure(self, service: TranslationService, profile: dict) -> None:
        """Swap the profile or the engine without restarting the capture."""
        self._service, self._profile = service, profile

    def picture(self):
        return None if self._picture is None else self._picture.copy()

    def stop(self) -> None:
        self._running = False
        self.wait(5000)
        self._pool.shutdown(wait=False, cancel_futures=True)

    def run(self) -> None:
        while self._running:
            window = find_game_window(self._title)
            if window is None:
                self._clear()
                self.status.emit("Remote Play oyunu bekleniyor")
                time.sleep(1)
                continue
            try:
                self._watch(window)
            except Exception:
                log.exception("Yakalama durdu, yeniden denenecek")
                time.sleep(1)
        self._clear()

    def _watch(self, window: GameWindow) -> None:
        capture, by_monitor = ScreenCapture(hwnd=window.hwnd, interval_ms=INTERVAL_MS // 2), False
        detector, tracker = ChangeDetector(), SubtitleTracker()
        text, spot, first_seen, black, ocr_ms = "", None, 0.0, 0, 0.0
        self.status.emit("Çalışıyor")
        log.info("Yakalama başladı: %s %s", hex(window.hwnd), window.client)
        try:
            if capture.wait_frame() is None:
                return
            while self._running and not capture.closed:
                started = time.monotonic()
                current = find_game_window(self._title)
                if current is None or current.hwnd != window.hwnd:
                    return
                window = current
                self.moved.emit(window.client)
                frame = capture.latest()
                if self.paused:
                    self._clear()
                    time.sleep(INTERVAL_MS / 1000)
                    continue
                black = black + 1 if is_black(frame) else 0
                if black >= BLACK_FRAMES_BEFORE_FALLBACK and not by_monitor:
                    log.warning("Pencere siyah geliyor, ekranın tamamı yakalanacak")
                    capture.stop()
                    capture, by_monitor = ScreenCapture(monitor=1, interval_ms=INTERVAL_MS // 2), True
                    if capture.wait_frame() is None:
                        return
                    continue
                self._picture = self._cut_picture(frame, window, by_monitor)
                crop = self._crop(self._picture)
                if crop.size and detector.changed(crop):
                    read_started = time.perf_counter()
                    text, new_spot = self._read(crop, window.client.height)
                    ocr_ms = (time.perf_counter() - read_started) * 1000
                    spot = new_spot or spot
                    first_seen = started if text and not first_seen else first_seen
                if not text:
                    first_seen = 0.0
                event = tracker.feed(text)  # an unchanged frame repeats the last reading
                if event and event[0] == "show":
                    self._request(event[1], spot, first_seen or started, ocr_ms)
                    first_seen = 0.0
                elif event:
                    self._clear()
                rest = INTERVAL_MS / 1000 - (time.monotonic() - started)
                time.sleep(max(0.0, rest))
        finally:
            capture.stop()
            self._clear()

    @staticmethod
    def _cut_picture(frame, window: GameWindow, by_monitor: bool):
        base_x, base_y = (0, 0) if by_monitor else (window.frame.left, window.frame.top)
        pic = window.client
        x, y = max(0, pic.left - base_x), max(0, pic.top - base_y)
        return frame[y:y + pic.height, x:x + pic.width]

    def _crop(self, picture):
        height, width = picture.shape[:2]
        left, top, right, bottom = self._profile["region"]
        return picture[int(top * height):int(bottom * height),
                       int(left * width):int(right * width)]

    def _read(self, crop, picture_height: int) -> tuple[str, Spot | None]:
        lines = [x for x in read_lines(crop, zoom_for(picture_height))
                 if is_subtitle_line(x.text)]
        if not lines:
            return "", None
        text = compose_subtitle([x.text for x in lines])
        text = fix_speaker(repair_words(apply_ocr_fixes(text, self._profile["ocr_fixes"])),
                           self._profile["names"])
        if looks_turkish(text):
            return "", None
        left, top, right, bottom = self._profile["region"]
        h, w = crop.shape[:2]
        x0, y0 = min(x.x for x in lines), min(x.y for x in lines)
        x1 = max(x.x + x.width for x in lines)
        y1 = max(x.y + x.height for x in lines)
        color = sample_background(crop, (int(x0), int(y0), int(x1 - x0), int(y1 - y0)))
        across, down = right - left, bottom - top
        return text, Spot((left + x0 / w * across, top + y0 / h * down,
                           (x1 - x0) / w * across, (y1 - y0) / h * down), color)

    def _request(self, text: str, spot: Spot, first_seen: float, ocr_ms: float) -> None:
        self._generation += 1
        generation = self._generation

        def job():
            started = time.perf_counter()
            result = self._service.translate(text)
            took = (time.perf_counter() - started) * 1000
            if generation != self._generation or not result.text:
                return  # a newer subtitle is already on screen
            self.translated.emit(result.text, result.offline, spot)
            engine = "önbellek" if result.cached else "Argos" if result.offline else "Gemini"
            log.info("%s | OCR %.0f ms, çeviri %.0f ms, toplam %.2f sn | %s => %s", engine,
                     ocr_ms, took, time.monotonic() - first_seen, text, result.text)

        self._pool.submit(job)

    def _clear(self) -> None:
        self._generation += 1
        self.cleared.emit()
