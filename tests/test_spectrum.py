"""Testes do Spectrum Python."""

from __future__ import annotations

import os
import tempfile

import pytest

from spectrum_memory import Spectrum
from spectrum_memory.types import ListOptions, MemoryInput


@pytest.fixture
def memory() -> Spectrum:
    """Cria instancia com DB temporario."""
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    m = Spectrum(db_path=path, semantic=False)
    yield m  # type: ignore[misc]
    m.close()
    os.unlink(path)
    # Limpa WAL e SHM se existirem
    for ext in ("-wal", "-shm"):
        p = path + ext
        if os.path.exists(p):
            os.unlink(p)


class TestSaveAndGet:
    def test_save_and_retrieve(self, memory: Spectrum) -> None:
        result = memory.save(MemoryInput(scope="test", key="k1", value="valor1"))
        assert result.scope == "test"
        assert result.key == "k1"
        assert result.value == "valor1"

        got = memory.get("test", "k1")
        assert got is not None
        assert got.value == "valor1"

    def test_save_with_tags(self, memory: Spectrum) -> None:
        memory.save(MemoryInput(scope="test", key="k1", value="v", tags=["a", "b"]))
        got = memory.get("test", "k1")
        assert got is not None
        assert got.tags == ["a", "b"]

    def test_upsert(self, memory: Spectrum) -> None:
        memory.save(MemoryInput(scope="test", key="k1", value="v1"))
        memory.save(MemoryInput(scope="test", key="k1", value="v2"))
        got = memory.get("test", "k1")
        assert got is not None
        assert got.value == "v2"

    def test_get_nonexistent(self, memory: Spectrum) -> None:
        assert memory.get("nope", "nope") is None


class TestDelete:
    def test_delete_existing(self, memory: Spectrum) -> None:
        memory.save(MemoryInput(scope="test", key="k1", value="v"))
        assert memory.delete("test", "k1") is True
        assert memory.get("test", "k1") is None

    def test_delete_nonexistent(self, memory: Spectrum) -> None:
        assert memory.delete("nope", "nope") is False


class TestList:
    def test_list_scope(self, memory: Spectrum) -> None:
        memory.save(MemoryInput(scope="s1", key="a", value="1"))
        memory.save(MemoryInput(scope="s1", key="b", value="2"))
        memory.save(MemoryInput(scope="s2", key="c", value="3"))
        results = memory.list("s1")
        assert len(results) == 2

    def test_list_with_prefix(self, memory: Spectrum) -> None:
        memory.save(MemoryInput(scope="s1", key="config-a", value="1"))
        memory.save(MemoryInput(scope="s1", key="config-b", value="2"))
        memory.save(MemoryInput(scope="s1", key="other", value="3"))
        results = memory.list("s1", ListOptions(prefix="config"))
        assert len(results) == 2

    def test_list_empty(self, memory: Spectrum) -> None:
        assert memory.list("empty") == []

    def test_list_with_limit(self, memory: Spectrum) -> None:
        for i in range(5):
            memory.save(MemoryInput(scope="s1", key=f"k{i}", value=f"v{i}"))
        results = memory.list("s1", ListOptions(limit=3))
        assert len(results) == 3


class TestSearch:
    def test_keyword_search(self, memory: Spectrum) -> None:
        memory.save(MemoryInput(scope="s1", key="stack", value="PostgreSQL e Redis"))
        memory.save(MemoryInput(scope="s1", key="orm", value="Drizzle ORM"))
        results = memory.search("postgresql")
        assert len(results) == 1
        assert results[0].memory.key == "stack"

    def test_keyword_search_scoped(self, memory: Spectrum) -> None:
        memory.save(MemoryInput(scope="s1", key="k1", value="python"))
        memory.save(MemoryInput(scope="s2", key="k2", value="python"))
        results = memory.search("python", scope="s1")
        assert len(results) == 1

    def test_search_no_results(self, memory: Spectrum) -> None:
        assert memory.search("xyzzy") == []

    def test_semantic_fallback_without_embeddings(self, memory: Spectrum) -> None:
        """Sem embeddings, search_semantic faz fallback pra keyword."""
        memory.save(MemoryInput(scope="s1", key="k1", value="postgresql database"))
        results = memory.search_semantic("postgresql")
        assert len(results) == 1


class TestScopes:
    def test_list_scopes(self, memory: Spectrum) -> None:
        memory.save(MemoryInput(scope="a", key="k1", value="v"))
        memory.save(MemoryInput(scope="b", key="k1", value="v"))
        memory.save(MemoryInput(scope="b", key="k2", value="v"))
        scopes = memory.list_scopes()
        assert len(scopes) == 2
        scope_map = {s.scope: s.count for s in scopes}
        assert scope_map["a"] == 1
        assert scope_map["b"] == 2

    def test_list_scopes_empty(self, memory: Spectrum) -> None:
        assert memory.list_scopes() == []


class TestStats:
    def test_stats(self, memory: Spectrum) -> None:
        memory.save(MemoryInput(scope="s1", key="k1", value="v"))
        memory.save(MemoryInput(scope="s2", key="k2", value="v"))
        stats = memory.stats()
        assert stats.total_memories == 2
        assert stats.total_scopes == 2
        assert stats.db_size_bytes > 0
