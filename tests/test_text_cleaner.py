"""Metin temizleyici ve PDF düzeltme birim testleri."""

import unittest

from linguapop.text_cleaner import classify_query, clean_selected_text


class TestTextCleaner(unittest.TestCase):
    def test_pdf_hyphenated_linebreak(self):
        cleaned = clean_selected_text("informa-\ntion")
        self.assertEqual(cleaned.cleaned, "information")
        self.assertEqual(cleaned.kind, "word")

    def test_pdf_ligatures_and_soft_hyphen(self):
        cleaned = clean_selected_text("ef\ufb01cient\u00adly")
        self.assertEqual(cleaned.cleaned, "efficiently")
        self.assertEqual(cleaned.kind, "word")

    def test_surrounding_punctuation_removed_for_word(self):
        cleaned = clean_selected_text("  “ephemeral,”  ")
        self.assertEqual(cleaned.cleaned, "ephemeral")
        self.assertEqual(cleaned.kind, "word")

    def test_multiline_idiom_phrase(self):
        cleaned = clean_selected_text("take it with a\ngrain of salt")
        self.assertEqual(cleaned.cleaned, "take it with a grain of salt")
        self.assertEqual(cleaned.kind, "phrase")

    def test_contraction_preserved(self):
        cleaned = clean_selected_text("don’t")
        self.assertEqual(cleaned.cleaned, "don't")
        self.assertEqual(cleaned.kind, "word")

    def test_sentence_classification(self):
        cleaned = clean_selected_text("She decided to call it a day after ten hours.")
        self.assertEqual(cleaned.kind, "sentence")
        self.assertTrue(cleaned.cleaned.endswith("."))

    def test_truncation_at_word_boundary(self):
        long_text = "word " * 200
        cleaned = clean_selected_text(long_text, max_length=50)
        self.assertTrue(cleaned.truncated)
        self.assertLessEqual(len(cleaned.cleaned), 50)

    def test_empty_input(self):
        cleaned = clean_selected_text("   \n\t  ")
        self.assertEqual(cleaned.cleaned, "")
        self.assertEqual(classify_query(""), "word")


if __name__ == "__main__":
    unittest.main()
