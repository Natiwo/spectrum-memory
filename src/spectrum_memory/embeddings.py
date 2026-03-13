"""Embedding providers."""

from __future__ import annotations


class NoopEmbeddingProvider:
    """Retorna vetores vazios. Usado quando semantico esta desabilitado."""

    def embed(self, text: str) -> list[float]:
        return []

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [[] for _ in texts]

    def dimensions(self) -> int:
        return 0


class LocalEmbeddingProvider:
    """Embeddings locais via sentence-transformers (all-MiniLM-L6-v2, 384D)."""

    def __init__(self) -> None:
        self._model: object | None = None

    def _get_model(self) -> object:
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer("all-MiniLM-L6-v2")
            except ImportError as e:
                raise ImportError(
                    "Busca semantica requer sentence-transformers. "
                    "Instale com: pip install spectrum-memory[semantic]"
                ) from e
        return self._model

    def embed(self, text: str) -> list[float]:
        model = self._get_model()
        # sentence-transformers retorna numpy array
        vector = model.encode(text, normalize_embeddings=True)  # type: ignore[union-attr]
        return vector.tolist()  # type: ignore[union-attr]

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        model = self._get_model()
        vectors = model.encode(texts, normalize_embeddings=True)  # type: ignore[union-attr]
        return [v.tolist() for v in vectors]  # type: ignore[union-attr]

    def dimensions(self) -> int:
        return 384
