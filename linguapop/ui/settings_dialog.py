"""LinguaPop Ayarlar penceresi: kısayol, tema, telaffuz, başlangıç ve isteğe bağlı Gemini AI."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from ..config import HOTKEY_PRESETS, AppConfig, normalize_hotkey
from .icons import create_app_icon
from .theme import build_dialog_stylesheet


class SettingsDialog(QDialog):
    """Kullanıcı tercihlerini düzenleyen ayarlar penceresi."""

    config_saved = Signal(object)  # AppConfig
    clear_cache_requested = Signal()
    check_updates_requested = Signal()

    def __init__(self, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        self._config = config
        self.setWindowTitle("LinguaPop — Ayarlar")
        self.setWindowIcon(create_app_icon())
        self.setMinimumWidth(460)
        self._build_ui()
        self.setStyleSheet(build_dialog_stylesheet(config.theme))

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        # --- KISAYOL VE GENEL ---
        gen_box = QGroupBox("Kısayol ve Genel")
        gen_form = QFormLayout(gen_box)
        gen_form.setSpacing(10)

        self._hotkey_combo = QComboBox()
        self._hotkey_combo.setEditable(True)
        for preset in HOTKEY_PRESETS:
            self._hotkey_combo.addItem(preset)
        self._hotkey_combo.setCurrentText(self._config.hotkey)
        gen_form.addRow("Genel Kısayol:", self._hotkey_combo)

        hk_hint = QLabel("Örnek: Ctrl+Shift+D, Alt+Q, Ctrl+Alt+T veya F2")
        hk_hint.setObjectName("HintLabel")
        gen_form.addRow("", hk_hint)

        self._theme_combo = QComboBox()
        self._theme_combo.addItem("Koyu Tema (Dark)", "dark")
        self._theme_combo.addItem("Açık Tema (Light)", "light")
        idx = 1 if self._config.theme == "light" else 0
        self._theme_combo.setCurrentIndex(idx)
        gen_form.addRow("Görünüm Teması:", self._theme_combo)

        self._restore_clip_chk = QCheckBox("Arama sonrası eski pano içeriğini geri yükle")
        self._restore_clip_chk.setChecked(self._config.restore_clipboard)
        gen_form.addRow("", self._restore_clip_chk)

        self._startup_chk = QCheckBox("Windows açıldığında otomatik başlat")
        self._startup_chk.setChecked(self._config.start_with_windows)
        gen_form.addRow("", self._startup_chk)

        self._updates_chk = QCheckBox("Açılışta GitHub'dan yeni sürümleri otomatik kontrol et")
        self._updates_chk.setChecked(self._config.auto_check_updates)
        gen_form.addRow("", self._updates_chk)

        root.addWidget(gen_box)

        # --- TELAFFUZ ---
        audio_box = QGroupBox("Telaffuz (Sesli Okuma)")
        audio_form = QFormLayout(audio_box)
        audio_form.setSpacing(10)

        self._accent_combo = QComboBox()
        self._accent_combo.addItem("Amerikan İngilizcesi (US)", "us")
        self._accent_combo.addItem("İngiliz İngilizcesi (UK)", "uk")
        self._accent_combo.setCurrentIndex(1 if self._config.preferred_accent == "uk" else 0)
        audio_form.addRow("Varsayılan Aksan:", self._accent_combo)

        self._autoplay_chk = QCheckBox("Pop-up açıldığında telaffuzu otomatik çal")
        self._autoplay_chk.setChecked(self._config.auto_play_audio)
        audio_form.addRow("", self._autoplay_chk)

        root.addWidget(audio_box)

        # --- İSTEĞE BAĞLI AI BAĞLAM ANALİZİ ---
        ai_box = QGroupBox("İsteğe Bağlı: Ekstra AI Bağlam Analizi (Ücretsiz Gemini)")
        ai_layout = QVBoxLayout(ai_box)
        ai_layout.setSpacing(8)

        ai_hint = QLabel(
            "LinguaPop hiçbir API anahtarı olmadan tamamen ücretsiz çalışır (çeviri, bağlam ve "
            "örnek cümleler dahil). İsterseniz Google AI Studio'dan ücretsiz Gemini anahtarı "
            "ekleyerek deyim ve ton analizi butonunu da açabilirsiniz."
        )
        ai_hint.setWordWrap(True)
        ai_hint.setObjectName("HintLabel")
        ai_layout.addWidget(ai_hint)

        ai_form = QFormLayout()
        self._gemini_input = QLineEdit(self._config.gemini_api_key)
        self._gemini_input.setEchoMode(QLineEdit.EchoMode.Password)
        self._gemini_input.setPlaceholderText("İsteğe bağlı (boş bırakılabilir)")
        ai_form.addRow("Gemini API Anahtarı:", self._gemini_input)

        self._auto_ai_chk = QCheckBox("Deyim / çok kelimeli ifadelerde AI analizini otomatik getir")
        self._auto_ai_chk.setChecked(self._config.auto_ai_for_phrases)
        ai_form.addRow("", self._auto_ai_chk)
        ai_layout.addLayout(ai_form)

        root.addWidget(ai_box)

        # --- ALT BUTONLAR ---
        bottom = QHBoxLayout()
        clear_btn = QPushButton("Önbelleği Temizle")
        clear_btn.clicked.connect(self._on_clear_cache)
        bottom.addWidget(clear_btn)

        upd_btn = QPushButton("Güncellemeleri Kontrol Et")
        upd_btn.clicked.connect(self.check_updates_requested.emit)
        bottom.addWidget(upd_btn)

        bottom.addStretch(1)

        cancel_btn = QPushButton("İptal")
        cancel_btn.clicked.connect(self.reject)
        bottom.addWidget(cancel_btn)

        save_btn = QPushButton("Kaydet")
        save_btn.setObjectName("PrimaryBtn")
        save_btn.clicked.connect(self._on_save)
        bottom.addWidget(save_btn)

        root.addLayout(bottom)

    def _on_clear_cache(self) -> None:
        self.clear_cache_requested.emit()
        QMessageBox.information(self, "Önbellek Temizlendi", "Yerel çeviri önbelleği sıfırlandı.")

    def _on_save(self) -> None:
        raw_hotkey = self._hotkey_combo.currentText().strip()
        try:
            normalized = normalize_hotkey(raw_hotkey)
        except ValueError as exc:
            QMessageBox.warning(self, "Geçersiz Kısayol", str(exc))
            return

        updated = AppConfig(
            hotkey=normalized,
            theme=self._theme_combo.currentData(),
            source_lang=self._config.source_lang,
            target_lang=self._config.target_lang,
            auto_play_audio=self._autoplay_chk.isChecked(),
            preferred_accent=self._accent_combo.currentData(),
            restore_clipboard=self._restore_clip_chk.isChecked(),
            start_with_windows=self._startup_chk.isChecked(),
            popup_width=self._config.popup_width,
            popup_max_height=self._config.popup_max_height,
            gemini_api_key=self._gemini_input.text().strip(),
            gemini_model=self._config.gemini_model,
            auto_ai_for_phrases=self._auto_ai_chk.isChecked(),
            auto_check_updates=self._updates_chk.isChecked(),
            cache_ttl_days=self._config.cache_ttl_days,
        )
        self.config_saved.emit(updated)
        self.accept()
