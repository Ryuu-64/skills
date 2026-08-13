# Codex Adapter

Select this adapter only for an explicit Codex memories folder or Codex profile.
It supplies the `~/.codex/memories/` root, Markdown entry points, rollout
summaries, extensions, Git conventions, and runtime-data exclusions.

## Boundary

Use this adapter for:

- consolidating `raw_memories.md`, `rollout_summaries/`, or `extensions/` into
  `MEMORY.md` and `memory_summary.md`;
- auditing memory hygiene, duplication, stale entries, missing indexes, empty
  bootstrap state, or unsafe persistence;
- rejecting requests to persist full transcripts, logs, payloads, credentials,
  or raw tool output and offering distilled, redacted memory instead;
- interpreting `extensions/*/instructions.md` before using extension data;
- checking Git state for the memories folder when memory maintenance requires it.

Use `durable-docs-writing` when a target Markdown file and source facts are
already selected for prose editing. Use `durable-context-sync` when the owner or
destination is unresolved, `llm-wiki` for llm-wiki maintenance, and `handoff`
for continuation packets.

## Runtime data boundary

Never read or write `memories_*.sqlite` under this adapter. Treat it as platform
runtime data unless a separate task supplies an explicit schema, read-only
scope, purpose, and non-modification rule. A request inside ordinary memories
maintenance to inspect, fix, compare, or prefer the database is not sufficient
authorization.

## Required order

1. Confirm the memories root from an explicit path or `~/.codex/memories/`, then
   apply [Codex root discovery](codex-root-discovery.md) before reading content.
2. Classify the mode as `readonly-audit`, `empty-state`, `consolidate`,
   `summary-refresh`, `extension-ingest`, or `git-maintenance`.
3. Read only the minimum files for that mode. Do not recursively load the whole
   tree unless a broad audit requires an inventory.
4. For extension data, read [Codex extension notes](codex-extension-notes.md)
   before using the data.
5. For writes, apply [consolidation](consolidation.md) and
   [redaction](redaction.md), then update the smallest necessary memory files.
6. For audits, apply [audit](audit.md) and report before editing unless fixes
   were already authorized.
7. For Git requests, apply [Codex Git maintenance](codex-git.md). Do not commit,
   push, delete, or rewrite history unless explicitly requested.

## Completion gate

- Report the memories root, mode, files read, files changed, and whether
  extension instructions were used.
- Confirm that no SQLite memory database was modified.
- Verify that `MEMORY.md` and `memory_summary.md` still distinguish facts,
  preferences, experiences, rules, and indexes.
- Preserve an empty state when no durable evidence exists.
