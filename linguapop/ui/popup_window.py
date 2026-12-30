"""Sol omurgalı (Marginalia) çerçevesiz anlık sözlük, bağlam ve telaffuz pop-up penceresi."""

from __future__ import annotations

import html
import re
import time
from typing import List, Optional

from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QKeyEvent, QMouseEvent
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..lookup_service import LookupResult
from .icons import AudioWaveButton, create_glyph_icon
from .theme import build_popup_stylesheet, get_palette, get_pos_colors

KIND_LABELS = {
    "word": "Kelime",
    "phrase": "İfade / Deyim",
    "sentence": "Cümle",
}


class FlowLayout(QLayout):
    """Eş anlamlı etiketleri satırlara otomatik saran esnek Qt düzeni."""

    def __init__(self, parent: Optional[QWidget] = None, h_spacing: int = 6, v_spacing: int = 6) -> None:
        super().__init__(parent)
        self._items = []
        self._h_spacing = h_spacing
        self._v_spacing = v_spacing

    def addItem(self, item) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index: int):
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        margins = self.contentsMargins()
        size += QSize(margins.left() + margins.right(), margins.top() + margins.bottom())
        return size

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        margins = self.contentsMargins()
        effective = rect.adjusted(margins.left(), margins.top(), -margins.right(), -margins.bottom())
        x = effective.x()
        y = effective.y()
        line_height = 0

        for item in self._items:
            hint = item.sizeHint()
            next_x = x + hint.width() + self._h_spacing
            if next_x - self._h_spacing > effective.right() and line_height > 0:
                x = effective.x()
                y = y + line_height + self._v_spacing
                next_x = x + hint.width() + self._h_spacing
                line_height = 0

            if not test_only:
                item.setGeometry(QRect(QPoint(x, y), hint))

            x = next_x
            line_height = max(line_height, hint.height())

        return y + line_height - rect.y() + margins.bottom()


def _highlight_query_html(sentence: str, query: str, accent_hex: str) -> str:
    """Örnek cümle içinde aranan kelime/ifadeyi güvenli HTML ile vurgular."""
    safe_sentence = html.escape(sentence or "")
    q = (query or "").strip()
    if not q or len(q) < 2:
        return safe_sentence
    pattern = re.compile(rf"(?i)\b({re.escape(html.escape(q))})\b")
    return pattern.sub(
        rf'<span style="color:{accent_hex}; font-weight:700;">\1</span>',
        safe_sentence,
    )


def _make_divider() -> QFrame:
    line = QFrame()
    line.setObjectName("Divider")
    line.setFrameShape(QFrame.Shape.HLine)
    return line


class PopupWindow(QWidget):
    """Sol dikey omurgalı, canlı ses dalgalı ve eğlenceli tipografili anlık sözlük penceresi."""

    lookup_requested = Signal(str)
    audio_requested = Signal(object, str)  # (LookupResult, accent)
    bookmark_toggled = Signal(object)  # LookupResult
    ai_explain_requested = Signal(object)  # LookupResult
    open_vocab_requested = Signal()
    open_settings_requested = Signal()

    def __init__(self, theme: str = "dark", width: int = 445, max_height: int = 530) -> None:
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, False)

        self._theme = theme
        self._card_width = max(390, min(560, width))
        self._max_height = max(360, min(700, max_height))
        self._pinned = False
        self._saved = False
        self._accent = "us"
        self._last_shown_at = 0.0
        self._drag_offset: Optional[QPoint] = None
        self._current_result: Optional[LookupResult] = None
        self._nav_stack: List[str] = []
        self._has_gemini_key = False

        self._build_ui()
        self.apply_theme(theme)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)

        self._card = QWidget(self)
        self._card.setObjectName("PopupCard")
        self._card.setFixedWidth(self._card_width)

        shadow = QGraphicsDropShadowEffect(self._card)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 130))
        self._card.setGraphicsEffect(shadow)

        split = QHBoxLayout(self._card)
        split.setContentsMargins(0, 0, 0, 0)
        split.setSpacing(0)

        # --- SOL DİKEY OMURGA ŞERİDİ (Ses Dalgası + Tüm Aksiyonlar) ---
        self._spine = QWidget(self._card)
        self._spine.setObjectName("SpineRail")
        self._spine.setFixedWidth(54)

        spine_v = QVBoxLayout(self._spine)
        spine_v.setContentsMargins(9, 13, 9, 10)
        spine_v.setSpacing(6)
        spine_v.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self._wave_btn = AudioWaveButton(self._spine)
        self._wave_btn.clicked.connect(lambda: self._emit_audio(self._accent))
        spine_v.addWidget(self._wave_btn, 0, Qt.AlignmentFlag.AlignHCenter)

        self._accent_btn = QPushButton("US")
        self._accent_btn.setObjectName("AccentPill")
        self._accent_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._accent_btn.setToolTip("Aksanı değiştir (US / UK) ve dinle")
        self._accent_btn.clicked.connect(self._toggle_accent_and_play)
        spine_v.addWidget(self._accent_btn, 0, Qt.AlignmentFlag.AlignHCenter)

        spine_v.addStretch(1)

        self._bookmark_btn = self._make_spine_btn("Kelime Defterine Kaydet", self._on_bookmark_clicked)
        self._pin_btn = self._make_spine_btn("Sabitle (dışarı tıklanınca kapanmasın)", self._toggle_pin)
        self._copy_btn = self._make_spine_btn("Türkçe anlamı kopyala", self._on_copy_clicked)
        self._search_btn = self._make_spine_btn("Manuel kelime ara", self._toggle_search_bar)
        self._vocab_btn = self._make_spine_btn("Kelime Defteri ve Geçmiş", self.open_vocab_requested.emit)
        self._settings_btn = self._make_spine_btn("Ayarlar", self.open_settings_requested.emit)
        self._close_btn = self._make_spine_btn("Kapat (Esc)", self.hide)

        for btn in (
            self._bookmark_btn,
            self._pin_btn,
            self._copy_btn,
            self._search_btn,
            self._vocab_btn,
            self._settings_btn,
            self._close_btn,
        ):
            spine_v.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)

        split.addWidget(self._spine)

        # --- SAĞ ASİMETRİK OKUMA ALANI ---
        self._reading = QWidget(self._card)
        self._reading.setObjectName("ReadingPane")
        right_v = QVBoxLayout(self._reading)
        right_v.setContentsMargins(16, 14, 14, 10)
        right_v.setSpacing(8)

        # Üst Kelime + Fonetik Satırı (Sürüklenebilir)
        self._top_header = QWidget(self._reading)
        top_v = QVBoxLayout(self._top_header)
        top_v.setContentsMargins(0, 0, 0, 0)
        top_v.setSpacing(4)

        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(6)

        self._back_btn = QPushButton()
        self._back_btn.setObjectName("SpineBtn")
        self._back_btn.setFixedSize(26, 26)
        self._back_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._back_btn.setToolTip("Önceki kelimeye dön")
        self._back_btn.setVisible(False)
        self._back_btn.clicked.connect(self._go_back)
        title_row.addWidget(self._back_btn)

        self._title_lbl = QLabel("LinguaPop")
        self._title_lbl.setObjectName("WordTitle")
        self._title_lbl.setWordWrap(True)
        self._title_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._title_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        title_row.addWidget(self._title_lbl, 1)

        self._phonetic_lbl = QLabel("")
        self._phonetic_lbl.setObjectName("PhoneticLabel")
        self._phonetic_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._phonetic_lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        title_row.addWidget(self._phonetic_lbl)

        top_v.addLayout(title_row)

        # İsteğe bağlı manuel arama kutusu
        self._search_bar = QWidget(self._top_header)
        sb_h = QHBoxLayout(self._search_bar)
        sb_h.setContentsMargins(0, 4, 0, 0)
        sb_h.setSpacing(6)

        self._search_input = QLineEdit()
        self._search_input.setObjectName("QuickSearchInput")
        self._search_input.setPlaceholderText("Kelime veya ifade yaz, Enter'a bas...")
        self._search_input.returnPressed.connect(self._submit_manual_search)
        sb_h.addWidget(self._search_input, 1)

        go_btn = QPushButton("Ara")
        go_btn.setObjectName("ActionBtn")
        go_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        go_btn.clicked.connect(self._submit_manual_search)
        sb_h.addWidget(go_btn)

        self._search_bar.setVisible(False)
        top_v.addWidget(self._search_bar)

        right_v.addWidget(self._top_header)

        # Kaydırılabilir ferah içerik
        self._scroll = QScrollArea(self._reading)
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)

        self._body_container = QWidget()
        self._body_layout = QVBoxLayout(self._body_container)
        self._body_layout.setContentsMargins(0, 2, 4, 4)
        self._body_layout.setSpacing(9)
        self._scroll.setWidget(self._body_container)

        right_v.addWidget(self._scroll, 1)

        # Sessiz alt bilgi satırı
        foot_h = QHBoxLayout()
        foot_h.setContentsMargins(0, 2, 0, 0)
        foot_h.setSpacing(8)

        self._source_lbl = QLabel("Hazır")
        self._source_lbl.setObjectName("MutedText")
        foot_h.addWidget(self._source_lbl, 1)

        esc_lbl = QLabel("Esc · Kapat")
        esc_lbl.setObjectName("MutedText")
        foot_h.addWidget(esc_lbl)

        right_v.addLayout(foot_h)
        split.addWidget(self._reading, 1)
        outer.addWidget(self._card)

    def _make_spine_btn(self, tooltip: str, slot) -> QPushButton:
        btn = QPushButton(self._spine)
        btn.setObjectName("SpineBtn")
        btn.setIconSize(QSize(16, 16))
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setToolTip(tooltip)
        btn.clicked.connect(slot)
        return btn

    def _refresh_icons(self) -> None:
        p = get_palette(self._theme)
        self._wave_btn.set_colors(p["accent"], p["accent_hover"], p["accent_ink"])

        self._bookmark_btn.setIcon(
            create_glyph_icon(
                "bookmark",
                color=p["accent"] if self._saved else p["text_secondary"],
                size=16,
                filled=self._saved,
            )
        )
        self._pin_btn.setIcon(
            create_glyph_icon(
                "pin",
                color=p["accent"] if self._pinned else p["text_secondary"],
                size=16,
                filled=self._pinned,
            )
        )
        self._copy_btn.setIcon(create_glyph_icon("copy", color=p["text_secondary"], size=16))
        self._search_btn.setIcon(create_glyph_icon("search", color=p["text_secondary"], size=16))
        self._vocab_btn.setIcon(create_glyph_icon("book", color=p["text_secondary"], size=16))
        self._settings_btn.setIcon(create_glyph_icon("settings", color=p["text_secondary"], size=16))
        self._close_btn.setIcon(create_glyph_icon("close", color=p["text_muted"], size=15))
        self._back_btn.setIcon(create_glyph_icon("back", color=p["text_secondary"], size=16))

    def apply_theme(self, theme: str) -> None:
        self._theme = theme
        self.setStyleSheet(build_popup_stylesheet(theme))
        self._refresh_icons()
        if self._current_result is not None:
            self.show_result(
                self._current_result,
                is_saved=self._saved,
                has_gemini_key=self._has_gemini_key,
                reposition=False,
            )

    def set_preferred_accent(self, accent: str) -> None:
        self._accent = "uk" if (accent or "").lower() == "uk" else "us"
        self._accent_btn.setText(self._accent.upper())

    def set_has_gemini_key(self, has_key: bool) -> None:
        self._has_gemini_key = has_key

    def show_loading(self, query: str, anchor: Optional[QPoint] = None, push_nav: bool = False) -> None:
        """Anında yükleniyor durumunu gösterir."""
        if push_nav and self._current_result and self._current_result.query:
            if self._current_result.query.lower() != query.lower():
                self._nav_stack.append(self._current_result.query)
        elif anchor is not None and not push_nav:
            self._nav_stack.clear()

        self._back_btn.setVisible(bool(self._nav_stack))
        self._search_bar.setVisible(False)
        self._title_lbl.setText(query if len(query) <= 64 else query[:61] + "...")
        self._phonetic_lbl.setText("")
        self._source_lbl.setText("Aranıyor...")

        self._clear_body()
        loading_lbl = QLabel("Anlam, bağlam ve telaffuz getiriliyor...")
        loading_lbl.setObjectName("SubtleText")
        loading_lbl.setWordWrap(True)
        self._body_layout.addWidget(loading_lbl)
        self._body_layout.addStretch(1)

        self._present_window(anchor=anchor, compact_height=280)

    def show_quick_search(
        self,
        clipboard_hint: str = "",
        anchor: Optional[QPoint] = None,
        hotkey_label: str = "",
        is_startup: bool = False,
    ) -> None:
        """Seçili metin yoksa (veya ilk açılışta) hızlı arama ve test kartını açar."""
        self._nav_stack.clear()
        self._back_btn.setVisible(False)
        self._current_result = None
        self._title_lbl.setText("LinguaPop hazır" if is_startup else "Hızlı arama")
        self._phonetic_lbl.setText(hotkey_label if hotkey_label else "")
        self._search_bar.setVisible(True)
        self._search_input.clear()

        if is_startup and hotkey_label:
            self._source_lbl.setText(f"Sistem tepsisinde aktif · {hotkey_label}")
        else:
            self._source_lbl.setText("Metin seçip kısayola bas veya yaz")

        self._clear_body()
        if is_startup:
            hk_text = hotkey_label or "Ctrl+Shift+D"
            p = get_palette(self._theme)
            tip = QLabel(
                f"Tarayıcı, PDF veya herhangi bir belgede İngilizce metin seçip "
                f'<span style="color:{p["accent"]}; font-weight:700;">{html.escape(hk_text)}</span> '
                f"tuşlarına bas.<br>Kapatsan da sağ alttaki sistem tepsisinde (L) sessizce bekler."
            )
            tip.setTextFormat(Qt.TextFormat.RichText)
            tip.setObjectName("BodyText")
            tip.setWordWrap(True)
            self._body_layout.addWidget(tip)

            self._body_layout.addWidget(_make_divider())
            self._add_section_label("HEMEN DENE")
            demo_row = QWidget()
            flow = FlowLayout(demo_row, h_spacing=6, v_spacing=6)
            flow.setContentsMargins(0, 0, 0, 0)
            for sample in ("ephemeral", "break the ice", "ubiquitous"):
                btn = QPushButton(sample)
                btn.setObjectName("SynChip")
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(lambda _c=False, w=sample: self.lookup_requested.emit(w))
                flow.addWidget(btn)
            self._body_layout.addWidget(demo_row)
        else:
            tip = QLabel("İngilizce kelime, deyim veya cümleyi yukarıya yazıp Enter'a bas.")
            tip.setObjectName("SubtleText")
            tip.setWordWrap(True)
            self._body_layout.addWidget(tip)

        hint = (clipboard_hint or "").strip()
        if hint and len(hint) <= 120:
            preview = hint if len(hint) <= 40 else hint[:37] + "..."
            btn = QPushButton(f"Panodakini ara: {preview}")
            btn.setObjectName("SynChip")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda: self.lookup_requested.emit(hint))
            self._body_layout.addWidget(btn)

        self._body_layout.addStretch(1)
        self._present_window(anchor=anchor, compact_height=315 if is_startup else 290)
        self._search_input.setFocus()

    def show_result(
        self,
        result: LookupResult,
        is_saved: bool = False,
        has_gemini_key: bool = False,
        reposition: bool = False,
        anchor: Optional[QPoint] = None,
    ) -> None:
        """Sol omurgalı okuma alanında sözlük, bağlam ve örnekleri ferah biçimde çizer."""
        self._current_result = result
        self._has_gemini_key = has_gemini_key
        p = get_palette(self._theme)

        self._back_btn.setVisible(bool(self._nav_stack))
        self._search_bar.setVisible(False)
        self._title_lbl.setText(result.query or "Sonuç")
        self._phonetic_lbl.setText(result.phonetic or "")
        self._phonetic_lbl.setVisible(bool(result.phonetic))

        self.set_bookmark_state(is_saved)
        self._clear_body()

        if result.error:
            err = QLabel(result.error)
            err.setObjectName("ErrorText")
            err.setWordWrap(True)
            self._body_layout.addWidget(err)
            self._body_layout.addStretch(1)
            self._source_lbl.setText("Bağlantı hatası")
            self._present_window(anchor=anchor if reposition else None, compact_height=290)
            return

        # 1. TÜR ETİKETİ + ANA TÜRKÇE ANLAM
        primary_pos = (
            result.meanings_by_pos[0].pos_tr
            if result.meanings_by_pos
            else KIND_LABELS.get(result.kind, "Metin")
        )
        pos_bg, pos_fg = get_pos_colors(primary_pos, self._theme)

        hero_row = QHBoxLayout()
        hero_row.setContentsMargins(0, 0, 0, 0)
        hero_row.setSpacing(8)

        pos_tag = QLabel(primary_pos)
        pos_tag.setObjectName("PosTag")
        pos_tag.setStyleSheet(
            f"background-color: {pos_bg}; color: {pos_fg}; border-radius: 9px; padding: 2px 9px;"
        )
        pos_tag.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        hero_row.addWidget(pos_tag, 0, Qt.AlignmentFlag.AlignTop)

        if result.primary_translation:
            tr_lbl = QLabel(result.primary_translation)
            tr_lbl.setObjectName("MainTranslation")
            tr_lbl.setWordWrap(True)
            tr_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            hero_row.addWidget(tr_lbl, 1)

        hero_wrap = QWidget()
        hero_wrap.setLayout(hero_row)
        self._body_layout.addWidget(hero_wrap)

        # 2. DİĞER ANLAMLAR VE NÜANSLAR (Kutu yığını olmadan temiz akış)
        if result.meanings_by_pos:
            for pos_group in result.meanings_by_pos[:3]:
                chunks = []
                for item in pos_group.items[:4]:
                    if item.nuances_en:
                        nuance = ", ".join(item.nuances_en[:2])
                        chunks.append(
                            f'<b>{html.escape(item.term_tr)}</b> '
                            f'<span style="color:{p["text_muted"]};">({html.escape(nuance)})</span>'
                        )
                    else:
                        chunks.append(f"<b>{html.escape(item.term_tr)}</b>")
                if not chunks:
                    continue
                _, fg = get_pos_colors(pos_group.pos_tr, self._theme)
                prefix = (
                    f'<span style="color:{fg}; font-weight:700;">{html.escape(pos_group.pos_tr)}</span> · '
                    if len(result.meanings_by_pos) > 1
                    else ""
                )
                line_lbl = QLabel(prefix + "  ·  ".join(chunks))
                line_lbl.setObjectName("SubtleText")
                line_lbl.setWordWrap(True)
                line_lbl.setTextFormat(Qt.TextFormat.RichText)
                line_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                self._body_layout.addWidget(line_lbl)

        # 3. BAĞLAM & KULLANIM AÇIKLAMASI
        if result.context_notes:
            self._body_layout.addWidget(_make_divider())
            self._add_section_label("BAĞLAM & KULLANIM")

            for note in result.context_notes[:2]:
                if note.definition_tr:
                    tr_def = QLabel(note.definition_tr)
                    tr_def.setObjectName("BodyText")
                    tr_def.setWordWrap(True)
                    tr_def.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    self._body_layout.addWidget(tr_def)

                if note.definition_en:
                    en_def = QLabel(note.definition_en)
                    en_def.setObjectName("MutedText" if note.definition_tr else "BodyText")
                    en_def.setWordWrap(True)
                    en_def.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    self._body_layout.addWidget(en_def)

                if note.example_en:
                    quote = QFrame()
                    quote.setObjectName("QuoteBlock")
                    ql = QVBoxLayout(quote)
                    ql.setContentsMargins(10, 7, 10, 7)
                    ql.setSpacing(3)

                    ex_html = (
                        f'“{_highlight_query_html(note.example_en, result.query, p["accent"])}”'
                    )
                    ex_en = QLabel(ex_html)
                    ex_en.setObjectName("BodyText")
                    ex_en.setWordWrap(True)
                    ex_en.setTextFormat(Qt.TextFormat.RichText)
                    ex_en.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    ql.addWidget(ex_en)

                    if note.example_tr:
                        ex_tr = QLabel(note.example_tr)
                        ex_tr.setObjectName("SubtleText")
                        ex_tr.setWordWrap(True)
                        ex_tr.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                        ql.addWidget(ex_tr)

                    self._body_layout.addWidget(quote)

        # 4. EK ÖRNEK CÜMLELER (Bağlam notunda örnek yoksa göster)
        has_note_example = any(n.example_en for n in result.context_notes[:2])
        if result.examples and not has_note_example:
            self._body_layout.addWidget(_make_divider())
            self._add_section_label("ÖRNEK KULLANIM")
            for ex in result.examples[:2]:
                quote = QFrame()
                quote.setObjectName("QuoteBlock")
                ql = QVBoxLayout(quote)
                ql.setContentsMargins(10, 7, 10, 7)
                ql.setSpacing(3)

                ex_html = f'“{_highlight_query_html(ex.en, result.query, p["accent"])}”'
                en_lbl = QLabel(ex_html)
                en_lbl.setObjectName("BodyText")
                en_lbl.setWordWrap(True)
                en_lbl.setTextFormat(Qt.TextFormat.RichText)
                en_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                ql.addWidget(en_lbl)

                if ex.tr:
                    tr_lbl = QLabel(ex.tr)
                    tr_lbl.setObjectName("SubtleText")
                    tr_lbl.setWordWrap(True)
                    tr_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    ql.addWidget(tr_lbl)

                self._body_layout.addWidget(quote)

        # 5. EŞ ANLAMLILAR (Tıklanabilir neşeli rozetler)
        if result.synonyms:
            self._body_layout.addWidget(_make_divider())
            self._add_section_label("EŞ ANLAMLILAR")
            chips_widget = QWidget()
            flow = FlowLayout(chips_widget, h_spacing=6, v_spacing=6)
            flow.setContentsMargins(0, 0, 0, 0)
            for syn in result.synonyms[:7]:
                chip = QPushButton(syn)
                chip.setObjectName("SynChip")
                chip.setCursor(Qt.CursorShape.PointingHandCursor)
                chip.clicked.connect(lambda _c=False, w=syn: self._on_synonym_clicked(w))
                flow.addWidget(chip)
            self._body_layout.addWidget(chips_widget)

        # 6. İSTEĞE BAĞLI AI BAĞLAM ANALİZİ
        if result.ai_context:
            self._body_layout.addWidget(_make_divider())
            self._add_section_label("AI BAĞLAM ANALİZİ")
            ai_box = QFrame()
            ai_box.setObjectName("AiBlock")
            al = QVBoxLayout(ai_box)
            al.setContentsMargins(10, 8, 10, 8)
            ai_lbl = QLabel(result.ai_context)
            ai_lbl.setObjectName("BodyText")
            ai_lbl.setWordWrap(True)
            ai_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            al.addWidget(ai_lbl)
            self._body_layout.addWidget(ai_box)
        elif has_gemini_key:
            self._ai_btn = QPushButton("AI ile bağlam ve deyim analizi yap")
            self._ai_btn.setObjectName("SynChip")
            self._ai_btn.setIcon(create_glyph_icon("spark", color=p["coral"], size=14, filled=True))
            self._ai_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            self._ai_btn.clicked.connect(self._on_ai_clicked)
            self._body_layout.addWidget(self._ai_btn)

        self._body_layout.addStretch(1)

        src_parts = list(result.sources)
        if result.from_cache:
            src_parts.append("Önbellek")
        self._source_lbl.setText(" · ".join(src_parts) if src_parts else "LinguaPop")

        # Yükseklik: sol omurga ikonları rahat sığacak en az 310px, içerikle max_height'a kadar
        self._body_container.adjustSize()
        desired_h = min(
            self._max_height,
            max(
                315,
                self._top_header.sizeHint().height()
                + self._body_container.sizeHint().height()
                + 62,
            ),
        )
        self._present_window(
            anchor=anchor if reposition or not self.isVisible() else None,
            compact_height=desired_h,
        )

    def set_bookmark_state(self, saved: bool) -> None:
        self._saved = bool(saved)
        self._bookmark_btn.setProperty("active", "true" if self._saved else "false")
        self._bookmark_btn.style().unpolish(self._bookmark_btn)
        self._bookmark_btn.style().polish(self._bookmark_btn)
        self._refresh_icons()

    def set_audio_busy(self, busy: bool) -> None:
        self._wave_btn.set_playing(busy)

    def _add_section_label(self, text: str) -> None:
        lbl = QLabel(text)
        lbl.setObjectName("SectionLabel")
        self._body_layout.addWidget(lbl)

    def _clear_body(self) -> None:
        while self._body_layout.count():
            item = self._body_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _present_window(self, anchor: Optional[QPoint], compact_height: int) -> None:
        final_h = max(305, compact_height)
        self._card.setFixedHeight(final_h)
        self.resize(self._card_width + 28, final_h + 28)

        if anchor is not None or not self.isVisible():
            pos = anchor if anchor is not None else QCursor.pos()
            self._position_near(pos)

        self._last_shown_at = time.monotonic()
        self.setWindowOpacity(1.0)
        self.show()
        self.raise_()
        self.activateWindow()

    def _position_near(self, cursor_pos: QPoint) -> None:
        screen = QGuiApplication.screenAt(cursor_pos) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)

        w = self.width()
        h = self.height()

        x = cursor_pos.x() + 14
        y = cursor_pos.y() + 20

        if x + w > avail.right() - 8:
            x = cursor_pos.x() - w - 10
        if y + h > avail.bottom() - 8:
            y = cursor_pos.y() - h - 14

        x = max(avail.left() + 6, min(x, avail.right() - w - 6))
        y = max(avail.top() + 6, min(y, avail.bottom() - h - 6))
        self.move(x, y)

    # --- ETKİLEŞİMLER ---

    def _toggle_accent_and_play(self) -> None:
        self._accent = "uk" if self._accent == "us" else "us"
        self._accent_btn.setText(self._accent.upper())
        self._emit_audio(self._accent)

    def _emit_audio(self, accent: str) -> None:
        if self._current_result and self._current_result.query:
            self.audio_requested.emit(self._current_result, accent)

    def _on_bookmark_clicked(self) -> None:
        if self._current_result and self._current_result.query:
            self.bookmark_toggled.emit(self._current_result)

    def _on_copy_clicked(self) -> None:
        if not self._current_result:
            return
        text = self._current_result.primary_translation or self._current_result.query
        if text:
            QApplication.clipboard().setText(text)
            p = get_palette(self._theme)
            self._copy_btn.setIcon(create_glyph_icon("check", color=p["sage"], size=16))
            QTimer.singleShot(1100, self._refresh_icons)

    def _on_synonym_clicked(self, word: str) -> None:
        self.show_loading(word, anchor=None, push_nav=True)
        self.lookup_requested.emit(word)

    def _go_back(self) -> None:
        if not self._nav_stack:
            return
        prev_word = self._nav_stack.pop()
        self.show_loading(prev_word, anchor=None, push_nav=False)
        self._back_btn.setVisible(bool(self._nav_stack))
        self.lookup_requested.emit(prev_word)

    def _on_ai_clicked(self) -> None:
        if self._current_result:
            if hasattr(self, "_ai_btn") and self._ai_btn is not None:
                self._ai_btn.setEnabled(False)
                self._ai_btn.setText("AI bağlam analizi hazırlanıyor...")
            self.ai_explain_requested.emit(self._current_result)

    def _toggle_pin(self) -> None:
        self._pinned = not self._pinned
        self._pin_btn.setProperty("active", "true" if self._pinned else "false")
        self._pin_btn.style().unpolish(self._pin_btn)
        self._pin_btn.style().polish(self._pin_btn)
        self._refresh_icons()

    def _toggle_search_bar(self) -> None:
        visible = not self._search_bar.isVisible()
        self._search_bar.setVisible(visible)
        if visible:
            self._search_input.setFocus()
            self._search_input.selectAll()

    def _submit_manual_search(self) -> None:
        text = self._search_input.text().strip()
        if text:
            self._search_bar.setVisible(False)
            self.lookup_requested.emit(text)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.hide()
            return
        super().keyPressEvent(event)

    def changeEvent(self, event: QEvent) -> None:
        if (
            event.type() == QEvent.Type.ActivationChange
            and not self.isActiveWindow()
            and not self._pinned
            and (time.monotonic() - self._last_shown_at) > 0.25
        ):
            self.hide()
        super().changeEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            card_pos = self._card.mapFromParent(event.position().toPoint())
            # Sol omurga boşluğu veya sağ üst başlık üzerinden sürüklenebilir
            in_spine = self._spine.geometry().contains(card_pos)
            in_top = self._reading.geometry().contains(card_pos) and card_pos.y() < 56
            if in_spine or in_top:
                self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)
