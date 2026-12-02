"""Background loop: capture, read, settle, translate."""
import time
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QThread, Signal

from .capture import ScreenCapture, is_black
from .language import english_share, looks_turkish, repair_words
from .log import get_logger
from .full_overlay import Item
from .looks import sample_background
from .ocr import read_lines, read_segments, screen_zoom, zoom_for
from .overlay import Spot
from .screen_text import (Block, GridWatch, KnownTexts, ScreenTracker, group_lines,
                          worth_translating)
from .text_logic import (ChangeDetector, SubtitleTracker, apply_ocr_fixes, compose_subtitle,
                         fix_speaker, is_subtitle_line)
from .translation import TranslationService
from .window_finder import GameWindow, find_game_window, is_in_view

INTERVAL_MS = 250
ASK_AGAIN = 5.0  # seconds before a rough offline translation is asked online again
BLACK_FRAMES_BEFORE_FALLBACK = 10
log = get_logger()


class SubtitleWorker(QThread):
    translated = Signal(str, bool, object)  # text, offline, Spot
    screen = Signal(object)     # list of Items, whole-screen mode
    cleared = Signal()
    hide_subtitle = Signal()
    moved = Signal(object)      # picture Rect
    status = Signal(str)

    def __init__(self, service: TranslationService, profile: dict, window_title: str):
        super().__init__()
        self._service, self._profile, self._title = service, profile, window_title
        self._running, self.paused = True, False
        self._generation = 0
        self._picture = None  # newest whole game picture, for the area picker
        self._pool = ThreadPoolExecutor(max_workers=2)
        self._known = KnownTexts()  # English -> (Turkish, offline, when)
        self._asked: set[str] = set()
        self._blocks: list[Block] = []
        self._full = (GridWatch(), ScreenTracker())
        self._read_blocks: list[Block] = []

    def configure(self, service: TranslationService, profile: dict) -> None:
        """Swap the profile or the engine without restarting the capture."""
        self._service, self._profile = service, profile
        self._known, self._asked = KnownTexts(), set()  # another engine or game: ask again
        self._full = (GridWatch(), ScreenTracker())

    def picture(self):
        return None if self._picture is None else self._picture.copy()

    def stop(self) -> None:
        self._running = False
        self.wait(5000)
        self._pool.shutdown(wait=True, cancel_futures=True)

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
                if self.paused or not is_in_view(window):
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
                if self._profile["mode"] == "full":
                    if first_seen or text:
                        text, first_seen, tracker = "", 0.0, SubtitleTracker()
                        detector = ChangeDetector()
                        self._generation += 1
                        self.hide_subtitle.emit()
                    self._watch_screen(self._picture)
                    rest = INTERVAL_MS / 1000 - (time.monotonic() - started)
                    time.sleep(max(0.0, rest))
                    continue
                if self._blocks:
                    self._blocks = []
                    self.screen.emit([])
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

    def _watch_screen(self, picture) -> None:
        watch, tracker = self._full
        if watch.changed(picture):
            started = time.perf_counter()
            self._read_blocks = self._read_screen(picture)
            self._screen_ms = (time.perf_counter() - started) * 1000
        ready = tracker.feed(self._read_blocks)  # a still picture repeats the last reading
        new = {b.text: b for b in ready if self._must_ask(b.text)}
        if new:
            self._asked.update(new)
            sources = {key: self._read_again(picture, block) for key, block in new.items()}
            self._pool.submit(self._translate_screen, sources, self._known, self._asked,
                              self._service, time.monotonic(), self._screen_ms)
        self._blocks = ready
        self._emit_screen(picture.shape)

    def _must_ask(self, text: str) -> bool:
        if text in self._asked:
            return False
        known = self._known.get(text)
        if known is None:
            return True
        return (known[1] and time.monotonic() - known[2] > ASK_AGAIN
                and self._service.online_ready())

    def _read_again(self, picture, block: Block) -> str:
        """Read one block once more, enlarged, and keep the reading with more real words."""
        height, width = picture.shape[:2]
        x, y, w, h = block.box
        pad = int(h * 0.3) + 6
        area = picture[max(0, int(y) - pad):min(height, int(y + h) + pad),
                       max(0, int(x) - pad):min(width, int(x + w) + pad)]
        if not area.size:
            return block.text
        best = block.text
        for zoom in (zoom_for(height), zoom_for(height) + 1):
            text = " ".join(line.text for line in read_lines(area, zoom))
            text = fix_speaker(repair_words(apply_ocr_fixes(text, self._profile["ocr_fixes"])),
                               self._profile["names"])
            if len(text) >= 0.8 * len(block.text) and english_share(text) > english_share(best):
                best = text
        return best

    def _read_screen(self, picture) -> list[Block]:
        height, width = picture.shape[:2]
        left, top, right, bottom = self._profile["region"]
        x0, y0 = int(left * width), int(top * height)
        area = picture[y0:int(bottom * height), x0:int(right * width)]
        lines = [Block(x.text, (x.x + x0, x.y + y0, x.width, x.height))
                 for x in read_segments(area, screen_zoom(height))]
        names, blocks = self._profile["names"], []
        for block in group_lines(lines):
            text = repair_words(apply_ocr_fixes(block.text, self._profile["ocr_fixes"]))
            text = fix_speaker(text, names)
            if worth_translating(text, names):
                color = sample_background(picture, tuple(int(v) for v in block.box))
                blocks.append(Block(text, block.box, color, block.line_height))
        return blocks

    def _translate_screen(self, sources: dict[str, str], known: KnownTexts, asked: set,
                          service: TranslationService, asked_at: float, read_ms: float) -> None:
        try:
            results = service.translate_many(list(sources.values()))
        except Exception:
            log.exception("Ekran çevrilemedi")
            return
        finally:
            asked.difference_update(sources)
        for (key, text), result in zip(sources.items(), results):
            known.put(key, (result.text, result.offline, time.monotonic()))
            if result.text:
                engine = ("önbellek" if result.cached else "Argos" if result.offline
                          else "Gemini")
                log.info("EKRAN %s | OCR %.0f ms, çeviri %.2f sn | %s => %s", engine, read_ms,
                         time.monotonic() - asked_at, text, result.text)

    def _emit_screen(self, shape) -> None:
        height, width = shape[:2]
        items = []
        for block in self._blocks:
            found = self._known.get(block.text)
            if found and found[0] and found[0].strip().lower() != block.text.strip().lower():
                x, y, w, h = block.box
                items.append(Item(found[0], (x / width, y / height, w / width, h / height),
                                  block.background, block.line_height / height, found[1]))
        self.screen.emit(items)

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
        self._blocks = []
        self._full = (GridWatch(), ScreenTracker())
        self.screen.emit([])
        self.cleared.emit()
