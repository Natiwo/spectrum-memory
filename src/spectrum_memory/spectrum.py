"""Spectrum — classe principal."""

from __future__ import annotations

import builtins
import sys

from .embeddings import LocalEmbeddingProvider, NoopEmbeddingProvider
from .storage import SqliteStorage
from .types import (
    EmbeddingProvider,
    ListOptions,
    Memory,
    MemoryInput,
    ScopeInfo,
    SearchResult,
    SemanticSearchOptions,
    Stats,
    StorageProvider,
)


class Spectrum:
    """Memoria semantica persistente para agentes IA."""

    def __init__(
        self,
        *,
        db_path: str | None = None,
        storage: StorageProvider | None = None,
        embeddings: EmbeddingProvider | None = None,
        semantic: bool = True,
    ) -> None:
        self._storage: StorageProvider = storage or SqliteStorage(db_path)

        if embeddings:
            self._embeddings: EmbeddingProvider = embeddings
        elif semantic:
            self._embeddings = LocalEmbeddingProvider()
        else:
            self._embeddings = NoopEmbeddingProvider()

    def save(self, input: MemoryInput) -> Memory:
        """Salva ou atualiza uma memoria (upsert por scope+key)."""
        embedding: list[float] | None = None
        if self._embeddings.dimensions() > 0:
            try:
                embedding = self._embeddings.embed(input.value, "passage")
            except Exception as e:
                print(f"spectrum: memoria salva sem embedding ({e})", file=sys.stderr)
        return self._storage.save(input, embedding)

    def get(self, scope: str, key: str) -> Memory | None:
        """Recupera memoria por scope e key."""
        return self._storage.get(scope, key)

    def list(self, scope: str, options: ListOptions | None = None) -> builtins.list[Memory]:
        """Lista memorias de um scope."""
        return self._storage.list(scope, options)

    def delete(self, scope: str, key: str) -> bool:
        """Deleta uma memoria."""
        return self._storage.delete(scope, key)

    def search(
        self, query: str, scope: str | None = None, limit: int = 20
    ) -> builtins.list[SearchResult]:
        """Busca por keyword."""
        from .types import SearchOptions

        return self._storage.search(SearchOptions(query=query, scope=scope, limit=limit))

    def search_semantic(
        self,
        query: str,
        scope: str | None = None,
        limit: int = 20,
        threshold: float = 0.0,
    ) -> builtins.list[SearchResult]:
        """Busca por significado (embeddings). Rank-only por default (e5)."""
        if self._embeddings.dimensions() == 0:
            return self.search(query, scope, limit)
        embedding = self._embeddings.embed(query, "query")
        return self._storage.search_semantic(
            embedding,
            SemanticSearchOptions(query=query, scope=scope, limit=limit, threshold=threshold),
        )

    def reindex(self) -> int:
        """Re-embeda todas as memorias com o modelo atual (nao altera updated_at)."""
        if self._embeddings.dimensions() == 0:
            return 0
        memories = self._storage.list_all()
        for m in memories:
            self._storage.set_embedding(m.scope, m.key, self._embeddings.embed(m.value, "passage"))
        return len(memories)

    def list_scopes(self) -> builtins.list[ScopeInfo]:
        """Lista todos os scopes com contagem."""
        return self._storage.list_scopes()

    def stats(self) -> Stats:
        """Estatisticas do banco."""
        return self._storage.stats()

    def close(self) -> None:
        """Fecha conexao."""
        self._storage.close()
