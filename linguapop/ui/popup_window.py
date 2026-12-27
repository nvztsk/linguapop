"""Fare imleci yanında açılan modern, çerçevesiz anlık sözlük ve bağlam pop-up penceresi."""

from __future__ import annotations

import html
import re
import time
from typing import List, Optional

from PySide6.QtCore import (
    QEvent,
    QPoint,
    QPropertyAnimation,
    QRect,
    QSize,
    Qt,
    QTimer,
    Signal,
)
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
from .theme import build_popup_stylesheet, get_palette

KIND_LABELS = {
    "word": "Kelime",
    "phrase": "İfade / Deyim",
    "sentence": "Cümle",
}


class FlowLayout(QLayout):
    """Eş anlamlı etiketleri (chip) satırlara otomatik saran esnek Qt düzeni."""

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


class PopupWindow(QWidget):
    """Herhangi bir pencere üzerinde anlık açılan sürüklenebilir sözlük kartı."""

    lookup_requested = Signal(str)
    audio_requested = Signal(object, str)  # (LookupResult, accent)
    bookmark_toggled = Signal(object)  # LookupResult
    ai_explain_requested = Signal(object)  # LookupResult
    open_vocab_requested = Signal()
    open_settings_requested = Signal()

    def __init__(self, theme: str = "dark", width: int = 415, max_height: int = 540) -> None:
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, False)

        self._theme = theme
        self._card_width = max(340, min(560, width))
        self._max_height = max(360, min(720, max_height))
        self._pinned = False
        self._last_shown_at = 0.0
        self._drag_offset: Optional[QPoint] = None
        self._current_result: Optional[LookupResult] = None
        self._nav_stack: List[str] = []
        self._has_gemini_key = False

        self._build_ui()
        self.apply_theme(theme)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)

        self._card = QWidget(self)
        self._card.setObjectName("PopupCard")
        self._card.setFixedWidth(self._card_width)

        shadow = QGraphicsDropShadowEffect(self._card)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(0, 0, 0, 125))
        self._card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(self._card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)

        # --- ÜST BAŞLIK ÇUBUĞU (Sürüklenebilir) ---
        self._header = QWidget(self._card)
        self._header.setObjectName("HeaderBar")
        header_v = QVBoxLayout(self._header)
        header_v.setContentsMargins(14, 11, 10, 10)
        header_v.setSpacing(6)

        top_row = QHBoxLayout()
        top_row.setSpacing(6)

        self._back_btn = QPushButton("←")
        self._back_btn.setObjectName("IconBtn")
        self._back_btn.setToolTip("Önceki kelimeye dön")
        self._back_btn.setVisible(False)
        self._back_btn.clicked.connect(self._go_back)
        top_row.addWidget(self._back_btn)

        self._title_lbl = QLabel("LinguaPop")
        self._title_lbl.setObjectName("QueryTitle")
        self._title_lbl.setWordWrap(True)
        self._title_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._title_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        top_row.addWidget(self._title_lbl, 1)

        self._search_toggle_btn = QPushButton("🔍")
        self._search_toggle_btn.setObjectName("IconBtn")
        self._search_toggle_btn.setToolTip("Manuel kelime/ifade ara")
        self._search_toggle_btn.clicked.connect(self._toggle_search_bar)
        top_row.addWidget(self._search_toggle_btn)

        self._bookmark_btn = QPushButton("☆")
        self._bookmark_btn.setObjectName("IconBtn")
        self._bookmark_btn.setToolTip("Kelime Defterine Kaydet")
        self._bookmark_btn.clicked.connect(self._on_bookmark_clicked)
        top_row.addWidget(self._bookmark_btn)

        self._copy_btn = QPushButton("📋")
        self._copy_btn.setObjectName("IconBtn")
        self._copy_btn.setToolTip("Türkçe çeviriyi kopyala")
        self._copy_btn.clicked.connect(self._on_copy_clicked)
        top_row.addWidget(self._copy_btn)

        self._pin_btn = QPushButton("📌")
        self._pin_btn.setObjectName("IconBtn")
        self._pin_btn.setToolTip("Pencereyi sabitle (dışarı tıklanınca kapanmasın)")
        self._pin_btn.clicked.connect(self._toggle_pin)
        top_row.addWidget(self._pin_btn)

        self._close_btn = QPushButton("✕")
        self._close_btn.setObjectName("IconBtn")
        self._close_btn.setToolTip("Kapat (Esc)")
        self._close_btn.clicked.connect(self.hide)
        top_row.addWidget(self._close_btn)

        header_v.addLayout(top_row)

        # İkinci satır: Tür etiketi + IPA fonetik + US/UK telaffuz butonları
        self._meta_row_widget = QWidget(self._header)
        meta_row = QHBoxLayout(self._meta_row_widget)
        meta_row.setContentsMargins(0, 0, 0, 0)
        meta_row.setSpacing(8)

        self._kind_badge = QLabel("Kelime")
        self._kind_badge.setObjectName("KindBadge")
        meta_row.addWidget(self._kind_badge)

        self._phonetic_lbl = QLabel("")
        self._phonetic_lbl.setObjectName("PhoneticLabel")
        self._phonetic_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        meta_row.addWidget(self._phonetic_lbl)

        meta_row.addStretch(1)

        self._audio_us_btn = QPushButton("🔊 Dinle")
        self._audio_us_btn.setObjectName("AudioBtn")
        self._audio_us_btn.setToolTip("Amerikan telaffuzunu dinle")
        self._audio_us_btn.clicked.connect(lambda: self._emit_audio("us"))
        meta_row.addWidget(self._audio_us_btn)

        self._audio_uk_btn = QPushButton("🔊 UK")
        self._audio_uk_btn.setObjectName("AudioBtn")
        self._audio_uk_btn.setToolTip("İngiliz telaffuzunu dinle")
        self._audio_uk_btn.setVisible(False)
        self._audio_uk_btn.clicked.connect(lambda: self._emit_audio("uk"))
        meta_row.addWidget(self._audio_uk_btn)

        header_v.addWidget(self._meta_row_widget)

        # İsteğe bağlı manuel arama çubuğu
        self._search_bar = QWidget(self._header)
        sb_layout = QHBoxLayout(self._search_bar)
        sb_layout.setContentsMargins(0, 4, 0, 0)
        sb_layout.setSpacing(6)

        self._search_input = QLineEdit()
        self._search_input.setObjectName("QuickSearchInput")
        self._search_input.setPlaceholderText("İngilizce kelime veya ifade yazın + Enter...")
        self._search_input.returnPressed.connect(self._submit_manual_search)
        sb_layout.addWidget(self._search_input, 1)

        search_go = QPushButton("Ara")
        search_go.setObjectName("PrimaryBtn")
        search_go.clicked.connect(self._submit_manual_search)
        sb_layout.addWidget(search_go)

        self._search_bar.setVisible(False)
        header_v.addWidget(self._search_bar)

        card_layout.addWidget(self._header)

        # --- KAYDIRILABİLİR İÇERİK ALANI ---
        self._scroll = QScrollArea(self._card)
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)

        self._body_container = QWidget()
        self._body_layout = QVBoxLayout(self._body_container)
        self._body_layout.setContentsMargins(14, 12, 14, 12)
        self._body_layout.setSpacing(10)
        self._scroll.setWidget(self._body_container)

        card_layout.addWidget(self._scroll, 1)

        # --- ALT BİLGİ ÇUBUĞU ---
        self._footer = QWidget(self._card)
        self._footer.setObjectName("FooterBar")
        footer_h = QHBoxLayout(self._footer)
        footer_h.setContentsMargins(14, 7, 12, 7)
        footer_h.setSpacing(8)

        self._source_lbl = QLabel("Hazır")
        self._source_lbl.setObjectName("MutedText")
        footer_h.addWidget(self._source_lbl, 1)

        vocab_btn = QPushButton("📚 Defter")
        vocab_btn.setObjectName("IconBtn")
        vocab_btn.setToolTip("Kelime Defteri ve Geçmiş")
        vocab_btn.clicked.connect(self.open_vocab_requested.emit)
        footer_h.addWidget(vocab_btn)

        settings_btn = QPushButton("⚙️")
        settings_btn.setObjectName("IconBtn")
        settings_btn.setToolTip("Ayarlar")
        settings_btn.clicked.connect(self.open_settings_requested.emit)
        footer_h.addWidget(settings_btn)

        card_layout.addWidget(self._footer)

        outer.addWidget(self._card)

        self._fade_anim = QPropertyAnimation(self, b"windowOpacity")
        self._fade_anim.setDuration(130)

    def apply_theme(self, theme: str) -> None:
        self._theme = theme
        self.setStyleSheet(build_popup_stylesheet(theme))
        if self._current_result is not None:
            self.show_result(
                self._current_result,
                is_saved=self._bookmark_btn.property("active") == "true",
                has_gemini_key=self._has_gemini_key,
                reposition=False,
            )

    def set_has_gemini_key(self, has_key: bool) -> None:
        self._has_gemini_key = has_key

    def show_loading(self, query: str, anchor: Optional[QPoint] = None, push_nav: bool = False) -> None:
        """Anında yükleniyor durumunu gösterir (~20ms)."""
        if push_nav and self._current_result and self._current_result.query:
            if self._current_result.query.lower() != query.lower():
                self._nav_stack.append(self._current_result.query)
        elif anchor is not None and not push_nav:
            self._nav_stack.clear()

        self._back_btn.setVisible(bool(self._nav_stack))
        self._search_bar.setVisible(False)
        self._meta_row_widget.setVisible(False)
        self._title_lbl.setText(query if len(query) <= 72 else query[:69] + "...")
        self._source_lbl.setText("Ücretsiz API'lerden getiriliyor...")

        self._clear_body()
        loading_lbl = QLabel("⏳  Çeviri, bağlam açıklaması ve telaffuz yükleniyor...")
        loading_lbl.setObjectName("SubtleText")
        loading_lbl.setWordWrap(True)
        self._body_layout.addWidget(loading_lbl)
        self._body_layout.addStretch(1)

        self._present_window(anchor=anchor, compact_height=180)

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
        self._title_lbl.setText("LinguaPop Hazır! ✨" if is_startup else "LinguaPop — Hızlı Arama")
        self._meta_row_widget.setVisible(False)
        self._search_bar.setVisible(True)
        self._search_input.clear()

        if is_startup and hotkey_label:
            self._source_lbl.setText(f"Sistem tepsisinde çalışıyor · Kısayol: {hotkey_label}")
        else:
            self._source_lbl.setText("Herhangi bir yerde metin seçip kısayola basabilirsiniz")

        self._clear_body()
        if is_startup:
            hk_text = hotkey_label or "Ctrl+Shift+D"
            tip = QLabel(
                f"Tarayıcı, PDF veya herhangi bir uygulamada İngilizce metin seçip "
                f"<b>{html.escape(hk_text)}</b> tuşlarına basmanız yeterli.\n"
                "Bu pencereyi kapatsanız bile uygulama sağ alttaki sistem tepsisinde (L) çalışmaya devam eder."
            )
            tip.setTextFormat(Qt.TextFormat.RichText)
            tip.setObjectName("BodyText")
            tip.setWordWrap(True)
            self._body_layout.addWidget(tip)

            self._add_section_title("HEMEN DENE")
            demo_row = QWidget()
            flow = FlowLayout(demo_row, h_spacing=6, v_spacing=6)
            flow.setContentsMargins(0, 0, 0, 0)
            for sample in ("ephemeral", "break the ice", "ubiquitous"):
                btn = QPushButton(f"🔎 {sample}")
                btn.setObjectName("ChipBtn")
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(lambda _c=False, w=sample: self.lookup_requested.emit(w))
                flow.addWidget(btn)
            self._body_layout.addWidget(demo_row)
        else:
            tip = QLabel(
                "Aramak istediğiniz İngilizce kelime, deyim veya cümleyi yukarıya yazıp Enter'a basın."
            )
            tip.setObjectName("SubtleText")
            tip.setWordWrap(True)
            self._body_layout.addWidget(tip)

        hint = (clipboard_hint or "").strip()
        if hint and len(hint) <= 120:
            preview = hint if len(hint) <= 44 else hint[:41] + "..."
            btn = QPushButton(f"📋 Panodakini ara: {preview}")
            btn.setObjectName("ChipBtn")
            btn.clicked.connect(lambda: self.lookup_requested.emit(hint))
            self._body_layout.addWidget(btn)

        self._body_layout.addStretch(1)
        self._present_window(anchor=anchor, compact_height=295 if is_startup else 225)
        self._search_input.setFocus()

    def show_result(
        self,
        result: LookupResult,
        is_saved: bool = False,
        has_gemini_key: bool = False,
        reposition: bool = False,
        anchor: Optional[QPoint] = None,
    ) -> None:
        """Birleşik sözlük, bağlam açıklaması, örnekler ve telaffuz sonucunu pop-up'ta çizer."""
        self._current_result = result
        self._has_gemini_key = has_gemini_key
        palette = get_palette(self._theme)

        self._back_btn.setVisible(bool(self._nav_stack))
        self._search_bar.setVisible(False)
        self._title_lbl.setText(result.query or "Sonuç")

        # Üst meta satırı (tür, fonetik, US/UK ses butonları)
        self._meta_row_widget.setVisible(bool(result.query and not result.error))
        self._kind_badge.setText(KIND_LABELS.get(result.kind, "Metin"))
        self._phonetic_lbl.setText(result.phonetic or "")
        self._phonetic_lbl.setVisible(bool(result.phonetic))

        if result.audio_us and result.audio_uk:
            self._audio_us_btn.setText("🔊 US")
            self._audio_uk_btn.setText("🔊 UK")
            self._audio_uk_btn.setVisible(True)
        else:
            self._audio_us_btn.setText("🔊 Telaffuz")
            self._audio_uk_btn.setVisible(False)

        self.set_bookmark_state(is_saved)
        self._clear_body()

        if result.error:
            err = QLabel(f"⚠️  {result.error}")
            err.setObjectName("ErrorText")
            err.setWordWrap(True)
            self._body_layout.addWidget(err)
            self._body_layout.addStretch(1)
            self._source_lbl.setText("Bağlantı hatası")
            self._present_window(anchor=anchor if reposition else None, compact_height=190)
            return

        # 1. ANA TÜRKÇE ÇEVİRİ KARTI (Hero Box)
        if result.primary_translation:
            hero = QFrame()
            hero.setObjectName("HeroBox")
            hero_l = QVBoxLayout(hero)
            hero_l.setContentsMargins(12, 10, 12, 10)
            hero_l.setSpacing(2)

            hero_lbl = QLabel(result.primary_translation)
            hero_lbl.setObjectName("HeroTranslation")
            hero_lbl.setWordWrap(True)
            hero_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            hero_l.addWidget(hero_lbl)

            self._body_layout.addWidget(hero)

        # 2. SÖZCÜK TÜRLERİNE GÖRE ANLAMLAR VE NÜANSLAR
        if result.meanings_by_pos:
            self._add_section_title("ANLAMLAR & NÜANSLAR")
            for pos_group in result.meanings_by_pos[:4]:
                pos_card = QFrame()
                pos_card.setObjectName("ContextCard")
                pl = QVBoxLayout(pos_card)
                pl.setContentsMargins(10, 8, 10, 8)
                pl.setSpacing(5)

                pill_row = QHBoxLayout()
                pill = QLabel(pos_group.pos_tr)
                pill.setObjectName("PosPill")
                pill_row.addWidget(pill)
                pill_row.addStretch(1)
                pl.addLayout(pill_row)

                for item in pos_group.items[:4]:
                    if item.nuances_en:
                        nuance_str = ", ".join(item.nuances_en[:3])
                        line_html = (
                            f"<b>{html.escape(item.term_tr)}</b> "
                            f'<span style="color:{palette["text_secondary"]};">({html.escape(nuance_str)})</span>'
                        )
                    else:
                        line_html = f"<b>{html.escape(item.term_tr)}</b>"

                    lbl = QLabel(line_html)
                    lbl.setObjectName("BodyText")
                    lbl.setWordWrap(True)
                    lbl.setTextFormat(Qt.TextFormat.RichText)
                    lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    pl.addWidget(lbl)

                self._body_layout.addWidget(pos_card)

        # 3. BAĞLAM & KULLANIM AÇIKLAMASI
        if result.context_notes:
            self._add_section_title("BAĞLAM & KULLANIM AÇIKLAMASI")
            for note in result.context_notes[:3]:
                card = QFrame()
                card.setObjectName("ContextCard")
                cl = QVBoxLayout(card)
                cl.setContentsMargins(10, 9, 10, 9)
                cl.setSpacing(5)

                top_h = QHBoxLayout()
                pos_lbl = QLabel(note.pos_tr)
                pos_lbl.setObjectName("PosPill")
                top_h.addWidget(pos_lbl)
                top_h.addStretch(1)
                cl.addLayout(top_h)

                if note.definition_tr:
                    tr_def = QLabel(note.definition_tr)
                    tr_def.setObjectName("BodyText")
                    tr_def.setWordWrap(True)
                    tr_def.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    cl.addWidget(tr_def)

                if note.definition_en:
                    en_def = QLabel(note.definition_en)
                    en_def.setObjectName("SubtleText" if note.definition_tr else "BodyText")
                    en_def.setWordWrap(True)
                    en_def.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    cl.addWidget(en_def)

                if note.example_en:
                    ex_html = (
                        f'“{_highlight_query_html(note.example_en, result.query, palette["cyan"])}”'
                    )
                    ex_en_lbl = QLabel(ex_html)
                    ex_en_lbl.setObjectName("BodyText")
                    ex_en_lbl.setWordWrap(True)
                    ex_en_lbl.setTextFormat(Qt.TextFormat.RichText)
                    ex_en_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    cl.addWidget(ex_en_lbl)

                    if note.example_tr:
                        ex_tr_lbl = QLabel(f"↳ {note.example_tr}")
                        ex_tr_lbl.setObjectName("SubtleText")
                        ex_tr_lbl.setWordWrap(True)
                        ex_tr_lbl.setTextInteractionFlags(
                            Qt.TextInteractionFlag.TextSelectableByMouse
                        )
                        cl.addWidget(ex_tr_lbl)

                self._body_layout.addWidget(card)

        # 4. EK ÖRNEK CÜMLELER
        if result.examples:
            self._add_section_title("ÖRNEK CÜMLELER")
            ex_card = QFrame()
            ex_card.setObjectName("ContextCard")
            el = QVBoxLayout(ex_card)
            el.setContentsMargins(10, 8, 10, 8)
            el.setSpacing(6)

            for ex in result.examples[:3]:
                en_html = f'• {_highlight_query_html(ex.en, result.query, palette["cyan"])}'
                en_lbl = QLabel(en_html)
                en_lbl.setObjectName("BodyText")
                en_lbl.setWordWrap(True)
                en_lbl.setTextFormat(Qt.TextFormat.RichText)
                en_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                el.addWidget(en_lbl)

                if ex.tr:
                    tr_lbl = QLabel(f"   {ex.tr}")
                    tr_lbl.setObjectName("SubtleText")
                    tr_lbl.setWordWrap(True)
                    tr_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                    el.addWidget(tr_lbl)

            self._body_layout.addWidget(ex_card)

        # 5. EŞ ANLAMLILAR (Tıklanabilir chip'ler)
        if result.synonyms:
            self._add_section_title("EŞ ANLAMLILAR (tıklayıp bak)")
            chips_widget = QWidget()
            flow = FlowLayout(chips_widget, h_spacing=6, v_spacing=6)
            flow.setContentsMargins(0, 0, 0, 0)
            for syn in result.synonyms[:8]:
                chip = QPushButton(syn)
                chip.setObjectName("ChipBtn")
                chip.setCursor(Qt.CursorShape.PointingHandCursor)
                chip.clicked.connect(lambda _checked=False, w=syn: self._on_synonym_clicked(w))
                flow.addWidget(chip)
            self._body_layout.addWidget(chips_widget)

        # 6. İSTEĞE BAĞLI AI BAĞLAM ANALİZİ
        if result.ai_context:
            self._add_section_title("✨ AI BAĞLAM & DEYİM ANALİZİ")
            ai_card = QFrame()
            ai_card.setObjectName("AiCard")
            al = QVBoxLayout(ai_card)
            al.setContentsMargins(10, 9, 10, 9)
            ai_lbl = QLabel(result.ai_context)
            ai_lbl.setObjectName("BodyText")
            ai_lbl.setWordWrap(True)
            ai_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            al.addWidget(ai_lbl)
            self._body_layout.addWidget(ai_card)
        elif has_gemini_key:
            self._ai_btn = QPushButton("✨ AI ile Bağlam ve Deyim Analizi Yap")
            self._ai_btn.setObjectName("ChipBtn")
            self._ai_btn.clicked.connect(self._on_ai_clicked)
            self._body_layout.addWidget(self._ai_btn)

        self._body_layout.addStretch(1)

        # Alt kaynak bilgisi
        src_parts = list(result.sources)
        if result.from_cache:
            src_parts.append("Önbellek ⚡")
        self._source_lbl.setText(" · ".join(src_parts) if src_parts else "LinguaPop")

        # Dinamik yükseklik hesapla ve pencereyi konumlandır
        self._body_container.adjustSize()
        desired_h = min(
            self._max_height,
            max(220, self._header.sizeHint().height() + self._body_container.sizeHint().height() + self._footer.sizeHint().height() + 36),
        )
        self._present_window(
            anchor=anchor if reposition or not self.isVisible() else None,
            compact_height=desired_h,
        )

    def set_bookmark_state(self, saved: bool) -> None:
        self._bookmark_btn.setText("★" if saved else "☆")
        self._bookmark_btn.setProperty("active", "true" if saved else "false")
        self._bookmark_btn.style().unpolish(self._bookmark_btn)
        self._bookmark_btn.style().polish(self._bookmark_btn)

    def set_audio_busy(self, busy: bool) -> None:
        if busy:
            self._audio_us_btn.setText("🔊 Çalıyor...")
        else:
            if self._current_result and self._current_result.audio_us and self._current_result.audio_uk:
                self._audio_us_btn.setText("🔊 US")
            else:
                self._audio_us_btn.setText("🔊 Telaffuz")

    def _add_section_title(self, text: str) -> None:
        lbl = QLabel(text)
        lbl.setObjectName("SectionTitle")
        self._body_layout.addWidget(lbl)

    def _clear_body(self) -> None:
        while self._body_layout.count():
            item = self._body_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

    def _present_window(self, anchor: Optional[QPoint], compact_height: int) -> None:
        self._card.setFixedHeight(compact_height)
        self.resize(self._card_width + 24, compact_height + 24)

        if anchor is not None or not self.isVisible():
            pos = anchor if anchor is not None else QCursor.pos()
            self._position_near(pos)

        self._last_shown_at = time.monotonic()
        self.setWindowOpacity(1.0)
        self.show()
        self.raise_()
        self.activateWindow()

    def _position_near(self, cursor_pos: QPoint) -> None:
        """Pop-up'ı çoklu monitörde bile ekran dışına taşmadan imlecin hemen yanına yerleştirir."""
        screen = QGuiApplication.screenAt(cursor_pos) or QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else QRect(0, 0, 1920, 1080)

        w = self.width()
        h = self.height()

        # İmlecin biraz sağ-altında aç; sığmazsa sola veya yukarı al
        x = cursor_pos.x() + 14
        y = cursor_pos.y() + 20

        if x + w > avail.right() - 8:
            x = cursor_pos.x() - w - 10
        if y + h > avail.bottom() - 8:
            y = cursor_pos.y() - h - 14

        x = max(avail.left() + 6, min(x, avail.right() - w - 6))
        y = max(avail.top() + 6, min(y, avail.bottom() - h - 6))
        self.move(x, y)

    # --- ETKİLEŞİM YÖNETİCİLERİ ---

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
            self._copy_btn.setText("✓")
            QTimer.singleShot(1100, lambda: self._copy_btn.setText("📋"))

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
                self._ai_btn.setText("⏳ AI bağlam analizi hazırlanıyor...")
            self.ai_explain_requested.emit(self._current_result)

    def _toggle_pin(self) -> None:
        self._pinned = not self._pinned
        self._pin_btn.setProperty("pinned", "true" if self._pinned else "false")
        self._pin_btn.style().unpolish(self._pin_btn)
        self._pin_btn.style().polish(self._pin_btn)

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
            local_pos = event.position().toPoint()
            if self._header.geometry().contains(self._card.mapFromParent(local_pos)):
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
