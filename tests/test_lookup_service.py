"""Ücretsiz API çeviri, sözlük, bağlam zenginleştirme ve yedek kaynak testleri."""

import unittest

from linguapop.lookup_service import LookupResult, LookupService


def _build_mock_gt_response():
    # Google Translate GTX JSON şeması (dt=t,bd,ex,md,ss,rm)
    arr = [None] * 14
    arr[0] = [
        ["geçici", "ephemeral", None, None, 1],
        [None, None, None, "əˈfem(ə)rəl"],
    ]
    arr[1] = [
        [
            "adjective",
            ["geçici", "kısa ömürlü", "fani"],
            [
                ["geçici", ["temporary", "transient", "brief"], None, 0.72],
                ["kısa ömürlü", ["short-lived", "fleeting"], None, 0.45],
            ],
        ]
    ]
    arr[2] = "en"
    arr[11] = [
        [
            "adjective",
            [
                [["transitory", "transient", "fleeting"], "id1"],
            ],
            "ephemeral",
        ]
    ]
    arr[12] = [
        [
            "adjective",
            [
                [
                    "lasting for a very short time.",
                    "def1",
                    "fashions are <b>ephemeral</b>",
                ]
            ],
            "ephemeral",
        ]
    ]
    arr[13] = [
        [
            ["The beauty of cherry blossoms is <b>ephemeral</b>.", None],
        ]
    ]
    return arr


def _build_mock_dict_response():
    return [
        {
            "word": "ephemeral",
            "phonetic": "/ɪˈfɛm.ə.rəl/",
            "phonetics": [
                {
                    "text": "/ɪˈfɛm.ə.rəl/",
                    "audio": "https://api.dictionaryapi.dev/media/pronunciations/en/ephemeral-us.mp3",
                },
                {
                    "text": "/ɪˈfɛm.ə.rəl/",
                    "audio": "https://api.dictionaryapi.dev/media/pronunciations/en/ephemeral-uk.mp3",
                },
            ],
            "meanings": [
                {
                    "partOfSpeech": "adjective",
                    "definitions": [
                        {
                            "definition": "Lasting for a very short time.",
                            "example": "Fame in the social media era is often ephemeral.",
                        }
                    ],
                    "synonyms": ["fleeting", "evanescent"],
                    "antonyms": ["permanent", "eternal"],
                }
            ],
        }
    ]


class TestLookupService(unittest.TestCase):
    def test_full_word_lookup_merges_sources_and_translates_context(self):
        calls = []

        def fake_get(url: str, timeout: float):
            calls.append(url)
            if "dictionaryapi.dev" in url:
                return _build_mock_dict_response()
            if "translate.googleapis.com" in url and "dt=bd" in url:
                return _build_mock_gt_response()
            if "translate.googleapis.com" in url:
                # Toplu bağlam + örnek çevirisi (4 satır: 1 def + 1 ex + 1 gt def + 1 gt ex + 1 extra ex)
                return [
                    [
                        [
                            "Çok kısa bir süre devam eden.\n"
                            "Sosyal medya çağında şöhret genellikle geçicidir.\n"
                            "Çok kısa bir süre süren.\n"
                            "Modalar geçicidir\n"
                            "Kiraz çiçeklerinin güzelliği geçicidir.",
                            "batch",
                        ]
                    ]
                ]
            raise RuntimeError(f"Beklenmeyen URL: {url}")

        svc = LookupService(http_get=fake_get)
        res = svc.lookup("ephem-\neral,")

        self.assertEqual(res.error, "")
        self.assertEqual(res.query, "ephemeral")
        self.assertEqual(res.primary_translation, "geçici")
        self.assertEqual(res.phonetic, "/ɪˈfɛm.ə.rəl/")
        self.assertTrue(res.audio_us.endswith("-us.mp3"))
        self.assertTrue(res.audio_uk.endswith("-uk.mp3"))
        self.assertIn("Google Çeviri", res.sources)
        self.assertIn("Free Dictionary", res.sources)
        self.assertEqual(res.meanings_by_pos[0].pos_tr, "Sıfat")
        self.assertEqual(res.meanings_by_pos[0].items[0].nuances_en, ["temporary", "transient", "brief"])
        self.assertGreaterEqual(len(res.context_notes), 1)
        self.assertEqual(res.context_notes[0].definition_tr, "Çok kısa bir süre devam eden.")
        self.assertEqual(
            res.context_notes[0].example_tr,
            "Sosyal medya çağında şöhret genellikle geçicidir.",
        )
        self.assertIn("fleeting", res.synonyms)
        self.assertIn("permanent", res.antonyms)

        # JSON serileştirme gidiş-dönüş kontrolü
        cloned = LookupResult.from_dict(res.to_dict())
        self.assertEqual(cloned.primary_translation, res.primary_translation)
        self.assertEqual(cloned.context_notes[0].definition_tr, res.context_notes[0].definition_tr)

    def test_mymemory_fallback_when_google_fails(self):
        def fake_get(url: str, timeout: float):
            if "mymemory.translated.net" in url:
                return {"responseData": {"translatedText": "buzu kırmak"}}
            raise ConnectionError("Google erişilemiyor")

        svc = LookupService(http_get=fake_get)
        res = svc.lookup("break the ice")

        self.assertEqual(res.error, "")
        self.assertEqual(res.kind, "phrase")
        self.assertEqual(res.primary_translation, "buzu kırmak")
        self.assertEqual(res.sources, ["MyMemory"])

    def test_optional_gemini_context(self):
        def fake_get(url: str, timeout: float):
            if "translate.googleapis.com" in url and "dt=bd" in url:
                return [[["buzu kırmak", "break the ice"]], None, "en"]
            raise ConnectionError("skip")

        def fake_post(url: str, payload: dict, headers: dict, timeout: float):
            self.assertIn("generativelanguage.googleapis.com", url)
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": "• Bağlam & Kullanım: Yeni tanışılan ortamlarda gerginliği azaltmak için kullanılır."
                                }
                            ]
                        }
                    }
                ]
            }

        svc = LookupService(http_get=fake_get, http_post=fake_post)
        res = svc.lookup(
            "break the ice",
            gemini_api_key="test-key",
            include_ai=True,
        )
        self.assertIn("gerginliği azaltmak", res.ai_context)
        self.assertIn("Gemini AI", res.sources)

    def test_all_sources_offline_returns_friendly_error(self):
        def failing_get(url: str, timeout: float):
            raise ConnectionError("Ağ yok")

        svc = LookupService(http_get=failing_get)
        res = svc.lookup("ubiquitous")
        self.assertTrue(bool(res.error))
        self.assertIn("İnternet", res.error)


if __name__ == "__main__":
    unittest.main()
