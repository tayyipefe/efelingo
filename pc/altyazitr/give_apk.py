"""Gives the Android file to a phone in the home network for a few minutes, and nothing else.

Started by tv/Telefona-Gonder.bat; the phone opens the address that is written there.
"""
import ipaddress
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .tv_link import my_address

PORT = 8768
OPEN_SECONDS = 15 * 60
PAGE_WORD = "Efelingo'yu indir"
FILE = Path(__file__).resolve().parents[2] / "tv" / "Efelingo-Telefon.apk"
PAGE = f"""<!doctype html><html lang="tr"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Efelingo</title>
<body style="margin:0;background:#39404a;font:20px/1.5 sans-serif;text-align:center">
<main style="background:#fcfcfb;color:#2c3350;margin:24px;padding:28px 20px;border-radius:16px">
<h1 style="margin:0 0 20px">Efelingo</h1>
<a href="/Efelingo.apk" style="display:block;background:#ffe36e;color:#1f3fa8;padding:18px;border-radius:12px;
font-weight:bold;text-decoration:none">{PAGE_WORD}</a>
<p>1. Düğmeye bas, dosya insin.<br>2. İnen dosyayı aç.<br>3. "Bu kaynağa izin ver" çıkarsa izin ver.<br>4. Yükle'ye bas.</p>
</main></body></html>""".encode()


def at_home(address: str) -> bool:
    try:
        return ipaddress.ip_address(address).is_private
    except ValueError:
        return False


class _Answer(BaseHTTPRequestHandler):
    timeout = 60        # a phone that fell asleep must not keep the door

    def do_GET(self):
        if not at_home(self.client_address[0]):
            self.send_error(403)
        elif self.path == "/":
            self._give(PAGE, "text/html; charset=utf-8")
        elif self.path == "/Efelingo.apk":
            self._give(self.server.file.read_bytes(), "application/vnd.android.package-archive",
                       'attachment; filename="Efelingo.apk"')
            self.server.told(self.client_address[0])
        else:
            self.send_error(404)

    def _give(self, data: bytes, kind: str, name: str = ""):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        if name:
            self.send_header("Content-Disposition", name)
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *_):
        pass


class ApkDoor(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, file: Path, address: str, port: int = PORT, told=lambda address: None):
        self.file, self.told = file, told
        super().__init__((address, port), _Answer)

    def handle_error(self, request, client_address):
        pass        # a phone that stopped in the middle asks again

    def open_for(self, seconds: float) -> None:
        stop = threading.Timer(seconds, self.shutdown)
        stop.daemon = True
        stop.start()
        try:
            self.serve_forever()
        finally:
            stop.cancel()
            self.server_close()


def main() -> int:
    if not FILE.exists():
        print("Efelingo-Telefon.apk bulunamadı.")
        return 1
    address = my_address("192.168.1.1")
    if not at_home(address) or address.startswith("127."):
        print("Bu bilgisayar ev ağına bağlı değil. Wi-Fi'ı aç, sonra yeniden dene.")
        return 1
    try:
        door = ApkDoor(FILE, address, told=lambda who: print("Dosya telefona gitti. İnen dosyayı açıp Yükle'ye bas."))
    except OSError:
        print("Bu pencere zaten açık olabilir. Öbürünü kapat, sonra yeniden dene.")
        return 1
    print("EFELINGO - telefona kurulum\n")
    print("Telefon bu bilgisayarla aynı Wi-Fi'da olsun.")
    print("Telefonun internet tarayıcısına (Chrome) bunu yaz:\n")
    print(f"      {address}:{PORT}\n")
    print("Sayfa yalnız bu kurulum dosyasını verir, 15 dakika sonra kendi kapanır.")
    print("Bitince bu pencereyi kapat.\n", flush=True)
    try:
        door.open_for(OPEN_SECONDS)
        print("Süre doldu, sayfa kapandı.")
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
