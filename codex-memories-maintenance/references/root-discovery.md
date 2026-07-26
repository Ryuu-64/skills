# Root Discovery

Use this before reading memory content.

## Default Root

If the user does not provide a path, use:

```text
~/.codex/memories/
```

On Windows this normally resolves under the current user's profile. Do not write an absolute user-specific path into durable outputs unless the user explicitly needs that exact path.

## Marker Check

A Codex memories folder should contain at least one of these authoritative entry files:

- `MEMORY.md`
- `memory_summary.md`
- `raw_memories.md`

Optional but expected supporting areas:

- `rollout_summaries/`
- `extensions/`
- `.git/`

If none of the entry files exist, stop and report that the selected directory is not confirmed as a Codex memories folder.

## Read Scope

Start with file names, sizes, and timestamps, then read only the entry files needed for the selected mode. Do not read archived sessions, SQLite databases, generated images, browser state, logs, or unrelated Codex home files.
