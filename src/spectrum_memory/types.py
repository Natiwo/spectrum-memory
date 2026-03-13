"""Tipos do Spectrum."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass
class Memory:
    scope: str
    key: str
    value: str
    tags: list[str] = field(default_factory=list)
    embedding: list[float] | None = None
    created_at: str = ""
    updated_at: str = ""


@dataclass
class MemoryInput:
    scope: str
    key: str
    value: str
    tags: list[str] | None = None


@dataclass
class SearchResult:
    memory: Memory
    score: float
    match_type: str  # "keyword" | "semantic"


@dataclass
class ListOptions:
    prefix: str | None = None
    limit: int = 100
    offset: int = 0


@dataclass
class SearchOptions:
    query: str
    scope: str | None = None
    limit: int = 20


@dataclass
class SemanticSearchOptions(SearchOptions):
    threshold: float = 0.3


@dataclass
class ScopeInfo:
    scope: str
    count: int


@dataclass
class Stats:
    total_memories: int
    total_scopes: int
    db_size_bytes: int


class EmbeddingProvider(Protocol):
    def embed(self, text: str) -> list[float]: ...
    def embed_batch(self, texts: list[str]) -> list[list[float]]: ...
    def dimensions(self) -> int: ...


class StorageProvider(Protocol):
    def save(self, input: MemoryInput, embedding: list[float] | None = None) -> Memory: ...
    def get(self, scope: str, key: str) -> Memory | None: ...
    def list(self, scope: str, options: ListOptions | None = None) -> list[Memory]: ...
    def delete(self, scope: str, key: str) -> bool: ...
    def search(self, options: SearchOptions) -> list[SearchResult]: ...
    def search_semantic(
        self, embedding: list[float], options: SemanticSearchOptions
    ) -> list[SearchResult]: ...
    def list_scopes(self) -> list[ScopeInfo]: ...
    def stats(self) -> Stats: ...
    def close(self) -> None: ...
