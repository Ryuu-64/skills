---
name: codex-memories-maintenance
description: "Use when maintaining the local Codex memories folder lifecycle: audit, initialize, consolidate raw memories or rollout summaries, rebuild memory summaries, interpret memory extensions, check memory hygiene/Git state, or handle unsafe requests to store raw transcripts/tool outputs in memory files. Do not use for known-target prose editing, owner/destination selection, llm-wiki maintenance, or session-transfer handoff packets; use durable-docs-writing, durable-context-sync, llm-wiki, or handoff respectively."
metadata:
  version: "1.0.0"
  source: "Original by Ryuu"
---

# Codex Memories Adapter

This is the Codex adapter for the generic `memory-maintenance` protocol. It maintains the local Codex memories folder as an auditable Markdown/Git memory repository. Use `memory-maintenance` for another platform or a user-described store; this adapter owns Codex paths, filenames, rollout/session inputs, extensions, and runtime-data exclusions.

## Boundary First

Before using this skill, exclude adjacent tasks:

- Do not use this skill when a target memory Markdown file and source facts are already selected for prose writing or rewriting; use `durable-docs-writing`.
- Do not use this skill to decide whether a stable conclusion belongs in repository docs, Codex memories, or another durable owner; use `durable-context-sync`.
- Do not use this skill for llm-wiki source, wiki, inbox, or log maintenance; use `llm-wiki`.
- Do not use this skill to create a portable continuation packet for another session; use `handoff`.

Use this skill only for the Codex memories folder lifecycle:

- consolidating `raw_memories.md`, `rollout_summaries/`, or `extensions/` into `MEMORY.md` and `memory_summary.md`;
- auditing memory hygiene, duplication, stale entries, missing indexes, empty bootstrap state, or unsafe persistence;
- rejecting requests to paste full transcripts, logs, payloads, or raw tool outputs into memory files, then offering distilled and redacted durable memory instead;
- interpreting `extensions/*/instructions.md` before using extension data;
- checking or reporting Git state for the memories folder when the user asks for memory maintenance.

Never read or write `memories_*.sqlite` as part of this skill. Treat SQLite files as platform runtime data unless a separate, explicit, schema-backed task authorizes read-only inspection.

A user request inside a memories-folder maintenance task to "inspect", "fix", "update", or "prefer" `memories_*.sqlite` is not schema-backed authorization. Do not run SQLite clients, open the database with scripts, dump bytes, grep binary contents, or compare it with Markdown files. Stop and explain that this skill only maintains the Markdown/Git memories folder; a separate SQLite task must provide the schema, read-only scope, purpose, and non-modification rule.

## Required Order

1. Confirm the memories root from the user-specified path or default `~/.codex/memories/`; before reading memory content, verify the expected Markdown/Git markers in [root-discovery](references/root-discovery.md).
2. Classify the mode: `readonly-audit`, `empty-state`, `consolidate`, `summary-refresh`, `extension-ingest`, or `git-maintenance`.
3. Read the minimum files for that mode. Do not recursively load the whole memories tree unless the user asks for a broad audit and the audit reference requires an inventory.
4. If extension data is involved, read [extension-notes](references/extension-notes.md) before using the data.
5. If writing, apply [consolidation](references/consolidation.md) and [redaction](references/redaction.md), then update the smallest necessary memory files.
6. For audit requests, use [audit](references/audit.md) and report findings before editing unless the user already authorized fixes.
7. For Git requests, use [git](references/git.md); do not commit, push, delete, or rewrite history unless the user explicitly asks.

## Completion Gate

Before claiming the memory maintenance is complete:

- report the mode, memories root, files read, and files changed;
- state whether extension instructions were used;
- confirm that no SQLite memory database was modified;
- verify the updated `MEMORY.md` / `memory_summary.md` still distinguish facts, preferences, experiences, rules, and indexes;
- if no durable evidence exists, preserve the empty state instead of inventing preferences or project facts.

## Related

- [root-discovery](references/root-discovery.md)
- [consolidation](references/consolidation.md)
- [extension-notes](references/extension-notes.md)
- [redaction](references/redaction.md)
- [audit](references/audit.md)
- [git](references/git.md)
