"""Spectrum — Persistent semantic memory for AI agents."""

from .spectrum import Spectrum
from .types import (
    EmbeddingProvider,
    ListOptions,
    Memory,
    MemoryInput,
    ScopeInfo,
    SearchOptions,
    SearchResult,
    SemanticSearchOptions,
    Stats,
    StorageProvider,
)

__version__ = "0.1.0"

__all__ = [
    "Spectrum",
    "EmbeddingProvider",
    "ListOptions",
    "Memory",
    "MemoryInput",
    "ScopeInfo",
    "SearchOptions",
    "SearchResult",
    "SemanticSearchOptions",
    "Stats",
    "StorageProvider",
]
