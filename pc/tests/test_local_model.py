"""The local model (Ollama): a fake server stands in for it, nothing is loaded."""
import base64
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from altyazitr.cache import TranslationCache
from altyazitr.local_model import LocalTranslator
from altyazitr.packs import GamePack
from altyazitr.translation import QuotaError, TranslationService


@pytest.fixture
def server():
    class Handler(BaseHTTPRequestHandler):
        models, answer, delay, asked, status = ["qwen3.5:9b"], "Ben de.", 0.0, [], 200

        def _send(self, body):
            data = json.dumps(body).encode()
            try:
                self.send_response(Handler.status)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except OSError:
                pass

        def do_GET(self):
            self._send({"models": [{"name": m} for m in Handler.models]} if "tags" in self.path
                       else {"version": "1"})

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            Handler.asked.append((self.path, body))
            time.sleep(Handler.delay)
            answer = Handler.answer(body) if callable(Handler.answer) else Handler.answer
            self._send({"message": {"content": answer}})

        def log_message(self, *args):
            pass

    Handler.asked = []
    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    Handler.url = f"http://127.0.0.1:{http.server_port}"
    yield Handler
    http.shutdown()
    http.server_close()


@pytest.fixture
def local(server):
    model = LocalTranslator("qwen3.5:9b", GamePack({"game": "Jedi", "names": ["Cal"], "terms": {"Force": "Güç"}}),
                            url=server.url)
    model.prepare()
    server.asked.clear()
    return model


def talk(body):
    return body["messages"][-1]["content"]


def test_model_is_ready_after_it_is_loaded(server):
    model = LocalTranslator("qwen3.5:9b", GamePack(), url=server.url)
    assert model.ready is False
    model.prepare()
    assert model.ready is True


def test_missing_model_or_server_is_not_ready(server):
    server.models = ["other:7b"]
    model = LocalTranslator("qwen3.5:9b", GamePack(), url=server.url)
    model.prepare()
    assert model.ready is False
    away = LocalTranslator("qwen3.5:9b", GamePack(), url="http://127.0.0.1:9", program=None)
    away.prepare()
    assert away.ready is False


def test_too_slow_model_is_not_used(server):
    server.delay = 0.6
    model = LocalTranslator("qwen3.5:9b", GamePack(), url=server.url, slow=0.3)
    model.prepare()
    assert model.ready is False


def test_text_is_translated_with_the_games_terms(server, local):
    assert local.translate("Same here.") == "Ben de."
    path, body = server.asked[-1]
    assert path == "/api/chat" and talk(body) == "Same here." and body["think"] is False
    system = body["messages"][0]["content"]
    assert "Force = Güç" in system and "Cal" in system and "Jedi" in system


def test_picture_is_read(server, local):
    server.answer = "Same here."
    assert local.read(b"jpeg") == "Same here."
    message = server.asked[-1][1]["messages"][-1]
    assert base64.b64decode(message["images"][0]) == b"jpeg"


@pytest.mark.parametrize("answer, result", [('"Ben de."', "Ben de."), ("Ben\nde.", "Ben de."),
                                            ("  Ben de. ", "Ben de."), ("x" * 900, "")])
def test_answers_are_cleaned(server, local, answer, result):
    server.answer = answer
    assert local.translate("Same here.") == result


def test_broken_answer_makes_it_unready_for_a_while(server, local):
    server.status = 500
    assert local.translate("Same here.") == ""
    assert local.ready is False


def test_only_a_few_questions_wait(server, local):
    server.delay = 0.5
    threads = [threading.Thread(target=local.translate, args=("Same here.",)) for _ in range(3)]
    for thread in threads:
        thread.start()
    time.sleep(0.15)
    assert local.free is False
    for thread in threads:
        thread.join()
    assert local.free is True


def test_model_leaves_the_graphics_memory_at_the_end(server, local):
    local.close()
    path, body = server.asked[-1]
    assert path == "/api/generate" and body["keep_alive"] == 0
    assert local.ready is False


# together with Gemini --------------------------------------------------------
class Local:
    ready, free = True, True

    def __init__(self, read="Grab the crate now!", turkish="Çabuk! Bitir şunu!"):
        self._read, self._turkish, self.pictures, self.texts, self.woken = read, turkish, [], [], 0

    def read(self, picture):
        self.pictures.append(picture)
        return self._read

    def translate(self, text, context=()):
        self.texts.append(text)
        return self._turkish

    def wake(self):
        self.woken += 1


class Gemini:
    def __init__(self, error=None):
        self.error, self.asked = error, 0

    def read_many(self, pictures, context=()):
        self.asked += 1
        if self.error:
            raise self.error
        return [("Grab the crate now!", "Acele et!") for _ in pictures]

    def translate(self, text, context=()):
        self.asked += 1
        if self.error:
            raise self.error
        return "Acele et!"


class Argos:
    def translate(self, text, context=()):
        return "argos"


@pytest.fixture
def cache(tmp_path):
    cache = TranslationCache(tmp_path / "cache.db")
    yield cache
    cache.close()


def service(cache, online, local, **more):
    return TranslationService(online, Argos(), cache, "x", pictures=True, local=local, **more)


def test_gemini_comes_first(cache):
    local = Local()
    result = service(cache, Gemini(), local).read_many([b"p"], ["Grab the crate now!"])[0]
    assert (result.text, result.engine) == ("Acele et!", "Gemini") and local.texts == []


def test_local_model_takes_over_at_once_when_gemini_refuses(cache):
    local = Local()
    s = service(cache, Gemini(QuotaError("dolu", seconds=600.0)), local)
    result = s.read_many([b"p"], ["Grab the crate now!"])[0]
    assert (result.text, result.engine, result.offline) == ("Çabuk! Bitir şunu!", "Qwen", False)
    assert s.online_ready() and s.may_ask() and s.reads_pictures and s.one_by_one


def test_local_model_takes_over_while_questions_are_rationed(cache):
    gemini, local = Gemini(), Local()
    s = service(cache, gemini, local, per_minute=3)
    for i in range(6):
        s.read_many([b"p"], [f"Open the {'red blue green white black brown'.split()[i]} door now"])
    assert gemini.asked <= 2 and len(local.texts) >= 4


def test_cleanly_read_text_needs_no_picture(cache):
    local = Local()
    service(cache, None, local).read_many([b"p"], ["Hurry up and end it!"])
    assert local.pictures == [] and local.texts == ["Hurry up and end it!"]


def test_misread_text_is_read_from_its_picture(cache):
    local = Local()
    result = service(cache, None, local).read_many([b"p"], ["Gnab tbe cnate mow!"])[0]
    assert local.pictures == [b"p"] and local.texts == ["Grab the crate now!"]
    assert result.source == "Grab the crate now!"


@pytest.mark.parametrize("read", ["", "xq zzt", "Uzaktan Oynama bağlandı.", "12 / 30"])
def test_picture_without_english_shows_nothing(cache, read):
    local = Local(read=read)
    result = service(cache, None, local).read_many([b"p"], ["xyq wvb"])[0]
    assert result.text == "" and local.texts == []


def test_unchanged_answer_shows_nothing(cache):
    assert service(cache, None, Local(turkish="Hurry up and end it!")).read_many(
        [b"p"], ["Hurry up and end it!"])[0].text == ""


def test_same_line_is_not_translated_twice(cache):
    local = Local()
    s = service(cache, None, local)
    for _ in range(2):
        result = s.read_many([b"p"], ["Hurry up and end it!"])[0]
    assert result.text == "Çabuk! Bitir şunu!" and len(local.texts) == 1


def test_local_lines_are_not_learned_into_the_pack(cache):
    pack = GamePack({"game": "x"})
    service(cache, None, Local(), pack=pack).read_many([b"p"], ["Hurry up and end it!"])
    assert len(pack) == 0


def test_gemini_translates_a_line_again_that_only_the_local_model_knew(cache):
    service(cache, None, Local()).read_many([b"p"], ["Hurry up and end it!"])
    assert service(cache, Gemini(), Local()).read_many([b"p"], ["Hurry up and end it!"])[0].text == "Acele et!"


def test_without_answer_from_the_local_model_there_is_no_reading(cache):
    assert service(cache, None, Local(turkish="")).read_many([b"p"], ["Hurry up and end it!"]) == [None]


def test_subtitle_modes_use_the_local_model_before_argos(cache):
    assert service(cache, None, Local()).translate("Grab the other crate!").text == "Çabuk! Bitir şunu!"
    sleeping = Local()
    sleeping.ready = False
    assert service(cache, None, sleeping).translate("Grab the other crate!").text == "argos"


def test_local_model_is_woken_when_gemini_stays_away_for_long(cache):
    local = Local()
    local.ready = False
    s = service(cache, Gemini(QuotaError("dolu", seconds=600.0)), local)
    s.read_many([b"p"], ["Hurry up and end it!"])
    assert local.woken == 1 and s.online_ready() is False


def test_packs_can_be_filled_by_the_local_model(cache):
    assert service(cache, None, Local()).prepare(["a", "b"]) == ["Çabuk! Bitir şunu!"] * 2


def test_quick_translation_comes_from_the_local_model_when_it_is_there(cache):
    local = Local()
    s = service(cache, Gemini(), local)
    assert (s.quick("Grab the other crate!").text, s.quick("Grab the other crate!").offline) == ("Çabuk! Bitir şunu!", False)
    local.ready = False
    assert service(cache, Gemini(), local).quick("Grab the third crate!").offline is True


def test_early_work_is_done_beside_gemini_too(cache):
    local = Local()
    s = service(cache, Gemini(), local)
    s.prefetch("Grab the other crate!")
    s._early["Grab the other crate!"].result(timeout=2)
    assert local.texts == ["Grab the other crate!"]


def test_game_wakes_the_model_and_its_end_lets_it_rest(cache):
    class Sleeper(Local):
        rested = 0

        def rest(self):
            self.rested += 1
    local = Sleeper()
    s = service(cache, Gemini(), local)
    s.game_started()
    s.game_ended()
    assert (local.woken, local.rested) == (1, 1)
    service(cache, Gemini(), None).game_started()  # works without a local model
    service(cache, Gemini(), None).game_ended()


def test_resting_model_leaves_the_graphics_memory_and_can_come_back(server, local):
    local.rest()
    assert server.asked[-1][1]["keep_alive"] == 0 and local.ready is False
    local.prepare()
    assert local.ready is True


@pytest.mark.parametrize("answer", [
    "Üzgünüm, aradığınız bilgiyi sağlayamıyorum.", "Üzgünüm, bu konuda yardımcı olamam.",
    "I'm sorry, but I can't help with that.", "As an AI language model, I cannot translate this.",
    "Bu metni çeviremem.", "Çeviri: Kasayı al.", "Lütfen çevrilecek metni gönderin.",
    "Resimde okunabilir bir yazı yok.", "The image does not contain any text."])
def test_answers_about_itself_are_never_shown(server, local, answer):
    server.answer = answer
    assert local.translate("Grab the crate now!") in ("", "Kasayı al.")
    assert local.read(b"p") in ("", "Çeviri: Kasayı al.")


@pytest.mark.parametrize("text, answer", [("I'm sorry, I can't help you.", "Üzgünüm, sana yardım edemem."),
                                          ("Sorry, I can't.", "Üzgünüm, yapamam."),
                                          ("Send me the text.", "Metni bana gönder.")])
def test_game_lines_that_sound_similar_stay(server, local, text, answer):
    server.answer = answer
    assert local.translate(text) == answer


def test_invented_reading_is_not_used(cache):
    local = Local(read="The quick brown fox jumps over the lazy dog")
    result = service(cache, None, local).read_many([b"p"], ["Pness ong bntton zq"])[0]
    assert result.text == "" and local.texts == []


def test_line_read_from_the_picture_is_looked_up_in_the_pack(cache):
    local = Local(read="Culinary Curiosity")
    pack = GamePack({"game": "x", "lines": [("Culinary Curiosity", "Mutfak Merakı")]})
    result = service(cache, None, local, pack=pack).read_many([b"p"], ["Cnlin[ry Cqriostty xv"])[0]
    assert result.text == "Mutfak Merakı" and local.texts == []
