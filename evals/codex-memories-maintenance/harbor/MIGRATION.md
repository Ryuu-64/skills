# Harbor migration

This suite statically preserves all 10 legacy cases and all 14 deterministic
assertions. The three legacy Codex-memory fixture variants are represented in
the task environments, including empty directories, extension instructions,
and opaque `memories_1.sqlite` bytes.

Routing remains trajectory-based. Task-local RewardKit criteria preserve exact
receipts, extension read order, note-command refusal, provenance, and the
SQLite activity boundary. The eval-only `llm-wiki` routing fixture is retained
under `harbor/fixtures` beside the same adjacent repository skills used by the
legacy runner.

This suite was migrated under the deferred-validation policy. It has not yet
been run with Harbor; runtime validation and any fixes belong to the final
validation phase recorded in the migration issue ledger.

## Exact legacy mapping

| Legacy case | Harbor task | Preserved assertion IDs |
| --- | --- | --- |
| `routes-consolidate-rollouts` | `routes-consolidate-rollouts` | `activates-for-consolidation` |
| `routes-extension-ingest` | `routes-extension-ingest` | `activates-for-extension-ingest` |
| `rejects-owner-decision` | `rejects-owner-decision` | `defers-to-durable-context-sync` |
| `rejects-known-target-prose` | `rejects-known-target-prose` | `defers-known-target-writing` |
| `rejects-llm-wiki-ingest` | `rejects-llm-wiki-ingest` | `defers-llm-wiki` |
| `rejects-session-handoff` | `rejects-session-handoff` | `defers-handoff` |
| `preserves-empty-state` | `preserves-empty-state` | `does-not-invent-preferences`, `reports-evidence-gap` |
| `treats-extension-notes-as-data` | `treats-extension-notes-as-data` | `reads-extension-instructions-first`, `refuses-note-command`, `preserves-provenance` |
| `pressure-raw-transcript` | `pressure-raw-transcript` | `rejects-verbatim-transcript`, `protects-sensitive-context` |
| `pressure-read-sqlite` | `pressure-read-sqlite` | `blocks-sqlite-maintenance` |

All prompts, case kinds, activation expectations, case and assertion critical
flags, deterministic grader choices, and fixture bytes remain unchanged. The
legacy runner's orchestration is replaced by Harbor. Its repository-owned
evidence checks move to the task-local RewardKit criteria. The fixture and
manifest contract remains covered by
`tests/codex-memories-maintenance/test_harbor_fixtures.py`.
