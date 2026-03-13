"""MCP server para Spectrum."""

from __future__ import annotations

import sys

from .spectrum import Spectrum
from .types import MemoryInput


def main() -> None:
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError:
        print(
            "MCP server requer o pacote mcp. Instale com: pip install spectrum-memory[mcp]",
            file=sys.stderr,
        )
        sys.exit(1)

    mcp = FastMCP("Spectrum Memory")
    memory = Spectrum(semantic=True)

    @mcp.tool()
    def memory_save(
        scope: str, key: str, value: str, tags: list[str] | None = None
    ) -> dict[str, object]:
        """Salva ou atualiza uma memoria (upsert por scope+key)."""
        result = memory.save(MemoryInput(scope=scope, key=key, value=value, tags=tags))
        return {"scope": result.scope, "key": result.key, "updated_at": result.updated_at}

    @mcp.tool()
    def memory_get(scope: str, key: str) -> dict[str, object]:
        """Recupera uma memoria por scope e key."""
        result = memory.get(scope, key)
        if not result:
            return {"error": "Nao encontrado"}
        return {
            "scope": result.scope,
            "key": result.key,
            "value": result.value,
            "tags": result.tags,
            "updated_at": result.updated_at,
        }

    @mcp.tool()
    def memory_list(
        scope: str, prefix: str | None = None, limit: int = 100
    ) -> list[dict[str, object]]:
        """Lista memorias de um scope."""
        from .types import ListOptions

        results = memory.list(scope, ListOptions(prefix=prefix, limit=limit))
        return [{"scope": m.scope, "key": m.key, "value": m.value, "tags": m.tags} for m in results]

    @mcp.tool()
    def memory_delete(scope: str, key: str) -> dict[str, object]:
        """Deleta uma memoria."""
        deleted = memory.delete(scope, key)
        return {"deleted": deleted}

    @mcp.tool()
    def memory_search(
        query: str, scope: str | None = None, limit: int = 20
    ) -> list[dict[str, object]]:
        """Busca memorias por keyword."""
        results = memory.search(query, scope=scope, limit=limit)
        return [
            {
                "scope": r.memory.scope,
                "key": r.memory.key,
                "value": r.memory.value,
                "score": r.score,
                "match_type": r.match_type,
            }
            for r in results
        ]

    @mcp.tool()
    def memory_search_semantic(
        query: str, scope: str | None = None, limit: int = 20
    ) -> list[dict[str, object]]:
        """Busca memorias por significado (embeddings)."""
        results = memory.search_semantic(query, scope=scope, limit=limit)
        return [
            {
                "scope": r.memory.scope,
                "key": r.memory.key,
                "value": r.memory.value,
                "score": r.score,
                "match_type": r.match_type,
            }
            for r in results
        ]

    @mcp.tool()
    def memory_list_scopes() -> list[dict[str, object]]:
        """Lista todos os scopes com contagem de memorias."""
        scopes = memory.list_scopes()
        return [{"scope": s.scope, "count": s.count} for s in scopes]

    mcp.run()
