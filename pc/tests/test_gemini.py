"""GeminiTranslator against a real local HTTP server (no internet, no key)."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from altyazitr.translation import (BadKeyError, GeminiTranslator, QuotaError, ServerBusyError,
                                   describe_error)

ANSWER = {"candidates": [{"content": {"role": "model", "parts": [{"text": "Buraya gel."}]},
                          "finishReason": "STOP"}]}


@pytest.fixture
def server():
    class Handler(BaseHTTPRequestHandler):
        status, body, delay, headers_seen = 200, ANSWER, 0.0, {}

        def do_POST(self):
            Handler.headers_seen = {k.lower(): v for k, v in self.headers.items()}
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            time.sleep(Handler.delay)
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

    http = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    Handler.url = f"http://127.0.0.1:{http.server_port}"
    yield Handler
    http.shutdown()
    http.server_close()


def engine(server, **kwargs):
    return GeminiTranslator("fake", "some-model", "prompt", base_url=server.url, **kwargs)


def fail_with(server, code, status, message=""):
    server.status = code
    server.body = {"error": {"code": code, "status": status, "message": message}}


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
