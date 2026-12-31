"""LinguaPop ana masaüstü uygulama kontrolcüsü (Sistem tepsisi, Global Hotkey, Arka Plan İşçileri)."""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Optional

from PySide6.QtCore import (
    QAbstractNativeEventFilter,
    QMimeData,
    QObject,
    QPoint,
    QRunnable,
    QThreadPool,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import QAction, QCursor, QDesktopServices, QGuiApplication
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon, QWidget

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

    HAS_QT_MULTIMEDIA = True
except Exception:
    HAS_QT_MULTIMEDIA = False

from .. import __app_name__, __version__
from ..config import AppConfig, load_config, save_config
from ..history_store import HistoryStore
from ..lookup_service import LookupResult, LookupService
from ..pronunciation import PronunciationService
from ..text_cleaner import clean_selected_text
from ..updater import UpdateInfo, UpdateService
from ..win32_bridge import (
    IS_WINDOWS,
    get_clipboard_sequence_number,
    is_wm_hotkey_message,
    register_global_hotkey,
    set_windows_startup,
    trigger_copy_from_active_window,
    unregister_global_hotkey,
)
from .icons import create_app_icon
from .popup_window import PopupWindow
from .settings_dialog import SettingsDialog
from .vocabulary_window import VocabularyWindow

SINGLE_INSTANCE_KEY = "LinguaPop_SingleInstance_v1"


class _WorkerSignals(QObject):
    lookup_done = Signal(int, object)  # (request_id, LookupResult)
    ai_done = Signal(int, object)  # (request_id, LookupResult)
    audio_ready = Signal(str, str)  # (local_path_or_empty, fallback_text)
    update_checked = Signal(object, bool)  # (UpdateInfo, manual_trigger)
    update_applied = Signal(bool, str)  # (success, error_or_message)


class _UpdateCheckWorker(QRunnable):
    def __init__(
        self,
        updater: UpdateService,
        manual: bool,
        signals: _WorkerSignals,
    ) -> None:
        super().__init__()
        self._updater = updater
        self._manual = manual
        self._signals = signals

    def run(self) -> None:
        is_frozen = bool(getattr(sys, "frozen", False))
        info = self._updater.check_for_updates(check_release_exe=is_frozen)
        self._signals.update_checked.emit(info, self._manual)


class _UpdateApplyWorker(QRunnable):
    def __init__(
        self,
        updater: UpdateService,
        info: UpdateInfo,
        signals: _WorkerSignals,
    ) -> None:
        super().__init__()
        self._updater = updater
        self._info = info
        self._signals = signals

    def run(self) -> None:
        try:
            is_frozen = bool(getattr(sys, "frozen", False))
            if is_frozen:
                if self._info.exe_asset_url:
                    self._updater.launch_windows_exe_updater(
                        self._info.exe_asset_url, Path(sys.executable)
                    )
                    self._signals.update_applied.emit(True, "")
                    return
                self._signals.update_applied.emit(False, "OPEN_REPO")
                return

            install_dir = Path(__file__).resolve().parent.parent.parent
            staged = self._updater.stage_source_update(self._info.download_url)
            launched = self._updater.launch_windows_source_updater(staged, install_dir)
            if not launched:
                self._signals.update_applied.emit(
                    False, "Otomatik güncelleme yalnızca Windows'ta desteklenir."
                )
                return
            self._signals.update_applied.emit(True, "")
        except Exception as exc:
            self._signals.update_applied.emit(False, str(exc))


class _LookupWorker(QRunnable):
    def __init__(
        self,
        request_id: int,
        query: str,
        service: LookupService,
        store: HistoryStore,
        config: AppConfig,
        signals: _WorkerSignals,
    ) -> None:
        super().__init__()
        self._req_id = request_id
        self._query = query
        self._service = service
        self._store = store
        self._config = config
        self._signals = signals

    def run(self) -> None:
        cleaned = clean_selected_text(self._query)
        if not cleaned.cleaned:
            self._signals.lookup_done.emit(
                self._req_id, LookupResult(query="", error="Çevrilecek metin bulunamadı.")
            )
            return

        cached = self._store.get_cached(
            cleaned.cleaned,
            source_lang=self._config.source_lang,
            target_lang=self._config.target_lang,
            ttl_days=self._config.cache_ttl_days,
        )
        if cached is not None:
            self._store.record_history(cached)
            self._signals.lookup_done.emit(self._req_id, cached)
            return

        include_ai = bool(
            self._config.gemini_api_key
            and self._config.auto_ai_for_phrases
            and cleaned.kind in ("phrase", "sentence")
        )
        result = self._service.lookup(
            cleaned.cleaned,
            source_lang=self._config.source_lang,
            target_lang=self._config.target_lang,
            gemini_api_key=self._config.gemini_api_key,
            gemini_model=self._config.gemini_model,
            include_ai=include_ai,
        )
        if not result.error:
            self._store.put_cached(result)
            self._store.record_history(result)

        self._signals.lookup_done.emit(self._req_id, result)


class _AiWorker(QRunnable):
    def __init__(
        self,
        request_id: int,
        result: LookupResult,
        service: LookupService,
        store: HistoryStore,
        config: AppConfig,
        signals: _WorkerSignals,
    ) -> None:
        super().__init__()
        self._req_id = request_id
        self._result = result
        self._service = service
        self._store = store
        self._config = config
        self._signals = signals

    def run(self) -> None:
        ai_text = self._service.fetch_gemini_context(
            query=self._result.query,
            kind=self._result.kind,
            target_lang=self._config.target_lang,
            api_key=self._config.gemini_api_key,
            model=self._config.gemini_model,
        )
        if ai_text:
            self._result.ai_context = ai_text
            if "Gemini AI" not in self._result.sources:
                self._result.sources.append("Gemini AI")
            self._store.put_cached(self._result)
            self._store.record_history(self._result)
        self._signals.ai_done.emit(self._req_id, self._result)


class _AudioWorker(QRunnable):
    def __init__(
        self,
        result: LookupResult,
        accent: str,
        pronunciation: PronunciationService,
        signals: _WorkerSignals,
    ) -> None:
        super().__init__()
        self._result = result
        self._accent = accent
        self._pronunciation = pronunciation
        self._signals = signals

    def run(self) -> None:
        path = self._pronunciation.get_audio_file(self._result, accent=self._accent)
        self._signals.audio_ready.emit(str(path) if path else "", self._result.query)


class _WinHotkeyEventFilter(QAbstractNativeEventFilter):
    """Windows WM_HOTKEY mesajlarını doğrudan Qt olay döngüsünde yakalar."""

    def __init__(self, on_triggered) -> None:
        super().__init__()
        self._on_triggered = on_triggered

    def nativeEventFilter(self, event_type, message):
        if IS_WINDOWS and bytes(event_type) == b"windows_generic_MSG":
            try:
                if is_wm_hotkey_message(int(message)):
                    self._on_triggered()
                    return True, 0
            except Exception:
                pass
        return False, 0


class LinguaPopController(QObject):
    """Tüm uygulama bileşenlerini birbirine bağlayan ana denetleyici."""

    def __init__(self, app: QApplication, silent_startup: bool = False) -> None:
        super().__init__()
        self._app = app
        self._silent_startup = silent_startup
        self._config = load_config()
        self._config.ensure_dirs()

        self._store = HistoryStore()
        self._service = LookupService()
        self._pronunciation = PronunciationService()
        self._updater = UpdateService()
        self._update_in_progress = False
        self._pending_update_info: Optional[UpdateInfo] = None
        self._pool = QThreadPool.globalInstance()
        self._signals = _WorkerSignals()
        self._signals.lookup_done.connect(self._on_lookup_done)
        self._signals.ai_done.connect(self._on_ai_done)
        self._signals.audio_ready.connect(self._on_audio_ready)
        self._signals.update_checked.connect(self._on_update_checked)
        self._signals.update_applied.connect(self._on_update_applied)

        self._request_counter = 0
        self._trigger_vk = 0
        self._capture_active = False
        self._capture_anchor = QPoint()
        self._capture_seq_before = 0
        self._capture_prev_mime: Optional[dict[str, bytes]] = None
        self._capture_started_at = 0.0
        self._capture_retried = False
        self._capture_timer = QTimer(self)
        self._capture_timer.setInterval(18)
        self._capture_timer.timeout.connect(self._poll_clipboard_capture)

        # Ses oynatıcı (Windows Media Foundation tabanlı QtMultimedia)
        self._player = None
        self._audio_output = None
        self._last_spoken_text = ""
        if HAS_QT_MULTIMEDIA:
            self._player = QMediaPlayer(self)
            self._audio_output = QAudioOutput(self)
            self._audio_output.setVolume(0.95)
            self._player.setAudioOutput(self._audio_output)
            self._player.playbackStateChanged.connect(self._on_playback_state_changed)
            self._player.errorOccurred.connect(self._on_media_error)

        # Ana pop-up penceresi
        self._popup = PopupWindow(
            theme=self._config.theme,
            width=self._config.popup_width,
            max_height=self._config.popup_max_height,
        )
        self._popup.set_preferred_accent(self._config.preferred_accent)
        self._popup.set_has_gemini_key(bool(self._config.gemini_api_key))
        self._popup.lookup_requested.connect(self._lookup_from_ui)
        self._popup.audio_requested.connect(self._play_audio)
        self._popup.bookmark_toggled.connect(self._toggle_bookmark)
        self._popup.ai_explain_requested.connect(self._request_ai_context)
        self._popup.open_vocab_requested.connect(self.open_vocabulary)
        self._popup.open_settings_requested.connect(self.open_settings)

        self._vocab_win: Optional[VocabularyWindow] = None

        # Sistem tepsisi ikonu ve menüsü
        self._setup_tray()

        # Windows Global Hotkey kaydı (gizli yerel HWND ile daha kararlı çalışır)
        self._hotkey_host = QWidget()
        self._hotkey_hwnd = int(self._hotkey_host.winId()) if IS_WINDOWS else 0
        self._hotkey_filter = _WinHotkeyEventFilter(self._on_hotkey_pressed)
        self._app.installNativeEventFilter(self._hotkey_filter)
        self._apply_hotkey(self._config.hotkey, notify_on_error=True)

        # Tek örnek (Single-Instance) sunucusu
        self._setup_single_instance_server()

        # Manuel açılışta hoş geldiniz kartını göster; Windows başlangıcında (--background) sessizce tepside başla
        if not self._silent_startup:
            QTimer.singleShot(180, self._show_startup_welcome)

        # Arka planda sessiz GitHub güncelleme kontrolü
        if self._config.auto_check_updates:
            QTimer.singleShot(4500, lambda: self.check_for_updates(manual=False))

    def _setup_tray(self) -> None:
        self._tray = QSystemTrayIcon(create_app_icon(), self._app)
        self._tray.setToolTip(f"{__app_name__} v{__version__} — Kısayol: {self._config.hotkey}")

        # Referansı self üzerinde sakla (PySide6'da GC'nin menüyü silmesini önler)
        self._tray_menu = QMenu()
        act_search = QAction("Hızlı Sözlük Ara", self._tray_menu)
        act_search.triggered.connect(self.open_quick_search)
        self._tray_menu.addAction(act_search)

        act_vocab = QAction("Kelime Defteri ve Geçmiş", self._tray_menu)
        act_vocab.triggered.connect(self.open_vocabulary)
        self._tray_menu.addAction(act_vocab)

        act_settings = QAction("Ayarlar", self._tray_menu)
        act_settings.triggered.connect(self.open_settings)
        self._tray_menu.addAction(act_settings)

        act_updates = QAction("Güncellemeleri Kontrol Et", self._tray_menu)
        act_updates.triggered.connect(lambda: self.check_for_updates(manual=True))
        self._tray_menu.addAction(act_updates)

        self._tray_menu.addSeparator()
        act_quit = QAction("Çıkış", self._tray_menu)
        act_quit.triggered.connect(self.shutdown)
        self._tray_menu.addAction(act_quit)

        self._tray.setContextMenu(self._tray_menu)
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show()

    def _setup_single_instance_server(self) -> None:
        QLocalServer.removeServer(SINGLE_INSTANCE_KEY)
        self._ipc_server = QLocalServer(self)
        self._ipc_server.newConnection.connect(self._on_second_instance_ping)
        self._ipc_server.listen(SINGLE_INSTANCE_KEY)

    def _on_second_instance_ping(self) -> None:
        socket = self._ipc_server.nextPendingConnection()
        if socket:
            socket.close()
            socket.deleteLater()
        self.open_quick_search()

    def _show_startup_welcome(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            geo = screen.availableGeometry()
            anchor = QPoint(
                geo.center().x() - (self._config.popup_width // 2) - 14,
                geo.center().y() - 160,
            )
        else:
            anchor = QCursor.pos()

        self._popup.show_quick_search(
            anchor=anchor,
            hotkey_label=self._config.hotkey,
            is_startup=True,
        )
        if self._tray.isVisible():
            self._tray.showMessage(
                f"{__app_name__} hazır!",
                f"Tarayıcı, PDF veya herhangi bir yerde İngilizce metin seçip "
                f"{self._config.hotkey} tuşlarına basın.",
                QSystemTrayIcon.MessageIcon.Information,
                3500,
            )

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.open_quick_search()

    def _apply_hotkey(self, hotkey_str: str, notify_on_error: bool = False) -> bool:
        ok, vk, err = register_global_hotkey(hotkey_str, hwnd=self._hotkey_hwnd)
        if ok:
            self._trigger_vk = vk
            self._tray.setToolTip(f"{__app_name__} — Kısayol: {hotkey_str}")
            return True
        if notify_on_error and self._tray.isVisible():
            self._tray.showMessage(
                f"{__app_name__} — Kısayol Uyarısı",
                f"{err}\nAyarlar'dan başka bir kısayol seçebilirsiniz.",
                QSystemTrayIcon.MessageIcon.Warning,
                5000,
            )
        return False

    # --- SEÇİLİ METNİ YAKALAMA (GLOBAL HOTKEY AKIŞI) ---

    def _snapshot_clipboard(self) -> Optional[dict[str, bytes]]:
        """Kullanıcının mevcut pano metnini güvenli şekilde yedekler."""
        if not self._config.restore_clipboard:
            return None
        try:
            mime = self._app.clipboard().mimeData()
            if mime is None:
                return None
            saved: dict[str, bytes] = {}
            total = 0
            for fmt in ("text/plain", "text/html", "text/uri-list"):
                if mime.hasFormat(fmt):
                    raw = bytes(mime.data(fmt))
                    total += len(raw)
                    if total > 2 * 1024 * 1024:
                        return None
                    saved[fmt] = raw
            return saved if saved else None
        except Exception:
            return None

    def _restore_clipboard(self, saved: Optional[dict[str, bytes]]) -> None:
        if not saved:
            return
        try:
            mime = QMimeData()
            for fmt, raw in saved.items():
                mime.setData(fmt, raw)
            self._app.clipboard().setMimeData(mime)
        except Exception:
            pass

    def _on_hotkey_pressed(self) -> None:
        if self._capture_active:
            return

        self._capture_active = True
        self._capture_anchor = QCursor.pos()
        self._capture_prev_mime = self._snapshot_clipboard()
        self._capture_seq_before = get_clipboard_sequence_number()
        self._capture_started_at = time.monotonic()
        self._capture_retried = False

        # Seçili metni aktif pencereden (Chrome, Acrobat, Word vb.) kopyala
        trigger_copy_from_active_window(self._trigger_vk)
        self._capture_timer.start()

    def _poll_clipboard_capture(self) -> None:
        elapsed = time.monotonic() - self._capture_started_at
        seq_now = get_clipboard_sequence_number()

        if seq_now != self._capture_seq_before:
            self._capture_timer.stop()
            self._capture_active = False
            copied = (self._app.clipboard().text() or "").strip()
            saved_prev = self._capture_prev_mime
            self._capture_prev_mime = None

            # Eski panoyu kısa gecikmeyle geri yükle
            if saved_prev:
                QTimer.singleShot(120, lambda prev=saved_prev: self._restore_clipboard(prev))

            if copied:
                self._start_lookup(copied, anchor=self._capture_anchor)
            else:
                self._popup.show_quick_search(anchor=self._capture_anchor)
            return

        # 180ms içinde pano değişmediyse (yavaş PDF/Electron uygulamaları için) bir kez daha dene
        if elapsed > 0.18 and not self._capture_retried:
            self._capture_retried = True
            trigger_copy_from_active_window(self._trigger_vk)
            return

        # 420ms sonunda hala seçim gelmediyse hızlı arama kutusunu aç (panodaki metni ipucu olarak sun)
        if elapsed > 0.42:
            self._capture_timer.stop()
            self._capture_active = False
            clip_hint = (self._app.clipboard().text() or "").strip()
            self._capture_prev_mime = None
            self._popup.show_quick_search(
                clipboard_hint=clip_hint,
                anchor=self._capture_anchor,
            )

    # --- ARAMA, BAĞLAM VE SES İŞLEMLERİ ---

    def _lookup_from_ui(self, text: str) -> None:
        self._start_lookup(text, anchor=None)

    def _start_lookup(self, raw_text: str, anchor: Optional[QPoint]) -> None:
        cleaned = clean_selected_text(raw_text)
        if not cleaned.cleaned:
            self._popup.show_quick_search(anchor=anchor)
            return

        self._request_counter += 1
        req_id = self._request_counter
        self._popup.show_loading(cleaned.cleaned, anchor=anchor)

        worker = _LookupWorker(
            request_id=req_id,
            query=cleaned.cleaned,
            service=self._service,
            store=self._store,
            config=self._config,
            signals=self._signals,
        )
        self._pool.start(worker)

    def _on_lookup_done(self, req_id: int, result: LookupResult) -> None:
        if req_id != self._request_counter:
            return

        saved = self._store.is_saved(result.query) if result.query else False
        self._popup.show_result(
            result,
            is_saved=saved,
            has_gemini_key=bool(self._config.gemini_api_key),
            reposition=False,
        )

        if self._vocab_win and self._vocab_win.isVisible():
            self._vocab_win.refresh()

        if self._config.auto_play_audio and not result.error and result.query:
            self._play_audio(result, self._config.preferred_accent)

    def _request_ai_context(self, result: LookupResult) -> None:
        if not self._config.gemini_api_key:
            return
        req_id = self._request_counter
        worker = _AiWorker(
            request_id=req_id,
            result=result,
            service=self._service,
            store=self._store,
            config=self._config,
            signals=self._signals,
        )
        self._pool.start(worker)

    def _on_ai_done(self, req_id: int, result: LookupResult) -> None:
        if req_id != self._request_counter:
            return
        saved = self._store.is_saved(result.query) if result.query else False
        self._popup.show_result(
            result,
            is_saved=saved,
            has_gemini_key=bool(self._config.gemini_api_key),
            reposition=False,
        )

    def _play_audio(self, result: LookupResult, accent: str) -> None:
        self._last_spoken_text = result.query
        self._popup.set_audio_busy(True)
        worker = _AudioWorker(
            result=result,
            accent=accent or self._config.preferred_accent,
            pronunciation=self._pronunciation,
            signals=self._signals,
        )
        self._pool.start(worker)

    def _on_audio_ready(self, local_path: str, fallback_text: str) -> None:
        if local_path and self._player is not None and Path(local_path).exists():
            self._player.stop()
            self._player.setSource(QUrl.fromLocalFile(local_path))
            self._player.play()
            return

        # Çevrimdışı veya QtMultimedia yoksa Windows yerleşik SAPI sesini kullan
        self._popup.set_audio_busy(False)
        if fallback_text:
            self._pronunciation.speak_offline_windows(fallback_text)

    def _on_playback_state_changed(self, state) -> None:
        if HAS_QT_MULTIMEDIA and state != QMediaPlayer.PlaybackState.PlayingState:
            self._popup.set_audio_busy(False)

    def _on_media_error(self, _error, _msg: str) -> None:
        self._popup.set_audio_busy(False)
        if self._last_spoken_text:
            self._pronunciation.speak_offline_windows(self._last_spoken_text)

    def _toggle_bookmark(self, result: LookupResult) -> None:
        new_saved = self._store.toggle_saved(result)
        self._popup.set_bookmark_state(new_saved)
        if self._vocab_win and self._vocab_win.isVisible():
            self._vocab_win.refresh()

    # --- PENCERELER VE AYARLAR ---

    def open_quick_search(self) -> None:
        clip_hint = (self._app.clipboard().text() or "").strip()
        self._popup.show_quick_search(clipboard_hint=clip_hint, anchor=QCursor.pos())

    def open_vocabulary(self) -> None:
        if self._vocab_win is None:
            self._vocab_win = VocabularyWindow(self._store, theme=self._config.theme)
            self._vocab_win.audio_requested.connect(self._play_audio)
        self._vocab_win.refresh()
        self._vocab_win.show()
        self._vocab_win.raise_()
        self._vocab_win.activateWindow()

    def open_settings(self) -> None:
        dlg = SettingsDialog(self._config)
        dlg.config_saved.connect(self._on_config_saved)
        dlg.clear_cache_requested.connect(self._store.clear_cache)
        dlg.check_updates_requested.connect(lambda: self.check_for_updates(manual=True))
        dlg.exec()

    # --- OTOMATİK GÜNCELLEME ---

    def check_for_updates(self, manual: bool = False) -> None:
        if self._update_in_progress:
            return
        worker = _UpdateCheckWorker(self._updater, manual=manual, signals=self._signals)
        self._pool.start(worker)

    def _on_update_checked(self, info: UpdateInfo, manual: bool) -> None:
        if info.error:
            if manual:
                QMessageBox.warning(
                    None,
                    f"{__app_name__} — Güncelleme Kontrolü",
                    "GitHub'a ulaşılamadı. İnternet bağlantınızı kontrol edip tekrar deneyin.",
                )
            return

        if not info.has_update:
            if manual:
                QMessageBox.information(
                    None,
                    f"{__app_name__} — Güncel",
                    f"En güncel sürümü kullanıyorsunuz (v{info.current_version}).",
                )
            return

        self._pending_update_info = info
        notes = f"\n\nYenilikler:\n{info.changelog}" if info.changelog else ""
        msg = (
            f"Yeni sürüm hazır: v{info.latest_version} (mevcut: v{info.current_version}){notes}\n\n"
            "Kelime defteriniz ve ayarlarınız korunarak şimdi güncellensin mi?"
        )

        reply = QMessageBox.question(
            None,
            f"{__app_name__} — Yeni Güncelleme",
            msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._start_apply_update(info)

    def _start_apply_update(self, info: UpdateInfo) -> None:
        if self._update_in_progress:
            return
        self._update_in_progress = True
        if self._tray.isVisible():
            self._tray.showMessage(
                f"{__app_name__} güncelleniyor...",
                f"v{info.latest_version} indiriliyor, birkaç saniye içinde otomatik yeniden başlayacak.",
                QSystemTrayIcon.MessageIcon.Information,
                3500,
            )
        worker = _UpdateApplyWorker(self._updater, info=info, signals=self._signals)
        self._pool.start(worker)

    def _on_update_applied(self, success: bool, detail: str) -> None:
        self._update_in_progress = False
        if success:
            # Yardımcı script dosyaları değiştirip uygulamayı yeniden başlatacak
            QTimer.singleShot(250, self.shutdown)
            return

        if detail == "OPEN_REPO":
            url = (
                self._pending_update_info.release_page_url
                if self._pending_update_info
                else "https://github.com/nvztsk/linguapop"
            )
            QDesktopServices.openUrl(QUrl(url))
            QMessageBox.information(
                None,
                f"{__app_name__} — Güncelleme Sayfası Açıldı",
                "Tek dosya .exe sürümü kullandığınız için GitHub sayfası açıldı.\n"
                "Güncel paketi indirip exe_olustur.bat ile yeni .exe oluşturabilirsiniz.",
            )
            return

        QMessageBox.warning(
            None,
            f"{__app_name__} — Güncelleme Başarısız",
            f"Otomatik güncelleme tamamlanamadı:\n{detail}",
        )

    def _on_config_saved(self, new_cfg: AppConfig) -> None:
        old_hotkey = self._config.hotkey
        old_startup = self._config.start_with_windows
        self._config = new_cfg
        save_config(new_cfg)

        self._popup.apply_theme(new_cfg.theme)
        self._popup.set_preferred_accent(new_cfg.preferred_accent)
        self._popup.set_has_gemini_key(bool(new_cfg.gemini_api_key))
        if self._vocab_win is not None:
            self._vocab_win.apply_theme(new_cfg.theme)

        if new_cfg.hotkey != old_hotkey:
            self._apply_hotkey(new_cfg.hotkey, notify_on_error=True)

        if new_cfg.start_with_windows != old_startup:
            set_windows_startup(new_cfg.start_with_windows)

    def shutdown(self) -> None:
        unregister_global_hotkey(hwnd=self._hotkey_hwnd)
        if self._ipc_server:
            self._ipc_server.close()
        self._tray.hide()
        self._app.quit()


def _notify_existing_instance() -> bool:
    """Zaten çalışan bir LinguaPop örneği varsa ona sinyal gönderir ve True döner."""
    socket = QLocalSocket()
    socket.connectToServer(SINGLE_INSTANCE_KEY)
    if socket.waitForConnected(250):
        socket.write(b"SHOW")
        socket.waitForBytesWritten(250)
        socket.disconnectFromServer()
        return True
    return False


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(__app_name__)
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(create_app_icon())

    if _notify_existing_instance():
        return 0

    silent_startup = "--background" in sys.argv[1:]
    try:
        controller = LinguaPopController(app, silent_startup=silent_startup)
        app._linguapop_controller = controller  # GC koruması
        return app.exec()
    except Exception as exc:
        import traceback

        from ..config import APP_DIR

        APP_DIR.mkdir(parents=True, exist_ok=True)
        log_path = APP_DIR / "error.log"
        log_path.write_text(traceback.format_exc(), encoding="utf-8")
        QMessageBox.critical(
            None,
            f"{__app_name__} — Başlatma Hatası",
            f"Uygulama başlatılırken bir hata oluştu:\n{exc}\n\nAyrıntı: {log_path}",
        )
        return 1
