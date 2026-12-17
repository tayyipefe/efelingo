"""The way to Efelingo on a television or a phone, inside the home network only.

The laptop sends what is shown now, may send the texts of a game, and may translate for it.
"""
import hmac
import ipaddress
import json
import secrets
import socket
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .log import get_logger
from .packs import GamePack

LINK_PORT = 8765             # the television listens here
KINDS = ("tv", "reader")     # a television, a phone that reads for it
FIND_PORT = 8766             # "who is there?"
HELP_PORT = 8767             # the laptop listens here
FIND_WORD = b"EFELINGO?"
CODE_HEADER = "X-Efelingo-Code"     # looked at before the texts of a whole game are taken in
MOST_TEXTS, LONGEST = 40, 2000
MOST_BYTES = 200_000
AGAIN = 60.0                 # seconds before a missing television is told again
# a line stands on the television only while its sender is there (TvLease.kt on the television):
LEASE = 1.0                  # seconds a line may stand without being said again (TvLease.kt)
RENEW = 0.25                 # seconds between two sayings of a shown line: two may be lost
log = get_logger()


class LinkError(Exception):
    """Says in Turkish why a television could not be reached."""


@dataclass(frozen=True)
class Screen:
    address: str
    port: int
    name: str
    kind: str


def new_token() -> str:
    return secrets.token_hex(16)


def _check_home(address: str) -> None:
    """The code and the texts never go out to the internet."""
    try:
        place = ipaddress.ip_address(address)
    except ValueError:
        raise LinkError("Televizyonun adresi yanlış yazılmış") from None
    if not (place.is_private or place.is_loopback or place.is_link_local):
        raise LinkError("Bu adres ev ağında değil")


def post(address: str, port: int, path: str, body: dict, timeout: float = 2.5) -> dict:
    _check_home(address)
    request = urllib.request.Request(
        f"http://{address}:{port}{path}", json.dumps(body, ensure_ascii=False).encode(),
        {"Content-Type": "application/json; charset=utf-8",
         CODE_HEADER: str(body.get("code", ""))}, method="POST")
    # a proxy would carry the question out of the house
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(request, timeout=timeout) as answer:
            return json.loads(answer.read(MOST_BYTES))
    except urllib.error.HTTPError as error:
        if error.code == 403:
            raise LinkError("Televizyonun kodu yanlış") from None
        if error.code == 429:
            raise LinkError("Çok yanlış kod yazıldı, televizyon biraz bekletiyor") from None
        raise LinkError(f"Televizyon isteği kabul etmedi ({error.code})") from None
    except (OSError, ValueError):
        raise LinkError("Televizyona ulaşılamadı") from None


def _broadcast_addresses() -> list[str]:
    """Every network card has its own; Windows sends the general one through one card only."""
    out = ["255.255.255.255"]
    try:
        for *_, (address, *_) in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            out.append(address.rsplit(".", 1)[0] + ".255")
    except OSError:
        pass
    return list(dict.fromkeys(out))


def find_screens(wait: float = 2.0, targets: list[str] | None = None) -> list[Screen]:
    found: dict[str, Screen] = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as box:
        box.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        box.settimeout(0.15)
        end, asked = time.monotonic() + wait, 0.0
        while time.monotonic() < end:
            if time.monotonic() - asked > 0.5:
                asked = time.monotonic()
                for target in targets or _broadcast_addresses():
                    try:
                        box.sendto(FIND_WORD, (target, FIND_PORT))
                    except OSError:
                        continue
            try:
                raw, (address, _) = box.recvfrom(2048)
                data = json.loads(raw)
                if data.get("app") == "Efelingo" and data.get("kind") in KINDS:
                    found[address] = Screen(address, int(data.get("port", LINK_PORT)),
                                            str(data.get("name", ""))[:40], data["kind"])
            except (OSError, ValueError, AttributeError, TypeError):
                continue
    return list(found.values())


def my_address(towards: str) -> str:
    """The address of this computer in the network of the television."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as box:
        try:
            box.connect((towards, 9))       # sends nothing
            return box.getsockname()[0]
        except OSError:
            return ""


class Link:
    """Sends the Turkish of the moment; an old one is never sent after a newer one."""

    def __init__(self, told=lambda message: None, renew: float = RENEW):
        self._told, self._told_at = told, -AGAIN
        self._target: tuple[str, int, str] | None = None
        self._next: dict | None = None
        self._renew, self._sid, self._seq = renew, new_token()[:12], 0
        self._ready, self._running = threading.Event(), True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    @property
    def on(self) -> bool:
        return self._target is not None

    def use(self, address: str, port: int, code: str) -> None:
        self._target = (address, port, code) if address else None
        self._told_at = -AGAIN

    def show(self, english: str, turkish: str, box, spot: tuple[str, float] | None = None) -> None:
        if self._target is None:
            return
        self._next = {"english": english, "turkish": turkish, "hide": not turkish,
                      **({"box": [round(v, 4) for v in box]} if box else {}),
                      **({"place": spot[0], "move": round(spot[1], 4)} if spot else {})}
        self._ready.set()

    def close(self) -> None:
        self._running = False
        self._ready.set()
        self._thread.join(3)

    def _run(self) -> None:
        sent: dict | None = None
        while True:
            # a shown line is said again, so that the television knows the laptop is still there
            fresh = self._ready.wait(self._renew if sent and not sent["hide"] else None)
            self._ready.clear()
            if not self._running:
                return
            body, target = (self._next, self._target) if fresh else ({**sent, "renew": True}, self._target)
            if body is None or target is None:
                continue
            sent = self._next if fresh else sent
            self._seq += 1
            stamp = {"sid": self._sid, "seq": self._seq, "lease": LEASE}
            try:
                answer = post(target[0], target[1], "/subtitle", {"code": target[2], **body, **stamp})
                if answer.get("solo"):
                    raise LinkError("Televizyonda görev \"Yalnız ekran\" olmalı")
                if answer.get("waiting") and not body["hide"]:
                    raise LinkError("Televizyonda BAŞLAT'a bas")
                self._told_at = -AGAIN
            except LinkError as error:
                if time.monotonic() - self._told_at > AGAIN:
                    self._told_at = time.monotonic()
                    log.warning("TV: %s", error)
                    self._told(str(error))


class HelpServer:
    """Answers the chosen television's questions; nobody else and nobody without the token."""

    def __init__(self, token: str, translate, port: int = HELP_PORT, host: str = "0.0.0.0",
                 allowed=None):
        class Handler(BaseHTTPRequestHandler):
            timeout = 10

            def do_POST(self):
                status, answer = self._answer()
                raw = json.dumps(answer, ensure_ascii=False).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _answer(self):
                try:
                    length = int(self.headers.get("Content-Length", 0))
                    if not 0 < length <= MOST_BYTES:
                        return 413, {}
                    body = json.loads(self.rfile.read(length))
                    given = str(body.get("code", ""))
                except (ValueError, AttributeError):
                    return 400, {}
                if allowed is not None and self.client_address[0] != allowed():
                    return 403, {}
                if not hmac.compare_digest(given.encode(), token.encode()):
                    return 403, {}
                texts = body.get("texts")
                if self.path != "/translate" or not isinstance(texts, list) or not (
                        0 < len(texts) <= MOST_TEXTS) or not all(
                        isinstance(t, str) and len(t) <= LONGEST for t in texts):
                    return 400, {}
                try:
                    return 200, {"texts": translate(texts)}
                except Exception:
                    log.exception("TV için çevrilemedi")
                    return 200, {"texts": [""] * len(texts)}

            def log_message(self, *args):
                pass

        self._server = ThreadingHTTPServer((host, port), Handler)
        self._server.daemon_threads = True
        self.port = self._server.server_port
        threading.Thread(target=self._server.serve_forever, daemon=True).start()

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()


def pack_for_tv(pack: GamePack) -> dict | None:
    """All texts of a game in the form the television keeps them."""
    if not pack.game or not (len(pack) or pack.patched):
        return None
    rows = (f"{number}\t{' '.join(text.split(chr(9)))}".replace("\r", "").replace("\n", "\\n")
            for number, text in pack.patch_texts.items())
    return {"game": pack.game, "names": pack.names, "terms": pack.terms, "lines": pack.pairs,
            "patch": "\n".join(rows)}
