"""The way to Efelingo on a television: finding it, sending subtitles, helping it translate."""
import json
import socket
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from altyazitr import tv_link
from altyazitr.cache import TranslationCache
from altyazitr.packs import GamePack, PackLibrary
from altyazitr.patch_texts import fingerprint
from altyazitr.tv_link import HelpServer, Link, LinkError, find_screens, pack_for_tv, post


class Television:
    """A small stand-in for the app on the TV."""

    def __init__(self, code="4321", wait=0.0):
        self.code, self.wait, self.got, self.solo = code, wait, [], False
        self.heads = []
        tv = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                time.sleep(tv.wait)
                tv.heads.append(self.headers.get(tv_link.CODE_HEADER))
                right = body.get("code") == tv.code
                if right:
                    tv.got.append((self.path, body))
                answer = json.dumps({"ok": False, "solo": True} if tv.solo else
                                    {"ok": True, "name": "TCL", "lines": 2}).encode()
                self.send_response(200 if right else 403)
                self.send_header("Content-Length", str(len(answer)))
                self.end_headers()
                self.wfile.write(answer)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_port
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def subtitles(self):
        return [b for p, b in self.got if p == "/subtitle"]


@pytest.fixture
def tv():
    made = Television()
    yield made
    made.server.shutdown()


def until(test, seconds=3):
    end = time.monotonic() + seconds
    while not test():
        assert time.monotonic() < end, "took too long"
        time.sleep(0.02)


# finding -----------------------------------------------------------------------
def test_screens_in_the_network_answer_with_their_name(monkeypatch):
    box = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    box.bind(("127.0.0.1", 0))
    monkeypatch.setattr(tv_link, "FIND_PORT", box.getsockname()[1])

    def answer():
        word, sender = box.recvfrom(100)
        assert word == b"EFELINGO?"
        box.sendto(b"not json", sender)
        box.sendto(json.dumps({"app": "Efelingo", "kind": "tv", "name": "TCL TV",
                               "port": 8765}).encode(), sender)

    threading.Thread(target=answer, daemon=True).start()
    found = find_screens(0.6, ["127.0.0.1"])
    assert [(s.address, s.port, s.name) for s in found] == [("127.0.0.1", 8765, "TCL TV")]
    box.close()


def test_a_phone_that_reads_is_found_too(monkeypatch):
    box = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    box.bind(("127.0.0.1", 0))
    monkeypatch.setattr(tv_link, "FIND_PORT", box.getsockname()[1])

    def answer():
        _, sender = box.recvfrom(100)
        for kind in ("reader", "other"):
            box.sendto(json.dumps({"app": "Efelingo", "kind": kind, "name": kind, "port": 8765}).encode(), sender)

    threading.Thread(target=answer, daemon=True).start()
    assert [(s.name, s.kind) for s in find_screens(0.6, ["127.0.0.1"])] == [("reader", "reader")]
    box.close()


def test_nobody_there_is_an_empty_list(monkeypatch):
    monkeypatch.setattr(tv_link, "FIND_PORT", 9)
    assert find_screens(0.2, ["127.0.0.1"]) == []


# sending -----------------------------------------------------------------------
def test_wrong_code_and_no_television_are_told_in_turkish(tv):
    with pytest.raises(LinkError, match="kod"):
        post("127.0.0.1", tv.port, "/subtitle", {"code": "0000"})
    with pytest.raises(LinkError, match="ulaşılamadı"):
        post("127.0.0.1", 9, "/subtitle", {"code": "4321"}, timeout=0.5)


def test_only_home_addresses_are_asked():
    """The code and the texts never go out to the internet."""
    with pytest.raises(LinkError, match="ev ağı"):
        post("8.8.8.8", 8765, "/subtitle", {"code": "1"}, timeout=0.2)
    with pytest.raises(LinkError, match="adres"):
        post("bad address", 8765, "/subtitle", {"code": "1"}, timeout=0.2)


def test_what_is_on_the_screen_goes_to_the_television(tv):
    link = Link()
    link.use("127.0.0.1", tv.port, "4321")
    link.show("Run!", "Koş!", (0.3, 0.85, 0.4, 0.04))
    until(lambda: len(tv.subtitles()) == 1)
    link.show("", "", None)
    until(lambda: len(tv.subtitles()) == 2)
    link.close()
    first, second = tv.subtitles()
    assert (first["english"], first["turkish"]) == ("Run!", "Koş!")
    assert first["box"] == [0.3, 0.85, 0.4, 0.04]
    assert second["turkish"] == "" and second["hide"] is True


def test_a_slow_television_gets_only_the_newest():
    tv = Television(wait=0.3)
    link = Link()
    link.use("127.0.0.1", tv.port, "4321")
    for n in range(10):
        link.show("", f"cümle {n}", None)
        time.sleep(0.01)
    until(lambda: tv.subtitles() and tv.subtitles()[-1]["turkish"] == "cümle 9")
    assert len(tv.subtitles()) <= 3
    link.close()
    tv.server.shutdown()


def test_a_link_that_is_off_sends_nothing(tv):
    link = Link()
    link.use("127.0.0.1", tv.port, "4321")
    link.use("", 0, "")
    link.show("Run!", "Koş!", None)
    time.sleep(0.2)
    assert tv.got == []
    link.close()


def test_a_missing_television_is_told_once():
    told = []
    link = Link(told.append)
    link.use("127.0.0.1", 9, "4321")
    for n in range(3):
        link.show("", f"cümle {n}", None)
        time.sleep(0.4)
    until(lambda: told)
    time.sleep(0.3)
    assert len(told) == 1 and "ulaşılamadı" in told[0]
    link.close()


def test_the_code_stands_in_front_of_a_big_game(tv):
    """The television looks at the code before it takes in everything else."""
    post("127.0.0.1", tv.port, "/pack", {"code": "4321", "pack": {}})
    assert tv.heads == ["4321"]


def test_a_television_that_reads_itself_is_told(tv):
    told = []
    tv.solo = True
    link = Link(told.append)
    link.use("127.0.0.1", tv.port, "4321")
    link.show("Run!", "Koş!", None)
    until(lambda: told)
    assert "Yalnız ekran" in told[0]
    link.close()


# helping -----------------------------------------------------------------------
def ask(port, body):
    request = urllib.request.Request(f"http://127.0.0.1:{port}/translate",
                                     json.dumps(body).encode(), method="POST")
    try:
        with urllib.request.urlopen(request, timeout=3) as answer:
            return json.loads(answer.read())
    except urllib.error.HTTPError as error:
        return error.code


def test_the_laptop_translates_for_the_television():
    server = HelpServer("a" * 32, lambda texts: [t.upper() for t in texts], port=0)
    assert ask(server.port, {"code": "a" * 32, "texts": ["run", "stop"]}) == {"texts": ["RUN", "STOP"]}
    server.close()


@pytest.mark.parametrize("body, status", [
    ({"code": "b" * 32, "texts": ["run"]}, 403), ({"texts": ["run"]}, 403),
    ({"code": "a" * 32, "texts": "run"}, 400), ({"code": "a" * 32, "texts": ["x"] * 100}, 400),
    ({"code": "a" * 32, "texts": ["x" * 5000]}, 400)])
def test_only_the_right_token_and_small_questions_are_answered(body, status):
    server = HelpServer("a" * 32, lambda texts: texts, port=0)
    assert ask(server.port, body) == status
    server.close()


def test_only_the_chosen_television_may_ask():
    """A token alone is worth nothing to another device."""
    chosen = ["192.168.1.20"]
    server = HelpServer("a" * 32, lambda texts: texts, port=0, allowed=lambda: chosen[0])
    assert ask(server.port, {"code": "a" * 32, "texts": ["run"]}) == 403
    chosen[0] = "127.0.0.1"
    assert ask(server.port, {"code": "a" * 32, "texts": ["run"]}) == {"texts": ["run"]}
    server.close()


def test_an_engine_that_fails_leaves_the_television_to_itself():
    def broken(texts):
        raise RuntimeError("secret details")
    server = HelpServer("a" * 32, broken, port=0)
    assert ask(server.port, {"code": "a" * 32, "texts": ["run"]}) == {"texts": [""]}
    server.close()


# the texts of a game -------------------------------------------------------------
def test_a_pack_takes_the_patch_along(tmp_path):
    cache = TranslationCache(tmp_path / "cache.db")
    library = PackLibrary([tmp_path], cache, tmp_path)
    (tmp_path / "jedi.json").write_text(json.dumps(
        {"game": "Jedi", "names": ["Cal"], "lines": [["Run!", "Koş!"]]}), encoding="utf-8")
    library.save_patch("Jedi", {fingerprint("Open the door"): "Kapıyı\naç", 7: "a\tb"})
    data = pack_for_tv(library.load("Jedi"))
    assert (data["game"], data["names"], data["lines"]) == ("Jedi", ["Cal"], [["Run!", "Koş!"]])
    rows = data["patch"].split("\n")
    assert f"{fingerprint('Open the door')}	Kapıyı" + chr(92) + "naç" in rows
    assert "7\ta b" in rows
    cache.close()


def test_a_game_without_texts_has_nothing_to_send():
    assert pack_for_tv(GamePack()) is None


def test_every_line_carries_its_sender_order_and_lease(tv):
    link = Link()
    link.use("127.0.0.1", tv.port, "4321")
    link.show("Run!", "Koş!", None)
    until(lambda: len(tv.subtitles()) == 1)
    link.show("", "", None)
    until(lambda: len(tv.subtitles()) == 2)
    link.close()
    first, second = tv.subtitles()
    assert first["sid"] == second["sid"] and second["seq"] > first["seq"]
    assert first["lease"] == tv_link.LEASE


def test_a_shown_line_is_said_again_until_it_is_hidden(tv):
    link = Link(renew=0.1)
    link.use("127.0.0.1", tv.port, "4321")
    link.show("Run!", "Koş!", None)
    until(lambda: len(tv.subtitles()) >= 4)
    link.show("", "", None)
    until(lambda: tv.subtitles()[-1].get("hide") is True)
    count = len(tv.subtitles())
    time.sleep(0.35)
    link.close()
    again = tv.subtitles()[1:4]
    assert all(b["renew"] is True and b["turkish"] == "Koş!" for b in again)
    assert [b["seq"] for b in tv.subtitles()] == sorted(b["seq"] for b in tv.subtitles())
    assert len(tv.subtitles()) == count          # nothing is said again after the hide


def test_a_new_connection_goes_on_with_the_same_sender_and_order(tv):
    # a late word of the old connection then has a smaller order, and the television drops it
    link = Link()
    link.use("127.0.0.1", tv.port, "4321")
    link.show("", "Bir", None)
    until(lambda: len(tv.subtitles()) == 1)
    link.use("127.0.0.1", tv.port, "4321")
    link.show("", "İki", None)
    until(lambda: len(tv.subtitles()) == 2)
    link.close()
    first, second = tv.subtitles()
    assert first["sid"] == second["sid"] and second["seq"] > first["seq"]


def test_the_lease_keeps_a_lost_line_at_most_a_second_and_bears_two_lost_renewals():
    assert tv_link.LEASE <= 1.0
    assert tv_link.LEASE > 3 * tv_link.RENEW
