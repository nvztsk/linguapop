"""Yapılandırma ve Win32 kısayol ayrıştırıcı birim testleri."""

import tempfile
import unittest
from pathlib import Path

from linguapop.config import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    AppConfig,
    load_config,
    normalize_hotkey,
    parse_hotkey,
    save_config,
)


class TestConfig(unittest.TestCase):
    def test_parse_standard_hotkey(self):
        mods, vk = parse_hotkey("Ctrl+Shift+D")
        self.assertEqual(mods, MOD_CONTROL | MOD_SHIFT)
        self.assertEqual(vk, ord("D"))

    def test_parse_alt_hotkey_case_insensitive(self):
        mods, vk = parse_hotkey(" alt + q ")
        self.assertEqual(mods, MOD_ALT)
        self.assertEqual(vk, ord("Q"))
        self.assertEqual(normalize_hotkey(" alt + q "), "Alt+Q")

    def test_function_key_allowed_without_modifier(self):
        mods, vk = parse_hotkey("F2")
        self.assertEqual(mods, 0)
        self.assertEqual(vk, 0x71)

    def test_letter_without_modifier_rejected(self):
        with self.assertRaises(ValueError):
            parse_hotkey("D")

    def test_invalid_key_rejected(self):
        with self.assertRaises(ValueError):
            parse_hotkey("Ctrl+UNKNOWNKEY")

    def test_save_and_load_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "config.json"
            cfg = AppConfig(
                hotkey="Alt+Q",
                theme="light",
                auto_play_audio=True,
                preferred_accent="uk",
            )
            save_config(cfg, cfg_path)
            loaded = load_config(cfg_path)
            self.assertEqual(loaded.hotkey, "Alt+Q")
            self.assertEqual(loaded.theme, "light")
            self.assertTrue(loaded.auto_play_audio)
            self.assertEqual(loaded.preferred_accent, "uk")


if __name__ == "__main__":
    unittest.main()
