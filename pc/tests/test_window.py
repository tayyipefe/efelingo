from altyazitr.window_finder import Rect, is_game_picture


def test_connect_screen_is_not_the_game():
    assert is_game_picture(Rect(514, 311, 1378, 743)) is False


def test_small_stream_window_is_the_game():
    assert is_game_picture(Rect(454, 15, 1414, 555)) is True
