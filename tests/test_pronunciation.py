"""Telaffuz URL seçimi, TTS kısaltma ve yerel ses önbelleği testleri."""

import tempfile
import unittest
from pathlib import Path

from linguapop.lookup_service import LookupResult
from linguapop.pronunciation import (
    PronunciationService,
    build_google_tts_url,
    resolve_audio_url,
)


class TestPronunciation(unittest.TestCase):
    def test_resolve_prefers_requested_accent(self):
        res = LookupResult(
            query="schedule",
            audio_us="https://cdn.example/schedule-us.mp3",
            audio_uk="https://cdn.example/schedule-uk.mp3",
        )
        self.assertEqual(resolve_audio_url(res, "us"), res.audio_us)
        self.assertEqual(resolve_audio_url(res, "uk"), res.audio_uk)

    def test_resolve_falls_back_to_google_tts_for_phrases(self):
        res = LookupResult(query="break the ice", kind="phrase")
        url = resolve_audio_url(res, "us")
        self.assertIn("translate.googleapis.com/translate_tts", url)
        self.assertIn("tl=en-US", url)
        self.assertIn("break+the+ice", url)

    def test_tts_truncates_long_sentences(self):
        long_sentence = "This is a very long English sentence. " * 20
        url = build_google_tts_url(long_sentence, accent="uk")
        self.assertIn("tl=en-GB", url)
        self.assertLess(len(url), 700)

    def test_audio_file_is_cached_after_first_download(self):
        downloads = []

        def fake_download(url: str, timeout: float) -> bytes:
            downloads.append(url)
            return b"ID3" + (b"\x00" * 512)

        with tempfile.TemporaryDirectory() as tmp:
            svc = PronunciationService(cache_dir=Path(tmp), downloader=fake_download)
            res = LookupResult(query="ephemeral", audio_us="https://cdn.example/ephemeral-us.mp3")

            first = svc.get_audio_file(res, "us")
            second = svc.get_audio_file(res, "us")

            self.assertIsNotNone(first)
            self.assertEqual(first, second)
            self.assertEqual(len(downloads), 1)


if __name__ == "__main__":
    unittest.main()
