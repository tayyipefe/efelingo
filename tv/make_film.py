"""Makes the opening film of the TV app out of the one of the PC. Needs ffmpeg.

Run with the Python of the PC program:  ..\\pc\\.venv\\Scripts\\python.exe make_film.py
"""
import io
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "pc"))

import numpy as np                                                              # noqa: E402
from PySide6.QtCore import QPointF, QRectF                                      # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap                     # noqa: E402
from PySide6.QtWidgets import QApplication                                      # noqa: E402

app = QApplication([])
from altyazitr.intro_film import Film                                           # noqa: E402
from altyazitr.intro_script import LENGTH, soft                                 # noqa: E402
from altyazitr.intro_sound import RATE, make_sound, make_whoosh                 # noqa: E402

WIDE, TALL, FPS = 1920, 1080, 30
COMES = 1.15                               # seconds in which the notebook comes to the middle
DESK = QColor(56, 63, 74)                  # what is around the notebook in the app
HIGH = 0.8                                 # of the screen is the notebook in the end


def frame(film: Film, rest: QPixmap, at: float) -> QImage:
    image = QImage(WIDE, TALL, QImage.Format_RGB888)
    p = QPainter(image)
    if at < LENGTH:
        film.draw(p, WIDE, TALL, at)
    else:
        part = min(1.0, (at - LENGTH) / COMES)
        share, start = soft(part / 0.72), film.notebook_place(WIDE, TALL)
        size = start.size() * (1 + (HIGH * TALL / start.height() - 1) * share)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        p.drawPixmap(0, 0, rest)
        p.setOpacity(soft(part / 0.55))
        p.fillRect(0, 0, WIDE, TALL, DESK)
        rect = QRectF(QPointF(), size)
        rect.moveCenter(start.center() + (QPointF(WIDE / 2, TALL / 2) - start.center()) * share)
        p.setOpacity(1)
        film.notebook(p, rect)
        p.setOpacity(soft((part - 0.78) / 0.22))
        p.fillRect(0, 0, WIDE, TALL, DESK)
    p.end()
    return image


def samples(raw: bytes) -> np.ndarray:
    with wave.open(io.BytesIO(raw)) as sound:
        return np.frombuffer(sound.readframes(sound.getnframes()), np.int16).astype(float)


def main() -> None:
    film, whole = Film(), LENGTH + COMES + 0.1
    rest = QPixmap(WIDE, TALL)
    p = QPainter(rest)
    film.draw(p, WIDE, TALL, LENGTH, notebook=False)
    p.end()
    track = np.zeros(int(whole * RATE))
    for at, raw in ((0, make_sound()), (LENGTH, make_whoosh())):
        part, start = samples(raw), int(at * RATE)
        part = part[:len(track) - start]
        if at:
            part[-RATE // 5:] *= np.linspace(1, 0, RATE // 5)
        track[start:start + len(part)] += part
    out = HERE / "app/src/main/res/raw/acilis.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as folder:
        sound = Path(folder) / "film.wav"
        with wave.open(str(sound), "wb") as file:
            file.setnchannels(1)
            file.setsampwidth(2)
            file.setframerate(RATE)
            file.writeframes(np.clip(track, -32767, 32767).astype("<i2").tobytes())
        encoder = subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s",
             f"{WIDE}x{TALL}", "-r", str(FPS), "-i", "-", "-i", str(sound), "-c:v", "libx264",
             "-profile:v", "high", "-level", "4.0", "-preset", "slow", "-crf", "20", "-pix_fmt",
             "yuv420p", "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709",
             "-color_trc", "bt709", "-vf", "scale=out_color_matrix=bt709:out_range=tv",
             "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(out)],
            stdin=subprocess.PIPE)
        for n in range(int(whole * FPS)):
            image = frame(film, rest, n / FPS)
            row = np.frombuffer(image.constBits(), np.uint8).reshape(TALL, image.bytesPerLine())
            encoder.stdin.write(row[:, :WIDE * 3].tobytes())
        encoder.stdin.close()
        assert encoder.wait() == 0
    print(out, f"{out.stat().st_size / 1e6:.1f} MB")


main()
