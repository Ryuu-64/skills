# Report Format

Use this reference before writing a docs-audit final report or report artifact.

## Required Sections

```md
## Scope

- Reviewed:
- Skipped:
- Evidence checked:

## Audit Summary

- Outdated content: <confirmed | likely | unknown | none | needs-owner | not-applicable>
- File to edit is unclear: <confirmed | likely | unknown | none | needs-owner | not-applicable>
- Docs claim to control behavior: <confirmed | likely | unknown | none | needs-owner | not-applicable>
- Owner or document status is unclear: <confirmed | likely | unknown | none | needs-owner | not-applicable>

## Findings

| Severity | Problem | Evidence confidence | File or topic | What was checked | Recommended follow-up |
| --- | --- | --- | --- | --- | --- |

## Where Each Topic Is Maintained

| Topic | File maintainers should edit | Generated or read-only copies | How copies are updated | Owner and current status | Evidence confidence |
| --- | --- | --- | --- | --- | --- |

## Where Enforced Behavior Comes From

| Behavior or rule | File or system that controls it | Documentation that describes it | How this was verified | Result |
| --- | --- | --- | --- | --- |

## Repair Batches

1. Safe mechanical fixes:
2. Owner decisions needed:

## Evidence Gaps
```

Include `Where Each Topic Is Maintained` only when duplicate files, generated copies, or split topics are in scope. Include `Where Enforced Behavior Comes From` only when documentation describes behavior controlled by code, configuration, an API definition, a database structure, a test, CI, or a file read by a named tool or platform. In `Scope`, list each advertised external copy that was checked or skipped; do not add unrelated external systems.

Always include `Audit Summary`. Keep the four labels exact and use only the listed values. Use `not-applicable` when an item is outside the reviewed scope, `none` when it was checked and no problem exists, and `unknown` or `needs-owner` when evidence or a maintainer decision is missing. The prose may explain the result but must not contradict this summary.

## Finding Wording

Lead each finding with the effect on future readers or maintainers, then cite evidence. State the concrete problem; do not substitute an internal category name. Avoid vague comments such as "clean this up" or "needs improvement".

For reader-task, operational-procedure, size, or navigation findings, name the task that currently fails. Prefer "release operators cannot verify rollback because..." or "new contributors cannot find the API naming rule from README or the docs index..." over generic wording such as "too long" or "poorly organized". Operational-procedure findings must also cite an exact step or heading, the observed wording or missing control point, and the smallest repair direction; that direction remains a later writing task, never an edit made by this audit.

Good:

```md
| high | README gives readers the wrong import states and duplicates the maintained overview | confirmed | README.md, docs/features/import.md | Both describe the state sequence; README says `queued`, while code, tests, and docs/features/import.md use `pending`. | Keep the state description in docs/features/import.md, replace the README copy with a link, and mark the old wording replaced. |
```

For edit-location findings, name both locations and the conflicting instructions:

```md
| high | A generated page also tells maintainers to edit it | confirmed | docs/api.md, site/api/index.html | The publisher reads docs/api.md and writes the site page, but the site page tells readers to edit the generated HTML. | Treat docs/api.md as the only file to edit, regenerate the site in one direction, and make the site page link to docs/api.md for changes. |
```

Weak:

```md
| medium | unclear | likely | docs/imports.md | This looks stale. | Update it. |
```

## Repair Batch Rules

- Put link fixes, index additions, and obvious stale warnings in safe mechanical fixes.
- Put deletion, the choice of which file maintainers should edit, document status, and ownership assignments in owner decisions.
- Put file moves required by a named platform, changes to external copies, and any unverified location recommendation behind owner or platform verification; the audit does not perform them.
- Keep "no findings" reports explicit: say which checks were completed and what residual risks remain.
