# AGENT.md — Spectrum setup playbook for AI agents (Python edition)

You are an AI agent reading this file. It teaches you how to install Spectrum, wire it into your harness, and use it as persistent memory. Follow the steps in order. Every step has a verification — do not proceed until it passes.

**What Spectrum is:** persistent semantic memory for AI agents. Local-first, single SQLite file (`~/.spectrum/spectrum.db`), embeddings via multilingual-e5-small (384D, runs locally, no API keys). Memories are organized in scopes and keys, searchable by keyword or by meaning. Every agent on this machine (Claude, Gemini, Codex, Node, Python) shares the same database — this package is the Python entry point to it.

---

## Step 1 — Install

```bash
pip install "spectrum-memory[all]"
```

`[all]` includes semantic search (`sentence-transformers`) and the MCP server. Minimal installs: bare `spectrum-memory` (keyword-only), `[semantic]`, `[mcp]`. With `uv`: `uv tool install "spectrum-memory[all]"`.

This installs the library, the CLI (`spm`) and the MCP server (`spectrum-mcp-py`).

**Verify:**

```bash
spm stats
```

Expected output: memory count, scope count and DB size.

Notes:
- The first save or semantic search downloads the embedding model (a few hundred MB, one time). Keyword commands (`get`, `list`, `search` without `--semantic`) never load the model.
- Without `[semantic]`, `spm save` still works — it saves without an embedding and prints a warning. Install the extra and run `spm reindex` to backfill.
- Custom DB location: set `SPECTRUM_DB_PATH=/path/to/spectrum.db`.

## Step 2 — Register the MCP server

Detect which harness you are running in and apply the matching configuration. If you are configuring for the user, ask which clients they use; configuring more than one is fine — they all share the database.

**Claude Code** — either run:

```bash
claude mcp add --scope user spectrum -- spectrum-mcp-py
```

or add to `~/.claude.json`:

```json
{
  "mcpServers": {
    "spectrum": { "command": "spectrum-mcp-py" }
  }
}
```

**Gemini CLI** — add to `~/.gemini/settings.json`:

```json
{
  "mcpServers": {
    "spectrum": { "command": "spectrum-mcp-py" }
  }
}
```

**Codex** — add to `~/.codex/config.toml`:

```toml
[mcp_servers.spectrum]
command = "spectrum-mcp-py"
```

**Verify:** restart the client and confirm the `spectrum` server exposes these tools: `memory_save`, `memory_get`, `memory_list`, `memory_delete`, `memory_search`, `memory_search_semantic`, `memory_list_scopes`. In Claude Code, `claude mcp list` must show `spectrum`.

If MCP is not available in your harness, skip this step — the `spm` CLI over shell provides the same operations.

## Step 3 — Teach your future self

Append the block below to the instruction file your harness loads on every session:

- Claude Code: `~/.claude/CLAUDE.md` (global) or the project's `CLAUDE.md`
- Gemini CLI: `GEMINI.md`
- Codex: `AGENTS.md`

If the file already has a Spectrum section, update it instead of duplicating. Append exactly this:

```markdown
## Memory (Spectrum)

Persistent memory via the `spectrum` MCP server (fallback: `spm` CLI). One SQLite DB
(`~/.spectrum/spectrum.db`) shared by all agents on this machine.

- **Recall before working:** when a task mentions a project, person or past decision,
  search first — `memory_search_semantic` for meaning ("which database did we pick?"),
  `memory_search` for exact terms. Scope the search when you know the project.
- **Save what you would otherwise re-derive:** decisions with their rationale, resolved
  incidents, user preferences, environment facts. One fact per key, written so a future
  session understands it without this conversation's context.
- **Conventions:** scopes `user/`, `project:<name>/`, `session/`, `technical/`;
  keys in kebab-case (`project:my-app/db-decision`); tags for cross-cutting themes.
- **Hygiene:** `memory_save` is an upsert by scope+key — update stale memories in place,
  delete wrong ones. Stale memory is worse than no memory.
- **Never store** secrets, tokens, passwords or PII. Spectrum is plain text on disk.
```

**Verify:** read the file back and confirm the block is present exactly once.

## Step 4 — Prove the loop

Run one full cycle end to end:

```bash
spm save technical/spectrum-setup "Spectrum installed and wired into this machine's agents via MCP" --tags setup
spm search --semantic "how was memory configured here?"
spm get technical/spectrum-setup
```

The semantic search must return the memory you just saved. If it does, setup is complete. You may delete the probe with `spm delete technical/spectrum-setup` or keep it as a marker.

---

## Working with Spectrum — the operating model

**Scopes are namespaces.** `user/` for who the user is, `project:<name>/` for per-project context, `session/` for session logs, `technical/` for reusable knowledge. Search does not cross scopes when you pass one — use that to keep personal notes out of project lookups.

**Keys are stable addresses.** `save` upserts by scope+key: saving to an existing key replaces the value and bumps `updated_at`, preserving `created_at`. Use this deliberately — a memory named `project:app/stack` should always hold the *current* stack.

**Keyword vs semantic.** Keyword search (`memory_search` / `spm search`) matches terms in key and value, accent- and case-insensitive ("sessao" finds "SESSÃO"). Semantic search (`memory_search_semantic` / `spm search --semantic`) matches meaning across languages — results are ranked by similarity; treat scores as ordering, not as absolute quality.

**When to save:** end of a task that produced a decision, a fix, or a discovery; when the user states a preference; when you learn an environment fact that took effort to find. When in doubt, ask yourself: "would a fresh session need to rediscover this?"

**As a library:**

```python
from spectrum_memory import Spectrum, MemoryInput

memory = Spectrum()
memory.save(MemoryInput(scope="project:app", key="stack", value="Next.js 15, PostgreSQL"))
results = memory.search_semantic("which frontend framework?")
memory.close()
```

**Maintenance:** `spm reindex` re-embeds every memory with the current model. Run it once after upgrading from a pre-0.3.0 version (the embedding model changed to multilingual-e5-small) or whenever memories saved without embeddings need backfilling.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `spm: command not found` | pip user bin not on PATH, or install went to another interpreter — reinstall with `pipx`/`uv tool install` |
| Save prints "memoria salva sem embedding" | `[semantic]` extra missing — `pip install "spectrum-memory[semantic]"`, then `spm reindex` |
| `spm reindex` fails with ImportError | same cause — install the `[semantic]` extra |
| Semantic search misses old memories | saved before the model change or without embeddings — `spm reindex` |
| Two agents, different memories | one of them uses a custom `SPECTRUM_DB_PATH` — unify it |
