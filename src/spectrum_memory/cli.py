"""CLI do Spectrum (spm)."""

from __future__ import annotations

import argparse
import sys

from .spectrum import Spectrum
from .types import MemoryInput


def parse_scope_key(path: str) -> tuple[str, str] | None:
    sep = path.rfind("/")
    if sep == -1:
        return None
    return path[:sep], path[sep + 1 :]


def cmd_save(memory: Spectrum, args: argparse.Namespace) -> None:
    parsed = parse_scope_key(args.path)
    if not parsed:
        print("Erro: formato deve ser scope/key (ex: user/nome)", file=sys.stderr)
        sys.exit(1)
    scope, key = parsed
    tags = [t.strip() for t in args.tags.split(",")] if args.tags else None
    result = memory.save(MemoryInput(scope=scope, key=key, value=args.value, tags=tags))
    print(f"Salvo: {result.scope}/{result.key}")


def cmd_get(memory: Spectrum, args: argparse.Namespace) -> None:
    parsed = parse_scope_key(args.path)
    if not parsed:
        print("Erro: formato deve ser scope/key", file=sys.stderr)
        sys.exit(1)
    scope, key = parsed
    result = memory.get(scope, key)
    if not result:
        print("Nao encontrado", file=sys.stderr)
        sys.exit(1)
    print(result.value)
    if result.tags:
        print(f"\nTags: {', '.join(result.tags)}")
    print(f"\nAtualizado: {result.updated_at}")


def cmd_delete(memory: Spectrum, args: argparse.Namespace) -> None:
    parsed = parse_scope_key(args.path)
    if not parsed:
        print("Erro: formato deve ser scope/key", file=sys.stderr)
        sys.exit(1)
    scope, key = parsed
    deleted = memory.delete(scope, key)
    print("Deletado" if deleted else "Nao encontrado")


def cmd_list(memory: Spectrum, args: argparse.Namespace) -> None:
    from .types import ListOptions

    options = ListOptions(prefix=args.prefix, limit=args.limit or 100)
    results = memory.list(args.scope, options)
    if not results:
        print("Nenhuma memoria nesse scope")
        return
    for m in results:
        tags = f" [{', '.join(m.tags)}]" if m.tags else ""
        print(f"{m.scope}/{m.key}{tags}")
        preview = m.value[:120] + ("..." if len(m.value) > 120 else "")
        print(f"  {preview}")
        print()
    print(f"Total: {len(results)}")


def cmd_search(memory: Spectrum, args: argparse.Namespace) -> None:
    limit = args.limit or 20
    if args.semantic:
        results = memory.search_semantic(args.query, scope=args.scope, limit=limit)
    else:
        results = memory.search(args.query, scope=args.scope, limit=limit)

    if not results:
        print("Nenhum resultado")
        return
    for r in results:
        print(f"[{r.score:.2f}] {r.memory.scope}/{r.memory.key} ({r.match_type})")
        preview = r.memory.value[:120] + ("..." if len(r.memory.value) > 120 else "")
        print(f"  {preview}")
        print()
    print(f"Total: {len(results)}")


def cmd_reindex(memory: Spectrum, _args: argparse.Namespace) -> None:
    try:
        count = memory.reindex()
    except ImportError as e:
        print(f"Erro: {e}", file=sys.stderr)
        sys.exit(1)
    print(f"Reindexadas: {count} memorias")


def cmd_scopes(memory: Spectrum, _args: argparse.Namespace) -> None:
    scopes = memory.list_scopes()
    if not scopes:
        print("Nenhum scope")
        return
    for s in scopes:
        print(f"{s.scope} ({s.count})")
    print(f"\nTotal: {len(scopes)} scopes")


def cmd_stats(memory: Spectrum, _args: argparse.Namespace) -> None:
    stats = memory.stats()
    print(f"Memorias: {stats.total_memories}")
    print(f"Scopes: {stats.total_scopes}")
    print(f"Banco: {stats.db_size_bytes / 1024:.1f} KB")


def main() -> None:
    parser = argparse.ArgumentParser(prog="spm", description="Spectrum Memory CLI")
    sub = parser.add_subparsers(dest="command")

    # save
    p_save = sub.add_parser("save", help="Salvar memoria")
    p_save.add_argument("path", help="scope/key (ex: user/nome)")
    p_save.add_argument("value", help="Valor da memoria")
    p_save.add_argument("--tags", help="Tags separadas por virgula")

    # get
    p_get = sub.add_parser("get", help="Recuperar memoria")
    p_get.add_argument("path", help="scope/key")

    # delete
    p_del = sub.add_parser("delete", help="Deletar memoria")
    p_del.add_argument("path", help="scope/key")

    # list
    p_list = sub.add_parser("list", help="Listar memorias de um scope")
    p_list.add_argument("scope", help="Scope")
    p_list.add_argument("--prefix", help="Filtrar por prefixo da key")
    p_list.add_argument("--limit", type=int, help="Limite de resultados")

    # search
    p_search = sub.add_parser("search", help="Buscar memorias")
    p_search.add_argument("query", help="Termo de busca")
    p_search.add_argument("--scope", help="Filtrar por scope")
    p_search.add_argument("--semantic", action="store_true", help="Busca semantica")
    p_search.add_argument("--limit", type=int, help="Limite de resultados")

    # reindex
    sub.add_parser("reindex", help="Re-embedar todas as memorias com o modelo atual")

    # scopes
    sub.add_parser("scopes", help="Listar scopes")

    # stats
    sub.add_parser("stats", help="Estatisticas do banco")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(0)

    memory = Spectrum()

    handlers = {
        "save": cmd_save,
        "get": cmd_get,
        "delete": cmd_delete,
        "list": cmd_list,
        "search": cmd_search,
        "reindex": cmd_reindex,
        "scopes": cmd_scopes,
        "stats": cmd_stats,
    }

    handler = handlers.get(args.command)
    if handler:
        handler(memory, args)

    memory.close()
