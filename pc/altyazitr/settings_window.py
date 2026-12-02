"""Settings window: every change is applied at once and saved shortly after."""
from PySide6.QtCore import QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QFontComboBox, QFormLayout,
                               QHBoxLayout, QInputDialog, QLabel, QListWidget, QMessageBox,
                               QPlainTextEdit, QPushButton, QSlider, QSpinBox, QStackedWidget,
                               QVBoxLayout, QWidget, QLineEdit)

from .overlay import PAD_X, PAD_Y, draw_box, fit_text, make_colors
from .settings import PRESET_REGIONS, Settings

PREVIEW_TEXT = "Gandalf: Tanrı aşkına! Thorin, ona haritayı göster!"
PREVIEW_SAMPLE = (40, 34, 28)
CUSTOM = "custom"


class Preview(QWidget):
    """Shows the current look without a game."""

    def __init__(self, settings: Settings):
        super().__init__()
        self._settings = settings
        self.setFixedHeight(150)

    def paintEvent(self, event):
        painter = QPainter(self)
        sky = QLinearGradient(0, 0, self.width(), self.height())
        sky.setColorAt(0, QColor(70, 96, 72))
        sky.setColorAt(1, QColor(150, 120, 84))
        painter.fillRect(self.rect(), sky)
        profile = self._settings.profile
        font, lines = fit_text(PREVIEW_TEXT, profile, profile["font_size"] * 0.7,
                               self.width() - 4 * PAD_X)
        metrics = QFontMetrics(font)
        width = max(metrics.horizontalAdvance(x) for x in lines) + 2 * PAD_X
        height = metrics.lineSpacing() * len(lines) + 2 * PAD_Y
        box = QRect((self.width() - width) // 2, (self.height() - height) // 2, width, height)
        draw_box(painter, box, lines, font, make_colors(profile, PREVIEW_SAMPLE), profile)


class SettingsWindow(QWidget):
    look_changed = Signal()
    pack_changed = Signal()
    pack_file_requested = Signal()
    engine_changed = Signal()     # engine, names, tone, key or profile changed
    area_requested = Signal()
    move_requested = Signal()
    sample_requested = Signal()

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self._loading = False
        self.setWindowTitle("Altyazı TR: Ayarlar")
        self.resize(820, 560)
        self._save_timer = QTimer(self, singleShot=True, interval=400)
        self._save_timer.timeout.connect(self.settings.save)
        self._engine_timer = QTimer(self, singleShot=True, interval=900)
        self._engine_timer.timeout.connect(self.engine_changed)
        self.preview = Preview(settings)
        self._menu, self._pages = QListWidget(), QStackedWidget()
        self._menu.setFixedWidth(160)
        for title, page in (("Genel", self._general_page()), ("Görünüm", self._look_page()),
                            ("Alan ve Konum", self._area_page()),
                            ("Çeviri", self._translation_page()),
                            ("Oyun paketi", self._pack_page()),
                            ("Profiller", self._profiles_page())):
            self._menu.addItem(title)
            self._pages.addWidget(page)
        self._menu.currentRowChanged.connect(self._pages.setCurrentIndex)
        self._menu.setCurrentRow(0)
        right = QVBoxLayout()
        right.addWidget(self._pages, 1)
        right.addWidget(QLabel("Önizleme"))
        right.addWidget(self.preview)
        layout = QHBoxLayout(self)
        layout.addWidget(self._menu)
        layout.addLayout(right, 1)
        self.reload()

    # pages -----------------------------------------------------------------
    def _general_page(self) -> QWidget:
        page, form = QWidget(), QFormLayout()
        self.profile_box = QComboBox()
        self.profile_box.currentTextChanged.connect(self._select_profile)
        self.mode = QComboBox()
        self.mode.addItem("Tam ekran (bütün yazılar çevrilir)", "full")
        self.mode.addItem("Üstte (iki dil birden görünür)", "above")
        self.mode.addItem("Üstüne kapat (sadece Türkçe)", "cover")
        self.mode.currentIndexChanged.connect(
            lambda: self._set("mode", self.mode.currentData()))
        self.sample = QPushButton("Örnek altyazı göster")
        self.sample.clicked.connect(self.sample_requested)
        form.addRow("Oyun profili", self.profile_box)
        form.addRow("Görüntü modu", self.mode)
        form.addRow("", self.sample)
        page.setLayout(form)
        return page

    def _look_page(self) -> QWidget:
        page, form = QWidget(), QFormLayout()
        self.style_box = QComboBox()
        self.style_box.addItem("Yumuşak (İngilizce bulanıkla silinir)", "soft")
        self.style_box.addItem("Dolu kutu", "box")
        self.style_box.currentIndexChanged.connect(
            lambda: self._set("style", self.style_box.currentData()))
        form.addRow("Tam ekran stili", self.style_box)
        self.name_color = QComboBox()
        for label, value in (("Altın sarısı", "#ffd166"), ("Açık mavi", "#7fd1ff"),
                             ("Açık yeşil", "#9be36b"), ("Pembe", "#ff9ecb"),
                             ("Yazıyla aynı", "text"), ("Özel renk...", CUSTOM)):
            self.name_color.addItem(label, value)
        self.name_color.currentIndexChanged.connect(
            lambda: self._set_color("name_color", self.name_color))
        form.addRow("Konuşanın adı", self.name_color)
        self.background = QComboBox()
        for label, value in (("Otomatik (oyundan al)", "auto"), ("Siyah", "siyah"),
                             ("Koyu gri", "koyu gri"), ("Lacivert", "lacivert"),
                             ("Özel renk...", CUSTOM)):
            self.background.addItem(label, value)
        self.background.currentIndexChanged.connect(
            lambda: self._set_color("background", self.background))
        self.opacity = QSlider(Qt.Horizontal, minimum=0, maximum=100)
        self.opacity_label = QLabel()
        self.opacity.valueChanged.connect(lambda v: self._set("opacity", v / 100))
        opacity_row = QHBoxLayout()
        opacity_row.addWidget(self.opacity)
        opacity_row.addWidget(self.opacity_label)
        self.font_family = QFontComboBox()
        self.font_family.currentFontChanged.connect(
            lambda font: self._set("font_family", font.family()))
        self.font_size = QSpinBox(minimum=14, maximum=80, suffix=" px")
        self.font_size.valueChanged.connect(lambda v: self._set("font_size", v))
        self.text_color = QComboBox()
        for label, value in (("Otomatik (en okunaklı)", "auto"), ("Beyaz", "#ffffff"),
                             ("Sarı", "#ffe566"), ("Özel renk...", CUSTOM)):
            self.text_color.addItem(label, value)
        self.text_color.currentIndexChanged.connect(
            lambda: self._set_color("text_color", self.text_color))
        self.auto_fit, self.bold = QCheckBox("Kutuya sığdır"), QCheckBox("Kalın")
        self.outline, self.shadow = QCheckBox("Kontur"), QCheckBox("Gölge")
        checks = QHBoxLayout()
        for name, box in (("auto_fit", self.auto_fit), ("bold", self.bold),
                          ("outline", self.outline), ("shadow", self.shadow)):
            box.toggled.connect(lambda on, key=name: self._set(key, on))
            checks.addWidget(box)
        self.cover_note = QLabel("Üstüne kapat ve Tam ekran modlarında kutu dolu çizilir; "
                                 "yoksa alttaki İngilizce görünürdü.")
        self.cover_note.setWordWrap(True)
        form.addRow("Arka plan rengi", self.background)
        form.addRow("Arka plan doluluğu", opacity_row)
        form.addRow("", self.cover_note)
        form.addRow("Yazı tipi", self.font_family)
        form.addRow("Yazı boyutu", self.font_size)
        form.addRow("Yazı rengi", self.text_color)
        form.addRow("", checks)
        page.setLayout(form)
        return page

    def _area_page(self) -> QWidget:
        page, form = QWidget(), QFormLayout()
        self.preset, self.use_preset = QComboBox(), QPushButton("Kullan")
        self.preset.addItems(PRESET_REGIONS)
        self.use_preset.clicked.connect(
            lambda: self.set_region(PRESET_REGIONS[self.preset.currentText()]))
        row = QHBoxLayout()
        row.addWidget(self.preset, 1)
        row.addWidget(self.use_preset)
        self.draw_area = QPushButton("Alanı fareyle çiz")
        self.draw_area.clicked.connect(self.area_requested)
        self.region_label = QLabel()
        self.gap = QSpinBox(minimum=0, maximum=120, suffix=" px")
        self.gap.valueChanged.connect(lambda v: self._set("gap", v))
        self.edit_position = QPushButton("Konumu düzenle (sürükle, Enter)")
        self.edit_position.clicked.connect(self.move_requested)
        self.reset_offset = QPushButton("Konumu otomatiğe döndür")
        self.reset_offset.clicked.connect(lambda: self._set("offset", [0.0, 0.0]))
        form.addRow("Hazır alanlar", row)
        form.addRow("", self.draw_area)
        form.addRow("Seçili alan", self.region_label)
        form.addRow("Üstte modunda boşluk", self.gap)
        form.addRow("", self.edit_position)
        form.addRow("", self.reset_offset)
        page.setLayout(form)
        return page

    def _translation_page(self) -> QWidget:
        page, form = QWidget(), QFormLayout()
        self.engine = QComboBox()
        self.engine.addItem("Gemini (doğal), hakkı bitince bu bilgisayar (Qwen)", "gemini")
        self.engine.addItem("Yalnız bu bilgisayar (Qwen, sınırsız)", "local")
        self.engine.addItem("Sadece çevrimdışı (Argos)", "offline")
        self.engine.currentIndexChanged.connect(self._set_engine)
        self.pictures = QCheckBox("Yazıları Gemini resimden okusun")
        self.pictures.toggled.connect(self._set_pictures)
        note = QLabel("Süslü yazılar daha doğru okunur. Yalnız yazının küçük resmi Google'a "
                      "gider; ücretsiz Gemini'de Google gönderileni ürünlerini geliştirmek "
                      "için kullanabilir. Kapalıyken Google'a yalnız okunan metin gider.")
        note.setWordWrap(True)
        self.key_state, self.key_button = QLabel(), QPushButton("Gemini anahtarını gir...")
        self.key_button.clicked.connect(self.ask_key)
        self.tone = QComboBox()
        self.tone.addItems(["doğal ve samimi", "resmi"])
        self.tone.currentTextChanged.connect(lambda v: self._set("tone", v, engine=True))
        self.names = QPlainTextEdit(placeholderText="Her satıra bir ad: Gandalf")
        self.names.textChanged.connect(self._set_names)
        form.addRow("Çeviri motoru", self.engine)
        form.addRow("Okuma", self.pictures)
        form.addRow("", note)
        form.addRow("Anahtar", self.key_state)
        form.addRow("", self.key_button)
        form.addRow("Konuşma tonu", self.tone)
        form.addRow("Çevrilmeyecek adlar", self.names)
        page.setLayout(form)
        return page

    def _pack_page(self) -> QWidget:
        page, column = QWidget(), QVBoxLayout()
        note = QLabel("Oyun paketi, oyunun adlarını, terimlerini ve bilinen yazılarını önceden "
                      "hazır tutar. Paketteki yazı Google'a sorulmadan anında çıkar. Oynadıkça "
                      "çevrilen yazılar da pakete eklenir.")
        note.setWordWrap(True)
        self.pack_box = QComboBox()
        self.pack_box.currentIndexChanged.connect(self._set_pack)
        self.pack_info = QLabel()
        self.pack_info.setWordWrap(True)
        self.pack_file = QPushButton("Dosyadan yazı ekle (txt, srt, csv, json)...")
        self.pack_file.clicked.connect(self.pack_file_requested)
        self.pack_state = QLabel()
        self.pack_state.setWordWrap(True)
        self._packs: dict[str, str] = {}
        for widget in (note, QLabel("Oynadığın oyun"), self.pack_box, self.pack_info,
                       self.pack_file, self.pack_state):
            column.addWidget(widget)
        column.addStretch(1)
        page.setLayout(column)
        return page

    def show_packs(self, packs: dict[str, str]) -> None:
        """Game names with a short description of what their pack holds."""
        self._loading, self._packs = True, packs
        self.pack_box.clear()
        self.pack_box.addItem("Paket kullanma", "")
        for game in packs:
            self.pack_box.addItem(game, game)
        self.pack_box.setCurrentIndex(max(0, self.pack_box.findData(self.settings.data["pack"])))
        self._loading = False
        self._show_pack()

    def _show_pack(self) -> None:
        game = self.pack_box.currentData() or ""
        self.pack_info.setText(self._packs.get(game, ""))
        self.pack_file.setEnabled(bool(game))

    def _set_pack(self) -> None:
        if not self._loading:
            self.settings.data["pack"] = self.pack_box.currentData() or ""
            self._save_timer.start()
            self._show_pack()
            self.pack_changed.emit()

    def show_pack_progress(self, done: int, total: int) -> None:
        self.pack_state.setText(f"Hazırlanıyor: {done} / {total} yazı. Oynamaya devam edebilirsin.")

    def show_pack_end(self, new: int, message: str) -> None:
        text = f"{new} yeni yazı eklendi."
        self.pack_state.setText(f"{text} {message}." if message else text)

    def _profiles_page(self) -> QWidget:
        page, column = QWidget(), QVBoxLayout()
        column.addWidget(QLabel("Her oyunun alanı, modu ve görünümü ayrı saklanır."))
        self.profile_list = QListWidget()
        self.profile_list.currentTextChanged.connect(self._select_profile)
        column.addWidget(self.profile_list)
        add, remove = QPushButton("Yeni oyun ekle..."), QPushButton("Seçili profili sil")
        add.clicked.connect(self._add_profile)
        remove.clicked.connect(self._remove_profile)
        row = QHBoxLayout()
        row.addWidget(add)
        row.addWidget(remove)
        column.addLayout(row)
        page.setLayout(column)
        return page

    # loading and saving ------------------------------------------------------
    def reload_profiles(self) -> None:
        self._loading = True
        names, active = self.settings.profile_names, self.settings.profile["game"]
        for widget in (self.profile_box, self.profile_list):
            widget.clear()
            widget.addItems(names)
        self.profile_box.setCurrentText(active)
        self.profile_list.setCurrentRow(names.index(active))
        self._loading = False
        self.reload()

    def reload(self) -> None:
        if self.profile_box.count() != len(self.settings.profile_names):
            self.reload_profiles()
            return
        self._loading = True
        profile = self.settings.profile
        self.profile_box.setCurrentText(profile["game"])
        self.profile_list.setCurrentRow(self.settings.profile_names.index(profile["game"]))
        self.mode.setCurrentIndex(self.mode.findData(profile["mode"]))
        self.style_box.setCurrentIndex(self.style_box.findData(profile["style"]))
        self._show_color(self.name_color, profile["name_color"])
        self._show_color(self.background, profile["background"])
        self._show_color(self.text_color, profile["text_color"])
        self.opacity.setValue(round(profile["opacity"] * 100))
        self.font_family.setCurrentFont(QFont(profile["font_family"]))
        self.font_size.setValue(profile["font_size"])
        for name in ("auto_fit", "bold", "outline", "shadow"):
            getattr(self, name).setChecked(profile[name])
        self.gap.setValue(profile["gap"])
        self.engine.setCurrentIndex(self.engine.findData(self.settings.data["engine"]))
        self.pictures.setChecked(self.settings.data["read_pictures"])
        self.pictures.setEnabled(self.settings.data["engine"] != "offline")
        self.tone.setCurrentText(profile["tone"])
        self.names.setPlainText("\n".join(profile["names"]))
        self.key_state.setText("Kayıtlı" if self.settings.gemini_key else "Girilmedi")
        self._loading = False
        self._refresh()

    def _refresh(self) -> None:
        profile = self.settings.profile
        cover = profile["mode"] in ("cover", "full")
        self.opacity.setEnabled(not cover)
        self.cover_note.setVisible(cover)
        self.opacity_label.setText(f"%{round(profile['opacity'] * 100)}")
        left, top, right, bottom = (round(v * 100) for v in profile["region"])
        self.region_label.setText(f"Soldan %{left}-{right}, yukarıdan %{top}-{bottom}")
        self.preview.update()

    def save_now(self) -> None:
        self._save_timer.stop()
        self.settings.save()

    def _set(self, key: str, value, engine: bool = False) -> None:
        if self._loading:
            return
        self.settings.profile[key] = value
        self._changed(engine)

    def _changed(self, engine: bool = False) -> None:
        self._refresh()
        self._save_timer.start()
        self.look_changed.emit()
        if engine:
            self._engine_timer.start()

    def set_region(self, region: list[float]) -> None:
        self._set("region", list(region))

    def set_offset(self, x: float, y: float) -> None:
        self._set("offset", [round(x, 4), round(y, 4)])

    @staticmethod
    def _show_color(box: QComboBox, value: str) -> None:
        index = box.findData(value)
        box.setCurrentIndex(index if index >= 0 else box.findData(CUSTOM))

    def _set_color(self, key: str, box: QComboBox) -> None:
        if self._loading:
            return
        value = box.currentData()
        if value == CUSTOM:
            color = QColorDialog.getColor(QColor(30, 30, 30), self, "Renk seç")
            if not color.isValid():
                self.reload()
                return
            value = color.name()
        self._set(key, value)

    def _set_engine(self) -> None:
        if not self._loading:
            self.settings.data["engine"] = self.engine.currentData()
            self.pictures.setEnabled(self.engine.currentData() != "offline")
            self._changed(engine=True)

    def _set_pictures(self, on: bool) -> None:
        if not self._loading:
            self.settings.data["read_pictures"] = on
            self._changed(engine=True)

    def _set_names(self) -> None:
        names = [x.strip() for x in self.names.toPlainText().splitlines() if x.strip()]
        self._set("names", names, engine=True)

    def ask_key(self) -> None:
        text, accepted = QInputDialog.getText(
            self if self.isVisible() else None, "Altyazı TR",
            "Gemini API anahtarını yapıştır.\nAnahtar sadece bu bilgisayarda saklanır.\n"
            "Boş bırakırsan çevrimdışı çeviri kullanılır.", QLineEdit.Password)
        if accepted and text.strip():
            self.settings.data["gemini_key"] = text.strip()
            self.save_now()
            self.reload()
            self.engine_changed.emit()

    def _select_profile(self, game: str) -> None:
        if self._loading or not game or game == self.settings.profile["game"]:
            return
        self.settings.select_profile(game)
        self.reload()
        self._changed(engine=True)

    def _add_profile(self) -> None:
        game, accepted = QInputDialog.getText(self, "Altyazı TR", "Oyunun adı:")
        if accepted and game.strip():
            self.settings.add_profile(game)
            self.reload_profiles()
            self._changed(engine=True)

    def _remove_profile(self) -> None:
        game = self.settings.profile["game"]
        answer = QMessageBox.question(self, "Altyazı TR", f'"{game}" profili silinsin mi?')
        if answer == QMessageBox.Yes:
            self.settings.remove_profile(game)
            self.reload_profiles()
            self._changed(engine=True)
