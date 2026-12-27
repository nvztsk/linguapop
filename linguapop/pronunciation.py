"""Sesli telaffuz motoru: US/UK sözlük MP3, ücretsiz Google TTS ve çevrimdışı Windows SAPI yedeği."""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, Optional

from .config import AUDIO_CACHE_DIR
from .lookup_service import DEFAULT_HEADERS, LookupResult

MAX_TTS_LENGTH = 180

HttpDownloadFn = Callable[[str, float], bytes]


def _default_download_bytes(url: str, timeout: float = 6.0) -> bytes:
    headers = dict(DEFAULT_HEADERS)
    headers["Referer"] = "https://translate.google.com/"
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def build_google_tts_url(text: str, accent: str = "us") -> str:
    """Ücretsiz Google Translate TTS ses URL'si oluşturur (kelime, deyim ve cümleler için)."""
    clean = " ".join((text or "").split()).strip()
    if len(clean) > MAX_TTS_LENGTH:
        cut = clean[:MAX_TTS_LENGTH].rsplit(" ", 1)[0].strip()
        clean = cut if cut else clean[:MAX_TTS_LENGTH]

    tl = "en-GB" if accent.lower() == "uk" else "en-US"
    params = urllib.parse.urlencode(
        {
            "ie": "UTF-8",
            "client": "tw-ob",
            "tl": tl,
            "q": clean,
        }
    )
    return f"https://translate.googleapis.com/translate_tts?{params}"


def resolve_audio_url(result: LookupResult, accent: str = "us") -> str:
    """Sonuç için en kaliteli telaffuz MP3 URL'sini seçer.

    Öncelik:
    1. Free Dictionary'den gelen gerçek insan sesli US/UK MP3 kaydı
    2. Çok kelimeli ifadeler veya kayıt yoksa ücretsiz Google TTS MP3
    """
    acc = (accent or "us").lower()
    if acc == "uk":
        if result.audio_uk:
            return result.audio_uk
        if result.audio_us:
            return result.audio_us
    else:
        if result.audio_us:
            return result.audio_us
        if result.audio_uk:
            return result.audio_uk

    return build_google_tts_url(result.query, accent=acc)


class PronunciationService:
    """Telaffuz ses dosyalarını indirir, yerel önbellekte saklar ve Windows SAPI yedeği sunar."""

    def __init__(
        self,
        cache_dir: Path = AUDIO_CACHE_DIR,
        downloader: HttpDownloadFn = _default_download_bytes,
        timeout: float = 6.5,
    ) -> None:
        self._cache_dir = cache_dir
        self._downloader = downloader
        self._timeout = timeout

    def get_audio_file(self, result: LookupResult, accent: str = "us") -> Optional[Path]:
        """MP3 dosyasının yerel yolunu döndürür (önbellekte varsa anında, yoksa indirir)."""
        if not result.query:
            return None

        primary_url = resolve_audio_url(result, accent=accent)
        urls_to_try = [primary_url]

        tts_url = build_google_tts_url(result.query, accent=accent)
        if tts_url != primary_url:
            urls_to_try.append(tts_url)

        self._cache_dir.mkdir(parents=True, exist_ok=True)

        for url in urls_to_try:
            key = hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]
            target = self._cache_dir / f"{key}.mp3"
            if target.exists() and target.stat().st_size > 256:
                return target

            try:
                data = self._downloader(url, self._timeout)
                if data and len(data) > 256:
                    tmp = target.with_suffix(".tmp")
                    tmp.write_bytes(data)
                    tmp.replace(target)
                    return target
            except Exception:
                continue

        return None

    def speak_offline_windows(self, text: str) -> bool:
        """İnternet yoksa veya MP3 oynatılamazsa Windows yerleşik SAPI ses sentezleyiciyi kullanır."""
        if sys.platform != "win32" or not text.strip():
            return False

        clean = " ".join(text.split()).strip()[:300]
        # Metni güvenli şekilde ortam değişkeni ile aktar (komut enjeksiyonu riski sıfır)
        env = os.environ.copy()
        env["LINGUAPOP_SPEAK_TEXT"] = clean

        ps_script = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "$v = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'en-*' } | Select-Object -First 1; "
            "if ($v) { $s.SelectVoice($v.VoiceInfo.Name) }; "
            "$s.Rate = -1; "
            "$s.Speak($env:LINGUAPOP_SPEAK_TEXT);"
        )

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        try:
            subprocess.Popen(
                ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creationflags,
            )
            return True
        except Exception:
            return False
