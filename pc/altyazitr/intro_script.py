"""What the opening film shows and when."""
from dataclasses import dataclass

STUDIO, CREDIT, STAR, TITLE = 2.8, 0.75, 1.5, 3.2      # seconds

CREDITS = [  # what, who, a small line below
    ("YAPIMCI", "EFE", "bütçe: 0 TL"),
    ("YÖNETMEN", "EFE", ""),
    ("SENARYO", "EFE", "kopya çekmeden"),
    ("YAZILIM", "EFE", "Claude biraz yardım etti"),
    ("TASARIM", "EFE", ""),
    ("ÇEVİRİ", "EFE", "İngilizcesi: how are you"),
    ("MÜZİK", "EFE", "ağzıyla"),
    ("GÖRSEL EFEKT", "EFE", ""),
    ("TEST", "EFE", "test diye Jedi oynadı"),
    ("ÇAY SERVİSİ", "EFE", "iki şekerli"),
]


@dataclass(frozen=True)
class Scene:
    kind: str       # studio | credit | star | title
    start: float
    length: float
    role: str
    name: str
    joke: str


def _scenes() -> list[Scene]:
    plan = [("studio", STUDIO, "", "EFE PICTURES", "gururla sunar")]
    plan += [("credit", CREDIT, *credit) for credit in CREDITS]
    plan.append(("star", STAR, "VE BAŞROLDE", "EFE", "dublör kullanılmamıştır"))
    plan.append(("title", TITLE, "", "EFELINGO", "İngilizce bilmiyordu. Program yaptı."))
    scenes, at = [], 0.0
    for kind, length, role, name, joke in plan:
        scenes.append(Scene(kind, at, length, role, name, joke))
        at += length
    return scenes


SCENES = _scenes()
LENGTH = SCENES[-1].start + SCENES[-1].length


# where the middle of a credit line stands, in parts of the screen
PLACES = ((0.42, 0.42), (0.58, 0.58), (0.44, 0.60), (0.56, 0.40))


def credit_place(number: int, role_width: float, name_width: float, w: float, h: float,
                 ) -> tuple[float, float, float]:
    """Middle of the job, middle of the name beside it, and the height of the line."""
    gap = w * 0.02
    whole = role_width + gap + name_width
    x, y = PLACES[number % len(PLACES)]
    left = min(max(x * w - whole / 2, w * 0.03), w * 0.97 - whole)
    return left + role_width / 2, left + role_width + gap + name_width / 2, y * h


def scene_at(seconds: float) -> tuple[Scene, float]:
    """The scene and how much of it is over (0-1)."""
    scene = next((s for s in reversed(SCENES) if seconds >= s.start), SCENES[0])
    return scene, min(1.0, max(0.0, (seconds - scene.start) / scene.length))
