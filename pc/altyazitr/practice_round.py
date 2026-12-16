# SPDX-License-Identifier: AGPL-3.0-only
"""Kısa pratik: a round of five exercises of Kelime sına (a card, a word heard, or one matching), then a stop that
offers the game or one more round. It only counts; the answers go to the lesson book and the progress as before.
The same round as on the Android phone and the iPhone."""

SIZE = 5


class Round:
    def __init__(self, size: int = SIZE):
        self.size = size
        self.finished = 0       # exercises finished in this round
        self.right = 0          # right answers in it (a matching counts each word matched at the first try)

    @property
    def over(self) -> bool:
        return self.finished >= self.size

    def finish(self) -> None:
        """An exercise was finished; ones after the round is over are not counted."""
        if not self.over:
            self.finished += 1

    def right_answer(self) -> None:
        if not self.over:
            self.right += 1

    def again(self) -> None:
        self.finished = self.right = 0

    def shown(self, waiting: bool) -> str:
        """"3 / 5": the exercise on the screen while it waits for its answer, the finished ones after."""
        return f"{min(self.finished + 1 if waiting else self.finished, self.size)} / {self.size}"

    def summary(self) -> str:
        return f"{self.size} / {self.size} tamam. Bu turda {self.right} doğru."


def practice_text(learned: int) -> str:
    """The words next to Kısa pratik: a round of Kelime sına, and the words learned so far when there are some."""
    return f"{SIZE} soru, kelime sına" + (f"; {learned} kelime öğrenildi" if learned > 0 else "")


TEACHER_ON = ("Kelime anlamlarını Gemini öğretmen buluyor; cümlelerin yazısı Google'a gider. Defter ve ayarlar'dan "
              "değişir.")
