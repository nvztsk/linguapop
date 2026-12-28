"""Saf Python ctypes ile yerel Windows entegrasyonu (Global Hotkey, SendInput Ctrl+C, Başlangıç).

Harici C++ eklentisi, pywin32 veya düşük seviye keylogger hook'u gerektirmez.
Antivirüs yanlış pozitiflerine yol açmayan resmi Win32 RegisterHotKey API'sini kullanır.
"""

from __future__ import annotations

import ctypes
import sys
import time
from typing import Optional

from .config import MOD_NOREPEAT, parse_hotkey

IS_WINDOWS = sys.platform == "win32"

WM_HOTKEY = 0x0312
HOTKEY_ID = 0x4C50  # 'LP'

# Sanal tuş kodları
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12  # Alt
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1
VK_LCONTROL = 0xA2
VK_RCONTROL = 0xA3
VK_LMENU = 0xA4
VK_RMENU = 0xA5
VK_LWIN = 0x5B
VK_RWIN = 0x5C
VK_C = 0x43

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002

if IS_WINDOWS:
    from ctypes import wintypes

    ULONG_PTR = ctypes.c_uint64 if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_uint32

    class MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class HARDWAREINPUT(ctypes.Structure):
        _fields_ = [
            ("uMsg", wintypes.DWORD),
            ("wParamL", wintypes.WORD),
            ("wParamH", wintypes.WORD),
        ]

    class _INPUT_UNION(ctypes.Union):
        _fields_ = [
            ("mi", MOUSEINPUT),
            ("ki", KEYBDINPUT),
            ("hi", HARDWAREINPUT),
        ]

    class INPUT(ctypes.Structure):
        _anonymous_ = ("_union",)
        _fields_ = [
            ("type", wintypes.DWORD),
            ("_union", _INPUT_UNION),
        ]

    _user32 = ctypes.WinDLL("user32", use_last_error=True)

    _user32.RegisterHotKey.argtypes = [
        wintypes.HWND,
        ctypes.c_int,
        wintypes.UINT,
        wintypes.UINT,
    ]
    _user32.RegisterHotKey.restype = wintypes.BOOL

    _user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.UnregisterHotKey.restype = wintypes.BOOL

    _user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
    _user32.SendInput.restype = wintypes.UINT

    _user32.GetClipboardSequenceNumber.argtypes = []
    _user32.GetClipboardSequenceNumber.restype = wintypes.DWORD

    _user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    _user32.GetAsyncKeyState.restype = ctypes.c_short


def _make_key_input(vk: int, key_up: bool = False) -> "INPUT":
    flags = KEYEVENTF_KEYUP if key_up else 0
    return INPUT(
        type=INPUT_KEYBOARD,
        ki=KEYBDINPUT(wVk=vk, wScan=0, dwFlags=flags, time=0, dwExtraInfo=0),
    )


def register_global_hotkey(hotkey_str: str, hwnd: int = 0) -> tuple[bool, int, str]:
    """Win32 RegisterHotKey ile sistem genelinde kısayol kaydeder.

    Dönüş: (başarılı_mı, trigger_vk, hata_mesajı)
    """
    try:
        mods, vk = parse_hotkey(hotkey_str)
    except ValueError as exc:
        return False, 0, str(exc)

    if not IS_WINDOWS:
        return True, vk, ""

    # Önce eski kaydı temizle
    _user32.UnregisterHotKey(hwnd, HOTKEY_ID)
    ok = bool(_user32.RegisterHotKey(hwnd, HOTKEY_ID, mods | MOD_NOREPEAT, vk))
    if not ok:
        err = ctypes.get_last_error()
        return (
            False,
            vk,
            f"'{hotkey_str}' kısayolu başka bir uygulama tarafından kullanılıyor olabilir (Hata {err}).",
        )
    return True, vk, ""


def unregister_global_hotkey(hwnd: int = 0) -> None:
    if IS_WINDOWS:
        _user32.UnregisterHotKey(hwnd, HOTKEY_ID)


def is_wm_hotkey_message(msg_ptr: int, expected_id: int = HOTKEY_ID) -> bool:
    """Qt nativeEventFilter'dan gelen Windows MSG yapısının bizim hotkey'imiz olup olmadığını kontrol eder."""
    if not IS_WINDOWS or not msg_ptr:
        return False
    msg = wintypes.MSG.from_address(msg_ptr)
    return msg.message == WM_HOTKEY and msg.wParam == expected_id


def get_clipboard_sequence_number() -> int:
    """Pano her değiştiğinde artan Win32 sayaç değerini döner."""
    if not IS_WINDOWS:
        return 0
    return int(_user32.GetClipboardSequenceNumber())


def trigger_copy_from_active_window(trigger_vk: int = 0) -> None:
    """Aktif penceredeki seçili metni panoya kopyalamak için güvenli Ctrl+C gönderir.

    Kritik ayrıntı: Kullanıcı Ctrl+Shift+D bastığında Shift ve D tuşları hala fiziksel
    olarak basılı olabilir. Önce basılı modifier tuşlarına KEYUP gönderip ardından temiz
    bir Ctrl+C dizisi yollamak Chrome, Edge, Adobe Acrobat ve Word'de kusursuz çalışır.
    """
    if not IS_WINDOWS:
        return

    # 1. Önce basılı olabilecek Shift / Alt / Win / tetikleyici tuşları bırak
    release_vks = [
        VK_SHIFT,
        VK_LSHIFT,
        VK_RSHIFT,
        VK_MENU,
        VK_LMENU,
        VK_RMENU,
        VK_LWIN,
        VK_RWIN,
    ]
    if trigger_vk and trigger_vk not in release_vks and trigger_vk != VK_CONTROL:
        release_vks.append(trigger_vk)

    release_events = [_make_key_input(vk, key_up=True) for vk in release_vks]
    if release_events:
        arr = (INPUT * len(release_events))(*release_events)
        _user32.SendInput(len(release_events), arr, ctypes.sizeof(INPUT))

    time.sleep(0.025)

    # 2. Temiz Ctrl+C gönder
    copy_events = [
        _make_key_input(VK_CONTROL, key_up=False),
        _make_key_input(VK_C, key_up=False),
        _make_key_input(VK_C, key_up=True),
        _make_key_input(VK_CONTROL, key_up=True),
    ]
    arr_copy = (INPUT * len(copy_events))(*copy_events)
    _user32.SendInput(len(copy_events), arr_copy, ctypes.sizeof(INPUT))


def set_windows_startup(enabled: bool, command: Optional[str] = None) -> tuple[bool, str]:
    """Windows açılışında otomatik başlatma ayarını HKCU Run anahtarına yazar/siler."""
    if not IS_WINDOWS:
        return False, "Otomatik başlatma yalnızca Windows üzerinde desteklenir."

    try:
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\Run"
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE
        ) as reg_key:
            if enabled:
                if not command:
                    if getattr(sys, "frozen", False):
                        command = f'"{sys.executable}" --background'
                    else:
                        pythonw = sys.executable.replace("python.exe", "pythonw.exe")
                        entry_script = str(
                            __import__("pathlib").Path(__file__).resolve().parent.parent / "run.py"
                        )
                        command = f'"{pythonw}" "{entry_script}" --background'
                winreg.SetValueEx(reg_key, "LinguaPop", 0, winreg.REG_SZ, command)
            else:
                try:
                    winreg.DeleteValue(reg_key, "LinguaPop")
                except FileNotFoundError:
                    pass
        return True, ""
    except Exception as exc:
        return False, f"Başlangıç ayarı güncellenemedi: {exc}"
