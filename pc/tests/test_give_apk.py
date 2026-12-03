"""The small page from which a phone fetches Efelingo."""
import threading
import urllib.error
import urllib.request

import pytest

from altyazitr.give_apk import PAGE_WORD, ApkDoor, at_home

APK = b"PK\x03\x04" + bytes(range(256)) * 900


@pytest.fixture
def door(tmp_path):
    file = tmp_path / "Efelingo-TV.apk"
    file.write_bytes(APK)
    (tmp_path / "secret.txt").write_text("no")
    given = []
    door = ApkDoor(file, "127.0.0.1", 0, given.append)
    threading.Thread(target=door.serve_forever, daemon=True).start()
    door.given = given
    yield door
    door.shutdown()
    door.server_close()


def get(door, path):
    return urllib.request.urlopen(f"http://127.0.0.1:{door.server_address[1]}{path}", timeout=5)


def test_the_page_has_a_button_for_the_file(door):
    with get(door, "/") as answer:
        page = answer.read().decode()
    assert answer.headers["Content-Type"].startswith("text/html")
    assert 'href="/Efelingo.apk"' in page and PAGE_WORD in page


def test_the_file_comes_whole_and_as_a_program_of_android(door):
    with get(door, "/Efelingo.apk") as answer:
        assert answer.read() == APK
    assert answer.headers["Content-Type"] == "application/vnd.android.package-archive"
    assert "Efelingo.apk" in answer.headers["Content-Disposition"]


def test_who_fetched_it_is_told(door):
    get(door, "/Efelingo.apk").read()
    door.shutdown()
    assert door.given == ["127.0.0.1"]


@pytest.mark.parametrize("path", ["/secret.txt", "/../secret.txt", "/%2e%2e/secret.txt", "/Efelingo-TV.apk"])
def test_nothing_else_is_given(door, path):
    with pytest.raises(urllib.error.HTTPError) as error:
        get(door, path)
    assert error.value.code == 404
    assert door.given == []


def test_nothing_is_taken_in(door):
    request = urllib.request.Request(f"http://127.0.0.1:{door.server_address[1]}/", b"x", method="POST")
    with pytest.raises(urllib.error.HTTPError) as error:
        urllib.request.urlopen(request, timeout=5)
    assert error.value.code == 501


@pytest.mark.parametrize("address, home", [("192.168.1.20", True), ("10.0.0.7", True), ("127.0.0.1", True),
                                           ("8.8.8.8", False), ("", False), ("salon", False)])
def test_only_the_home_network_counts(address, home):
    assert at_home(address) is home


def test_a_stranger_is_turned_away(door, monkeypatch):
    monkeypatch.setattr("altyazitr.give_apk.at_home", lambda address: False)
    with pytest.raises(urllib.error.HTTPError) as error:
        get(door, "/Efelingo.apk")
    assert error.value.code == 403


def test_the_door_closes_by_itself(tmp_path):
    file = tmp_path / "a.apk"
    file.write_bytes(APK)
    door = ApkDoor(file, "127.0.0.1", 0)
    thread = threading.Thread(target=door.open_for, args=(0.3,), daemon=True)
    thread.start()
    thread.join(5)
    assert not thread.is_alive()
    with pytest.raises(OSError):
        get(door, "/")
