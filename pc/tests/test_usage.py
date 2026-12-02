"""How many free Gemini questions are left today, as far as this program knows."""
from datetime import datetime, timezone

from altyazitr.cache import TranslationCache
from altyazitr.translation import QuotaError, TranslationService
from altyazitr.usage import Usage


class Clock:
    def __init__(self, *when):
        self.now = datetime(*when, tzinfo=timezone.utc)

    def __call__(self):
        return self.now


def test_questions_are_counted_over_restarts(tmp_path):
    clock = Clock(2026, 12, 3, 12)
    usage = Usage(tmp_path / "usage.json", clock)
    for _ in range(3):
        usage.take()
    assert Usage(tmp_path / "usage.json", clock).left() == 497


def test_new_day_begins_at_eight_utc(tmp_path):
    clock = Clock(2026, 12, 3, 7, 59)
    usage = Usage(tmp_path / "usage.json", clock)
    usage.take()
    assert usage.left() == 499
    clock.now = datetime(2026, 12, 3, 8, 1, tzinfo=timezone.utc)
    assert usage.left() == 500


def test_used_up_day_has_nothing_left(tmp_path):
    clock = Clock(2026, 12, 3, 12)
    usage = Usage(tmp_path / "usage.json", clock)
    usage.take()
    usage.used_up()
    assert Usage(tmp_path / "usage.json", clock).left() == 0
    clock.now = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
    assert usage.left() == 500


def test_more_than_the_limit_is_never_negative(tmp_path):
    usage = Usage(tmp_path / "usage.json", Clock(2026, 12, 3, 12), limit=2)
    for _ in range(5):
        usage.take()
    assert usage.left() == 0


def test_damaged_file_starts_again(tmp_path):
    path = tmp_path / "usage.json"
    path.write_text("[1, 2", encoding="utf-8")
    usage = Usage(path, Clock(2026, 12, 3, 12))
    usage.take()
    assert usage.left() == 499


def test_folder_that_cannot_be_written_does_not_stop_the_game(tmp_path):
    blocked = tmp_path / "file"
    blocked.write_text("x", encoding="utf-8")
    usage = Usage(blocked / "usage.json", Clock(2026, 12, 3, 12))
    usage.take()
    assert usage.left() == 499


class Engine:
    def __init__(self, error=None):
        self.error = error

    def translate(self, text):
        if self.error:
            raise self.error
        return "Çeviri"

    def read_many(self, pictures):
        if self.error:
            raise self.error
        return [("Open the door", "Kapıyı aç") for _ in pictures]

    translate_many = read_many


def service(tmp_path, engine, usage):
    return TranslationService(engine, Engine(), TranslationCache(tmp_path / "c.db"), pictures=True,
                              usage=usage)


def test_every_question_counts(tmp_path):
    usage = Usage(tmp_path / "usage.json", Clock(2026, 12, 3, 12))
    made = service(tmp_path, Engine(), usage)
    made.translate("Open the old door")
    made.read_many([b"p"], ["Close the new door"])
    assert usage.left() == 498 and made.engine_now == "Gemini"


def test_used_up_day_is_known_from_google(tmp_path):
    usage = Usage(tmp_path / "usage.json", Clock(2026, 12, 3, 12))
    made = service(tmp_path, Engine(QuotaError("dolu", 39000.0, True)), usage)
    made.read_many([b"p"], ["Close the new door"])
    assert usage.left() == 0 and made.engine_now == "Argos"


def test_full_minute_is_not_a_used_up_day(tmp_path):
    usage = Usage(tmp_path / "usage.json", Clock(2026, 12, 3, 12))
    service(tmp_path, Engine(QuotaError("dolu", 20.0, False)), usage).translate("Open it now")
    assert usage.left() == 499


def test_local_model_is_named_while_gemini_rests(tmp_path):
    class Local:
        ready = free = True

        def wake(self):
            pass

        def translate(self, text):
            return "Yerel"

    made = TranslationService(Engine(QuotaError("dolu", 39000.0, True)), Engine(),
                              TranslationCache(tmp_path / "c.db"), local=Local())
    made.translate("Open the old door")
    assert made.engine_now == "Qwen"
