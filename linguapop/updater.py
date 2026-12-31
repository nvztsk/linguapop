"""GitHub tabanlı hafif otomatik güncelleme kontrolcüsü ve uygulayıcısı.

- API hız limitine takılmadan raw.githubusercontent.com üzerinden sürüm bilgisini kontrol eder.
- Python/baslat.bat kurulumlarında .venv ve ~/.linguapop kelime defterini koruyarak tek tıkla
  uygulamayı güncelleyip yeniden başlatır.
- Tek dosya LinguaPop.exe kurulumlarında GitHub Release .exe varlığına bakar; varsa indirip
  güvenle değiştirir, yoksa sürüm sayfasını açar.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional, Tuple

from . import __app_name__, __repo__, __version__

RAW_INIT_URL = f"https://raw.githubusercontent.com/{__repo__}/main/linguapop/__init__.py"
MAIN_ZIP_URL = f"https://github.com/{__repo__}/archive/refs/heads/main.zip"
RELEASES_API_URL = f"https://api.github.com/repos/{__repo__}/releases/latest"
REPO_WEB_URL = f"https://github.com/{__repo__}"

_VERSION_RE = re.compile(r'^__version__\s*=\s*["\']([^"\']+)["\']', re.MULTILINE)
_CHANGELOG_RE = re.compile(r'^__changelog__\s*=\s*["\']([^"\']*)["\']', re.MULTILINE)

_HEADERS = {
    "User-Agent": f"{__app_name__}/{__version__}",
    "Accept": "application/vnd.github+json, text/plain, */*",
    "Cache-Control": "no-cache",
}

HttpTextFn = Callable[[str, float], str]
HttpBytesFn = Callable[[str, float], bytes]


@dataclass(frozen=True)
class UpdateInfo:
    """GitHub güncelleme kontrolü sonucu."""

    current_version: str
    latest_version: str
    has_update: bool
    changelog: str = ""
    download_url: str = MAIN_ZIP_URL
    exe_asset_url: str = ""
    release_page_url: str = REPO_WEB_URL
    error: str = ""


def parse_version(version_str: str) -> Tuple[int, ...]:
    """'1.2.3' veya 'v1.2.3' sürüm metnini karşılaştırılabilir tam sayı demetine çevirir."""
    cleaned = (version_str or "").strip().lstrip("vV")
    nums = [int(part) for part in re.findall(r"\d+", cleaned)]
    return tuple(nums) if nums else (0,)


def is_newer_version(latest: str, current: str) -> bool:
    """latest sürümü current sürümünden büyükse True döner."""
    a = parse_version(latest)
    b = parse_version(current)
    max_len = max(len(a), len(b))
    a_pad = a + (0,) * (max_len - len(a))
    b_pad = b + (0,) * (max_len - len(b))
    return a_pad > b_pad


def parse_remote_init(source_text: str) -> Tuple[str, str]:
    """Uzak linguapop/__init__.py içeriğinden (__version__, __changelog__) çıkarır."""
    v_match = _VERSION_RE.search(source_text or "")
    c_match = _CHANGELOG_RE.search(source_text or "")
    version = v_match.group(1).strip() if v_match else ""
    changelog = c_match.group(1).strip() if c_match else ""
    return version, changelog


def _default_get_text(url: str, timeout: float = 6.0) -> str:
    req = urllib.request.Request(url, headers=_HEADERS, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _default_get_bytes(url: str, timeout: float = 30.0) -> bytes:
    req = urllib.request.Request(url, headers=_HEADERS, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


class UpdateService:
    """GitHub'dan sürüm kontrolü yapar ve Windows'ta güvenli yerinde güncelleme uygular."""

    def __init__(
        self,
        current_version: str = __version__,
        get_text: HttpTextFn = _default_get_text,
        get_bytes: HttpBytesFn = _default_get_bytes,
        timeout: float = 6.0,
    ) -> None:
        self._current_version = current_version
        self._get_text = get_text
        self._get_bytes = get_bytes
        self._timeout = timeout

    def check_for_updates(self, check_release_exe: bool = False) -> UpdateInfo:
        """GitHub'daki güncel sürümü kontrol eder; çevrimdışıysa sessizce hata döner."""
        try:
            init_src = self._get_text(RAW_INIT_URL, self._timeout)
        except Exception as exc:
            return UpdateInfo(
                current_version=self._current_version,
                latest_version=self._current_version,
                has_update=False,
                error=f"Güncelleme sunucusuna ulaşılamadı: {exc}",
            )

        latest_ver, changelog = parse_remote_init(init_src)
        if not latest_ver:
            return UpdateInfo(
                current_version=self._current_version,
                latest_version=self._current_version,
                has_update=False,
                error="Uzak sürüm bilgisi okunamadı.",
            )

        has_update = is_newer_version(latest_ver, self._current_version)
        exe_url = ""
        release_url = REPO_WEB_URL

        if has_update and check_release_exe:
            exe_url, release_url = self._find_latest_release_exe()

        return UpdateInfo(
            current_version=self._current_version,
            latest_version=latest_ver,
            has_update=has_update,
            changelog=changelog,
            download_url=MAIN_ZIP_URL,
            exe_asset_url=exe_url,
            release_page_url=release_url or REPO_WEB_URL,
        )

    def _find_latest_release_exe(self) -> Tuple[str, str]:
        try:
            raw = self._get_text(RELEASES_API_URL, self._timeout)
            data: Any = json.loads(raw)
            if not isinstance(data, dict):
                return "", REPO_WEB_URL
            html_url = str(data.get("html_url") or REPO_WEB_URL)
            for asset in data.get("assets") or []:
                if not isinstance(asset, dict):
                    continue
                name = str(asset.get("name") or "").lower()
                if name.endswith(".exe"):
                    dl = str(asset.get("browser_download_url") or "")
                    if dl:
                        return dl, html_url
            return "", html_url
        except Exception:
            return "", REPO_WEB_URL

    def stage_source_update(self, zip_url: str = MAIN_ZIP_URL) -> Path:
        """GitHub main.zip dosyasını indirir, doğrular ve geçici klasöre açar."""
        raw = self._get_bytes(zip_url, 45.0)
        if not raw or len(raw) < 128:
            raise ValueError("İndirilen güncelleme arşivi geçersiz.")

        stage_root = Path(tempfile.mkdtemp(prefix="linguapop_upd_"))
        zip_path = stage_root / "update.zip"
        zip_path.write_bytes(raw)

        extract_dir = stage_root / "extracted"
        with zipfile.ZipFile(zip_path, "r") as zf:
            if zf.testzip() is not None:
                raise ValueError("Güncelleme arşivi bozuk.")
            zf.extractall(extract_dir)

        # GitHub zip içindeki kök klasörü bul (örn. linguapop-main)
        candidates = [p for p in extract_dir.iterdir() if p.is_dir()]
        source_dir = candidates[0] if len(candidates) == 1 else extract_dir

        if not (source_dir / "run.py").exists() or not (source_dir / "linguapop" / "__init__.py").exists():
            shutil.rmtree(stage_root, ignore_errors=True)
            raise ValueError("Güncelleme paketinde gerekli uygulama dosyaları eksik.")

        return source_dir

    def launch_windows_source_updater(self, staged_dir: Path, install_dir: Path) -> bool:
        """Windows'ta mevcut süreç kapandıktan sonra dosyaları güncelleyip yeniden başlatır."""
        if sys.platform != "win32":
            return False

        pythonw = sys.executable.replace("python.exe", "pythonw.exe")
        if not Path(pythonw).exists():
            pythonw = sys.executable

        helper_bat = Path(tempfile.gettempdir()) / "linguapop_apply_update.bat"
        pid = os.getpid()

        script = (
            "@echo off\r\n"
            "chcp 65001 >nul\r\n"
            f"set \"PID={pid}\"\r\n"
            f"set \"SRC={staged_dir}\"\r\n"
            f"set \"DST={install_dir}\"\r\n"
            f"set \"PYW={pythonw}\"\r\n"
            "timeout /t 2 /nobreak >nul\r\n"
            "taskkill /PID %PID% /F >nul 2>nul\r\n"
            "timeout /t 1 /nobreak >nul\r\n"
            "robocopy \"%SRC%\" \"%DST%\" /E /XD .venv .git dist build __pycache__ >nul\r\n"
            "rmdir /s /q \"%SRC%\\..\\..\" >nul 2>nul\r\n"
            "start \"\" \"%PYW%\" \"%DST%\\run.py\"\r\n"
            "del /f /q \"%~f0\" >nul 2>nul\r\n"
        )
        helper_bat.write_bytes(script.encode("utf-8"))

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        subprocess.Popen(
            ["cmd", "/c", str(helper_bat)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
        )
        return True

    def launch_windows_exe_updater(self, exe_url: str, current_exe: Path) -> bool:
        """GitHub Release içindeki yeni LinguaPop.exe'yi indirip mevcut .exe ile değiştirir."""
        if sys.platform != "win32" or not exe_url:
            return False

        raw = self._get_bytes(exe_url, 90.0)
        if not raw or len(raw) < 1024 * 100:
            raise ValueError("İndirilen .exe dosyası geçersiz.")

        new_exe = Path(tempfile.gettempdir()) / "LinguaPop_update_new.exe"
        new_exe.write_bytes(raw)

        helper_bat = Path(tempfile.gettempdir()) / "linguapop_swap_exe.bat"
        pid = os.getpid()
        script = (
            "@echo off\r\n"
            f"set \"PID={pid}\"\r\n"
            f"set \"NEW={new_exe}\"\r\n"
            f"set \"OLD={current_exe}\"\r\n"
            "timeout /t 2 /nobreak >nul\r\n"
            "taskkill /PID %PID% /F >nul 2>nul\r\n"
            "timeout /t 1 /nobreak >nul\r\n"
            "copy /Y \"%NEW%\" \"%OLD%\" >nul\r\n"
            "del /f /q \"%NEW%\" >nul 2>nul\r\n"
            "start \"\" \"%OLD%\"\r\n"
            "del /f /q \"%~f0\" >nul 2>nul\r\n"
        )
        helper_bat.write_bytes(script.encode("utf-8"))

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        subprocess.Popen(
            ["cmd", "/c", str(helper_bat)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
        )
        return True
