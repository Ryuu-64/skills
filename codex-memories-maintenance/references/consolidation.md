# Consolidation

Use this when updating `MEMORY.md`, `memory_summary.md`, or other Markdown files in the memories folder.

## Evidence Order

Prefer sources in this order:

1. Explicit user-provided memory notes or requested edits.
2. `rollout_summaries/*.md` created as durable summaries.
3. `raw_memories.md` when it contains substantive entries.
4. Existing `MEMORY.md` and `memory_summary.md`.
5. Extension data after reading the matching `extensions/*/instructions.md`.

Do not infer stable preferences or project facts from missing data, empty directories, placeholder text, or procedural instructions alone.

## Content Types

Keep these categories distinct:

- `fact`: stable local or cross-repository fact.
- `preference`: durable user preference supported by evidence.
- `experience`: reusable outcome from a prior task.
- `rule`: procedure the agent should follow in future tasks.
- `index`: pointer to another authoritative file, repository, or wiki page.

When a single item has an authoritative repo or wiki owner, memory should store a short index and path, not duplicate the full body.

## Empty State

If `raw_memories.md` is a placeholder and `rollout_summaries/` is empty, keep the memory files minimal. Record that there is no substantive durable evidence yet, and do not create invented user profile, preference, or project sections.

## Writeback

After editing:

1. Re-read changed files.
2. Check that future agents can understand them without the current conversation.
3. Check that any item derived from extension data is marked according to that extension's rules.
4. Report skipped inputs and why they were not promoted.
