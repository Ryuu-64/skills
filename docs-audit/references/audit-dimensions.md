# Audit Dimensions

Use this reference to classify docs-audit findings. Report only findings that have evidence or an explicit evidence gap.

## Dimensions

| Dimension | Check | Typical Evidence |
| --- | --- | --- |
| Accuracy | Docs contradict current code, config, schema, tests, ADRs, scripts, or commands. | Source files, config files, schema, tests, command output, ADRs |
| Freshness | Docs describe old paths, commands, dependencies, document states, release procedures, or behavior. | Git history, current tree, package scripts, CI config, changelog |
| Redundancy | Multiple pages cover the same topic and either diverge or create maintenance load. | Similar headings, near-duplicate paragraphs, topic maps, repeated procedures |
| Navigation | Readers cannot reach important docs from the advertised entry points, or links/routes are stale. | `README.md`, `docs/README.md`, index files, link checks |
| Ownership | The maintainer or decision owner is unclear. | `CODEOWNERS`, module layout, frontmatter, ADRs, commit history |
| Document Status | Draft, accepted, deprecated, superseded, stale, archived, or deleted status is missing or contradictory. | ADR state, status fields, replacement links, timestamps |
| Edit Location and Copies | Readers or maintainers cannot tell which file to edit, or a generated or read-only copy also invites manual edits. | Edit notices, generator or publisher config, generated-file banners, links to the maintained file, owner/version markers |
| Where Behavior Is Defined | Prose claims to change behavior actually controlled by code, configuration, an API definition, a database schema, a test, CI, or a file read by a named tool or platform. | Tool or platform documentation, repository rules, parser references, CI runs, code, configuration, API definitions, database schemas, tests |
| Moves and Replacements | A moved, renamed, replaced, archived, or duplicated topic has broken entry points, old links, redirects, replacement notices, active status, or owner continuity. | Indexes, inbound links, redirects, status/frontmatter, archive markers, owner files, search/catalog metadata |
| Documentation Type | Tutorial, how-to, reference, and explanation content are mixed in ways that confuse reader intent. | Page structure, reader task, headings, Diataxis-style type boundary |
| Reader Task Fit | A page is factually plausible but does not let its primary reader complete the intended task. | Target audience, entry point text, headings, task flow, examples, missing preconditions |
| Operational Procedure Executability | A runbook, how-to, troubleshooting procedure, migration/recovery instruction, or task-oriented reference leaves its named reader unable to perform, verify, stop, or safely recover a concrete action. | Exact step/heading, reader task, command/input/state evidence, missing prerequisite or control point; see `operational-procedure-checks.md` |
| Size and Navigability | A document or doc set is too large or dense for its task without summary, scope, non-scope, anchors, index entries, or split pages. | Page length, heading structure, README/index links, table of contents, procedure grouping |
| Verifiability | Important claims do not name evidence that future readers can check. | ADR links, issue/PR references, code/configuration/API/schema/test paths, external standards |

## Recommendation Types

- `delete`: clearly obsolete or harmful content is replaced by a maintained page.
- `merge`: duplicate docs should be consolidated into one file that maintainers are told to edit.
- `move`: content belongs under a different docs area or index.
- `rewrite`: target content is useful but inaccurate, confusing, or structurally mixed.
- `split`: one page serves multiple reader tasks and should become separately maintained pages with navigation.
- `add-navigation`: maintained content exists but is not reachable from expected entry points.
- `mark-stale`: facts cannot be safely updated yet, but readers need a warning.
- `needs-owner`: a maintainer must decide which file to edit, what its status is, or whether it should be deleted.
- `needs-verification`: evidence about the tool or platform, owner, generator, external copy, or old links is unavailable; verify it before recommending a file move.
- `no-action`: checked and acceptable, often noted for high-risk areas.

## Evidence Levels

- `confirmed`: direct proof from repository docs, code, config, schema, tests, ADRs, commands, or commit history.
- `likely`: strong converging evidence but one required check is unavailable.
- `unknown`: suspicious but not enough evidence to treat as an issue.
- `needs verification`: a named platform, owner, generator, external copy, or old/generated page must be checked before classification.
- `needs-owner`: the next step is an ownership or product decision, not more agent inference.

## Reporting Standard

Do not collapse evidence level into severity. A high-severity suspected deployment error with weak evidence is `unknown` or `needs-owner`, not `critical confirmed`.

Directory and filename conventions are discovery clues only. Before reporting a file-location problem, verify which file maintainers are told to edit, which tool or platform reads a file, how copies are generated, who owns the topic, or what its active/archive status is.
