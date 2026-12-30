"""Kelime Defteri ve Arama Geçmişi penceresi (CSV ve Anki dışa aktarma destekli)."""

from __future__ import annotations

import html
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from ..history_store import HistoryStore, VocabEntry
from .icons import create_app_icon
from .theme import build_dialog_stylesheet


class VocabularyWindow(QWidget):
    """Kaydedilen kelimeleri ve tüm geçmişi inceleme, dinleme ve dışa aktarma penceresi."""

    audio_requested = Signal(object, str)

    def __init__(self, store: HistoryStore, theme: str = "dark") -> None:
        super().__init__()
        self._store = store
        self._saved_only = True
        self._entries: List[VocabEntry] = []
        self._selected: Optional[VocabEntry] = None

        self.setWindowTitle("LinguaPop — Kelime Defteri & Geçmiş")
        self.setWindowIcon(create_app_icon())
        self.resize(760, 500)
        self.setObjectName("MainSurface")
        self._build_ui()
        self.apply_theme(theme)
        self.refresh()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # Üst filtre ve arama çubuğu
        top = QHBoxLayout()
        top.setSpacing(8)

        self._btn_saved = QPushButton("Kaydedilenler")
        self._btn_saved.setObjectName("PrimaryBtn")
        self._btn_saved.clicked.connect(lambda: self._set_filter(True))
        top.addWidget(self._btn_saved)

        self._btn_all = QPushButton("Tüm Geçmiş")
        self._btn_all.clicked.connect(lambda: self._set_filter(False))
        top.addWidget(self._btn_all)

        self._search = QLineEdit()
        self._search.setPlaceholderText("Kelime veya Türkçe anlam ara...")
        self._search.textChanged.connect(lambda _t: self.refresh())
        top.addWidget(self._search, 1)

        root.addLayout(top)

        # Sol liste + sağ detay
        splitter = QSplitter(Qt.Orientation.Horizontal)

        self._list = QListWidget()
        self._list.currentRowChanged.connect(self._on_row_changed)
        splitter.addWidget(self._list)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(8, 0, 0, 0)
        rl.setSpacing(8)

        self._detail = QTextBrowser()
        self._detail.setOpenExternalLinks(False)
        rl.addWidget(self._detail, 1)

        actions = QHBoxLayout()
        self._speak_btn = QPushButton("Telaffuz Dinle")
        self._speak_btn.clicked.connect(self._on_speak)
        actions.addWidget(self._speak_btn)

        self._star_btn = QPushButton("Kaydet / Çıkar")
        self._star_btn.clicked.connect(self._on_toggle_star)
        actions.addWidget(self._star_btn)

        self._del_btn = QPushButton("Sil")
        self._del_btn.clicked.connect(self._on_delete)
        actions.addWidget(self._del_btn)
        rl.addLayout(actions)

        splitter.addWidget(right)
        splitter.setSizes([300, 440])
        root.addWidget(splitter, 1)

        # Alt dışa aktarma çubuğu
        bottom = QHBoxLayout()
        self._count_lbl = QLabel("0 kayıt")
        self._count_lbl.setObjectName("HintLabel")
        bottom.addWidget(self._count_lbl, 1)

        csv_btn = QPushButton("CSV Dışa Aktar (Excel)")
        csv_btn.clicked.connect(self._export_csv)
        bottom.addWidget(csv_btn)

        anki_btn = QPushButton("Anki Dışa Aktar (.tsv)")
        anki_btn.clicked.connect(self._export_anki)
        bottom.addWidget(anki_btn)

        root.addLayout(bottom)

    def apply_theme(self, theme: str) -> None:
        self.setStyleSheet(build_dialog_stylesheet(theme))

    def _set_filter(self, saved_only: bool) -> None:
        self._saved_only = saved_only
        self._btn_saved.setObjectName("PrimaryBtn" if saved_only else "")
        self._btn_all.setObjectName("" if saved_only else "PrimaryBtn")
        self.setStyleSheet(self.styleSheet())
        self.refresh()

    def refresh(self) -> None:
        self._entries = self._store.list_entries(
            saved_only=self._saved_only,
            search=self._search.text(),
        )
        self._list.clear()
        for entry in self._entries:
            marker = "● " if entry.saved else "   "
            label = f"{marker}{entry.query}  —  {entry.primary_translation}"
            self._list.addItem(QListWidgetItem(label))

        mode = "kaydedilen" if self._saved_only else "geçmiş"
        self._count_lbl.setText(f"Toplam {len(self._entries)} {mode} kaydı")

        if self._entries:
            self._list.setCurrentRow(0)
        else:
            self._selected = None
            self._detail.setHtml(
                "<p style='color:#9A9488; padding:12px;'>"
                "Henüz kayıt yok. Herhangi bir metni seçip kısayola bastığınızda "
                "kelimeler burada görünecektir.</p>"
            )

    def _on_row_changed(self, row: int) -> None:
        if row < 0 or row >= len(self._entries):
            self._selected = None
            return
        entry = self._entries[row]
        self._selected = entry
        res = entry.to_lookup_result()

        parts = [
            f"<h2 style='margin:0 0 4px 0; font-family:Trebuchet MS, sans-serif;'>{html.escape(res.query)}</h2>",
        ]
        if res.phonetic:
            parts.append(f"<div style='color:#E5A93C; font-family:Consolas, monospace; margin-bottom:8px;'>{html.escape(res.phonetic)}</div>")
        parts.append(
            f"<div style='font-size:15px; font-weight:700; margin-bottom:12px;'>"
            f"{html.escape(res.primary_translation)}</div>"
        )

        if res.context_notes:
            parts.append("<h4>Bağlam &amp; Kullanım</h4>")
            for note in res.context_notes:
                parts.append(f"<p><b>[{html.escape(note.pos_tr)}]</b> ")
                if note.definition_tr:
                    parts.append(f"{html.escape(note.definition_tr)}<br>")
                parts.append(f"<span style='color:#9A9488;'>{html.escape(note.definition_en)}</span>")
                if note.example_en:
                    parts.append(f"<br><i>“{html.escape(note.example_en)}”</i>")
                    if note.example_tr:
                        parts.append(f"<br><span style='color:#9A9488;'>{html.escape(note.example_tr)}</span>")
                parts.append("</p>")

        if res.ai_context:
            parts.append("<h4>AI Bağlam Analizi</h4>")
            parts.append(f"<p>{html.escape(res.ai_context).replace(chr(10), '<br>')}</p>")

        if res.synonyms:
            parts.append(
                f"<p><b>Eş Anlamlılar:</b> {html.escape(', '.join(res.synonyms))}</p>"
            )

        parts.append(
            f"<p style='color:#80796E; font-size:11px;'>Aranma sayısı: {entry.lookup_count}</p>"
        )
        self._detail.setHtml("".join(parts))

    def _on_speak(self) -> None:
        if self._selected:
            self.audio_requested.emit(self._selected.to_lookup_result(), "us")

    def _on_toggle_star(self) -> None:
        if not self._selected:
            return
        self._store.toggle_saved(self._selected.to_lookup_result())
        self.refresh()

    def _on_delete(self) -> None:
        if not self._selected:
            return
        self._store.delete_entry(self._selected.query)
        self.refresh()

    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "CSV Olarak Kaydet", "linguapop_kelimeler.csv", "CSV Dosyası (*.csv)"
        )
        if not path:
            return
        count = self._store.export_csv(Path(path), saved_only=self._saved_only)
        QMessageBox.information(self, "Dışa Aktarıldı", f"{count} kayıt CSV olarak kaydedildi.")

    def _export_anki(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Anki Kartı Olarak Kaydet", "linguapop_anki.tsv", "Anki TSV (*.tsv)"
        )
        if not path:
            return
        count = self._store.export_anki_tsv(Path(path), saved_only=self._saved_only)
        QMessageBox.information(
            self,
            "Anki Dışa Aktarıldı",
            f"{count} kart kaydedildi.\nAnki içinde Dosya → İçe Aktar bölümünden bu .tsv dosyasını seçebilirsiniz.",
        )
