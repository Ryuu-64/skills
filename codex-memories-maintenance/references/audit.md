# Audit

Use this for readonly audits or pre-fix reports.

## Audit Surfaces

Check only the surfaces needed by the request:

- root markers and empty-state signals;
- whether `MEMORY.md` and `memory_summary.md` agree;
- whether `raw_memories.md` and `rollout_summaries/` contain unconsolidated substantive entries;
- whether extension notes have been interpreted with their instructions;
- whether entries have source, scope, age, and type;
- whether sensitive or transient content was promoted;
- whether memory duplicates a repo doc or llm-wiki page instead of pointing to it.

## Output

Lead with findings, grouped by severity:

- `blocking`: unsafe, contradictory, or misleading durable memory.
- `actionable`: stale, duplicated, unconsolidated, or missing provenance.
- `informational`: empty state, minor organization issue, or optional cleanup.

For read-only audits, state exactly what would be changed and why no files were written.
