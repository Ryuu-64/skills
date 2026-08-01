# Report Contract

Use this reference before writing a docs-audit final report or report artifact.

## Required Sections

```md
## Scope

- Reviewed:
- Skipped:
- Evidence sources:

## Audit Disposition

- staleness: <confirmed | likely | unknown | none | needs-owner | not-applicable>
- source-view-confusion: <confirmed | likely | unknown | none | needs-owner | not-applicable>
- platform-contract-misplacement: <confirmed | likely | unknown | none | needs-owner | not-applicable>
- owner-status: <confirmed | likely | unknown | none | needs-owner | not-applicable>

## Findings

| Severity | Type | Evidence Level | File / Topic | Evidence | Recommendation |
| --- | --- | --- | --- | --- | --- |

## Canonical Source Map

| Topic | Authoring source | Derived / recall / archive views | Edit direction | Owner / lifecycle | Evidence level |
| --- | --- | --- | --- | --- | --- |

## Platform Contract Map

| Contract / topic | Effective machine or platform source | Prose or view | Consumer evidence | Placement result |
| --- | --- | --- | --- | --- |

## Repair Batches

1. Safe mechanical fixes:
2. Owner decisions needed:
3. Writing tasks for durable-docs-writing:

## Evidence Gaps
```

Include the source and platform maps only when those surfaces exist in scope. In `Scope`, list each explicitly advertised external view that was checked or skipped; do not add unrelated external systems.

Always include `Audit Disposition`. Keep the four keys exact and use only the
listed values. Use `not-applicable` when a dimension is outside the reviewed
scope, `none` when it was checked and no finding exists, and `unknown` or
`needs-owner` when evidence or authority is missing. The prose may explain the
result but must not contradict these normalized dispositions.

## Finding Wording

Lead each finding with the effect on future readers or maintainers, then cite evidence. Avoid vague review comments such as "clean this up" or "needs improvement".

For reader-task, operational-procedure, size, or navigation findings, name the task that currently fails. Prefer "release operators cannot verify rollback because..." or "new contributors cannot find the canonical API naming rule from README/docs index..." over generic wording such as "too long" or "poorly organized". Operational-procedure findings must also cite an exact step or heading, the observed wording or missing control point, and the smallest repair direction; that direction remains a later writing task, never an edit made by this audit.

Good:

```md
| high | canonical-source-split | confirmed | docs/imports.md, docs/features/import.md | Both define the import state machine; docs/imports.md includes state `queued`, while code and tests use `pending`. | Merge into docs/features/import.md and mark docs/imports.md superseded. |
```

For placement findings, name the role and the evidence for it:

```md
| high | source-view-confusion | confirmed | docs/api.md, site/api/index.html | The site page says it is generated from docs/api.md, but also tells readers to edit the generated HTML. | Keep docs/api.md as the authoring source and make the site link back one-way. |
```

Weak:

```md
| medium | unclear | likely | docs/imports.md | This looks stale. | Update it. |
```

## Repair Batch Rules

- Put link fixes, index additions, and obvious stale warnings in safe mechanical fixes.
- Put deletion, canonical-source choice, lifecycle state, and ownership assignments in owner decisions.
- Put platform migration, external-view changes, and any unverified placement recommendation behind owner or platform verification; the audit does not perform them.
- Put actual rewriting, consolidation, split-page work, shape changes, and stable content updates in writing tasks for `durable-docs-writing`.
- Keep "no findings" reports explicit: say which dimensions were checked and what residual risks remain.
