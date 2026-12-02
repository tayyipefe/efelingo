"""Phase P0, test 1: capture Remote Play, save the subtitle area, read it with OCR."""
import sys
import time
from pathlib import Path

import cv2

from altyazitr.capture import ScreenCapture, is_black
from altyazitr.log import get_logger
from altyazitr.ocr import isolate_light_text, read_lines
from altyazitr.window_finder import enable_dpi_awareness, find_game_window

OUT = Path(__file__).resolve().parent / "out"
REGION = (0.10, 0.70, 0.90, 0.97)  # left, top, right, bottom as picture ratios


def picture_area(frame, window):
    """Cut the picture (client) area out of a captured window frame."""
    ox = max(0, window.client.left - window.frame.left)
    oy = max(0, window.client.top - window.frame.top)
    return frame[oy:oy + window.client.height, ox:ox + window.client.width]


def main() -> int:
    seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    log = get_logger()
    enable_dpi_awareness()
    OUT.mkdir(exist_ok=True)
    window = find_game_window()
    if window is None:
        log.error("PS Remote Play penceresi bulunamadı.")
        return 1
    log.info("Pencere: %s  çerçeve=%s  görüntü=%s",
             hex(window.hwnd), window.frame, window.client)
    capture = ScreenCapture(hwnd=window.hwnd)
    try:
        first = capture.wait_frame()
        if first is None:
            log.error("Hiç kare gelmedi.")
            return 2
        log.info("Kare boyutu: %dx%d  siyah mı: %s  parlaklık: %.1f",
                 first.shape[1], first.shape[0], is_black(first), first.mean())
        cv2.imwrite(str(OUT / "full.png"), first)
        for i in range(max(1, seconds // 2)):
            picture = picture_area(capture.latest(), window)
            h, w = picture.shape[:2]
            l, t, r, b = REGION
            crop = picture[int(t * h):int(b * h), int(l * w):int(r * w)]
            cv2.imwrite(str(OUT / f"region_{i:02d}.png"), crop)
            start = time.perf_counter()
            clean = read_lines(isolate_light_text(crop))
            ms = (time.perf_counter() - start) * 1000
            raw = read_lines(crop)
            log.info("[%02d] parlaklık=%.1f OCR=%.0f ms  ayıklanmış: %s  ham: %s",
                     i, crop.mean(), ms,
                     " | ".join(x.text for x in clean) or "(yazı yok)",
                     " | ".join(x.text for x in raw) or "(yazı yok)")
            time.sleep(2)
        log.info("Toplam kare: %d", capture.count)
    finally:
        capture.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
