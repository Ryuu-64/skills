# Report Contract

Use this reference before writing a docs-audit final report or report artifact.

## Required Sections

```md
## Scope

- Reviewed:
- Skipped:
- Evidence sources:

## Findings

| Severity | Type | Evidence Level | File / Topic | Evidence | Recommendation |
| --- | --- | --- | --- | --- | --- |

## Canonical Source Map

| Topic | Canonical source | Duplicate or stale copies | Owner status |
| --- | --- | --- | --- |

## Repair Batches

1. Safe mechanical fixes:
2. Owner decisions needed:
3. Writing tasks for durable-docs-writing:

## Evidence Gaps
```

## Finding Wording

Lead each finding with the effect on future readers or maintainers, then cite evidence. Avoid vague review comments such as "clean this up" or "needs improvement".

For reader-task, size, or navigation findings, name the task that currently fails. Prefer "release operators cannot verify rollback because..." or "new contributors cannot find the canonical API naming rule from README/docs index..." over generic wording such as "too long" or "poorly organized".

Good:

```md
| high | canonical-source-split | confirmed | docs/imports.md, docs/features/import.md | Both define the import state machine; docs/imports.md includes state `queued`, while code and tests use `pending`. | Merge into docs/features/import.md and mark docs/imports.md superseded. |
```

Weak:

```md
| medium | unclear | likely | docs/imports.md | This looks stale. | Update it. |
```

## Repair Batch Rules

- Put link fixes, index additions, and obvious stale warnings in safe mechanical fixes.
- Put deletion, canonical-source choice, lifecycle state, and ownership assignments in owner decisions.
- Put actual rewriting, consolidation, split-page work, shape changes, and stable content updates in writing tasks for `durable-docs-writing`.
- Keep "no findings" reports explicit: say which dimensions were checked and what residual risks remain.
