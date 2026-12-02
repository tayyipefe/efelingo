"""GeminiTranslator against a real local HTTP server (no internet, no key)."""
import base64
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from altyazitr.translation import (BadKeyError, GeminiTranslator, NoCreditError, QuotaError, ServerBusyError,
                                   describe_error)

ANSWER = {"candidates": [{"content": {"role": "model", "parts": [{"text": "Buraya gel."}]},
                          "finishReason": "STOP"}]}


@pytest.fixture
def server():
    class Handler(BaseHTTPRequestHandler):
        status, body, delay, headers_seen, request = 200, ANSWER, 0.0, {}, b""
        asked, only_first = 0, False

        def do_POST(self):
            Handler.headers_seen = {k.lower(): v for k, v in self.headers.items()}
            Handler.request = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            Handler.asked += 1
            time.sleep(Handler.delay if Handler.asked == 1 or not Handler.only_first else 0)
            data = json.dumps(Handler.body).encode()
            try:
                self.send_response(Handler.status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except OSError:
                pass  # the client gave up waiting

        def log_message(self, *args):
            pass

    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    Handler.url = f"http://127.0.0.1:{http.server_port}"
    yield Handler
    http.shutdown()
    http.server_close()


def engine(server, **kwargs):
    return GeminiTranslator("fake", "some-model", "prompt", base_url=server.url, **kwargs)


def fail_with(server, code, status, message="", details=()):
    server.status = code
    server.body = {"error": {"code": code, "status": status, "message": message,
                             "details": list(details)}}


def test_answer_text_is_returned(server):
    assert engine(server).translate("Come here.") == "Buraya gel."


def test_no_server_deadline_is_sent(server):
    engine(server).translate("Come here.")
    assert "x-server-timeout" not in server.headers_seen


def test_slow_answer_is_abandoned(server):
    server.delay = 2.0
    started = time.monotonic()
    with pytest.raises(Exception):
        engine(server, timeout=0.5).translate("Come here.")
    assert time.monotonic() - started < 1.5


def test_quota_answer_is_recognised(server):
    fail_with(server, 429, "RESOURCE_EXHAUSTED")
    with pytest.raises(QuotaError):
        engine(server).translate("Come here.")


def test_account_without_credit_is_recognised(server):
    fail_with(server, 402, "PAYMENT_REQUIRED", "Your prepayment credits are depleted.")
    with pytest.raises(NoCreditError):
        engine(server).translate("Come here.")


def test_busy_server_is_recognised(server):
    fail_with(server, 503, "UNAVAILABLE")
    with pytest.raises(ServerBusyError):
        engine(server).translate("Come here.")


def test_rejected_key_is_recognised(server):
    fail_with(server, 403, "PERMISSION_DENIED")
    with pytest.raises(BadKeyError):
        engine(server).translate("Come here.")


def test_error_description_has_the_reason(server):
    fail_with(server, 400, "INVALID_ARGUMENT", "Manually set deadline 3s is too short.")
    with pytest.raises(Exception) as caught:
        engine(server).translate("Come here.")
    text = describe_error(caught.value)
    assert "400" in text and "too short" in text


def test_list_is_sent_and_read_back_in_order(server):
    server.body = {"candidates": [{"content": {"role": "model", "parts": [
        {"text": '["Yeni Oyun", "Ayarlar"]'}]}, "finishReason": "STOP"}]}
    assert engine(server).translate_many(["New Game", "Options"]) == ["Yeni Oyun", "Ayarlar"]


def test_unreadable_list_is_an_error(server):
    with pytest.raises(ValueError):
        engine(server).translate_many(["New Game", "Options"])


def say(server, text):
    server.body = {"candidates": [{"content": {"role": "model", "parts": [{"text": text}]},
                                   "finishReason": "STOP"}]}


def test_pictures_are_sent_and_read_back_in_order(server):
    say(server, '[{"source": "New Game", "turkish": "Yeni Oyun"},'
                ' {"source": "", "turkish": ""}]')
    assert engine(server).read_many([b"one", b"two"]) == [("New Game", "Yeni Oyun"), ("", "")]
    parts = json.loads(server.request)["contents"][0]["parts"]
    pictures = [p["inlineData"] for p in parts if "inlineData" in p]
    assert all("image/jpeg" in p.values() for p in pictures)
    assert [base64.b64decode(p["data"]) for p in pictures] == [b"one", b"two"]


@pytest.mark.parametrize("text", ["Buraya gel.", '["a"]', '[{"source": "a"}]', "{}"])
def test_unreadable_picture_answer_is_an_error(server, text):
    say(server, text)
    with pytest.raises(ValueError):
        engine(server).read_many([b"one"])


def test_pictures_get_a_longer_wait(server):
    say(server, '[{"source": "New Game", "turkish": "Yeni Oyun"}]')
    server.delay = 0.8
    assert engine(server, timeout=0.3, picture_timeout=3.0).read_many([b"one"])[0][1] == "Yeni Oyun"


def test_quota_answer_tells_how_long_to_wait(server):
    fail_with(server, 429, "RESOURCE_EXHAUSTED", details=[
        {"violations": [{"quotaId": "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"}]},
        {"retryDelay": "53s"}])
    with pytest.raises(QuotaError) as caught:
        engine(server).translate("Come here.")
    assert (caught.value.seconds, caught.value.daily) == (53.0, False)


def test_daily_quota_is_recognised(server):
    fail_with(server, 429, "RESOURCE_EXHAUSTED", details=[
        {"violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}])
    with pytest.raises(QuotaError) as caught:
        engine(server).translate("Come here.")
    assert caught.value.daily is True


@pytest.mark.parametrize("details", [[], [None], ["x"], [{"retryDelay": "soon"}],
                                     [{"violations": [None]}]])
def test_odd_quota_answers_do_not_break(server, details):
    fail_with(server, 429, "RESOURCE_EXHAUSTED", details=details)
    with pytest.raises(QuotaError) as caught:
        engine(server).translate("Come here.")
    assert (caught.value.seconds, caught.value.daily) == (None, False)


def test_stuck_question_is_asked_once_more(server):
    server.delay, server.only_first = 3.0, True
    started = time.monotonic()
    gemini = engine(server, timeout=5.0, patience=0.4)
    assert gemini.translate("Come here.") == "Buraya gel."
    assert time.monotonic() - started < 2.0
    assert server.asked == 2


def test_quick_question_is_asked_only_once(server):
    engine(server, timeout=5.0, patience=0.5).translate("Come here.")
    time.sleep(0.8)
    assert server.asked == 1


def test_stuck_question_is_not_repeated_without_allowance(server):
    server.delay = 1.0
    gemini = engine(server, timeout=5.0, patience=0.2)
    gemini.may_repeat = lambda: False
    assert gemini.translate("Come here.") == "Buraya gel."
    assert server.asked == 1


def test_failed_question_is_not_repeated(server):
    fail_with(server, 429, "RESOURCE_EXHAUSTED")
    with pytest.raises(QuotaError):
        engine(server, patience=0.2).translate("Come here.")
    assert server.asked == 1


def test_stuck_questions_do_not_block_new_ones(server):
    server.delay = 4.0
    gemini = engine(server, timeout=0.05)
    for _ in range(10):
        with pytest.raises(TimeoutError):
            gemini.translate("Come here.")
    server.delay, gemini._timeout = 0.0, 2.0
    started = time.monotonic()
    assert gemini.translate("Come here.") == "Buraya gel."
    assert time.monotonic() - started < 1.5


def test_questions_are_not_repeated_while_google_is_slow(server):
    server.delay = 0.7
    gemini = engine(server, timeout=5.0, patience=0.3)
    gemini.may_repeat = lambda: False
    gemini.translate("One.")
    gemini.translate("Two.")
    gemini.may_repeat = lambda: True
    gemini.translate("Three.")
    assert server.asked == 3


def test_name_of_the_reached_limit_is_logged(server):
    fail_with(server, 429, "RESOURCE_EXHAUSTED", details=[
        {"violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier",
                         "quotaValue": "500"}]}, {"retryDelay": "53s"}])
    with pytest.raises(QuotaError) as caught:
        engine(server).translate("Come here.")
    assert "PerDay" in describe_error(caught.value) and "500" in describe_error(caught.value)
