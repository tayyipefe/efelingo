# SPDX-License-Identifier: AGPL-3.0-only
"""Hafıza: the translations kept on this computer, counted on the Çeviri page and wiped on request."""
import pytest
from PySide6.QtWidgets import QApplication

from altyazitr import page_translation
from altyazitr.cache import TranslationCache
from altyazitr.packs import SHELF
from altyazitr.page_translation import TranslationPage
from altyazitr.settings import Settings


@pytest.fixture
def cache(tmp_path):
    made = TranslationCache(tmp_path / "cache.db")
    yield made
    made.close()


@pytest.fixture
def app():
    yield QApplication.instance() or QApplication([])


def test_the_memory_counts_translations_but_not_the_lines_a_pack_learned(cache):
    assert cache.count() == 0
    cache.put("Jedi", "Stay close.", "Yakın dur.")
    cache.put("Hobbit", "Run!", "Koş!")
    cache.put("Jedi" + SHELF, "Trust the force.", "Güce güven.")
    assert cache.count() == 2


def test_wiping_the_memory_keeps_the_lines_a_pack_learned(cache):
    cache.put("Jedi", "Stay close.", "Yakın dur.")
    cache.put("Jedi" + SHELF, "Trust the force.", "Güce güven.")
    cache.clear()
    assert cache.count() == 0 and cache.get("Jedi", "Stay close.") is None
    assert cache.all("Jedi" + SHELF) == [("trust the force.", "Güce güven.")]


def test_the_page_tells_how_much_is_kept(app, tmp_path, cache):
    page = TranslationPage(Settings.load(tmp_path / "s.json"), cache)
    assert page.memory.text() == "Hafıza boş. Çevrilen her yazı bu bilgisayarda saklanır, bir daha anında gelir."
    assert page.forget.isHidden()
    cache.put("Jedi", "Stay close.", "Yakın dur.")
    page.refresh()
    assert page.memory.text() == ("Hafızada 1 çeviri var. Hepsi bu bilgisayarda; aynısı bir daha anında gelir.")
    assert not page.forget.isHidden()


def test_wiping_from_the_page_asks_first(app, tmp_path, cache, monkeypatch):
    page = TranslationPage(Settings.load(tmp_path / "s.json"), cache)
    cache.put("Jedi", "Stay close.", "Yakın dur.")
    page.refresh()
    asked = []
    monkeypatch.setattr(page_translation.slips, "ask_yes", lambda parent, text: asked.append(text) or False)
    page.forget.click()
    assert cache.count() == 1
    assert asked == ["Hafızadaki bütün çeviriler silinsin mi? Öğren defteri ve oyun paketleri kalır. "
                     "Geri alınamaz."]
    monkeypatch.setattr(page_translation.slips, "ask_yes", lambda parent, text: True)
    page.forget.click()
    assert cache.count() == 0 and page.forget.isHidden()
    assert page.memory.text().startswith("Hafıza boş.")


def test_without_a_memory_the_page_shows_no_memory_rows(app, tmp_path):
    page = TranslationPage(Settings.load(tmp_path / "s.json"))
    assert page.memory.isHidden() and page.forget.isHidden()


def test_a_broken_memory_file_is_put_aside(tmp_path):
    from altyazitr.cache import TranslationCache
    path = tmp_path / "cache.db"
    path.write_bytes(b"this is not a database at all" * 100)
    cache = TranslationCache(path)
    cache.put("g", "Grab the crate.", "Sandığı al.")
    assert cache.get("g", "Grab the crate.") == "Sandığı al."
    cache.close()
    assert list(tmp_path.glob("cache.db.bozuk*"))


def test_the_memory_keeps_only_the_newest_lines(tmp_path):
    from altyazitr.cache import TranslationCache
    cache = TranslationCache(tmp_path / "cache.db", most=3)
    for n in range(5):
        cache.put("g", f"Line {n}", f"Satır {n}")
    assert cache.get("g", "Line 0") is None and cache.get("g", "Line 4") == "Satır 4"
    assert cache.count() == 3
    cache.close()
