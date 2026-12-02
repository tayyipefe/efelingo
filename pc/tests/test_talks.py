"""The last talks and the notebook."""
from altyazitr.talks import History, Notebook


def test_newest_talk_is_last():
    history = History()
    history.add("1", "Hello there.", "Selam.")
    history.add("2", "Nice try.", "İyi denemeydi.")
    assert history.last().english == "Nice try."
    assert [t.turkish for t in history.all()] == ["Selam.", "İyi denemeydi."]


def test_better_translation_replaces_the_old_one():
    history = History()
    history.add("1", "Looks valuable Why don hang", "Değerli. Asayım mı?")
    history.add("1", "Looks valuable. Why don't I hang onto that?", "Değerli, ben tutayım mı?")
    assert [t.turkish for t in history.all()] == ["Değerli, ben tutayım mı?"]


def test_the_same_talk_read_again_is_not_listed_twice():
    history = History()
    history.add("1", "STORMTROOPER - Word is there was an assassination", "Bir suikast")
    history.add("2", "STORMTROOPER Word is there was an assassination attempt.", "Suikast var.")
    history.add("3", "Word is there was an assassination attempt.", "Suikast girişimi olmuş.")
    assert len(history.all()) == 1
    assert history.last().turkish == "Suikast girişimi olmuş."


def test_different_talks_that_begin_alike_stay_apart():
    history = History()
    history.add("1", "I need help!", "Yardım lazım!")
    history.add("2", "I need a drink.", "Bir içki lazım.")
    assert len(history.all()) == 2


def test_history_keeps_only_the_newest():
    history = History(3)
    words = ["apple", "bridge", "candle", "dragon", "engine", "forest", "garden"]
    for word in words:
        history.add(word, f"Look at the {word * 2}.", word)
    assert [t.turkish for t in history.all()] == words[-3:]


def test_empty_history():
    assert History().last() is None and History().all() == []


def test_notebook_survives_a_restart(tmp_path):
    book = Notebook(tmp_path / "defter.json")
    assert book.add("Nice try.", "İyi denemeydi.", "Star Wars Jedi: Survivor")
    again = Notebook(tmp_path / "defter.json").all()
    assert [(n.english, n.turkish, n.game) for n in again] == [
        ("Nice try.", "İyi denemeydi.", "Star Wars Jedi: Survivor")]


def test_the_same_sentence_is_saved_once(tmp_path):
    book = Notebook(tmp_path / "defter.json")
    book.add("Nice try.", "İyi denemeydi.", "x")
    assert not book.add("Nice try!", "İyi denemeydi.", "x") and len(book.all()) == 1


def test_sentence_can_be_removed(tmp_path):
    book = Notebook(tmp_path / "defter.json")
    book.add("One.", "Bir.", "x")
    book.add("Two.", "İki.", "x")
    book.remove(book.all()[0])
    assert [n.english for n in Notebook(tmp_path / "defter.json").all()] == ["Two."]


def test_damaged_notebook_is_kept_aside(tmp_path):
    path = tmp_path / "defter.json"
    path.write_text("{bozuk", encoding="utf-8")
    book = Notebook(path)
    assert book.all() == [] and book.add("One.", "Bir.", "x")
    assert (tmp_path / "defter.bozuk.json").read_text(encoding="utf-8") == "{bozuk"


def test_odd_notebook_entries_are_skipped(tmp_path):
    path = tmp_path / "defter.json"
    path.write_text('[{"english": "One.", "turkish": "Bir."}, 5, {"x": 1}]', encoding="utf-8")
    assert [n.english for n in Notebook(path).all()] == ["One."]
