"""Translates the texts of a file into a game pack, in the background."""
import time

from PySide6.QtCore import QThread, Signal

from .log import get_logger
from .packs import GamePack

GROUP = 30          # texts in one question
GIVE_UP = 300.0     # seconds without Gemini that end the work
log = get_logger()


class PackBuilder(QThread):
    progress = Signal(int, int)   # done, total
    ended = Signal(int, str)      # new lines, message when it stopped early

    def __init__(self, service, pack: GamePack, pairs: list[tuple[str, str]], wait: float = 1.0):
        super().__init__()
        self._service, self._pack, self._pairs, self._wait = service, pack, pairs, wait
        self._running = True

    def stop(self) -> None:
        self._running = False

    def run(self) -> None:
        ready = [(en, tr) for en, tr in self._pairs if tr]
        open_lines = [en for en, tr in self._pairs if not tr and not self._pack.has(en)]
        new, total = self._pack.add_many(ready), len(self._pairs)
        done, message = total - len(open_lines), ""
        self.progress.emit(done, total)
        while open_lines and self._running:
            group = open_lines[:GROUP]
            answers = self._service.prepare(group)
            if answers is None:
                if self._service.offline_for() > GIVE_UP:
                    message = "Gemini şu an cevap vermiyor; kalanları sonra ekleyebilirsin"
                    break
                time.sleep(self._wait)
                continue
            new += self._pack.add_many(list(zip(group, answers)))
            open_lines = open_lines[GROUP:]
            done += len(group)
            self.progress.emit(done, total)
        log.info("Oyun paketi: %s yeni yazı %s", new, message)
        self.ended.emit(new, message)
