"""Background loop: capture, read, settle, translate."""
import math
import re
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import cv2
import numpy as np
from PySide6.QtCore import QThread, Signal

from .captions import ASK_AGAIN, EXTRA_ROOM, ROOM, Answer, Caption, CaptionTracker
from .buttons import find_icons, plain, tidy, trim_icons
from .capture import ScreenCapture, is_black
from .language import english_share, looks_turkish, repair_words
from .log import get_logger
from .full_overlay import Item
from .looks import sample_background
from .once import OnceView, alignment, even_heights, parts, room_for
from .packs import squeeze
from .private import KEEP, SAME_PLACE, paint_over
from .placement import Slots
from .reading import reread, steady_picture
from .records import Records
from .soft_patch import soft_patch
from .beside import scene_around
from .talk import TalkPlaces, spoken_line
from .ocr import find_segments, read_lines, screen_zoom, zoom_for
from .overlay import Spot
from .speech import Conversation, Speech
from .screen_text import (Block, GridWatch, group_lines, KnownTexts,
                          looks_like_text, overlap, reads_clean, ScreenTracker, _union,
                          worth_translating)
from .text_logic import (ChangeDetector, SubtitleTracker, apply_ocr_fixes, compose_subtitle,
                         fix_speaker, is_subtitle_line, split_speaker)
from .translation import TranslationService
from .window_finder import GameWindow, find_game_window, is_in_view

INTERVAL_MS = 250
QUIET_MS = 350    # when no English was on the screen for a while
QUIET_AFTER = 4.0  # seconds
PATCH_MS = 110    # how often the background behind the Turkish is renewed
HURRY_MS = 120  # when a new text only waits for its second reading
PICTURES_AT_ONCE = 10    # questions are rationed, so one holds many texts
QUESTIONS_AT_ONCE = 8
GAME_OVER = 180.0        # seconds without a game before the local model rests
BAND_TOP = 0.58          # talks are below this part of the picture
WHOLE_EVERY = 3          # rounds between two readings of the whole picture
CLOSER_LOOKS = 3         # misread texts that get a closer look in one round
LOCAL_AT_ONCE = 2        # texts given to the local model in one round
LINE_HEIGHT = 0.04       # usual height of one subtitle line, as a share of the picture
RETRY = 1.0              # seconds before a text without an answer is asked again
QUIET_REST = 1.4         # rest after a reading, compared with the reading itself
LIVELY_REST = 0.4        # the same while texts are on the screen
DOUBT_GAP = 4.0          # seconds without doubtful questions after an empty answer, doubled
MAX_DOUBT_GAP = 20.0     # each time it happens again
MAX_LEFT_ENGLISH = 0.34  # share of words a translation may leave in English
QUICK_AFTER = 0.7        # the same when the local model can translate it
NO_CHANGE_AFTER = 1.2    # seconds of reading after which a text is not replaced any more
ROUGH_AFTER = 1.5        # seconds a clear text waits before a rough translation shows
MIN_ENGLISH = 0.5        # share of real English words in a talk worth a second try
SMALL_TEXT = 60          # lower pictures are enlarged before they are sent
BLACK_FRAMES_BEFORE_FALLBACK = 10
log = get_logger()


def rest_after(took: float, hurry: bool, quiet: bool = False) -> float:
    """Seconds to wait after a reading, so the game keeps most of the computer."""
    if hurry:
        return max(0.01, HURRY_MS / 1000 - took)
    if quiet:
        return max(QUIET_MS / 1000 - took, QUIET_REST * took)
    return max(INTERVAL_MS / 1000 - took, LIVELY_REST * took)


def cut_icon(picture, box):
    """A button picture with soft corners, BGRA."""
    height, width = picture.shape[:2]
    x, y, w, h = (int(round(v)) for v in box)
    x0, y0, x1, y1 = max(0, x), max(0, y), min(width, x + w), min(height, y + h)
    piece = cv2.cvtColor(picture[y0:max(y0 + 2, y1), x0:max(x0 + 2, x1)], cv2.COLOR_BGR2BGRA)
    tall, wide = piece.shape[:2]
    mask = np.zeros((tall, wide), np.uint8)
    radius = max(1, min(tall, wide) // 2 - 1)
    cv2.rectangle(mask, (radius, 1), (max(radius, wide - radius - 1), tall - 2), 255, -1)
    cv2.circle(mask, (radius, tall // 2), radius, 255, -1, cv2.LINE_AA)
    cv2.circle(mask, (wide - radius - 1, tall // 2), radius, 255, -1, cv2.LINE_AA)
    piece[:, :, 3] = mask
    return piece


def differs(turkish: str, english: str) -> bool:
    """A translation that leaves much of the English as it is is no translation."""
    if not turkish.strip() or squeeze(turkish) == squeeze(english):
        return False
    # names stay as they are: capital letters inside a normal sentence
    names = set() if english.isupper() else {
        squeeze(w) for w in english.split()[1:] if w[:1].isupper()}
    known = {squeeze(w) for w in english.split()} - names
    words = [squeeze(w) for w in turkish.split() if len(squeeze(w)) >= 4]
    left = sum(w in known for w in words)
    return not words or left <= MAX_LEFT_ENGLISH * len(words)


def cut_text(picture, box, line_height: float) -> bytes:
    """Only the text with a little room around it, as a JPEG."""
    height, width = picture.shape[:2]
    x, y, w, h = box
    line = line_height or h
    over, side = int(0.3 * line) + 2, int(ROOM * line) + EXTRA_ROOM
    piece = picture[max(0, int(y) - over):min(height, int(y + h) + over),
                    max(0, int(x) - side):min(width, int(x + w) + side)]
    if piece.shape[0] < SMALL_TEXT:
        piece = cv2.resize(piece, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    return cv2.imencode(".jpg", piece, [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tobytes()


class SubtitleWorker(QThread):
    translated = Signal(str, bool, object)  # text, offline, Spot
    screen = Signal(object)     # list of Items, whole-screen mode
    cleared = Signal()
    hide_subtitle = Signal()
    moved = Signal(object)      # picture Rect
    talked = Signal(str, str, str)  # key, English and Turkish of something that was said
    said = Signal(str, str, object)  # English, Turkish and place of what is shown now
    status = Signal(str)
    whole = Signal(object)      # Items of the whole screen that was asked for, None: it is over
    whole_told = Signal(str)    # what the player should know about it

    def __init__(self, service: TranslationService, profile: dict, window_title: str):
        super().__init__()
        self._service, self._profile, self._title = service, profile, window_title
        self.records = Records()        # for the page that shows how well it goes
        self._running, self.paused = True, False
        self._generation = 0
        self._picture = None  # newest whole game picture, for the area picker
        self._pool = ThreadPoolExecutor(max_workers=QUESTIONS_AT_ONCE)
        self._known = KnownTexts()  # English -> (Turkish, offline, when)
        self._asked: set[str] = set()
        self._blocks: list[Block] = []
        self._full = (GridWatch(), ScreenTracker())
        self._read_blocks: list[Block] = []
        self._places = CaptionTracker()
        self._screen_ms = 0.0
        self._second_look = False
        self._round, self._whole_due = 0, False
        self._game_seen: float | None = None
        self._recent: deque = deque(maxlen=3)  # newest pictures, to tell text from scenery
        self._size = (1, 1)
        self._picture_now = None       # picture the patches are made from
        self._newer_picture = None     # gives a newer one between two readings
        self._slots, self._patches = Slots(), 0
        self._talks, self._speech = TalkPlaces(), Conversation()
        self._said = ("", "")
        self._hidden: list[tuple] = []  # boxes of names that are kept, and when they were read
        self.wake = threading.Event()  # a new answer waits to be shown
        self._english_at = time.monotonic()  # when clear English was last read
        self._doubt_gap = self._doubt_after = 0.0
        self._whole_key, self._once = threading.Event(), None
        self._once_lock = threading.Lock()      # nothing is shown after its end

    def configure(self, service: TranslationService, profile: dict) -> None:
        """Swap the profile or the engine without restarting the capture."""
        self._service, self._profile = service, profile
        self._known, self._asked = KnownTexts(), set()  # another engine or game: ask again
        self._full, self._places = (GridWatch(), ScreenTracker()), CaptionTracker()
        self._speech = Conversation()
        self._doubt_gap = self._doubt_after = 0.0
        self.end_whole()

    @property
    def sees_game(self) -> bool:
        return self._game_seen is not None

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
                self._no_game()
                self.no_game_for_whole()
                self.status.emit("Remote Play oyunu bekleniyor")
                time.sleep(1)
                continue
            try:
                self._watch(window)
            except Exception:
                log.exception("Yakalama durdu, yeniden denenecek")
                time.sleep(1)
        self._clear()

    def _no_game(self) -> None:
        """The graphics card is free again when no game was open for a while."""
        if self._game_seen is not None and time.monotonic() - self._game_seen > GAME_OVER:
            self._game_seen = None
            self._service.game_ended()

    def _watch(self, window: GameWindow) -> None:
        capture, by_monitor = ScreenCapture(hwnd=window.hwnd, interval_ms=HURRY_MS), False
        detector, tracker = ChangeDetector(), SubtitleTracker()
        text, spot, first_seen, black, ocr_ms = "", None, 0.0, 0, 0.0
        self._game_seen = time.monotonic()
        self._service.game_started()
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
                in_view = is_in_view(window)
                if not in_view:
                    self._whole_key.clear()
                    self.end_whole()
                if not in_view or self.paused and not self._asks_whole:
                    self._clear()
                    time.sleep(INTERVAL_MS / 1000)
                    continue
                black = black + 1 if is_black(frame) else 0
                if black >= BLACK_FRAMES_BEFORE_FALLBACK and not by_monitor:
                    log.warning("Pencere siyah geliyor, ekranın tamamı yakalanacak")
                    capture.stop()
                    capture, by_monitor = ScreenCapture(monitor=1, interval_ms=HURRY_MS), True
                    if capture.wait_frame() is None:
                        return
                    continue
                self._picture = self._cut_picture(frame, window, by_monitor)
                if self.whole_step(self._picture, started):
                    # what was on the screen before is read anew afterwards
                    text, first_seen, detector, tracker = "", 0.0, ChangeDetector(), SubtitleTracker()
                    time.sleep(max(0.02, INTERVAL_MS / 1000 - (time.monotonic() - started)))
                    continue
                if self.paused:
                    continue
                view, whole = window, by_monitor
                self._newer_picture = lambda: self._cut_picture(capture.latest(), view, whole)
                if self._profile["mode"] == "full":
                    if first_seen or text:
                        text, first_seen, tracker = "", 0.0, SubtitleTracker()
                        detector = ChangeDetector()
                        self._generation += 1
                        self.hide_subtitle.emit()
                    self._watch_screen(self._picture)
                    hurry = self._service.reads_pictures and self._second_look
                    self._rest(rest_after(time.monotonic() - started, hurry,
                                          self.is_quiet(started)))
                    continue
                if self._blocks:
                    self._blocks, self._places = [], CaptionTracker()
                    self._speech = Conversation()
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
            self._game_seen = time.monotonic()
            capture.stop()
            self.end_whole()
            self._clear()

    # the whole screen once ----------------------------------------------------------
    def toggle_whole(self) -> None:
        """From the player's key: start it, or end it."""
        self._whole_key.set()

    @property
    def _asks_whole(self) -> bool:
        return self._whole_key.is_set() or self._once is not None

    def no_game_for_whole(self) -> None:
        if self._whole_key.is_set():
            self._whole_key.clear()
            self.whole_told.emit("Önce Remote Play'de oyunu aç")

    def end_whole(self) -> None:
        with self._once_lock:
            if self._once is not None:
                self._once = None
                self.whole.emit(None)

    def whole_step(self, picture, now: float) -> bool:
        """True while the whole screen is shown; nothing else is read then."""
        if self._whole_key.is_set():
            self._whole_key.clear()
            if self._once is None:
                return self._begin_whole(picture, now)
            self.end_whole()
            return False
        once = self._once
        if once is None:
            return False
        gone = once.look(picture, now)
        if once.over(now):
            self.end_whole()
            return False
        if gone:
            self._show_whole(once)
        return True

    def _begin_whole(self, picture, now: float) -> bool:
        self._clear()
        started = time.perf_counter()
        blocks = even_heights(self._read_screen(picture, whole=True))
        read_ms = (time.perf_counter() - started) * 1000
        if not blocks:
            self.whole_told.emit("Ekranda çevrilecek İngilizce yazı yok")
            return False
        self.whole_told.emit("Ekran çevriliyor")
        once = OnceView(blocks, picture.copy(), now)
        with self._once_lock:
            self._once = once
        clean = [n for n, b in enumerate(blocks)
                 if reads_clean(plain(b.text)) or self._service.known(b.text)]
        self._pool.submit(self._translate_whole, once, {n: blocks[n].text for n in clean},
                          self._service, read_ms)
        rest = {n: self._read_again(picture, b) for n, b in enumerate(blocks) if n not in clean}
        if rest:
            self._pool.submit(self._translate_whole, once, rest, self._service, read_ms)
        return True

    def _translate_whole(self, once: OnceView, texts: dict[int, str],
                         service: TranslationService, read_ms: float) -> None:
        for numbers in parts(list(texts), service.online_ready()):
            if self._once is not once:
                return
            asked_at = time.monotonic()
            try:
                results = service.translate_many([texts[n] for n in numbers])
            except Exception:
                log.exception("Ekran çevrilemedi")
                return
            once.answers.update(zip(numbers, results))
            self._show_whole(once)
            for number, result in zip(numbers, results):
                self._note("Ekran", once.blocks[number].text, texts[number], result, service,
                           read_ms, asked_at)

    def _show_whole(self, once: OnceView) -> None:
        answers = dict(once.answers)
        items = [self._whole_item(once, number, answers[number]) for number in sorted(once.here)
                 if number in answers and answers[number].text.strip()
                 and squeeze(answers[number].text) != squeeze(once.blocks[number].text)]
        with self._once_lock:
            if self._once is once:
                self.whole.emit(items)

    def _whole_item(self, once: OnceView, number: int, answer) -> Item:
        block, (height, width) = once.blocks[number], once.picture.shape[:2]
        item = self._item(block, answer.text, answer.offline, width, height)
        align, size = alignment(block, once.blocks), (width, height, width, height)
        if self._profile["style"] != "soft":
            return replace(item, align=align)
        patch, where = soft_patch(once.picture, block.box, block.line_height)
        box = room_for(block, once.blocks, align, width)
        return replace(item, align=align, patch=patch, patch_number=number,
                       box=tuple(v / s for v, s in zip(box, size)),
                       patch_box=tuple(v / s for v, s in zip(where, size)))

    def _watch_screen(self, picture) -> None:
        watch, tracker = self._full
        self._recent.append(picture)
        if self._service.reads_pictures and self._second_look:
            self._second_look = False
            self._watch_pictures(picture, [])  # only checks what was just found
            return
        changed = watch.changed(picture)
        if changed or self._whole_due:
            started = time.perf_counter()
            # a talk is nearly always in the lower part, so that part is read in every round;
            # a picture that stands still is read as a whole once
            self._whole_due = (changed and self._service.reads_pictures
                               and self._round % WHOLE_EVERY > 0)
            if self._whole_due:
                self._read_blocks = self._read_screen(picture, True)
            else:
                self._read_blocks = self._read_screen(picture)
            self._round += 1
            changed = True
            self._screen_ms = (time.perf_counter() - started) * 1000
        if (self._places.lively() or self._speech.busy if self._service.reads_pictures
                else any(b.sure for b in self._read_blocks)):
            self._english_at = time.monotonic()
        if self._service.reads_pictures:
            self._watch_pictures(picture, self._read_blocks if changed else None)
            self._second_look = self._places.in_a_hurry(time.monotonic(),
                                                        self._service.online_ready())
            return
        ready = tracker.feed(self._read_blocks)  # a still picture repeats the last reading
        new = {b.text: b for b in ready if self._must_ask(b.text)}
        if new:
            self._asked.update(new)
            sources = {key: self._read_again(picture, block) for key, block in new.items()}
            self._pool.submit(self._translate_screen, sources, self._known, self._asked,
                              self._service, time.monotonic(), self._screen_ms)
        self._blocks = ready
        self._emit_screen(picture.shape)

    def _watch_pictures(self, picture, blocks: list[Block] | None) -> None:
        now, places = time.monotonic(), self._places
        online = self._service.online_ready()
        places.feed(picture, blocks, now, steady_picture(list(self._recent) or [picture]))
        steady = steady_picture(list(self._recent)[-2:] or [picture])
        self._follow_talks(picture, steady, now)
        for place in places.to_look_up():
            place.looked_up = place.block.text
            known = self._service.known(place.block.text)
            if known:
                place.icons = tuple(cut_icon(picture, box) for box in place.block.icons)
                place.answer = Answer(known, False, now)
        for place in sorted(places.coming(), key=lambda p: -p.block.box[1]):
            if self._wanted(place, picture, now):
                self._service.prefetch(place.block.text)
        asking = [p for p in places.to_ask(now, online)
                  if self._wanted(p, picture, now)][:PICTURES_AT_ONCE]
        looks = CLOSER_LOOKS
        for place in asking:
            place.icons = tuple(cut_icon(picture, box) for box in place.block.icons)
            if place.answer is not None:
                place.reading = ""  # the readings agree on another text now
            if looks and not place.reading and not reads_clean(plain(place.block.text)):
                looks -= 1
                place.reading = reread(picture, steady, [x.block for x in place.lines])
                known = self._service.known(place.reading)
                if known:
                    place.answer = Answer(known, False, now)
        asking = [p for p in asking if p.answer is None or p.answer.offline
                  or not p.answer.final]
        if not online:
            asking = [p for p in asking if self._may_be_rough(p)]
        clear = any(p.clear for p in asking)
        if not clear and now < self._doubt_after:
            asking = []  # this picture only looked like text lately
        if asking and online and not self._service.may_ask(urgent=clear):
            late = [p for p in asking if p.answer is None and not p.rough
                    and now - p.ready_at > ROUGH_AFTER]
        else:
            late = places.waiting(now, QUICK_AFTER if self._service.local_ready else ROUGH_AFTER)
        late = [p for p in late if self._may_be_rough(p)]
        for place in late:
            place.rough, place.quick_text = True, place.reading or place.block.text
        if late:
            self._pool.submit(self._translate_roughly, late, self._service)
        if asking and (not online or self._service.may_ask(urgent=clear)):
            groups = [asking]
            if self._service.one_by_one:
                # the talk is at the bottom; the rest follows in the next rounds
                asking.sort(key=lambda p: -p.block.box[1])
                groups = [[p] for p in asking[:LOCAL_AT_ONCE]]
            for group in groups:
                for place in group:
                    place.repeats += place.answer is not None
                    place.asked, place.asked_text = True, place.reading or place.block.text
                clean = paint_over(steady, [b for b, _ in self._hidden])
                pictures = [cut_text(clean, p.block.box, p.block.line_height) for p in group]
                self._pool.submit(self._read_places, group, pictures, self._service, now,
                                  self._screen_ms)
        self._size, self._picture_now = picture.shape[:2], picture
        self.show_answers()

    def show_answers(self) -> None:
        self.wake.clear()
        now, picture = time.monotonic(), self._picture_now
        shown = self._places.shown(now)
        items = []
        speech = self._speech.show(now)
        if speech is not None:
            items.append(replace(self._speech_item(speech, picture, now), talk=True))
        self._tell_now(speech)
        self._blocks = [p.block for p in shown] + ([speech.block] if speech else [])
        how = self._profile["menus"]
        for caption in shown:
            if how != "en":
                items.append(self._caption_item(caption, shown, how == "both", picture, now))
        self.screen.emit(items)

    # talks ---------------------------------------------------------------------------
    def _follow_talks(self, picture, steady, now: float) -> None:
        self._size = picture.shape[:2]
        self._speech.first_wait = (self._profile["first_wait"]
                                   if self._profile["language"] == "english_first" else 0.0)
        mine = self._speech.feed(self._places.visible(), now, (self._size[1], self._size[0]))
        self._places.hand_over(mine)
        clean = paint_over(steady, [b for b, _ in self._hidden])
        for speech in self._speech.unasked():
            if speech.gone or any(x.missed for x in speech.lines):
                continue
            speech.piece = cut_text(clean, speech.block.box, speech.block.line_height)
            speech.icons = tuple(cut_icon(picture, box) for box in speech.block.icons)
            if speech.block.sure and reads_clean(plain(speech.text)):
                self._service.prefetch(speech.text)
        for speech in self._speech.to_ask(now):
            speech.reading = ""
            known = self._service.known(speech.text)
            if not known and not speech.gone and not reads_clean(plain(speech.text)):
                speech.reading = reread(picture, steady, [x.block for x in speech.lines])
                known = self._service.known(speech.reading)
            if known:
                speech.take(Answer(known, False, now), speech.version)
                self.records.add("Konuşma", speech.text, speech.reading, known, "Paket",
                                 self._screen_ms, 0.0)
            else:
                self._pool.submit(self._translate_speech, speech, speech.version, self._service,
                                  now, self._screen_ms)
        for speech in self._speech.overdue(now):
            self._pool.submit(self._help_speech, speech, speech.version, speech.help,
                              self._service)

    def _translate_speech(self, speech: Speech, version: int, service: TranslationService,
                          asked_at: float, read_ms: float) -> None:
        """Nothing that was said stays without Turkish: every engine is tried in turn."""
        text = speech.reading or speech.text
        engine, source, turkish, offline = "cevap yok", text, "", False
        try:
            result = None
            if speech.piece is not None:
                result = service.read_many([speech.piece], [text])[0]
            if result is not None:
                engine = "önbellek" if result.cached else result.engine
                turkish = result.text
                source = result.source if plain(result.source) else text
            if not turkish and self._still_wanted(result, text):
                again = service.quick(text)
                if differs(again.text, text):
                    engine = "Argos" if again.offline else "Qwen"
                    turkish, offline = again.text, again.offline
            speech.source = source
        except Exception:
            log.exception("Konuşma çevrilemedi")
        finally:
            now = time.monotonic()
            speech.take(Answer(turkish, offline, now), version)
            log.info("KONUŞMA %s | OCR %.0f ms, cevap %.2f sn | %s => %s => %s", engine, read_ms,
                     now - asked_at, speech.text, source, turkish or "-")
            self.records.add("Konuşma", speech.text, source, turkish, engine, read_ms,
                             now - asked_at)
            self.wake.set()

    @staticmethod
    def _still_wanted(result, text: str) -> bool:
        """Gemini saw the picture itself; other engines may have missed real English."""
        if result is not None and (result.cached or result.engine == "Gemini"):
            return False
        return english_share(plain(text)) >= MIN_ENGLISH

    def _help_speech(self, speech: Speech, version: int, step: int,
                     service: TranslationService) -> None:
        """The first engine is late, so a quicker one is asked."""
        text = speech.reading or speech.text
        try:
            if service.private.found_in(text) or english_share(plain(text)) < MIN_ENGLISH:
                return
            rough = service.quick(text) if step == 1 else service.translate_offline(text)
            if differs(rough.text, text):
                speech.take(Answer(rough.text, rough.offline, time.monotonic()), version)
        except Exception:
            log.exception("Konuşmaya yardım edilemedi")
        finally:
            self.wake.set()

    def _speech_item(self, speech: Speech, picture, now: float) -> Item:
        caption = Caption((id(speech),), speech.block, speech.lines, answer=speech.answer,
                          icons=speech.icons, talk=True)
        if not speech.told:
            speech.told = True
            self.talked.emit(f"{id(speech)}-{speech.born}", speech.source or speech.text,
                             speech.answer.text)
        return self._caption_item(caption, [caption], self._profile["language"] != "tr", picture,
                                  now)

    def _tell_now(self, speech: Speech | None) -> None:
        """For a television: only what changed."""
        now = ("", "", None)
        if speech is not None:
            x, y, w, h = speech.block.box
            height, width = self._size
            now = (speech.source or speech.text, speech.answer.text,
                   (x / width, y / height, w / width, h / height))
        if now[:2] != self._said:
            self._said = now[:2]
            self.said.emit(*now)

    def _is_talk(self, text: str, box, now: float) -> bool:
        return self._talks.decide(text, box, (self._size[1], self._size[0]), now)

    def _wanted(self, caption: Caption, picture, now: float) -> bool:
        """Menus that stay English need no question."""
        self._size = picture.shape[:2]
        return self._profile["menus"] != "en" or self._is_talk(
            caption.block.text, caption.block.box, now)

    def _caption_item(self, caption: Caption, shown: list[Caption], beside: bool, picture,
                      now: float) -> Item:
        soft = picture is not None and self._profile["style"] == "soft"
        if beside:
            return self._beside_item(caption, shown, picture if soft else None, now)
        if soft:
            return self._soft_item(caption, picture, now)
        height, width = self._size
        return self._item(caption.block, caption.answer.text, caption.answer.offline, width, height)

    def _beside_item(self, caption: Caption, shown: list[Caption], picture, now: float) -> Item:
        """The Turkish next to the English, on the blurred game."""
        height, width = self._size
        block, line = caption.block, caption.block.line_height or caption.block.box[3]
        box = block.box
        for other in self._places.loose_lines(box, line, shown):
            box = _union(box, other)
        rows = [x.block.box for x in caption.lines if x.missed < 2]
        box, align = self._slots.place(box, line, now, rows, width)
        size, scene, scene_box = (width, height, width, height), None, None
        patch, patch_box = None, None
        if picture is not None:
            around = box
            if self._profile["place"] == "own":
                x, y = self._profile["own_place"]
                around = (x * width, y * height, 1, 1)
            scene, where = scene_around(picture, around, line)
            scene_box = tuple(v / s for v, s in zip(where, size))
            if not caption.talk:  # a menu without room for both is covered as before
                patch, where = soft_patch(picture, box, line)
                patch_box = tuple(v / s for v, s in zip(where, size))
        self._patches += 1
        return Item(caption.answer.text, tuple(v / s for v, s in zip(box, size)),
                    block.background, line / height, caption.answer.offline, align, patch,
                    patch_box, self._patches, caption.icons, caption.answer.at, True, scene,
                    scene_box)

    def _soft_item(self, caption: Caption, picture, now: float) -> Item:
        """The Turkish on the game's own background, where the English was wiped away."""
        height, width = picture.shape[:2]
        block, line = caption.block, caption.block.line_height or caption.block.box[3]
        rows = [x.block.box for x in caption.lines if x.missed < 2]
        box, align = self._slots.place(block.box, line, now, rows, width)
        # English that shows up under the text is wiped away too
        cover = box
        for other in self._places.lines_at(box):
            together = _union(cover, other)
            if together[3] <= box[3] + 3 * line:
                cover = together
        patch, where = soft_patch(picture, cover, line)
        self._patches += 1
        size = (width, height, width, height)
        return Item(caption.answer.text, tuple(v / s for v, s in zip(box, size)),
                    block.background, line / height, caption.answer.offline, align, patch,
                    tuple(v / s for v, s in zip(where, size)), self._patches,
                    caption.icons, caption.answer.at)

    def _rest(self, seconds: float) -> None:
        """Wait, but put a new answer on the screen as soon as it comes."""
        end = time.monotonic() + seconds
        while (left := end - time.monotonic()) > 0:
            if self.wake.wait(min(left, PATCH_MS / 1000)) and self._running:
                self.show_answers()
            elif (self._running and (self._blocks or self._speech.busy)
                  and self._newer_picture is not None):
                picture = self._newer_picture()
                if picture is not None and picture.shape[:2] == self._size:
                    self._picture_now = picture  # the game moves on behind the text
                    self.show_answers()

    def _may_be_rough(self, place: Caption) -> bool:
        """A rough translation of misread text is nonsense, so it needs a good reason."""
        text = plain(split_speaker(place.block.text)[1])
        clean = reads_clean(text)
        words = re.findall(r"[^\W\d_]{2,}", text)
        clean = clean and len(words) >= 2 and english_share(words[-1]) == 1.0
        # without any Gemini a doubtful translation is better than none
        return place.block.sure and (clean or self._service.offline_for() == math.inf)

    def _translate_roughly(self, places: list[Caption], service: TranslationService) -> None:
        """Something to read while the real question waits for its turn."""
        for place in places:
            rough = service.quick(place.reading or place.block.text)
            if place.answer is None and differs(rough.text, place.block.text):
                # a rough one is already old, so it is asked as soon as possible
                age = 2 * ASK_AGAIN if rough.offline else 0.0
                place.answer = Answer(rough.text, rough.offline, time.monotonic() - age,
                                      rough.offline)
        self.wake.set()

    def _read_places(self, places: list[Caption], pictures: list[bytes],
                     service: TranslationService, asked_at: float, read_ms: float) -> None:
        try:
            results = service.read_many(pictures, [p.reading or p.block.text for p in places])
            for place, result in zip(places, results):
                now = time.monotonic()
                place.not_before = now + RETRY
                if result is not None:
                    if plain(result.source) and not result.cached:
                        place.source = result.source
                    # a translation made from OCR text may rest on a wrong reading
                    final = result.engine != "Qwen" or result.source != place.asked_text
                    old = place.answer
                    reading = (old is not None and old.text and not old.final and not old.offline
                               and place.shown_at is not None
                               and now - place.shown_at > NO_CHANGE_AFTER
                               and place.asked_text == place.quick_text)
                    place.answer = Answer(old.text if reading else result.text, False, now, final)
                elif place.answer is None and self._may_be_rough(place):
                    rough = service.translate_offline(place.block.text)
                    if differs(rough.text, place.block.text):
                        place.answer = Answer(rough.text, True, now)
                engine = ("cevap yok" if place.answer is None else "Argos" if result is None
                          else "önbellek" if result.cached else result.engine)
                turkish = place.answer.text if place.answer else ""
                log.info("RESİM %s | OCR %.0f ms, cevap %.2f sn | %s => %s => %s", engine, read_ms,
                         now - asked_at, place.block.text, result.source if result else "-",
                         turkish or "-")
                if turkish or result is None:   # an engine that saw no text there is no fault
                    self.records.add("Yazı", place.block.text, result.source if result else "",
                                     turkish, engine, read_ms, now - asked_at)
            self._note_doubt([r for p, r in zip(places, results) if not p.clear])
        except Exception:
            log.exception("Resimler okunamadı")
        finally:
            for place in places:
                place.asked = False
            self.wake.set()

    def is_quiet(self, now: float) -> bool:
        return now - self._english_at > QUIET_AFTER

    def _note_doubt(self, results: list) -> None:
        """Ask less about things that only look like text, such as lines on a field."""
        answers = [r for r in results if r is not None]
        if any(r.text for r in answers):
            self._doubt_gap = self._doubt_after = 0.0
        elif answers:
            self._doubt_gap = min(MAX_DOUBT_GAP, max(DOUBT_GAP, 2 * self._doubt_gap))
            self._doubt_after = time.monotonic() + self._doubt_gap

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

    def _read_screen(self, picture, band: bool = False, whole: bool = False) -> list[Block]:
        height, width = picture.shape[:2]
        left, top, right, bottom = (0, 0, 1, 1) if whole else self._profile["region"]
        recent = [] if whole else self._recent
        if band:
            top = max(top, BAND_TOP)
        x0, y0 = int(left * width), int(top * height)
        part = (slice(y0, int(bottom * height)), slice(x0, int(right * width)))
        area, steady = picture[part], steady_picture([f[part] for f in recent] or [picture[part]])
        lines = []
        for line in find_segments(area, screen_zoom(height), steady):
            text, boxes = find_icons(area, line)
            text, boxes = spoken_line(
                line.text, text, boxes, (line.x + x0, line.y + y0, line.width, line.height),
                (width, height))
            line = trim_icons(line, text, boxes)
            if line is not None:
                lines.append(Block(line.text, (line.x + x0, line.y + y0, line.width, line.height),
                                   icons=tuple((x + x0, y + y0, w, h)
                                               for x, y, w, h in line.icons)))
        names, blocks = self._profile["names"], []
        lines = self._without_names(lines)
        as_pictures = self._service.reads_pictures and not whole
        found = lines if as_pictures else group_lines(lines)
        for block in found:
            text = repair_words(apply_ocr_fixes(block.text, self._profile["ocr_fixes"]))
            text = tidy(fix_speaker(text, names))
            words = plain(text)
            sure = worth_translating(words, names)
            if sure or as_pictures and looks_like_text(words, names):
                color = sample_background(picture, tuple(int(v) for v in block.box))
                blocks.append(Block(text, block.box, color, block.line_height or block.box[3],
                                    sure, block.icons))
        return blocks

    def _without_names(self, lines: list[Block]) -> list[Block]:
        """Texts that must not leave this computer are not even followed."""
        private, now = self._service.private, time.monotonic()
        if not private:
            return lines
        self._hidden = [(b, t) for b, t in self._hidden if now - t <= KEEP]
        self._hidden += [(x.box, now) for x in lines if private.found_in(x.text)]
        return [x for x in lines
                if not any(overlap(x.box, b) > SAME_PLACE for b, _ in self._hidden)]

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
                self._note("Ekran", key, text, result, service, read_ms, asked_at)

    def _note(self, kind: str, read: str, text: str, result, service: TranslationService,
              read_ms: float, asked_at: float) -> None:
        """For the log and for the page that shows how well it goes."""
        engine = ("önbellek" if result.cached else "Argos" if result.offline
                  else "Gemini" if service.online_ready() else "Qwen")
        took = time.monotonic() - asked_at
        log.info("%s %s | OCR %.0f ms, çeviri %.2f sn | %s => %s", kind.upper(), engine, read_ms,
                 took, text, result.text)
        self.records.add(kind, read, text, result.text, engine, read_ms, took)

    def _emit_screen(self, shape) -> None:
        height, width = self._size = shape[:2]
        items = []
        for block in self._blocks:
            found = self._known.get(block.text)
            if found and found[0] and found[0].strip().lower() != block.text.strip().lower():
                item = self._item(block, found[0], found[1], width, height)
                talk = self._is_talk(block.text, block.box, time.monotonic())
                if talk and self._profile["language"] != "tr" or (
                        not talk and self._profile["menus"] == "both"):
                    item = replace(item, beside=True)
                if talk or self._profile["menus"] != "en":
                    items.append(item)
        self.screen.emit(items)

    @staticmethod
    def _item(block: Block, text: str, offline: bool, width: int, height: int) -> Item:
        x, y, w, h = block.box
        return Item(text, (x / width, y / height, w / width, h / height), block.background,
                    block.line_height / height, offline)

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
        generation, service, piece = self._generation, self._service, None
        if service.reads_pictures and spot is not None and self._picture is not None:
            height, width = self._picture.shape[:2]
            x, y, w, h = spot.box
            box = (x * width, y * height, w * width, h * height)
            if service.private.found_in(text):
                return
            piece = cut_text(self._picture, box, min(box[3], LINE_HEIGHT * height))

        def job():
            asked_at = time.monotonic()
            result = service.read_many([piece], [text])[0] if piece else None
            result = result or service.translate(text)
            if generation != self._generation or not result.text:
                return  # a newer subtitle is already on screen
            self.translated.emit(result.text, result.offline, spot)
            self._said = (text, result.text)
            self.said.emit(text, result.text, spot.box if spot else None)
            self.talked.emit(f"{generation}-{id(service)}", text, result.text)
            log.info("toplam %.2f sn", time.monotonic() - first_seen)
            self._note("Altyazı", text, getattr(result, "source", text), result, service, ocr_ms,
                       asked_at)

        self._pool.submit(job)

    def _clear(self) -> None:
        self._generation += 1
        self._blocks = []
        self._full, self._places = (GridWatch(), ScreenTracker()), CaptionTracker()
        self._speech = Conversation()
        self._newer_picture = None
        self.screen.emit([])
        self.cleared.emit()
        self._tell_now(None)
