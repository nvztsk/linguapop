"""GitHub otomatik güncelleyici birim testleri."""

import io
import json
import shutil
import unittest
import zipfile

from linguapop.updater import (
    UpdateService,
    is_newer_version,
    parse_remote_init,
    parse_version,
)


class TestUpdater(unittest.TestCase):
    def test_version_parsing_and_comparison(self):
        self.assertEqual(parse_version("1.2.0"), (1, 2, 0))
        self.assertEqual(parse_version("v2.0.1"), (2, 0, 1))
        self.assertTrue(is_newer_version("1.2.1", "1.2.0"))
        self.assertTrue(is_newer_version("2.0", "1.9.9"))
        self.assertFalse(is_newer_version("1.2.0", "1.2.0"))
        self.assertFalse(is_newer_version("1.1.9", "1.2.0"))

    def test_parse_remote_init(self):
        src = (
            '__app_name__ = "LinguaPop"\n'
            '__version__ = "1.3.0"\n'
            '__changelog__ = "Yeni özellikler ve hız iyileştirmeleri."\n'
        )
        ver, notes = parse_remote_init(src)
        self.assertEqual(ver, "1.3.0")
        self.assertEqual(notes, "Yeni özellikler ve hız iyileştirmeleri.")

    def test_check_for_updates_detects_newer_version_and_exe_asset(self):
        def fake_get_text(url: str, timeout: float) -> str:
            if "raw.githubusercontent.com" in url:
                return '__version__ = "1.3.0"\n__changelog__ = "Harika yenilik"\n'
            if "releases/latest" in url:
                return json.dumps(
                    {
                        "html_url": "https://github.com/nvztsk/linguapop/releases/tag/v1.3.0",
                        "assets": [
                            {
                                "name": "LinguaPop.exe",
                                "browser_download_url": "https://github.com/nvztsk/linguapop/releases/download/v1.3.0/LinguaPop.exe",
                            }
                        ],
                    }
                )
            raise RuntimeError(f"Unexpected URL: {url}")

        svc = UpdateService(current_version="1.2.0", get_text=fake_get_text)
        info = svc.check_for_updates(check_release_exe=True)

        self.assertEqual(info.error, "")
        self.assertTrue(info.has_update)
        self.assertEqual(info.latest_version, "1.3.0")
        self.assertEqual(info.changelog, "Harika yenilik")
        self.assertTrue(info.exe_asset_url.endswith("LinguaPop.exe"))

    def test_check_for_updates_already_latest(self):
        svc = UpdateService(
            current_version="1.2.0",
            get_text=lambda _u, _t: '__version__ = "1.2.0"\n',
        )
        info = svc.check_for_updates()
        self.assertFalse(info.has_update)
        self.assertEqual(info.error, "")

    def test_check_for_updates_offline_returns_error(self):
        def fail(_u: str, _t: float) -> str:
            raise ConnectionError("Offline")

        svc = UpdateService(current_version="1.2.0", get_text=fail)
        info = svc.check_for_updates()
        self.assertFalse(info.has_update)
        self.assertTrue(bool(info.error))

    def test_stage_source_update_extracts_and_validates_zip(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("linguapop-main/run.py", "print('ok')\n" * 100)
            zf.writestr("linguapop-main/linguapop/__init__.py", '__version__ = "1.3.0"\n' * 80)
        zip_bytes = buf.getvalue()

        svc = UpdateService(get_bytes=lambda _u, _t: zip_bytes)
        staged = svc.stage_source_update()
        try:
            self.assertTrue((staged / "run.py").exists())
            self.assertTrue((staged / "linguapop" / "__init__.py").exists())
        finally:
            shutil.rmtree(staged.parent.parent, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
