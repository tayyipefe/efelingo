"""What the TV page does: find the television, connect, send subtitles, help it translate."""
import socket
import threading
import time

from PySide6.QtCore import QObject, QTimer, Signal

from .log import get_logger
from .settings import Settings
from .tv_link import (LINK_PORT, HelpServer, Link, LinkError, find_screens, my_address, new_token,
                      post)

PACK_TIMEOUT = 30.0
REACH = 0.15             # how far the ruler moves the Turkish, as a share of the screen
SAMPLE = "CAL: Türkçe yazı burada duracak."
SAMPLE_BOX = (0.3, 0.84, 0.4, 0.05)      # where most games write
log = get_logger()


def tv_spot(profile: dict) -> tuple[str, float]:
    """Place of the Turkish on the television; a fixed one from 0 (top) to 1 (bottom)."""
    kind = profile["tv_place"]
    share = max(-100, min(100, profile["tv_moves"].get(kind, 0))) / 100
    return kind, (share + 1) / 2 if kind == "fixed" else share * REACH


class TvControl(QObject):
    told = Signal(str)       # state in Turkish for the page
    found = Signal(list)     # Screens

    def __init__(self, settings: Settings, translate, pack):
        super().__init__()
        self._settings, self._translate, self._pack = settings, translate, pack
        self._link = Link(self._tell)
        self._server: HelpServer | None = None
        self._now, self._box = ("", "", None), SAMPLE_BOX
        self.sample_ms = 5000
        self._sample_end = QTimer(self, singleShot=True)
        self._sample_end.timeout.connect(self._end_sample)
        self.asked_at: float | None = None     # when the television last asked for Turkish

    @property
    def _tv(self) -> dict:
        return self._settings.data["tv"]

    def apply(self) -> None:
        tv = self._tv
        on = tv["send"] and tv["address"] and tv["code"]
        self._link.use(tv["address"] if on else "", tv["port"], tv["code"])
        if tv["help"] and self._server is None:
            tv["token"] = tv["token"] or new_token()
            try:
                self._server = HelpServer(tv["token"], self._answer,
                                          allowed=lambda: self._tv["address"])
            except OSError:
                log.exception("TV yardımı başlatılamadı")
                self._tell("Çeviri yardımı başlatılamadı, kapı başka bir programda")
        elif not tv["help"] and self._server is not None:
            self._server.close()
            self._server = None

    def _answer(self, texts: list[str]) -> list[str]:
        self.asked_at = time.monotonic()
        return self._translate(texts)

    def show(self, english: str, turkish: str, box) -> None:
        if (english, turkish, box) != self._now:
            self._now = (english, turkish, box)
            self._box = box or self._box
            self._sample_end.stop()
            self._link.show(english, turkish, box, tv_spot(self._settings.profile))

    def sample(self) -> None:
        """The player moves the Turkish and looks at the television meanwhile."""
        if not self._link.on:
            self._tell("Önce televizyonu bağla ve \"Altyazıyı televizyona gönder\"i işaretle")
            return
        spot = tv_spot(self._settings.profile)
        if self._now[1]:
            self._link.show(*self._now, spot)
            return
        self._link.show("", SAMPLE, self._box, spot)
        self._sample_end.start(self.sample_ms)

    def _end_sample(self) -> None:
        self._link.show("", "", None)

    def choose(self, screen) -> None:
        self._tv.update(address=screen.address, port=screen.port, name=screen.name)
        self.apply()

    # these ask the network, so never on the thread of the window ----------------------
    def look_for(self) -> None:
        self._work(lambda: self.found.emit(find_screens()))

    def connect_now(self) -> None:
        self._work(self._connect)

    def send_pack(self) -> None:
        self._work(self._send_pack)

    def _work(self, job) -> None:
        def run():
            try:
                job()
            except LinkError as error:
                self._tell(str(error))
            except Exception:
                log.exception("TV")
                self._tell("Beklenmeyen bir sorun oldu")
        threading.Thread(target=run, daemon=True).start()

    def _tell(self, text: str) -> None:
        try:
            self.told.emit(text)
        except RuntimeError:     # the program was closed meanwhile
            pass

    def _place(self) -> tuple[str, int, str]:
        tv = self._tv
        if not tv["address"]:
            raise LinkError("Önce televizyonu ara ya da adresini yaz")
        if not tv["code"]:
            raise LinkError("Televizyonda yazan 4 rakamlı kodu yaz")
        return tv["address"], tv["port"] or LINK_PORT, tv["code"]

    def _connect(self) -> None:
        address, port, code = self._place()
        answer = post(address, port, "/note", {"code": code, "text": ""})
        name = answer.get("name") or address
        if self._tv["help"] and self._server is not None:
            answer = post(address, port, "/hello", {
                "code": code, "address": my_address(address), "port": self._server.port,
                "token": self._tv["token"], "name": socket.gethostname()})
            if answer.get("taken"):
                raise LinkError("Televizyonda başka laptop kayıtlı. Televizyonun Bağlantı "
                                "sayfasında onu sil, sonra yeniden bağlan")
        self._tell(f"{name} bağlandı")

    def _send_pack(self) -> None:
        address, port, code = self._place()
        pack = self._pack()
        if not pack:
            raise LinkError("Bu oyunun hazır yazısı yok. Önce Oyunlar sayfasından oyunu aç")
        self._tell("Gönderiliyor...")
        answer = post(address, port, "/pack", {"code": code, "pack": pack}, PACK_TIMEOUT)
        if not answer.get("ok"):
            raise LinkError("Televizyon oyun yazılarını almadı")
        self._tell(f"{pack['game']}: {answer.get('lines', 0)} yazı televizyonda")

    def close(self) -> None:
        self._link.close()
        if self._server is not None:
            self._server.close()
            self._server = None
