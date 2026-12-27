"""LinguaPop modern Koyu (Dark) ve Açık (Light) Qt stil şablonları."""

from __future__ import annotations

DARK_PALETTE = {
    "bg_card": "#131722",
    "bg_surface": "#1B2130",
    "bg_elevated": "#232B3E",
    "bg_hero": "#1A2438",
    "border": "#2B354C",
    "border_subtle": "#222A3D",
    "text_primary": "#F1F5F9",
    "text_secondary": "#94A3B8",
    "text_muted": "#64748B",
    "accent": "#6366F1",
    "accent_hover": "#818CF8",
    "accent_soft": "#242A4A",
    "cyan": "#38BDF8",
    "gold": "#FBBF24",
    "green": "#34D399",
    "danger": "#F87171",
    "chip_bg": "#1F293D",
    "chip_hover": "#2B3854",
}

LIGHT_PALETTE = {
    "bg_card": "#FFFFFF",
    "bg_surface": "#F8FAFC",
    "bg_elevated": "#F1F5F9",
    "bg_hero": "#EEF2FF",
    "border": "#CBD5E1",
    "border_subtle": "#E2E8F0",
    "text_primary": "#0F172A",
    "text_secondary": "#475569",
    "text_muted": "#64748B",
    "accent": "#4F46E5",
    "accent_hover": "#6366F1",
    "accent_soft": "#E0E7FF",
    "cyan": "#0284C7",
    "gold": "#D97706",
    "green": "#059669",
    "danger": "#DC2626",
    "chip_bg": "#F1F5F9",
    "chip_hover": "#E2E8F0",
}


def get_palette(theme: str = "dark") -> dict[str, str]:
    return LIGHT_PALETTE if (theme or "").lower() == "light" else DARK_PALETTE


def build_popup_stylesheet(theme: str = "dark") -> str:
    p = get_palette(theme)
    return f"""
    QWidget#PopupCard {{
        background-color: {p['bg_card']};
        border: 1px solid {p['border']};
        border-radius: 14px;
        color: {p['text_primary']};
        font-family: 'Segoe UI Variable', 'Segoe UI', 'Inter', sans-serif;
    }}
    QWidget#HeaderBar {{
        background-color: {p['bg_surface']};
        border-top-left-radius: 13px;
        border-top-right-radius: 13px;
        border-bottom: 1px solid {p['border_subtle']};
    }}
    QWidget#FooterBar {{
        background-color: {p['bg_surface']};
        border-bottom-left-radius: 13px;
        border-bottom-right-radius: 13px;
        border-top: 1px solid {p['border_subtle']};
    }}
    QLabel#QueryTitle {{
        color: {p['text_primary']};
        font-size: 16px;
        font-weight: 700;
    }}
    QLabel#PhoneticLabel {{
        color: {p['cyan']};
        font-size: 12px;
        font-family: 'Segoe UI', 'Lucida Sans Unicode', sans-serif;
    }}
    QLabel#KindBadge {{
        background-color: {p['accent_soft']};
        color: {p['accent_hover']};
        border-radius: 8px;
        padding: 2px 8px;
        font-size: 10px;
        font-weight: 600;
    }}
    QFrame#HeroBox {{
        background-color: {p['bg_hero']};
        border: 1px solid {p['border']};
        border-left: 3px solid {p['accent']};
        border-radius: 10px;
    }}
    QLabel#HeroTranslation {{
        color: {p['text_primary']};
        font-size: 15px;
        font-weight: 600;
    }}
    QLabel#SectionTitle {{
        color: {p['text_muted']};
        font-size: 10px;
        font-weight: 700;
        letter-spacing: 0.8px;
    }}
    QFrame#ContextCard {{
        background-color: {p['bg_surface']};
        border: 1px solid {p['border_subtle']};
        border-radius: 10px;
    }}
    QFrame#AiCard {{
        background-color: {p['bg_hero']};
        border: 1px solid {p['accent']};
        border-radius: 10px;
    }}
    QLabel#PosPill {{
        background-color: {p['accent_soft']};
        color: {p['accent_hover']};
        border-radius: 6px;
        padding: 1px 7px;
        font-size: 11px;
        font-weight: 600;
    }}
    QLabel#BodyText {{
        color: {p['text_primary']};
        font-size: 12.5px;
    }}
    QLabel#SubtleText {{
        color: {p['text_secondary']};
        font-size: 11.5px;
    }}
    QLabel#MutedText {{
        color: {p['text_muted']};
        font-size: 11px;
    }}
    QLabel#ErrorText {{
        color: {p['danger']};
        font-size: 12.5px;
    }}
    QPushButton#IconBtn {{
        background-color: transparent;
        color: {p['text_secondary']};
        border: none;
        border-radius: 7px;
        padding: 4px 6px;
        font-size: 13px;
        min-width: 26px;
        min-height: 26px;
    }}
    QPushButton#IconBtn:hover {{
        background-color: {p['bg_elevated']};
        color: {p['text_primary']};
    }}
    QPushButton#IconBtn[active="true"] {{
        background-color: {p['accent_soft']};
        color: {p['gold']};
    }}
    QPushButton#IconBtn[pinned="true"] {{
        background-color: {p['accent_soft']};
        color: {p['accent_hover']};
    }}
    QPushButton#AudioBtn {{
        background-color: {p['bg_elevated']};
        color: {p['cyan']};
        border: 1px solid {p['border']};
        border-radius: 8px;
        padding: 3px 9px;
        font-size: 11.5px;
        font-weight: 600;
    }}
    QPushButton#AudioBtn:hover {{
        background-color: {p['accent_soft']};
        border-color: {p['accent']};
        color: {p['text_primary']};
    }}
    QPushButton#ChipBtn {{
        background-color: {p['chip_bg']};
        color: {p['text_primary']};
        border: 1px solid {p['border_subtle']};
        border-radius: 10px;
        padding: 3px 9px;
        font-size: 11.5px;
    }}
    QPushButton#ChipBtn:hover {{
        background-color: {p['chip_hover']};
        border-color: {p['accent']};
    }}
    QPushButton#PrimaryBtn {{
        background-color: {p['accent']};
        color: #FFFFFF;
        border: none;
        border-radius: 8px;
        padding: 6px 12px;
        font-size: 12px;
        font-weight: 600;
    }}
    QPushButton#PrimaryBtn:hover {{
        background-color: {p['accent_hover']};
    }}
    QLineEdit#QuickSearchInput {{
        background-color: {p['bg_elevated']};
        color: {p['text_primary']};
        border: 1px solid {p['border']};
        border-radius: 8px;
        padding: 6px 10px;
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
        width: 7px;
        margin: 4px 2px 4px 0px;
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
        font-family: 'Segoe UI Variable', 'Segoe UI', sans-serif;
        font-size: 13px;
    }}
    QGroupBox {{
        border: 1px solid {p['border']};
        border-radius: 10px;
        margin-top: 12px;
        padding: 12px 10px 10px 10px;
        font-weight: 600;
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
        border-radius: 8px;
        padding: 6px 9px;
    }}
    QLineEdit:focus, QComboBox:focus {{
        border-color: {p['accent']};
    }}
    QListWidget::item {{
        padding: 8px 10px;
        border-radius: 7px;
        margin-bottom: 3px;
    }}
    QListWidget::item:selected {{
        background-color: {p['accent_soft']};
        color: {p['text_primary']};
    }}
    QPushButton {{
        background-color: {p['bg_elevated']};
        color: {p['text_primary']};
        border: 1px solid {p['border']};
        border-radius: 8px;
        padding: 6px 14px;
        font-weight: 500;
    }}
    QPushButton:hover {{
        border-color: {p['accent']};
        background-color: {p['accent_soft']};
    }}
    QPushButton#PrimaryBtn {{
        background-color: {p['accent']};
        color: #FFFFFF;
        border: none;
        font-weight: 600;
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
