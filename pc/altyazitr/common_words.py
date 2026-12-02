"""Short texts that every game uses: translated at once, without asking anyone."""
import re

COMMON = {
    "accept": "Kabul et", "achievements": "Başarımlar", "audio": "Ses", "back": "Geri",
    "brightness": "Parlaklık", "buy": "Satın al", "cancel": "İptal", "chapter select": "Bölüm seç",
    "checkpoint reached": "Kayıt noktasına ulaşıldı", "close": "Kapat", "collectibles": "Toplanabilirler",
    "confirm": "Onayla", "continue": "Devam et", "continue game": "Oyuna devam et",
    "controls": "Kontroller", "craft": "Üret", "credits": "Emeği geçenler", "delete": "Sil",
    "difficulty": "Zorluk", "display": "Görüntü", "easy": "Kolay", "enter": "Gir", "equip": "Kuşan",
    "equipment": "Ekipman", "exit": "Çıkış", "exit game": "Oyundan çık", "extras": "Ekstralar",
    "fast travel": "Hızlı yolculuk", "game over": "Oyun bitti", "gameplay": "Oynanış",
    "graphics": "Grafik", "hard": "Zor", "help": "Yardım", "hint": "İpucu", "interact": "Etkileşim",
    "inventory": "Envanter", "items": "Eşyalar", "journal": "Günlük", "jump": "Zıpla",
    "language": "Dil", "level": "Seviye", "load": "Yükle", "load game": "Oyun yükle",
    "loading": "Yükleniyor", "main menu": "Ana menü", "map": "Harita", "medium": "Orta",
    "mission complete": "Görev tamamlandı", "mission failed": "Görev başarısız",
    "missions": "Görevler", "multiplayer": "Çok oyunculu", "music": "Müzik", "new game": "Yeni oyun",
    "next": "Sonraki", "no": "Hayır", "normal": "Normal", "objectives": "Hedefler", "off": "Kapalı",
    "ok": "Tamam", "on": "Açık", "open": "Aç", "options": "Seçenekler", "pause": "Duraklat",
    "paused": "Duraklatıldı", "play": "Oyna", "press any button": "Herhangi bir düğmeye bas",
    "press any key": "Herhangi bir tuşa bas", "press start": "Start düğmesine bas",
    "previous": "Önceki", "quests": "Görevler", "quit": "Çıkış", "quit game": "Oyundan çık",
    "reload": "Doldur", "reset": "Sıfırla", "restart": "Yeniden başlat",
    "restart checkpoint": "Kayıt noktasından başla", "resume": "Devam et",
    "resume game": "Oyuna devam et", "retry": "Yeniden dene", "return": "Geri dön", "run": "Koş",
    "save": "Kaydet", "save game": "Oyunu kaydet", "saving": "Kaydediliyor", "select": "Seç",
    "sell": "Sat", "settings": "Ayarlar", "shop": "Mağaza", "skills": "Yetenekler", "skip": "Geç",
    "sound": "Ses", "start": "Başla", "start game": "Oyunu başlat", "subtitles": "Altyazılar",
    "talk": "Konuş", "trophies": "Kupalar", "tutorial": "Eğitim", "upgrade": "Geliştir",
    "use": "Kullan", "video": "Görüntü", "volume": "Ses düzeyi", "weapons": "Silahlar",
    "yes": "Evet",
}


def turkish_upper(text: str) -> str:
    return text.replace("i", "İ").replace("ı", "I").upper()


def common_translation(text: str) -> str | None:
    """Turkish of a well-known game text in the same letter case, or None."""
    plain = re.sub(r"\s+", " ", text).strip(" .…:!")
    turkish = COMMON.get(plain.lower())
    if turkish is None:
        return None
    if plain.isupper() and len(plain) > 2:
        return turkish_upper(turkish)
    return turkish
