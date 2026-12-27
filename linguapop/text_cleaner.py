"""PDF ve web sayfalarından kopyalanan İngilizce metinleri temizleme ve sınıflandırma."""

from __future__ import annotations

import re
from dataclasses import dataclass

# PDF dosyalarında sık görülen tipografik ligatürler ve görünmez karakterler
_LIGATURES = {
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\ufb05": "ft",
    "\ufb06": "st",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": " - ",
    "\u00a0": " ",
    "\u200b": "",
    "\u200c": "",
    "\u200d": "",
    "\ufeff": "",
    "\u00ad": "",  # soft hyphen
}

_HYPHEN_LINEBREAK_RE = re.compile(r"([A-Za-z])-\s*[\r\n]+\s*([A-Za-z])")
_WHITESPACE_RE = re.compile(r"\s+")
_SURROUNDING_PUNCT_RE = re.compile(r'^[\s"\'“”‘’()\[\]{}<>,.;:!?—–\-/\\|•·*]+|[\s"\'“”‘’()\[\]{}<>,.;:!?—–\-/\\|•·*]+$')
_WORD_TOKEN_RE = re.compile(r"^[A-Za-z]+(?:['\-][A-Za-z]+)*$")

MAX_QUERY_LENGTH = 600


@dataclass(frozen=True)
class CleanedQuery:
    """Temizlenmiş arama sorgusu ve türü."""

    original: str
    cleaned: str
    kind: str  # "word" | "phrase" | "sentence"
    truncated: bool = False


def clean_selected_text(raw_text: str, max_length: int = MAX_QUERY_LENGTH) -> CleanedQuery:
    """PDF, tarayıcı veya belgelerden kopyalanan ham metni aramaya hazır hale getirir.

    - PDF satır sonu tirelemelerini birleştirir (örn. 'inter-\\nnational' -> 'international')
    - PDF ligatürlerini (ﬁ, ﬂ vb.) normal ASCII harflere dönüştürür
    - Fazla satır sonu ve boşlukları tek boşluğa indirger
    - Tek kelime ve kısa ifadelerdeki kenar noktalama işaretlerini temizler
    """
    if not raw_text:
        return CleanedQuery(original="", cleaned="", kind="word")

    text = raw_text
    for src, dst in _LIGATURES.items():
        if src in text:
            text = text.replace(src, dst)

    # PDF satır sonu tire bölünmesini birleştir
    text = _HYPHEN_LINEBREAK_RE.sub(r"\1\2", text)

    # Satır sonları ve fazla boşlukları tek boşluk yap
    text = _WHITESPACE_RE.sub(" ", text).strip()

    if not text:
        return CleanedQuery(original=raw_text, cleaned="", kind="word")

    truncated = False
    if len(text) > max_length:
        cut = text[:max_length].rsplit(" ", 1)[0].strip()
        text = cut if cut else text[:max_length]
        truncated = True

    words = text.split(" ")

    # Tek kelime veya kısa ifade ise kenar noktalama işaretlerini temizle
    if len(words) <= 5 and not any(ch in text[:-1] for ch in ".!?"):
        stripped = _SURROUNDING_PUNCT_RE.sub("", text).strip()
        if stripped:
            text = stripped
            words = text.split(" ")

    kind = classify_query(text)
    return CleanedQuery(
        original=raw_text,
        cleaned=text,
        kind=kind,
        truncated=truncated,
    )


def classify_query(cleaned_text: str) -> str:
    """Metni 'word' (tek kelime), 'phrase' (deyim/ifade) veya 'sentence' (cümle) olarak sınıflandırır."""
    if not cleaned_text:
        return "word"

    words = cleaned_text.split()
    if len(words) == 1 and _WORD_TOKEN_RE.match(words[0]):
        return "word"

    has_sentence_punct = any(p in cleaned_text for p in (".", "!", "?", ";"))
    if len(words) <= 8 and not has_sentence_punct:
        return "phrase"

    return "sentence"
