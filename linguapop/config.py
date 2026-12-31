"""Uygulama yapılandırma yönetimi ve kısayol ayrıştırıcı."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Tuple

APP_DIR = Path.home() / ".linguapop"
CONFIG_PATH = APP_DIR / "config.json"
DB_PATH = APP_DIR / "linguapop.db"
AUDIO_CACHE_DIR = APP_DIR / "audio_cache"

# Popüler kısayol önayarları (Windows uyumlu)
HOTKEY_PRESETS = [
    "Ctrl+Shift+D",
    "Alt+Q",
    "Ctrl+Alt+D",
    "Ctrl+Shift+T",
    "Alt+D",
    "F2",
]

# Win32 sanal tuş kodları (Virtual-Key Codes)
VK_MAP = {
    **{chr(c): c for c in range(ord("A"), ord("Z") + 1)},
    **{str(d): ord(str(d)) for d in range(0, 10)},
    **{f"F{i}": 0x6F + i for i in range(1, 13)},
    "SPACE": 0x20,
    "TAB": 0x09,
    "RETURN": 0x0D,
    "ENTER": 0x0D,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "INSERT": 0x2D,
    "DELETE": 0x2E,
    "HOME": 0x24,
    "END": 0x23,
    "PGUP": 0x21,
    "PGDN": 0x22,
}

# Win32 RegisterHotKey modifier sabitleri
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000


@dataclass
class AppConfig:
    """Kalıcı kullanıcı ayarları."""

    hotkey: str = "Ctrl+Shift+D"
    theme: str = "dark"  # "dark" veya "light"
    source_lang: str = "en"
    target_lang: str = "tr"
    auto_play_audio: bool = False
    preferred_accent: str = "us"  # "us" veya "uk"
    restore_clipboard: bool = True
    start_with_windows: bool = False
    popup_width: int = 445
    popup_max_height: int = 530
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    auto_ai_for_phrases: bool = False
    auto_check_updates: bool = True
    cache_ttl_days: int = 30

    def ensure_dirs(self) -> None:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        AUDIO_CACHE_DIR.mkdir(parents=True, exist_ok=True)


def parse_hotkey(hotkey_str: str) -> Tuple[int, int]:
    """'Ctrl+Shift+D' gibi bir kısayolu (modifiers_mask, virtual_key) ikilisine çevirir.

    Geçersiz formatta ValueError fırlatır.
    """
    if not hotkey_str or not hotkey_str.strip():
        raise ValueError("Kısayol boş olamaz.")

    parts = [p.strip().upper() for p in hotkey_str.split("+") if p.strip()]
    if not parts:
        raise ValueError("Geçersiz kısayol formatı.")

    modifiers = 0
    key_token = None

    for part in parts:
        if part in ("CTRL", "CONTROL"):
            modifiers |= MOD_CONTROL
        elif part == "ALT":
            modifiers |= MOD_ALT
        elif part == "SHIFT":
            modifiers |= MOD_SHIFT
        elif part in ("WIN", "META", "SUPER"):
            modifiers |= MOD_WIN
        else:
            if key_token is not None:
                raise ValueError(f"Birden fazla ana tuş belirtilemez: {hotkey_str}")
            key_token = part

    if key_token is None or key_token not in VK_MAP:
        raise ValueError(f"Desteklenmeyen tuş: {key_token or hotkey_str}")

    # F1-F12 dışındaki tuşlar için en az bir modifier (Ctrl/Alt/Shift/Win) zorunlu olsun
    is_function_key = key_token.startswith("F") and key_token[1:].isdigit()
    if modifiers == 0 and not is_function_key:
        raise ValueError("Harf/rakam tuşları için en az bir Ctrl, Alt veya Shift tuşu gereklidir.")

    return modifiers, VK_MAP[key_token]


def normalize_hotkey(hotkey_str: str) -> str:
    """Kısayol metnini tutarlı biçime (örn. 'Ctrl+Shift+D') dönüştürür."""
    mods, vk = parse_hotkey(hotkey_str)
    tokens = []
    if mods & MOD_CONTROL:
        tokens.append("Ctrl")
    if mods & MOD_ALT:
        tokens.append("Alt")
    if mods & MOD_SHIFT:
        tokens.append("Shift")
    if mods & MOD_WIN:
        tokens.append("Win")

    key_name = next(k for k, v in VK_MAP.items() if v == vk)
    tokens.append(key_name)
    return "+".join(tokens)


def load_config(path: Path = CONFIG_PATH) -> AppConfig:
    """Diskten yapılandırmayı yükler; yoksa veya bozuksa varsayılanları döner."""
    cfg = AppConfig()
    if not path.exists():
        return cfg

    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return cfg
        valid_fields = set(AppConfig.__dataclass_fields__.keys())
        filtered = {k: v for k, v in raw.items() if k in valid_fields}
        cfg = AppConfig(**filtered)
        # Kısayolun geçerli olduğundan emin ol
        cfg.hotkey = normalize_hotkey(cfg.hotkey)
    except Exception:
        return AppConfig()

    return cfg


def save_config(cfg: AppConfig, path: Path = CONFIG_PATH) -> None:
    """Yapılandırmayı diske JSON olarak kaydeder."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = asdict(cfg)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
