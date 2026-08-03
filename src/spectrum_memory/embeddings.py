"""Embedding providers."""

from __future__ import annotations

MODEL_ID = "intfloat/multilingual-e5-small"


class NoopEmbeddingProvider:
    """Retorna vetores vazios. Usado quando semantico esta desabilitado."""

    def embed(self, text: str, kind: str = "passage") -> list[float]:
        return []

    def embed_batch(self, texts: list[str], kind: str = "passage") -> list[list[float]]:
        return [[] for _ in texts]

    def dimensions(self) -> int:
        return 0


class LocalEmbeddingProvider:
    """Embeddings locais via sentence-transformers (multilingual-e5-small, 384D).

    O modelo e5 exige prefixos `query:` / `passage:` no input.
    """

    def __init__(self) -> None:
        self._model: object | None = None

    def _get_model(self) -> object:
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(MODEL_ID)
            except ImportError as e:
                raise ImportError(
                    "Busca semantica requer sentence-transformers. "
                    "Instale com: pip install spectrum-memory[semantic]"
                ) from e
        return self._model

    def embed(self, text: str, kind: str = "passage") -> list[float]:
        model = self._get_model()
        # sentence-transformers retorna numpy array
        vector = model.encode(f"{kind}: {text}", normalize_embeddings=True)  # type: ignore[union-attr]
        return vector.tolist()  # type: ignore[union-attr]

    def embed_batch(self, texts: list[str], kind: str = "passage") -> list[list[float]]:
        model = self._get_model()
        prefixed = [f"{kind}: {t}" for t in texts]
        vectors = model.encode(prefixed, normalize_embeddings=True)  # type: ignore[union-attr]
        return [v.tolist() for v in vectors]  # type: ignore[union-attr]

    def dimensions(self) -> int:
        return 384
