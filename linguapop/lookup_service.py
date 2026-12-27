"""Ücretsiz API'lerle çok kaynaklı İngilizce-Türkçe çeviri, sözlük ve bağlam açıklama motoru.

Kullanılan ücretsiz kaynaklar (API anahtarı gerektirmez):
1. Google Translate GTX uç noktası (çeviri, sözcük türlerine göre anlamlar, İngilizce tanımlar, örnekler, eş anlamlılar)
2. Free Dictionary API (dictionaryapi.dev — IPA fonetik, gerçek US/UK sesli telaffuz, detaylı tanımlar, bağlam örnekleri)
3. MyMemory API (Google Translate erişilemezse yedek ücretsiz çeviri)
4. İsteğe bağlı Gemini API (kullanıcı Ayarlar'dan kendi ücretsiz Google AI Studio anahtarını girerse derin AI bağlam analizi)
"""

from __future__ import annotations

import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple

from .text_cleaner import clean_selected_text

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}

POS_TR_MAP = {
    "noun": "İsim",
    "verb": "Fiil",
    "adjective": "Sıfat",
    "adverb": "Zarf",
    "pronoun": "Zamir",
    "preposition": "Edat",
    "conjunction": "Bağlaç",
    "interjection": "Ünlem",
    "exclamation": "Ünlem",
    "abbreviation": "Kısaltma",
    "determiner": "Belirteç",
    "article": "Tanımlık",
    "phrase": "İfade / Deyim",
    "idiom": "Deyim",
    "phrasal verb": "Deyimsel Fiil",
    "auxiliary verb": "Yardımcı Fiil",
    "suffix": "Son Ek",
    "prefix": "Ön Ek",
}

_HTML_TAG_RE = re.compile(r"<[^>]+>")


def translate_pos(pos_en: str) -> str:
    """İngilizce sözcük türünü Türkçeye çevirir."""
    key = (pos_en or "").strip().lower()
    if not key:
        return "Genel"
    return POS_TR_MAP.get(key, key.capitalize())


@dataclass
class MeaningItem:
    """Tek bir Türkçe karşılık ve nüans/bağlam ipuçları."""

    term_tr: str
    nuances_en: List[str] = field(default_factory=list)


@dataclass
class PosMeaning:
    """Sözcük türüne göre gruplanmış Türkçe anlamlar."""

    pos_en: str
    pos_tr: str
    items: List[MeaningItem] = field(default_factory=list)


@dataclass
class ContextNote:
    """Bağlam açıklaması: İngilizce tanım + Türkçe bağlam açıklaması + örnek cümle."""

    pos_tr: str
    definition_en: str
    definition_tr: str = ""
    example_en: str = ""
    example_tr: str = ""


@dataclass
class ExamplePair:
    """İngilizce ve Türkçe örnek cümle çifti."""

    en: str
    tr: str = ""


@dataclass
class LookupResult:
    """Pop-up arayüzünde gösterilecek birleşik sözlük ve bağlam sonucu."""

    query: str
    kind: str = "word"  # "word" | "phrase" | "sentence"
    source_lang: str = "en"
    target_lang: str = "tr"
    primary_translation: str = ""
    phonetic: str = ""
    audio_us: str = ""
    audio_uk: str = ""
    meanings_by_pos: List[PosMeaning] = field(default_factory=list)
    context_notes: List[ContextNote] = field(default_factory=list)
    examples: List[ExamplePair] = field(default_factory=list)
    synonyms: List[str] = field(default_factory=list)
    antonyms: List[str] = field(default_factory=list)
    ai_context: str = ""
    sources: List[str] = field(default_factory=list)
    from_cache: bool = False
    error: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LookupResult":
        meanings = [
            PosMeaning(
                pos_en=m.get("pos_en", ""),
                pos_tr=m.get("pos_tr", ""),
                items=[MeaningItem(**item) for item in m.get("items", [])],
            )
            for m in data.get("meanings_by_pos", [])
        ]
        notes = [ContextNote(**n) for n in data.get("context_notes", [])]
        examples = [ExamplePair(**e) for e in data.get("examples", [])]
        return cls(
            query=data.get("query", ""),
            kind=data.get("kind", "word"),
            source_lang=data.get("source_lang", "en"),
            target_lang=data.get("target_lang", "tr"),
            primary_translation=data.get("primary_translation", ""),
            phonetic=data.get("phonetic", ""),
            audio_us=data.get("audio_us", ""),
            audio_uk=data.get("audio_uk", ""),
            meanings_by_pos=meanings,
            context_notes=notes,
            examples=examples,
            synonyms=list(data.get("synonyms", [])),
            antonyms=list(data.get("antonyms", [])),
            ai_context=data.get("ai_context", ""),
            sources=list(data.get("sources", [])),
            from_cache=bool(data.get("from_cache", False)),
            error=data.get("error", ""),
        )


HttpGetFn = Callable[[str, float], Any]
HttpPostFn = Callable[[str, Dict[str, Any], Dict[str, str], float], Any]


def _default_http_get_json(url: str, timeout: float = 6.0) -> Any:
    req = urllib.request.Request(url, headers=DEFAULT_HEADERS, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw)


def _default_http_post_json(
    url: str,
    payload: Dict[str, Any],
    headers: Optional[Dict[str, str]] = None,
    timeout: float = 12.0,
) -> Any:
    merged_headers = dict(DEFAULT_HEADERS)
    merged_headers["Content-Type"] = "application/json; charset=utf-8"
    if headers:
        merged_headers.update(headers)
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=merged_headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw)


def _strip_html(text: str) -> str:
    return html.unescape(_HTML_TAG_RE.sub("", text or "")).strip()


class LookupService:
    """Çok kaynaklı ücretsiz sözlük, çeviri ve bağlam açıklama servisi."""

    def __init__(
        self,
        http_get: HttpGetFn = _default_http_get_json,
        http_post: HttpPostFn = _default_http_post_json,
        timeout: float = 6.5,
    ) -> None:
        self._http_get = http_get
        self._http_post = http_post
        self._timeout = timeout

    def lookup(
        self,
        raw_text: str,
        source_lang: str = "en",
        target_lang: str = "tr",
        gemini_api_key: str = "",
        gemini_model: str = "gemini-2.5-flash",
        include_ai: bool = False,
    ) -> LookupResult:
        """Verilen kelime, ifade veya cümle için zengin Türkçe anlam + bağlam + telaffuz döndürür."""
        cleaned = clean_selected_text(raw_text)
        if not cleaned.cleaned:
            return LookupResult(query="", error="Çevrilecek metin bulunamadı.")

        query = cleaned.cleaned
        should_query_dict = cleaned.kind == "word" or (
            cleaned.kind == "phrase" and len(query.split()) <= 3
        )

        gt_data = None
        dict_data = None

        # Google Translate ve Free Dictionary API'yi paralel çağır
        with ThreadPoolExecutor(max_workers=2) as pool:
            f_gt = pool.submit(self._fetch_google_translate, query, source_lang, target_lang)
            f_dict = (
                pool.submit(self._fetch_free_dictionary, query)
                if should_query_dict
                else None
            )

            try:
                gt_data = f_gt.result()
            except Exception:
                gt_data = None

            if f_dict is not None:
                try:
                    dict_data = f_dict.result()
                except Exception:
                    dict_data = None

        result = LookupResult(
            query=query,
            kind=cleaned.kind,
            source_lang=source_lang,
            target_lang=target_lang,
        )

        if gt_data is not None:
            self._merge_google_translate(result, gt_data)
            result.sources.append("Google Çeviri")

        if dict_data is not None:
            self._merge_free_dictionary(result, dict_data)
            result.sources.append("Free Dictionary")

        # Google Translate başarısız olduysa ücretsiz MyMemory yedek kaynağını dene
        if not result.primary_translation:
            mm_trans = self._fetch_mymemory(query, source_lang, target_lang)
            if mm_trans:
                result.primary_translation = mm_trans
                result.sources.append("MyMemory")

        if not result.primary_translation and not result.context_notes:
            result.error = (
                "Çeviri servisine ulaşılamadı. İnternet bağlantınızı kontrol edin."
            )
            return result

        # Bağlam notlarını ve örnek cümleleri tek bir hızlı istekte Türkçeye çevir
        self._enrich_context_translations(result, target_lang)

        # İsteğe bağlı ücretsiz Gemini API ile derin bağlam/deyim açıklaması
        if include_ai and gemini_api_key.strip():
            ai_text = self.fetch_gemini_context(
                query=query,
                kind=result.kind,
                target_lang=target_lang,
                api_key=gemini_api_key.strip(),
                model=gemini_model,
            )
            if ai_text:
                result.ai_context = ai_text
                result.sources.append("Gemini AI")

        return result

    def _fetch_google_translate(
        self, text: str, source_lang: str, target_lang: str
    ) -> Any:
        params = [
            ("client", "gtx"),
            ("sl", source_lang or "auto"),
            ("tl", target_lang or "tr"),
            ("hl", "en"),
            ("dt", "t"),
            ("dt", "bd"),
            ("dt", "ex"),
            ("dt", "md"),
            ("dt", "ss"),
            ("dt", "rm"),
            ("q", text),
        ]
        url = (
            "https://translate.googleapis.com/translate_a/single?"
            + urllib.parse.urlencode(params)
        )
        return self._http_get(url, self._timeout)

    def _fetch_google_simple_translate(
        self, text: str, source_lang: str, target_lang: str
    ) -> str:
        params = [
            ("client", "gtx"),
            ("sl", source_lang or "en"),
            ("tl", target_lang or "tr"),
            ("dt", "t"),
            ("q", text),
        ]
        url = (
            "https://translate.googleapis.com/translate_a/single?"
            + urllib.parse.urlencode(params)
        )
        data = self._http_get(url, self._timeout)
        if not isinstance(data, list) or not data or not isinstance(data[0], list):
            return ""
        parts = []
        for seg in data[0]:
            if isinstance(seg, list) and seg and isinstance(seg[0], str):
                parts.append(seg[0])
        return "".join(parts).strip()

    def _fetch_free_dictionary(self, text: str) -> Any:
        encoded = urllib.parse.quote(text.lower(), safe="")
        url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{encoded}"
        return self._http_get(url, self._timeout)

    def _fetch_mymemory(
        self, text: str, source_lang: str, target_lang: str
    ) -> str:
        sl = source_lang if source_lang and source_lang != "auto" else "en"
        tl = target_lang or "tr"
        params = urllib.parse.urlencode({"q": text, "langpair": f"{sl}|{tl}"})
        url = f"https://api.mymemory.translated.net/get?{params}"
        try:
            data = self._http_get(url, self._timeout)
            if isinstance(data, dict):
                translated = (
                    data.get("responseData", {}).get("translatedText") or ""
                ).strip()
                if translated and translated.upper() != "QUERY LENGTH LIMIT EXCEEDED":
                    return html.unescape(translated)
        except Exception:
            pass
        return ""

    def _merge_google_translate(self, result: LookupResult, data: Any) -> None:
        if not isinstance(data, list):
            return

        # 1. Ana çeviri ve olası fonetik yazım (data[0])
        if len(data) > 0 and isinstance(data[0], list):
            translated_chunks: List[str] = []
            for seg in data[0]:
                if not isinstance(seg, list):
                    continue
                if len(seg) > 0 and isinstance(seg[0], str):
                    translated_chunks.append(seg[0])
                elif (
                    len(seg) > 3
                    and isinstance(seg[3], str)
                    and seg[3].strip()
                    and not result.phonetic
                ):
                    result.phonetic = seg[3].strip()
            result.primary_translation = "".join(translated_chunks).strip()

        # 2. Algılanan kaynak dil (data[2])
        if len(data) > 2 and isinstance(data[2], str) and data[2]:
            result.source_lang = data[2]

        # 3. Sözcük türlerine göre Türkçe karşılıklar + İngilizce nüanslar (data[1])
        if len(data) > 1 and isinstance(data[1], list):
            for entry in data[1]:
                if not isinstance(entry, list) or len(entry) < 2:
                    continue
                pos_en = str(entry[0] or "").strip()
                pos_tr = translate_pos(pos_en)
                items: List[MeaningItem] = []

                detailed = entry[2] if len(entry) > 2 and isinstance(entry[2], list) else []
                if detailed:
                    for row in detailed[:6]:
                        if not isinstance(row, list) or not row:
                            continue
                        term_tr = str(row[0] or "").strip()
                        if not term_tr:
                            continue
                        nuances: List[str] = []
                        if len(row) > 1 and isinstance(row[1], list):
                            nuances = [
                                str(n).strip()
                                for n in row[1][:3]
                                if isinstance(n, str) and n.strip()
                            ]
                        items.append(MeaningItem(term_tr=term_tr, nuances_en=nuances))
                elif isinstance(entry[1], list):
                    for term in entry[1][:6]:
                        if isinstance(term, str) and term.strip():
                            items.append(MeaningItem(term_tr=term.strip()))

                if items:
                    result.meanings_by_pos.append(
                        PosMeaning(pos_en=pos_en, pos_tr=pos_tr, items=items)
                    )

        # 4. Eş anlamlılar (data[11])
        if len(data) > 11 and isinstance(data[11], list):
            seen_syn = set(s.lower() for s in result.synonyms)
            for pos_block in data[11]:
                if not isinstance(pos_block, list) or len(pos_block) < 2:
                    continue
                groups = pos_block[1]
                if not isinstance(groups, list):
                    continue
                for group in groups[:2]:
                    if not isinstance(group, list) or not group:
                        continue
                    syn_list = group[0]
                    if isinstance(syn_list, list):
                        for syn in syn_list:
                            if (
                                isinstance(syn, str)
                                and syn.strip()
                                and syn.lower() not in seen_syn
                                and syn.lower() != result.query.lower()
                            ):
                                seen_syn.add(syn.lower())
                                result.synonyms.append(syn.strip())
                                if len(result.synonyms) >= 8:
                                    break
                    if len(result.synonyms) >= 8:
                        break
                if len(result.synonyms) >= 8:
                    break

        # 5. İngilizce tanımlar ve kullanım örnekleri (data[12])
        if len(data) > 12 and isinstance(data[12], list):
            for def_group in data[12]:
                if not isinstance(def_group, list) or len(def_group) < 2:
                    continue
                pos_tr = translate_pos(str(def_group[0] or ""))
                defs = def_group[1]
                if not isinstance(defs, list):
                    continue
                for d in defs[:2]:
                    if not isinstance(d, list) or not d:
                        continue
                    def_en = str(d[0] or "").strip()
                    ex_en = str(d[2]).strip() if len(d) > 2 and isinstance(d[2], str) else ""
                    if def_en and len(result.context_notes) < 4:
                        result.context_notes.append(
                            ContextNote(
                                pos_tr=pos_tr,
                                definition_en=def_en,
                                example_en=_strip_html(ex_en),
                            )
                        )

        # 6. Bağlamsal örnek cümleler (data[13])
        if len(data) > 13 and isinstance(data[13], list) and data[13]:
            ex_block = data[13][0]
            if isinstance(ex_block, list):
                seen_ex = {n.example_en.lower() for n in result.context_notes if n.example_en}
                for row in ex_block:
                    if not isinstance(row, list) or not row:
                        continue
                    ex_clean = _strip_html(str(row[0] or ""))
                    if ex_clean and ex_clean.lower() not in seen_ex:
                        seen_ex.add(ex_clean.lower())
                        result.examples.append(ExamplePair(en=ex_clean))
                        if len(result.examples) >= 3:
                            break

    def _merge_free_dictionary(self, result: LookupResult, data: Any) -> None:
        if not isinstance(data, list) or not data:
            return

        # Birden fazla sözlük girdisi varsa fonetik, ses ve tanımları birleştir
        dict_notes: List[ContextNote] = []
        seen_syn = {s.lower() for s in result.synonyms}
        seen_ant = {a.lower() for a in result.antonyms}

        for entry in data[:2]:
            if not isinstance(entry, dict):
                continue

            # Fonetik metin (Free Dictionary IPA'sı Google transliterasyonundan daha doğrudur)
            phonetic_text = (entry.get("phonetic") or "").strip()
            if phonetic_text:
                result.phonetic = phonetic_text

            # Ses dosyaları (US / UK ayrımı)
            for ph in entry.get("phonetics") or []:
                if not isinstance(ph, dict):
                    continue
                if ph.get("text") and (not result.phonetic or not result.phonetic.startswith("/")):
                    result.phonetic = str(ph["text"]).strip()
                audio = str(ph.get("audio") or "").strip()
                if not audio:
                    continue
                if audio.startswith("//"):
                    audio = "https:" + audio
                lower_audio = audio.lower()
                if ("-us." in lower_audio or "_us" in lower_audio) and not result.audio_us:
                    result.audio_us = audio
                elif ("-uk." in lower_audio or "_uk" in lower_audio) and not result.audio_uk:
                    result.audio_uk = audio
                elif not result.audio_us:
                    result.audio_us = audio

            # Anlamlar, bağlam örnekleri, eş/zıt anlamlılar
            for meaning in entry.get("meanings") or []:
                if not isinstance(meaning, dict):
                    continue
                pos_tr = translate_pos(str(meaning.get("partOfSpeech") or ""))

                for syn in meaning.get("synonyms") or []:
                    if (
                        isinstance(syn, str)
                        and syn.strip()
                        and syn.lower() not in seen_syn
                        and syn.lower() != result.query.lower()
                        and len(result.synonyms) < 8
                    ):
                        seen_syn.add(syn.lower())
                        result.synonyms.append(syn.strip())

                for ant in meaning.get("antonyms") or []:
                    if (
                        isinstance(ant, str)
                        and ant.strip()
                        and ant.lower() not in seen_ant
                        and len(result.antonyms) < 6
                    ):
                        seen_ant.add(ant.lower())
                        result.antonyms.append(ant.strip())

                defs = meaning.get("definitions") or []
                # Örnek cümleli tanımları önceliklendir (bağlam açısından çok değerli!)
                sorted_defs = sorted(
                    [d for d in defs if isinstance(d, dict) and d.get("definition")],
                    key=lambda d: 0 if d.get("example") else 1,
                )
                for d in sorted_defs[:2]:
                    def_en = str(d.get("definition") or "").strip()
                    ex_en = str(d.get("example") or "").strip()
                    if def_en and len(dict_notes) < 4:
                        dict_notes.append(
                            ContextNote(
                                pos_tr=pos_tr,
                                definition_en=def_en,
                                example_en=ex_en,
                            )
                        )

        # Free Dictionary tanımları genelde daha kaliteli ve örnek cümleli olduğu için öne al
        if dict_notes:
            existing_defs = {n.definition_en.lower() for n in dict_notes}
            for old in result.context_notes:
                if old.definition_en.lower() not in existing_defs and len(dict_notes) < 4:
                    dict_notes.append(old)
            result.context_notes = dict_notes[:3]

    def _enrich_context_translations(
        self, result: LookupResult, target_lang: str
    ) -> None:
        """İngilizce bağlam tanımlarını ve örnek cümleleri tek toplu istekle Türkçeye çevirir."""
        slots: List[Tuple[str, int, str]] = []

        for idx, note in enumerate(result.context_notes[:3]):
            if note.definition_en and not note.definition_tr:
                slots.append(("note_def", idx, note.definition_en))
            if note.example_en and not note.example_tr:
                slots.append(("note_ex", idx, note.example_en))

        for idx, ex in enumerate(result.examples[:3]):
            if ex.en and not ex.tr:
                slots.append(("ex", idx, ex.en))

        if not slots:
            return

        # Satır bazlı toplu çeviri (tek HTTP isteğiyle düşük gecikme)
        lines = [item[2].replace("\n", " ").strip() for item in slots]
        batch_text = "\n".join(lines)

        try:
            translated_batch = self._fetch_google_simple_translate(
                batch_text, "en", target_lang
            )
        except Exception:
            return

        if not translated_batch:
            return

        translated_lines = [line.strip() for line in translated_batch.splitlines()]
        if len(translated_lines) != len(slots):
            # Satır sayısı kayarsa en azından mevcut satırları eşleştir
            if len(translated_lines) < len(slots):
                translated_lines.extend([""] * (len(slots) - len(translated_lines)))

        for (slot_type, idx, _), tr_text in zip(slots, translated_lines):
            if not tr_text:
                continue
            if slot_type == "note_def":
                result.context_notes[idx].definition_tr = tr_text
            elif slot_type == "note_ex":
                result.context_notes[idx].example_tr = tr_text
            elif slot_type == "ex":
                result.examples[idx].tr = tr_text

    def fetch_gemini_context(
        self,
        query: str,
        kind: str,
        target_lang: str,
        api_key: str,
        model: str = "gemini-2.5-flash",
    ) -> str:
        """İsteğe bağlı ücretsiz Google AI Studio (Gemini) API ile kısa Türkçe bağlam ve deyim analizi."""
        if not api_key:
            return ""

        safe_model = re.sub(r"[^a-zA-Z0-9._-]", "", model or "gemini-2.5-flash")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{safe_model}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
        )

        prompt = (
            f"İngilizce '{query}' ({kind}) ifadesini Türkçe öğrenen bir okur için çok kısa ve net açıkla.\n"
            "Şu 3 başlığı kullan (toplam en fazla 6-7 satır, markdown başlık olmadan sade metin):\n"
            "• Bağlam & Kullanım: Hangi durumlarda, hangi tonda (günlük/resmi/akademik/deyim) kullanılır?\n"
            "• Nüans / İpucu: Birebir çeviriden farkı veya akılda tutma ipucu.\n"
            "• Doğal Örnek: 1 kısa İngilizce cümle ve hemen altında Türkçe çevirisi."
        )

        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.3, "maxOutputTokens": 260},
        }

        try:
            data = self._http_post(url, payload, {}, 12.0)
            candidates = data.get("candidates") or []
            if candidates:
                parts = candidates[0].get("content", {}).get("parts") or []
                text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
                return text
        except Exception:
            return ""
        return ""
