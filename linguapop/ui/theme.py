"""LinguaPop Sol Omurga (Marginalia) Koyu ve Açık tema paletleri ile eğlenceli tipografi stilleri."""

from __future__ import annotations

# Windows'ta doğal olarak bulunan samimi, karakterli ve okunaklı font yığını
FONT_DISPLAY = "'Fredoka', 'Nunito', 'Trebuchet MS', 'Candara', 'Segoe UI', sans-serif"
FONT_BODY = "'Nunito', 'Candara', 'Trebuchet MS', 'Segoe UI Variable', 'Segoe UI', sans-serif"
FONT_MONO = "'Cascadia Mono', 'Consolas', monospace"

DARK_PALETTE = {
    "bg_card": "#181715",
    "bg_spine": "#211F1C",
    "bg_surface": "#201E1B",
    "bg_elevated": "#2C2925",
    "border": "#34302B",
    "divider": "#2A2723",
    "text_primary": "#F6F2E9",
    "text_secondary": "#BAB3A6",
    "text_muted": "#80796E",
    "accent": "#E5A93C",
    "accent_hover": "#F1BC58",
    "accent_soft": "rgba(229, 169, 60, 0.16)",
    "accent_ink": "#181613",
    "coral": "#EA6D4A",
    "coral_soft": "rgba(234, 109, 74, 0.16)",
    "sage": "#5EC296",
    "sage_soft": "rgba(94, 194, 150, 0.16)",
    "danger": "#EE6C5B",
}

LIGHT_PALETTE = {
    "bg_card": "#FAF6EE",
    "bg_spine": "#EFE7D8",
    "bg_surface": "#F3ECE0",
    "bg_elevated": "#E6DCC9",
    "border": "#D6CBB8",
    "divider": "#E5DCCB",
    "text_primary": "#1F1C18",
    "text_secondary": "#5D554A",
    "text_muted": "#8D8375",
    "accent": "#D4623C",
    "accent_hover": "#E2744E",
    "accent_soft": "rgba(212, 98, 60, 0.13)",
    "accent_ink": "#FAF6EE",
    "coral": "#C24628",
    "coral_soft": "rgba(194, 70, 40, 0.13)",
    "sage": "#2E8A64",
    "sage_soft": "rgba(46, 138, 100, 0.13)",
    "danger": "#C83E32",
}


def get_palette(theme: str = "dark") -> dict[str, str]:
    return LIGHT_PALETTE if (theme or "").lower() == "light" else DARK_PALETTE


def get_pos_colors(pos_tr: str, theme: str = "dark") -> tuple[str, str]:
    """Sözcük türüne göre sıcak ve neşeli (arka_plan, metin_rengi) çifti döner."""
    p = get_palette(theme)
    key = (pos_tr or "").lower()
    if "fiil" in key:
        return p["coral_soft"], p["coral"]
    if "isim" in key or "zamir" in key:
        return p["sage_soft"], p["sage"]
    return p["accent_soft"], p["accent"]


def build_popup_stylesheet(theme: str = "dark") -> str:
    p = get_palette(theme)
    return f"""
    QWidget#PopupCard {{
        background-color: {p['bg_card']};
        border: 1px solid {p['border']};
        border-radius: 16px;
        color: {p['text_primary']};
        font-family: {FONT_BODY};
    }}
    QWidget#SpineRail {{
        background-color: {p['bg_spine']};
        border-top-left-radius: 15px;
        border-bottom-left-radius: 15px;
        border-right: 1px solid {p['divider']};
    }}
    QWidget#ReadingPane {{
        background-color: transparent;
        border-top-right-radius: 15px;
        border-bottom-right-radius: 15px;
    }}
    QLabel#WordTitle {{
        color: {p['text_primary']};
        font-family: {FONT_DISPLAY};
        font-size: 21px;
        font-weight: 700;
    }}
    QLabel#PhoneticLabel {{
        color: {p['text_muted']};
        font-family: {FONT_MONO};
        font-size: 11.5px;
    }}
    QLabel#PosTag {{
        background-color: {p['accent_soft']};
        color: {p['accent']};
        border-radius: 9px;
        padding: 2px 9px;
        font-family: {FONT_DISPLAY};
        font-size: 11px;
        font-weight: 700;
    }}
    QLabel#MainTranslation {{
        color: {p['text_primary']};
        font-family: {FONT_DISPLAY};
        font-size: 16px;
        font-weight: 700;
    }}
    QFrame#Divider {{
        background-color: {p['divider']};
        max-height: 1px;
        min-height: 1px;
        border: none;
    }}
    QLabel#SectionLabel {{
        color: {p['text_muted']};
        font-family: {FONT_DISPLAY};
        font-size: 10.5px;
        font-weight: 700;
        letter-spacing: 0.6px;
    }}
    QFrame#QuoteBlock {{
        background-color: {p['bg_surface']};
        border: none;
        border-left: 3px solid {p['accent']};
        border-radius: 8px;
    }}
    QFrame#AiBlock {{
        background-color: {p['bg_surface']};
        border: 1px solid {p['border']};
        border-left: 3px solid {p['coral']};
        border-radius: 10px;
    }}
    QLabel#BodyText {{
        color: {p['text_primary']};
        font-family: {FONT_BODY};
        font-size: 13px;
    }}
    QLabel#SubtleText {{
        color: {p['text_secondary']};
        font-family: {FONT_BODY};
        font-size: 12px;
    }}
    QLabel#MutedText {{
        color: {p['text_muted']};
        font-family: {FONT_BODY};
        font-size: 11px;
    }}
    QLabel#ErrorText {{
        color: {p['danger']};
        font-family: {FONT_BODY};
        font-size: 13px;
        font-weight: 600;
    }}
    QPushButton#SpineBtn {{
        background-color: transparent;
        border: none;
        border-radius: 9px;
        min-width: 34px;
        max-width: 34px;
        min-height: 32px;
        max-height: 32px;
    }}
    QPushButton#SpineBtn:hover {{
        background-color: {p['bg_elevated']};
    }}
    QPushButton#SpineBtn[active="true"] {{
        background-color: {p['accent_soft']};
    }}
    QPushButton#AccentPill {{
        background-color: transparent;
        color: {p['accent']};
        border: 1px solid {p['border']};
        border-radius: 7px;
        padding: 1px 0px;
        min-width: 34px;
        max-width: 34px;
        min-height: 20px;
        font-family: {FONT_MONO};
        font-size: 10px;
        font-weight: 700;
    }}
    QPushButton#AccentPill:hover {{
        background-color: {p['accent_soft']};
        border-color: {p['accent']};
    }}
    QPushButton#InlineBtn {{
        background-color: transparent;
        color: {p['text_secondary']};
        border: none;
        border-radius: 7px;
        padding: 3px 6px;
        font-family: {FONT_BODY};
        font-size: 11.5px;
    }}
    QPushButton#InlineBtn:hover {{
        background-color: {p['bg_elevated']};
        color: {p['text_primary']};
    }}
    QPushButton#SynChip {{
        background-color: {p['bg_surface']};
        color: {p['text_primary']};
        border: 1px solid {p['border']};
        border-radius: 11px;
        padding: 3px 10px;
        font-family: {FONT_DISPLAY};
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#SynChip:hover {{
        background-color: {p['accent_soft']};
        border-color: {p['accent']};
        color: {p['accent']};
    }}
    QPushButton#ActionBtn {{
        background-color: {p['accent']};
        color: {p['accent_ink']};
        border: none;
        border-radius: 9px;
        padding: 6px 13px;
        font-family: {FONT_DISPLAY};
        font-size: 12px;
        font-weight: 700;
    }}
    QPushButton#ActionBtn:hover {{
        background-color: {p['accent_hover']};
    }}
    QLineEdit#QuickSearchInput {{
        background-color: {p['bg_surface']};
        color: {p['text_primary']};
        border: 1px solid {p['border']};
        border-radius: 10px;
        padding: 6px 11px;
        font-family: {FONT_BODY};
        font-size: 13px;
    }}
    QLineEdit#QuickSearchInput:focus {{
        border-color: {p['accent']};
    }}
    QScrollArea {{
        background: transparent;
        border: none;
    }}
    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 6px;
        margin: 4px 1px 4px 0px;
    }}
    QScrollBar::handle:vertical {{
        background: {p['border']};
        min-height: 24px;
        border-radius: 3px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {p['text_muted']};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
    """


def build_dialog_stylesheet(theme: str = "dark") -> str:
    p = get_palette(theme)
    return f"""
    QDialog, QMainWindow, QWidget#MainSurface {{
        background-color: {p['bg_card']};
        color: {p['text_primary']};
        font-family: {FONT_BODY};
        font-size: 13px;
    }}
    QGroupBox {{
        border: 1px solid {p['border']};
        border-radius: 12px;
        margin-top: 12px;
        padding: 12px 10px 10px 10px;
        font-family: {FONT_DISPLAY};
        font-weight: 700;
        color: {p['text_secondary']};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 6px;
    }}
    QLineEdit, QComboBox, QListWidget, QTextBrowser {{
        background-color: {p['bg_surface']};
        color: {p['text_primary']};
        border: 1px solid {p['border']};
        border-radius: 9px;
        padding: 6px 10px;
    }}
    QLineEdit:focus, QComboBox:focus {{
        border-color: {p['accent']};
    }}
    QListWidget::item {{
        padding: 8px 10px;
        border-radius: 8px;
        margin-bottom: 3px;
    }}
    QListWidget::item:selected {{
        background-color: {p['accent_soft']};
        color: {p['text_primary']};
    }}
    QPushButton {{
        background-color: {p['bg_surface']};
        color: {p['text_primary']};
        border: 1px solid {p['border']};
        border-radius: 9px;
        padding: 6px 14px;
        font-family: {FONT_DISPLAY};
        font-weight: 600;
    }}
    QPushButton:hover {{
        border-color: {p['accent']};
        background-color: {p['accent_soft']};
    }}
    QPushButton#PrimaryBtn {{
        background-color: {p['accent']};
        color: {p['accent_ink']};
        border: none;
        font-weight: 700;
    }}
    QPushButton#PrimaryBtn:hover {{
        background-color: {p['accent_hover']};
    }}
    QCheckBox {{
        spacing: 8px;
        color: {p['text_primary']};
    }}
    QLabel#HintLabel {{
        color: {p['text_secondary']};
        font-size: 11.5px;
    }}
    """
