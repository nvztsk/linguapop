"""SQLite tabanlı yerel önbellek, arama geçmişi ve kelime defteri deposu."""

from __future__ import annotations

import csv
import json
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from .config import DB_PATH
from .lookup_service import LookupResult


@dataclass
class VocabEntry:
    """Kelime defteri veya geçmiş kaydı."""

    query: str
    primary_translation: str
    phonetic: str
    kind: str
    saved: bool
    lookup_count: int
    last_looked_up: float
    payload_json: str

    def to_lookup_result(self) -> LookupResult:
        try:
            return LookupResult.from_dict(json.loads(self.payload_json))
        except Exception:
            return LookupResult(
                query=self.query,
                kind=self.kind,
                primary_translation=self.primary_translation,
                phonetic=self.phonetic,
            )


class HistoryStore:
    """Önbellek ve kelime defterini tek bir hafif SQLite veritabanında yönetir."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self._db_path = db_path
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self._db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS lookup_cache (
                    cache_key TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    updated_at REAL NOT NULL
                );

                CREATE TABLE IF NOT EXISTS vocabulary (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query_key TEXT UNIQUE NOT NULL,
                    query TEXT NOT NULL,
                    primary_translation TEXT NOT NULL DEFAULT '',
                    phonetic TEXT NOT NULL DEFAULT '',
                    kind TEXT NOT NULL DEFAULT 'word',
                    payload_json TEXT NOT NULL,
                    saved INTEGER NOT NULL DEFAULT 0,
                    lookup_count INTEGER NOT NULL DEFAULT 1,
                    last_looked_up REAL NOT NULL,
                    created_at REAL NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_vocab_saved_time
                ON vocabulary(saved, last_looked_up DESC);
                """
            )

    @staticmethod
    def _make_cache_key(query: str, source_lang: str, target_lang: str) -> str:
        return f"{source_lang.lower()}:{target_lang.lower()}:{query.strip().lower()}"

    def get_cached(
        self,
        query: str,
        source_lang: str = "en",
        target_lang: str = "tr",
        ttl_days: int = 30,
    ) -> Optional[LookupResult]:
        key = self._make_cache_key(query, source_lang, target_lang)
        cutoff = time.time() - (max(1, ttl_days) * 86400)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT payload_json, updated_at FROM lookup_cache WHERE cache_key = ?",
                (key,),
            ).fetchone()
        if not row or row["updated_at"] < cutoff:
            return None
        try:
            res = LookupResult.from_dict(json.loads(row["payload_json"]))
            res.from_cache = True
            return res
        except Exception:
            return None

    def put_cached(self, result: LookupResult) -> None:
        if not result.query or result.error:
            return
        key = self._make_cache_key(result.query, result.source_lang, result.target_lang)
        payload = json.dumps(result.to_dict(), ensure_ascii=False)
        now = time.time()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO lookup_cache(cache_key, payload_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    payload_json = excluded.payload_json,
                    updated_at = excluded.updated_at
                """,
                (key, payload, now),
            )

    def record_history(self, result: LookupResult) -> None:
        if not result.query or result.error:
            return
        qkey = result.query.strip().lower()
        payload = json.dumps(result.to_dict(), ensure_ascii=False)
        now = time.time()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO vocabulary(
                    query_key, query, primary_translation, phonetic, kind,
                    payload_json, saved, lookup_count, last_looked_up, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, 0, 1, ?, ?)
                ON CONFLICT(query_key) DO UPDATE SET
                    query = excluded.query,
                    primary_translation = excluded.primary_translation,
                    phonetic = CASE WHEN excluded.phonetic != '' THEN excluded.phonetic ELSE vocabulary.phonetic END,
                    kind = excluded.kind,
                    payload_json = excluded.payload_json,
                    lookup_count = vocabulary.lookup_count + 1,
                    last_looked_up = excluded.last_looked_up
                """,
                (
                    qkey,
                    result.query,
                    result.primary_translation,
                    result.phonetic,
                    result.kind,
                    payload,
                    now,
                    now,
                ),
            )

    def is_saved(self, query: str) -> bool:
        if not query:
            return False
        qkey = query.strip().lower()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT saved FROM vocabulary WHERE query_key = ?", (qkey,)
            ).fetchone()
        return bool(row and row["saved"])

    def toggle_saved(self, result: LookupResult) -> bool:
        """Kelimeyi/ifadeyi kelime defterine ekler veya çıkarır; yeni durumu döner."""
        if not result.query:
            return False
        qkey = result.query.strip().lower()
        now = time.time()
        payload = json.dumps(result.to_dict(), ensure_ascii=False)

        with self._connect() as conn:
            row = conn.execute(
                "SELECT saved FROM vocabulary WHERE query_key = ?", (qkey,)
            ).fetchone()
            if row is None:
                conn.execute(
                    """
                    INSERT INTO vocabulary(
                        query_key, query, primary_translation, phonetic, kind,
                        payload_json, saved, lookup_count, last_looked_up, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, 1, 1, ?, ?)
                    """,
                    (
                        qkey,
                        result.query,
                        result.primary_translation,
                        result.phonetic,
                        result.kind,
                        payload,
                        now,
                        now,
                    ),
                )
                return True

            new_saved = 0 if row["saved"] else 1
            conn.execute(
                """
                UPDATE vocabulary
                SET saved = ?, payload_json = ?, last_looked_up = ?
                WHERE query_key = ?
                """,
                (new_saved, payload, now, qkey),
            )
            return bool(new_saved)

    def list_entries(
        self,
        saved_only: bool = False,
        search: str = "",
        limit: int = 300,
    ) -> List[VocabEntry]:
        clauses = []
        params: list = []
        if saved_only:
            clauses.append("saved = 1")
        if search.strip():
            like = f"%{search.strip().lower()}%"
            clauses.append(
                "(LOWER(query) LIKE ? OR LOWER(primary_translation) LIKE ?)"
            )
            params.extend([like, like])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = (
            "SELECT query, primary_translation, phonetic, kind, saved, "
            "lookup_count, last_looked_up, payload_json "
            f"FROM vocabulary {where_sql} "
            "ORDER BY last_looked_up DESC LIMIT ?"
        )
        params.append(limit)

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()

        return [
            VocabEntry(
                query=r["query"],
                primary_translation=r["primary_translation"],
                phonetic=r["phonetic"],
                kind=r["kind"],
                saved=bool(r["saved"]),
                lookup_count=int(r["lookup_count"]),
                last_looked_up=float(r["last_looked_up"]),
                payload_json=r["payload_json"],
            )
            for r in rows
        ]

    def delete_entry(self, query: str) -> None:
        qkey = query.strip().lower()
        with self._connect() as conn:
            conn.execute("DELETE FROM vocabulary WHERE query_key = ?", (qkey,))

    def clear_cache(self) -> int:
        with self._connect() as conn:
            cur = conn.execute("DELETE FROM lookup_cache")
            return cur.rowcount

    def export_csv(self, output_path: Path, saved_only: bool = True) -> int:
        """Excel uyumlu UTF-8 BOM CSV olarak dışa aktarır."""
        entries = self.list_entries(saved_only=saved_only, limit=10000)
        with output_path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(
                ["İngilizce", "Türkçe", "Fonetik", "Tür", "Bağlam / Örnek", "Arama Sayısı"]
            )
            for e in entries:
                res = e.to_lookup_result()
                context_str = ""
                if res.context_notes:
                    n = res.context_notes[0]
                    context_str = n.definition_tr or n.definition_en
                    if n.example_en:
                        context_str += f" | Örnek: {n.example_en}"
                writer.writerow(
                    [
                        e.query,
                        e.primary_translation,
                        e.phonetic,
                        e.kind,
                        context_str,
                        e.lookup_count,
                    ]
                )
        return len(entries)

    def export_anki_tsv(self, output_path: Path, saved_only: bool = True) -> int:
        """Anki kartlarına doğrudan aktarılabilir sekmeli (TSV) dosya üretir."""
        entries = self.list_entries(saved_only=saved_only, limit=10000)
        with output_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, delimiter="\t")
            for e in entries:
                res = e.to_lookup_result()
                front = f"{e.query} {e.phonetic}".strip()
                back_parts = [f"<b>{e.primary_translation}</b>"]
                if res.context_notes:
                    n = res.context_notes[0]
                    if n.definition_tr:
                        back_parts.append(n.definition_tr)
                    if n.example_en:
                        ex = n.example_en
                        if n.example_tr:
                            ex += f" ({n.example_tr})"
                        back_parts.append(f"<i>{ex}</i>")
                writer.writerow([front, "<br>".join(back_parts)])
        return len(entries)
