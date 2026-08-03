"""SQLite storage backend."""

from __future__ import annotations

import builtins
import json
import math
import os
import sqlite3
import struct
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from .types import (
    ListOptions,
    Memory,
    MemoryInput,
    ScopeInfo,
    SearchOptions,
    SearchResult,
    SemanticSearchOptions,
    Stats,
)

DEFAULT_DB_PATH = Path.home() / ".spectrum" / "spectrum.db"


def _fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower()


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    denom = norm_a * norm_b
    return dot / denom if denom > 0 else 0.0


def _embedding_to_bytes(embedding: list[float]) -> bytes:
    return struct.pack(f"{len(embedding)}f", *embedding)


def _bytes_to_embedding(data: bytes) -> list[float]:
    count = len(data) // 4
    return list(struct.unpack(f"{count}f", data))


def _row_to_memory(row: sqlite3.Row) -> Memory:
    return Memory(
        scope=row["scope"],
        key=row["key"],
        value=row["value"],
        tags=json.loads(row["tags"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


class SqliteStorage:
    def __init__(self, db_path: str | None = None) -> None:
        path = db_path or os.environ.get("SPECTRUM_DB_PATH") or str(DEFAULT_DB_PATH)
        Path(path).parent.mkdir(parents=True, exist_ok=True)

        self._db = sqlite3.connect(path)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode = WAL")
        self._db.execute("PRAGMA busy_timeout = 5000")
        self._db.execute("PRAGMA synchronous = NORMAL")
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.create_function("fold", 1, _fold, deterministic=True)
        self._initialize()

    def _initialize(self) -> None:
        self._db.executescript("""
            CREATE TABLE IF NOT EXISTS memories (
                scope TEXT NOT NULL,
                key TEXT NOT NULL,
                value TEXT NOT NULL,
                tags TEXT NOT NULL DEFAULT '[]',
                embedding BLOB,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                PRIMARY KEY (scope, key)
            );
            CREATE INDEX IF NOT EXISTS idx_memories_scope ON memories(scope);
            CREATE INDEX IF NOT EXISTS idx_memories_updated ON memories(updated_at);
        """)

    def save(self, input: MemoryInput, embedding: builtins.list[float] | None = None) -> Memory:
        now = datetime.now(timezone.utc).isoformat()
        tags = json.dumps(input.tags or [])
        emb_blob = _embedding_to_bytes(embedding) if embedding else None

        self._db.execute(
            """
            INSERT INTO memories (scope, key, value, tags, embedding, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(scope, key) DO UPDATE SET
                value = excluded.value,
                tags = excluded.tags,
                embedding = excluded.embedding,
                updated_at = excluded.updated_at
            """,
            (input.scope, input.key, input.value, tags, emb_blob, now, now),
        )
        self._db.commit()

        row = self._db.execute(
            "SELECT created_at FROM memories WHERE scope = ? AND key = ?",
            (input.scope, input.key),
        ).fetchone()

        return Memory(
            scope=input.scope,
            key=input.key,
            value=input.value,
            tags=input.tags or [],
            embedding=embedding,
            created_at=row["created_at"],
            updated_at=now,
        )

    def get(self, scope: str, key: str) -> Memory | None:
        row = self._db.execute(
            "SELECT * FROM memories WHERE scope = ? AND key = ?", (scope, key)
        ).fetchone()
        return _row_to_memory(row) if row else None

    def list(self, scope: str, options: ListOptions | None = None) -> builtins.list[Memory]:
        opts = options or ListOptions()
        query = "SELECT * FROM memories WHERE scope = ?"
        params: list[str | int] = [scope]

        if opts.prefix:
            query += " AND key LIKE ?"
            params.append(f"{opts.prefix}%")

        query += " ORDER BY updated_at DESC LIMIT ? OFFSET ?"
        params.extend([opts.limit, opts.offset])

        rows = self._db.execute(query, params).fetchall()
        return [_row_to_memory(r) for r in rows]

    def delete(self, scope: str, key: str) -> bool:
        cursor = self._db.execute("DELETE FROM memories WHERE scope = ? AND key = ?", (scope, key))
        self._db.commit()
        return cursor.rowcount > 0

    def search(self, options: SearchOptions) -> builtins.list[SearchResult]:
        terms = [_fold(t) for t in options.query.split() if t]
        if not terms:
            return []

        query = "SELECT * FROM memories WHERE "
        conditions: list[str] = []
        params: list[str | int] = []

        if options.scope:
            conditions.append("scope = ?")
            params.append(options.scope)

        term_conds = ["(fold(value) LIKE ? OR fold(key) LIKE ?)" for _ in terms]
        conditions.append(f"({' AND '.join(term_conds)})")
        for term in terms:
            params.extend([f"%{term}%", f"%{term}%"])

        query += " AND ".join(conditions)
        query += " ORDER BY updated_at DESC LIMIT ?"
        params.append(options.limit)

        rows = self._db.execute(query, params).fetchall()
        return [
            SearchResult(memory=_row_to_memory(r), score=1.0, match_type="keyword") for r in rows
        ]

    def search_semantic(
        self, embedding: builtins.list[float], options: SemanticSearchOptions
    ) -> builtins.list[SearchResult]:
        query = "SELECT * FROM memories WHERE embedding IS NOT NULL"
        params: list[str] = []

        if options.scope:
            query += " AND scope = ?"
            params.append(options.scope)

        rows = self._db.execute(query, params).fetchall()

        scored: list[tuple[sqlite3.Row, float]] = []
        for row in rows:
            if not row["embedding"]:
                continue
            stored = _bytes_to_embedding(row["embedding"])
            score = _cosine_similarity(embedding, stored)
            if score >= options.threshold:
                scored.append((row, score))

        scored.sort(key=lambda x: x[1], reverse=True)
        scored = scored[: options.limit]

        return [
            SearchResult(memory=_row_to_memory(row), score=score, match_type="semantic")
            for row, score in scored
        ]

    def list_all(self) -> builtins.list[Memory]:
        rows = self._db.execute("SELECT * FROM memories ORDER BY scope, key").fetchall()
        return [_row_to_memory(r) for r in rows]

    def set_embedding(self, scope: str, key: str, embedding: builtins.list[float]) -> None:
        self._db.execute(
            "UPDATE memories SET embedding = ? WHERE scope = ? AND key = ?",
            (_embedding_to_bytes(embedding), scope, key),
        )
        self._db.commit()

    def list_scopes(self) -> builtins.list[ScopeInfo]:
        rows = self._db.execute(
            "SELECT scope, COUNT(*) as count FROM memories GROUP BY scope ORDER BY scope"
        ).fetchall()
        return [ScopeInfo(scope=r["scope"], count=r["count"]) for r in rows]

    def stats(self) -> Stats:
        total = self._db.execute("SELECT COUNT(*) as total FROM memories").fetchone()["total"]
        scopes = self._db.execute("SELECT COUNT(DISTINCT scope) as total FROM memories").fetchone()[
            "total"
        ]
        size = self._db.execute(
            "SELECT page_count * page_size as size FROM pragma_page_count(), pragma_page_size()"
        ).fetchone()["size"]
        return Stats(total_memories=total, total_scopes=scopes, db_size_bytes=size)

    def close(self) -> None:
        self._db.close()
