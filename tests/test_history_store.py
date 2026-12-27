"""SQLite önbellek, kelime defteri ve CSV/Anki dışa aktarma testleri."""

import tempfile
import unittest
from pathlib import Path

from linguapop.history_store import HistoryStore
from linguapop.lookup_service import ContextNote, LookupResult


class TestHistoryStore(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp.name) / "test.db"
        self.store = HistoryStore(self.db_path)
        self.sample = LookupResult(
            query="ubiquitous",
            kind="word",
            primary_translation="her yerde bulunan",
            phonetic="/juːˈbɪk.wɪ.təs/",
            context_notes=[
                ContextNote(
                    pos_tr="Sıfat",
                    definition_en="Present, appearing, or found everywhere.",
                    definition_tr="Her yerde mevcut olan, yaygın.",
                    example_en="Smartphones have become ubiquitous.",
                    example_tr="Akıllı telefonlar her yerde yaygın hale geldi.",
                )
            ],
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_cache_put_get_and_clear(self):
        self.assertIsNone(self.store.get_cached("ubiquitous"))
        self.store.put_cached(self.sample)
        hit = self.store.get_cached("Ubiquitous")
        self.assertIsNotNone(hit)
        self.assertTrue(hit.from_cache)
        self.assertEqual(hit.primary_translation, "her yerde bulunan")

        cleared = self.store.clear_cache()
        self.assertEqual(cleared, 1)
        self.assertIsNone(self.store.get_cached("ubiquitous"))

    def test_history_and_saved_toggle(self):
        self.store.record_history(self.sample)
        self.store.record_history(self.sample)
        entries = self.store.list_entries(saved_only=False)
        self.assertEqual(len(entries), 1)
        self.assertEqual(entries[0].lookup_count, 2)
        self.assertFalse(self.store.is_saved("ubiquitous"))

        saved = self.store.toggle_saved(self.sample)
        self.assertTrue(saved)
        self.assertTrue(self.store.is_saved("ubiquitous"))
        self.assertEqual(len(self.store.list_entries(saved_only=True)), 1)

        saved_again = self.store.toggle_saved(self.sample)
        self.assertFalse(saved_again)
        self.assertEqual(len(self.store.list_entries(saved_only=True)), 0)

    def test_export_csv_and_anki(self):
        self.store.toggle_saved(self.sample)
        csv_path = Path(self._tmp.name) / "out.csv"
        anki_path = Path(self._tmp.name) / "out.tsv"

        n_csv = self.store.export_csv(csv_path, saved_only=True)
        n_anki = self.store.export_anki_tsv(anki_path, saved_only=True)

        self.assertEqual(n_csv, 1)
        self.assertEqual(n_anki, 1)
        self.assertIn("her yerde bulunan", csv_path.read_text(encoding="utf-8-sig"))
        self.assertIn("Smartphones have become ubiquitous.", anki_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
